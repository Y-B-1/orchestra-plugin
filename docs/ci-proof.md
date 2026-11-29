# ci.py verify and doctor

```
python3 <plugin>/scripts/ci.py verify                          # is HEAD proven?
python3 <plugin>/scripts/ci.py verify --push                   # pre-push: any green line for HEAD
python3 <plugin>/scripts/ci.py verify --merge --pr N           # prints the merge command, never runs it
python3 <plugin>/scripts/ci.py doctor                          # one ok or gap line per setup check
```

## The proof

The proof is the last full green line in `runs.jsonl` for HEAD (fields in `docs/ci.md`). `verify` exits 0 only when all hold:

- the gate record exists for HEAD (`gate status` has nothing missing);
- the line has `head` equal to HEAD, `tree` equal to `HEAD^{tree}`, `exit` 0, `kind` `full` and no `selected`, `dirty` false, `skipped` empty, and `shards.union_ok` true when `shards` is present;
- the default branch of `origin`, read with `git ls-remote` (never a local ref), equals the line's `base_tip` and is an ancestor of HEAD.

Any miss exits 1 and prints the reason: `no full run for HEAD`, `tree differs`, `dirty`, `skipped stages`, `shards`, `main moved: rerun`. An unreachable remote exits 75: no verdict, never green, never red. A later commit, an amend or a merge of the base changes HEAD, so the proof must be rerun.

`verify --push` runs nothing and passes on a green `select` or `full` line for HEAD with a clean tree equal to HEAD's tree; canary and remote lines never count. A `remote` line is also no proof for `verify`. Use it in a pre-push hook after `ci.py run --select`.

`verify --merge --pr N` runs nothing: it applies every `verify` condition to the run log, reads the PR head with `gh pr view`, requires it to equal HEAD, then prints `gh pr merge N --merge --match-head-commit <sha>`. The owner runs it; Orchestra never merges. An unreadable PR exits 75.

A canary line (`kind` `canary`) older than 7 days prints a warning and changes nothing.

## A second full run after a repair

The gate allows one `--full` unit run per branch. After a repair commit, rerun the full proof as a scoped run:

```
python3 <plugin>/scripts/lean.py gate unit --scoped -- python3 <plugin>/scripts/ci.py run --full
```

## doctor

`doctor` prints `ok` or `gap` for: `.orchestra/ci.json` valid; `.orchestra/ci-budgets.json` a JSON object when present; every hook in `hk.pkl` setting `stash = "none"`; every stage command resolvable (a stage whose `requires` is missing is skipped by design); `ORCHESTRA_REMOTE_RUNNER` set when the config has `"remote": true`; `ruff` on PATH when the repo tracks Python. Exit 1 on any gap.

## hk.pkl

[hk](https://hk.jdx.dev) runs the hooks. `pre-commit` runs `ruff check` on staged Python files: lint only, no formatter, because a formatter would rewrite files the two plugin editions keep byte-identical. `pre-push` runs `ci.py run --select` then `ci.py verify --push`. Every hook sets `stash = "none"`, since hk's git stash conflicts with the no-stash rule.
