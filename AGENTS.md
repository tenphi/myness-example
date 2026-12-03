# My harness

My personal agent harness. harnesspm adds it on top of every repository I work in, on every machine and in every Claude Code cloud session where I add it. This file says how to change it.

## What is where

| Path | What | Who sees it |
| --- | --- | --- |
| `harness/plugin.json` | The manifest: the harness's name (`my`, the prefix of every unit ID), its scripts, its notes folder, and which repository gets which project entry | harnesspm |
| `harness/dev.harnesspm/rules/` | Rules for every repository. No frontmatter: always on. `description` only: on demand. Rules for one repository go in its project entry. | Every session |
| `harness/skills/` | Skills for every repository, one folder each, named `my-<name>` | Every session |
| `harness/dev.harnesspm/scripts/` | Scripts that `npx -y @harnesspm/cli run my:<name>` runs, declared in `plugin.json`: `store` | Every session |
| `harness/notes/` | Reference notes, read on demand, indexed in `llms.txt` | Every session |
| `harness/projects/<name>/` | A project entry: rules and skills for one repository, matched by its `origin` remote in `plugin.json`. Same layout as `harness/`. | Sessions in that repository |
| `tests/` | Tests for the scripts in `harness/dev.harnesspm/scripts/` | Nobody: they don't ship |
| `README.md`, `bootstrap/`, `.github/` | For people: installing, the claude.ai skill that loads the harness in a cloud session, and CI | Nobody |

In the harness and in each entry, `skills/` is the Agent Plugins standard part, and `dev.harnesspm/` holds harnesspm's own kinds: rules, scripts and hooks.

`npx -y @harnesspm/cli why <ID>` says where a unit's source is, such as `my:rules/workflow`, from any folder.

## Change it

The user's feedback on how an agent behaves ("remember this", "next time do X", "that was slow") is a change to this repository, not to the repository the session works in.

1. **Restate the feedback as behavior**: what an agent should do differently, when, and how you will know it worked. If it could mean two different changes, ask which.
2. **Find what governs it now.** `grep -rn -i "<terms>" harness`. Explain why the current text produced what the user saw: a missing rule, an ambiguous one, two that contradict, or one that sits where the agent does not read it at that step.
3. **Choose the lever.**
   - **A script** when the behavior is mechanical: a check, a sequence of commands, a classification. Prose gets skipped; a script runs the same way every time. Keep a one-line pointer to it in a rule.
   - **A note** in `harness/notes/` when it is reference material an agent looks up (facts, tables, how something works), not something to do. List it in `llms.txt`.
   - **A rule** when it needs judgment. Put it where an agent reads it at the moment it matters: the skill step it applies to, or an on-demand rule named by an always-on line.
   - **A skill** when it is a workflow of several steps that the user asks for by name or situation. Name it in an always-on rule when it must run in a situation.
   - **A deletion** when stale or contradicting text caused it. One canonical statement, linked from elsewhere, beats copies that drift.
   - **Always-on text costs context in every session.** Keep `rules/workflow.md` and each entry's always-on rule to short lines that point at on-demand rules.
   - **A repository's own rules belong to it.** When the fix belongs in a repository for its whole team, say so and propose the change there.
4. **Make the change.** Short imperative rules, the reason after the rule, one paragraph per line (no hard wraps). No machine paths: find a repository by its `origin` remote (in a cloud session, `/home/user/<repo>`), or take a path as an option. When you change a skill's behavior, bump its `metadata.version` (minor for new behavior, patch for a fix). A new unit starts from a template: `npx -y @harnesspm/cli new <kind> <name>` in this repository, or with `--to my` from another one (`--to my --entry` for that repository's project entry).
5. **Check it.**
   - `npx -y @harnesspm/cli@latest check harness` (it validates the project entries too)
   - `python3 -m unittest discover -s tests`, and `bash -n` on changed shell scripts
   - Reread each edited rule as the agent at the step where it applies. Grep for the text it replaces, so nothing still says the old thing.
6. **Save it**, then run `npx -y @harnesspm/cli update` so this machine's outputs pick it up. A running session keeps its loaded rules: tell the user which sessions to reload.

## Save changes

- Commit with a message that says what changed and why, and push to `main`.
- Commit only your own paths. Another session may have uncommitted work in the same working copy: leave it alone and mention it.
- Never put a credential, a token or a machine's absolute path into this repository.
- Never copy private data from the repository you work in into this harness without the user's agreement.
- **The `state` branch** is the store's data (`my:store`, `harness/dev.harnesspm/scripts/store.py`), one namespace folder per skill or workflow. Write it only through the store, from any session, laptop or cloud: that is standing permission to push there. Never edit it by hand, and never merge it into `main`.
