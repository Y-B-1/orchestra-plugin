# Source skill coverage

This file lists every skill in mattpocock/skills@59db609 and pstack@47c6f80 and shows where Orchestra 3.3.0 covers each one. Here is how it was checked. Two independent audits read each source skill in full and compared it with the Orchestra text. Each source skill got one of these classes: BETTER, EQUAL, WORSE (a step is missing), UNREACHABLE (the text exists but nothing loads it in the source's situation) or OUT OF SCOPE. The gaps were fixed. A third check then read each row that had been WORSE or UNREACHABLE again, this time against the released text. A row counts as WORSE only when the missing step changes what an engineer does or produces. Orchestra loads its text in these ways. The main session reads the routing table in skills/orchestra/SKILL.md (section 3 for situations, section 4 for unit kinds). Each agent file in agents/ names the role skill it loads (build, review, plan, critique, investigate, operate). Role and situation skills (decide, diagnose, test-quality, frontend-proof, large-work, ship, verify) load only when their situation applies. A file under a skill's references/ folder is read only when a routing row, an agent file or a skill names it. All paths below are relative to plugins/orchestra/.

## Counts

| Pack | BETTER | EQUAL | WORSE | UNREACHABLE | OUT OF SCOPE | Total |
|---|---|---|---|---|---|---|
| mattpocock/skills@59db609 | 3 | 26 | 0 | 0 | 9 | 38 |
| pstack@47c6f80 | 2 | 49 | 0 | 0 | 16 | 67 |

## mattpocock/skills@59db609

| Source skill | Class | Where in Orchestra | How it loads |
|---|---|---|---|
| engineering/grill-with-docs | EQUAL | skills/decide/SKILL.md Interview mode; skills/decide/references/interview.md Glossary, Decision record | Section 3 decide row (grilled or interviewed, a term defined, an ADR) |
| productivity/grill-me | EQUAL | skills/decide/SKILL.md Interview mode | Section 3 decide row |
| productivity/grilling | EQUAL | skills/decide/SKILL.md Interview mode; skills/decide/references/interview.md Round format | Section 3 decide row |
| productivity/wait-what | OUT OF SCOPE | Re-pitching a message; communication, not engineering | |
| engineering/research | EQUAL | skills/investigate/SKILL.md Research mode; agents/investigator-research.md (returns the notes file, the main session saves it) | Section 4 investigator-research row; the agent loads orchestra:investigate |
| productivity/handoff | EQUAL | skills/large-work/references/handoff.md Write a handoff | Section 3 large-work row (the owner asks for a handoff document) |
| engineering/implement | EQUAL | skills/orchestra/SKILL.md sections 4 and 5; agents/builder.md | Coordinator skill in the main session; builder agent file |
| in-progress/claude-handoff | EQUAL | skills/large-work/references/handoff.md Write a handoff (`claude --bg --name`) | Section 3 large-work row (hand the work to a fresh background agent) |
| engineering/prototype | EQUAL | skills/large-work/references/spikes.md Spike, Pick the shape, Capture | Section 3 decide row (wants a prototype); large-work Premises and spikes |
| in-progress/loop-me | EQUAL | skills/decide/references/interview.md Recurring workflows | Section 3 decide row |
| engineering/tdd | EQUAL | agents/builder.md Tests (red first, one slice at a time, expected values from the spec, mock only system boundaries); skills/plan/SKILL.md test seams | Builder agent file, every unit; planner for seams |
| engineering/implement-spec | EQUAL | skills/orchestra/SKILL.md sections 4 and 5; skills/orchestra/references/finish.md | Coordinator skill |
| engineering/retro | EQUAL | skills/orchestra/references/finish.md Retro on request; skills/orchestra/SKILL.md Retro line | Section 3 retro row |
| engineering/wizard | EQUAL | skills/orchestra/references/finish.md Steps only a person can take, and references/wizard-template.sh | Section 3 retro and wizard row |
| productivity/to-questionnaire | EQUAL | skills/decide/references/interview.md Questionnaire | Section 3 decide row (a questionnaire for someone else) |
| in-progress/writing-beats | OUT OF SCOPE | Prose writing | |
| in-progress/chief-of-staff | EQUAL | skills/orchestra/SKILL.md section 4 and /goal; skills/large-work/references/handoff.md and run-log.md; skills/orchestra/references/finish.md | Coordinator skill; commands/goal.md; section 3 large-work row |
| engineering/improve-codebase-architecture | EQUAL | skills/investigate/SKILL.md Survey mode (hot spots, deletion test, cards, ADR check, ADR offer on rejection) | Section 3 survey row, then orchestra:decide |
| engineering/domain-modeling | EQUAL | skills/decide/references/interview.md Glossary, Decision record | Section 3 decide row |
| engineering/to-spec | EQUAL | skills/plan/SKILL.md PRD mode | Section 3 spec, PRD or tickets row; agents/planner.md loads orchestra:plan |
| engineering/to-tickets | EQUAL | skills/plan/references/tickets.md (slices, blockers, expand and contract, quiz, tracker publish) | Section 3 spec, PRD or tickets row; planner Ticket mode |
| engineering/code-review | EQUAL | skills/orchestra/SKILL.md section 5; agents/reviewer.md; skills/review/SKILL.md; skills/review/references/cleanliness.md | Section 3 review a branch or PR row; reviewer agents |
| engineering/setup-matt-pocock-skills | OUT OF SCOPE | Setup for the source pack | |
| engineering/ask-matt | OUT OF SCOPE | Router and help for the source pack | |
| productivity/writing-for-agents | OUT OF SCOPE | Writing style for agent documents | |
| misc/setup-pre-commit | BETTER | skills/ship/references/pre-commit.md | Section 3 ship row (pre-commit hooks) |
| misc/git-guardrails-claude-code | EQUAL | skills/ship/references/guardrails.md | Section 3 ship row (git guardrails) |
| misc/scaffold-exercises | OUT OF SCOPE | Course exercise scaffolding | |
| misc/migrate-to-shoehorn | EQUAL | skills/build/SKILL.md Lever mode (partial-data helpers in test files) | Section 4 builder-mechanical row |
| in-progress/setup-ts-deep-modules | EQUAL | skills/build/SKILL.md Lever mode, module-boundary bullet | Section 4 row "Enforce module boundaries"; builder loads orchestra:build when the brief names a mode |
| engineering/triage | EQUAL | skills/large-work/references/triage.md | Section 3 large-work row (triage issues or PRs) |
| engineering/codebase-design | EQUAL | skills/review/references/architecture-depth.md; skills/plan/references/sketch.md; skills/large-work/references/spikes.md Candidate designs | architecture-depth lens in `skills/orchestra/references/review.md`; planner Sketch mode |
| engineering/wayfinder | EQUAL | skills/large-work/references/map.md | Section 3 large-work row; large-work Map before you cut |
| engineering/diagnosing-bugs | BETTER | skills/diagnose/SKILL.md | Section 3 diagnose row |
| productivity/teach | OUT OF SCOPE | Personal learning | |
| engineering/pr | BETTER | skills/ship/references/pr-body.md | Section 3 ship row |
| in-progress/writing-fragments | OUT OF SCOPE | Prose writing | |
| in-progress/writing-shape | OUT OF SCOPE | Prose writing | |

## pstack@47c6f80

| Source skill | Class | Where in Orchestra | How it loads |
|---|---|---|---|
| architect | EQUAL | skills/plan/references/sketch.md (ground, usage first, design twice, red flags, contract, scrap; a hard-to-reverse shape goes to Candidate designs) | Section 4 refactor row and new feature row; planner Sketch mode |
| arena | EQUAL | skills/large-work/references/spikes.md Candidate designs | Section 3 arena row |
| automate-me | OUT OF SCOPE | Authoring personal mode skills | |
| babysit | EQUAL | skills/ship/SKILL.md Watch a PR until green, Red CI, Review comments, Merge conflicts | Section 3 ship row |
| benchmark-checklist | EQUAL | skills/review/references/measurement.md | Section 3 measurement row; agents/builder.md |
| blast-radius | EQUAL | skills/review/references/blast-radius.md | Section 3 blast-radius row; blast-radius lens in `skills/orchestra/references/review.md` |
| bro | OUT OF SCOPE | Prose restatement | |
| correct | EQUAL | skills/diagnose/references/correct.md | Section 3 correction row (diagnose correct mode) |
| create-formal-verification-skill | OUT OF SCOPE | Formal verification | |
| create-verification-skill | EQUAL | skills/verify/references/driver.md Build | Section 3 verify row (no way to run and drive the real app) |
| deslop | EQUAL | skills/build/references/cleanup.md Slop to remove | `skills/orchestra/references/review.md` (test hygiene), every diff; agents/builder-cleanup.md |
| figure-it-out | EQUAL | skills/large-work/references/run-log.md | Section 3 large-work row |
| fix-ci | BETTER | skills/ship/SKILL.md Red CI | Section 3 ship row |
| fix-merge-conflicts | EQUAL | skills/ship/SKILL.md Merge conflicts | Section 3 ship row |
| get-pr-comments | EQUAL | skills/ship/SKILL.md Review comments | Section 3 ship row |
| how | EQUAL | skills/investigate/SKILL.md How mode | Section 3 how, where or why row |
| in-your-own-words | OUT OF SCOPE | Prompt restatement | |
| interrogate | EQUAL | skills/orchestra/SKILL.md deep review row; skills/review/references/red-team.md | Section 3 deep or adversarial review row |
| ketchup | OUT OF SCOPE | Personal recap | |
| ketchup-video | OUT OF SCOPE | Video | |
| maintain-formal-verification-skill | OUT OF SCOPE | Formal verification | |
| maintain-verification-skill | EQUAL | skills/verify/references/driver.md Maintain | Section 3 verify row (a unit changes a flow the driver covers); verify Pick the part |
| make-pr-easy-to-review | EQUAL | skills/ship/SKILL.md Make it easy to review; skills/ship/references/pr-body.md | Section 3 ship row |
| no-comments | EQUAL | skills/build/references/cleanup.md Slop to remove; skills/review/references/cleanliness.md Comments | `skills/orchestra/references/review.md` (test hygiene), every diff; agents/builder-cleanup.md; cleanliness lens |
| poteto-help | OUT OF SCOPE | Help for the source pack | |
| poteto-mode | OUT OF SCOPE | Mode switch for the source pack | |
| principle-attack-the-premise | EQUAL | skills/diagnose/SKILL.md Attack the premise | Section 3 diagnose row |
| principle-boundary-discipline | EQUAL | skills/review/references/boundaries.md | boundaries lens in `skills/orchestra/references/review.md` |
| principle-build-the-lever | EQUAL | skills/build/SKILL.md Lever mode; skills/large-work/SKILL.md Run in verifiable units | Section 4 builder-mechanical and Lever mode rows |
| principle-encode-lessons-in-structure | EQUAL | skills/orchestra/SKILL.md Retro line; skills/orchestra/references/finish.md Make the next run easier | Coordinator skill |
| principle-exhaust-the-design-space | EQUAL | skills/decide/references/shapes.md | Section 3 decide row |
| principle-experience-first | EQUAL | skills/decide/references/shapes.md | Section 3 decide row |
| principle-explain-the-number | EQUAL | skills/review/references/measurement.md | Section 3 measurement row |
| principle-fix-root-causes | EQUAL | skills/diagnose/SKILL.md; skills/build/SKILL.md All builders | Section 3 diagnose row; builder when a mode is named |
| principle-foundational-thinking | EQUAL | skills/large-work/SKILL.md Freeze the interface | Section 3 large-work row |
| principle-guard-the-context-window | EQUAL | agents/builder.md time cap; skills/large-work/SKILL.md Hand off | Builder agent file; section 3 large-work row |
| principle-laziness-protocol | EQUAL | skills/build/SKILL.md All builders; agents/builder.md smallest change | Builder agent file |
| principle-make-operations-idempotent | EQUAL | skills/review/references/boundaries.md Idempotency | boundaries lens in `skills/orchestra/references/review.md` |
| principle-migrate-callers-then-delete-legacy-apis | EQUAL | skills/build/SKILL.md Migrate mode | Section 4 Migrate mode row |
| principle-minimize-reader-load | EQUAL | skills/review/references/architecture-depth.md Reader load | architecture-depth lens in `skills/orchestra/references/review.md` |
| principle-model-the-domain | EQUAL | agents/builder.md data shape rule; skills/decide/references/shapes.md | Builder agent file; section 3 decide row |
| principle-never-block-on-the-human | EQUAL | skills/decide/SKILL.md Decide-and-log mode; commands/goal.md | Coordinator /goal section; section 3 decide row |
| principle-outcome-oriented-execution | EQUAL | skills/large-work/SKILL.md Run in verifiable units | Section 3 large-work row |
| principle-prove-it-works | EQUAL | skills/verify/SKILL.md Prove it works; skills/orchestra/references/finish.md Evidence; skills/test-quality/SKILL.md | Section 3 verify row; `skills/orchestra/references/finish.md` Evidence |
| principle-redesign-from-first-principles | EQUAL | skills/decide/references/shapes.md | Section 3 decide row |
| principle-separate-before-serializing-shared-state | EQUAL | skills/orchestra/SKILL.md section 4 worktree rule; skills/large-work/SKILL.md Freeze the interface | Coordinator skill |
| principle-sequence-verifiable-units | EQUAL | skills/large-work/SKILL.md Run in verifiable units; skills/ship/SKILL.md Make it easy to review | Section 3 large-work and ship rows |
| principle-subtract-before-you-add | EQUAL | skills/large-work/SKILL.md Freeze the interface; skills/build/references/cleanup.md | Section 3 large-work row; `skills/orchestra/references/review.md` (test hygiene) |
| principle-test-behavior-not-implementation | BETTER | skills/test-quality/SKILL.md A test worth keeping | Section 3 test-quality row |
| principle-type-system-discipline | EQUAL | skills/review/references/types.md | agents/builder.md typed code rule; types lens in `skills/orchestra/references/review.md` |
| recall | OUT OF SCOPE | Personal recap; the in-run resume part is EQUAL in skills/large-work/references/handoff.md Resume | |
| reflect | EQUAL | skills/orchestra/references/finish.md Retro on request | Section 3 retro row |
| setup-pstack | OUT OF SCOPE | Setup for the source pack | |
| sharpen | OUT OF SCOPE | Prompt rewriting | |
| show-me-your-work | EQUAL | skills/large-work/references/run-log.md Decision log | Section 3 large-work row |
| statechart | EQUAL | skills/verify/references/statechart.md | Section 3 verify row (a flow with many states) |
| swarm | EQUAL | skills/orchestra/SKILL.md section 4 Workflow; skills/large-work/references/run-log.md | Coordinator skill |
| tdd | EQUAL | agents/builder.md Tests; skills/build/SKILL.md All builders; skills/diagnose/SKILL.md Prove the fix | Builder agent file |
| teach | OUT OF SCOPE | Explanation style; the engineering part is investigate How and Why modes | |
| technical-writing | OUT OF SCOPE | Prose style | |
| thermo-nuclear-code-quality-review | EQUAL | skills/review/references/cleanliness.md Growth, Code judo (blocking in a deep or thermo review) | Section 3 deep or thermo review row, cleanliness lens |
| thermo-nuclear-review | EQUAL | skills/review/references/red-team.md | Section 3 deep review row, red-team lens |
| thermos | EQUAL | skills/orchestra/SKILL.md deep review row | Section 3 deep review row |
| typescript-best-practices | EQUAL | skills/review/references/types.md | agents/builder.md (read before adding a type, a union, a generic, a public interface or a cast); types lens in `skills/orchestra/references/review.md` |
| unslop | OUT OF SCOPE | Prose style | |
| what-did-i-get-done | OUT OF SCOPE | Personal recap | |
| why | EQUAL | skills/investigate/SKILL.md Why mode | Section 3 how, where or why row |

## Rows still WORSE or UNREACHABLE

None.

## Smaller notes, fixed

The third check also found five smaller loading gaps. None changed a class, and all five are fixed in 3.3.0: the main skill names the types lens for any new type, interface or optional field; the spec row names PRD mode; the cleanup builder may load `orchestra:investigate` why mode when cleanup.md names it; PRD mode applies the `ready-for-agent` label; and the verify row covers a request to audit or update the driver.

## Upstream check for 3.4.0 (2026-11-13)

Both sources were read again at their heads: mattpocock/skills `5863806` (7 commits after the pin) and pstack-claude `f496834` (0.9.137, 98 commits after the pin). Neither added, removed or renamed a skill that Orchestra covers. Taken, at idea level only:

| Upstream change | Orchestra part |
|---|---|
| pstack Orchestrate: pick a retry by its cause; check a late return from a stopped worker against the current tree | `skills/orchestra/references/finish.md`, Units that fail |
| pstack worktree-audit: call a branch merged only by ancestry against `refs/remotes/origin/<base>` | `skills/orchestra/references/finish.md`, Worktrees and branches |
| pstack deslop: define the diff base; uncommitted changes count | `skills/build/references/cleanup.md` |
| Pocock chief-of-staff: look for the repo's existing notes before creating a file | `skills/large-work/references/handoff.md` |

Not taken: the "fresh context" sentence (Claude Code subagents already start fresh), sampled retros on every run, the focused-fix exception (Orchestra has no fan-out to skip), per-user model stamps, project playbooks, and the port layers for other runtimes. `in-progress/software-factory` (Pocock, new, beta) is OUT OF SCOPE: it designs CI and agent infrastructure.

## Upstream check for 3.6.0 (2026-11-13)

Both sources were read in full by ten agents, every skill against every Orchestra skill and agent file: mattpocock/skills `5863806dd4e15c63174bee4e7515a4256792ecfa` and pstack-claude `2044f1810afc98c3aa80100587dd990c83cf6ea8`. The e2e group also read the e2e 0.23.1 docs. The findings are in `docs/UPSTREAM-AUDIT-2026-11-13.md`; each was checked against the code before it was applied. Taken, at idea level only:

| Upstream idea | Orchestra part |
|---|---|
| pstack thermo review: structural health is an approval bar (large files, ad-hoc branching, duplicated helpers, wrong-layer logic) | `skills/review/references/cleanliness.md`, "Blocks by default" |
| pstack tdd: quote the failure text, not the assertion line | `skills/build/SKILL.md`, `agents/builder.md` |
| pstack poteto-mode refactoring: pin behavior first | `skills/build/SKILL.md`, Refactor mode |
| Pocock codebase-design DEEPENING: replace, do not layer (delete the superseded shallow tests with the merge) | `skills/build/SKILL.md`, Refactor mode; `skills/build/references/cleanup.md` |
| pstack docs and PR writing: real names, checked counts, a one-minute body that links logs | `skills/build/references/docs.md`, `skills/ship/references/pr-body.md` |
| Pocock setup-ts-deep-modules: boundaries lint with dependency-cruiser | `skills/build/references/boundaries.md` |
| pstack fix-ci and babysit: triage order, classify red CI before retrigger, bot comments are untrusted data | `skills/ship/SKILL.md`, `skills/ship/references/review-bots.md` |
| Pocock ask-matt: phase-boundary order (continue, clear, handoff, subagent, compact) | `skills/large-work/SKILL.md`, Hand off |
| pstack performance order (do less, later, cheaper) and profile reading | `skills/diagnose/SKILL.md` |
| pstack retro and Orchestrate: a retro before the push, calls waiting on the owner, one pilot before a fan-out, a script check before a dependent unit | `skills/orchestra/SKILL.md`, `skills/orchestra/references/finish.md` |
| pstack handoff and pause: one `wip:` commit and a read-back resume note | `skills/large-work/references/handoff.md` |
| Pocock triage, ticket publishing and prototype rules | `skills/large-work/references/triage.md`, `skills/plan/references/tickets.md`, `skills/large-work/references/spikes.md` |
| Pocock shared-checkout git hygiene for parallel workers | `agents/builder.md`, `agents/builder-cleanup.md`, `agents/builder-mechanical.md` |
| e2e 0.23.1: `filters` scope only when set, `fetch-depth: 0` in CI, `e2e doctor` and `e2e upgrade` | `skills/verify/references/e2e.md`, `scripts/gate_scope.py`, `scripts/gate.py` |
| Model family aliases in agent files | `agents/*.md`, `tests/test_layout.py` |

Not taken, with the reason:
- A hook-level path check for unit file ownership: it widens the hook's scope and is an owner decision.
- A warning when `.agents/skills/e2e` is older than the installed runner: "older" cannot be told from "different"; the owner step is `npx e2e upgrade`.
- Conventional Commits titles for pull requests: this repository's commits are not in that style.
- A failing-test-first commit before the fix: it conflicts with one commit per unit.
- An HTML survey report: presentation only.
- An import-boundary scan item: left to the review lens, since only a repo with a boundary lint has one.
- The `all-tests` label escape for the e2e filter: not shown in the 0.23.1 docs read.
- Port layers for other runtimes and forges, per-user model stamps and project playbooks.


## Agent-design ideas mapped to Orchestra

The request was to read an article on super-agent design (DeepSeekHarness, "Exploring Super-agent Design: Towards a More Autonomous Agent System") in full and implement every idea that fits. This section is the accounting of that request, made before any code: each technique from the article and its prototype repository (dsh-superagent-prototype at 8c32a9d, MIT, a research prototype), plus the three agent-design and CI posts read with it (a CI-speed article by owengretzinger, a test-selection article by o_kwasniewski, and a failure-to-architecture literature review by sermakarevich). One row per technique.

How to read it. Status is one of: covered by FILE; partly covered; not built because REASON; rejected because REASON. The last column is for partly and not built rows only: a mechanical check is a script or hook with no loaded prose (the file that would hold it is named); an experiment is a measured A/B first, run by the rule in `docs/BENCHMARK.md` (keep a change when quality gain in percent minus half the time increase in percent is above zero; differences under about 20% are noise). Numbers are the source's own, quoted with the source; none was reproduced here. The DeepSeekHarness experiments are its own words "synthetic, 5 runs, indicative only". Most results quoted from the literature review are the review's summary of papers, vendor posts and anecdotes, and its author says several gains are vendor claims and mix different executor models.

What was read and what was not: the article text came through a third-party mirror (a machine translation of a Chinese article, as the article itself states), not the live page; images, replies and quote-posts were not read. In the repository, README, docs 000 and 004, the prompts folder and the team prompts were read; docs 001-003 and 005-008, SETUP and the source were not.

### Requested versus recommended to skip

Taken or already covered (no new work): fresh context on retry, typed hand-off, hook-level proof that a reviewer ran, the cost matrix with a forced agent type, a stop hook that checks progress, untrusted text as data, selection and budgets for CI. Recommended to skip, with the reason in the rows below: the router that never reads code or plans (Orchestra's coordinator must read each diff itself), event filtering, thread subscriptions and speculative work (Orchestra acts only on an owner's prompt), a 100-word reply cap, auto-merge rules (only the owner merges). Left open behind a measurement: a coordinator that may not edit, report caps, a blind-reviewer brief, hidden probes, an equal-budget single-versus-team arm.

### DeepSeekHarness article and prototype repository

| # | Idea (source) | Orchestra status | Could it close |
|---|---|---|---|
| D1 | Two levels: a long-lived router that talks to the human, never runs Bash and does not decompose work, and context-isolated workers with full tools and the strongest model (article section 2). | Partly covered: `skills/orchestra/SKILL.md` section 4 sends every unit to a typed worker (`agents/*.md`) and keeps one coordinator. Rejected as stated: the coordinator also plans, writes briefs and does one small unit itself, because a brief that names files and checks is what keeps units disjoint. | Experiment: an arm where the coordinator may not edit or read code, against the current one (article: its single session with a subagent tool and a neutral prompt "never delegated in 5 runs", 20.4/29.5 min p50/p95 and 6.1M cache-read tokens; delegation-first 13.8/29.0 and 10.8M; router design 12.4/15.7 and 23.2M). Home: `bench/bench.py` and `docs/BENCHMARK.md`. |
| D2 | Delegation is not automatic; a prompt must force it (article section 7, the "neutral prompt" arm above). | Covered by `scripts/guard.py`: in a run, an `agent()` call with no type or a general-purpose type is denied (`INHERIT_TYPES`), and `skills/orchestra/SKILL.md` section 4 says every call names a type. | none needed |
| D3 | Event filtering in two paths: code admits by source and allowlist, then an LLM applies written policies (article 3.1; `prompts/admission.md`). | Not built because Orchestra has no inbound event stream: it starts only from an owner's prompt or `/goal`. | none: no input to filter |
| D4 | Admission needs three facts before acting (the project is targeted, intent is expressed, direction is settled), quotes as evidence, quiet ignore when unsure (`prompts/admission.md`). | Partly covered: `skills/decide/SKILL.md` settles an open choice before work and `skills/orchestra/SKILL.md` section 2 decides what needs a plan; there is no per-ask evidence quote. | Mechanical: no. The ledger already holds one line per ask (`lean.py ledger`); an evidence field would add prose to every run with no failure recorded. |
| D5 | Threads as event streams: workers subscribe to a thread, follow-ups pass straight through by code, and several workers may see the same events (article 3.2). Without pass-through the article's run took 31.8M cache-read tokens against 23.2M (+37%), with the same p50/p95. | Not built because there is no thread or subscription layer. Orchestra's rule is the opposite: a changed scope stops the unit and starts a fresh one with the whole new scope, never a chained correction (`skills/orchestra/SKILL.md` section 4). | Experiment only, and only if a thread layer is ever built; none is planned. |
| D6 | Router batching: a decision per trigger batch, measured 1.0 to 2.8 triggers per batch as arrivals go from 1 to 40 a minute (article section 7). | Not built because there is no router loop to batch. | none |
| D7 | Context as a cache: inline likely-needed text, spill long content behind a pointer, start from an id and a summary, inline by locality (article 3.3). | Partly covered: a builder report is at most 30 lines and longer evidence goes to a file (`agents/builder.md`); a recipe shared by three or more briefs goes to a scratch file (`skills/orchestra/SKILL.md` section 4); skills load by one-line description. | Mechanical: a length check on the DONE report in `scripts/stats.py` (it already reads agent transcripts). Whether a tighter cap helps quality is an experiment (the deferred report-cap item). |
| D8 | Chain of recall: every object has an id; inlined ids form a graph the model follows hop by hop (article 3.3). | Not built because Orchestra's objects are files and commit shas that the model already opens by path; there is no id layer to add. | none |
| D9 | Speculative execution: work silently in the background on a signal, deliver only if confirmed (article 3.4). | Rejected because it spends tokens on work nobody asked for (the article gives no cost figure for it) and Orchestra's rule is to act on the owner's asks only. | none |
| D10 | Full duplex: replace a blocking run with start/stop; the result arrives later as a message (article 4.1; `prompts/orchestrator.md`: never wait with sleep or polling, end the turn). | Covered by `skills/orchestra/SKILL.md` section 4 (Workflow `agent()` calls run in the background, the app wakes the session, "never use sleep" to wait) and by `lean.py hook stop`, which stays quiet while a worker runs (`docs/hooks.md`, The Stop hook). The article says full duplex is not on by default even in its own system. | none needed |
| D11 | Routing note of at most 30 words; the router must not add implementation plans, acceptance criteria or checklists, because workers derive requirements from the original source (`prompts/dispatch.md`, `prompts/shared.md`). | Partly covered: a brief carries the ask in the owner's words (`skills/orchestra/SKILL.md` section 4). The cap is rejected because a brief must also name owned files, forbidden files, checks and a time cap; with a cap those disappear and units collide. | Mechanical: no. |
| D12 | The router must not inspect code or logs (`prompts/dispatch.md`). | Rejected because the independence rule needs the coordinator to read each unit's diff: "a builder's done is a claim, not evidence" (`skills/orchestra/references/finish.md`, Own every result). | none |
| D13 | The router writes a fresh human-facing message; it never forwards or compresses a worker's report (`prompts/replies.md`). | Covered by `skills/orchestra/references/finish.md`, Own every result ("never by forwarding a worker's text"). | none needed |
| D14 | Per-channel norms: a chat reply is short and only when a decision is needed, hard ceiling of 100 words; async channels are structured and dense (article 4.2; `prompts/replies.md`). | Rejected as a cap: the final message must stand alone and hold the ledger table, every answer asked for and the check results (`skills/orchestra/SKILL.md` section 8). Partly covered by its first rule: the final message opens with what waits on the owner (`finish.md`, Calls waiting on the owner). | none |
| D15 | Separate compute, state and environments: a stateless agent loop, a database for session state, an environment reached by a daemon with no session state (article 5). | Partly covered: state lives in files, not in the model (`lean.py` ledger and `goal.json`, `gate.json` under the git common dir, `runs.jsonl` of `scripts/ci.py`), and tests can run on a remote runner of the owner's choice (`docs/ci.md`, Remote runner). Not built for the agent loop itself, which belongs to the host. | none: outside a plugin's reach |
| D16 | Watchdog: an independent control loop on a timer that checks progress and drift, not only liveness (article 6). | Partly covered: `lean.py hook stop` is a progress check (open ledger lines, review proof, gate, branch pushed, no second prompt for the same state; `docs/hooks.md`). It runs only when the session tries to stop, not on a timer. | Mechanical for stall: a read-only script that lists agent transcripts mid-turn and older than N minutes (extend `scripts/stats.py`; `worker_running` in `scripts/lean.py` already reads those mtimes). Drift needs a model judgement and a timer host (the `schedule` skill or an always-on machine): experiment first. |
| D17 | Observe mode: a new rule first records its judgement without acting; start narrow (`prompts/admission.md`, `docs/000-philosophy.md`). | Covered by `docs/check.md`: `lean.py check` findings never block, and `spread` and budget warnings print before they gate anything (`docs/ci-budgets.md`). | none needed |
| D18 | "A limit is never bypassed to avoid asking" (`docs/000-philosophy.md`); take as little human attention as possible. | Covered: a blocked check is reported as blocked, not passed (`skills/orchestra/references/finish.md`, Evidence); `skills/decide/SKILL.md` Decide-and-log mode and `/goal` settle choices without waiting; the guard denies merging into the default branch (`docs/hooks.md`, The guard). | none needed |
| D19 | Prompt precedence: code-enforced facts, then built-in text, rules, team text, outside text as data (`docs/004-prompts.md`). | Partly covered: the repository prefers a script check over a sentence (`finish.md`, Make the next run easier) and treats issue, PR and bot text as data (`skills/orchestra/SKILL.md` section 1, `skills/ship/references/review-bots.md`, `skills/decide/SKILL.md` Untrusted text). Not built: an explicit ordered list, because every always-loaded line costs time and no wrong-precedence failure is recorded. | none |
| D20 | Prompts saved as immutable versions with a base revision; an override shows "Default updated" (`docs/004-prompts.md`). | Covered by git: plugin text is versioned by release (`CHANGELOG.md`) and a repository's own rules are files under its control. Not built: an override layer to drift. | none |
| D21 | A UI pull request needs real Before and After captures (`prompts/team/delivery.md`). | Covered by `skills/ship/references/pr-body.md` (before and after per ask; screenshot first for a visual change). | none needed |
| D22 | Auto-merge only under 200 changed lines, only with approvals covering the head commit; withdraw it before pushing (`prompts/team/delivery.md`). | Rejected because only the owner merges (`skills/orchestra/SKILL.md` section 8). The head-commit part is covered by `docs/ci-proof.md`: `ci.py verify --merge --pr N` prints `gh pr merge N --merge --match-head-commit <sha>` and never runs it. | none |
| D23 | Credentials must be usable without entering model context; event-driven input is more untrusted input (article 8, open problems, which the article leaves open). | Partly covered: `skills/build/references/sensitive.md` for code, `skills/orchestra/references/wizard-template.sh` takes secrets by hidden input outside the chat, and outside text is data (D19). Not built: a broker that keeps secrets out of the context window. | none: needs a host feature |
| D24 | Memory over months, sharding the router, agent-to-agent protocols (article 8, open problems). | Not built because the article leaves them open and gives no technique. | none |

### Failure-to-architecture review (sermakarevich)

Its own method: name the failure from traces, find the boundary, read the cost before the gain, define what crosses a boundary as a schema and test the payload, then compare with a single agent at the same token budget.

| # | Idea (source) | Orchestra status | Could it close |
|---|---|---|---|
| S1 | A retry starts in a fresh context seeded with a brief; keep errors inside an attempt and drop them across attempts, pass the lesson, not the trace (level 1; the review quotes -39% accuracy and +112% unreliability for multi-turn, arXiv 2505.06120). | Covered by `skills/large-work/references/run-log.md` (a retry starts fresh with the predicate, kept commits and log rows, never the failed transcript) and `skills/orchestra/references/repair.md` step 6. | none needed |
| S2 | Checkpoint and rewind (level 1). | Partly covered: a commit per working unit and one `wip:` commit with a read-back note (`skills/large-work/references/handoff.md`). Editor-level rewind is a host feature. | none |
| S3 | A typed hand-off between nodes; the review quotes recall 0.32 to 0.55 for team hand-off against 1.00 for a single agent (level 2, arXiv 2603.25723) and 75.2% for a structured relay against 41.2/43.5/22.5% for prose over 2/3/5 hops (arXiv 2603.26993v1). | Covered: builders return `{done, commit, asks, checks, report}` (`skills/orchestra/SKILL.md` section 4, `agents/builder.md`) and the ledger is a file. | none needed |
| S4 | Gate every boundary: check a hand-off before the next node uses it (level 2; 58.4% to 16.2% errors surviving, arXiv 2608.14588). | Covered by `skills/orchestra/SKILL.md` section 4: a dependent unit starts only when its input's commit passes a scripted check, never on the builder's own `done`; `scripts/owns.py` checks that a commit touched only the unit's files. | none needed |
| S5 | A return channel "need more information" with required fields, so a missing input fails before the worker runs (level 2). | Partly covered: a builder that needs another unit's file stops and reports (`agents/builder.md`). There is no required-field check on a brief. | Mechanical: a brief linter in the guard for the fields a brief must hold. Not built because briefs are free text inside a Workflow script and a linter would reject legitimate short briefs; an experiment on first-time-right rate would come first. |
| S6 | Rebuild by inputs, not age: re-run a derived plan when a source changed (level 2; 0/30 stale plans against 30/30, about 15% more tokens, arXiv 2609.03340). | Covered by `scripts/fresh.py` and the `from: path@sha` input line of `skills/plan/SKILL.md`. | none needed |
| S7 | Verified short gists and restorable compression that keeps the path or URL (level 2). | Not built because Orchestra has no summarising layer; hand-offs are files (`handoff.md`). | none |
| S8 | A flat one-line index, progressive disclosure; compact skill descriptions gain 19.0 points against 0.7 for comprehensive ones; nested indexes score worse (0.7479 to 0.3890) (level 3, from the review's cited studies). | Covered by `skills/orchestra/SKILL.md` section 3 (a flat table of situations and the skill each loads) and `tests/test_layout.py` (description length, "Load when"). The numbers are the review's, not measured on Orchestra. | none needed |
| S9 | "Delegate" is itself a tool that needs a rule; the review reports a subagent harness scoring below a plain loop (level 3, LOCA-bench). | Covered by `skills/orchestra/SKILL.md` section 2 and its small-work rule (under about 50 changed lines, do it yourself) and the typed-agent rule of D2. | none needed |
| S10 | Independent proposals before interaction: no shared scratchpad, no peer output in the prompt (level 4). | Covered for review by `skills/orchestra/references/router.md`, Deep review: two or three reviewers in one Workflow, each with its own scratch folder. | none needed |
| S11 | Preassigned work, a single writer, a worktree per writer; the review quotes 63.3% in worktrees against 55.5% in a shared checkout (level 4). | Partly covered, with a different choice: builders share one checkout when their files are disjoint and a worktree is used only when two units must edit one file (`skills/orchestra/SKILL.md` section 4); `scripts/owns.py` checks ownership after the fact. The review's figure is one study; Orchestra's choice is unmeasured. | Experiment: shared checkout against worktree per unit on the benchmark tasks (`docs/BENCHMARK.md`); until it exists the file-ownership check is the guard. |
| S12 | A different model family in the checking seat (level 6; the review quotes cross-model review 56.7% against 42.7% for same-model fresh review). | Partly covered: the deep-review row runs one reviewer on a different model size (`model: "sonnet"`); a different family is not available inside a native Claude session. | none in this edition; the optional provider edition owns it. |
| S13 | The reviewer is assigned by the harness, and an author who can spawn its own reviewer is worth nothing (level 6, takeaways). | Covered by `scripts/review_proof.py`: the Stop hook needs a finished `orchestra:reviewer` agent transcript for the session before `- [x] review: clean` counts (`docs/hooks.md`). | none needed |
| S14 | A blind verifier: the artefact, the task and an external signal, never the author's transcript (level 6). | Partly covered: reviewer briefs carry the diff, the spec and the scan output, not the builder's transcript. Not built as a stated rule because adding a sentence to every reviewer brief costs time; `docs/BENCHMARK.md` records 3.1.0, which put every lesson into every builder and reviewer and was 36% slower with no quality gain. | Experiment: one brief sentence, A/B with the tokens column of `docs/BENCHMARK.md`. |
| S15 | A hidden grader or hidden probes the author cannot see (level 6; the review quotes 56% to 76%, AIRA2). | Not built because it needs probes written per task and costs a second set of tests; `docs/BENCHMARK.md` already uses hidden tests for the benchmark only. | Experiment first (two runs per arm at a few dollars each). |
| S16 | A guard node outside the conversation (level 6; the review quotes attack success 17.6% to 1.75% with a utility drop from 47.7 to 42.7). | Covered in kind by `scripts/guard.py`, a PreToolUse hook that runs outside the model; deliberately small (its scope is a repository decision, not widened here). | none |
| S17 | Log what each node saw and returned; the review quotes agent-level attribution right 53.5% and step-level 14.2% (level 6). | Partly covered: `scripts/stats.py` prints time and tokens per agent type from transcripts (`docs/stats.md`); no per-node record of inputs. | Mechanical: extend `scripts/stats.py` with a transcript-path column; no prose. |
| S18 | Effort rules written into the lead's prompt (one worker for a fact, two to four for a comparison, many for an open question) and chunk-and-reduce with a structured reduce (level 5; vendor system quoted at +90.2% over a single agent with about 15x tokens). | Covered in part: the small-work rule and 5-to-15-minute units (`skills/orchestra/SKILL.md` section 4); an area too big to read is split into read-only slices, one Workflow, and an empty slice is a gap, not a pass (`skills/orchestra/references/router.md` Architecture survey). | none |
| S19 | Run an equal-budget comparison against a single agent before shipping a team (level 4; the review quotes 0.418 single against 0.379-0.388 team at equal budget, arXiv 2604.02460). | Not built as a gate; `docs/BENCHMARK.md` compares Orchestra with plain Claude Code on time, cost and hidden tests and records tokens. | Experiment: add an equal-token single-agent arm to `bench/bench.py`. |
| S20 | Router with measured per-task statistics (level 4); cheaper model after a first landed edit (level 7; the review notes a single large agent at 85% and $2.78 beat plan-then-execute at 84.6% and $3.18). | Partly covered: a fixed matrix (Haiku mechanical, Sonnet builder, Opus review) and per-type timings in `scripts/stats.py`. Not built: routing that learns from the stats, because the stats carry no quality score. | Experiment: add a quality score per agent type from benchmark runs first. |
| S21 | Cache-aware brief ordering (level 7). | Rejected because the project measured it: sibling agents started within 1 s read about 5.2k cached tokens and write about 15k, so brief order cannot help (measured while preparing this release; the run is not recorded in this repository, so treat the figure as unverified here). | none |
| S22 | Budgets per node: turn or step caps, cost caps (level 7). | Covered in part: a time cap in each brief (`agents/builder.md`), a stop limit per goal (`lean.py goal set --limit`), bounded commands (`lean.py run`), CI budgets (`docs/ci-budgets.md`). Not built: a token cap per agent, which the host does not expose to a plugin. | none |
| S23 | Memory writes as reviewed artefacts with a schema and a reason, derivation tracking (level 8). | Partly covered: the retro writes at most three candidates, each with its cheapest home (`skills/orchestra/references/finish.md`, Retro before the push). | Mechanical: a `from: path@sha` line in each memory entry checked by `scripts/fresh.py`. A schema for entries is the deferred memory-entry item; experiment first. |

### CI-speed posts (owengretzinger, o_kwasniewski)

These two posts are about CI, not agent design; they are listed because the same request named them. Numbers are the authors' own and describe one company's repository each.

| # | Idea (source) | Orchestra status | Could it close |
|---|---|---|---|
| C1 | Audit the last 150 runs and split each job into waiting, setup and running (owengretzinger; PR wait 40 min to 2 min, self-reported). | Covered by `scripts/ci_audit.py` and `scripts/ci_log.py` (`docs/ci-budgets.md`, Audit), over the `runs.jsonl` that `scripts/ci.py` writes. | none needed |
| C2 | Run lint, typecheck, build and tests in parallel; the PR takes as long as the slowest (owengretzinger). | Covered by `scripts/ci.py` (stages run concurrently, `docs/ci.md`). | none needed |
| C3 | Shard tests; bigger machines mattered more than more shards (owengretzinger; one 8-minute target to six shards). | Covered in part by `scripts/ci_shard.py`. Machine size is the runner's choice. | none |
| C4 | Run only what the change touches, then test the skip logic by hiding a real change (owengretzinger; all six shards skipped and reported green). | Covered by `scripts/ci_select.py` (an unmapped, deleted or renamed path runs everything) and `scripts/ci_canary.py` (fails when the owners map is emptied) (`docs/ci-select.md`). | none needed |
| C5 | A model filter that skips a test only when under 20% likely affected; changed test, config or lockfile always run; failure means run (o_kwasniewski, `filters`). | Covered for the agentic e2e runner by `scripts/gate_scope.py` and `scripts/e2e_checks.py` (scope check, left-out note); the deterministic owners map comes first (`docs/ci-select.md`). A model filter for unit tests is not built: no skip authority until the canary has data. | Experiment: compare the owners map with a model filter on this repository's own run log. |
| C6 | Put the pre-push check in a hook, not a line in an agents file, because agents skip steps (owengretzinger). | Covered by `docs/ci-proof.md`, `hk.pkl` and `skills/ship/references/pre-commit.md`, and by the Stop and push gates of `docs/hooks.md`. | none needed |
| C7 | Budgets as failing checks, and delete change-detector tests after a failure-log window (not in the posts; additions of the request's own CI prompt). | Covered by `scripts/ci_budget.py` and `docs/ci-select.md` (Deleting tests: never automatic, two weeks of failure log, owner approval). | none needed |
| C8 | Faster tools: a non-GitHub runner, Oxlint for ESLint (2 min to 5 s), a faster typechecker (70 s to under 5 s), Vitest `isolate: false` (100 s to 35 s per shard), a blobless clone, cache seeding from main (owengretzinger, linked Linear post). | Not built because this repository is Python and each is a per-repo measurement; the posts disagree (the Linear post found node_modules caching slower than rebuilding, the other article caches it). A remote runner is reachable only through a command of the user's own (`docs/ci.md`). | Experiment per target repository: run both arms side by side and keep the faster. A "JS/TS defaults" block in `docs/ci.md` is a doc card, not a check. |
| C9 | Strict lint everywhere because agents do not tire of it (owengretzinger, quoting a "black hole of success" post). | Not built: this repository has no code-linter stage (`.orchestra/ci.json` has check stages only); the one planned is lint-check only in `hk.pkl`. | Mechanical: a `lint` stage in `.orchestra/ci.json` once the owner picks a tool. |

### What would close the open rows

Mechanical, no prose: a stalled-worker listing and a DONE-length column in `scripts/stats.py` (D7, D16, S17); a `lint` stage in `.orchestra/ci.json` (C9); a `from:` line plus `scripts/fresh.py` for memory entries (S23). Needs a measured experiment first, by the `docs/BENCHMARK.md` rule and recorded with its tokens column: coordinator that may not edit (D1), report cap (D7), blind-reviewer sentence (S14), hidden probes (S15), shared checkout against worktrees (S11), an equal-token single-agent arm (S19), per-type quality scores for routing (S20), a model filter for unit tests (C5), a drift watchdog on a timer (D16). None of these was run here.
