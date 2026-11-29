"""fresh.py FILE: exit 0 when every `from: path@sha` is unchanged since sha, 1 listing the stale ones, 2 with no items."""
import subprocess, sys, tempfile, unittest
from pathlib import Path

from tests.support import ROOT, git, make_repo

FRESH = ROOT / 'scripts/fresh.py'


class FreshTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.repo = make_repo(Path(self.tmp.name) / 'repo')
        (self.repo / 'a.txt').write_text('one\n')
        (self.repo / 'b.txt').write_text('one\n')
        git(self.repo, 'add', '.')
        git(self.repo, 'commit', '-q', '-m', 'files')
        self.sha = git(self.repo, 'rev-parse', 'HEAD')

    def run_fresh(self, text):
        plan = Path(self.tmp.name) / 'plan.md'
        plan.write_text(text)
        return subprocess.run([sys.executable, str(FRESH), str(plan)], cwd=self.repo, capture_output=True, text=True)

    def test_unchanged_paths_exit_0(self):
        self.assertEqual(self.run_fresh(f'- from: a.txt@{self.sha}\n- from: b.txt@{self.sha}\n').returncode, 0)

    def test_a_path_edited_and_committed_is_listed_stale_with_exit_1(self):
        (self.repo / 'a.txt').write_text('two\n')
        git(self.repo, 'commit', '-q', '-am', 'edit a')
        p = self.run_fresh(f'- from: a.txt@{self.sha}\n- from: b.txt@{self.sha}\n')
        self.assertEqual((p.returncode, p.stdout), (1, f'stale: a.txt@{self.sha}\n'))

    def test_a_path_missing_at_the_sha_or_at_head_is_stale(self):
        git(self.repo, 'rm', '-q', 'b.txt')
        git(self.repo, 'commit', '-q', '-m', 'drop b')
        p = self.run_fresh(f'- from: no/such.py@{self.sha}\n- from: b.txt@{self.sha}\n')
        self.assertEqual((p.returncode, p.stdout), (1, f'stale: no/such.py@{self.sha}\nstale: b.txt@{self.sha}\n'))

    def test_a_file_with_no_items_exits_2(self):
        self.assertEqual(self.run_fresh('nothing listed here\n').returncode, 2)
