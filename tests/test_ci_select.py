"""ci.py select, canary and ratchet: pure decisions through the CLI in scratch git repos with tiny real unittest files."""
import fnmatch, json, os, re, subprocess, sys, tempfile, unittest
from pathlib import Path

from tests.support import ROOT, git, make_repo

CI = ROOT / 'scripts/ci.py'
CONF = {'owners': [{'src': 'lib/engine.py', 'tests': ['tests/test_engine_rules.py']}], 'rerun_all': ['lib/core.py'],
        'always': ['tests/test_smoke.py'], 'ignore': ['docs/*'],
        'cmds': {'unit': sys.executable + ' -m unittest {modules}'},
        'canary': {'file': 'lib/engine.py', 'expect': 'tests/test_engine_rules.py'}}
PASSING = 'import unittest\n\nclass T(unittest.TestCase):\n    def test_ok(self):\n        self.assertTrue(True)\n'


def ci(cwd, *args, env=None):
    return subprocess.run([sys.executable, str(CI), *args], cwd=cwd, capture_output=True, text=True, env=env)


class Scratch(unittest.TestCase):
    CONFIG = CONF

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = make_repo(Path(tmp.name) / 'repo')
        for name in ('lib/engine.py', 'lib/core.py', 'lib/util.py', 'lib/old.py', 'docs/guide.md', 'tests/__init__.py'):
            self.write(name, 'X = 1\n')
        for name in ('test_util', 'test_smoke'):
            self.write('tests/%s.py' % name, PASSING)
        self.write('tests/test_engine_rules.py', 'from lib import engine\n' + PASSING)  # fails once engine.py raises on import
        self.write('.orchestra/ci-select.json', json.dumps(self.CONFIG))
        self.write('.orchestra/ci.json', json.dumps({'stages': [{'name': 'unit', 'cmd': 'true', 'kind': 'test'},
                                                               {'name': 'lint', 'cmd': 'true', 'kind': 'lint'}]}))
        git(self.repo, 'add', '.')
        git(self.repo, 'commit', '-q', '-m', 'base')
        git(self.repo, 'checkout', '-q', '-b', 'feature')

    def write(self, name, text):
        path = self.repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)

    def reconfigure(self, conf):
        """Change the selector config on main and merge it in, so the branch diff does not include the config change."""
        git(self.repo, 'checkout', '-q', 'main')
        if conf is None:
            (self.repo / '.orchestra/ci-select.json').unlink()
        else:
            self.write('.orchestra/ci-select.json', json.dumps(conf))
        git(self.repo, 'commit', '-q', '-am', 'config')
        git(self.repo, 'checkout', '-q', 'feature')
        git(self.repo, 'merge', '-q', 'main')

    def select(self, *args, env=None):
        return ci(self.repo, 'select', *args, env=env)


