---
name: my-handoff
description: Save where a task stands so another session, on any machine, can pick it up, or pick up a saved handoff. Use when the user says "hand off", "save where we are", "continue later", "pick up where we left off", "what was I doing", or before a cloud session ends with unfinished work.
metadata:
  version: "1.0.0"
---

# Handoff

A handoff is a short note in the store (`my:store`, namespace `handoff`), so any session that has this harness can read it: another machine, or a new cloud container after this one is discarded. Read `my:rules/store` once if you have not.

**The key** is `<repo>/<branch>.md`: `<repo>` is the last path segment of the repository's `origin` remote, without `.git`, and `<branch>` the task branch. Replace any character other than letters, digits and `._@+-` with `-`, and a `.` or `-` that starts a segment with `_`.

## Save

1. **Push the work first**, the way the repository's own rules say: a note about commits that exist only in a discarded container is useless. If you cannot push, say so in the note and to the user.
2. **Write the note** in a temporary file, in under 40 lines, facts over narrative:

   ```markdown
   # <the task in one line>

   - **Where:** <repository>, branch `<branch>`, last pushed commit `<short sha>`, PR <link, if any>
   - **Done:** <what is finished and verified>
   - **Next:** <the next concrete steps, in order>
   - **Open:** <decisions waiting for the user, blockers, what you were unsure of>
   - **Context:** <links, commands, files that matter>
   ```

3. **Save it:** `npx -y @harnesspm/cli run my:store -- put handoff <key> --file <note> -m "<the task in one line>"`. A second save of the same key replaces the note, and `history` keeps the old one.
4. **Tell the user** the key and how to resume: "say 'pick up where we left off' in a session with this repository".

## Pick up

1. **Find it:** `npx -y @harnesspm/cli run my:store -- ls handoff <repo>/`, or `ls handoff` for every repository. Take the key of the current repository and branch; when that does not single one out, list the keys with their titles and ask which.
2. **Read it:** `get handoff <key>`.
3. **Check it still holds.** Fetch the branch and compare its tip with the note's commit: when it moved, read the new commits first. The code is the truth; the note is where to start.
4. **Continue from "Next"**, and raise the "Open" items with the user before you decide them yourself.
5. **Clean up:** when the work the note describes is merged or dropped, `rm handoff <key>`. When you stop again before that, save a new handoff.
