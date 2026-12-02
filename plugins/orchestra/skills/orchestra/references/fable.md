## 7. The Fable point of view (optional, one at a time)

`orchestra:critic-fable` is the critic on Fable: a third point of view that judges the work and redirects it, so the cheaper agents build from its findings. Use it only where a wrong direction is expensive, at most once at the start and once at the end of a run:
- Start: a planned ask whose shape is a real choice, or a hard-to-reverse change. It never holds the run: it is one `agent()` in the same Workflow as the first wave, and only the planned or risky units are chained on it (their briefs take its directions); every other unit starts at once. Give it the prompt, the ledger and your unit split.
- End, after the review is clean: a diff over about 800 lines, a sensitive change, or the owner asks for it. Write `- [>] fable: end` in the ledger. Give it the prompt, the ledger and the base sha; send its corrections to one repair builder, have one `orchestra:reviewer-light` check that repair (both as `agent()` calls in a Workflow), then mark the line `[x]`.

It ends with PROCEED or REDIRECT. Run one `orchestra:critic-fable` at a time as an Agent call or a top-level `agent()` call in a Workflow script. If it cannot start (no Fable access, a usage limit, an error), send the same brief to `orchestra:critic` (Opus), which follows it and gives the same verdict, and go on. Skip it on a small run.
