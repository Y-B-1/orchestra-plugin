"""ci_run: what `ci.py run` needs to run stages safely. Stages stay in ci.py's own process group, so a SIGKILL of that group
(the gate's last resort) takes them too; on SIGTERM, SIGINT or SIGHUP the handler first ignores further signals, then kills
every descendant of ci.py and raises Cancelled. Also the run-identity snapshot (head, tree, status) and the supersede pidfile."""
import hashlib, os, signal, subprocess, time
from pathlib import Path

from procs import alive

SIGNALS = [getattr(signal, n) for n in ('SIGTERM', 'SIGINT', 'SIGHUP') if hasattr(signal, n)]


class Cancelled(Exception):
    pass


def git(*args, cwd):
    r = subprocess.run(['git', *args], cwd=cwd, capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else ''


def descendants(me):
    ps = subprocess.Popen(['ps', '-ax', '-o', 'pid=,ppid=,stat='], stdout=subprocess.PIPE, text=True)
    rows = ps.communicate()[0].split('\n')
    kids, live = {}, set()
    for row in rows:
        f = row.split()
        if len(f) == 3 and f[0].isdigit() and f[1].isdigit():
            kids.setdefault(int(f[1]), []).append(int(f[0]))
            if not f[2].startswith('Z'):  # a zombie is dead; its parent reaps it
                live.add(int(f[0]))
    found, todo = [], [me]
    while todo:
        for k in kids.get(todo.pop(), []):
            found.append(k)
            todo.append(k)
    return [p for p in found if p in live and p != ps.pid]  # not the ps call that made this list


def kill_descendants():
    for _ in range(50):  # a stage that forks while it is being killed needs another pass
        victims = descendants(os.getpid())
        if not victims:
            return
        for pid in victims:
            try:
                os.kill(pid, signal.SIGKILL)
            except OSError:
                pass
        time.sleep(0.02)


def guard():
    """Turn SIGTERM, SIGINT and SIGHUP into: ignore the rest, kill every stage, raise Cancelled."""
    def on_signal(*_):
        for s in SIGNALS:
            signal.signal(s, signal.SIG_IGN)
        kill_descendants()
        raise Cancelled()
    for s in SIGNALS:
        signal.signal(s, on_signal)


def execute(jobs, root, logs):
    """Start every job at once; return {name: (exit, seconds)} as they finish. Cancelled kills every stage first."""
    procs = {}
    for name, cmd in jobs:
        with open(logs / (name + '.log'), 'w') as out:
            procs[name] = (subprocess.Popen(['sh', '-c', cmd], cwd=root, stdout=out, stderr=subprocess.STDOUT), time.time())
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
            p.kill()
        for name, (p, t0) in procs.items():
            done.setdefault(name, (p.wait(), round(time.time() - t0, 2)))
        raise
    return done


def snapshot(root):
    return {'head': git('rev-parse', 'HEAD', cwd=root), 'tree': git('rev-parse', 'HEAD^{tree}', cwd=root),
            'status': set(git('status', '--porcelain', cwd=root).splitlines())}


def moved(a, b):
    """Why two snapshots are not the same run identity, or ''. A new untracked file is allowed: stages write artifacts."""
    if (a['head'], a['tree']) != (b['head'], b['tree']):
        return 'HEAD moved from %s to %s' % (a['head'][:10], b['head'][:10])
    # paths come from split, not l[3:]: git() strips the output, so the first ' M path' line loses its leading space
    gone, tracked = a['status'] - b['status'], {l for l in b['status'] - a['status'] if not l.startswith('??')}
    if gone or tracked:
        return 'the working tree changed (%s); a stage must not rewrite tracked files' % ', '.join(sorted(l.split(None, 1)[-1] for l in gone | tracked))
    return ''


def pidfile_for(common, root):
    """One file per worktree and branch (a detached HEAD is a branch named HEAD); hashed so a/b and a_b never meet."""
    key = git('rev-parse', '--absolute-git-dir', cwd=root) + '\0' + (git('branch', '--show-current', cwd=root) or 'HEAD')
    return Path(common) / (hashlib.sha1(key.encode()).hexdigest()[:16] + '.pid')


def claim(pidfile):
    """Own the pidfile, SIGTERMing a live previous run (wait up to 10 s). os.link is atomic and carries the pid, so of two
    starts at once exactly one links and the other cancels it. Returns seconds waited."""
    start, me = time.time(), str(os.getpid())
    tmp = pidfile.with_name('%s.%s.tmp' % (pidfile.name, me))
    tmp.write_text(me)
    try:
        for _ in range(100):
            try:
                os.link(tmp, pidfile)
                return time.time() - start
            except FileExistsError:
                pass
            try:
                raw = pidfile.read_text()
            except OSError:
                continue
            old = int(raw) if raw.isdigit() else 0
            if old and alive(old) and 'ci.py' in subprocess.run(['ps', '-p', str(old), '-o', 'command='], capture_output=True, text=True).stdout:
                os.kill(old, signal.SIGTERM)
                while alive(old) and time.time() - start < 10:
                    time.sleep(0.05)
            try:
                if pidfile.read_text() == raw:
                    pidfile.unlink()
            except OSError:
                pass
        raise RuntimeError('could not take %s' % pidfile)
    finally:
        tmp.unlink()


def release(pidfile):
    try:
        if pidfile.read_text() == str(os.getpid()):
            pidfile.unlink()
    except OSError:
        pass
