"""ci.py: local CI. `ci.py run [--select|--full]` runs the stages of .orchestra/ci.json concurrently and appends one line to
<git common dir>/orchestra/ci/runs.jsonl (see docs/ci.md). Any other subcommand x runs ci_x.main(args).
Exit: 0 green, 1 red, 2 usage or config, 75 infrastructure only (no verdict), 143 cancelled by a newer run."""
import importlib, json, shutil, subprocess, sys, tempfile, time, traceback
from datetime import datetime, timezone
from pathlib import Path

import ci_log, ci_run
from ci_run import Cancelled, git

KINDS = ('lint', 'format', 'typecheck', 'build', 'test')
TAIL = 25


def load(root):
    """The validated config, or a message naming what is wrong."""
    try:
        conf = json.loads((root / '.orchestra/ci.json').read_text())
        stages = conf['stages']
        assert isinstance(stages, list) and stages and all(isinstance(s.get('name'), str) and isinstance(s.get('cmd'), str)
                                                          and s.get('kind') in KINDS for s in stages)
        assert len({s['name'] for s in stages}) == len(stages)
        setup = conf.get('setup', [])
        assert isinstance(setup, list) and all(isinstance(c, str) for c in setup)
        return conf['stages'], setup, None
    except (OSError, ValueError, KeyError, AssertionError, AttributeError):
        return None, None, '.orchestra/ci.json is missing or invalid: need stages:[{name, cmd, kind: %s, requires?}], setup?:[cmd]' % '|'.join(KINDS)


def header(root):
    """The identity fields every run line starts with."""
    return {'ts': datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'), 'head': git('rev-parse', 'HEAD', cwd=root),
            'tree': git('rev-parse', 'HEAD^{tree}', cwd=root), 'dirty': bool(git('status', '--porcelain', cwd=root)),
            'base_tip': next((r for r in (git('rev-parse', '--verify', '-q', b, cwd=root) for b in ('origin/HEAD', 'origin/main', 'origin/master', 'main', 'master')) if r), None)}


REQUIRES_TIMEOUT = 10


def met(requires, root):
    """A file, a command on PATH, or (when it holds a space) a shell command that exits 0 within REQUIRES_TIMEOUT seconds."""
    if not requires or (root / requires).exists() or shutil.which(requires) is not None:
        return True
    if ' ' not in requires:
        return False
    try:
        return subprocess.run(requires, shell=True, cwd=root, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                              timeout=REQUIRES_TIMEOUT).returncode == 0
    except subprocess.TimeoutExpired:
        return False


def run(args):
    """_run, but an unexpected exception is exit 75 (no verdict) with the traceback, never 1."""
    try:
        return _run(args)
    except Cancelled:
        return 143
    except Exception:
        traceback.print_exc()
        return 75


def _run(args):
    unknown = [a for a in args if a not in ('--select', '--full', '--remote')]
    if unknown or {'--select', '--full'} <= set(args) or ('--remote' in args and '--full' not in args):
        print('usage: ci.py run [--select|--full] | ci.py run --full --remote', file=sys.stderr)
        return 2
    root = git('rev-parse', '--show-toplevel', cwd='.')
    if not root:
        print('ci.py run: not inside a git repository', file=sys.stderr)
        return 2
    root = Path(root)
    stages, setup, problem = load(root)
    if problem:
        print(problem, file=sys.stderr)
        return 2
    common = Path(root, git('rev-parse', '--git-common-dir', cwd=root)).resolve() / 'orchestra/ci'
    common.mkdir(parents=True, exist_ok=True)
    start, snap = header(root), ci_run.snapshot(root)  # the identity of the run, taken before anything starts
    ci_run.guard()
    if '--remote' in args:
        import ci_shard
        return ci_shard.run(root, common, lambda: start, snap)
    pidfile = ci_run.pidfile_for(common, root)
    t_start = time.time()
    wait_s, cancelled, kind, selected, chosen = 0.0, False, 'full', None, stages
    skipped, results, setup_s, run_s, logs = [], {}, 0.0, 0.0, Path(tempfile.mkdtemp(prefix='orchestra-ci-'))
    try:
        wait_s = ci_run.claim(pidfile)
        if '--full' not in args:
            try:
                import ci_select
                plan = ci_select.plan(root, stages)  # a list of stages to run, or None for everything
            except ImportError:
                plan = None
                print('--select: no selector installed, falling back to a full run')
            if plan is not None:
                kind, chosen, selected = 'select', plan, {'n': len(plan), 'of': len(stages)}
        skipped = [s['name'] for s in chosen if not met(s.get('requires'), root)]
        t0 = time.time()
        for i, cmd in enumerate(setup):
            results.update(ci_run.execute([('setup%d' % i, cmd)], root, logs))
            if results['setup%d' % i][0]:
                break
        setup_s = time.time() - t0
        t1 = time.time()
        if not any(v[0] for v in results.values()):
            results.update(ci_run.execute([(s['name'], s['cmd']) for s in chosen if s['name'] not in skipped], root, logs))
        run_s = time.time() - t1
    except Cancelled:
        cancelled = True
    finally:
        ci_run.release(pidfile)
    for name in skipped:
        print('SKIPPED  %s (requires %s)' % (name, next(s['requires'] for s in chosen if s['name'] == name)))
    failed = [n for n, v in results.items() if v[0] not in (0, 75)]
    for name in failed:
        tail = (logs / (name + '.log')).read_text(errors='replace').splitlines()[-TAIL:]
        print('--- %s (exit %d) ---\n%s' % (name, results[name][0], '\n'.join(tail)))
    changed = '' if cancelled else ci_run.moved(snap, ci_run.snapshot(root))
    if cancelled:
        code, outcome = 143, 'cancelled'
    elif changed:
        print('NO VERDICT: %s while the stages ran; rerun' % changed)
        code, outcome = 75, 'infra'
    elif failed:
        code, outcome = 1, 'red'
    elif any(v[0] == 75 for v in results.values()):
        code, outcome = 75, 'infra'
    else:
        code, outcome = 0, 'green'
    line = {**start, 'mode': 'local', 'kind': kind, 'skipped': skipped,
            'exit': code, 'outcome': outcome, 'wait_s': round(wait_s, 2), 'setup_s': round(setup_s, 2), 'run_s': round(run_s, 2),
            'total_s': round(time.time() - t_start, 2), 'split': True, 'selected': selected, 'cost_usd': None,
            'stages': {n: {'s': v[1], 'exit': v[0]} for n, v in results.items()}}
    line['stages'].update({n: {'s': 0, 'exit': None} for n in skipped})
    try:
        import ci_budget
        over = ci_budget.over(line)  # messages for stages over budget; none is fine
    except ImportError:
        over = []
    if over and code == 0:
        print('\n'.join(over))
        code, line['exit'], line['outcome'] = 1, 1, 'red'
    ci_log.append(common / 'runs.jsonl', line)
    print('%s: %s in %.1fs%s' % (outcome.upper(), kind, line['total_s'], ' (skipped: %s)' % ', '.join(skipped) if skipped else ''))
    return code


def main(argv):
    if not argv or argv[0] in ('-h', '--help'):
        print(__doc__)
        return 2 if not argv else 0
    if argv[0] == 'run':
        return run(argv[1:])
    try:
        mod = importlib.import_module('ci_' + argv[0])
    except ImportError:
        mod = None
    if not hasattr(mod, 'main'):
        print('ci.py: unknown subcommand %r' % argv[0], file=sys.stderr)
        return 2
    return mod.main(argv[1:])


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
