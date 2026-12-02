"""ci_select.py: pick the tests a change needs, with a reason for each; anything unknown runs everything.
`ci.py select [--explain] [--base REF]` prints the plan; `ci.py run` calls plan(root, stages). See docs/ci-select.md."""
import fnmatch, json, os, shlex, sys
from pathlib import Path

from check import IS_TEST
from ci import git

CONFIG = '.orchestra/ci-select.json'
BASES = ('origin/HEAD', 'origin/main', 'origin/master', 'main', 'master')
SIBLINGS = {'.py': ('test_{}.py', '{}_test.py')}  # any other extension: {}.test{ext}, {}.spec{ext}


def load(root):
    try:
        conf = json.loads((root / CONFIG).read_text())
        assert isinstance(conf['owners'], list) and all(isinstance(r['src'], str) and isinstance(r['tests'], list) for r in conf['owners'])
        return conf
    except (OSError, ValueError, KeyError, TypeError, AssertionError):
        return None


def base_ref(root):
    """The merge base of HEAD with the default branch, or '' when there is no default branch to compare with."""
    for ref in BASES:
        if git('rev-parse', '--verify', '-q', ref, cwd=root):
            return git('merge-base', 'HEAD', ref, cwd=root)
    return ''


def changes(root, base):
    """[(status, [paths])] of the working tree against base, untracked files as 'A'; None when git cannot say."""
    r = git('diff', '--name-status', '-z', '-M', base, cwd=root)
    tokens, out, i = r.rstrip('\0').split('\0') if r else [], [], 0
    while i < len(tokens):
        status = tokens[i]
        n = 2 if status[:1] in 'RC' else 1
        out.append((status, tokens[i + 1:i + 1 + n]))
        i += 1 + n
    out += [('A', [p]) for p in git('ls-files', '-o', '--exclude-standard', '-z', cwd=root).split('\0') if p]
    return out


def match(path, globs):
    return any(fnmatch.fnmatchcase(path, g) for g in globs)


def is_test(path):
    name = path.rsplit('/', 1)[-1]
    return bool(IS_TEST.search(path)) and (not name.endswith('.py') or name.startswith('test_') or name.endswith('_test.py'))


def siblings(path, files):
    stem, ext = os.path.splitext(path.rsplit('/', 1)[-1])
    names = {t.format(stem) for t in SIBLINGS[ext]} if ext in SIBLINGS else {stem + '.test' + ext, stem + '.spec' + ext}
    return sorted(f for f in files if f.rsplit('/', 1)[-1] in names)


def full(why):
    return {'mode': 'full', 'tests': [], 'reasons': {}, 'why_full': why}


def decide(root, base=None):
    """{mode: select|full, tests, reasons: {test: [why]}, why_full}. Never an empty selection: that is a full run."""
    conf = load(root)
    if os.environ.get('ORCHESTRA_CI_SELECT') == 'full':
        return full('ORCHESTRA_CI_SELECT=full')
    if conf is None:
        return full('%s is missing or invalid' % CONFIG)
    base = base or base_ref(root)
    entries = changes(root, base) if base else []
    if not entries:
        return full('no base to compare with' if not base else 'the diff is empty')
    files = git('ls-files', '-co', '--exclude-standard', '-z', cwd=root).split('\0')
    reasons = {}
    for status, paths in entries:
        path = paths[-1]
        if status not in ('A', 'M'):
            return full('%s %s: a deleted or renamed file' % (status, ' -> '.join(paths)))
        if match(path, conf.get('rerun_all', [])):
            return full('%s matches rerun_all' % path)
        hits = [(path, 'changed test file')] if is_test(path) else []
        hits += [(t, 'owner of %s (%s)' % (path, r['src'])) for r in conf['owners'] if fnmatch.fnmatchcase(path, r['src']) for t in r['tests']]
        hits += [(t, 'sibling of %s' % path) for t in siblings(path, files)] if not IS_TEST.search(path) else []
        if not hits and not match(path, conf.get('ignore', [])):
            return full('%s is not mapped to any test' % path)
        for test, why in hits:
            reasons.setdefault(test, []).append(why)
    for test in conf.get('always', []):
        reasons.setdefault(test, []).append('always')
    missing = [t for t in reasons if not (root / t).is_file()]
    if missing:
        return full('selected test file does not exist: %s' % missing[0])
    if not reasons:
        return full('nothing selected for a non-empty diff')
    return {'mode': 'select', 'tests': sorted(reasons), 'reasons': reasons, 'why_full': None, 'base': base}


def narrow(stages, conf, tests):
    """Test stages named in conf['cmds'] run only the selected tests; every other stage runs as it is."""
    out = []
    for s in stages:
        tmpl = conf.get('cmds', {}).get(s['name'])
        if s.get('kind') != 'test' or not tmpl:
            out.append(s)
        elif '{modules}' in tmpl and not all(t.endswith('.py') for t in tests):
            return None
        else:
            cmd = tmpl.replace('{files}', ' '.join(shlex.quote(t) for t in tests))
            cmd = cmd.replace('{modules}', ' '.join(shlex.quote(t[:-3].replace('/', '.')) for t in tests if t.endswith('.py')))
            out.append({**s, 'cmd': cmd})
    return out


def save(root, result):
    common = Path(root, git('rev-parse', '--git-common-dir', cwd=root)).resolve() / 'orchestra/ci/plans'
    head = git('rev-parse', 'HEAD', cwd=root)
    if head:
        try:
            common.mkdir(parents=True, exist_ok=True)
            (common / (head + '.json')).write_text(json.dumps(result, indent=1, sort_keys=True))
        except OSError:
            pass  # the saved plan is bookkeeping: failing to write it must not change a verdict


def plan(root, stages, base=None):
    """The seam ci.py calls: the narrowed stages, or None for a full run."""
    root = Path(root)
    result = decide(root, base)
    save(root, result)
    chosen = narrow(stages, load(root), result['tests']) if result['mode'] == 'select' else None
    if chosen is None:
        print('select: falling back to a full run (%s)' % (result['why_full'] or 'a selected test cannot be run by file'))
    return chosen


def main(args):
    explain, base = '--explain' in args, None
    if '--base' in args and args.index('--base') + 1 < len(args):
        base = args[args.index('--base') + 1]
    elif [a for a in args if a not in ('--explain',)]:
        print('usage: ci.py select [--explain] [--base REF]', file=sys.stderr)
        return 2
    root = git('rev-parse', '--show-toplevel', cwd='.')
    if not root:
        print('ci.py select: not inside a git repository', file=sys.stderr)
        return 2
    result = decide(Path(root), base)
    save(Path(root), result)
    if result['mode'] == 'full':
        print('full: %s' % result['why_full'])
    for test in result['tests']:
        print('%s%s' % (test, ': ' + '; '.join(result['reasons'][test]) if explain else ''))
    return 0
