"""ci_ratchet.py: `ci.py ratchet [--base REF]` limits net added test lines versus the merge base. Above 400, the change must
add .orchestra/test-lines/<branch>.txt (slashes in the branch name become _) holding one integer >= net - 400.
Test files are the ones check.IS_TEST recognises. Exit 0 within the limit, 1 over it, 2 when there is no base."""
import sys
from pathlib import Path

from check import IS_TEST
from ci import git
from ci_select import base_ref

LIMIT = 400


def net_added(root, base):
    """Added minus deleted lines over test files: the working tree against base, plus untracked test files."""
    net = 0
    for row in git('diff', '--numstat', '-z', '--no-renames', base, cwd=root).split('\0'):
        added, _, rest = row.partition('\t')
        deleted, _, path = rest.partition('\t')
        if IS_TEST.search(path) and added.isdigit() and deleted.isdigit():
            net += int(added) - int(deleted)
    for path in git('ls-files', '-o', '--exclude-standard', '-z', cwd=root).split('\0'):
        if path and IS_TEST.search(path):
            net += len((root / path).read_text(errors='replace').splitlines())
    return net


def main(args):
    if args and not (len(args) == 2 and args[0] == '--base'):
        print('usage: ci.py ratchet [--base REF]', file=sys.stderr)
        return 2
    root = git('rev-parse', '--show-toplevel', cwd='.')
    base = git('merge-base', 'HEAD', args[1], cwd=root) if args and root else base_ref(Path(root)) if root else ''
    if not base:
        print('ci.py ratchet: no base to compare with (name one with --base REF)', file=sys.stderr)
        return 2
    root = Path(root)
    net = net_added(root, base)
    if net <= LIMIT:
        print('ratchet: %d net test lines (limit %d)' % (net, LIMIT))
        return 0
    branch = (git('branch', '--show-current', cwd=root) or 'HEAD').replace('/', '_')
    allocation = root / '.orchestra/test-lines' / (branch + '.txt')
    try:
        granted = int(allocation.read_text().strip())
    except (OSError, ValueError):
        granted = None
    if granted is not None and granted >= net - LIMIT:
        print('ratchet: %d net test lines, allocation %d covers the %d over %d' % (net, granted, net - LIMIT, LIMIT))
        return 0
    print('ratchet: %d net test lines is %d over %d. Add %s holding one integer >= %d, or remove tests.'
          % (net, net - LIMIT, LIMIT, allocation.relative_to(root), net - LIMIT), file=sys.stderr)
    return 1
