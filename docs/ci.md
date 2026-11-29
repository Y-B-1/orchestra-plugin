# ci.py: local CI

```
python3 <plugin>/scripts/ci.py run --full                      # run every stage
python3 <plugin>/scripts/ci.py verify                          # coming in this release
python3 <plugin>/scripts/ci.py verify --merge --pr N           # coming in this release
```

`run` is the default CI: it runs on your machine, adds no workflow to the repo and needs no service. `verify` and the merge form read the run log and are built by a later change.

## Config

`.orchestra/ci.json` in the repo being tested:

```json
{"setup": ["npm ci"], "stages": [{"name": "unit", "cmd": "npm test", "kind": "test", "requires": "node_modules"}]}
```

- `kind` is one of `lint`, `format`, `typecheck`, `build`, `test`. `cmd` and each `setup` entry run through `sh -c` at the repo root.
- `setup` commands run in order before the stages; a failing one stops the run (red).
- Stages run concurrently. Any failing stage makes the run red, and the summary prints the tail of every failing stage.
- `requires` is a path (relative to the repo root) or a command on PATH. When it is missing the stage prints `SKIPPED`, is recorded as skipped and never counts as passed.

## Modes

`--full` runs every stage. `--select` (the default) runs the stages a selector picks; with no selector installed it says so and runs everything. A selector is a module `ci_select` with `plan(root, stages)` returning the stages to run or `None`. A budget check is a module `ci_budget` with `over(line)` returning messages for stages over budget; any message turns a green run red. Absent modules do nothing.

Any other subcommand `x` runs `ci_x.main(args)` from the same folder; with no such module the exit is 2.

## Exit codes

0 green. 1 red. 2 usage or config error. 75 infrastructure only, no verdict (a stage exited 75 and nothing failed). 143 cancelled by a newer run on the same branch: a new `run` sends SIGTERM to the previous live run of that branch (pidfile `<git common dir>/orchestra/ci/<branch>.pid`).

## Run log

`<git common dir>/orchestra/ci/runs.jsonl` gets one line per run: `ts, head, tree, base_tip, mode` (`local`), `kind` (`select` or `full`), `dirty` (the working tree differs from HEAD), `skipped` (stage names), `exit, outcome` (`green|red|infra|cancelled`), `wait_s, setup_s, run_s, total_s, split` (always true), `stages` (`{name: {s, exit}}`, exit null when skipped), `selected` (`{n, of}` or null), `cost_usd` (null).

## Remote runner

A remote runner wrapper, named by the environment variable `ORCHESTRA_BOAT_TEST`, may come later. It is optional and never shipped; everything above works without it.
