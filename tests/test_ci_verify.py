"""ci.py verify and ci.py doctor: tests drive the CLI in scratch git repos with a bare repo as the remote."""
import json, os, stat, subprocess, sys, tempfile, unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from tests.support import ROOT, git, make_repo

CI = ROOT / 'scripts/ci.py'
LEAN = ROOT / 'scripts/lean.py'


def run(cwd, *cmd, env=None):
    return subprocess.run(list(cmd), cwd=cwd, capture_output=True, text=True, env={**os.environ, **(env or {})})


def ci(cwd, *args, env=None):
    return run(cwd, sys.executable, str(CI), *args, env=env)


class Case(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.repo = make_repo(self.tmp / 'repo', origin=True)
        self.config([{'name': 'ok', 'cmd': 'true', 'kind': 'test'}])
        git(self.repo, 'push', '-q', 'origin', 'main')
        git(self.repo, 'checkout', '-q', '-b', 'feat')
        self.commit('a.txt')

    def config(self, stages, **extra):
        (self.repo / '.orchestra').mkdir(exist_ok=True)
        (self.repo / '.orchestra/ci.json').write_text(json.dumps({'stages': stages, **extra}))
        git(self.repo, 'add', '.orchestra')
        git(self.repo, 'commit', '-q', '-m', 'ci config')

    def commit(self, name):
        (self.repo / name).write_text(name)
        git(self.repo, 'add', name)
        git(self.repo, 'commit', '-q', '-m', name)

    def green_full(self):
        """The real flow: a gate unit run that wraps a full ci.py run, plus the e2e skip a repo with no e2e records."""
        run(self.repo, sys.executable, str(LEAN), 'gate', 'skip', 'e2e', 'no e2e here')
        r = run(self.repo, sys.executable, str(LEAN), 'gate', 'unit', '--full', '--', sys.executable, str(CI), 'run', '--full')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def log(self):
        return Path(self.repo, git(self.repo, 'rev-parse', '--git-common-dir')).resolve() / 'orchestra/ci/runs.jsonl'

    def append(self, **over):
        """A run line copied from the last real one with fields replaced (None deletes the field)."""
        line = json.loads(self.log().read_text().splitlines()[-1])
        line.update(over)
        with self.log().open('a') as f:
            f.write(json.dumps({k: v for k, v in line.items() if v is not None}) + '\n')

    def verify(self, *args, env=None):
        return ci(self.repo, 'verify', *args, env=env)

    def assert_red(self, r, reason):
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn(reason, r.stdout + r.stderr)


class Verify(Case):
    def test_green_full_run_verifies(self):
        self.green_full()
        r = self.verify()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_no_run_for_head_is_red(self):
        self.assert_red(self.verify(), 'no full run')

    def test_commit_after_the_run_is_red(self):
        self.green_full()
        self.commit('b.txt')
        self.assert_red(self.verify(), 'no full run')

    def test_tree_differing_is_red(self):
        self.green_full()
        self.append(tree='0' * 40)
        self.assert_red(self.verify(), 'tree differs')

    def test_origin_moved_is_red(self):
        self.green_full()
        other = self.tmp / 'other'
        git(self.tmp, 'clone', '-q', str(self.tmp / 'origin.git'), str(other))
        git(other, 'config', 'user.email', 't@example.com')
        git(other, 'config', 'user.name', 'T')
        (other / 'm.txt').write_text('m')
        git(other, 'add', 'm.txt')
        git(other, 'commit', '-q', '-m', 'moved')
        git(other, 'push', '-q', 'origin', 'main')
        self.assert_red(self.verify(), 'main moved: rerun')

    def test_shard_union_not_ok_is_red(self):
        self.green_full()
        self.append(shards={'union_ok': False})
        self.assert_red(self.verify(), 'shards')

    def test_infra_run_is_not_a_proof(self):
        self.config([{'name': 'flaky', 'cmd': 'exit 75', 'kind': 'test'}])
        self.assertEqual(ci(self.repo, 'run', '--full').returncode, 75)
        self.assert_red(self.verify(), 'no full run')

    def test_a_later_red_run_for_head_voids_the_green(self):
        self.green_full()
        self.append(exit=1, outcome='red')
        self.assert_red(self.verify(), 'latest full run')

    def test_a_later_infra_run_for_head_does_not_void_the_green(self):
        self.green_full()
        self.append(exit=75, outcome='infra')
        r = self.verify()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_dirty_line_is_red(self):
        self.green_full()
        self.append(dirty=True)
        self.assert_red(self.verify(), 'dirty')

    def test_skipped_stages_are_red(self):
        self.green_full()
        self.append(skipped=['typecheck'])
        self.assert_red(self.verify(), 'skipped stages')

    def test_unreachable_remote_is_75(self):
        self.green_full()
        git(self.repo, 'remote', 'set-url', 'origin', str(self.tmp / 'gone.git'))
        self.assertEqual(self.verify().returncode, 75)

    def test_push_accepts_any_green_line_for_head(self):
        self.commit('c.txt')
        git(self.repo, 'remote', 'set-url', 'origin', str(self.tmp / 'gone.git'))
        self.assertEqual(self.verify('--push').returncode, 1)
        ci(self.repo, 'run', '--select')
        r = self.verify('--push')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_push_counts_only_clean_select_or_full_lines_of_this_tree(self):
        ci(self.repo, 'run', '--select')
        good = json.loads(self.log().read_text().splitlines()[-1])
        for field, value in (('kind', 'canary'), ('dirty', True), ('tree', '0' * 40)):
            with self.subTest(field):
                self.log().write_text(json.dumps({**good, field: value}) + '\n')
                self.assert_red(self.verify('--push'), 'no green run')
        self.log().write_text(json.dumps(good) + '\n')
        self.assertEqual(self.verify('--push').returncode, 0)

    def test_a_green_remote_line_after_a_local_proof_does_not_revoke_it(self):
        self.green_full()
        self.append(mode='remote')
        r = self.verify()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_a_remote_line_alone_is_not_a_proof(self):
        self.green_full()
        lines = self.log().read_text().splitlines()
        self.log().write_text('\n'.join(json.dumps({**json.loads(l), 'mode': 'remote'}) for l in lines) + '\n')
        self.assert_red(self.verify(), 'remote')

    def test_a_red_remote_line_after_a_local_proof_still_voids_it(self):
        self.green_full()
        self.append(mode='remote', exit=1, outcome='red')
        self.assert_red(self.verify(), 'red')

    def test_push_does_not_count_a_remote_line(self):
        self.green_full()
        lines = self.log().read_text().splitlines()
        self.log().write_text('\n'.join(json.dumps({**json.loads(l), 'mode': 'remote'}) for l in lines) + '\n')
        self.assert_red(self.verify('--push'), 'no green run')

    def test_old_canary_only_warns(self):
        self.green_full()
        old = (datetime.now(timezone.utc) - timedelta(days=8)).strftime('%Y-%m-%dT%H:%M:%SZ')
        self.append(kind='canary', ts=old, head='f' * 40)
        r = self.verify()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('canary', r.stdout + r.stderr)

    def test_merge_prints_the_command_and_checks_the_pr_head(self):
        self.green_full()
        sha = git(self.repo, 'rev-parse', 'HEAD')
        bindir = self.tmp / 'bin'
        bindir.mkdir()
        gh = bindir / 'gh'
        gh.write_text('#!/bin/sh\necho "$GH_HEAD"\n')
        gh.chmod(gh.stat().st_mode | stat.S_IXUSR)
        path = str(bindir) + os.pathsep + os.environ['PATH']
        r = self.verify('--merge', '--pr', '7', env={'PATH': path, 'GH_HEAD': sha})
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('gh pr merge 7 --merge --match-head-commit ' + sha, r.stdout)
        self.assert_red(self.verify('--merge', '--pr', '7', env={'PATH': path, 'GH_HEAD': 'a' * 40}), 'PR head')


class Doctor(Case):
    def test_clean_repo_has_no_gap(self):
        r = ci(self.repo, 'doctor')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('ok   config', r.stdout)

    def test_hook_without_stash_none_is_a_gap(self):
        (self.repo / 'hk.pkl').write_text('hooks {\n  ["pre-commit"] {\n    steps {}\n  }\n}\n')
        r = ci(self.repo, 'doctor')
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn('gap  hk.pkl', r.stdout)

    def test_hook_with_stash_none_is_ok(self):
        (self.repo / 'hk.pkl').write_text('hooks {\n  ["pre-commit"] {\n    stash = "none"\n  }\n}\n')
        self.assertEqual(ci(self.repo, 'doctor').returncode, 0)

    def test_a_command_built_by_the_shell_is_not_a_gap(self):
        self.config([{'name': 'sub', 'cmd': '$(command -v python3 || echo python3) -c pass', 'kind': 'test'}])
        r = ci(self.repo, 'doctor')
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertNotIn('gap  stage sub', r.stdout)

    def test_unresolvable_stage_command_is_a_gap(self):
        self.config([{'name': 'x', 'cmd': 'no-such-tool-xyz --go', 'kind': 'lint'}])
        r = ci(self.repo, 'doctor')
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn('gap  stage x', r.stdout)

    def test_remote_runner_unset_is_a_gap(self):
        self.config([{'name': 'ok', 'cmd': 'true', 'kind': 'test'}], remote=True)
        env = {k: v for k, v in os.environ.items() if k != 'ORCHESTRA_REMOTE_RUNNER'}
        r = subprocess.run([sys.executable, str(CI), 'doctor'], cwd=self.repo, capture_output=True, text=True, env=env)
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn('gap  remote', r.stdout)


if __name__ == '__main__':
    unittest.main()
