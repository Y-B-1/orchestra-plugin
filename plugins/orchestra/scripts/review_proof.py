#!/usr/bin/env python3
"""Evidence that a reviewer ran, for the Stop hook: the ledger line "- [x] review: clean" is text anyone can write.

unproven(cwd, session, ledger) returns None when the proof holds or cannot be checked, else the message to block with.
Proof is either (a) a finished subagent (Task or Workflow) of THIS session whose agent-*.meta.json agentType starts
with orchestra:reviewer, written after the branch's first commit and not ending in a BLOCKED verdict (it finished by
ending its turn or by its StructuredOutput call), or (b) a ledger line "run: <taskId> review"
(the delegate form of other hosts) plus a delegate_task call in THIS session's transcript, no older than the branch's
first commit, whose task starts with "Role: reviewer". Any error reading transcripts means no block: a hook must never wedge a session."""
import json, os, re, subprocess
from datetime import datetime
from pathlib import Path

REVIEWER = 'orchestra:reviewer'
BASE = re.compile(r'^base: (\w\S*)(?: \((\w+)\))?', re.M)
RUN_LINE = re.compile(r'^\s*(?:[-*]\s+)?run: +\S+ +review\b', re.M)
MESSAGE = ('no reviewer evidence: "review: clean" needs a finished orchestra:reviewer subagent of this session from after the first commit of the branch, '
           'or a "run: <taskId> review" line after a delegate_task whose task starts "Role: reviewer"')


def project_dir(session):
    """The folder holding SESSION's transcript (<config>/projects/<project>/<session>.jsonl), or None."""
    config = Path(os.environ.get('CLAUDE_CONFIG_DIR') or Path.home() / '.claude')
    for f in (config / 'projects').glob('*/' + session + '.jsonl'):
        return f.parent
    return None


def finished(f):
    """True when the last assistant record of transcript F ended its turn, or ended with a StructuredOutput call
    whose result is not a BLOCKED one (clean false, or a verdict or status starting BLOCKED); an end-of-turn
    reply whose last line starts BLOCKED is not a clean review either."""
    with open(f, 'rb') as fh:
        fh.seek(0, os.SEEK_END)
        fh.seek(max(0, fh.tell() - 65536))
        lines = fh.read().decode(errors='replace').splitlines()
    for line in reversed(lines):
        try:
            row = json.loads(line)
        except ValueError:
            continue  # the first line of a tail read may be cut
        message = row.get('message') if isinstance(row, dict) else None
        if row.get('type') == 'assistant' and isinstance(message, dict):
            blocks = [b for b in (message.get('content') if isinstance(message.get('content'), list) else []) if isinstance(b, dict)]
            for block in blocks:
                if block.get('name') == 'StructuredOutput':
                    args = block.get('input') if isinstance(block.get('input'), dict) else {}
                    return args.get('clean') is not False and not any(
                        str(args.get(k, '')).strip().upper().startswith('BLOCKED') for k in ('verdict', 'status'))
            if message.get('stop_reason') == 'end_turn':
                texts = [str(b.get('text', '')).strip() for b in blocks if b.get('type') == 'text' and str(b.get('text', '')).strip()]
                return not (texts and texts[-1].splitlines()[-1].strip().upper().startswith('BLOCKED'))
            return False
    return False


def branch_start(cwd, ledger):
    """Author time (epoch seconds; a rebase keeps it) of the first commit past the work's base, or 0 when it cannot be told."""
    def git(*args):
        return subprocess.run(['git', *args], cwd=cwd, capture_output=True, text=True).stdout.strip()
    base = BASE.search(ledger)
    for ref in ([base.group(2) or base.group(1)] if base else []) + [
            p + n for n in ('main', 'master', 'trunk') for p in ('refs/remotes/origin/', 'refs/heads/')]:
        if git('rev-parse', '--verify', '--quiet', ref + '^{commit}'):
            first = git('log', '--reverse', '--format=%at', ref + '..HEAD').splitlines()
            return int(first[0]) if first else 0
    return 0


def finished_reviewer(folder, since):
    """True when a reviewer under FOLDER (this session's subagents) finished after SINCE."""
    for meta in folder.rglob('agent-*.meta.json'):
        kind = json.loads(meta.read_text(errors='replace')).get('agentType')
        if isinstance(kind, str) and kind.startswith(REVIEWER) and meta.stat().st_mtime >= since:
            transcript = meta.with_name(meta.name[:-len('.meta.json')] + '.jsonl')
            if transcript.is_file() and finished(transcript):
                return True
    return False


def delegated_reviewer(transcript, since):
    """True when this session's transcript holds a reviewer delegate call no older than SINCE."""
    modified = transcript.stat().st_mtime
    if modified < since:
        return False
    for line in transcript.read_text(errors='replace').splitlines():
        if 'delegate_task' not in line:
            continue
        row = json.loads(line)
        content = (row.get('message') or {}).get('content') if isinstance(row, dict) else None
        for block in content if isinstance(content, list) else []:
            if isinstance(block, dict) and str(block.get('name', '')).endswith('delegate_task'):
                args = block.get('input')
                if any(isinstance(v, str) and v.lstrip().startswith('Role: reviewer')
                       for v in (args.values() if isinstance(args, dict) else [])):
                    stamp = row.get('timestamp')
                    when = (datetime.fromisoformat(stamp.replace('Z', '+00:00')).timestamp()
                            if isinstance(stamp, str) else modified)
                    if when >= since:
                        return True
    return False


def unproven(cwd, session, ledger):
    """MESSAGE when a review line stands with no reviewer evidence; None when proven or not checkable."""
    try:
        project = project_dir(session) if session else None
        since = branch_start(cwd, ledger)
        if project is None or finished_reviewer(project / session / 'subagents', since):
            return None
        if RUN_LINE.search(ledger) and delegated_reviewer(project / (session + '.jsonl'), since):
            return None
    except (OSError, ValueError):
        return None
    return MESSAGE