class Selection(Scratch):
    def test_owned_script_selects_its_test_with_the_reason(self):
        self.write('lib/engine.py', 'X = 2\n')
        r = self.select('--explain')
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn('tests/test_engine_rules.py: owner of lib/engine.py (lib/engine.py)', r.stdout)
        self.assertNotIn('test_util', r.stdout)

    def test_sibling_convention_and_changed_test_file(self):
        self.write('lib/util.py', 'X = 2\n')
        self.write('tests/test_smoke.py', PASSING + '\n')
        r = self.select('--explain')
        self.assertIn('tests/test_util.py: sibling of lib/util.py', r.stdout)
        self.assertIn('tests/test_smoke.py: changed test file; always', r.stdout)

    def test_docs_only_selects_always_only(self):
        self.write('docs/guide.md', 'changed\n')
        self.assertEqual(self.select().stdout.split(), ['tests/test_smoke.py'])

    def test_deleted_file_runs_everything(self):
        (self.repo / 'lib/old.py').unlink()
        self.assertIn('full: D lib/old.py: a deleted or renamed file', self.select().stdout)

    def test_renamed_file_runs_everything(self):
        git(self.repo, 'mv', 'lib/old.py', 'lib/older.py')
        self.assertIn('full: R100 lib/old.py -> lib/older.py', self.select().stdout)

    def test_unmapped_path_runs_everything(self):
        self.write('lib/mystery.py', 'X = 1\n')
        self.assertIn('full: lib/mystery.py is not mapped to any test', self.select().stdout)

    def test_rerun_all_glob_runs_everything(self):
        self.write('lib/core.py', 'X = 2\n')
        self.assertIn('full: lib/core.py matches rerun_all', self.select().stdout)

    def test_kill_switch_runs_everything(self):
        self.write('lib/engine.py', 'X = 2\n')
        r = self.select(env={**os.environ, 'ORCHESTRA_CI_SELECT': 'full'})
        self.assertIn('full: ORCHESTRA_CI_SELECT=full', r.stdout)

    def test_empty_selection_for_a_diff_is_never_a_green_empty_run(self):
        self.reconfigure({**CONF, 'always': []})
        self.write('docs/guide.md', 'changed\n')
        self.assertIn('full: nothing selected for a non-empty diff', self.select().stdout)

    def test_missing_config_runs_everything(self):
        self.reconfigure(None)
        self.write('lib/engine.py', 'X = 2\n')
        self.assertIn('ci-select.json is missing or invalid', self.select().stdout)

    def test_run_narrows_test_stages_and_saves_the_plan(self):
        self.reconfigure({**CONF, 'cmds': {'unit': 'echo ran {modules} > ran.txt'}})
        self.write('lib/engine.py', 'X = 3\n')
        r = ci(self.repo, 'run')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual((self.repo / 'ran.txt').read_text().split(), ['ran', 'tests.test_engine_rules', 'tests.test_smoke'])
        common = Path(self.repo, git(self.repo, 'rev-parse', '--git-common-dir')).resolve()
        plan = json.loads((common / 'orchestra/ci/plans' / (git(self.repo, 'rev-parse', 'HEAD') + '.json')).read_text())
        self.assertEqual(plan['reasons']['tests/test_smoke.py'], ['always'])
        self.assertEqual(json.loads((common / 'orchestra/ci/runs.jsonl').read_text())['selected'], {'n': 2, 'of': 2})


    def test_an_unwritable_plans_folder_does_not_change_the_verdict(self):
        self.reconfigure({**CONF, 'cmds': {'unit': 'echo ran {modules} > ran.txt'}})
        self.write('lib/engine.py', 'X = 3\n')
        common = Path(self.repo, git(self.repo, 'rev-parse', '--git-common-dir')).resolve()
        plans = common / 'orchestra/ci/plans'
        plans.parent.mkdir(parents=True, exist_ok=True)
        plans.write_text('')  # a file where the folder should be: mkdir and the write both fail
        r = ci(self.repo, 'run')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue((self.repo / 'ran.txt').exists(), 'the narrowed run still ran')


class Canary(Scratch):
    def test_passes_when_the_selector_works_and_logs_a_canary_line(self):
        r = ci(self.repo, 'canary')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        common = Path(self.repo, git(self.repo, 'rev-parse', '--git-common-dir')).resolve()
        line = json.loads((common / 'orchestra/ci/runs.jsonl').read_text().splitlines()[-1])
        self.assertEqual((line['kind'], line['outcome']), ('canary', 'green'))

    def test_fails_when_the_owners_map_is_emptied(self):
        self.write('.orchestra/ci-select.json', json.dumps({**CONF, 'owners': []}))
        git(self.repo, 'commit', '-q', '-am', 'empty owners')
        r = ci(self.repo, 'canary')
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn('FAIL mutation_selects_expected', r.stdout)

    def test_fails_when_an_unmapped_file_would_not_force_a_full_run(self):
        self.write('.orchestra/ci-select.json', json.dumps({**CONF, 'ignore': ['*']}))
        git(self.repo, 'commit', '-q', '-am', 'ignore all')
        r = ci(self.repo, 'canary')
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn('FAIL unmapped_forces_full', r.stdout)

    def test_fails_when_the_test_command_is_broken_so_the_expected_test_never_ran(self):
        self.write('.orchestra/ci-select.json', json.dumps({**CONF, 'cmds': {'unit': sys.executable + ' -m no_such_module_at_all {modules}'}}))
        git(self.repo, 'commit', '-q', '-am', 'broken command')
        r = ci(self.repo, 'canary')
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn('FAIL expected_test_passes_clean', r.stdout)

    def test_fails_when_the_expected_test_does_not_import_the_mutated_file(self):
        conf = {**CONF, 'owners': [{'src': 'lib/engine.py', 'tests': ['tests/test_util.py']}], 'canary': {'file': 'lib/engine.py', 'expect': 'tests/test_util.py'}}
        self.write('.orchestra/ci-select.json', json.dumps(conf))
        git(self.repo, 'commit', '-q', '-am', 'test that does not import the file')
        r = ci(self.repo, 'canary')
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn('FAIL expected_test_fails', r.stdout)
        self.assertIn('PASS expected_test_passes_clean', r.stdout)


