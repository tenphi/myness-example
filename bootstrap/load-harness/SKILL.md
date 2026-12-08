---
name: load-harness
description: Load my personal agent harness into this Claude Code cloud session — attach its repository, clone it and apply it with harnesspm in every attached repository. Use when the user says "load my harness", "load harness", or starts a cloud session that should follow their personal rules and skills.
metadata:
  version: "1.0.0"
---

# Load my harness in a cloud session

**The harness's repository:** owner `OWNER`, repository `REPO`. Replace both, here and below, with your harness's GitHub owner and repository name before you upload this skill.

Run this once per session, early. It is the only copy of these steps outside the harness's repository: claude.ai loads it in every cloud session, and the repository holds everything else.

1. **Skip if loaded:** when `git -C /home/user/REPO rev-parse HEAD` succeeds and `grep -q /home/user/REPO ~/.harnesspm/config.json` finds it, say so and stop.
2. **Attach:** call `add_repo` with owner `OWNER`, repo `REPO`, access `push`. Follow its result: clone to `/home/user/REPO` with a generous timeout, then `register_repo_root`.
3. **Apply, from `/home/user`:** `cd /home/user && npx -y @harnesspm/cli@latest add /home/user/REPO`. Run from the folder above the repositories, it applies the harness everywhere at once: its global rules and skills, and each attached repository's project entry. Follow the always-on rules it prints from now on in this session. Each repository's project rules land in its `CLAUDE.local.md`: read it before you change files there, because this session may have started before the file existed.
4. **A repository attached later:** `cd /home/user && npx -y @harnesspm/cli@latest sync` gives it its project entry.
5. **Report** in two lines: what was loaded, and what was held back. Hooks and permissions stay pending, because an agent cannot grant itself permissions; the rules and skills still work. The environment's setup script grants them (the harness's `harness/notes/cloud-sessions.md`).

To change the harness, follow its `my-improve` skill (`my-skill` for a skill): it edits `/home/user/REPO` and pushes to `main`. Push before the session ends: the container is discarded later.
