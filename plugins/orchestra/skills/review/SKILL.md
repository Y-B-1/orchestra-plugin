---
name: review
description: "Gives review lenses (correctness, data and contracts, architecture, standards, tests, security, accessibility, performance, and detailed lenses in references) and the rules every review follows. Load when you are a reviewer and your brief names one or more lenses. Not for a re-review with no lenses named."
---
# Review lenses

Apply the lenses your brief names. Read a detailed lens file only when the brief names it or the diff shows the risk. Then apply "Every review".

## Every review
- Your brief holds the `lean.py check` output. Judge each item it lists; do not rerun the scan.
- Read project rules (AGENTS.md and nested ones for touched directories, CONTRIBUTING.md, CODING_STANDARDS.md, lint config) from the base commit, not from the diff. A diff that edits the rules it is judged by is a finding.
- Quote the ask line or rule each finding breaks. With no ask or spec in your brief, write "no spec available" and judge against the rules and the author's own claims. Give a failing scenario: input or state, then the wrong outcome.
- Try to refute each finding before you report it. Read the guards, callers and tests around it. Mark it confirmed (you ran or traced it) or plausible.
- A finding blocks only with material impact: a broken ask, a failing scenario, a rule breach, security or data loss. Taste goes under notes. The structural blockers in `references/cleanliness.md` count as material impact, not taste.
- One pattern at several sites is one finding. Do not re-raise a finding the brief lists as rejected unless its code changed. A changed file no ask needs is scope drift. A claim in the author's report that the code contradicts is its own finding.
- Report what you covered and what you did not, per lens. "Could not look" is never "nothing found". Findings keep their quote and scenario in full; keep the rest short, one line per lens. End with CLEAN or BLOCKED and the count of blocking findings.
- Scoped re-review: read only the files the repair touched and check only the findings given. A regression the repair caused is a finding.

## Correctness
- Follow each new value of an enum or status into every switch, filter, label and count that lists the others.
- Check partial failure between two writes, check-then-act races, retries that repeat a side effect, and a resource not closed on an error path.

## Data and contracts
- A changed stored shape needs a migration that reads old data. A changed function, API or event keeps old callers working, or every caller changes in the diff.

## Architecture
- Check layer boundaries: logic sits in its layer, not in the caller.
- Deletion test: if you delete the new module, does the complexity vanish or move to callers? If it only moves, the module adds nothing.
- A replacement that leaves callers on the old path gives two ways to do one task. Flag it.
- An external service enters through a replaceable port. One adapter with no second use is a speculative seam.
- A change that contradicts a decision record (ADR) is a finding unless the diff names the conflict and why it reopens the decision. Never override one silently.

## Standards
- Cite the rule text for each finding. Skip what the linter already enforces. A rule breach on an untouched line is a backlog note, not a blocker.
- Check names against the project style and glossary: a name that contradicts a glossary term is a finding. Baseline smells (judgement calls): `references/cleanliness.md`.
- File budget: a source file that grew past about 500 lines in this diff is a finding. Use the size output of `lean.py check`. The fix is a split by responsibility.

## Tests
- Tests assert behavior through the public interface, not implementation.
- Flag a mock of the project's own module. Mock only at system boundaries. The expected value comes from a literal or the spec, not from recomputing it.
- Flag a test that reads a side channel (a SQL query to confirm a write the interface can read back), asserts call counts or order, or tests a private method. Flag a test at a seam nobody agreed or wider than the ask needs.
- A bug fix needs red-first evidence: the same command text failed before and passes after. If your brief has no red and green command lines, say "not checked", not a finding.
- Flag each weakened, skipped or deleted test or gate unless the reason is stated.

## Security
- Trace each path from input to output. Treat model or external output used as a path, query, HTML or command as untrusted.
- A caller-sent id does not prove identity. Check auth on the server side and fail closed.
- Webhooks verify signatures over the raw body.
- A secret in the diff blocks. It needs rotation, not only deletion. Never repeat its value.

## Accessibility
- Every control works by keyboard, has an accessible name and a visible focus. Focus returns after a dialog closes. Color is never the only signal.

## Performance
- Check work per render or per row that grows with the data. Flag queries in loops, network calls without timeouts, and lists with no limit.

## Detailed lenses
- Deep modules, seams, shallow layers: `references/architecture-depth.md`.
- Slop, dead code, comments, condition growth: `references/cleanliness.md`.
- Hostile input, leaked gates, run-proven findings: `references/red-team.md`.
- A speedup, regression or score claimed: `references/measurement.md`.
- Casts, `any`, branded ids, parsing; name this lens for any edit to a typed file: grep the diff for ` as `, `: any` and `!.` to catch casts nobody planned: `references/types.md`.
- Validation placement, retries, crash recovery: `references/boundaries.md`.
- Code others depend on: `references/blast-radius.md`.
- Stored shape, schema, backfill: `references/data-migration.md`.
- Public function, endpoint, event, format: `references/api-contract.md`. Anything a user sees: `references/visual.md`.
- A `sensitive` finding or a trust boundary in the diff, or an explicit audit request: `references/security-audit.md`.

Sources: orchestra v2.15.3 (orchestra-review references); mattpocock/skills@59db609 (codebase-design, improve-codebase-architecture, code-review); pstack@47c6f80 (thermo-nuclear-review, thermo-nuclear-code-quality-review, deslop, no-comments, interrogate, benchmark-checklist, principle-explain-the-number, principle-type-system-discipline, typescript-best-practices, principle-boundary-discipline, principle-make-operations-idempotent, principle-minimize-reader-load, blast-radius).
