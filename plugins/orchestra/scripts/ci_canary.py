"""ci_canary.py: prove the selector can still fail. `ci.py canary` works in a temp clone of HEAD: (a) canary.expect must pass on the clean clone, then one mutated line in
canary.file must select it and make it exit non-zero; (b) an unmapped new file must force a full run.
Logs kind 'canary' to runs.jsonl; exit 0 when both hold, 1 when either does not, 2 for a missing config."""
import os, shlex, subprocess, sys, tempfile, time
from datetime import datetime, timezone
from pathlib import Path

import ci_log, ci_select
from ci import git

MUTATION = "raise RuntimeError('orchestra canary')"
UNMAPPED = 'orchestra_canary_unmapped.zz'


def run_expect(clone, conf, test):
    """Exit code of the expected test in the clone, using the config's test command template."""
    tmpl = conf['canary'].get('cmd') or next(iter(conf.get('cmds', {}).values()), None)
    if not tmpl:
        return None
    cmd = tmpl.replace('{files}', shlex.quote(test)).replace('{modules}', shlex.quote(test[:-3].replace('/', '.')))
    return subprocess.run(['sh', '-c', cmd], cwd=clone, capture_output=True).returncode


def check(root, conf, tmp):
    clone = Path(tmp) / 'repo'
    subprocess.run(['git', 'clone', '-q', '--no-hardlinks', str(root), str(clone)], check=True, capture_output=True)
    git('checkout', '-q', '--detach', git('rev-parse', 'HEAD', cwd=root), cwd=clone)
    file, expect = conf['canary']['file'], conf['canary']['expect']
    clean = run_expect(clone, conf, expect)  # a test that cannot pass on the clean clone proves nothing when it fails later
    results = {'expected_test_passes_clean': clean == 0}
    git('clean', '-fdq', cwd=clone)  # the clean run's bytecode must not look like an unmapped new file
    with open(clone / file, 'a') as f:
        f.write('\n' + conf['canary'].get('line', MUTATION) + '\n')
    plan = ci_select.decide(clone, 'HEAD')
    selected = plan['mode'] == 'select' and expect in plan['tests']
    code = run_expect(clone, conf, expect) if selected and clean == 0 else None
    results.update({'mutation_selects_expected': selected, 'expected_test_fails': bool(code)})
    git('checkout', '-q', '--', file, cwd=clone)
    (clone / UNMAPPED).write_text('x\n')
    results['unmapped_forces_full'] = ci_select.decide(clone, 'HEAD')['mode'] == 'full'
    return results


def main(args):
    root = git('rev-parse', '--show-toplevel', cwd='.')
    conf = ci_select.load(Path(root)) if root else None
    spec = (conf or {}).get('canary')
    if args or not isinstance(spec, dict) or not all(isinstance(spec.get(k), str) for k in ('file', 'expect')):
        print('usage: ci.py canary; needs canary:{file, expect} in %s' % ci_select.CONFIG, file=sys.stderr)
        return 2
    root, started = Path(root), time.time()
    os.environ.pop('ORCHESTRA_CI_SELECT', None)  # the canary tests the selector, not the kill switch
    with tempfile.TemporaryDirectory(prefix='orchestra-canary-') as tmp:
        results = check(root, conf, tmp)
    failed = [k for k, ok in results.items() if not ok]
    for name, ok in results.items():
        print('%-4s %s' % ('PASS' if ok else 'FAIL', name))
    common = Path(root, git('rev-parse', '--git-common-dir', cwd=root)).resolve() / 'orchestra/ci'
    ci_log.append(common / 'runs.jsonl', {
        'ts': datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'), 'head': git('rev-parse', 'HEAD', cwd=root),
        'tree': git('rev-parse', 'HEAD^{tree}', cwd=root), 'mode': 'local', 'kind': 'canary', 'exit': int(bool(failed)),
        'outcome': 'red' if failed else 'green', 'total_s': round(time.time() - started, 2), 'canary': results})
    return 1 if failed else 0
