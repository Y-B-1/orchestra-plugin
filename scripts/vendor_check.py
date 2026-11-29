#!/usr/bin/env python3
"""Vendored skills must stay byte-identical to upstream.

Compares every file under each directory named in plugins/orchestra/skills/VENDORED.json with the lock's sha256.
Exit 0 and print "<sha256>  <skill>/<file>" for each file when all match; exit 1 and list each changed, added or
deleted file otherwise. Usage: vendor_check.py [--root REPO_ROOT]
"""
import argparse
import hashlib
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOCK = 'plugins/orchestra/skills/VENDORED.json'
REQUIRED = ('upstream', 'path', 'commit', 'license', 'copyright', 'files')


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load(root=ROOT):
    """The lock's skills as {name: entry}, or raises ValueError when the lock is missing or malformed."""
    try:
        skills = json.loads((Path(root) / LOCK).read_text())['skills']
    except (OSError, ValueError, KeyError, TypeError) as err:
        raise ValueError(f'lock unreadable: {LOCK}: {err}')
    for name, entry in skills.items():
        missing = [k for k in REQUIRED if k not in entry]
        if missing or not re.fullmatch(r'[0-9a-f]{40}', entry.get('commit', '')):
            raise ValueError(f'lock entry {name} needs {", ".join(REQUIRED)} and a full 40-character commit')
    return skills


def present(directory):
    """Every file and symlink under the directory, as {relative posix path: absolute path}."""
    found = {}
    for here, dirs, files in os.walk(directory):
        for name in files + [d for d in dirs if os.path.islink(os.path.join(here, d))]:
            full = os.path.join(here, name)
            found[Path(os.path.relpath(full, directory)).as_posix()] = full
    return found


def problems(root=ROOT):
    """(problem lines, ok lines): changed, added and deleted files per vendored directory, and the files that match."""
    bad, good = [], []
    base = Path(root) / os.path.dirname(LOCK)
    for name, entry in sorted(load(root).items()):
        found = present(base / name)
        for rel, expected in sorted(entry['files'].items()):
            full = found.get(rel)
            if full is None:
                bad.append(f'deleted: {name}/{rel}')
            elif os.path.islink(full) or digest(full) != expected:
                bad.append(f'changed: {name}/{rel}')
            else:
                good.append(f'{expected}  {name}/{rel}')
        bad.extend(f'added: {name}/{rel}' for rel in sorted(set(found) - set(entry['files'])))
    return bad, good


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--root', default=str(ROOT), help='repository root (default: this repository)')
    args = parser.parse_args(argv)
    try:
        bad, good = problems(args.root)
    except ValueError as err:
        print(err, file=sys.stderr)
        return 1
    print('\n'.join(bad if bad else good))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
