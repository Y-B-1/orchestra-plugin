"""ci_budget.py: time budgets in .orchestra/ci-budgets.json ({bucket-or-stage: seconds}); see docs/ci-budgets.md.
`ci.py budget` shows each bucket's state, `--calibrate` lowers budgets from the run log, `--ratchet REF` fails on a raised one.
over(line) is the seam ci.py calls: a message only when the rolling median of the last 5 runs is over a budget."""
import json, math, statistics, subprocess, sys
from pathlib import Path

import ci_audit
from ci import git

MIN_RUNS = 20
WINDOW = 5
HEADROOM = 1.10


def timed(runs):
    """The runs whose times mean something: green and red (infra and cancelled ones are cut short or retried)."""
    return [r for r in runs if r.get('outcome') in ('green', 'red')]


def read_budgets(root):
    try:
        data = json.loads((Path(root) / '.orchestra/ci-budgets.json').read_text())
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def over(line, root=None):
    """Messages for budgets whose median over the last 5 runs, the current line included, is exceeded. One slow run only warns."""
    root = ci_audit.repo_root(root)
    budgets = read_budgets(root)
    past = ci_audit.samples(timed(ci_audit.history(root)))
    now = ci_audit.values(line)
    out = []
    for key, limit in sorted(budgets.items()):
        if key not in now or not isinstance(limit, (int, float)):
            continue
        window = [v for _, v in past.get(key, [])][-(WINDOW - 1):] + [now[key]]
        if now[key] > limit:
            print('WARNING: %s took %gs, over its %gs budget' % (key, now[key], limit))
        if len(window) == WINDOW and statistics.median(window) > limit:
            out.append('%s: median of the last %d runs is %gs, over the %gs budget' % (key, WINDOW, statistics.median(window), limit))
    return out


def calibrate(root):
    budgets = read_budgets(root)
    by_key = ci_audit.samples(timed(ci_audit.history(root)))
    tgt = ci_audit.targets(root)
    for key in sorted(by_key):
        vals = [v for _, v in by_key[key]]
        if len(vals) < MIN_RUNS:
            print('%s: calibrating %d/%d, no budget yet' % (key, len(vals), MIN_RUNS))
            continue
        t = tgt.get(key)
        new = max((t[1] or t[0]) if t else 0, math.ceil(round(ci_audit.ci_log.percentile(vals, 95) * HEADROOM, 6)))
        if key not in budgets or new < budgets[key]:
            print('%s: budget %s -> %gs' % (key, budgets.get(key, 'unset'), new))
            budgets[key] = new
        else:
            print('%s: budget stays %gs (calibration says %gs)' % (key, budgets[key], new))
    if budgets:
        path = Path(root) / '.orchestra/ci-budgets.json'
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(budgets, indent=2, sort_keys=True) + '\n')
    return 0


def waived(root):
    """Keys with a line in .orchestra/budget-waivers: a name, then a reason."""
    try:
        lines = (Path(root) / '.orchestra/budget-waivers').read_text().splitlines()
    except OSError:
        return set()
    return {p[0] for p in (ln.split(None, 1) for ln in lines if not ln.startswith('#')) if len(p) == 2 and p[1].strip()}


def ratchet(root, ref):
    shown = subprocess.run(['git', 'show', '%s:.orchestra/ci-budgets.json' % ref], cwd=root, capture_output=True, text=True)
    if shown.returncode:
        print('budget: no budgets file at %s, nothing to ratchet' % ref)
        return 0
    try:
        old = json.loads(shown.stdout)
    except ValueError:
        old = {}
    new = read_budgets(root)
    ok = waived(root)
    raised = [k for k, v in sorted(new.items()) if k in old and v > old[k] and k not in ok]
    for k in raised:
        print('budget: %s rose from %gs to %gs; lower it, or add "%s <reason>" to .orchestra/budget-waivers' % (k, old[k], new[k], k), file=sys.stderr)
    return 1 if raised else 0


def main(args):
    root = ci_audit.repo_root()
    if args == ['--calibrate']:
        return calibrate(root)
    if len(args) == 2 and args[0] == '--ratchet':
        return ratchet(root, args[1])
    if args:
        print('usage: ci.py budget [--calibrate | --ratchet REF]', file=sys.stderr)
        return 2
    budgets = read_budgets(root)
    for key, vals in sorted(ci_audit.samples(timed(ci_audit.history(root))).items()):
        state = '%gs' % budgets[key] if key in budgets else 'unset' if len(vals) >= MIN_RUNS else 'calibrating %d/%d' % (len(vals), MIN_RUNS)
        print('%-16s%s' % (key, state))
    return 0
