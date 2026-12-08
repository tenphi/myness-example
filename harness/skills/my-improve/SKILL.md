---
name: my-improve
description: Apply an improvement to this personal harness, from feedback or a passing mention in any session. Restates it as behavior, finds the text that governs it now, chooses the lever (rule, note, script, skill or deletion) and where it goes (every repository, or one repository's project entry), makes the change, checks it with harnesspm and pushes it to main. Use when the user says "remember this", "next time do X", "don't do X again", "always …", "never …", "that was slow", "improve my harness", "add a rule", "add a note" or "fix the <ID> rule", or mentions any other improvement to how agents work for them, and when a lesson from a task should outlive the session. For this harness, use this rather than harnesspm-improve.
metadata:
  version: "1.0.0"
---

# Improve

This harness is how the user works, as rules, skills, scripts and notes that harnesspm adds on top of every repository. Feedback on how an agent behaves is a change to the harness, not to the repository the session works in. This skill makes that change from any session and saves it, so every later session follows it. It is the one procedure for changing the harness: its `AGENTS.md` points here, and the `my-skill` skill adds the steps particular to a skill.

**Input.** The improvement in the user's words, or a lesson from this task. Their words are the requirement: quote them where they set a rule. Several improvements in one message: take each through steps 1 to 4, then check and save them together, one commit each.

**Writes.** Files in the harness's clone, committed and pushed to `main` the way its `AGENTS.md` says. Never the repository the session works in: its own rules belong to its team (step 3).

**Mid-task.** Make the change when it comes up, then go back to the task. The harness change and the task never share a branch or a commit.

## 0. Find the clone

- **Where it is:** `npx -y @harnesspm/cli why my:rules/workflow`. Its `owner` line names the harness's clone (`added <folder>`; in a cloud session, `/home/user/<repository>`), and `rules` its `AGENTS.md`. Every path below is in that clone.
- **No clone:** in a cloud session, load the harness first (the `load-harness` skill, or the harness's `harness/notes/cloud-sessions.md`). Elsewhere, stop and tell the user.
- **Start from the newest `main`:** `git -C <clone> fetch origin main`, then `git -C <clone> merge --ff-only origin/main`. When the merge refuses, the clone has commits that are not on `main`: read them, leave them as they are, and tell the user. Leave another session's uncommitted changes as they are too, and mention them.
- **The layout:** `AGENTS.md` → *What is where*.

## 1. Restate it as behavior

- Say what an agent should do differently, when, and how you will know it worked.
- If it could mean two different changes, ask which.
- A complaint about one run ("that was slow") becomes a change only once you know what caused it: step 2 finds that.

## 2. Find what governs it now

- **By ID:** `npx -y @harnesspm/cli why <ID>` for a unit the user named, or one in the session's harness block (each line ends with its ID, such as `my:rules/store`).
- **By text:** `grep -rn -i "<terms>" harness AGENTS.md` in the clone.
- **Explain why the current text produced what the user saw:** a missing rule, an ambiguous one, two that contradict, or one that sits where the agent does not read it at that step. Tell the user in a line or two: the cause decides the lever.

## 3. Choose the lever and where it goes

The lever:

- **A script** when the behavior is mechanical: a check, a sequence of commands, a classification. Prose gets skipped; a script runs the same way every time. Declare it in `plugin.json` → `scripts`, test it in `tests/`, and keep a one-line pointer to it in a rule.
- **A note** in `harness/notes/` when it is reference material an agent looks up (facts, tables, how something works), not something to do. List it in `harness/notes/llms.txt`.
- **A rule** when it needs judgment. Put it where an agent reads it at the moment it matters: the skill step it applies to, or an on-demand rule named by an always-on line.
- **A skill** when it is a workflow of several steps that the user asks for by name or situation, or when the change is inside an existing skill: follow the `my-skill` skill for that part, then come back for steps 5 to 7.
- **A deletion** when stale or contradicting text caused it. One canonical statement, linked from elsewhere, beats copies that drift.
- **Always-on text costs context in every session.** Keep `rules/workflow.md` and each entry's always-on rule to short lines that point at on-demand rules, skills and notes.

Where it goes:

- **Every repository:** `harness/` itself.
- **One repository:** its project entry, `harness/projects/<name>/`, matched by the repository's `origin` remote in `plugin.json` → `projects`. A repository without one: add the folder and map its remote first.
- **A repository's own rules belong to it.** When the fix belongs in a repository for its whole team, say so and propose the change there instead of a harness rule.

## 4. Make the change

- **Short imperative rules,** the reason after the rule, one paragraph per line (no hard wraps).
- **No machine paths:** find a repository by its `origin` remote (in a cloud session, `/home/user/<repo>`), or take a path as an option.
- **No private data** from the repository you work in without the user's agreement.
- **A new unit starts from a template:** `npx -y @harnesspm/cli new <kind> <name>` in the clone, for a `rule`, `skill`, `script`, `hook`, `agent` or `mcp`. An on-demand rule has only `description` in its frontmatter; an always-on rule has none.
- **A skill's behavior changed:** bump its `metadata.version` (`my-skill`, step 5).
- **Names and lists stay true:** when you add, rename or remove a unit, update every place that names it: `AGENTS.md` → *What is where*, `README.md`, the notes, other rules and skills (`grep -rn "<name>" harness AGENTS.md README.md bootstrap`).

## 5. Check it

- `npx -y @harnesspm/cli@latest check harness` in the clone. It validates the project entries too, and prints the always-on size: that should grow only when the change is meant to be always on.
- `python3 -m unittest discover -s tests`, each changed skill's own tests if it has any (`python3 -m unittest discover -s <skill folder>/tests`), and `bash -n` on changed shell scripts.
- **Reread each edited rule as the agent at the step where it applies:** would it do the right thing with only that text? Grep for the text it replaces, so nothing still says the old thing.

## 6. Save it

- **Commit** only your own paths, with a message that says what changed and why, as `AGENTS.md` → *Save changes* says.
- **Push to `main`:** `git -C <clone> push origin HEAD:main`. Refused because someone else pushed: fetch `origin main`, rebase onto it, check again, push.
- **Bring it to this machine:** `npx -y @harnesspm/cli update`. It also links a new skill into the agent's skills folder. What it lists as waiting for a person (a new skill's `Skill(<name>)` permission, a hook) an agent cannot grant: pass it on to the user in step 7.

## 7. Tell the user

- **What changed:** the units, by ID, and the commit.
- **What it fixes:** the cause from step 2, and how you will know it worked.
- **Which sessions to reload:** a running session keeps the rules and the list of skills it started with. A change inside an existing skill applies the next time the skill runs.
- **What is left:** a change proposed in another repository, a check that failed, anything you did not change.
