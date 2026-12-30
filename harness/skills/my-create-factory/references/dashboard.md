# The dashboard

One private page per factory, where the user answers and sees how it goes. It is a claude.ai artifact with a database: the page is `<shared>/assets/dashboard.html`, the same file for every factory, and what it says and shows comes from the database.

**Always there:** decision cards, notifications, what was answered and not applied yet, earlier cards, and whether the factory still runs. A factory whose next pass is an hour overdue says so in the page's head.

**Made for the user:** everything else.

## Made for the user

The rest of the page is panels, chosen for this user and this work. Ask what they want to know at a glance, and turn that into panels:

| They want to know | Panel |
| --- | --- |
| "Where is everything?" | `board`, built in: the open tasks by stage, as a list, or with `"view": "columns"` as a board from left to right |
| "What got done?" | `finished`, built in: the last 14 days, and the latest tasks with their result |
| "How are we doing?" | `numbers`: one to four, each with what it compares to |
| "Is it getting better?" | `chart`: bars over days or weeks, up to three parts each |
| "Which ones, exactly?" | `table`: any columns, with links |
| "What is going on?" | `text`: a summary the factory rewrites, such as this week in five lines |

- **Few.** Each panel is one more thing the factory keeps true at every pass. Start with `board`, `finished` and one or two more. A number nobody acts on is not a panel.
- **Where:** `layout` lists them in order, each with a `zone`: `top` (above the cards, the whole width), `main` (below the cards), `side`, `bottom` (the whole width). Decision cards always come before what is in `main`.
- **It can change at any time.** "Show me the oldest ones first", "drop the chart": change the panel or the layout in the same turn, and save it in `config.json`.
- **When panels aren't enough,** such as a calendar or a map: copy the page to the factory's own `assets/dashboard.html`, change it there, and keep the shapes below, so that this file still says how to use it. From then on, fixes to the shared page don't reach it.

## Create it

Once, at the first start, with the `claude-artifacts` tools. Read their `guide` topic `pages` first.

1. `publish_files`: the page as `index.html`, with the factory's title and the icon `inbox`.
2. `declare_capabilities`: `{"db": {"rules": [{"path": "", "read": "view", "write": "owner"}]}, "assets": {}, "mcp": {"servers": [{"server": "Claude Code Remote", "tools": ["update_trigger"]}]}}`. With this rule only the user can answer, also when they share the page.
3. `db_write`: `page/config` and `page/status`, then the first `page/board` and the panels.
4. Save `slug`, `url` and `source` in `config.json` → `dashboard`. `source` is the start of the page file's SHA-256: when it differs at a later start, publish the file to the same slug again. The data stays.

**No artifact tools in this session:** ask in the chat instead, numbered, all at once at the end of a pass, and go on without waiting.

## The data

Every write to a document that exists needs its version (`ifVersion`), from your last read or write of it. Send one call at a time.

**`page/config`**, from `config.json` → `dashboard`:

```json
{"title": "Review factory", "task": {"one": "PR", "many": "PRs"},
 "layout": [{"id": "pace", "zone": "top"}, {"id": "board", "zone": "side"}, {"id": "finished", "zone": "side"}]}
```

**`page/status`**, in every wake, the quiet ones too: `{"state": "running" | "paused" | "stopped" | "limited", "session": "<link>", "wake": "<task ID>", "read": "<time>", "lastPass": "<time>", "nextPass": "<time>"}`. `wake` is the scheduled task that an answer starts ([running.md](running.md) → *What wakes it*), left out when there is none. `nextPass` is when the next wake is due: an hour after it, the page says that the factory should have run and didn't.

**`page/board`**: the file that `scripts/factory board --page` wrote, uploaded with `db_write_files`. Never by hand.

**`panels/<id>`**, one per panel in the layout that isn't built in. `at` says how fresh it is.

