"""stats.py: per-agent-type count, wall time and tokens from a session's subagent transcripts."""
import io, json, os, tempfile, unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

from tests import support  # puts the scripts folder on sys.path

stats = __import__('stats')


def usage(i, o, w, r):
    return {'input_tokens': i, 'output_tokens': o, 'cache_creation_input_tokens': w, 'cache_read_input_tokens': r}


def row(ts, mid=None, use=None):
    message = {'id': mid, 'usage': use} if mid else {}
    return {'type': 'assistant' if mid else 'user', 'timestamp': f'2026-01-01T00:{ts}Z', 'message': message}


class StatsTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        config = Path(tmp.name)
        patch = mock.patch.dict(os.environ, {'CLAUDE_CONFIG_DIR': str(config)})
        patch.start()
        self.addCleanup(patch.stop)
        self.project = config / 'projects' / '-repo'
        self.folder = self.project / 's1' / 'subagents' / 'workflows' / 'w1'
        self.folder.mkdir(parents=True)
        (self.project / 's1.jsonl').write_text('{}\n')

    def agent(self, name, kind, *rows, raw=None):
        (self.folder / f'agent-{name}.meta.json').write_text(json.dumps({'agentType': kind}))
        (self.folder / f'agent-{name}.jsonl').write_text(raw if raw is not None else ''.join(json.dumps(r) + '\n' for r in rows))

    def run_stats(self, *args):
        out = io.StringIO()
        with redirect_stdout(out):
            code = stats.main(['--session', 's1', *args])
        return code, out.getvalue()

    def test_one_line_per_agent_type_and_json(self):
        self.agent('a', 'orchestra:builder', row('00:00'), row('00:30', 'm1', usage(10, 5, 100, 1000)))
        self.agent('b', 'orchestra:builder', row('01:00'), row('01:40', 'm2', usage(1, 2, 3, 4)))
        self.agent('c', 'orchestra:reviewer', row('02:00'), row('02:05', 'm3', usage(7, 8, 9, 10)))
        code, text = self.run_stats()
        self.assertEqual(code, 0)
        self.assertEqual(text.splitlines(), [
            'orchestra:builder count=2 time=70s in=11 out=7 cache_write=103 cache_read=1004',
            'orchestra:reviewer count=1 time=5s in=7 out=8 cache_write=9 cache_read=10'])
        data = json.loads(self.run_stats('--json')[1])
        self.assertEqual(data['agents']['orchestra:builder'],
                         {'count': 2, 'seconds': 70, 'input': 11, 'output': 7, 'cache_write': 103, 'cache_read': 1004})
        self.assertEqual(data['skipped'], 0)

    def test_streamed_message_id_counts_once(self):
        self.agent('a', 'x', row('00:00'), row('00:01', 'm1', usage(1, 2, 3, 4)), row('00:02', 'm1', usage(1, 9, 3, 4)))
        self.assertIn('in=1 out=9 cache_write=3 cache_read=4', self.run_stats()[1])

    def test_corrupt_file_is_skipped_and_reported(self):
        self.agent('a', 'x', row('00:00'), row('00:10', 'm1', usage(1, 1, 1, 1)))
        self.agent('bad', 'x', raw='not json at all\n')
        (self.folder / 'agent-bad2.meta.json').write_text('{')
        code, text = self.run_stats()
        self.assertEqual(code, 0)
        self.assertEqual(text.splitlines(), ['x count=1 time=10s in=1 out=1 cache_write=1 cache_read=1', 'skipped 2'])

    def test_empty_session(self):
        code, text = self.run_stats()
        self.assertEqual((code, text), (0, 'no subagent records\n'))


if __name__ == '__main__':
    unittest.main()
