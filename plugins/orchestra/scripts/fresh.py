#!/usr/bin/env python3
"""fresh.py FILE: check that the inputs a plan or brief was written from are still current.

FILE lists items as "from: path@sha". Exit 0 when every listed path is unchanged between sha and HEAD, 1 listing the
stale ones (changed, or the path or sha cannot be read), 2 when the file has no items or cannot be read."""
import re, subprocess, sys

ITEM = re.compile(r'\bfrom: *(\S+?)@([0-9a-fA-F]{4,64})\b')


def changed(path, sha):
    """True when PATH differs between SHA and HEAD, is missing at either, or git cannot tell."""
    for rev in (sha, 'HEAD'):
        if subprocess.run(['git', 'cat-file', '-e', f'{rev}:{path}'], capture_output=True).returncode != 0:
            return True
    p = subprocess.run(['git', 'diff', '--quiet', sha, 'HEAD', '--', path], capture_output=True)
    return p.returncode != 0


def main(argv):
    if len(argv) != 1:
        print('usage: fresh.py FILE', file=sys.stderr)
        return 2
    try:
        text = open(argv[0], encoding='utf-8', errors='replace').read()
    except OSError as e:
        print(f'fresh: cannot read {argv[0]}: {e.strerror}', file=sys.stderr)
        return 2
    items = ITEM.findall(text)
    if not items:
        print(f'fresh: no "from: path@sha" items in {argv[0]}', file=sys.stderr)
        return 2
    stale = [f'{path}@{sha}' for path, sha in items if changed(path, sha)]
    for item in stale:
        print('stale: ' + item)
    return 1 if stale else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
