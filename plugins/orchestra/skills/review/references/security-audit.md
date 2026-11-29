# Security audit wiring

`orchestra:security-audit` is vendored from upstream and unchanged. This file says when and how Orchestra calls it.

## Guidance mode (default)
- Call it when `lean.py check` prints `sensitive` or the diff crosses a trust boundary (new input, auth, a parser, a webhook, a file or process boundary). Use only the parts that fit; write no output directory and no artifacts.
- Pick companion files from the diff: sign-in, sessions, tokens, CORS or CSRF: `WEB-PROTOCOL-AND-AUTH.md`. Tenant scoping, deletes, exports: `DATA-ISOLATION-AND-LIFECYCLE.md`. Prompts, tools, model output: `AI-AND-LLM.md`. Browser code: `CLIENT-SIDE.md`. Queues, RPC, webhooks: `PROTOCOLS-RPC-AND-MESSAGING.md`. Infra, CI, deploy files: `CLOUD-AND-DEPLOYMENT.md`, `SUPPLY-CHAIN-AND-RELEASE.md`. Native code: `MEMORY-SAFETY-AND-BINARY.md`. Unbounded loops, sizes, limits: `RESOURCE-EXHAUSTION-AND-AVAILABILITY.md`. Desktop, mobile, local sockets: `DESKTOP-MOBILE-AND-LOCAL-IPC.md`.

## Full audit
- Only on an explicit audit, pen-test or full-review request. The orchestra row routes it through `orchestra:large-work` first: it is a long run with a budget.
- Roles: upstream's `general` agents (hunters and verifiers) run as `orchestra:reviewer`; its `research` agent and reconnaissance run as `orchestra:investigator`. Never use `orchestra:investigator-research`: it has web tools, and the audit allows no external network.
- Pass the output directory in every brief, a new path outside the repo (the skill's default is under the home directory). The coordinator alone writes the shared run files.
- Source inspection is read-only. Run target code only in a disposable remote runner (a wrapper named by `ORCHESTRA_REMOTE_RUNNER`, with no secrets and no network). Without one, report the finding as `needs_validation` with the missing fact; do not run it locally.

## Unavailable
- If the skill cannot be loaded, say so in the report and apply the Security lens of `orchestra:review` inline.
