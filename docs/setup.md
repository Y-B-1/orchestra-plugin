# Set up Orchestra in your environment

Seven steps, each a command you can copy. Steps 4, 6 and 7 are optional. Orchestra needs no hosted CI, server or account.

## 1. Prerequisites

Claude Code (`claude` on your PATH), Git, Python 3.11 or newer (`python3 --version`; Orchestra uses only its standard library), and Node only if your repository uses it.

## 2. Install the plugin

```sh
claude plugin marketplace add Y-B-1/orchestra-plugin
claude plugin install orchestra@orchestra-distribution
```

Start a new session (or run `/reload-plugins`). Point a variable at the installed scripts and add the same line to your shell profile (after an update the folder name changes, so open a new shell):

```sh
export ORCH="$(ls -d ~/.claude/plugins/cache/orchestra-distribution/orchestra/* | sort -V | tail -1)"
```

## 3. Set up local CI in your repository

Local CI is the default: `ci.py` runs your checks on your machine and records the result inside `.git`. From your repo root, run `python3 "$ORCH/scripts/ci.py" doctor`. Without a config it prints `gap  config: .orchestra/ci.json is missing or invalid`. Create that file: `setup` commands run first, in order; `stages` run at the same time; `kind` is `lint`, `format`, `typecheck`, `build` or `test`; a stage whose `requires` (a path, a command on PATH, or a shell command that must exit 0 within 10 seconds) is missing prints `SKIPPED` and never counts as passed.

A small JavaScript repo:
```json
{"setup": ["npm ci"], "stages": [
  {"name": "lint", "cmd": "npm run lint", "kind": "lint", "requires": "node_modules"},
  {"name": "unit", "cmd": "npm test", "kind": "test", "requires": "node_modules"}]}
```
A small Python repo:
```json
{"setup": [], "stages": [
  {"name": "lint", "cmd": "ruff check .", "kind": "lint", "requires": "ruff"},
  {"name": "unit", "cmd": "python3 -m unittest discover -s tests", "kind": "test"}]}
```
Then run everything once with `python3 "$ORCH/scripts/ci.py" run --full`. Exit 0 is green, 1 red, 2 a usage or config error, 75 an infrastructure failure with no verdict. More: [ci.md](ci.md), [ci-select.md](ci-select.md), [ci-proof.md](ci-proof.md).

## 4. Optional: commit hooks with hk

[hk](https://hk.jdx.dev) runs hooks on commit and push. Save this as `hk.pkl` in your repo, then run `hk install`:
```pkl
amends "package://github.com/jdx/hk/releases/download/v2.14.0/hk@2.14.0#/Config.pkl"

local ci = "python3 \"$ORCH/scripts/ci.py\""
hooks {
  ["pre-commit"] { stash = "none"; steps { ["ruff"] { glob = List("*.py"); check = "ruff check {{files}}" } } }
  ["pre-push"] { stash = "none"; steps { ["ci"] { check = "\(ci) run --select && \(ci) verify --push" } } }
}
```
Keep `stash = "none"` on every hook: hk's own git stash would hide work that Orchestra's agents share in one checkout. `ci.py doctor` reports a hook that lacks it. `$ORCH` must be exported in the shell that runs git.

## 5. Where to put your instructions

Global, in `~/.claude/CLAUDE.md` (loads in every session):
```md
- For a prompt with more than one ask, load the `orchestra` skill.
- Before a commit run `ci.py run --select`; before a push run the full check through the gate: `python3 "$ORCH/scripts/lean.py" gate unit --full -- python3 "$ORCH/scripts/ci.py" run --full`.
- Never add a hosted CI workflow to a repo: local proof is the default.
```
Per project, in `AGENTS.md` at the repo root (Claude Code reads it when there is no `CLAUDE.md`):
```md
## Checks
- Fast, before a commit: `python3 "$ORCH/scripts/ci.py" run --select`.
- Full, before a push: `python3 "$ORCH/scripts/lean.py" gate unit --full -- python3 "$ORCH/scripts/ci.py" run --full` (for e2e, `gate e2e` or `gate skip e2e REASON`), then `python3 "$ORCH/scripts/ci.py" verify` must exit 0. After a later commit, run `gate unit --scoped -- python3 "$ORCH/scripts/ci.py" run --full` and the e2e gate or skip again.
- No hosted CI workflow: local proof is the default.
```
Starting points: [examples/global-CLAUDE.md](../examples/global-CLAUDE.md) and [examples/project-AGENTS.md](../examples/project-AGENTS.md).

## 6. Optional: a remote runner

To run tests on a machine other than yours, set `ORCHESTRA_REMOTE_RUNNER` to a command of your own. Orchestra calls it as `$ORCHESTRA_REMOTE_RUNNER -- sh -c CMD` and uses its exit code as the verdict; exit 75 means infrastructure failure. A cloud VM service such as boat.dev can be the machine behind it. Orchestra never requires one, ships no wrapper and never starts a run remotely unless you pass `--remote` (config in [ci.md](ci.md)):
```sh
ORCHESTRA_REMOTE_RUNNER=/path/to/your-wrapper python3 "$ORCH/scripts/ci.py" run --full --remote
```

## 7. Optional: T3 Code

T3 Code has its own separate Orchestra edition. This plugin does not need it, and nothing here depends on it.

## Check it works
```sh
python3 "$ORCH/scripts/ci.py" doctor
python3 "$ORCH/scripts/ci.py" run --full
python3 "$ORCH/scripts/ci.py" verify
```
Expected: `doctor` prints `ok` lines and exits 0 (a `gap` line names what to fix). `run --full` prints one `PASS` or `SKIPPED` line per stage and ends with `GREEN: full in N.Ns`. `verify` exits 0 only when all of these hold: HEAD has a full green run with no skipped stage and a clean tree; the test gate has a record (run the full check as `python3 "$ORCH/scripts/lean.py" gate unit --full -- python3 "$ORCH/scripts/ci.py" run --full`, and for e2e either `gate e2e` or `gate skip e2e REASON`; after a later commit, `gate unit --scoped -- CMD` at the new head); and `origin` is reachable with an unmoved default branch. It exits 1 with the reason otherwise (for example `skipped stages: lint` when a tool is missing) and 75 when `origin` cannot be reached. Add build output such as `__pycache__/`, `node_modules/` and `dist/` to `.gitignore`: untracked files make a run count as dirty, and `verify` rejects a dirty run. In a session, `/orchestra:goal TEXT` starts a goal.
