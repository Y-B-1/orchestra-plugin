"""ci_shard: `ci.py run --full --remote`. Runs the tests of .orchestra/ci.json on a remote runner, in shards, and logs one run line.
The runner is the command in ORCHESTRA_REMOTE_RUNNER (never looked up elsewhere), called as: RUNNER -- sh -c CMD (see docs/ci.md)."""
import json, os, re, shlex, statistics, subprocess, sys, threading, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import ci_log, ci_run

GAP_ENV, MAX_SHARDS, KEEP, TAIL = 'ORCHESTRA_SHARD_GAP_S', 6, 3, 25
TIME_RE = re.compile(r'^orchestra-time (.+) ([0-9.]+)\s*$', re.M)
PHASE_RE = re.compile(r'^orchestra-phase (ready|run) ([0-9.]+)\s*$', re.M)


def partition(files, weights, n):
    """Greedy bin-packing: heaviest file first into the lightest bin. A file without a timing weighs the mean of the known ones (1 if none)."""
    known = [weights[f] for f in files if f in weights]
    default = sum(known) / len(known) if known else 1
    bins, loads = [[] for _ in range(n)], [0] * n
    for f in sorted(files, key=lambda f: (-weights.get(f, default), f)):
        i = loads.index(min(loads))
        bins[i].append(f)
        loads[i] += weights.get(f, default)
    return [b for b in bins if b]


def shard_cmd(cmd, files):
    """The shell line for one shard. A unittest-style command runs once per file so the proof that every file ran is real."""
    if 'unittest' not in cmd:
        return cmd.replace('{files}', ' '.join(shlex.quote(f) for f in files))
    parts = ['rc=0']
    for f in files:
        q = shlex.quote(f)
        parts.append('s=$(date +%%s); %s || rc=1; printf "orchestra-time %%s %%s\\n" %s "$(( $(date +%%s) - s ))"' % (cmd.replace('{files}', q), q))
    return '; '.join(parts + ['exit $rc'])


class Gate:
    """Wrapper starts are at least `gap` seconds apart."""
    def __init__(self, gap):
        self.gap, self.last, self.lock = gap, 0.0, threading.Lock()

    def wait(self):
        with self.lock:
            time.sleep(max(0.0, self.last + self.gap - time.time()))
            self.last = time.time()


def call(runner, cmd, gate, root):
    gate.wait()
    t0 = time.time()
    try:
        p = subprocess.Popen([*runner, '--', 'sh', '-c', cmd], cwd=root, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, errors='replace')
    except OSError as e:  # the runner cannot start: infrastructure, no verdict
        print('the remote runner cannot start: %s' % e, file=sys.stderr)
        return {'code': 75, 'out': '', 'err': '', 't0': t0, 't1': time.time()}
    out, err = p.communicate()
    return {'code': p.returncode, 'out': out, 'err': err, 't0': t0, 't1': time.time()}


def run_shard(runner, cmd, gate, root):
    r = call(runner, cmd, gate, root)
    if r['code'] != 75:
        return r | {'retried': False}
    return call(runner, cmd, gate, root) | {'retried': True}  # the one retry anywhere: infrastructure only


def phases(r):
    """(wait_s, setup_s, run_s) from the wrapper's stderr markers, or None without both."""
    found = dict(PHASE_RE.findall(r['err']))
    if 'ready' not in found or 'run' not in found:
        return None
    ready, go = float(found['ready']), float(found['run'])
    return max(0.0, ready - r['t0']), max(0.0, go - ready), max(0.0, r['t1'] - go)


def read_timings(path):
    """The saved per-file timings, or {} when the file is missing, unreadable or not the expected shape (it is rebuilt)."""
    try:
        data = json.loads(path.read_text())
        return {f: v for f, v in data.items() if isinstance(v, dict) and isinstance(v.get('median'), (int, float))
                and isinstance(v.get('samples'), list)}
    except (OSError, ValueError, AttributeError):
        return {}


