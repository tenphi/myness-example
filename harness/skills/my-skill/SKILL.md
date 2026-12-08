---
name: my-skill
description: Add a skill to this personal harness, or change one of its skills, global or in a project entry. Checks what already covers the workflow, chooses where the skill goes and its name, writes its description and steps, adds references, scripts and tests, bumps its version, names it where it must run, then checks and saves it the way my-improve does. Use when the user says "add a skill", "make a skill for …", "new skill in my harness", "turn this into a skill", "change the <name> skill", "edit the <name> skill", "fix the <name> skill" or "the <name> skill should …", and when an improvement to the harness lands in a skill. For a skill in this harness, use this rather than skill-creator.
metadata:
  version: "1.0.0"
---

# Skill

A skill is a workflow of several steps that an agent loads when the user asks for it by name or situation: a folder with a `SKILL.md` (frontmatter, then the steps), and sometimes `references/`, `scripts/` and `tests/`. This skill adds one to the harness or changes one there. It holds what is particular to skills; the `my-improve` skill holds the rest: finding the clone, the writing style, checking and saving. When you come here directly, run its step 0 first.

**Input.** What the skill should do, or which skill to change and how, in the user's words. Their words are the requirement: quote them where they set a rule.

**Writes.** Files in the harness's clone, saved through `my-improve`. Never a skill that the harness does not own: a repository's own (in its `.claude/skills/`), harnesspm's, a package's, or a link in the agent's skills folder.

## 1. Find what exists

- **List the harness's skills** with their descriptions, in the clone: `grep -H "^description:" harness/skills/*/SKILL.md harness/projects/*/skills/*/SKILL.md`.
- **The request names a skill:** `npx -y @harnesspm/cli why my:skills/<name>` gives its source. When `why` names another owner (a repository, harnesspm, a package), the skill is not the harness's: a team's skill is that repository's to change, so say so and propose the change there.
- **A skill already covers the workflow:** change that one (step 5) rather than add a second. Two skills that answer the same words make the pick a coin toss.
- **Nothing covers it:** make sure it is a skill. A single habit is a rule, facts to look up are a note, and a mechanical sequence is a script (`my-improve`, step 3). Then go on to step 2.

## 2. A new skill: where, name, folder

- **Where:** `harness/skills/` when it applies in every repository; a project entry's `skills/` when it applies only in that repository (`my-improve`, step 3 → *Where it goes*).
- **Name:** `my-<name>`, lowercase words joined by `-`, naming the workflow, not a tool (`my-handoff`). The folder and the frontmatter `name` are the same: agents find a skill by it, and harnesspm never renames one. `harnesspm check` warns about a name without the `my-` prefix.
- **Create it:** `npx -y @harnesspm/cli new skill <name>` in the clone writes `harness/skills/my-<name>/SKILL.md` from a template. For an entry, write `harness/projects/<entry>/skills/my-<name>/SKILL.md` by hand.
- **Frontmatter:**

  ```yaml
  ---
  name: my-<name>
  description: <step 3>
  metadata:
    version: "1.0.0"
  ---
  ```

## 3. Write the description

Until it picks a skill, the agent sees only its `name` and `description`, so the description decides whether the skill runs at all.

- **What it does,** in a sentence or two, with the steps that set it apart.
- **"Use when"**, then the words and situations the user means it for, quoted: "hand off", "continue later", "when a session must stop with work left".
- **Which wins:** when another skill answers the same words (skill-creator, a harnesspm skill, a repository's), say which case this one is for.
- **Limits:** one line, at most 1024 characters. A `: ` or ` #` inside a plain YAML value breaks it: rephrase, or quote the whole value.
- **When it must run in a situation,** not only when asked, a description is not enough: it makes a pick likely, not certain. Also name the skill in an always-on line (step 6).

## 4. Write the body

Write for an agent that has never seen this conversation and reads the skill in the middle of a task, maybe in Codex. A clear skill has this shape:

- **`# <Title>`, then one paragraph:** what the skill is for, what it produces, and why it exists. Where the user set a requirement, note it with the date: a later change then knows it was their call.
- **Input:** what it takes, and what to do without it (list the candidates and ask).
- **Writes:** everything it may change, and what it never does. This is its permission boundary: an unattended run reads it to know where to stop.
- **`## 0. Setup`** when it needs access, rules, clones or tools: how to check each, and what to do when one fails.
- **Numbered steps** (`## 1. …`), each heading saying what to do, with short bullets: the rule first, the reason after.
- **The report:** what the user gets at the end, and in what shape.

Then:

- **Point at rules, don't copy them:** name them by ID. A skill that keeps data between runs uses the store, in a namespace named after the skill (`my:rules/store`).
- **Name operations, not only tools:** Codex runs skills too, with other tool names. Where a step needs a Claude Code tool (`Agent`, `AskUserQuestion`), say what it does, so another agent can use its own.
- **Keep `SKILL.md` to what each step needs,** usually under 150 lines. Detail that only one step needs goes into `references/<topic>.md`, linked from that step with a relative link.
- **Mechanical steps go into a script** in `scripts/`, called as `<skill>/scripts/<name>`, where `<skill>` is the skill's folder, with `unittest` tests in `tests/`. A script that several skills or rules use goes into `harness/dev.harnesspm/scripts/` and `plugin.json` → `scripts` instead.
- **A Codex display name,** if wanted, goes into `agents/openai.yaml` (`interface.display_name`, `interface.short_description`).

## 5. Change an existing skill

- **Read all of it first:** `SKILL.md`, its references, and the scripts its steps run.
- **Change the step where the behavior lives.** A note appended at the end that contradicts a step loses to the step.
- **Remove what the change makes wrong:** grep the skill and the harness for the old behavior.
- **Keep the description true** when what the skill does, or the words that start it, change.
- **Bump `metadata.version`:** major when its callers or its stored data must change (its name, its input, its store keys), minor for new behavior, patch for a fix or clearer wording. A skill without a version starts at `1.0.0`.
- **Rename only with the user's OK:** people and other skills call it by name. Change the folder and `name` together, and every mention (step 6).

## 6. Name it where it must run

- **It must run in a situation:** add one short line that names it to the always-on rule that applies there (`rules/workflow.md`, or the entry's always-on rule), such as "Before a cloud session ends with work left, save a handoff with `my-handoff`".
- **Another skill hands off to it:** name it at that step.
- **Lists that name skills:** `README.md` → *What's inside*, `AGENTS.md`, and the notes. `grep -rn "<a related skill>" harness AGENTS.md README.md bootstrap` finds them. For a rename or a removal, grep the old name.

## 7. Check and save

- **Check it** as `my-improve` step 5 says. `check harness` validates the frontmatter too: `name` equals the folder, and the description's length.
- **Read it as the agent would.** Given only the description, would you pick it for the user's words? Then walk one realistic request through the steps: each says what to do, and when to stop or ask.
- **Save it and tell the user** as `my-improve` steps 6 and 7 say. A new skill appears in sessions that start after `update` links it; a change to an existing skill applies the next time it runs, because its folder is linked, not copied.
