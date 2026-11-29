# ci.py: local CI

```
python3 <plugin>/scripts/ci.py run --full                      # run every stage
python3 <plugin>/scripts/ci.py run --full --remote             # tests on a remote runner (see below)
python3 <plugin>/scripts/ci.py verify                          # is HEAD proven? (docs/ci-proof.md)
python3 <plugin>/scripts/ci.py verify --merge --pr N           # check a PR head, print the merge command
```

`run` is the default CI: it runs on your machine, adds no workflow to the repo and needs no service. `verify` and the merge form read the run log (see docs/ci-proof.md).

## Config

`.orchestra/ci.json` in the repo being tested:

```json
{"setup": ["npm ci"], "stages": [{"name": "unit", "cmd": "npm test", "kind": "test", "requires": "node_modules"}]}
```

- `kind` is one of `lint`, `format`, `typecheck`, `build`, `test`. `cmd` and each `setup` entry run through `sh -c` at the repo root.
- `setup` commands run in order before the stages; a failing one stops the run (red).
- Stages run concurrently. Any failing stage makes the run red, and the summary prints the tail of every failing stage.
- `requires` is a path (relative to the repo root), a command on PATH, or (when it holds a space) a shell command that must exit 0. A shell command that takes longer than 10 seconds counts as unmet. When it is missing the stage prints `SKIPPED`, is recorded as skipped and never counts as passed.
- A stage must not rewrite or delete tracked files. If HEAD, the tree or a tracked file changes while the stages run, the run prints `NO VERDICT` with the changed paths, is logged as an infrastructure run and exits 75. New untracked files are allowed; deleting an untracked file that existed when the run started also gives exit 75.

## JS/TS defaults

Starting points for a JavaScript or TypeScript repo, as stages in `.orchestra/ci.json`. Each is a suggestion: switch to it only after a side-by-side run in your repo. The commands are not run in this repo.

```json
{"setup": ["bun install --frozen-lockfile"], "stages": [
  {"name": "lint", "cmd": "oxlint", "kind": "lint", "requires": "oxlint"},
  {"name": "format", "cmd": "oxfmt --check .", "kind": "format", "requires": "oxfmt"},
  {"name": "types", "cmd": "tsc --noEmit", "kind": "typecheck", "requires": "tsc"},
  {"name": "unit", "cmd": "bun run test", "kind": "test", "requires": "bun"}]}
```

- Install and run scripts with bun (`bun install`, `bun run`).
- Lint and format with the oxc tools (`oxlint`, `oxfmt`).
- Type check with TypeScript 7 (`tsc`).

## Modes

`--full` runs every stage. `--select` (the default) runs the stages a selector picks; with no selector installed it says so and runs everything. A selector is a module `ci_select` with `plan(root, stages)` returning the stages to run or `None`. A budget check is a module `ci_budget` with `over(line)` returning messages for stages over budget; any message turns a green run red. Absent modules do nothing.

Any other subcommand `x` runs `ci_x.main(args)` from the same folder; with no such module the exit is 2.

## Exit codes

0 green. 1 red. 2 usage or config error. 75 infrastructure only, no verdict (a stage exited 75 and nothing failed). 143 cancelled by a newer run on the same branch: a new `run` sends SIGTERM to the previous live run of that branch (pidfile `<git common dir>/orchestra/ci/<branch>.pid`).

## Run log

`<git common dir>/orchestra/ci/runs.jsonl` gets one line per run: `ts, head, tree, base_tip, mode` (`local`), `kind` (`select` or `full`), `dirty` (the working tree differs from HEAD), `skipped` (stage names), `exit, outcome` (`green|red|infra|cancelled`), `wait_s, setup_s, run_s, total_s, split` (always true), `stages` (`{name: {s, exit}}`, exit null when skipped), `selected` (`{n, of}` or null), `cost_usd` (null).

## Remote runner

`ci.py run --full --remote` runs the test stage on a remote runner (for example a cloud VM runner) instead of this machine. It is optional and never shipped: you supply the runner command in the environment variable `ORCHESTRA_REMOTE_RUNNER`. With the variable unset the run exits 75 (no verdict) with `BLOCKED: ORCHESTRA_REMOTE_RUNNER is not set`; it never falls back to a local run. A runner that cannot start, or any unexpected error in `ci.py run`, also exits 75. `--remote` needs `--full` and runs only the `tests` block below, not the `stages`, so a remote line is fast test feedback and `verify` does not accept it as a proof: run `ci.py run --full` on this machine for the proof. A run whose head, tree or tracked files changed while it ran also exits 75.

Each shard is one call: `$ORCHESTRA_REMOTE_RUNNER -- sh -c CMD`, where `CMD` is the test command for that shard's files. The runner's exit code is the shard's verdict. It may print `orchestra-time <file> <seconds>` lines on stdout, and `orchestra-phase ready <epoch>` then `orchestra-phase run <epoch>` lines on stderr; they fill the per-file timings and `wait_s`, `setup_s`, `run_s` (without both markers `split` is false).

```json
{"tests": {"cmd": "python3 -m unittest {files}", "inventory": ["tests/test_*.py"], "shards": {"max": 6}}}
```

- `inventory` is a list of globs from the repo root; `{files}` in `cmd` is replaced by the shard's files. A `cmd` containing `unittest` runs once per file.
- Files are packed into at most `shards.max` shards (default 6), heaviest first, by the timings in `<git common dir>/orchestra/ci/timings.json` when present, else by file count.
- Before running, the shards must together hold every inventory file exactly once. The run line gets `shards: {planned, ran, union_ok}`; `union_ok` false means exit 1 and nothing runs.
- Wrapper starts are at least 6 seconds apart (`ORCHESTRA_SHARD_GAP_S` overrides, for tests).
- A wrapper exit 75 (infrastructure) is retried once for that shard and the line gets `retried_infra: true`. A second 75 makes the run exit 75, unless another shard failed a test: then 1. Nothing else is retried.
- Each green run records per-file seconds in `timings.json` as the median of the last 3 samples (`{file: {samples, median}}`); without `orchestra-time` lines the shard's wall time is split evenly across its files.