def record_timings(path, shards, results):
    old = read_timings(path)
    for files, r in zip(shards, results):
        seen = {f: float(s) for f, s in TIME_RE.findall(r['out'])}
        for f in files:
            t = seen.get(f, round((r['t1'] - r['t0']) / len(files), 2))
            samples = (old.get(f, {}).get('samples', []) + [t])[-KEEP:]
            old[f] = {'samples': samples, 'median': statistics.median(samples)}
    path.with_suffix('.tmp').write_text(json.dumps(old, sort_keys=True, indent=1))
    path.with_suffix('.tmp').replace(path)


def run(root, common, header, snap=None, plan=partition):
    """Returns the exit code. header() gives the run line's identity fields (ts, head, tree, base_tip, dirty), taken at the
    start; snap is the start snapshot (ci_run.snapshot), and a run whose head, tree or status moved has no verdict (75)."""
    t_start = time.time()
    snap = snap or ci_run.snapshot(root)
    runner = shlex.split(os.environ.get('ORCHESTRA_REMOTE_RUNNER', ''))
    if not runner:
        print('BLOCKED: ORCHESTRA_REMOTE_RUNNER is not set', file=sys.stderr)
        return 75
    try:
        tests = json.loads((root / '.orchestra/ci.json').read_text())['tests']
        assert '{files}' in tests['cmd'] and all(isinstance(g, str) for g in tests['inventory'])
        cap = int(tests.get('shards', {}).get('max', MAX_SHARDS))
        assert cap >= 1
    except (OSError, ValueError, KeyError, TypeError, AssertionError):
        print('.orchestra/ci.json needs tests:{cmd with {files}, inventory:[glob], shards?:{max}}', file=sys.stderr)
        return 2
    files = sorted({p.relative_to(root).as_posix() for g in tests['inventory'] for p in root.glob(g) if p.is_file()})
    tpath = common / 'timings.json'
    weights = {f: v['median'] for f, v in read_timings(tpath).items()}
    shards = plan(files, weights, min(cap, len(files))) if files else []
    union_ok = bool(files) and sorted(f for s in shards for f in s) == files
    results, retried = [], False
    if union_ok:
        gate = Gate(float(os.environ.get(GAP_ENV, 6)))
        with ThreadPoolExecutor(len(shards)) as pool:
            results = list(pool.map(lambda s: run_shard(runner, shard_cmd(tests['cmd'], s), gate, root), shards))
        retried = any(r['retried'] for r in results)
    codes = [r['code'] for r in results]
    for i, r in enumerate(results):
        print('%-8s shard %d (%d files, %.1fs)' % ('PASS' if r['code'] == 0 else 'FAIL', i, len(shards[i]), r['t1'] - r['t0']), flush=True)
        if r['code'] not in (0, 75):
            print('--- shard %d (exit %d) ---\n%s' % (i, r['code'], '\n'.join((r['out'] + r['err']).splitlines()[-TAIL:])))
    if not union_ok:
        print('shards do not cover the inventory exactly once' if files else 'inventory is empty', file=sys.stderr)
    changed = ci_run.moved(snap, ci_run.snapshot(root))
    if changed:
        print('NO VERDICT: %s while the shards ran; rerun' % changed)
    code = 75 if changed else 1 if not union_ok or any(c not in (0, 75) for c in codes) else 75 if 75 in codes else 0
    split = [phases(r) for r in results]
    ok = bool(split) and all(split)
    line = {**header(), 'mode': 'remote', 'kind': 'full', 'skipped': [], 'exit': code,
            'outcome': {0: 'green', 1: 'red', 75: 'infra'}[code], 'wait_s': 0.0, 'setup_s': 0.0, 'run_s': 0.0,
            'total_s': round(time.time() - t_start, 2), 'split': ok, 'selected': None, 'cost_usd': None,
            'stages': {'tests': {'s': round(time.time() - t_start, 2), 'exit': code}}, 'retried_infra': retried,
            'shards': {'planned': len(shards), 'ran': len(results), 'union_ok': union_ok}}
    if ok:
        line.update({k: round(max(p[i] for p in split), 2) for i, k in enumerate(('wait_s', 'setup_s', 'run_s'))})
    if code == 0:
        record_timings(tpath, shards, results)
    ci_log.append(common / 'runs.jsonl', line)
    print('%s: full on remote runner, %d shards in %.1fs' % (line['outcome'].upper(), len(results), line['total_s']))
    return code
