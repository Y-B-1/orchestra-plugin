"""ci.py run: local stage runner. Tests drive the CLI in scratch git repos; stage commands are tiny shell lines."""
import json, os, random, signal, subprocess, sys, tempfile, time, unittest
from pathlib import Path
from unittest import mock

from tests.support import ROOT, git, make_repo

CI = ROOT / 'scripts/ci.py'
FIELDS = {'ts', 'head', 'tree', 'base_tip', 'mode', 'kind', 'dirty', 'skipped', 'exit', 'outcome', 'wait_s', 'setup_s',
          'run_s', 'total_s', 'split', 'stages', 'selected', 'cost_usd'}


def ci(cwd, *args, **kw):
    return subprocess.run([sys.executable, str(CI), *args], cwd=cwd, capture_output=True, text=True, **kw)


sys.path.insert(0, str(ROOT / 'scripts'))
import ci as ci_module, ci_run  # noqa: E402


class KillAndRequires(unittest.TestCase):
    def test_killing_descendants_stops_after_one_pass_and_signals_only_them(self):
        child = subprocess.Popen(['sleep', '30'])
        self.addCleanup(child.wait)
        sent = []
        real = os.kill
        def record(pid, sig):
            sent.append(pid)
            return real(pid, sig)
        started = time.time()
        with mock.patch.object(ci_run.os, 'kill', record):
            ci_run.kill_descendants()
        self.assertEqual(sent, [child.pid])
        self.assertLess(time.time() - started, 1.0)

    def test_a_requires_path_with_a_space_is_a_path_not_a_command(self):
        with tempfile.TemporaryDirectory() as d:
            Path(d, 'my tool').write_text('x')
            self.assertTrue(ci_module.met('my tool', Path(d)))
            self.assertFalse(ci_module.met('no such tool', Path(d)))

    def test_a_requires_command_that_hangs_times_out_as_unmet(self):
        started = time.time()
        with mock.patch.object(ci_module, 'REQUIRES_TIMEOUT', 0.3):
            self.assertFalse(ci_module.met('sleep 30 x', Path('.')))
        self.assertLess(time.time() - started, 5)

    def test_a_stage_that_rewrites_a_tracked_file_names_it(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        repo = make_repo(Path(tmp.name) / 'repo')
        Path(repo, '.orchestra').mkdir()
        Path(repo, '.orchestra/ci.json').write_text(json.dumps({'stages': [{'name': 'w', 'cmd': 'echo changed > lock.txt', 'kind': 'build'}]}))
        Path(repo, 'lock.txt').write_text('a\n')
        git(repo, 'add', '-A'); git(repo, 'commit', '-q', '-m', 'c')
        r = ci(repo, 'run', '--full')
        self.assertEqual(r.returncode, 75, r.stdout + r.stderr)
        self.assertIn('lock.txt', r.stdout + r.stderr)


class CiRun(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = make_repo(Path(tmp.name) / 'repo')

    def config(self, stages, setup=()):
        (self.repo / '.orchestra').mkdir(exist_ok=True)
        (self.repo / '.orchestra/ci.json').write_text(json.dumps({'stages': stages, 'setup': list(setup)}))
        git(self.repo, 'add', '.orchestra')
        git(self.repo, 'commit', '-q', '-m', 'ci config')

    def lines(self):
        common = Path(self.repo, git(self.repo, 'rev-parse', '--git-common-dir')).resolve()
        return [json.loads(x) for x in (common / 'orchestra/ci/runs.jsonl').read_text().splitlines()]

    def test_stages_run_concurrently(self):
        wait = 'for i in $(seq 100); do [ -f b.done ] && exit 0; sleep 0.1; done; exit 9'
        self.config([{'name': 'a', 'cmd': wait, 'kind': 'test'}, {'name': 'b', 'cmd': 'touch b.done', 'kind': 'test'}])
        r = ci(self.repo, 'run', '--full')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_every_failure_is_listed(self):
        self.config([{'name': 'one', 'cmd': 'echo boom1; exit 1', 'kind': 'lint'},
                     {'name': 'two', 'cmd': 'exit 3', 'kind': 'test'}, {'name': 'fine', 'cmd': 'true', 'kind': 'build'}])
        r = ci(self.repo, 'run', '--full')
        self.assertEqual(r.returncode, 1)
        self.assertIn('FAIL     one', r.stdout)
        self.assertIn('FAIL     two', r.stdout)
        self.assertIn('PASS     fine', r.stdout)
        self.assertEqual(self.lines()[0]['outcome'], 'red')

    def test_missing_requires_is_skipped_never_green(self):
        self.config([{'name': 'ts', 'cmd': 'exit 1', 'kind': 'typecheck', 'requires': 'node_modules/.bin/nope'},
                     {'name': 'tool', 'cmd': 'exit 1', 'kind': 'build', 'requires': 'no-such-command-xyz'}])
        r = ci(self.repo, 'run', '--full')
        self.assertIn('SKIPPED  ts', r.stdout)
        self.assertNotIn('PASS     ts', r.stdout)
        line = self.lines()[0]
        self.assertEqual(line['skipped'], ['ts', 'tool'])
        self.assertIsNone(line['stages']['ts']['exit'])

    def test_a_requires_command_decides_the_skip(self):
        self.config([{'name': 'yes', 'cmd': 'true', 'kind': 'test', 'requires': 'true --check'},
                     {'name': 'no', 'cmd': 'exit 1', 'kind': 'test', 'requires': 'false --check'}])
        r = ci(self.repo, 'run', '--full')
        self.assertIn('PASS     yes', r.stdout)
        self.assertIn('SKIPPED  no', r.stdout)
        self.assertEqual(self.lines()[0]['skipped'], ['no'])

    def test_one_line_per_run_with_every_field(self):
        self.config([{'name': 'ok', 'cmd': 'true', 'kind': 'test'}], setup=['true'])
        ci(self.repo, 'run', '--full')
        (self.repo / 'dirty.txt').write_text('x')
        ci(self.repo, 'run', '--select')
        first, second = self.lines()
        self.assertEqual(set(first), FIELDS)
        self.assertEqual(first['head'], git(self.repo, 'rev-parse', 'HEAD'))
        self.assertEqual(first['tree'], git(self.repo, 'rev-parse', 'HEAD^{tree}'))
        self.assertEqual((first['mode'], first['kind'], first['dirty'], first['exit'], first['outcome'], first['split']),
                         ('local', 'full', False, 0, 'green', True))
        self.assertEqual(first['stages']['ok']['exit'], 0)
        self.assertIsNone(first['selected'])
        self.assertTrue(second['dirty'])
        self.assertEqual(second['kind'], 'full')  # no selector installed: --select falls back to a full run
        self.assertIn('falling back to a full run', ci(self.repo, 'run', '--select').stdout)

    def test_second_run_on_the_branch_cancels_the_first(self):
        hold = 'if [ -f second ]; then exit 0; fi; touch started; while [ ! -f never ]; do sleep 0.1; done'
        self.config([{'name': 'hold', 'cmd': hold, 'kind': 'test'}])
        first = subprocess.Popen([sys.executable, str(CI), 'run', '--full'], cwd=self.repo, stdout=subprocess.PIPE, text=True)
        self.addCleanup(first.stdout.close)
        self.addCleanup(first.kill)
        for _ in range(100):
            if (self.repo / 'started').exists():
                break
            time.sleep(0.1)
        self.assertTrue((self.repo / 'started').exists())
        (self.repo / 'second').write_text('')
        self.assertEqual(ci(self.repo, 'run', '--full').returncode, 0)
        first.wait(timeout=20)
        self.assertEqual(first.returncode, 143)
        self.assertEqual([x['outcome'] for x in self.lines()], ['cancelled', 'green'])

    def start(self, cwd=None, *args):
        """ci.py run --full in the background (its own session, as under the gate)."""
        p = subprocess.Popen([sys.executable, str(CI), 'run', '--full', *args], cwd=cwd or self.repo, stdout=subprocess.PIPE,
                             stderr=subprocess.PIPE, text=True, start_new_session=True)
        self.addCleanup(p.stdout.close)
        self.addCleanup(p.stderr.close)
        self.addCleanup(lambda: p.poll() is None and os.killpg(p.pid, signal.SIGKILL))
        return p

    def wait_for(self, path, secs=10):
        for _ in range(int(secs * 20)):
            if Path(path).exists():
                return
            time.sleep(0.05)
        self.fail('%s never appeared' % path)

    def test_a_commit_during_the_run_leaves_no_verdict(self):
        self.config([{'name': 'hold', 'cmd': 'touch started; while [ ! -f go ]; do sleep 0.1; done', 'kind': 'test'}])
        start = git(self.repo, 'rev-parse', 'HEAD')
        p = self.start()
        self.wait_for(self.repo / 'started')
        (self.repo / 'bad').write_text('x')
        git(self.repo, 'add', 'bad')
        git(self.repo, 'commit', '-q', '-m', 'bad')
        (self.repo / 'go').write_text('')
        out, err = p.communicate(timeout=20)
        self.assertEqual(p.returncode, 75, out + err)
        self.assertIn('moved', out)
        self.assertEqual([(x['outcome'], x['head']) for x in self.lines()], [('infra', start)])

    def test_a_tree_cleaned_during_the_run_leaves_no_verdict(self):
        self.config([{'name': 'hold', 'cmd': 'touch started; while [ ! -f go ]; do sleep 0.1; done', 'kind': 'test'}])
        (self.repo / '.orchestra/ci.json').write_text((self.repo / '.orchestra/ci.json').read_text() + '\n')  # a tracked edit
        p = self.start()
        self.wait_for(self.repo / 'started')
        git(self.repo, 'checkout', '-q', '--', '.orchestra/ci.json')
        (self.repo / 'go').write_text('')
        self.assertEqual(p.wait(timeout=20), 75)
        line = self.lines()[0]
        self.assertEqual((line['outcome'], line['dirty']), ('infra', True))

    def test_an_unexpected_exception_is_75_with_a_traceback(self):
        self.config([{'name': 'nul', 'cmd': 'echo a\x00b', 'kind': 'test'}])
        r = ci(self.repo, 'run', '--full')
        self.assertEqual(r.returncode, 75, r.stdout + r.stderr)
        self.assertIn('Traceback', r.stderr)

    def ps_has(self, marker):
        return marker in subprocess.run(['ps', '-ax', '-o', 'command='], capture_output=True, text=True).stdout

    def stage_dies_with(self, how):
        marker = 'sleep 3%07d' % random.randrange(10 ** 7)
        self.config([{'name': 'long', 'cmd': marker, 'kind': 'test'}])
        self.addCleanup(subprocess.run, ['pkill', '-f', marker])
        p = self.start()
        for _ in range(200):
            if self.ps_has(marker):
                break
            time.sleep(0.05)
        self.assertTrue(self.ps_has(marker), 'the stage never started')
        how(p)
        p.wait(timeout=20)
        for _ in range(100):
            if not self.ps_has(marker):
                return
            time.sleep(0.05)
        self.fail('the stage outlived ci.py')

    def test_stages_die_with_ci_on_sigterm(self):
        self.stage_dies_with(lambda p: p.send_signal(signal.SIGTERM))

    def test_stages_die_with_ci_on_sigint(self):
        self.stage_dies_with(lambda p: p.send_signal(signal.SIGINT))

    def test_stages_die_with_ci_on_sighup(self):
        self.stage_dies_with(lambda p: p.send_signal(signal.SIGHUP))

    def test_stages_die_when_the_gate_kills_the_process_group(self):
        self.stage_dies_with(lambda p: os.killpg(p.pid, signal.SIGKILL))

    def worktree(self, name, *args):
        path = self.repo.parent / name
        git(self.repo, 'worktree', 'add', '-q', *args, str(path))
        return path

    def test_runs_in_other_worktrees_do_not_supersede_each_other(self):
        hold = 'if [ -f quick ]; then exit 0; fi; touch started; while [ ! -f never ]; do sleep 0.1; done'
        self.config([{'name': 'hold', 'cmd': hold, 'kind': 'test'}])
        for first, second in ((('--detach',), ('--detach',)), (('-b', 'a/b'), ('-b', 'a_b'))):
            with self.subTest(first):
                one = self.worktree('one' + first[-1][-1], *first, *(['--detach'] if first == ('--detach',) else []))
                two = self.worktree('two' + second[-1][-1], *second, *(['--detach'] if second == ('--detach',) else []))
                p = self.start(one)
                self.wait_for(one / 'started')
                (two / 'quick').write_text('')
                self.assertEqual(ci(two, 'run', '--full').returncode, 0)
                self.assertIsNone(p.poll(), 'the run in the other worktree was cancelled')
                os.killpg(p.pid, signal.SIGKILL)
                p.wait()

    def test_two_runs_started_together_cancel_exactly_one(self):
        self.config([{'name': 'nap', 'cmd': 'sleep 3', 'kind': 'test'}])
        a, b = self.start(), self.start()
        self.assertEqual(sorted([a.wait(timeout=30), b.wait(timeout=30)]), [0, 143])

    def test_unknown_subcommand_and_missing_config_exit_2(self):
        self.assertEqual(ci(self.repo, 'frobnicate').returncode, 2)
        self.assertEqual(ci(self.repo, 'run', '--full').returncode, 2)  # no .orchestra/ci.json


if __name__ == '__main__':
    unittest.main()
