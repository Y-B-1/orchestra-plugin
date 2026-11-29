"""ci.py verify: is HEAD proven by a full green local run (see docs/ci-proof.md)?
  verify                    the last full green line for HEAD, a gate record, and an unmoved default branch: exit 0
  verify --push             any green select or full line for HEAD's tree, clean (for a pre-push hook); runs nothing
  verify --merge --pr N     verify, then check the PR head equals HEAD and print the gh merge command (never runs it)
Exit: 0 proven, 1 not proven (the reason is printed), 2 usage, 75 the remote or gh could not be reached (no verdict)."""
import subprocess, sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import ci_log, gate

CANARY_DAYS = 7
NO_VERDICT = 75


def git(*args, cwd):
    r = subprocess.run(['git', *args], cwd=cwd, capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else ''


def remote_default(root):
    """(branch, tip) of the remote's default branch from `git ls-remote`, or None when the remote cannot be read."""
    try:
        r = subprocess.run(['git', 'ls-remote', '--symref', 'origin', 'HEAD'], cwd=root, capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return None
    if r.returncode != 0:
        return None
    branch = tip = ''
    for row in r.stdout.splitlines():
        if row.startswith('ref: refs/heads/'):
            branch = row.split('\t')[0][len('ref: refs/heads/'):]
        elif row.endswith('\tHEAD'):
            tip = row.split('\t')[0]
    return (branch, tip) if tip else None


def stale(line, now):
    try:
        return now - datetime.strptime(line['ts'], '%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=timezone.utc) > timedelta(days=CANARY_DAYS)
    except (KeyError, ValueError, TypeError):
        return True


def proof_problem(line, root, head):
    """Why a green full line for HEAD is not a proof, or ''."""
    if line.get('mode') == 'remote':
        return 'remote run: it ran only the tests, not every stage, so it is no proof; run ci.py run --full locally'
    if line.get('tree') != git('rev-parse', 'HEAD^{tree}', cwd=root):
        return 'tree differs from HEAD'
    if line.get('dirty'):
        return 'dirty: the run saw uncommitted changes'
    if line.get('skipped'):
        return 'skipped stages: ' + ', '.join(line['skipped'])
    if 'shards' in line and not (isinstance(line['shards'], dict) and line['shards'].get('union_ok') is True):
        return 'shards: the union of shard results was not proven'
    return ''


def verify(root, head, runs):
    cand = [r for r in runs if r.get('head') == head and r.get('kind') == 'full' and not r.get('selected')
            and r.get('exit') not in (75, 143)]
    remote_green = any(r.get('mode') == 'remote' and r.get('exit') == 0 for r in cand)
    full = [r for r in cand if not (r.get('mode') == 'remote' and r.get('exit') == 0)]  # a green remote line is fast feedback: no proof, and it revokes none
    if not any(r.get('exit') == 0 for r in full):
        if remote_green:
            return 'remote run: it ran only the tests, not every stage, so it is no proof; run ci.py run --full locally', 1
        return 'no full run for HEAD %s: gate unit --full -- python3 <plugin>/scripts/ci.py run --full' % head[:10], 1
    lack = gate.missing(str(root))
    if lack:
        return '\n'.join(lack), 1
    line = full[-1]
    if line.get('exit') != 0:
        return 'the latest full run for HEAD %s is red: a later failure voids an earlier green; fix it and rerun' % head[:10], 1
    problem = proof_problem(line, root, head)
    if problem:
        return problem, 1
    found = remote_default(root)
    if found is None:
        return 'origin is unreachable: no verdict', NO_VERDICT
    branch, tip = found
    if tip != line.get('base_tip'):
        return 'main moved: rerun (origin/%s is %s, the run saw %s)' % (branch, tip[:10], str(line.get('base_tip'))[:10]), 1
    if subprocess.run(['git', 'merge-base', '--is-ancestor', tip, head], cwd=root).returncode != 0:
        return 'origin/%s is not an ancestor of HEAD: merge it and rerun' % branch, 1
    return '', 0


def pr_head(n, root):
    try:
        r = subprocess.run(['gh', 'pr', 'view', n, '--json', 'headRefOid', '-q', '.headRefOid'], cwd=root, capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return r.stdout.strip() if r.returncode == 0 and r.stdout.strip() else None


def main(args):
    push, merge = '--push' in args, '--merge' in args
    rest = [a for a in args if a not in ('--push', '--merge')]
    pr = rest[1] if len(rest) == 2 and rest[0] == '--pr' else None
    if (rest and not pr) or (push and merge) or (merge and not pr) or (pr and not merge):
        print(__doc__, file=sys.stderr)
        return 2
    root = git('rev-parse', '--show-toplevel', cwd='.')
    head = git('rev-parse', 'HEAD', cwd=root or '.')
    if not root or not head:
        print('ci.py verify: not inside a git repository with a commit', file=sys.stderr)
        return 2
    runs = ci_log.read(Path(root, git('rev-parse', '--git-common-dir', cwd=root)).resolve() / 'orchestra/ci/runs.jsonl')
    if push:
        tree = git('rev-parse', 'HEAD^{tree}', cwd=root)
        ok = any(r.get('head') == head and r.get('kind') in ('select', 'full') and r.get('mode') != 'remote' and r.get('dirty') is False
                 and r.get('tree') == tree and r.get('exit') == 0 for r in runs)
        print('ok: a green run exists for HEAD' if ok else 'not proven: no green run for HEAD: ci.py run --select', file=sys.stdout if ok else sys.stderr)
        return 0 if ok else 1
    canary = [r for r in runs if r.get('kind') == 'canary']
    if canary and stale(canary[-1], datetime.now(timezone.utc)):
        print('warning: the last canary run is older than %d days' % CANARY_DAYS)
    message, code = verify(root, head, runs)
    if code:
        print('not proven: ' + message, file=sys.stderr)
        return code
    if merge:
        theirs = pr_head(pr, root)
        if theirs is None:
            print('not proven: gh could not read PR %s: no verdict' % pr, file=sys.stderr)
            return NO_VERDICT
        if theirs != head:
            print('not proven: PR head %s is not the proven HEAD %s' % (theirs[:10], head[:10]), file=sys.stderr)
            return 1
        print('gh pr merge %s --merge --match-head-commit %s' % (pr, head))
        return 0
    print('proven: full green run at %s' % head[:10])
    return 0
