---
name: my-sync-upstream
description: Sync this harness with the upstream starter it was copied from (tenphi/myness-example, unless .upstream.json names another), so new skills, rules, scripts, notes and generic instructions reach the user's copy without overwriting what they made their own. A script plans the sync by comparing each file three ways against the last synced upstream commit, the user picks what to take, the script applies it, and the agent resolves conflicts, checks and saves. Use when the user says "sync with upstream", "sync my harness", "update from the starter", "pull upstream changes", "what's new upstream", "what's new in myness-example", "get the new skills" or "is my harness up to date". Not for `harnesspm update`, which only brings this harness's own newest commits to a machine.
metadata:
  version: "1.1.1"
---

# Sync upstream

This harness started as a copy of a starter: its upstream, `tenphi/myness-example` unless `.upstream.json` names another. The starter keeps growing (new skills, better rules, fixed scripts), and a copy does not follow it by itself. This skill brings those changes in, as the user asked: sync "with the upstream", "in case there are new added skills or generic instructions" (2026-12-08). What the user made their own wins: their habits in `workflow.md`, their repositories and project entries, their harness's name, and the units they removed.

[`scripts/sync.py`](scripts/sync.py) does the mechanical part. It fetches the upstream and finds the base: the upstream commit this harness last matched. Then it compares each file the upstream changed since the base three ways (the base, the upstream, yours): a file the user never changed takes the upstream version, a file both changed is merged the way git merges, and a file the user removed stays removed. It records the upstream commit it synced to in `.upstream.json` at the repository root, committed with the synced files, so the next sync starts from there. A plain `git merge` cannot do this: a copy made with GitHub's "Use this template" shares no history with the upstream.

**Input.** Nothing, or what to take ("only the new skills") or leave out. Another upstream: its URL with `--upstream`, which the sync records in `.upstream.json`.

**Writes.** Files in the harness's clone and its `.upstream.json`, committed and pushed to `main` the way its `AGENTS.md` says. Never the upstream repository, never the `state` branch, and never what is the user's own: `harness/notes/repos.md`, `harness/projects/`, what `.upstream.json` lists under `own`, and the `name`, `description` and `projects` in `harness/plugin.json`.

## 0. Setup

- **The clone:** find it and start from the newest `main` as `my-improve` step 0 says. Its working tree must be clean: `apply` refuses uncommitted changes. Changes that are not yours: stop and tell the user.
- **The script:** `<skill>/scripts/sync.py`, where `<skill>` is this skill's folder (`harness/skills/my-sync-upstream` in the clone). Run it with `python3` from the clone. `--help` explains every action and option.
- **The harness has no copy of this skill yet** (it was copied before the starter had it): clone the upstream into a temporary folder (`git clone --depth 1 https://github.com/tenphi/myness-example <tmp>/upstream`) and follow this skill from there, running `python3 <tmp>/upstream/harness/skills/my-sync-upstream/scripts/sync.py <command> --harness <clone>`. The sync adds the skill itself.
- **The fetch fails:** a cloud session reaches GitHub through a proxy, which may refuse a repository the session did not attach, public or not. Attach the upstream for reading (`add_repo` with its owner and name, read access) and run the plan again. A private upstream needs that access in any session. Otherwise stop and tell the user what failed.

## 1. Plan

- Run `sync.py plan`. It prints the upstream commit, the base and how it was found, the upstream's commits since the base, and one line per changed file with its action and reason.
- **"Up to date":** tell the user and stop.
- **The base is "nearest to your first commit":** the harness was not an exact copy, so the base is a guess. Tell the user which upstream commit it took and how many files differ. With a better one, pass `--base <sha>` to every later run.
- **No base found:** every file that differs shows as `differs`. Take the new files, and compare the rest with the user one by one.

## 2. Read what changed

