# Cloud sessions

A Claude Code cloud session works on fresh clones in `/home/user/<repo>`, and its container is discarded later. This harness is a repository too, so a session gets it like any other: attached, cloned, then added with harnesspm.

## Load it with the environment's setup script

1. **Attach the harness:** add its repository to the environment's Repositories, next to the repositories you work in, and select it in each session. A setup script reaches a private repository only that way.
2. **Add it:** end the environment's setup script with this line, with the harness's folder name in place of `<harness>`:

   ```bash
   if [ -d /home/user/<harness> ]; then (cd /home/user && npx -y @harnesspm/cli@latest add /home/user/<harness>) || echo "[setup] the harness failed: say 'load my harness' in the session"; fi
   ```

The setup script runs as you, not as an agent, so the harness's hooks and permissions are granted too. Run from `/home/user`, the folder above the clones, `add` applies the harness in every attached repository at once: its global rules land in `~/.claude/CLAUDE.md`, and each repository's project entry in that repository's `CLAUDE.local.md`.

## Load it from inside a session

Without the setup script, the `load-harness` skill in `bootstrap/` does the same from inside a session. Upload it to claude.ai once (Customize → Skills → + → Create skill → Upload a skill, as a ZIP of the `load-harness` folder): claude.ai skills load in every cloud session, so "load my harness" works in any of them. Rules and skills apply at once. Hooks and permissions stay pending, because an agent cannot grant itself permissions.

## A repository attached later

It arrives after the harness was applied, so it has no project entry yet. Run `cd /home/user && npx -y @harnesspm/cli@latest sync`, then read the repository's `CLAUDE.local.md` before changing files there.

## Durable state

A container loses its local files when it ends. Skills that remember things keep them in `my:store` (`my:rules/store`), on this harness's `state` branch, which every session reaches through the attached clone. Unfinished work gets a handoff before the session ends: `my-handoff` saves it under an ID, and `my-takeover` continues it in another session.

## Save changes from a session

The attached clone is the harness's source, so an improvement is an edit there, a commit and a push, as the harness's `AGENTS.md` says. Push before the session ends: the container is discarded later.
