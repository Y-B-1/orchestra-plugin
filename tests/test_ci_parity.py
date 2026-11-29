"""scripts/check.sh is a thin wrapper over `ci.py run --full`: every check it used to run is a stage of .orchestra/ci.json."""
import json, os, re, subprocess, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PY_FOR = ROOT / 'scripts/py_for.sh'
CHECK_SH = (ROOT / 'scripts/check.sh').read_text()
STAGES = json.loads((ROOT / '.orchestra/ci.json').read_text())['stages']
# The checks scripts/check.sh ran before it became a wrapper.
FORMER_CHECKS = ['unittest-3.11', 'unittest-3.13', 'hooks-json', 'vendor-check', 'typecheck', 'validate-plugin', 'validate-marketplace']
# Commands that now live only in .orchestra/ci.json.
REMOVED = ['unittest', 'json.tool', 'vendor_check', 'tsrs', 'plugin validate']


class CiParityTest(unittest.TestCase):
    def test_every_former_check_is_a_stage(self):
        names = [s['name'] for s in STAGES]
        for name in FORMER_CHECKS:
            with self.subTest(name):
                self.assertIn(name, names)

    def test_every_stage_is_complete(self):
        for s in STAGES:
            with self.subTest(s.get('name')):
                self.assertTrue(all(isinstance(s.get(k), str) and s[k] for k in ('name', 'cmd', 'kind')))

    def test_check_sh_only_execs_ci(self):
        self.assertEqual(len(re.findall(r'^exec .*\bci\.py run --full\b', CHECK_SH, re.M)), 1)
        code = [l for l in CHECK_SH.splitlines() if not l.lstrip().startswith('#')]
        self.assertEqual(len([l for l in code if 'ci.py' in l]), 1)
        for cmd in REMOVED:
            with self.subTest(cmd):
                self.assertNotIn(cmd, CHECK_SH)


def fake(directory, name, body):
    path = Path(directory) / name
    path.write_text('#!/bin/sh\n' + body + '\n')
    path.chmod(0o755)
    return path


class PythonResolverTest(unittest.TestCase):
    """scripts/py_for.sh 3.13 ARGS: python3.13 on PATH, else the one `uv python find 3.13` names, else exit 1 (the stage requires it, so it is SKIPPED)."""
    def run_with(self, *tools):
        with tempfile.TemporaryDirectory() as d:
            for name, body in tools:
                fake(d, name, body)
            return subprocess.run(['/bin/sh', str(PY_FOR), '3.13', '-m', 'unittest', 'x'], env={'PATH': d}, capture_output=True, text=True)

    def test_python313_on_path_runs_without_uv(self):
        r = self.run_with(('python3.13', 'echo "path-python $*"'))
        self.assertEqual((r.returncode, r.stdout.strip()), (0, 'path-python -m unittest x'))

    def test_uv_finds_python313_when_it_is_not_on_path(self):
        with tempfile.TemporaryDirectory() as other:
            target = fake(other, 'cpython', 'echo "uv-python $*"')
            r = self.run_with(('uv', 'echo %s' % target))
        self.assertEqual((r.returncode, r.stdout.strip()), (0, 'uv-python -m unittest x'))

    def test_neither_exits_1_so_the_stage_is_recorded_as_skipped(self):
        r = self.run_with(('uv', 'exit 1'))
        self.assertEqual(r.returncode, 1)
        self.assertIn('not found', r.stdout + r.stderr)

    def test_no_uv_and_no_python313_exits_1(self):
        r = self.run_with()
        self.assertEqual(r.returncode, 1)


class SelectMatchesFullTest(unittest.TestCase):
    def test_narrowed_and_full_commands_resolve_python313_the_same_way(self):
        full = next(s for s in STAGES if s['name'] == 'unittest-3.13')
        narrowed = json.loads((ROOT / '.orchestra/ci-select.json').read_text())['cmds']['unittest-3.13']
        resolver = lambda cmd: re.match(r'^(.*?)\s+-m\s+unittest\b', cmd).group(1)
        self.assertEqual(resolver(narrowed), resolver(full['cmd']))
        self.assertEqual(full['requires'], 'scripts/py_for.sh 3.13 -c pass')
        self.assertIn('scripts/py_for.sh 3.13', narrowed)


if __name__ == '__main__':
    unittest.main()
