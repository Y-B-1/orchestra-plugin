"""ci.py run --full --remote: shards through a stub wrapper script (a temp file standing in for a remote runner)."""
import json, os, subprocess, sys, tempfile, unittest
from pathlib import Path
from unittest import mock

from tests.support import ROOT, git, make_repo

sys.path.insert(0, str(ROOT / 'scripts'))
CI = ROOT / 'scripts/ci.py'

# argv: -- sh -c CMD. The stub logs CMD, then behaves per $STUB/mode: ok | infra-once | infra-always | mixed | timed.
STUB = r'''#!/bin/sh
D="$STUB_DIR"
echo "start" >> "$D/events"; echo "$4" >> "$D/cmds"
case "$(cat "$D/mode")" in
  infra-once) if mkdir "$D/once" 2>/dev/null; then echo "end" >> "$D/events"; exit 75; fi ;;
  infra-always) echo "end" >> "$D/events"; exit 75 ;;
  mixed) case "$4" in *a.t*) echo "end" >> "$D/events"; exit 75;; *) echo "end" >> "$D/events"; exit 1;; esac ;;
  phased) now=$(date +%s); echo "orchestra-phase ready $((now - 4))" >&2; echo "orchestra-phase run $((now - 1))" >&2 ;;
  commit) git -C "$REPO" commit -q --allow-empty -m moved ;;
  timed) echo "orchestra-time a.t $(cat "$D/secs")" ;;
esac
sleep 0.3; echo "end" >> "$D/events"; exit 0
'''


