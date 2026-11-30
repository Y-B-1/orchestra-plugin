"""Tests for a remote runner wrapper behind the gate (scripts/gate.py, gate_scope.py, e2e_checks.py): exit 75, the e2e refusal and the report dir."""
import json, os, stat, subprocess, sys, tempfile, unittest
from pathlib import Path

from tests.support import LEAN, git, make_repo
import e2e_checks

REPORT = json.dumps({'run': {'results': [{'selected': True}] * 3}})
SCOPED = ['e2e', 'run', '--changed-since', 'origin/main']


class GateWrapperTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.cwd = str(Path(self.tmp.name).resolve() / 'repo')
        make_repo(self.cwd)
        git(self.cwd, 'checkout', '-q', '-b', 'work')
        git(self.cwd, 'commit', '-q', '--allow-empty', '-m', 'c')

    def gate(self, *args):
        env = {k: v for k, v in os.environ.items() if k not in ('ORCHESTRA_E2E_FULL', 'ORCHESTRA_REPORT_DIR')}
        return subprocess.run([sys.executable, str(LEAN), 'gate', *args], cwd=self.cwd, capture_output=True, text=True, env=env)

    def wrapper(self, body):
        path = Path(self.tmp.name) / 'wrap.sh'
        path.write_text('#!/bin/sh\nshift\n' + body)  # the first argument is a snapshot id the stub ignores
        path.chmod(path.stat().st_mode | stat.S_IEXEC)
        return str(path)

    def test_exit_75_leaves_no_run_and_no_full_record(self):
        self.assertEqual(self.gate('unit', '--full', '--', 'sh', '-c', 'exit 75').returncode, 75)
        self.assertEqual(self.gate('unit', '--full', '--', 'true').returncode, 0)
        self.assertEqual(self.gate('skip', 'e2e', 'no e2e runner').returncode, 0)  # status also asks for e2e
        self.assertEqual(self.gate('status').returncode, 0)

    def test_the_filters_refusal_fires_behind_a_wrapper(self):
        (Path(self.cwd) / 'e2e.config.ts').write_text('export default {}')
        r = self.gate('e2e', '--', self.wrapper('exit 0'), 'SNAP', *SCOPED)
        self.assertEqual(r.returncode, 3, r.stderr)
        self.assertIn('no `filters`', r.stderr)

    def run_scoped(self, body, *, wrapped=True):
        (Path(self.cwd) / 'e2e.config.ts').write_text('export default { filters: [] }')
        cmd = [self.wrapper(body), 'SNAP', *SCOPED] if wrapped else SCOPED
        return self.gate('e2e', '--', *cmd)

    def test_a_report_in_the_report_dir_gives_the_left_out_note(self):
        r = self.run_scoped(f"echo '{REPORT}' > \"$ORCHESTRA_REPORT_DIR/report.json\"")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn('left out no test (3 of 3 ran)', r.stderr)
        self.assertEqual(self.gate('status').stdout.count('left out no test (3 of 3 ran)'), 1)

    def test_a_wrapper_that_returns_no_report_says_so(self):
        r = self.run_scoped('exit 0')
        self.assertIn('gate: the wrapper returned no report.json; the left-out check did not run', r.stderr)

    def test_a_plain_run_gets_no_wrapper_note(self):
        bin_dir = Path(self.tmp.name) / 'bin'
        bin_dir.mkdir()
        (bin_dir / 'e2e').write_text('#!/bin/sh\nexit 0\n')
        (bin_dir / 'e2e').chmod(0o755)
        os.environ['PATH'], old = f"{bin_dir}{os.pathsep}{os.environ['PATH']}", os.environ['PATH']
        self.addCleanup(os.environ.__setitem__, 'PATH', old)
        r = self.run_scoped('', wrapped=False)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn('wrapper', r.stderr)


class FreshReportTest(unittest.TestCase):
    """Linux stamps a file's mtime from a clock a few milliseconds behind time.time(), so a report written right after the run started can look older than `since`."""

    def report_aged(self, seconds_before_since):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        report, since = Path(d.name) / 'report.json', 1_000_000.0
        report.write_text(REPORT)
        os.utime(report, (since - seconds_before_since, since - seconds_before_since))
        os.environ['ORCHESTRA_REPORT_DIR'] = d.name
        self.addCleanup(os.environ.pop, 'ORCHESTRA_REPORT_DIR', None)
        return e2e_checks.fresh_report(['e2e', 'run'], d.name, since)

    def test_a_report_stamped_a_few_milliseconds_early_counts_as_fresh(self):
        self.assertIsNotNone(self.report_aged(0.003))

    def test_a_report_from_an_earlier_run_still_counts_as_stale(self):
        self.assertIsNone(self.report_aged(2.0))


if __name__ == '__main__':
    unittest.main()
