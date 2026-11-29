"""The Stop hook wants evidence that a reviewer ran, not only the ledger line "- [x] review: clean"."""
import json, os, tempfile, time
from pathlib import Path
from unittest import mock

from tests.support import lean
from tests.test_lean import REVIEWED, Repo

SESSION = 's1'
END = {'type': 'assistant', 'message': {'stop_reason': 'end_turn'}}
SUBMIT = {'type': 'assistant', 'message': {'stop_reason': 'tool_use', 'content': [
    {'type': 'tool_use', 'name': 'StructuredOutput', 'input': {'status': 'clean'}}]}}
BLOCKED = {'type': 'assistant', 'message': {'stop_reason': 'tool_use', 'content': [
    {'type': 'tool_use', 'name': 'StructuredOutput', 'input': {'status': 'BLOCKED'}}]}}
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

    def agent(self, kind, *rows, session=SESSION, age=0):
        """A subagent of KIND, as a Workflow nests it, under a session folder of the project; its meta file is AGE seconds old."""
        d = self.project / session / 'subagents' / 'workflows' / 'w1'
        transcript = write(d / 'agent-a1.jsonl', *rows)
        meta = d / 'agent-a1.meta.json'
        meta.write_text(json.dumps({'agentType': kind}))
        now = time.time()
        os.utime(meta, (now - age, now - age))
        os.utime(transcript, (now - 700, now - 700))  # a transcript idle past LIVE_WORKER_SECONDS is not a running worker

    def test_a_review_line_with_no_reviewer_transcript_blocks(self):
        self.assertIn('no reviewer evidence', self.stop_with(REVIEWED)['reason'])

    def test_a_finished_reviewer_of_this_session_passes(self):
        self.agent('orchestra:reviewer-light', END)
        self.assertIsNone(self.stop_with(REVIEWED))

    def test_a_workflow_reviewer_ending_with_its_structured_output_is_finished(self):
        self.agent('orchestra:reviewer', SUBMIT)
        self.assertIsNone(self.stop_with(REVIEWED))

    def test_a_blocked_review_does_not_prove_a_clean_line(self):
        self.agent('orchestra:reviewer', BLOCKED)
        self.assertIn('no reviewer evidence', self.stop_with(REVIEWED)['reason'])

    def test_a_reviewer_of_another_session_does_not_prove_this_review(self):
        self.agent('orchestra:reviewer', END, session='other')
        self.assertIn('no reviewer evidence', self.stop_with(REVIEWED)['reason'])

    def test_a_reviewer_older_than_the_branch_does_not_prove_this_review(self):
        self.agent('orchestra:reviewer', END, age=7200)
        self.assertIn('no reviewer evidence', self.stop_with(REVIEWED)['reason'])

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
        (self.project / SESSION / 'subagents' / 'workflows' / 'w1' / 'agent-a1.meta.json').write_text('{not json')
        self.assertIsNone(self.stop_with(REVIEWED))