class Shard(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.repo = make_repo(self.tmp / 'repo')
        self.stub = self.tmp / 'stub'
        self.stub.mkdir()
        runner = self.tmp / 'runner.sh'
        runner.write_text(STUB)
        runner.chmod(0o755)
        self.env = {**os.environ, 'ORCHESTRA_REMOTE_RUNNER': str(runner), 'STUB_DIR': str(self.stub), 'ORCHESTRA_SHARD_GAP_S': '0'}
        self.mode('ok')

    def mode(self, name):
        (self.stub / 'mode').write_text(name)

    def config(self, names, cmd='echo {files}', max_shards=6):
        (self.repo / '.orchestra').mkdir(exist_ok=True)
        for n in names:
            (self.repo / n).write_text('')
        conf = {'stages': [{'name': 'x', 'cmd': 'true', 'kind': 'lint'}],
                'tests': {'cmd': cmd, 'inventory': ['*.t'], 'shards': {'max': max_shards}}}
        (self.repo / '.orchestra/ci.json').write_text(json.dumps(conf))
        git(self.repo, 'add', '.')
        git(self.repo, 'commit', '-q', '-m', 'cfg')

    def ci(self, env=None):
        return subprocess.run([sys.executable, str(CI), 'run', '--full', '--remote'], cwd=self.repo, capture_output=True, text=True,
                              env=env or self.env)

    def common(self):
        return Path(self.repo, git(self.repo, 'rev-parse', '--git-common-dir')).resolve() / 'orchestra/ci'

    def line(self):
        return [json.loads(x) for x in (self.common() / 'runs.jsonl').read_text().splitlines()][-1]

    def test_a_corrupt_timings_file_is_rebuilt_not_a_crash(self):
        self.config(['a.t', 'b.t'])
        self.common().mkdir(parents=True, exist_ok=True)
        (self.common() / 'timings.json').write_text('{not json')
        r = self.ci()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        rebuilt = json.loads((self.common() / 'timings.json').read_text())
        self.assertEqual(sorted(rebuilt), ['a.t', 'b.t'])

    def test_unset_runner_is_blocked_and_runs_nothing(self):
        self.config(['a.t'])
        env = {k: v for k, v in self.env.items() if k != 'ORCHESTRA_REMOTE_RUNNER'}
        r = self.ci(env)
        self.assertEqual(r.returncode, 75)
        self.assertIn('BLOCKED: ORCHESTRA_REMOTE_RUNNER is not set', r.stderr)
        self.assertFalse((self.stub / 'cmds').exists())

    def test_a_runner_that_cannot_start_is_75(self):
        self.config(['a.t'])
        r = self.ci({**self.env, 'ORCHESTRA_REMOTE_RUNNER': str(self.tmp / 'no-such-runner')})
        self.assertEqual(r.returncode, 75, r.stdout + r.stderr)

    def test_a_crash_in_the_shard_threads_is_75_with_a_traceback(self):
        self.config(['a.t'], cmd='echo {files}\x00')
        r = self.ci()
        self.assertEqual(r.returncode, 75, r.stdout + r.stderr)
        self.assertIn('Traceback', r.stderr)

    def test_a_commit_during_the_run_leaves_no_verdict_and_the_line_names_the_start_head(self):
        self.config(['a.t'])
        start = git(self.repo, 'rev-parse', 'HEAD')
        self.mode('commit')
        r = self.ci({**self.env, 'REPO': str(self.repo)})
        self.assertEqual(r.returncode, 75, r.stdout + r.stderr)
        self.assertEqual((self.line()['outcome'], self.line()['head']), ('infra', start))

    def test_file_names_with_quotes_and_spaces_are_quoted_and_timed(self):
        import ci_shard
        names = ['tests/a b.py', 'tests/a"b$(echo x).py']
        out = subprocess.run(['sh', '-c', ci_shard.shard_cmd('echo unittest {files} >/dev/null', names)], capture_output=True, text=True)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(sorted(f for f, _ in ci_shard.TIME_RE.findall(out.stdout)), sorted(names))

    def test_every_file_runs_once_across_shards(self):
        self.config(['a.t', 'b.t', 'c.t', 'd.t', 'e.t'], max_shards=2)
        r = self.ci()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.line()['shards'], {'planned': 2, 'ran': 2, 'union_ok': True})
        ran = ' '.join((self.stub / 'cmds').read_text().split())
        self.assertEqual(sorted(w for w in ran.split() if w.endswith('.t')), ['a.t', 'b.t', 'c.t', 'd.t', 'e.t'])

    def test_no_more_wrappers_alive_than_shards_max(self):
        self.config(['a.t', 'b.t', 'c.t', 'd.t'], max_shards=2)
        self.ci()
        live = peak = 0
        for ev in (self.stub / 'events').read_text().split():
            live += 1 if ev == 'start' else -1
            peak = max(peak, live)
        self.assertEqual(peak, 2)

    def test_unittest_commands_get_one_process_per_file(self):
        self.config(['a.t', 'b.t', 'c.t'], cmd='python3 -m unittest {files}', max_shards=1)
        self.ci()
        self.assertEqual((self.stub / 'cmds').read_text().count('-m unittest'), 3)

    def test_infra_exit_is_retried_once(self):
        self.config(['a.t'])
        self.mode('infra-once')
        r = self.ci()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue(self.line()['retried_infra'])
        self.assertEqual((self.stub / 'cmds').read_text().count('a.t'), 2)

    def test_second_infra_exit_returns_75(self):
        self.config(['a.t'])
        self.mode('infra-always')
        self.assertEqual(self.ci().returncode, 75)
        self.assertEqual((self.stub / 'cmds').read_text().count('a.t'), 2)

    def test_infra_on_one_shard_and_failure_on_another_is_red(self):
        self.config(['a.t', 'b.t'])
        self.mode('mixed')
        self.assertEqual(self.ci().returncode, 1)

    def test_partition_missing_a_file_is_red_and_runs_nothing(self):
        import ci_shard
        self.config(['a.t', 'b.t'])
        with mock.patch.dict(os.environ, self.env):
            code = ci_shard.run(self.repo, self.common(), lambda: {}, plan=lambda files, w, n: [files[:1]])
        self.assertEqual(code, 1)
        self.assertEqual(self.line()['shards'], {'planned': 1, 'ran': 0, 'union_ok': False})
        self.assertFalse((self.stub / 'cmds').exists())

    def test_timings_hold_the_median_of_the_last_three_samples(self):
        self.config(['a.t'])
        self.mode('timed')
        for secs in (1, 2, 3, 10):
            (self.stub / 'secs').write_text(str(secs))
            self.assertEqual(self.ci().returncode, 0)
        timings = json.loads((self.common() / 'timings.json').read_text())
        self.assertEqual(timings['a.t']['median'], 3)
        self.assertEqual(timings['a.t']['samples'], [2, 3, 10])

    def test_phase_markers_fill_the_split_and_without_them_it_is_false(self):
        self.config(['a.t'])
        self.ci()
        self.assertFalse(self.line()['split'])
        self.mode('phased')
        self.ci()
        line = self.line()
        self.assertTrue(line['split'])
        self.assertEqual(line['setup_s'], 3)


if __name__ == '__main__':
    unittest.main()
