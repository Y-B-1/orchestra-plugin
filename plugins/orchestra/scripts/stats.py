#!/usr/bin/env python3
"""Orchestra: per-agent-type stats of a session (see docs/stats.md). Reads the session's subagent transcripts and
agent-*.meta.json files and prints one line per agentType: count, summed wall time, summed tokens. No network, no model
calls; an unreadable file is skipped and counted, never raised."""
import argparse, json, os, re, sys
from datetime import datetime
from pathlib import Path

from review_proof import project_dir

FIELDS = (('input', 'input_tokens'), ('output', 'output_tokens'),
          ('cache_write', 'cache_creation_input_tokens'), ('cache_read', 'cache_read_input_tokens'))


def session_folder(session):
    """(project folder, session id) of SESSION, or of the newest session of the current directory's project."""
    if session:
        project = project_dir(session)
        return (project, session) if project else (None, session)
    config = Path(os.environ.get('CLAUDE_CONFIG_DIR') or Path.home() / '.claude')
    project = config / 'projects' / re.sub(r'[^A-Za-z0-9]', '-', os.getcwd())
    try:
        newest = max(project.glob('*.jsonl'), key=lambda f: f.stat().st_mtime)
    except (OSError, ValueError):
        return None, None
    return project, newest.stem


def read_agent(meta):
    """(agentType, seconds, tokens dict) of one agent; raises on a missing or corrupt file."""
    kind = json.loads(meta.read_text(errors='replace')).get('agentType')
    times, by_id = [], {}
    for line in meta.with_name(meta.name[:-len('.meta.json')] + '.jsonl').read_text(errors='replace').splitlines():
        try:
            r = json.loads(line)
            times.append(datetime.fromisoformat(r['timestamp'].replace('Z', '+00:00')))
        except (ValueError, KeyError, TypeError, AttributeError):
            continue
        m = r.get('message')
        if isinstance(m, dict) and m.get('id') and isinstance(m.get('usage'), dict):
            by_id[m['id']] = m['usage']  # a streamed message repeats its id: the last record is whole
    if not times:
        raise ValueError('no timestamped record')
    tokens = {name: sum(int(u.get(key) or 0) for u in by_id.values()) for name, key in FIELDS}
    return (kind if isinstance(kind, str) else 'unknown'), round((max(times) - min(times)).total_seconds()), tokens


def collect(folder):
    """({agentType: totals}, skipped count) over every agent under FOLDER/subagents."""
    totals, skipped = {}, 0
    for meta in sorted(folder.rglob('subagents/**/agent-*.meta.json')):
        try:
            kind, seconds, tokens = read_agent(meta)
        except (OSError, ValueError, AttributeError, TypeError):
            skipped += 1
            continue
        t = totals.setdefault(kind, {'count': 0, 'seconds': 0, **dict.fromkeys(tokens, 0)})
        t['count'] += 1
        t['seconds'] += seconds
        for k, v in tokens.items():
            t[k] += v
    return totals, skipped


def main(argv=None):
    ap = argparse.ArgumentParser(prog='stats.py', description='Per-agent-type count, wall time and tokens of a session.')
    ap.add_argument('--session', help='session id (default: the newest session of this directory\'s project)')
    ap.add_argument('--json', action='store_true')
    args = ap.parse_args(argv)
    project, session = session_folder(args.session)
    totals, skipped = collect(project / session) if project else ({}, 0)
    if args.json:
        print(json.dumps({'agents': totals, 'skipped': skipped}))
    elif not totals and not skipped:
        print('no subagent records')
    else:
        for kind, t in sorted(totals.items()):
            print(f"{kind} count={t['count']} time={t['seconds']}s in={t['input']} out={t['output']} "
                  f"cache_write={t['cache_write']} cache_read={t['cache_read']}")
        if skipped:
            print(f'skipped {skipped}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