class Ratchet(Scratch):
    def add_tests(self, lines):
        self.write('tests/test_big.py', 'x = 1\n' * lines)

    def test_401_added_test_lines_fail_and_an_allocation_file_passes(self):
        self.add_tests(401)
        r = ci(self.repo, 'ratchet')
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn('401 net test lines is 1 over 400', r.stderr)
        self.write('.orchestra/test-lines/feature.txt', '1\n')
        self.assertEqual(ci(self.repo, 'ratchet').returncode, 0)

    def test_400_added_lines_pass_and_deleted_lines_offset(self):
        self.add_tests(400)
        self.assertEqual(ci(self.repo, 'ratchet').returncode, 0)
        self.write('tests/test_extra.py', 'y = 1\n' * 10)
        (self.repo / 'tests/test_util.py').write_text('')  # 5 lines removed: net 405
        self.assertEqual(ci(self.repo, 'ratchet').returncode, 1)

    def test_allocation_smaller_than_the_excess_fails_and_source_lines_do_not_count(self):
        self.add_tests(410)
        self.write('lib/big.py', 'z = 1\n' * 900)
        self.write('.orchestra/test-lines/feature.txt', '9\n')
        self.assertEqual(ci(self.repo, 'ratchet').returncode, 1)
        self.write('.orchestra/test-lines/feature.txt', '10\n')
        self.assertEqual(ci(self.repo, 'ratchet').returncode, 0)


class RepoOwners(unittest.TestCase):
    """The repo's own .orchestra/ci-select.json: a change to a CI or gate script selects every test that drives it."""
    REPO = ROOT.parents[1]
    OWNERS = json.loads((REPO / '.orchestra/ci-select.json').read_text())['owners']
    SCRIPTS = sorted(p.stem for p in (ROOT / 'scripts').glob('*.py') if re.match(r'(ci|ci_\w+|check|gate\w*)$', p.stem))

    def selected_for(self, stem):
        path = 'plugins/orchestra/scripts/%s.py' % stem
        return {t for r in self.OWNERS if fnmatch.fnmatchcase(path, r['src']) for t in r['tests']}

    def test_every_ci_and_gate_script_has_an_owner_entry_or_a_sibling_test(self):
        self.assertIn('ci_audit', self.SCRIPTS)
        for stem in self.SCRIPTS:
            with self.subTest(stem):
                self.assertTrue(self.selected_for(stem) or (self.REPO / ('tests/test_%s.py' % stem)).is_file(), stem)

    def test_every_test_that_drives_a_script_is_selected_when_the_script_changes(self):
        for stem in self.SCRIPTS:
            drivers = {'tests/' + t.name for t in (self.REPO / 'tests').glob('test_*.py') if t.name != 'test_layout.py'
                       and re.search(r'(?<![\w/])%s\.py\b|^\s*(import|from) %s\b|^import .*\b%s\b' % (stem, stem, stem), t.read_text(), re.M)}
            with self.subTest(stem):
                self.assertEqual(sorted(drivers - self.selected_for(stem)), [])


if __name__ == '__main__':
    unittest.main()
