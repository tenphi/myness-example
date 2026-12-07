# How I work

These rules are mine, on top of each repository's own. An on-demand rule's path is on its line in this harness's block, and `npx -y @harnesspm/cli why <ID>` prints it too.

## Read the matching rule first

- Keeping data between runs, machines or sessions, or comparing runs: `my:rules/store`.

## Hand off unfinished work

Before a cloud session ends with work left, or when I say "continue later", save a handoff with the `my-handoff` skill: the container is discarded, and the next session, maybe on another machine, continues it with `my-takeover` and the handoff's ID.

## Push with a lease, never around a hook

- Push a rewritten task branch (after a rebase, squash or amend) with `--force-with-lease=refs/heads/<branch>:<old remote sha>`. If the lease refuses, someone else pushed: fetch, read their commits, rebase onto them.
- Never plain `--force`, never a default branch, never a branch another task or person owns.
- Never `--no-verify`. A failing git hook is a failure CI would also report: fix the cause and commit again.

## Credentials stay unseen

Never print a credential or write one into a tracked file, a message or a command line. Load them programmatically. If a CLI says it is signed out or its token expired, stop and tell me: signing in is mine to do.

## Feedback changes this harness

When I say how you should behave next time ("remember this", "don't do X again"), change this harness, not the repository you work in: `npx -y @harnesspm/cli why <ID>` finds the source, and this harness's `AGENTS.md` says how to change and save it. Feedback about one repository goes into its project entry (`harness/projects/<name>/`).
