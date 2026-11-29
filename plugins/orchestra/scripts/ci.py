"""ci.py: local CI. `ci.py run [--select|--full]` runs the stages of .orchestra/ci.json concurrently and appends one line to
<git common dir>/orchestra/ci/runs.jsonl (see docs/ci.md). Any other subcommand x runs ci_x.main(args).
Exit: 0 green, 1 red, 2 usage or config, 75 infrastructure only (no verdict), 143 cancelled by a newer run."""
import importlib, json, os, shutil, signal, subprocess, sys, tempfile, time
from datetime import datetime, timezone
from pathlib import Path

import ci_log
from procs import alive

KINDS = ('lint', 'format', 'typecheck', 'build', 'test')
TAIL = 25


def git(*args, cwd):
    r = subprocess.run(['git', *args], cwd=cwd, capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else ''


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


def met(requires, root):
    return not requires or (root / requires).exists() or shutil.which(requires) is not None


def supersede(pidfile):
    """SIGTERM the previous run on this branch if it is still ours and alive; wait up to 10 s for it to go. Returns seconds waited."""
    start = time.time()
    try:
        old = int(pidfile.read_text())
    except (OSError, ValueError):
        return 0.0
    ps = subprocess.run(['ps', '-p', str(old), '-o', 'command='], capture_output=True, text=True).stdout
    if old != os.getpid() and alive(old) and 'ci.py' in ps:
        os.kill(old, signal.SIGTERM)
        while alive(old) and time.time() - start < 10:
            time.sleep(0.05)
    return time.time() - start


class Cancelled(Exception):
    pass


def execute(jobs, root, logs):
    """Start every job at once; return {name: exit} as they finish. A SIGTERM kills every job's process group."""
    procs = {}
    for name, cmd in jobs:
        with open(logs / (name + '.log'), 'w') as out:
            procs[name] = (subprocess.Popen(['sh', '-c', cmd], cwd=root, stdout=out, stderr=subprocess.STDOUT, start_new_session=True), time.time())
    done = {}
    try:
        while len(done) < len(procs):
            for name, (p, t0) in procs.items():
                if name not in done and p.poll() is not None:
                    done[name] = (p.returncode, round(time.time() - t0, 2))
                    print('%-8s %s (%.1fs)' % ('PASS' if p.returncode == 0 else 'FAIL', name, done[name][1]), flush=True)
            time.sleep(0.05)
    except Cancelled:
        for p, _ in procs.values():
            if p.poll() is None:
                os.killpg(p.pid, signal.SIGKILL)
        for name, (p, t0) in procs.items():
            done.setdefault(name, (p.wait(), round(time.time() - t0, 2)))
        raise
    return done


def run(args):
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
    if '--remote' in args:
        import ci_shard
        return ci_shard.run(root, common, lambda: header(root))
    branch = (git('branch', '--show-current', cwd=root) or 'HEAD').replace('/', '_')
    pidfile = common / (branch + '.pid')
    t_start = time.time()
    wait_s = supersede(pidfile)
    pidfile.write_text(str(os.getpid()))
    cancelled = []

    def on_term(*_):
        cancelled.append(1)
        raise Cancelled()
    signal.signal(signal.SIGTERM, on_term)

    kind, selected, chosen = 'full', None, stages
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
    results, setup_s, run_s, logs = {}, 0.0, 0.0, Path(tempfile.mkdtemp(prefix='orchestra-ci-'))
    try:
        t0 = time.time()
        for i, cmd in enumerate(setup):
            results.update(execute([('setup%d' % i, cmd)], root, logs))
            if results['setup%d' % i][0]:
                break
        setup_s = time.time() - t0
        t1 = time.time()
        if not any(v[0] for v in results.values()):
            results.update(execute([(s['name'], s['cmd']) for s in chosen if s['name'] not in skipped], root, logs))
        run_s = time.time() - t1
    except Cancelled:
        pass
    finally:
        if pidfile.exists() and pidfile.read_text() == str(os.getpid()):
            pidfile.unlink()
    for name in skipped:
        print('SKIPPED  %s (requires %s)' % (name, next(s['requires'] for s in chosen if s['name'] == name)))
    failed = [n for n, v in results.items() if v[0] not in (0, 75)]
    for name in failed:
        tail = (logs / (name + '.log')).read_text(errors='replace').splitlines()[-TAIL:]
        print('--- %s (exit %d) ---\n%s' % (name, results[name][0], '\n'.join(tail)))
    if cancelled:
        code, outcome = 143, 'cancelled'
    elif failed:
        code, outcome = 1, 'red'
    elif any(v[0] == 75 for v in results.values()):
        code, outcome = 75, 'infra'
    else:
        code, outcome = 0, 'green'
    line = {**header(root), 'mode': 'local', 'kind': kind, 'skipped': skipped,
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
