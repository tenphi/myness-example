---
name: my-takeover
description: Take over a task or project that another session handed off with the `my-handoff` skill. Reads its note by ID, claims it, checks it against the current state of its branches, PRs and issues, and continues from its next step. Without an ID, lists the open handoffs to pick from. Use when the user says "take over", "takeover", "take over handoff <id>", "continue <id>", "pick up where the other session left off", "pick up where we left off" or "what was I doing".
metadata:
  version: "1.1.0"
---

# Takeover

Continue a task that another session handed off with `my-handoff`. Its note is in the store (`my:store`, namespace `handoff`, key `<id>.md`). Read `my:rules/store` once if you have not, and run store commands as `npx -y @harnesspm/cli run my:store -- <command> …`.

## 1. Find the handoff

- **With an ID:** normalize it the way `my-handoff` does (lowercase, each run of other characters as one `-`), then read it: `get handoff <id>.md`. Exit 1 means there is no such handoff: list them as below, and show the user the closest IDs.
- **Without an ID:** fetch every note in one call, `pull handoff <an empty temporary folder>`, and read each note's title and its **Saved** and **Status** lines. Take the only open one that matches what the user said or this session's repositories. Otherwise list them, newest first (ID, title, saved, status), and ask which. When there are none, say so and stop.
- **The user names a factory:** start its own skill (`my-<name>-factory`), which goes on from the store, and stop here.

## 2. Claim it

- **Status `taken`:** another session may still be working on it. Tell the user which session took it and when, and go on only when they say so.
- **Otherwise** set **Status** to `taken by <this session's link or ID, else the machine's name>, <YYYY-MM-DD HH:MM UTC>` and save the note back: `put handoff <id>.md --file <note> -m "<id>: taken"`. Another session that tries to take it over then sees who has it.

## 3. Check where it stands

The note is where to start. The branches, PRs and issues are the truth.

- **Get the same footing:** what **Setup** and **Where** need. Attach or clone each repository (in a Claude Code cloud session, `add_repo` attaches one), check out each branch, and run the setup commands.
- **Compare:** fetch each branch and compare its tip with the note's commit. When it moved, read the new commits. Read each PR's state and new review comments, and each issue's latest comments.
- **When something the note relies on changed** (a branch is gone, a PR merged or closed, a decision reversed), tell the user before you go on.

## 4. Continue

- **Tell the user** in a few lines: the goal, where it stands, and the step you start with.
- **Continue from Next.** Raise the **Open** items with the user before you decide them yourself. Keep the **Decisions** unless new evidence or the user says otherwise. Don't repeat what **Tried** says failed unless something changed.
- **The user's words win over the note:** it is another session's summary, not what they said.

## 5. Hand it off again, or close it

- **Stopping before it is done:** hand it off with `my-handoff` under the same ID. That replaces the note, and the store's history keeps the old one.
- **Done or dropped:** `rm handoff <id>.md -m "<id>: done"` (or `dropped`). `history handoff <id>.md` still shows every version.
