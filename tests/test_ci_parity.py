"""scripts/check.sh is a thin wrapper over `ci.py run --full`: every check it used to run is a stage of .orchestra/ci.json."""
import json, re, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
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


if __name__ == '__main__':
    unittest.main()
