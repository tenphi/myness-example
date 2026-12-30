---
description: My durable store (my:store) — what to keep there, namespaces and keys, comparing runs, locks, and what never goes in
---

# The store

`my:store` keeps small structured data on this harness's `state` branch, so it survives machines and cloud containers. Run it with `npx -y @harnesspm/cli run my:store -- <command> …` (`--help` lists the commands), or import `store.py` from a script of this harness: find it under the nearest folder above the script that has `dev.harnesspm/scripts/store.py` (the harness root), never by counting parent folders.

## Use it for

- State a skill or workflow needs on its next run, from any machine: a queue's ledger, "last seen" markers, decisions, counters, a handoff note.
- Results you will compare between runs: a report's summary, a baseline, measurements.

## Namespaces and keys

- **One namespace per skill or workflow**, named after it (`handoff`, `perf`). Never write another skill's namespace.
- **Keys are paths.** Group them by prefix (`runs/2026-11-26.json`, `items/42.json`), one key per thing you update on its own: a pass then commits only what changed, and each key keeps its own history.
- A key ending in `.json` must hold valid JSON. Prefer JSON, pretty-printed, so diffs read well.

## Compare runs

- **Snapshots:** `put <ns> runs/<date>.json` each run, then `ls <ns> runs/` and read any two.
- **In place:** `put <ns> latest.json` each run, then `history <ns> latest.json` and `diff <ns> latest.json --from 1` (JSON is normalized before the diff).

## Writing safely

- Each `put` or `rm` is one commit and push (1–2 s). For many keys, `pull <ns> <dir>`, change that folder and `push <ns> <dir>`: one commit. `push` makes the namespace equal to the folder, so a key missing there is deleted: it refuses a folder that was not pulled.
- Writers of different keys never conflict. When only one session may write a namespace at a time, take `lock <ns>` first and release it (`push --release`, or `unlock`). A lock expires after 3 hours, or `--hours <n>`.
- **A lock belongs to its session,** also after a cloud container is replaced: `lock` again renews it. `lock --steal` takes a live lock from another session, so only when I say so.

## Never

- **No secrets:** no tokens, passwords or credentials, even in a private repository.
- **No large artifacts:** values are capped at 1 MB. Screenshots, traces and dumps go elsewhere; store a link.
- **No high-frequency writes or analytics over many rows:** that belongs in a database.
- Never edit the `state` branch by hand, and never merge it into the default branch.
