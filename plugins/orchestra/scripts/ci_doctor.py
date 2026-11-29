"""ci.py doctor: one `ok` or `gap` line per setup check of the repo (see docs/ci-proof.md); exit 1 on any gap, 2 outside a repo.
Checks: config, budgets file (.orchestra/ci-budgets.json, when present), hk.pkl stash, stage commands, remote runner, ruff."""
import json, os, re, shlex, shutil, subprocess, sys
from pathlib import Path

import ci

REMOTE_ENV = 'ORCHESTRA_REMOTE_RUNNER'


def hook_bodies(text):
    """{hook name: body} for each `["name"] { ... }` block directly inside the `hooks { ... }` block of an hk.pkl."""
    m = re.search(r'\bhooks\s*\{', text)
    out, depth, name, start = {}, 0, None, 0
    if not m:
        return out
    for i in range(m.end(), len(text)):
        c = text[i]
        if c == '{':
            depth += 1
            if depth == 1:
                found = re.search(r'\["([^"]+)"\]\s*$', text[:i])
                name, start = found.group(1) if found else '?', i
        elif c == '}':
            if depth == 0:
                break
            depth -= 1
            if depth == 0 and name:
                out[name], name = text[start:i], None
    return out


def resolvable(cmd, root):
    try:
        word = shlex.split(cmd)[0]
    except (ValueError, IndexError):
        return False
    if word[:1] in '$`(':  # the shell builds the command at run time: it cannot be looked up here
        return True
    return subprocess.run(['sh', '-c', 'command -v "$0" >/dev/null', word], cwd=root).returncode == 0


def checks(root):
    """Yield (ok, subject, detail) per check."""
    stages, _, problem = ci.load(root)
    yield stages is not None, 'config', problem or '.orchestra/ci.json is valid'
    budgets = root / '.orchestra/ci-budgets.json'
    if budgets.exists():
        try:
            sane = isinstance(json.loads(budgets.read_text()), dict)
        except ValueError:
            sane = False
        yield sane, 'budgets', '.orchestra/ci-budgets.json ' + ('is a JSON object' if sane else 'is not a JSON object')
    hk = root / 'hk.pkl'
    if hk.exists():
        bodies = hook_bodies(hk.read_text())
        bad = [n for n, b in bodies.items() if not re.search(r'\bstash\s*=\s*"none"', b)]
        yield bool(bodies) and not bad, 'hk.pkl', ('hooks without stash = "none": ' + ', '.join(bad)) if bad else \
            ('every hook sets stash = "none"' if bodies else 'no hooks found')
    for s in stages or []:
        if not ci.met(s.get('requires'), root):
            yield True, 'stage ' + s['name'], 'skipped by design: requires %s is missing' % s['requires']
        else:
            found = resolvable(s['cmd'], root)
            yield found, 'stage ' + s['name'], 'command resolves' if found else 'command not found: ' + s['cmd']
    if stages is not None and _asks_remote(root):
        have = bool(os.environ.get(REMOTE_ENV))
        yield have, 'remote', REMOTE_ENV + (' is set' if have else ' is not set but .orchestra/ci.json asks for remote')
    files = subprocess.run(['git', 'ls-files', '*.py'], cwd=root, capture_output=True, text=True).stdout.split()
    if files:
        yield shutil.which('ruff') is not None, 'ruff', 'ruff is on PATH' if shutil.which('ruff') else 'ruff is missing (the repo has Python)'


def _asks_remote(root):
    try:
        return bool(json.loads((root / '.orchestra/ci.json').read_text()).get('remote'))
    except (OSError, ValueError):
        return False


def main(args):
    root = ci.git('rev-parse', '--show-toplevel', cwd='.')
    if args or not root:
        print('usage: ci.py doctor (inside a git repository)', file=sys.stderr)
        return 2
    gaps = 0
    for ok, subject, detail in checks(Path(root)):
        print('%s  %s: %s' % ('ok ' if ok else 'gap', subject, detail))
        gaps += not ok
    return 1 if gaps else 0
