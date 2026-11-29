# stats.py

`python3 scripts/stats.py [--session ID] [--json]` answers "which agent type is slowest or most expensive" for one session. Run it at the retro, before you change a routing rule.

It reads the session's subagent transcripts and their `agent-*.meta.json` files under the project's session folder (any depth, so Workflow agents count). Without `--session` it uses the newest session of the current directory's project.

One line per `agentType`, sorted by name:

`orchestra:builder count=2 time=70s in=11 out=7 cache_write=103 cache_read=1004`

- `count`: agents of that type.
- `time`: the sum, over its agents, of last minus first timestamp of each transcript. Agents run in parallel, so this is work time, not elapsed time.
- `in`, `out`, `cache_write`, `cache_read`: summed from the assistant usage records, each message id counted once (a streamed message repeats its id; the last record is used).

`--json` prints `{"agents": {type: {count, seconds, input, output, cache_write, cache_read}}, "skipped": N}`.

A file that cannot be read or parsed (bad meta, missing or empty transcript) is skipped and reported as `skipped N`. A session with no records prints `no subagent records`. The exit code is 0 either way. No network, no model calls, standard library only.
