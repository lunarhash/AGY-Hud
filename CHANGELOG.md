# Changelog

## v1.2.2 (2026-11-27)

### New Features
- **Live Token Savings & Ratio Badge (`⚡ saved 84k (46%)` / `⚡ 省84k (46%)`)**: Automatically measures exact offloaded worker tokens (from Devin's local SQLite `sessions.db` per-turn telemetry, with fallback estimator for Codex/Claude) and compares them against the active main model's cumulative session tokens (`transcript.jsonl`) to display both total saved tokens and savings percentage directly in AGY-Hud (`display.showSavings`, enabled by default).
- **Per-Job Saved Token Tag**: Completed worker rows now also include the offloaded token volume (e.g. `✓ Task (26s · 1f · -84k)`).

---

## v1.2.1 (2026-11-27)

### Fixes & Improvements
- **Per-Session Worker Isolation (`display.workerScope = "session"`)**: Workers launched in Session A now record `ANTIGRAVITY_CONVERSATION_ID` and only display inside Session A's AGY-Hud (matched against `transcript_path` / `conversation_id`). Opt in to global multi-session monitoring anytime via `agy-hud set display.workerScope all`.
- **Universal Click-to-Watch Localhost URL (`http://127.0.0.1:<port>`)**: Replaced OSC-8 `[围观]` links (which Apple Terminal and `agy`'s TUI strip) with an ephemeral in-process localhost HTTP bridge. Cmd+Click (or Cmd+Double-Click in Apple Terminal) on the URL in ANY terminal immediately pops open the native watch terminal (`tail -f`) AND streams live logs in a dark web viewer.
- **Default Devin Model Upgraded to `swe-2-1-max`**: Free flagship SWE-2.1 Max is now the default worker model.

---

## v1.2.0 (2026-11-27)

### New Features
- **Integrated AGY-Worker Multi-Backend Delegation (`bin/agy-worker`, `rules/AGENTS.md`, `/agy-worker`)**: Bundled directly into AGY-Hud as one unified Antigravity plugin. Offload batch CRUD, test suites, migrations, and bulk type/lint fixes to **Devin free SWE-2.1** (`swe-2-1-high` / `xhigh` / `max`), local **Codex CLI**, or local **Claude Code CLI** with bypass startup enabled by default and a built-in free-model guardrail on Devin.
- **Global Default + Per-Session Full-Ownership Override**: Active across sessions by default; say *"这个会话你全权做"* or `/agy-worker off` to disable delegation for the current conversation only without touching global settings.
- **Live Worker Row & One-Click Terminal Watch (`[围观]`)**: Automatically displays active workers in AGY-Hud with spinners, elapsed timers, multi-backend aggregation, 15s completion badges, and OSC-8 clickable `[围观]` links (plus `agy-worker watch`) that pop open a live `tail -f` terminal window.

---

## v1.1.1 (2026-11-18)

### Documentation & Localization
- **7-Language Support (`EN`, `ZH-CN`, `ZH-TW`, `JA`, `KO`, `ES`, `RU`)**: Added full Traditional Chinese (`docs/README.zh-TW.md`, `language: zh-tw`) and Russian (`docs/README.ru.md`, `language: ru`) documentation and runtime HUD label localizations.
- **Comprehensive v1.1 Feature Docs**: Updated all READMEs and repository description with complete v1.1 documentation (smooth sub-pixel & Braille gauges, in-bar pace markers, live tool targets, `/compact` hints, `<0.3ms` caching, `doctor` diagnostics, and cross-machine `export`/`import`).

---

## v1.1.0 (2026-11-18)

### New Features
- **High-Precision Sub-Pixel Progress Bars (`smooth` & `braille`)**: Added 80-step Unicode eighth-block (`█▉▊▋▌▍▎▏`) and Braille (`⣿⣷⣧⣇⡇⡆⡄⡀⣀`) bar styles (`smooth` is now the default).
- **Visual In-Bar Pace Target Tick (`quota.showPaceMarker`)**: Renders a subtle target marker inside the remaining quota bar whenever consumption outpaces the linear reset timer.
- **Active Tool Target Context (`display.showToolTargets`)**: Live running tools now display the target filename, command summary, or search query (e.g., `▸ Edit renderer.py`, `▸ Bash git push`).
- **Smart Context Compaction Alert (`display.showCompactHint`)**: Automatically displays a `(/compact)` hint when context usage reaches `≥85%`.
- **Conversation Turn Counter (`💬 N`)**: Added turn tracking (`display.showTurns`, enabled in the `full` preset).
- **3 New Color Themes & 4 Separator Styles**: Added `dracula`, `rose-pine`, and `solarized` themes (8 themes total), plus `separatorStyle` (`│`, `·`, `╱`, `❯`).
- **Diagnostics & Cross-Machine Config Sync**: Added `agy-hud doctor`, `agy-hud themes`, `agy-hud bars`, `agy-hud export`, and `agy-hud import`.

### Performance Optimizations
- **Incremental `transcript.jsonl` Cache**: Caches parsed transcript metrics by `(size, mtime_ns)` in `~/.gemini/antigravity-cli/agy-hud/.cache/`, cutting warm render latency to `<0.3ms`.
- **2-Second Git Status TTL Cache**: Reduces `git status` subprocess spawns by `>85%` during rapid 300ms streaming ticks while keeping dirty/branch badges fresh.

---

## v1.0.0 (2026-11-18)

- Initial release of AGY-Hud with `essential`, `full`, `compact`, and `minimal` presets, `5h` + `7d` weekly & `3p` quota gauges, interactive TUI configurator (`agy-hud config`), `/agy-hud` skill, and 5-language documentation (`EN`, `ZH`, `JA`, `KO`, `ES`).
