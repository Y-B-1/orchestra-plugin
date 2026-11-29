"""Tests for the `spread` finding of `lean.py check`: a diff that is wide, or that touches files which always change together."""
import tempfile, unittest
from pathlib import Path

from tests.support import git, make_repo
import check  # noqa: E402  (tests.support put the scripts folder on sys.path)


class Spread(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.repo = make_repo(Path(self.tmp.name) / 'repo')

    def commit(self, files, msg='c'):
        for path in files:
            p = self.repo / path
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(p.read_text() + 'x\n' if p.exists() else 'x\n')
        git(self.repo, 'add', '-A')
        git(self.repo, 'commit', '-q', '-m', msg)

    def spread(self):
        return [f for f in check.check(None, cwd=self.repo)['findings'] if f['kind'] == 'spread']

    def branch(self, files):
        git(self.repo, 'switch', '-q', '-c', 'feature')
        self.commit(files)

    def test_wide_diff_names_the_skill(self):
        self.branch([f'{d}/f{i}.txt' for d in 'abcd' for i in range(4)])  # 16 files in 4 folders
        found = self.spread()
        self.assertEqual(len(found), 1)
        self.assertIn('orchestra:untangle-codebase', found[0]['message'])

    def test_below_either_width_threshold_is_quiet(self):
        self.branch([f'{d}/f{i}.txt' for d in 'abc' for i in range(6)])  # 18 files in 3 folders
        self.assertEqual(self.spread(), [])
        git(self.repo, 'switch', '-q', 'main')
        git(self.repo, 'branch', '-D', '-q', 'feature')
        self.branch([f'{d}/f{i}.txt' for d in 'abcd' for i in range(3)])  # 12 files in 4 folders
        self.assertEqual(self.spread(), [])

    def test_co_change_fires_at_five_commits(self):
        for n in range(5):
            self.commit(['core/a.py', 'core/b.py'], f'pair {n}')
        self.branch(['core/a.py', 'core/b.py'])
        self.assertEqual(len(self.spread()), 1)

    def test_co_change_below_five_commits_is_quiet(self):
        for n in range(4):
            self.commit(['core/a.py', 'core/b.py'], f'pair {n}')
        self.branch(['core/a.py', 'core/b.py'])
        self.assertEqual(self.spread(), [])


if __name__ == '__main__':
    unittest.main()
