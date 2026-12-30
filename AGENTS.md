# My harness

My personal agent harness. harnesspm adds it on top of every repository I work in, on every machine and in every Claude Code cloud session where I add it. This file says how to change it.

## What is where

| Path | What | Who sees it |
| --- | --- | --- |
| `harness/plugin.json` | The manifest: the harness's name (`my`, the prefix of every unit ID), its scripts, its notes folder, and which repository gets which project entry | harnesspm |
| `harness/dev.harnesspm/rules/` | Rules for every repository. No frontmatter: always on. `description` only: on demand. Rules for one repository go in its project entry. | Every session |
| `harness/skills/` | Skills for every repository, one folder each, named `my-<name>`, with the skill's own `scripts/` and `tests/` when it has any. `my-create-factory` also holds what all factories share: a change to its shared files reaches every `my-<name>-factory` skill | Every session |
| `harness/dev.harnesspm/scripts/` | Scripts that `npx -y @harnesspm/cli run my:<name>` runs, declared in `plugin.json`: `store` | Every session |
| `harness/notes/` | Reference notes, read on demand, indexed in `llms.txt` | Every session |
| `harness/projects/<name>/` | A project entry: rules and skills for one repository, matched by its `origin` remote in `plugin.json`. Same layout as `harness/`. | Sessions in that repository |
| `tests/` | Tests for the scripts in `harness/dev.harnesspm/scripts/` | Nobody: they don't ship |
| `.upstream.json` | The starter this harness was copied from, and the starter commit it last synced with. The `my-sync-upstream` skill writes it. | Nobody |
| `README.md`, `bootstrap/`, `.github/` | For people: installing, the claude.ai skill that loads the harness in a cloud session, and CI | Nobody |

In the harness and in each entry, `skills/` is the Agent Plugins standard part, and `dev.harnesspm/` holds harnesspm's own kinds: rules, scripts and hooks.

`npx -y @harnesspm/cli why <ID>` says where a unit's source is, such as `my:rules/workflow`, from any folder.

## Change it

The user's feedback on how an agent behaves ("remember this", "next time do X", "that was slow") is a change to this repository, not to the repository the session works in.

Follow the [`my-improve`](harness/skills/my-improve/SKILL.md) skill, also when you edit this repository directly: restate the feedback as behavior, find what governs it now, choose the lever and where it goes, make the change, check it, save it. For a skill, [`my-skill`](harness/skills/my-skill/SKILL.md) adds the steps particular to skills.

## Save changes

- Commit with a message that says what changed and why, and push to `main`.
- Commit only your own paths. Another session may have uncommitted work in the same working copy: leave it alone and mention it.
- Never put a credential, a token or a machine's absolute path into this repository.
- Never copy private data from the repository you work in into this harness without the user's agreement.
- **The `state` branch** is the store's data (`my:store`, `harness/dev.harnesspm/scripts/store.py`), one namespace folder per skill or workflow. Write it only through the store, from any session, laptop or cloud: that is standing permission to push there. Never edit it by hand, and never merge it into `main`.
