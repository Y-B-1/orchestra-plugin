import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'bench'))
import bench


class QueueFileLowDiskTests(unittest.TestCase):
    def test_queue_file_stops_with_a_message_when_disk_is_low(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        runs = Path(tmp.name) / 'runs'
        runs.mkdir()
        queue = Path(tmp.name) / 'queue.txt'
        queue.write_text('plain:t1:1\n')
        rounds = []

        def fixture():
            rounds.append(1)
            if len(rounds) > 3:
                raise AssertionError('queue_file keeps starting the same item')

        out = io.StringIO()
        with mock.patch.object(bench, 'RUNS', runs), mock.patch.object(bench, 'free_gb', lambda: 1.0), \
                mock.patch.object(bench, 'ensure_fixture', fixture), mock.patch.object(bench.time, 'sleep', lambda s: None), \
                contextlib.redirect_stdout(out):
            bench.queue_file(queue)

        self.assertIn('only 1.0 GB free; stopping', out.getvalue())
        self.assertEqual(rounds, [], 'no item may start while the disk is low')
        self.assertFalse((runs / 'plain-t1-1' / 'skip').exists(), 'low disk must not mark an item skipped')


class StreamTokenTests(unittest.TestCase):
    def test_stream_metrics_sums_usage_once_per_message(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        run = Path(tmp.name)
        usage = lambda i, o, w, r: {'input_tokens': i, 'output_tokens': o, 'cache_creation_input_tokens': w, 'cache_read_input_tokens': r}
        rows = [
            {'type': 'assistant', 'timestamp': '2026-01-01T00:00:00Z', 'message': {'id': 'm1', 'content': [], 'usage': usage(10, 1, 100, 0)}},
            {'type': 'assistant', 'timestamp': '2026-01-01T00:00:01Z', 'message': {'id': 'm1', 'content': [], 'usage': usage(10, 5, 100, 0)}},
            {'type': 'assistant', 'timestamp': '2026-01-01T00:00:02Z', 'parent_tool_use_id': 't1',
             'message': {'id': 'm2', 'content': [], 'usage': usage(3, 7, 0, 50)}},
            {'type': 'result', 'timestamp': '2026-01-01T00:00:03Z', 'total_cost_usd': 0.5, 'num_turns': 2},
        ]
        (run / 'stream.jsonl').write_text(''.join(json.dumps(r) + '\n' for r in rows))
        t = bench.stream_metrics(run)['tokens']
        self.assertEqual(t, {'input': 13, 'output': 12, 'cache_write': 100, 'cache_read': 50})


if __name__ == '__main__':
    unittest.main()
