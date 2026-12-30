---
name: my-handoff
description: Hand off the current task or project to another session, on any machine. Saves what that session needs to continue (goal, decisions, state, next steps) as a note under a short ID, and the `my-takeover` skill reads it. Takes an ID, or makes one. Use when the user says "hand off", "handoff", "hand this over", "continue this in another session", "save where we are" or "continue later", or when a session must stop with work left.
metadata:
  version: "2.1.0"
---

# Handoff

A handoff lets another session continue this task without this conversation: on another machine, in a new cloud container, or later. It is a note in the store (`my:store`, namespace `handoff`, key `<id>.md`), which any session with this harness can read. The `my-takeover` skill continues from it. Read `my:rules/store` once if you have not, and run store commands as `npx -y @harnesspm/cli run my:store -- <command> …`.

**A factory** (a session that runs a `my-<name>-factory` skill) hands over through its own skill instead: its state is in the store already, so follow *hand over* in `references/running.md` of the `my-create-factory` skill, and skip the steps below. A separate task that this session also did still gets its own note.

The next session knows only the note and what it can reach: pushed branches, PRs, issues, links. The rest of this conversation is lost, so write for an agent that has never seen it.

## 1. Choose the ID

The ID names the task, not the session. People type it in another session, and every later handoff of the same task reuses it.

- **The user gave one:** use it, normalized: lowercase, each run of characters other than letters and digits as one `-`, no `-` at either end (`CUB-123` → `cub-123`). An issue key makes a good ID.
- **This task already has one,** because this session took it over (`my-takeover`) or handed it off before: reuse it.
- **Otherwise make one:** 2–4 words that name the task, in kebab-case, under 40 characters (`store-lock-expiry`, `checkout-flaky-test`). No dates or random strings: it should be easy to say and type.
- **Check that it is free:** `get handoff <id>.md`. Exit 1 means free. When it holds another task's note, add `-2` (`-3`, …) to an ID you made. For an ID the user gave, show them that note's title and ask whether to replace it or pick another.

## 2. Make the work reachable

Nothing on this machine reaches the next session. A note about commits or files that exist only here is useless.

- **Push unfinished work** to its task branch, the way the repository's own rules say. Unfinished work never goes on a default branch.
- **Save other material** the next session needs (a draft, a log, a screenshot) somewhere durable: a commit, an issue or PR comment, a document. Link it from the note. Small text can go into the note itself.
- **No credentials** in the note or anything it links: the next session loads its own.
- When something cannot be pushed or saved, say so in the note's **Open** section and to the user.

## 3. Write the note

Write it in a temporary file, as facts, not a story. Quote the user's own words where they set a requirement. Keep it as short as it can be and still be enough, usually under 60 lines: link long material instead of pasting it. Leave out a section with nothing in it, except **Goal**, **Where** and **Next**.

```markdown
# <the task in one line>

- **ID:** `<id>` · **Saved:** <YYYY-MM-DD HH:MM UTC> · **From:** <this session's link or ID, else the machine's name>
- **Status:** open

## Goal
<what the user wants and why, what "done" looks like, the constraints they set>

## Where
<one line each: repository, branch, last pushed commit, PR; issues, documents, dashboards>

## Done
<what is finished, and how it was verified>

## Decisions
<what was decided and why, the user's choices included, so the next session does not reopen them>

## Tried
<what failed and why, so nobody repeats it blindly>

## Next
1. <the next concrete step>

## Open
<questions waiting for the user, blockers, risks, what you were unsure of>

## Setup
<what the next session needs: repositories to attach, tools, commands, how to test>
```

## 4. Save it

`put handoff <id>.md --file <note> -m "<id>: <the task in one line>"`

A later save under the same ID replaces the note, and `history handoff <id>.md` keeps every version.

## 5. Tell the user

- **The ID**, and the line to say in the next session, on its own line so it is easy to copy: `Take over handoff <id>`.
- **What that session needs attached:** the repositories in **Where**.
- **What you could not push or save,** if anything.

Then leave the task to the next session: stop changing its branches here unless the user says otherwise. Two sessions on one branch overwrite each other's work.