```json
{"type": "numbers", "title": "This week", "at": "2026-01-15T10:00:00Z",
 "items": [{"name": "Median wait", "value": "1.4 h", "detail": "3.1 h the week before", "url": "https://…"}]}
{"type": "chart", "title": "Reviews by week", "series": ["Reviewed", "Changes asked"],
 "points": [{"label": "Jan 5", "values": [7, 1]}, {"label": "This week", "values": [9, 2]}]}
{"type": "table", "title": "Where the comments go", "columns": ["Area", "Comments", "Latest"],
 "rows": [["Checkout", 7, {"text": "#48", "url": "https://…"}]]}
{"type": "text", "title": "This week", "body": "Paragraphs, `code`, and lists whose lines start with a dash."}
```

**`cards/<id>`**, a decision or a notification. `<id>` is the task's file name in `tasks/`, with `-2`, `-3` for more about the same task, or `factory-<name>` for one about the factory itself.

```json
{"type": "decision", "kind": "Post a review", "status": "open", "askedAt": "2026-01-15T10:00:00Z", "priority": 2,
 "task": "#41", "url": "https://…", "title": "Orders API: add paging",
 "context": "Two to four short sentences: what it is about, and what the choice depends on.",
 "question": "Post this review and approve?",
 "draft": "The text that will be sent, for the user to edit", "draftLabel": "The review",
 "options": [{"id": "send", "label": "Post it", "detail": "What happens then, and what it costs.", "recommended": true},
             {"id": "change", "label": "Something else", "needsNote": true}],
 "rule": "What to remember, when the answer would settle later tasks too",
 "images": [{"src": "/_blob/<id>", "caption": "Before"}], "links": [{"label": "The thread", "url": "https://…"}]}
```

A notification has `"type": "note"`, a `title` that says the news itself, and a `context`; no `question`, `options` or `draft`. `task` is the task's `id`, exactly: it ties the card to its row on the board. `priority` 1 shows as urgent. Pictures go up with `upload_asset`.

**The page writes** `answers/<id>` (`{"choice", "note", "draft", "remember", "asked", "at"}`) and `page/wake` (its last try to wake the factory). Never write or delete an answer: only then is each one the user's word.

## Write a card

**The user answers it in ten seconds, from the card alone.**

- **One decision per card.** The question is the headline. Two to four options that differ in what happens, the recommended one first, each with its cost. "Do nothing" is an option when it is one.
- **Everything about a task at once,** also what an answer would bring up next. Each round costs the user a visit.
- **A text that will be sent goes into `draft`,** word for word. The user edits it there, and you send what they approved.
- **Plain words.** No internal names, no file paths. What has a look gets a picture. A number gets its window and its source.
- **`rule` whenever the answer would settle later tasks too,** worded as the rule that the recommended option makes. That is how the factory comes to ask less.
- **Something changed before the answer came:** the same `<id>` with a new `askedAt`, which makes an old answer void. No longer needed: `status: "done"`, with the reason in `result`.

## Read the answers

1. `db_list` of `answers` and `cards`. Write the newest answer's `at` to `page/status` → `read` at once: the page then tells the user that you have them.
2. **An answer counts** when its `asked` equals the card's `askedAt` and the card is `open`. It decides that question and nothing else.
3. **Apply it in this order,** so that a wake cut short can repeat it: the action outside, then the task (`set` or `close`), then the card: `status: "done"`, `doneAt`, and `result`, one line on what you did.

- **`draft`** is the final text. Send exactly that.
- **Only a note:** it is the answer when it is clear. When it isn't, ask again and quote it.
- **`remember`:** add the rule to `decisions.json`. When they picked another option than the recommended one, write the rule that this answer makes, and say in `result` which one you saved.
- **A notification:** "OK" alone, set it to `done`. With feedback, it is a request: do it in this pass.
- **`page/wake` says `ok: false`:** the page couldn't wake the factory. Name the `code` in the report, and see whether the user's *Claude Code Remote* connector is on.
