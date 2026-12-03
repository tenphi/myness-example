# Repositories

The repositories I work in. Each one's own `AGENTS.md` and harness apply in full: this harness only adds what is mine, so read the repository's rules before writing code there.

A repository gets rules of its own through a project entry: a folder in `harness/projects/`, mapped from its `origin` remote in `projects` in `harness/plugin.json`. A clone of a fork has the fork as `origin`, so map both remotes to the same folder. A new repository goes there and into the table below.

| Repository | What | Default branch | Issues | Project entry |
| --- | --- | --- | --- | --- |
| `your-name/example-app` | An example row: replace it with your repositories | `main` | GitHub issues | `projects/example-app` |

## How they relate

Write down what an agent cannot see from one repository: which package another one consumes, the order a change ships in, which repository owns a shared setting.
