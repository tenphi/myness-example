# The factory's file

`my-<name>-factory/SKILL.md` from this skeleton. Fill every `<…>`, and drop a line that says nothing here. Say only what is particular to this factory: what `running.md` and `dashboard.md` say is not repeated. A source that takes more than one command, or joins several, becomes `scripts/found` with tests: it prints the list of tasks, and fails when a source can't be read. Prompts for child sessions go into `references/prompts.md`.

````markdown
---
name: my-<name>-factory
description: "Run the <Name> factory: one long-lived session that <finds which tasks, where> and moves each to <done> by <the main steps>. Collects what only the user can decide on its dashboard. Use when the user says \"start the <Name> factory\", \"<name> factory status\", \"pause / stop / resume the <Name> factory\", \"take over the <Name> factory\", <two or three requests in its session>, and when its scheduled task asks for a pass."
metadata:
  version: "1.0.0"
---

# <Name> factory

<What it is for, in the user's words, with the date. When it ends.>

**Each time this skill loads,** first read `references/running.md` of the `my-create-factory` skill, and its `references/dashboard.md` before you touch the dashboard. `npx -y @harnesspm/cli why my:skills/my-create-factory` names its folder, `<shared>` there. They hold how every factory starts, wakes, works, asks and stops. This file holds what is particular to this one.

**Writes, as the user allowed (<date>: "<their words>"):**

- **Alone:** <each action others can see, by name and place>; its tasks' claims; its child sessions, scheduled tasks, dashboard, and store namespace `<name>-factory`.
- **Only after a card:** <each action>.
- **Never:** <what is near, and not allowed>; a task someone else has.

## Setup

- **Its session** starts in <repository or environment>, with <other repositories, connectors, tools>. Check each: <how>. Missing: <what waits for it>.
- **First start:** <what has to exist once, or "nothing more">.

## Settings

The first `config.json`:

```json
{"slots": 2, "perPass": 5, "limits": {"slow": 0.5, "stop": 0.75},
 "rhythm": {"by": "schedule", "cron": "CRON_TZ=<Area/City> <minute> <hours> * * <days>", "quiet": "22:00-08:00"},
 "stages": [{"id": "<stage>", "label": "<As the user calls it>", "by": "factory", "days": 1}],
 "dashboard": {"title": "<Name> factory", "task": {"one": "<PR>", "many": "<PRs>"},
               "layout": [{"id": "board", "zone": "side"}, {"id": "finished", "zone": "side"}]}}
```

## Source

- **The command:** <it prints a JSON list of {"id", "title", "url", "updatedAt", "what"}, best first>.
- **Its own tasks:** <which of them, and which are not>. **Taken:** <how to see that someone has one>. **Claim:** <what it writes before the first step>.
- **Judging a new one:** <what makes it ready, what needs a card, what is skipped>.

## Workflow

| Stage | What happens in it | It moves on when |
| --- | --- | --- |
| `<stage>` | <who does what> | <what must be true, and how the factory checks it> → `<next>` |

**Done:** <the last step, and what proves it>. <What the factory then writes or closes.> **Dropped:** <when, and what it leaves behind>.

## Decisions

- **It decides alone:** <…>.
- **It asks:** <each case: the card's `kind`, its options, and what each one makes the factory do>.

## Dashboard

| Panel | What it shows, and where the numbers come from |
| --- | --- |
| `<id>` | <…> |
````
