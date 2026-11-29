"""The CI audit log: <git common dir>/orchestra/ci/runs.jsonl, one JSON object per line, appended and never rewritten."""
import json, math, os
from pathlib import Path


def append(path, line):
    """Append one run line. A single O_APPEND write keeps concurrent runs from interleaving."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o644)
    try:
        os.write(fd, (json.dumps(line, sort_keys=True) + '\n').encode())
    finally:
        os.close(fd)


def read(path):
    """Every well-formed line, oldest first; a missing file or a torn line is skipped."""
    try:
        text = Path(path).read_text()
    except OSError:
        return []
    out = []
    for raw in text.splitlines():
        try:
            out.append(json.loads(raw))
        except ValueError:
            continue
    return out


def percentile(values, p):
    """Nearest-rank percentile (p in 0..100) of numbers; None for no values."""
    if not values:
        return None
    ordered = sorted(values)
    return ordered[max(0, math.ceil(p / 100 * len(ordered)) - 1)]
