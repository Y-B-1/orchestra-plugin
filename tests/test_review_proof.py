"""The Stop hook wants evidence that a reviewer ran, not only the ledger line "- [x] review: clean"."""
import json, os, tempfile
from pathlib import Path
from unittest import mock

from tests.support import lean
from tests.test_lean import REVIEWED, Repo

SESSION = 's1'
END = {'type': 'assistant', 'message': {'stop_reason': 'end_turn'}}
DELEGATE = {'type': 'assistant', 'message': {'content': [
    {'type': 'tool_use', 'name': 'delegate_task', 'input': {'task': 'Role: reviewer\nReview the diff'}}]}}


def write(path, *rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(''.join(json.dumps(r) + '\n' for r in rows))
    return path


class ReviewProofTest(Repo):
    def setUp(self):
        super().setUp()
        config = Path(self.tmp.name) / 'config'
        patch = mock.patch.dict(os.environ, {'CLAUDE_CONFIG_DIR': str(config)})
        patch.start()
        self.addCleanup(patch.stop)
        self.project = config / 'projects' / '-repo'
        self.main = write(self.project / f'{SESSION}.jsonl', {'type': 'user'})
        self.goal(session=SESSION)
        self.ledger('- [x] A1: done\n', session=SESSION)
        self.feature()

    def stop_with(self, ledger):
        self.ledger('- [x] A1: done\n' + ledger, session=SESSION)
        return self.stop(session_id=SESSION, transcript_path=str(self.main))

    def agent(self, kind, *rows, session='other'):
        """A subagent of KIND, as a Workflow nests it, under another session folder of the same project."""
        d = self.project / session / 'subagents' / 'workflows' / 'w1'
        write(d / 'agent-a1.jsonl', *rows)
        (d / 'agent-a1.meta.json').write_text(json.dumps({'agentType': kind}))

    def test_a_review_line_with_no_reviewer_transcript_blocks(self):
        self.assertIn('no reviewer evidence', self.stop_with(REVIEWED)['reason'])

    def test_a_finished_reviewer_in_any_session_of_the_project_passes(self):
        self.agent('orchestra:reviewer-light', END)
        self.assertIsNone(self.stop_with(REVIEWED))

    def test_a_reviewer_still_running_does_not_prove_the_review(self):
        self.agent('orchestra:reviewer', {'type': 'assistant', 'message': {'stop_reason': 'tool_use'}})
        self.assertIn('no reviewer evidence', self.stop_with(REVIEWED)['reason'])

    def test_a_builder_alone_does_not_prove_the_review(self):
        self.agent('orchestra:builder', END)
        self.assertIn('no reviewer evidence', self.stop_with(REVIEWED)['reason'])

    def test_a_run_line_counts_only_after_a_reviewer_delegate_call(self):
        run = REVIEWED + 'run: t1 review\n'
        self.assertIn('no reviewer evidence', self.stop_with(run)['reason'])
        write(self.main, DELEGATE)
        self.assertIsNone(self.stop_with(run))

    def test_a_delegate_call_without_the_run_line_does_not_prove_it(self):
        write(self.main, DELEGATE)
        self.assertIn('no reviewer evidence', self.stop_with(REVIEWED)['reason'])

    def test_an_unreadable_transcript_never_blocks(self):
        self.agent('orchestra:reviewer', END)
        (self.project / 'other' / 'subagents' / 'workflows' / 'w1' / 'agent-a1.meta.json').write_text('{not json')
        self.assertIsNone(self.stop_with(REVIEWED))
