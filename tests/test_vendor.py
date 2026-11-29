"""The vendored skills stay byte-identical to upstream: scripts/vendor_check.py compares them with plugins/orchestra/skills/VENDORED.json."""
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHECK = ROOT / 'scripts/vendor_check.py'
SKILLS = 'plugins/orchestra/skills'
VENDORED = ('security-audit', 'untangle-codebase', 'prune-tests')

# sha256 of VENDORED.json: any change to a vendored file or its lock line needs a visible edit here. Upstream commits:
# cloudflare/security-audit-skill c1c8a8c1471069fb0e188eeaff69b8e8db6564a8 (security-audit),
# caldoai/skills d5b68dace378219890d821adb3685538e2c69b04 (untangle-codebase, prune-tests).
LOCK_SHA256 = '1ae0e33f3bf3f091ce2b707d52a67e9b2c32c3bb0c1139d44b6c800e98a98fd8'


def run(root):
    return subprocess.run([sys.executable, str(CHECK), '--root', str(root)], capture_output=True, text=True)


class VendorCheckTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root, True)
        skills = self.root / SKILLS
        skills.mkdir(parents=True)
        for name in VENDORED:
            shutil.copytree(ROOT / SKILLS / name, skills / name)
        shutil.copy(ROOT / SKILLS / 'VENDORED.json', skills / 'VENDORED.json')
        self.skills = skills

    def test_an_untouched_copy_passes_and_prints_every_file_with_its_hash(self):
        result = run(self.root)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('5e3e96a1e438d8f35fef0a1e38f02d4f00e2bdf910401b7dfe00e6779c6dac85  security-audit/SKILL.md', result.stdout)
        self.assertIn('b4eb6b5130c38ca04532601e99d2d174cf4faa4df520b5b7ba609e8707e55761  untangle-codebase/SKILL.md', result.stdout)
        self.assertEqual(len([ln for ln in result.stdout.splitlines() if '  ' in ln]), 22)

    def test_a_flipped_byte_fails_and_names_the_file(self):
        path = self.skills / 'prune-tests/SKILL.md'
        data = bytearray(path.read_bytes())
        data[10] ^= 1
        path.write_bytes(bytes(data))
        result = run(self.root)
        self.assertEqual(result.returncode, 1)
        self.assertIn('changed: prune-tests/SKILL.md', result.stdout + result.stderr)

    def test_an_added_file_fails(self):
        (self.skills / 'security-audit/EXTRA.md').write_text('x')
        result = run(self.root)
        self.assertEqual(result.returncode, 1)
        self.assertIn('added: security-audit/EXTRA.md', result.stdout + result.stderr)

    def test_a_deleted_file_fails(self):
        (self.skills / 'security-audit/HUNTING.md').unlink()
        result = run(self.root)
        self.assertEqual(result.returncode, 1)
        self.assertIn('deleted: security-audit/HUNTING.md', result.stdout + result.stderr)

    def test_a_changed_lock_entry_fails(self):
        lock = self.skills / 'VENDORED.json'
        data = json.loads(lock.read_text())
        data['skills']['untangle-codebase']['files']['SKILL.md'] = '0' * 64
        lock.write_text(json.dumps(data))
        result = run(self.root)
        self.assertEqual(result.returncode, 1)
        self.assertIn('changed: untangle-codebase/SKILL.md', result.stdout + result.stderr)

    def test_a_missing_vendored_dir_fails(self):
        shutil.rmtree(self.skills / 'prune-tests')
        result = run(self.root)
        self.assertEqual(result.returncode, 1)
        self.assertIn('deleted: prune-tests/SKILL.md', result.stdout + result.stderr)


class RepoTest(unittest.TestCase):
    def test_the_repository_copy_matches_its_lock_and_pins_a_full_commit(self):
        result = run(ROOT)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        lock = json.loads((ROOT / SKILLS / 'VENDORED.json').read_text())
        self.assertEqual(sorted(lock['skills']), sorted(VENDORED))
        self.assertEqual(hashlib.sha256((ROOT / SKILLS / 'VENDORED.json').read_bytes()).hexdigest(), LOCK_SHA256,
                         'VENDORED.json changed: re-vendor from the upstream commits named above LOCK_SHA256 and update it')
        for name, entry in lock['skills'].items():
            self.assertRegex(entry['commit'], r'^[0-9a-f]{40}$', name)
            self.assertEqual(entry['license'], 'MIT', name)


if __name__ == '__main__':
    unittest.main()