- **Why:** the upstream's commit messages, which `plan` lists. `git log <base>..<upstream>` in the clone shows them in full: the plan fetched them.
- **New units:** read each new skill's `SKILL.md` and each new rule, script and note, so you can say in one line what it does.
- **Changed files:** `git diff <base> <upstream> -- <upstream path>`.
- **Names:** the upstream's paths and IDs use its harness's name (`my`). When this harness has another, the script maps them (`my:` IDs, and `my-` skill names when this harness's skills carry its own prefix) and shows the upstream path next to each mapped one.

## 3. Ask the user

Show the plan in these groups, one line per unit (a skill with all its files is one line), each with what it does and your recommendation:

- 🆕 **New** (`add`): skills, rules, scripts and notes. Recommend the ones that fit how the user works: each skill's description costs context in every session.
- 🔄 **Updates** (`update`, `merge`, `delete`, `manifest`): upstream changes to files the user did not change, or changed in other places.
- ⚠️ **Decisions** (`conflict`, `kept`, `differs`, and a `manifest` with conflicts): both sides changed the same lines, the upstream removed a file the user changed, or both added different files. Propose an answer for each.
- ⏭️ **Left as theirs** (`missing`, `skip`): files the user removed or owns. Nothing to do: list them.

Ask once, with a multiple-choice question where the agent has a tool for it (`AskUserQuestion` in Claude Code). When the user already said what to take ("sync everything", "only the new skills"), take that and ask only about the decisions.

## 4. Apply

- Run `sync.py apply --commit <the upstream commit from the plan>`, with `--skip <path>` for each file or folder the user declined (a whole skill: `--skip harness/skills/<name>`). `--commit` applies the plan the user saw, even when the upstream moved since.
- It writes the `add`, `update`, `merge`, `delete` and `manifest` items, writes each `conflict` with git's conflict markers, and records the upstream commit in `.upstream.json`. Exit 3 means items are left to decide.
- **To undo it:** `git restore .` in the clone, then delete the files it added (its `add` lines; `git status` lists them as untracked).

## 5. Resolve what is left

- **`conflict`:** edit the file until no conflict marker is left (`<<<<<<< yours`, `||||||| base`, `=======`, `>>>>>>> upstream`). The user's side wins on their habits, wording, values (such as `OWNER` and `REPO`) and deletions. Take the upstream's generic changes: a new section, a pointer to a new rule or skill, a fixed command, a reworded instruction the user never touched.
- **`kept`:** ask whether to delete the file, as the upstream did, or keep it as theirs. When the reason says the upstream moved it, port the user's changes into the new path instead.
- **`differs`:** compare the two versions with the user, and take one or combine them.
- **`manifest` conflicts:** the script kept the user's value. Port the upstream's change by hand where the user agrees.
- **Mentions of what is not here:** synced text may name a unit this harness lacks (one the user removed, or declined in step 3). Remove the mention, or offer to take the unit after all.
- **A `missing` file that this harness keeps at another path** (a bootstrap skill under its own name): with the user's OK, map it in `paths` in `.upstream.json` (`{"bootstrap/load-harness": "bootstrap/load-myness"}`, a file or a folder), so later syncs merge into it. Port this sync's change by hand.
- **A file the user rewrote for their own harness, which conflicts on every sync** (a README about their harness, not the starter): with their OK, list it under `own` in `.upstream.json`, so later syncs leave it alone. Resolve this sync's conflict by keeping theirs.
- **Lists that name units:** each unit that came in goes into the lists that name its kind (`README.md`, `AGENTS.md`, the notes), as `my-skill` step 6 says, also in files the sync left alone.
- **`workflow.md` changed:** it is always on. Reread the result as an agent that loads it in every session, and keep it short.

## 6. Check

- **As `my-improve` step 5 says:** `check harness`, the tests in `tests/`, and the tests of each synced skill that has a `tests/` folder.
- **No conflict marker is left:** `grep -rnE '^(<<<<<<< yours|\|\|\|\|\|\|\| base|>>>>>>> upstream)$' --exclude-dir=.git .` finds nothing.
- **A renamed harness:** grep the synced files for the upstream's name followed by `:` or `-` (`my:`, `my-`). What the mapping missed, rename by hand.

## 7. Save

- **One commit** with the synced files and `.upstream.json`, titled `Sync with upstream <owner/repo>@<short sha>`. In its body, one line per unit taken, and what was left out and why.
- **Push it and update this machine** as `my-improve` step 6 says.

## 8. Tell the user

- **Taken:** each new unit by name with what it does, and the updated ones.
- **Left out:** what they declined, and the `missing` and `skip` files.
- **Decided:** each conflict, and how it was resolved.
- **Their steps:** reload running sessions, which keep the rules and skills they started with. Grant what `harnesspm update` lists as waiting for a person (a new skill's permission, a hook). When `bootstrap/load-harness/SKILL.md` changed, upload it to claude.ai again.
