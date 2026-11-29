"""ci_audit.py: `ci.py audit [--last N]` prints p50 and p95 of every time bucket and stage in the run log, with n, split by outcome.
Red, infra and cancelled runs are included; canary lines are not. The image-1 targets are shown as the gap, never as a limit."""
import json, sys
from pathlib import Path

import ci_log
from ci import git, load

BUCKETS = ('wait', 'setup', 'run', 'total')
TARGETS = {'wait': (5, None), 'setup': (15, None), 'run': (35, None), 'total': (60, 120)}  # seconds: p50, p95
KIND_TARGET = {'lint': 1, 'format': 1, 'typecheck': 5, 'test': 30}  # per stage kind; a test target is per shard
OUTCOMES = ('green', 'red', 'infra', 'cancelled')
LAST = 150


def repo_root(root=None):
    return Path(root or git('rev-parse', '--show-toplevel', cwd='.') or '.')


def runs_path(root):
    return Path(root, git('rev-parse', '--git-common-dir', cwd=root)).resolve() / 'orchestra/ci/runs.jsonl'


def history(root, last=LAST):
    """The last `last` run lines, oldest first, canary lines excluded by kind."""
    return [r for r in ci_log.read(runs_path(root)) if r.get('kind') != 'canary'][-last:]


def values(line):
    """{key: seconds} of one run: the buckets (wait, setup and run only when the run was split) and each stage that ran."""
    out = {'total': line.get('total_s')}
    if line.get('split', True):
        out.update({b: line.get(b + '_s') for b in ('wait', 'setup', 'run')})
    out.update({n: s.get('s') for n, s in (line.get('stages') or {}).items() if s.get('exit') is not None})
    return {k: v for k, v in out.items() if isinstance(v, (int, float))}


def samples(runs):
    """{key: [(outcome, seconds)]} over the runs."""
    out = {}
    for r in runs:
        for key, v in values(r).items():
            out.setdefault(key, []).append((r.get('outcome'), v))
    return out


def targets(root):
    """{key: (p50 target, p95 target)} for the buckets and every stage whose kind has a target."""
    out = dict(TARGETS)
    stages = load(root)[0] or []
    out.update({s['name']: (KIND_TARGET[s['kind']], None) for s in stages if s['kind'] in KIND_TARGET})
    return out


def row(key, label, vals, target):
    p50, p95 = ci_log.percentile(vals, 50), ci_log.percentile(vals, 95)
    text = '%-16s%-10sn=%d p50=%gs p95=%gs' % (key, label, len(vals), p50, p95)
    if label == 'all' and target:
        text += '  target p50 %gs gap %+gs' % (target[0], round(p50 - target[0], 2))
        if target[1]:
            text += ', p95 %gs gap %+gs' % (target[1], round(p95 - target[1], 2))
    return text


def main(args):
    last = LAST
    if args and not (len(args) == 2 and args[0] == '--last' and args[1].isdigit()):
        print('usage: ci.py audit [--last N]', file=sys.stderr)
        return 2
    if args:
        last = int(args[1])
    root = repo_root()
    runs = history(root, last)
    if not runs:
        print('audit: no runs logged yet at %s' % runs_path(root))
        return 0
    tgt = targets(root)
    print('audit: %d runs (canaries excluded; red, infra and cancelled included); targets are a gap, not a limit' % len(runs))
    unsplit = sum(1 for r in runs if not r.get('split', True))
    if unsplit:
        print('unsplit: %d runs have only a total (no wait, setup or run split)' % unsplit)
    by_key = samples(runs)
    for key in [b for b in BUCKETS if b in by_key] + sorted(k for k in by_key if k not in BUCKETS):
        print(row(key, 'all', [v for _, v in by_key[key]], tgt.get(key)))
        for outcome in OUTCOMES:
            vals = [v for o, v in by_key[key] if o == outcome]
            if vals:
                print(row(key, outcome, vals, None))
    print('not measured here: slowest job 35s and local hook 9s are read from run and stage rows above, the hook is timed by hand')
    return 0
