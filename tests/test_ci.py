"""ci.py run: local stage runner. Tests drive the CLI in scratch git repos; stage commands are tiny shell lines."""
import json, subprocess, sys, tempfile, time, unittest
from pathlib import Path

from tests.support import ROOT, git, make_repo

CI = ROOT / 'scripts/ci.py'
FIELDS = {'ts', 'head', 'tree', 'base_tip', 'mode', 'kind', 'dirty', 'skipped', 'exit', 'outcome', 'wait_s', 'setup_s',
          'run_s', 'total_s', 'split', 'stages', 'selected', 'cost_usd'}


def ci(cwd, *args, **kw):
    return subprocess.run([sys.executable, str(CI), *args], cwd=cwd, capture_output=True, text=True, **kw)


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

    def test_unknown_subcommand_and_missing_config_exit_2(self):
        self.assertEqual(ci(self.repo, 'frobnicate').returncode, 2)
        self.assertEqual(ci(self.repo, 'run', '--full').returncode, 2)  # no .orchestra/ci.json


if __name__ == '__main__':
    unittest.main()
