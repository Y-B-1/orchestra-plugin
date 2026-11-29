"""ci.py audit and budget: percentiles, calibration, the rolling-median seam and the ratchet, through the CLI in scratch repos."""
import json, subprocess, sys, tempfile, unittest
from pathlib import Path

from tests.support import ROOT, git, make_repo

import ci_budget  # the scripts folder is on sys.path once tests.support is imported

CI = ROOT / 'scripts/ci.py'


def ci(cwd, *args):
    return subprocess.run([sys.executable, str(CI), *args], cwd=cwd, capture_output=True, text=True)


def run_line(i, total=None, outcome='green', kind='full', split=True, stage_s=10, **extra):
    total = i if total is None else total
    return {'ts': 't%d' % i, 'kind': kind, 'outcome': outcome, 'split': split, 'wait_s': 1, 'setup_s': 2, 'run_s': 10,
            'total_s': total, 'stages': {'unit': {'s': stage_s, 'exit': 0}}, **extra}


class Scratch(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = make_repo(Path(tmp.name) / 'repo')
        self.write('.orchestra/ci.json', json.dumps({'stages': [{'name': 'unit', 'cmd': 'true', 'kind': 'test'}]}))
        self.runs = self.repo / '.git/orchestra/ci/runs.jsonl'
        self.runs.parent.mkdir(parents=True)

    def write(self, name, text):
        path = self.repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)

    def log(self, lines, append=False):
        with open(self.runs, 'a' if append else 'w') as f:
            f.writelines(json.dumps(x) + '\n' for x in lines)

    def budgets(self):
        return json.loads((self.repo / '.orchestra/ci-budgets.json').read_text())


class Audit(Scratch):
    def test_percentiles_are_exact_per_outcome_and_canaries_are_ignored(self):
        # total_s 1..150: every 5th is red, every 10th plus one infra, the rest green; 10 canary lines would dominate if counted
        lines = [run_line(i, outcome='red' if i % 5 == 0 else 'infra' if i % 10 == 1 else 'green') for i in range(1, 151)]
        self.log(lines + [run_line(i, total=9999, kind='canary') for i in range(10)])
        out = ci(self.repo, 'audit', '--last', '150').stdout
        rows = {tuple(r.split()[:2]): r for r in out.splitlines()}
        self.assertIn('n=150 p50=75s p95=143s', rows[('total', 'all')])  # nearest rank: 75th and 143rd of 150
        self.assertIn('n=30 p50=75s p95=145s', rows[('total', 'red')])
        self.assertIn('n=15 p50=71s p95=141s', rows[('total', 'infra')])
        self.assertIn('target p50 60s gap +15s', rows[('total', 'all')])
        self.assertNotIn('9999', out)

    def test_stage_rows_and_unsplit_runs(self):
        self.log([run_line(i, stage_s=i) for i in range(1, 11)] + [run_line(11, split=False, stages={})])
        out = ci(self.repo, 'audit').stdout
        self.assertIn('unit', [r.split()[0] for r in out.splitlines()])
        self.assertIn('unsplit: 1', out)
        row = next(r for r in out.splitlines() if r.split()[:2] == ['unit', 'all'])
        self.assertIn('n=10 p50=5s p95=10s', row)  # the unsplit run carries no stage times


class Calibrate(Scratch):
    def test_fewer_than_twenty_runs_only_warns(self):
        self.log([run_line(i) for i in range(10)])
        r = ci(self.repo, 'budget', '--calibrate')
        self.assertEqual(r.returncode, 0)
        self.assertIn('calibrating 10/20', r.stdout)
        self.assertFalse((self.repo / '.orchestra/ci-budgets.json').exists())

    def test_calibrate_sets_then_only_lowers(self):
        self.log([run_line(i, total=200 + i) for i in range(30)])  # total p95 = 228, 1.1 x 228 rounds up to 251
        self.assertEqual(ci(self.repo, 'budget', '--calibrate').returncode, 0)
        self.assertEqual(self.budgets(), {'wait': 5, 'setup': 15, 'run': 35, 'total': 251, 'unit': 30})
        self.log([run_line(i, total=400 + i) for i in range(150)], append=True)  # much slower: no budget may rise
        ci(self.repo, 'budget', '--calibrate')
        self.assertEqual(self.budgets()['total'], 251)
        self.log([run_line(i, total=100) for i in range(150)], append=True)  # much faster: falls to the 120 s target floor
        ci(self.repo, 'budget', '--calibrate')
        self.assertEqual(self.budgets()['total'], 120)


class Over(Scratch):
    def over(self, history, current):
        self.write('.orchestra/ci-budgets.json', json.dumps({'total': 100}))
        self.log([run_line(i, total=t) for i, t in enumerate(history)])
        return ci_budget.over(run_line(99, total=current), root=self.repo)

    def test_one_slow_run_is_not_a_failure(self):
        self.assertEqual(self.over([50, 50, 50, 50], 150), [])

    def test_median_of_last_five_over_budget_fails(self):
        msgs = self.over([50, 150, 150, 150], 150)
        self.assertEqual(len(msgs), 1)
        self.assertIn('total', msgs[0])

    def test_canary_runs_do_not_count_in_the_window(self):
        self.write('.orchestra/ci-budgets.json', json.dumps({'total': 100}))
        self.log([run_line(i, total=50) for i in range(4)] + [run_line(i, total=900, kind='canary') for i in range(4)])
        self.assertEqual(ci_budget.over(run_line(99, total=150), root=self.repo), [])


class Ratchet(Scratch):
    def setUp(self):
        super().setUp()
        self.write('.orchestra/ci-budgets.json', json.dumps({'total': 100, 'unit': 30}))
        git(self.repo, 'add', '.')
        git(self.repo, 'commit', '-q', '-m', 'budgets')
        git(self.repo, 'checkout', '-q', '-b', 'feature')

    def test_a_raised_budget_needs_a_waiver_with_a_reason(self):
        self.write('.orchestra/ci-budgets.json', json.dumps({'total': 150, 'unit': 30}))
        self.assertEqual(ci(self.repo, 'budget', '--ratchet', 'main').returncode, 1)
        self.write('.orchestra/budget-waivers', 'total\n')  # no reason
        self.assertEqual(ci(self.repo, 'budget', '--ratchet', 'main').returncode, 1)
        self.write('.orchestra/budget-waivers', 'total slower shared runner, measured over 20 runs\n')
        self.assertEqual(ci(self.repo, 'budget', '--ratchet', 'main').returncode, 0)

    def test_lowering_or_keeping_budgets_passes(self):
        self.write('.orchestra/ci-budgets.json', json.dumps({'total': 90, 'unit': 30}))
        self.assertEqual(ci(self.repo, 'budget', '--ratchet', 'main').returncode, 0)


if __name__ == '__main__':
    unittest.main()
