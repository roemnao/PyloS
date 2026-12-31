# PyloS City

The source of truth for how PyloS is organised. Every folder, file and data flow has a place in "the city".
Which building a file belongs to: [regions.json](regions.json). How to change it: [Changing the city](#changing-the-city).

> **Status: migration under way (phases 3–5 and 8.1 done on branch `claude/g3-city-skeleton`).** Code moved into
> `src/pylos/`: dispatch (clock, lock, roles, handover, updater, bus), office agent tools, the whole gate zone except
> `message_handler`/storage, and the admin web UI. Each moved module leaves a signpost in `src/bot/` (an alias to the new
> module) until the last phase. Still in `src/bot/`: entry point, config, `userdata_paths`, `storage`, `message_handler`, `agent`. The migration plan is in `src/pylos/management/owner/history/5-11-2026/PyloS-PLAN-thanh-chinh.md` (Vietnamese, owner's working copy).

---

## 1. Levels

The whole of PyloS is **the citadel** (`PyloS`). Everything inside it is **the inner city**. Everything outside it is **the outer city**.

The inner city has exactly three folder levels. All three are real folders; inside an apartment, anything goes.

```
<zone>/<building>/<apartment>/...
```

| Level | Vietnamese | English | Meaning |
|---|---|---|---|
| 1 | Khu vực | **zone** | A large area with one job (manage, connect to the outside, route, live) |
| 2 | Toà | **building** | One responsibility inside a zone |
| 3 | Căn hộ | **apartment** | One unit inside a building. Its meaning depends on the zone (see below) |

What an apartment is, per zone:

| Zone | One apartment is |
|---|---|
| `management` | one topic |
| `gate` | one module (one connection, one kind of limit…); in `guest_house`, one person or one Zalo group (a *hut*) |
| `lobby` | one function |
| `residential` | one bot |

**Outer city** = anything not in the citadel: Zalo (users and accounts), bots running outside PyloS, users' folders,
machines and GitHub repos, third-party apps and APIs.

---

## 2. Zones and buildings

### 2.1 `management` — Khu quản lý
Guidance, build plans, project management.

| Building | Vietnamese | Holds | Access |
|---|---|---|---|
| `owner` | Toà Owner | `admin_web` (admin web UI), `owner_log` (what the owner did), `private_plans` | **Bots may not enter.** Owner only |
| `managers` | Toà quản lý | `guidelines`, `bot_commands`, `plans` (public plans), `evaluations` (weekly bot scores), `reports`, `bot_list` (bots + on/off) | Manager bots read. Ordinary bots do not need it |

Plans are split: public plans in `managers/plans`, private plans in `owner/private_plans`.

### 2.2 `gate` — Khu cổng
Receives data from Zalo and outer-city bots; sends data out.

| Building | Vietnamese | Holds |
|---|---|---|
| `main_gate` | Cổng chính | `zalo` (personal account, which can also send images, Bot Platform, which cannot yet, QR login, polling, webhook, `reply_formatting`: cut a long or multi-line reply into several messages), `media` (downloads the photos, videos and voice notes users send into their hut), `external_apps`, `external_bots`, `sessions`, `logs` |
| `fence` | Hàng rào | `projects/` (projects the agents build together, one git repository each; data, ignored by git; code in `lobby/office/projects`), `token_limit` (also the daily and hourly image limit), `speech_limit`, `web_limit` (which links the bot may open), `ethics` — the rules **and** the code that enforces them |
| `side_gate` | Cổng phụ | `vps`, `mcp`, `owner_commands`, `shell`, `emergency`, `desktop` — technical entry: receives commands from the owner, the VPS and MCP |
| `guest_house` | Toà khách | one **hut** per person (Zalo uid) or per Zalo group |

**Fence** filters both directions: inbound (length, spam) and outbound (speech, ethics). A violation is **blocked** and
the sender is told. The token limit counts the whole system per month.

**Side gate** only *receives* commands; the lobby's `dispatch` *executes* them (scheduling, start/stop).

**Hut** (túp lều) holds everything that belongs to one person or group: the repos they asked PyloS to work on and the
GitHub connection details, their schedule/tasks, the profile/preferences the bot noted, files they sent or the bot made
for them (photos, videos and voice notes go to `media/` and are deleted after 24 hours). Chat sessions stay in `main_gate/sessions`. A hut is created automatically on the first message.
Groups get their own hut, separate from their members' huts.

Work on a user's repo: create a separate branch, push to it, open a PR to `main` for the user to merge.

### 2.3 `lobby` — Khu đại sảnh
Connects bots to each other, bots to the gate, and zones to each other. **Every flow from one zone to another passes
through the lobby.**

| Building | Vietnamese | Holds | Access |
|---|---|---|---|
| `library` | Toà thư viện | knowledge and skills written or vetted by the owner | All bots read; managers and owner write |
| `atlas` | Toà bản đồ | the city description, the zoning file and the map drawer (see below) | All bots read; managers and owner write |
| `dispatch` | Toà điều phối | message bus, shared clock (Vietnam time), bot registry, job queue, envelope log, permissions (roles), `scheduler` (the **central clock**, see "Agents live on their own" in 2.4), start/stop | Owner only |
| `office` | Toà văn phòng | plugins (drawing, documents, code), agent tools (including `tao_anh`, which makes an image and queues it for sending, and `tao_tai_lieu`/`sua_tai_lieu`/`doc_tai_lieu`/`ds_tai_lieu`, which create, edit and read `.docx`/`.md`/`.txt` files kept in each hut's `docs/` folder; the `documents` plugin holds the reader, writer and editor), `model_calls` (which key may call which model: `model_keys.md` lists variable names only, never secret values; one provider per file; `agent_brains.py` gives each agent its own key, quota and error rest), `growth` (how an agent reviews itself, remembers and tries out changes to its own character), and the `warehouse` where generated files are stored by type | Bots use; only the owner adds or changes plugins |

**The map has two layers.**
- *Detailed map* — the graphify knowledge graph (`graphify-out/graph.json`): every symbol of the code and the links
  between them, rebuilt automatically after each commit. Nobody draws small maps by hand.
- *Zoning* — [`regions.json`](regions.json): the only zoning file, path prefix -> building.
- This folder IS the map: all graphify output lands here (`graph.html` to look at, `GRAPH_REPORT.md` for bots, `graph.json`),
  drawn by `/graphify` on the admin machine (the region add-on lives in the graphify skill). A bot reads `GRAPH_REPORT.md`
  or asks `graphify query` for the region it needs instead of reading everything.
- Keeping the map right is the job of the **manager bot and the owner**.

The lobby reads only the **envelope** of a message (who sent it, to whom, what kind), never its content.

**Library → bookshelf.** Bots pick documents from the library themselves and copy them to the `bookshelf` in their
own apartment. The copy records the library version; the bot is warned when the library has a newer one.
Anything from an outside source is read by the owner before it enters the library.
A skill may carry a script; a plugin is a standalone tool.

### 2.4 `residential` — Khu dân cư
Where bots live: work when called, run scheduled activities or wait when not.

| Building | Vietnamese | Holds |
|---|---|---|
| `residents` | Toà nhà dân | one apartment per bot: `pylos` (the chat bot) and `filter` (the filter bot: decides which group messages are asking for the bot; its `workspace/SOUL.md` is its instruction, tracked by git; the hard rules stay in `gate/fence/speech_limit`; `workspace/COORDINATOR.md` is its instruction when it coordinates the agents' room), `mira` (research agent) and `khoa` (engineering agent). Agents made on the admin page get an apartment here too. Who exists, who is on and which model or tools each one has: `lobby/dispatch/registry` (`agents.txt` in `guest_house/data`) |
| `common_room` | Phòng sinh hoạt chung | `chat_room`: the internal group chat where agents talk, call each other and hand over work. Not connected to Zalo. Its log is the hut `gate/guest_house/huts/agents-room/` (append-only, one file per day) |

Inside a bot's apartment:

| Folder | Holds |
|---|---|
| `workspace/` | the bot's own documents (`SOUL.md`: who it is and how it answers, `MEMORY.md`: long-term notes, anything else you drop in). The bot reads **every** `.md`/`.txt` file here (hidden folders such as `.backup/` excluded); `MEMORY.md` is read as data, the rest as instructions. Tracked by git |
| `persona/` | voice and habits the bot tunes by itself: `growth.md` (short lines read after `SOUL.md`), `versions.txt` (every version, append-only), `experiments.txt` (what was tried, scores, kept or not), `progress.txt` (self-review scores). The bot's *rules* and the owner's `SOUL.md` are not editable by the bot. Ignored by git |
| `schedule/` | `jobs.txt`: the bot's own cron jobs, read by the central clock. Ignored by git |
| `memory/diary.txt`, `memory/experience.md` | what the bot did on its own; mistakes it found in its own room messages |
| `bookshelf/` | versioned copies of library documents |
| `memory/muscle/` | skills distilled from the bookshelf or written by the bot; retuned weekly from the manager's score, rolled back if the score drops |
| `memory/short_term/` | fresh material from recent activity and reading, kept until the next *dream* |
| `memory/long_term/` | knowledge used or met many times, restructured by the *dream* |
| `memory/archive/` | long-term items no longer in use (never deleted) |

**Dream** (mơ): restructures short-term memory into long-term. Runs nightly, when the bot is idle, or when short-term
memory reaches a threshold. A script filters first; the LLM handles the rest. An item moves to long-term when it has
been met N times or the bot rates it important.

**Agents live on their own.** Each agent has its own API key (optional, `management/owner/secrets/agent_keys.txt`), daily quota,
schedule, memory and character, and runs as its own task: one agent being slow, failing or out of quota does not hold another.
They still share one process, and agents without a key of their own share the common key.

- **Central clock** (`lobby/dispatch/scheduler/central_clock.py`): agents never loop by themselves. Each one writes its schedule in its
  apartment; the clock reads all of them and wakes the right agent on time. One job at a time per agent, agents in parallel, never
  twice for the same time, catch-up after a restart if not too late. An agent may add up to 5 jobs of its own (tool `lich_cua_toi`).
- **Default jobs**: free time (3 a day), self-review (evening), dream (night), one experiment (Monday, Wednesday, Friday night).
- **Evaluate → memory → experiment → soul**: the self-review scores three things (character, understanding of context, avoiding mistakes)
  and leaves notes; the dream turns notes into long-term memory; the experiment proposes ONE change, lets the old and the new version
  answer the same situations, and a blind judge scores both and guesses who wrote them. Code decides: kept only when clearly better and
  no score drops. A kept version whose live scores then fall is rolled back.
- **Quota**: 40% of a daily quota is for this private work, the rest for chatting; a call from the owner may use all of it.
- The owner sees and edits all of it on the admin page (Agent), and can switch it off per agent ("Sống theo lịch riêng", "Tự sửa tính cách").

**Nobody else enters a bot's apartment** except the owner.

---

## 3. Data flows

A Zalo message and its reply:

```
Zalo → main_gate → fence → lobby (dispatch) → residents/<bot> → lobby → fence → main_gate → Zalo
```

- Bot ↔ bot inside the residential zone, in the `common_room`:

  ```
  a message lands in the room → fence (speech_limit/room_coordinator, the filter bot) decides who speaks and when → that agent reads the last lines and says ONE message
  ```

  Agents never poll the room; only the coordinator wakes them, and several agents may be answering at the same time. Work (someone is waiting) is answered at once. Small talk waits
  40-120 s, several calls are merged into one turn, and at most one agent is picked. Limits: replies in a row, messages per
  hour, tokens per day (also counted in the system-wide budget). The owner reads, writes, pauses and tunes the room on the admin page.
- An agent in the middle of a job asks another with the tool `goi_agent` and gets the answer in the same turn (at most two
  hops). These lines carry `kind: task`: they may quote a Zalo user, so only the agents of that job and the owner see them.
- Only `pylos` talks on Zalo. The other agents reach Zalo users through it.
- **Emergency** (kill switch, isolating an abusive bot, broken Zalo connection, special owner command):
  `main_gate → side_gate` directly, skipping the lobby and the fence, with a parallel log entry in the lobby.
- Sharing one user's data between two bots: through the lobby (for now: only what the asking bot writes in `goi_agent`, without names or private matters).

---

## 4. Access rules

Default: **open** inside the inner city. Closed:

| Place | Who may enter |
|---|---|
| `management/owner` | owner |
| `residential/residents/<bot>` | that bot, owner |
| `gate/guest_house/<hut>` | owner, manager bots, the bot currently serving that person (only while serving) |
| `lobby/dispatch` | owner |

Enforcement: an instruction in the bot's prompt **plus** a path filter in the bot's file tools, which refuses reads and
writes into closed places.

These rules apply to **bots** — file access an LLM asks for through a tool. They do not apply to PyloS's own system
code (the gate must read Zalo credentials, dispatch must start bots).

**Private data.** Anything tied to one person lives **only** in that person's hut. A bot's memory holds no information
tied to a specific person.

**Manager bot.** One fixed manager bot (plus ordinary bots the owner temporarily promotes). It may read status and
reports, assign work, and start/stop/restart other bots. It may **not** edit another bot's memory or workspace, and may
**not** create or delete bots. It scores bots from user reactions and behaviour, and tells each bot so it can retune.

Commands: *manager commands* act on bots (assign, start/stop); *owner commands* act on the system (VPS, cron, restart).

---

## 5. Naming

- English for every folder, file and document in the city.
- `snake_case` for every folder (Python can import them).
- City metaphor names (`lobby`, `gate`, `hut`…), not plain function names.
- Package names are lower case (`pylos`, never `PyloS`): Windows ignores case, the VPS (Linux) does not.

| Vietnamese | English |
|---|---|
| Thành chính / Nội thành / Ngoại thành | citadel / inner city / outer city |
| Khu vực / Toà / Căn hộ | zone / building / apartment |
| Khu quản lý · Toà Owner · Toà quản lý | `management` · `owner` · `managers` |
| Khu cổng · Cổng chính · Hàng rào · Cổng phụ · Toà khách | `gate` · `main_gate` · `fence` · `side_gate` · `guest_house` |
| Khu đại sảnh · Toà thư viện · Toà bản đồ · Toà điều phối · Toà văn phòng | `lobby` · `library` · `atlas` · `dispatch` · `office` |
| Khu dân cư · Toà nhà dân | `residential` · `residents` |
| Phòng sinh hoạt chung | `common_room` |
| Túp lều · Kệ sách · Nhà kho | hut · `bookshelf` · `warehouse` |
| Trí nhớ cơ bắp / ngắn hạn / dài hạn · Mơ | `memory/muscle` / `short_term` / `long_term` · dream |

---

## 6. Changing the city

- **New building**: allowed when needed (owner, or whoever edits the repo, Claude Code included). Add it to the
  `regions.json` (one line in `rules`) and tell the owner.
- **New zone**: **ask the owner first.** Never add one on your own.
- **New or moved file**: nothing to do under `src/pylos/<zone>/<building>/`. A new top-level folder or building needs one line in
  [`regions.json`](regions.json) `rules` (the tests fail when a tracked file would land in the unplaced region by accident).

---

## 7. Decisions

Settled in owner Q&A rounds 1–2 (2026-11). Round 3 is **open**; until it is answered, the defaults below are
working assumptions, not decisions.

| Open question (round 3) | Working assumption |
|---|---|
| Start/stop code: `dispatch` or `side_gate` | `dispatch` decides; OS operations (systemctl, processes) stay in `side_gate` |
| `side_gate/cron` apartment | system schedule in `dispatch`, per-bot schedule in the bot's apartment, no `side_gate/cron` |
| Who counts as a "stranger" for spam limits | hut created at once, marked "not approved", rate-limited until the owner approves |
| Can other bots enter a hut | postponed until there are two or more bots |
| In a group, can the bot read members' personal huts | no — only the group's hut |
| Short-term memory vs. personal data | personal parts go straight to the hut; short-term keeps only de-identified material |
| Where secrets live | `src/pylos/management/owner/secrets/settings.env` as today; `owner/` only documents them |
| Bus technology | a bus interface with an in-process implementation; SQLite once there are several processes |
| Bot entry point | `python -m bot run` / `python -m bot gui` stay (the VPS systemd unit depends on them) |
| Root package | `src/pylos/` |
| Where data lives | moved into the city (2026-11): secrets and runtime files in `management/owner/{secrets,runtime}`, chat data in huts `gate/guest_house/huts/<chat_id>/` (one hut per person or group: `memorydata_<dd-mm-yyyy>.txt` for the day, `lost_memory/` for older days the bot no longer reads, `session_history.txt`, `long_term_memory/` with append-only memory files such as `glossary.md`, `gemini_trace_*` debug logs kept a few days) plus shared settings in `gate/guest_house/data`, custom tools in `lobby/office/agent_tools/custom` (all git-ignored); the bot's own `workspace/` in its apartment `residential/residents/pylos/` and its general rules `gate/fence/SYSTEM.md` (the bot cannot edit them) are tracked by git. No `userdata/` any more |
| Dangerous commands over Zalo | `shell` and destructive commands only from the admin web UI |
| Scripts inside skills | muscle memory is text only; scripts run only from vetted library skills, through `office` |
| Persona rules | kept outside the bot's apartment, loaded into the prompt at run time |
| Temporary promotion | tied to one task, revoked when it is done |
| Tests | `tests/` at the top, mirroring the city |
