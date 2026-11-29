# CI budgets

Budgets turn the run log into a limit that can only tighten. Two commands, both through `ci.py`:

```
python3 plugins/orchestra/scripts/ci.py audit [--last 150]
python3 plugins/orchestra/scripts/ci.py budget [--calibrate | --ratchet REF]
```

## Audit

`audit` reads `<git common dir>/orchestra/ci/runs.jsonl` (see ci.md) and prints, for the buckets `wait`, `setup`, `run`, `total` and for each stage, the count, p50 and p95 (nearest rank), once for all runs and once per outcome.

- Red, cancelled and infra runs are included: a log of green runs only hides the slow ones.
- Canary lines (`kind: canary`) are excluded.
- A run with `split: false` has only a total; it is counted under `unsplit` and left out of wait, setup and run.
- Targets are shown as a gap (`target p50 60s gap +15s`), never as a threshold: wait 5 s, setup 15 s, slowest job 35 s, lint 1 s, format 1 s, typecheck 5 s, tests 30 s per shard, total p50 60 s and p95 120 s. Stage targets come from the stage `kind` in `.orchestra/ci.json`. The 9 s local hook target is timed by hand.

## Budgets file

`.orchestra/ci-budgets.json` is `{bucket-or-stage: seconds}`. A stage named `wait`, `setup`, `run` or `total` shares its key with the bucket, so avoid those names.

A key has no budget until it has 20 runs (green or red). Before that, `budget` prints `calibrating n/20` and nothing fails.

`budget --calibrate` sets `max(target, ceil(1.10 x p95))` over the last 150 runs, and writes it only when the key is new or the result is lower. It never raises a budget. For `total` the target is the 120 s p95 target.

## When a run fails

`ci.py run` calls `ci_budget.over(line)` after a run. A single run over a budget prints a `WARNING` and nothing more. The run goes red only when the median of the last 5 timed runs of that key, the current one included, is over the budget, and only after 5 runs are logged. One honest slow run therefore never records a red run. Infra and cancelled runs are not timed runs.

## Ratchet

`budget --ratchet REF` exits 1 when `.orchestra/ci-budgets.json` holds a larger number for any key than at `REF`. A line in `.orchestra/budget-waivers` that starts with the key and gives a reason waives it:

```
total the shared runner got slower, measured over 20 runs
```

A line with no reason waives nothing. A file absent at `REF` passes.
