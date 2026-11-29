"""Orchestra: the `spread` finding of `lean.py check` (see docs/check.md). A diff that is wide, or that edits files which
usually change together, may be one change too many for one pass: it names `orchestra:untangle-codebase`. It never blocks."""
import collections, itertools

from lean import git

# Constants: tune from audit data.
MIN_FILES = 15      # the diff touches at least this many files ...
MIN_FOLDERS = 4     # ... in at least this many top-level folders
CO_COMMITS = 5      # two changed files appeared together in at least this many ...
CO_WINDOW = 30      # ... of the last commits before the base
CO_BULK = 50        # a commit touching more files than this (a mass rename) says nothing about coupling
SKILL = 'orchestra:untangle-codebase'


def folder(path):
    return path.split('/', 1)[0] if '/' in path else '.'


def co_changed(paths, base, cwd):
    """The most often co-changed pair of changed paths among the last CO_WINDOW commits up to base, as (count, a, b), or None."""
    pairs = collections.Counter()
    log = git('-c', 'core.quotepath=off', 'log', f'-{CO_WINDOW}', '--no-merges', '--name-only', '--format=%x01', base, cwd=cwd)
    for chunk in log.split('\x01'):
        mine = sorted(set(chunk.split('\n')) & paths)
        if 1 < len(mine) <= CO_BULK:
            pairs.update(itertools.combinations(mine, 2))
    top = pairs.most_common(1)
    return (top[0][1], *top[0][0]) if top and top[0][1] >= CO_COMMITS else None


def spread(paths, base, cwd):
    """A list of finding messages (empty when the diff is neither wide nor coupled)."""
    paths = set(paths)
    out = []
    folders = {folder(p) for p in paths}
    if len(paths) >= MIN_FILES and len(folders) >= MIN_FOLDERS:
        out.append(f'{len(paths)} files in {len(folders)} top-level folders; consider {SKILL}, proposed in one line and never run unasked')
    pair = co_changed(paths, base, cwd)
    if pair:
        out.append(f'{pair[1]} and {pair[2]} changed together in {pair[0]} of the last {CO_WINDOW} commits; consider {SKILL}, proposed in one line and never run unasked')
    return out
