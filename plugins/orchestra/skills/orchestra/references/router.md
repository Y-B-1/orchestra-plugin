# Router procedures

### Large work, handoff and triage

Call the Skill tool with `orchestra:large-work`. When context is near its limit, its Hand off section holds the order to try at a phase boundary. When the owner asks for a handoff document or to hand the work to a fresh background agent, read its `references/handoff.md`. When the owner asks to triage issues or PRs, read its `references/triage.md`.

### Architecture survey

Load `orchestra:investigate` in survey mode (a big area is split into slices, one read-only worker each in one Workflow, and a slice that returns nothing is a gap, not a pass), then load `orchestra:decide` for the chosen one.

### Review since a ref

Run `git rev-parse` on the ref, make sure the diff is not empty, take the spec from issue refs in commit messages or ask, then run the §5 review with it; with no spec, say "no spec available" in the brief.

### Deep review

Run two or three `orchestra:reviewer` as `agent()` calls in one Workflow, one with `model: "sonnet"`, with the red-team and cleanliness lenses; give each a scratch folder outside the repo for repro scripts, rerun each finding's command yourself, keep only findings a run proves, merge them by root cause; findings two reviewers share go first. Write each full report to `<git common dir>/orchestra/reviews/<branch>/NN.md`; the final message holds the summary and a count of dropped findings with reasons.

### Candidate designs

Call the Skill tool with `orchestra:large-work`, then read Candidate designs in `<plugin>/skills/large-work/references/spikes.md`.
