#!/usr/bin/env python3
"""Evidence that a reviewer ran, for the Stop hook: the ledger line "- [x] review: clean" is text anyone can write.

unproven(cwd, session, ledger) returns None when the proof holds or cannot be checked, else the message to block with.
Proof is either (a) a finished subagent (Task or Workflow) whose agent-*.meta.json agentType starts with
orchestra:reviewer, found under any session folder of the session's project, or (b) a ledger line "run: <taskId> review"
(the delegate form of other hosts) plus a delegate_task call in a transcript of the project whose task starts with
"Role: reviewer". Any error reading transcripts means no block: a hook must never wedge a session."""
import json, os
from pathlib import Path
import re

REVIEWER = 'orchestra:reviewer'
RUN_LINE = re.compile(r'^\s*(?:[-*]\s+)?run: +\S+ +review\b', re.M)
MESSAGE = ('no reviewer evidence: "review: clean" needs a finished orchestra:reviewer subagent in this project, '
           'or a "run: <taskId> review" line after a delegate_task whose task starts "Role: reviewer"')


def project_dir(session):
    """The folder holding SESSION's transcript (<config>/projects/<project>/<session>.jsonl), or None."""
    config = Path(os.environ.get('CLAUDE_CONFIG_DIR') or Path.home() / '.claude')
    for f in (config / 'projects').glob('*/' + session + '.jsonl'):
        return f.parent
    return None


def last_assistant_ended(f):
    """True when the last assistant record of transcript F ended its turn."""
    with open(f, 'rb') as fh:
        fh.seek(0, os.SEEK_END)
        fh.seek(max(0, fh.tell() - 65536))
        lines = fh.read().decode(errors='replace').splitlines()
    for line in reversed(lines):
        try:
            row = json.loads(line)
        except ValueError:
            continue  # the first line of a tail read may be cut
        message = row.get('message') if isinstance(row, dict) else None
        if row.get('type') == 'assistant' and isinstance(message, dict):
            return message.get('stop_reason') == 'end_turn'
    return False


def finished_reviewer(project):
    for meta in project.rglob('subagents/**/agent-*.meta.json'):
        kind = json.loads(meta.read_text(errors='replace')).get('agentType')
        if isinstance(kind, str) and kind.startswith(REVIEWER):
            transcript = meta.with_name(meta.name[:-len('.meta.json')] + '.jsonl')
            if transcript.is_file() and last_assistant_ended(transcript):
                return True
    return False


def delegated_reviewer(project):
    """True when a session transcript of the project holds a delegate_task call whose task starts with Role: reviewer."""
    for f in project.glob('*.jsonl'):
        for line in f.read_text(errors='replace').splitlines():
            if 'delegate_task' not in line:
                continue
            row = json.loads(line)
            content = (row.get('message') or {}).get('content') if isinstance(row, dict) else None
            for block in content if isinstance(content, list) else []:
                if isinstance(block, dict) and str(block.get('name', '')).endswith('delegate_task'):
                    args = block.get('input')
                    if any(isinstance(v, str) and v.lstrip().startswith('Role: reviewer')
                           for v in (args.values() if isinstance(args, dict) else [])):
                        return True
    return False


def unproven(cwd, session, ledger):
    """MESSAGE when a review line stands with no reviewer evidence; None when proven or not checkable."""
    try:
        project = project_dir(session) if session else None
        if project is None or finished_reviewer(project):
            return None
        if RUN_LINE.search(ledger) and delegated_reviewer(project):
            return None
    except (OSError, ValueError):
        return None
    return MESSAGE
