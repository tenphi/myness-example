# Personal agent harness: a starter

A starter for your own **personal agent harness**: how you work, as rules, skills, scripts and notes, that [harnesspm](https://www.npmjs.com/package/@harnesspm/cli) adds on top of every repository you open, for Claude Code and Codex.

Your harness is a git repository you own. Agents read it in every session and improve it when you give feedback ("remember this", "don't do X again"), so the way you like to work follows you across repositories, machines and cloud sessions.

## What's inside

| Path | What |
| --- | --- |
| [`harness/plugin.json`](harness/plugin.json) | The manifest: the harness's name (`my`), its scripts, its notes, and its project entries |
| [`harness/dev.harnesspm/rules/`](harness/dev.harnesspm/rules) | Rules for every repository: `workflow` (always on, a sample of habits worth writing down) and `store` (on demand) |
| [`harness/skills/`](harness/skills) | Skills for every repository: `my-handoff` saves where a task stands under an ID, so another session on any machine continues it with `my-takeover`; `my-improve` turns feedback into a change to this harness, and `my-skill` adds or changes a skill; `my-sync-upstream` brings what is new in this starter into your copy |
| [`harness/dev.harnesspm/scripts/`](harness/dev.harnesspm/scripts) | `store`: a durable keyed store on the `state` branch, with history, diffs and locks (`npx -y @harnesspm/cli run my:store -- --help`) |
| [`harness/notes/`](harness/notes) | Notes agents read on demand: your repositories, cloud sessions |
| [`harness/projects/example-app/`](harness/projects/example-app) | A project entry: rules for one repository only, matched by its `origin` remote |
| [`AGENTS.md`](AGENTS.md) | How an agent changes and saves this harness |
| [`bootstrap/load-harness/`](bootstrap/load-harness) | A fallback for Claude Code cloud sessions without the setup script: a claude.ai skill that loads the harness from inside a session |
| [`tests/`](tests), [`.github/workflows/`](.github/workflows) | Tests for the scripts (a skill's own are in its folder), and CI that runs them with `harnesspm check` |
| [`.upstream.json`](.upstream.json) | The starter your harness came from, and the starter commit it last synced with |

## Make it yours

1. **Copy it** into a new **private** repository (GitHub's "Use this template", or clone and push). It will hold how you work, and its `state` branch your skills' data. Keep `.upstream.json`: it says where your harness came from, so you can sync with it later.
2. **Write how you work** in [`workflow.md`](harness/dev.harnesspm/rules/workflow.md). Its rules are examples: keep what fits, delete the rest, add yours. Keep it short: it is in every session's context.
3. **List your repositories** in [`repos.md`](harness/notes/repos.md). Replace the `example-app` entry with one for a repository of yours (folder and `projects` in `plugin.json`), or delete both.
4. **Name it** (optional): the harness is called `my`, the prefix of every unit ID (`my:rules/workflow`, `my:store`, the `my-handoff` skill). To pick your own, ask an agent: "rename this harness to `alex`". It changes `name` in `plugin.json` and every `my:` and `my-` ID; the store script reads the name by itself.
5. **Check it:** `npx -y @harnesspm/cli check harness` and `python3 -m unittest discover -s tests`. Commit and push.

## Install

**Any machine** (once):

```bash
npx -y @harnesspm/cli add github:<you>/<your-harness>
```

harnesspm keeps one working copy in `~/.harnesspm/harnesses/`, and installs a session-start hook that fetches its newest commits. Agents edit and push from that copy (`npx -y @harnesspm/cli why <ID>` names the file), and an update never overwrites unpushed work.

**Claude Code cloud session:** attach the harness's repository to the environment, next to the repositories you work in, and add one line to its setup script ([`harness/notes/cloud-sessions.md`](harness/notes/cloud-sessions.md)). The setup script runs as you, before the agent starts, so the harness's hooks work from the first turn, and no skill is needed.

For an environment without that line, the [`load-harness`](bootstrap/load-harness/SKILL.md) skill loads the harness from inside a session: replace `OWNER` and `REPO` in it, upload it to claude.ai, and say "load my harness". Rules and skills apply at once, but hooks and permissions wait for a person, because an agent cannot grant itself permissions.

## Change it

Tell an agent what it should do differently, in any session. The always-on rule sends it to the [`my-improve`](harness/skills/my-improve/SKILL.md) skill: it edits this repository, checks it with `npx -y @harnesspm/cli check harness`, and pushes to `main`. To add or change a skill, say so: [`my-skill`](harness/skills/my-skill/SKILL.md) adds the steps particular to skills. `npx -y @harnesspm/cli update` brings the change to a machine; the next session start does it by itself.

To add a unit by hand, start from a template: `npx -y @harnesspm/cli new rule|skill|script|hook|agent|mcp <name>`.

## Stay up to date

This starter keeps growing: new skills, better rules, fixed scripts. To bring them into your copy, say "sync with upstream" in a session. The [`my-sync-upstream`](harness/skills/my-sync-upstream/SKILL.md) skill compares each file with the starter version you started from: it takes the starter's changes to files you never changed, merges the ones you both changed, leaves what you made your own (your repositories, project entries, harness name, and the units you removed), and asks you before it decides anything else. `.upstream.json` records the starter commit you last synced with, in the same commit as the synced files. There you can also list files that are yours alone under `own` (a README you rewrote), so syncs leave them, and map a starter file you keep at another path under `paths`, so syncs merge into it.

Copied the starter before it had this skill? Tell an agent: "Sync my harness with github.com/tenphi/myness-example: follow `harness/skills/my-sync-upstream/SKILL.md` from there".

## Practices built in

- **Feedback changes the harness, not the repository.** One always-on line routes "remember this" to the `my-improve` skill, which says how to find the governing text, pick the right lever and save the change.
- **Little always-on text, details on demand.** `workflow.md` holds short lines that point at on-demand rules, skills and notes, because always-on text costs context in every session.
- **Data lives on its own branch.** The store keeps skills' state on the `state` branch of this same repository: every machine and cloud session reaches it through the clone, every write is a commit (so history and diffs come free), and `main` stays clean. One namespace per skill, locks when only one session may write, no secrets, nothing large.
- **Scripts for mechanical work, with tests.** A check or a sequence of commands goes into a script, declared in `plugin.json` or kept in the skill that runs it, so it runs the same way every time; tests and CI keep it working.
- **Rules for one repository stay with that repository.** A project entry applies only where its `origin` remote matches, so other repositories never pay for its context.
