# ci.py select, canary and ratchet

```
python3 <plugin>/scripts/ci.py select [--explain] [--base REF]   # print the plan: the tests and why each one
python3 <plugin>/scripts/ci.py canary                            # prove the selector can still fail
python3 <plugin>/scripts/ci.py ratchet [--base REF]              # cap net added test lines
```

`ci.py run --select` (the default) calls `ci_select.plan`. A plan is the stages to run, or `full`: run everything. Selection is deterministic; a learned or predictive selector is out of scope.

## Rules

The changed paths are the working tree against the merge base with the default branch (`origin/HEAD`, `origin/main`, `origin/master`, `main`, `master`; none found means full), plus untracked files. A test is selected for each reason that applies, in this order:

1. The path is a test file (`check.IS_TEST`; a `.py` helper that is not `test_*.py` or `*_test.py` is not a test).
2. An `owners` rule whose `src` glob matches the path names it.
3. The sibling convention: `x.py` selects `test_x.py` or `x_test.py`; `x.ts` selects `x.test.ts` or `x.spec.ts`, anywhere in the repo.
4. `always` tests (smoke) are added to every selection.

The plan is `full` when any of these holds, and never an empty green run:

- a path matches a `rerun_all` glob, or a file is deleted, renamed or changed in type;
- a path maps to no test and matches no `ignore` glob;
- a selected test file does not exist, or the config is missing or invalid, or there is no base or the diff is empty;
- nothing is selected for a non-empty diff;
- `ORCHESTRA_CI_SELECT=full` is set (the kill switch).

The plan with its reasons is saved to `<git common dir>/orchestra/ci/plans/<head>.json`.

## Config: .orchestra/ci-select.json

```json
{"owners": [{"src": "src/pay/*", "tests": ["tests/test_pay.py"]}], "rerun_all": ["tests/support.py"],
 "always": ["tests/test_smoke.py"], "ignore": ["docs/*"],
 "cmds": {"unit": "python3 -m unittest {modules}"},
 "canary": {"file": "src/pay/ledger.py", "expect": "tests/test_pay.py"}}
```

Globs use `fnmatch`: `*` also crosses `/`. `cmds` maps the name of a `test` stage in `.orchestra/ci.json` to a command with `{files}` (paths) or `{modules}` (dotted names, Python files only). A test stage without an entry runs whole; other stages always run whole.

## Canary

In a temp clone of HEAD, `canary` appends one failing line to `canary.file` (override with `canary.line`), and requires `canary.expect` to be selected and to exit non-zero with `canary.cmd` (default: the first `cmds` entry). It then adds an unmapped file and requires a `full` plan. A failed check exits 1; each run logs kind `canary` to `runs.jsonl`. Pick a `canary.file` that only an owners rule reaches, so an emptied map fails the canary.

## Test-line ratchet

`ratchet` counts net added test lines against the merge base. Above 400 the change must add `.orchestra/test-lines/<branch>.txt` (`/` becomes `_`) holding one integer at least `net - 400`; otherwise it exits 1.

## Deleting tests

Never automatic. A test is a deletion candidate only after two weeks in which its failure log (`runs.jsonl` stages and the saved plans) shows no run where it was the only red test, and the owner approves. Never delete tests for authorization, privacy, migration or concurrency.
