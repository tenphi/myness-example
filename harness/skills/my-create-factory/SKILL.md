---
name: my-create-factory
description: "Create a factory: a skill that runs one long-lived session, which keeps looking for tasks of one kind and moves each one to done through the user's own workflow. A task is anything with an ID, such as a pull request to review, a Linear, Asana or GitHub ticket, or a message to answer. Works out the source, the stages, what the factory does alone and what it asks, how it wakes (a schedule, or self-timed), and a dashboard made for the user with decision cards and notifications. Asks once for what only the user can decide, then writes, checks and saves the skill. Also holds what all factories share. Use when the user says \"create a factory\", \"make a factory for X\", \"a PR review factory\", \"a factory that handles my tickets\", \"turn this into a factory\", or wants a session that keeps working through a queue for days. To start or run a factory that exists, use that factory's own skill."
metadata:
  version: "1.0.0"
---

# Create a factory

A factory is one long-lived session that looks for tasks of one kind and moves each of them to done, through the workflow the user describes. The user's time goes only to what an agent can't decide, and that reaches them on a dashboard made for them. What a task is, which steps it goes through and what the dashboard shows are all the user's choice. This skill turns those choices into a new skill, `my-<name>-factory`, which the user starts with "start the <Name> factory".

**Input.** What the factory is for, and the workflow, in the user's words. Without the first, ask for it before anything else.

**Writes.** The new skill's files in this harness, and what `my-improve` and `my-skill` change with them. **Never:** a started factory, a scheduled task, a dashboard, or anything in the source of the tasks. The factory makes those itself, once the user starts it.

**What all factories share lives here once,** and each factory reads it here instead of copying it:

- [references/running.md](references/running.md): how a factory wakes, works, asks, stops and hands over.
- [references/dashboard.md](references/dashboard.md) with `assets/dashboard.html`: the page, its cards and its panels.
- `scripts/factory`: the list of tasks, and whether a wake has anything to do.

A change to one of them reaches every factory, so check it against each: `ls -d harness/skills/my-*-factory harness/projects/*/skills/my-*-factory`.

## 0. Setup

- **The harness's clone,** at the newest `main`: `my-improve` step 0. **What exists already:** `my-skill` step 1. When a factory covers this work, change that one instead.
- **Read** [references/running.md](references/running.md) and [references/examples.md](references/examples.md): three factories, one each for reviews, tickets and messages.
- **Is it a factory?** Not when one session can finish the work: that is a task. Not when a run needs no memory and asks nothing: that is a skill with a schedule. Say so, and offer that instead.

## 1. Look at the real work

Read only, and before you propose anything:

- **Find the source and run it.** The exact command, query or connector call that lists the open tasks. Can't reach it: say what is missing (a connector, a sign-in), and mark it as not tried.
- **Walk three real tasks to their end** on paper, through the user's workflow: who acts, what each step waits for, what proves that it is finished. The stages come from this, not from the examples.
- **Read the rules of the place the work happens in:** a repository's `AGENTS.md` and `CONTRIBUTING.md`, a team's process.

## 2. Fill in the parts

Decide what the user's words and step 1 settle. Keep the rest for step 3, each with your proposal.

| Part | Decide |
| --- | --- |
| 🎯 **Goal** | What it is for, and when it ends: never, or at a goal with a number |
| 📥 **Source** | How it finds tasks, which ones are its own, their ID, their order, and how others see that one is taken. Some factories also make their own tasks, from a metric or a check: then also the bar a problem must reach, the search for duplicates, and how many it may file while others wait |
| 🔀 **Workflow** | The user's steps as stages, in order. For each: who it waits for (`factory`, `you`, `others`), what the factory does in it, what must be true to leave it, and after how many days it is late |
| ✅ **Done** | The last step, and what proves it. Often it comes after the step that feels like the end: a merged change still has to ship, a sent reply still has to be answered |
| ✋ **Alone, ask, never** | Every action others can see, by name: which it does alone, which need a card first, which never happen |
| 📊 **Dashboard** | What the user wants to see at a glance, beside the cards and notifications that are always there: [references/dashboard.md](references/dashboard.md) → *Made for the user* |
| ⏰ **Rhythm** | A schedule or self-timed, how often, the quiet hours, and how many tasks at once: [references/running.md](references/running.md) → *What wakes it* |

- **Start careful.** What others can see goes to **ask** unless the user said otherwise. Each card can offer a rule to remember, so the factory asks less over time, at the user's pace.
- **Few stages.** A step is a stage only when a task can wait in it. Steps that the factory does in one go are one stage.

## 3. Ask the user once

Send one message: what the factory will do, in a few lines; the stages as a line (`new → being reviewed → waits for your OK → posted → done`); a rough sketch of the dashboard; and then only the questions that are still open, each with your proposal, so that "yes" answers them all. Usually open:

1. **What it may do without asking.** Name each action. The answer goes word for word into the factory's *Writes*: only the user can allow these.
2. **What counts as done,** when the workflow leaves it open.
3. **What the dashboard should show,** with two or three panels you suggest for this work.
4. **How fast it has to react,** which sets the rhythm.

No answer yet: write the skill with your proposals, put every action the user didn't allow under *ask*, and don't save it to `main`.

## 4. Write the skill

Follow `my-skill` steps 2 to 4, with the skeleton in [references/template.md](references/template.md).

- **Name:** `my-<name>-factory`, where `<name>` is the work (`review`, `support`, `billing-tickets`). Its store namespace is `<name>-factory`.
- **Where:** `harness/skills/`, or the project entry of the repository its session starts in, when it works for that repository only.
- **Only what is particular to it.** A sentence that is true for every factory belongs in the shared files, or is there already.
- **Something else takes the same tasks,** another factory or a skill (`grep -rln "<the source>" harness`): write into both how each sees that a task is taken.

## 5. Check it

- **As `my-improve` step 5 says.** When you changed a shared file, also run this skill's tests: `python3 -m unittest discover -s <this skill>/tests`.
- **A dry run on real tasks,** reading only: write the first `config.json` into an empty folder, run the source, then `scripts/factory board <folder> --found <file>`. It prints the tasks as `new`, in the order the user expects.
- **Play it through** with the text alone: the first start; one task from new to done; an answer on a card; a task that changes while it waits; a step that fails twice; a wake with nothing to do. Each time the text says what to do next.
- **No dead ends:** every stage has a way out, every stage that doesn't wait for the user has a number of days, and every action others can see is in *Writes*.

## 6. Save it and tell the user

Save it as `my-improve` step 6 says. Then tell the user:

- **How to start it:** a new session, in the repository or environment it needs, with the line `Start the <Name> factory`. A session that runs already doesn't list the new skill yet. Start it here only when the user asks: then read the new `SKILL.md` by its path.
- **What it does alone, what it asks, and what it never does.**
- **What the dashboard will show,** and that they can change it in plain words at any time.
- **What was not tried,** and what they have to do first.
