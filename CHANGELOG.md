# Changelog

## v1.9.3 (2026-12-25)

### Silent Background `agy update`, 3-State Relaunch Badge (`↻`) & In-Pane `agy-reload` (`agy-r`)
- **Silent Background `agy update` (`agy_hud/updater.py`, `agy_hud/config.py`)**: When `display.autoUpdateAgy` is enabled (default `true`) and Google's live manifest publishes a newer `agy` CLI binary, the detached background checker safely invokes official `agy update` (which preserves in-use binary inodes so open terminal windows are never killed or disrupted).
- **3-State Memory vs Disk vs Cloud Version Badge (`agy_hud/updater.py`, `agy_hud/renderer.py`)**: Compares this window's running `agy` process version against the on-disk binary (`0.005ms` stat check) and cloud manifest — rendering soft cyan `v1.6.4↻1.6.5` (`↻agy v1.6.5` in `essential`/`compact`) once the new binary is already installed on disk and merely waiting for an opportune relaunch, distinct from amber `v1.6.4→1.6.5` / `↑agy v1.6.5` when download is still pending.
- **Zero-Loss In-Pane Reloader `agy-reload` / `agy-r` (`agy_hud/reloader.py`, `bin/agy-reload`, `agy_hud/cli.py`)**: Throttled pane- and workspace-aware session recorder (`TMUX_PANE`, `ITERM_SESSION_ID`, `TERM_SESSION_ID`, `WEZTERM_PANE`, `KITTY_WINDOW_ID`, `cwd`) plus `agy-r` / `agy-reload` CLI (`os.execvp` with `--conversation <id>`) so exiting an old `agy` window with `Ctrl+D` and typing `agy-r` immediately resumes the exact same conversation in-place on the newly upgraded binary without closing tabs or losing split layouts.

---

## v1.9.2 (2026-12-25)

### Antigravity CLI (`agy`) Version Display & Live Update Detection
- **Non-Blocking `agy` CLI Manifest Version Checker (`agy_hud/updater.py`)**: Checks Google's live platform-specific Antigravity CLI manifest (`darwin_arm64` / `darwin_amd64` / `linux_*` / `windows_*`, with `antigravity.google/api/releases.json` fallback) every 6 hours in a detached background process (`0ms` on the render path).
- **Line 1 `agy` Version & Unambiguous Update Badges (`agy_hud/renderer.py`, `agy_hud/config.py`)**: Enables `display.showVersion` by default in `full` preset (`v1.6.4`), upgrades inline to amber `v1.6.4→1.6.5` when a newer `agy` CLI ships (or appends `↑agy v1.6.5` in `essential`/`compact` presets when `display.checkAgyUpdates` is enabled), and labels AGY-Hud updates clearly as `↑hud vX.Y.Z`.
- **`agy-hud doctor`, `preview` & TUI Config Integration (`agy_hud/cli.py`)**: `agy-hud doctor` now inspects your installed `agy --version` against the live latest CLI release, `preview` reflects your real installed `agy` version, and `agy-hud config` exposes `display.showVersion` & `display.checkAgyUpdates`.

---

## v1.9.1 (2026-12-25)

### Hotfix: Subagent Multi-Line Prompt Guard, Active Session Duration & Solo Badge Cleanup
- **Subagent Prompt-Spill Fix & Global Single-Line Lock (`agy_hud/renderer.py`, `agy_hud/transcript.py`)**: Works around an upstream `agy v1.6.4` payload bug where `subagents[].role` can contain the full multi-line prompt text — `clean_subagent_label()` now prefers the short `name` title when `role` is multi-line or long, truncates cleanly to `20–26` display columns, and every logical HUD row enforces a global no-newline invariant.
- **Active Sitting Duration for Resumed Conversations (`agy_hud/transcript.py`)**: Replaces raw calendar age since first message (which displayed `⏱ 30d1h` on resumed month-old chats) with active-bout tracking (`SESSION_IDLE_GAP_SEC = 2h`), resetting on multi-hour sleep breaks and freezing cleanly when tabs sit idle overnight.
- **Hide Redundant `🔒 Solo` Badge When `agy-worker` Is Off (`agy_hud/renderer.py`)**: Only displays `🔒 Solo` / `🔒 全权` when `display.showDevin` is enabled, keeping default opt-in-off sessions clutter-free even if stale per-session `solo` files exist.

---

## v1.9.0 (2026-12-25)

### Orchestrator Dual-Model Tracking, Split Telemetry, `/swarm`, Auto-Router Fix & Resilience
- **Orchestrator Dual-Model Topology & Split Telemetry (`agy_hud/renderer.py`, `agy_hud/config.py`, `agy_hud/transcript.py`)**: Reads configured `orchestrator.planner` & `orchestrator.executor` from `~/.gemini/antigravity-cli/settings.json` (mtime-cached `<0.05ms`), live-highlights Planner vs Executor turns (`[Orch · Carbon·high → ▸Neon·high]`, plus configurable `display.orchestratorStyle`: `both` / `active` / `mini` and narrow-pane `[Orch C(H)→▸N(H)]`), and tracks Planner vs Executor steps & Executor token share (`💬 4 (P:1·E:3 E:76%)`).
- **Orchestrator Quota Bucket Routing Fix & Burn-Out ETA (`agy_hud/renderer.py`)**: Fixes `select_quota_buckets()` misclassifying `Orchestrator (...)` as a third-party (`3p`) model, and adds projected quota exhaustion countdowns (`⚡~1h15m→0%` / `⚡~1h15m空`) when burn rate will hit `0%` before reset.
- **Native `/swarm` Roster & `agy v1.6+` `statusLine` Telemetry (`agy_hud/transcript.py`, `agy_hud/renderer.py`)**:
  - Reads `<brain>/<conv>/.system_generated/swarm/members.json` to display active/idle `/swarm` workers (`🐝 Swarm ▸ 2 (api, ui) · 1 idle`).
  - Uses native `subagents` (`running` vs `completed`: `🤖 ▸ Researcher · ✓1`) and zero-I/O `context_window.current_usage` cache hit percentage.
  - Adds actionable Line 1 badges for `tool_confirmation_pending` (`⚠ Approve` / `⚠ 待确认`), `pending_input_count` (`📥 +N`), `vim.mode`, and semantic `agent_state` colors (`error`, `reviewing`).
  - Upgrades context meter with two-stage warnings (`exceeds_200k_tokens` / `>=200k` amber TTFT zone + high-water `(/compact)` hint).
- **MCP & `agy-fast` Tool Shortening + Target Extraction (`agy_hud/renderer.py`, `agy_hud/transcript.py`)**: Maps `mcp_agy-fast_fast_*` and built-in tools (`FastSearch`, `FastEdit`, `FastCheck`, `Outline`, `Slices`, `PlanExit`, `Swarm`, `srv:tool`) and extracts `edits[0].path`, `toolSummary`, and `call_mcp_tool` targets.
- **Zero-Tool Mode Persistence & Orchestrator-Aware Auto-Router (`hooks/auto_router.py`)**: Saying `"这个会话你全权做"` / `"关闭自动派单提醒"` / `"重度省流"` / `"开启 worker"` now persists session state directly inside the `PreInvocation` hook (`0ms`, works even during read-only Plan Mode); Orchestrator prompts receive Plan-Mode-safe Executor delegation instructions.
- **Git Large-Repo Timeout Fallback & Worktree/Rebase Badges (`agy_hud/git_info.py`)**: Falls back to pure-Python `.git/HEAD` reading (`0.02ms`) with 15s adaptive backoff when `git status` times out on huge repos, and detects git worktrees (`⎇`) and `REBASE`/`MERGE`/`PICK`/`BISECT` states.
- **Automatic Orphan Cache GC & `agy-hud clean` (`agy_hud/config.py`, `agy_hud/updater.py`, `agy_hud/cli.py`, `agy_worker/cli.py`)**: Sweeps expired `tx_*.json`, `git_*.json`, `agy-session-modes/*.json`, and `agy-workers-stats/*.json` daily in the background updater and on demand via `agy-hud clean [--days N|--all]`.
- **Automatic Silent Background Update (`agy_hud/updater.py`, `agy_hud/config.py`, `agy_hud/cli.py`)**: When `display.autoUpdate` is enabled (default `true`) and GitHub publishes a newer release (with tag API fallback), the daily background check safely runs `git pull --ff-only` if the local working tree is clean — automatically upgrading on the next 300ms HUD tick (falling back to the `↑vX.Y.Z` reminder if dirty or disabled).
- **`agy-worker` Disabled by Default / Opt-In Only (`agy_worker/config.py`, `agy_worker/runner.py`, `agy_hud/config.py`, `agy_hud/cli.py`, `hooks/auto_router.py`, `rules/AGENTS.md`)**: Fresh installs and defaults now ship with `enabled: false`, `autoNudge: false`, and `showDevin/showSavings: false` so AGY-Hud runs as a pure, zero-noise statusline HUD out of the box; opt in anytime per-session (`"开启 worker"` / `agy-worker session set auto`) or globally (`agy-worker config set enabled true`).
- **Live `settings.json`-Aware Preview, TUI Config & Docs Sync (`agy_hud/cli.py`, `README.md`, `docs/README.zh-CN.md`, `skills/agy-hud/SKILL.md`)**: `agy-hud preview`, `themes`, `bars`, `config`, and `doctor` reflect your live configured model / Orchestrator pairing and cache stats.

---

## v1.8.3 (2026-11-27)

### Full-Mode Transcript Telemetry & Layout Fix
- **Automatic `transcript.jsonl` Resolution (`agy_hud/transcript.py` + `agy_hud/devin_info.py`)**: Resolves the active session's `transcript.jsonl` automatically from `session_id` / `conversation_id` / `ANTIGRAVITY_CONVERSATION_ID` (as well as directory-form or camelCase `transcriptPath`), unlocking live `💬 turns`, `⏱ duration`, `cache %`, `▸ running tool`, and `✓ tool counts` across all live `agy` windows.
- **Balanced `full` Multi-Line Layout (`agy_hud/renderer.py`)**: Places session telemetry (`💬 turns │ ⏱ duration │ cache %`) directly beside `Context` on Line 2 when `Context` and `5h / 7d` quota bars split across lines, keeping Line 1 uncluttered while utilizing Line 2 cleanly.

---

## v1.8.2 (2026-11-27)

### Polish & Narrow-Pane Protection
- **Short Approval Plan-Peek (`hooks/auto_router.py`)**: When the user replies with a brief confirmation (e.g. `"可以的 全面开始"`, `"1 2都要"`, `"go ahead"`), the `PreInvocation` auto-router peeks at the tail of `transcriptPath` (<2ms) to check whether the approved assistant plan involves backend/API/DB/test work — triggering the delegation reminder automatically while staying silent on pure UI plans.
- **Line 1 Narrow-Pane Width Protection (`agy_hud/renderer.py`)**: Progressively compacts Line 1 (2-level path → basename → compact `(branch)` → drop plan tier) when terminal split panes are narrow, ensuring trailing savings badges like `⚡ W:92% (-9.4M)` never clip off the right edge.

---

## v1.8.1 (2026-11-27)

### Smart `PreInvocation` Auto-Router Hook & Per-Session Switches
- **Zero-Noise `PreInvocation` Auto-Router (`hooks.json` + `hooks/auto_router.py`)**: Automatically injects a compact (~65-token) delegation reminder at the start of backend/test/migration/i18n/full-stack-module turns (`invocationNum == 0` only), preventing rule attenuation in long 30–80+ turn conversations while keeping **0-token silence** on pure frontend UI polish, Q&A, and tool loops (zero prompt-cache invalidation).
- **Per-Session & Global Instant Toggle**:
  - `agy-worker session set solo` automatically silences both worker dispatch and auto-nudge for that session.
  - `agy-worker session nudge off|on` (or `--no-nudge`) independently toggles the auto-router for the current session only — takes effect immediately on the next message without restarting.
  - `agy-worker config set autoNudge false|true` controls the global default.

---

## v1.8.0 (2026-11-27)

### Quality Gates, Streaming Parity, Parallel Isolation & Modular Architecture
- **Automated Verification & Self-Heal Loop (`--verify` + `--verify-retries`)**: Run any test/typecheck command (`--verify "go test ./..."`, `--verify "npm test"`) automatically after the worker exits. Shows live `✅ Verify PASS` / `❌ Verify FAIL` pills in both the web monitor and AGY-Hud (`✓v` / `verify fail`); on failure, automatically feeds the error tail back to the worker to self-heal (default 1 retry, exit code `5` if still failing).
- **Filesystem Path Guardrails (`--allow-paths` / `--deny-paths` + `defaultDenyPaths`)**: Enforces glob-based file-scope protection after execution (supporting `**`, directory prefixes like `frontend/`, and basename globs like `*.css` / `wrangler.toml`). Out-of-scope edits are automatically reverted from the pre-dispatch snapshot (or warned with `--warn-only-paths`).
- **Codex & Claude Live JSONL Stream Parsing**: Switched Codex to `codex exec --json` and Claude Code to `claude -p --output-format stream-json --verbose` with a unified `StreamEventTracker`, bringing real-time thinking blocks, paired tool calls/outputs, turn counts, and exact token accounting to all three backends (`devin`, `codex`, `claude`).
- **Isolated Parallel Git Worktree Execution (`--worktree` + `agy-worker worktree list|prune`)**: Run multiple workers concurrently on the same git repository without workspace collisions; clean diffs & new files are automatically applied back to the main working tree on success (falling back cleanly to preserving the worktree on patch conflict).
- **Automatic Artifact Retention Cleanup**: Automatically prunes expired/excess offline replays, git snapshots, stale state files, and temp logs (`retentionDays: 14`, `maxReplays: 50`, `maxSnapshots: 30`), plus `agy-worker clean --all`.
- **Modular `agy_worker/` Package Refactor & Unit Test Suite**: Split the 2,722-line `bin/agy-worker` monolith into `agy_worker/` (`config.py`, `guards.py`, `git_ops.py`, `backends.py`, `monitor.py`, `runner.py`, `cli.py`) behind a thin `bin/agy-worker` entrypoint, with 9 new dedicated unit tests (20/20 passing).

---

## v1.7.0 (2026-11-27)

### Hardening & Cross-Platform Support
- **Worker Backend Health Diagnostics (`agy-worker doctor` + `agy-hud doctor`)**: One-command inspection of local `devin` (binary, auth credentials, `sessions.db`), `codex`, and `claude` backends, active workers, offline replay disk usage, and active defaults.
- **Deep `--prompt-file` Frontend & Deployment Guardrail**: Extended the CLI guardrail beyond `--task` titles to also scan the first 45 lines of `--prompt` / `--prompt-file` specs, preventing vague-title bypasses while continuing to allow pure backend, test suites, i18n JSON dictionaries, and typecheck fixes.
- **Cross-Platform Windows Support**: Added Windows process-tree termination (`taskkill /F /T`), `CREATE_NEW_PROCESS_GROUP` isolation, `os.startfile` browser open, PowerShell live-tail watch, and `.cmd` shims in `~/.local/bin` via `agy-hud install` & `install.ps1`.

---

## v1.6.2 (2026-11-27)

### Safeguards
- **Hard Frontend UI & Deployment Prohibition (`rules/AGENTS.md` + `bin/agy-worker`)**: Upgraded the delegation rules with an explicit **HARD PROHIBITION** forbidding delegation of frontend UI/CSS/layout/visual redesigns or production deployments to `agy-worker` (even in `heavy` mode or after writing a detailed spec), backed by a CLI guardrail (exit code `4`) that blocks accidental frontend/deploy dispatches unless `--allow-frontend` is explicitly passed on user request.

---

## v1.6.1 (2026-11-27)

### UX & Documentation
- **Always-Visible Idle Worker Indicator (`⚙ W:0%`)**: When worker delegation is enabled in `auto`/`heavy` mode and no worker has run yet in the current session, AGY-Hud now displays a subtle `⚙ W:0%` indicator on Line 1 (flipping to `⚡ W:xx% (-xxxk)` as soon as a worker starts, or `🔒 Solo` in solo mode; hidden in `minimal` preset or when `display.showDevin` is `false`).
- **Complete Dispatch Architecture & Savings Guide**: Added the full 5-stage `agy-worker` dispatch workflow, real token-saving benchmarks, and complete command reference to both `README.md` and `docs/README.zh-CN.md`.

---

## v1.6.0 (2026-11-27)

### New Features
- **Static Offline Chat Replay HTML (`agy-worker open` & `agy-worker history`)**: Every finished worker job automatically saves a self-contained single-file HTML replay (including full conversation stream, thinking blocks, paired tool inputs/outputs, and embedded red/green `git diff` snapshots — keeping the latest 50 replays). Reopen any past job anytime via `agy-worker open [job_id|latest]`.
- **Single-Entry Multi-Worker Hub (`agy-worker hub` / `dashboard`) & Parallel Peer Switcher**:
  - Launch `agy-worker hub` for a unified web control center listing all live parallel workers, offline replay history, and cumulative saved tokens in a single browser tab.
  - When 2+ workers run in parallel, every live worker monitor also displays an automatic top pill bar to jump between parallel workers in one click.

---

## v1.5.1 (2026-11-27)

### Fixes
- **Real-Time Live Token Savings Display**: AGY-Hud now includes `live_tokens` from currently running workers right on Line 1 (`⚡ W:xx% (-xxxk)`) — updating live every 1.5s while Devin works instead of waiting until exit — and falls back to recent (≤12h) workspace-matched stats if `conversation_id` is omitted from the statusLine payload.
- **Record Real Work Even on Max Timeout**: When Devin executes real turns (e.g. 2.35M tokens across 32 turns) and hits `maxTimeout`, those real offloaded tokens are now properly recorded in session savings. Default `maxTimeout` raised from `900s` (15m) to `1800s` (30m) so healthy long refactors aren't cut off mid-test.
- **Never Clip Clickable Watch URL**: Line 3 now reserves exact columns for `http://127.0.0.1:<port>` first, dynamically trimming task/action labels on narrow terminals so the URL never gets cut off to `http:`.

---

## v1.5.0 (2026-11-27)

### UX & Live-Watch Upgrade
- **Chat-Style Live Monitor (`http://127.0.0.1:<port>`)**: Redesigned the worker live-watch page into a full real-time conversation view (Main Agent Spec bubble → Devin collapsible `💭 思考过程` thinking block + paired `⚙ Tool Call` input/output cards + Markdown reply stream, preserving expand/collapse state across refreshes).
- **No Auto Terminal Popup Warning**: Opening `http://127.0.0.1:<port>` now opens the web monitor quietly without auto-launching iTerm/Terminal `.command` popups; click `[弹出终端]` only when you want a native terminal window.
- **Built-in Live File Diff Viewer (`/diff?file=...`) & One-Click Undo Copy**: Click any changed file in the sidebar to inspect its syntax-colored red/green `git diff` right inside the monitor, or copy the `agy-worker undo <job_id>` rollback command with one click.

---

## v1.4.0 (2026-11-27)

### New Features
- **Daily Non-Blocking GitHub Update Checker (`↑v1.x.x`) & Self-Healing `agy-hud update`**: Checks GitHub Releases at most once per 24h in a detached background process (0ms render impact), surfaces a subtle `↑v...` badge in AGY-Hud & `agy-hud doctor`, and automatically migrates non-git installs when running `agy-hud update`.
- **Auto-Fallback Retry Chain (`fallbackModels`, default `["swe-2-1-xhigh"]`)**: If the primary worker (e.g. `swe-2-1-max`) hits `idleTimeout` or fails unexpectedly, `agy-worker` automatically kills the stalled process group and retries with the next configured fallback model/backend.
- **Pre-Dispatch Non-Intrusive Git Snapshot & One-Command Rollback (`agy-worker undo`)**: Captures a zero-footprint `git stash create` snapshot + untracked file baseline before each run so any undesirable worker edit can be cleanly reverted with `agy-worker undo [job_id|latest]` (supports `--dry-run`).
- **macOS Native Desktop Notifications (`notifyOnDone`)**: Pops a lightweight macOS notification when a background worker completes, times out, or fails (`--no-notify` or `agy-worker config set notifyOnDone false` to disable).
- **Updated Interactive TUI (`agy-hud config`)**: Added `showDevin`, `showSavings`, `workerScope`, and `checkUpdates` directly to the arrow-key configurator.

---

## v1.3.0 (2026-11-27)

### New Features
- **Live Devin Execution Probe & Interactive Monitoring Dashboard**: `agy-worker` now polls Devin's local SQLite `sessions.db` every 1.5s (read-only indexed lookup) to stream every live tool call (`tool_call_state`), turn progress, live token count, and `git status` file list directly into both the `.log` file (so `tail -f` terminal shows real-time steps!) and the upgraded dark web dashboard (`http://127.0.0.1:<port>`), complete with heartbeat status, stall alerts, and a one-click **`[终止任务]`** kill button.
- **4-Layer Anti-Hang & Zombie Process Protection**:
  - Isolated process groups (`start_new_session=True` + `os.killpg` SIGTERM -> 3s -> SIGKILL) so child/grandchild processes (`devin acp`, test runners) never leak as orphans.
  - Dual watchdog: `idleTimeout` (default `180s` of zero activity) + `maxTimeout` (default `900s` hard cap), plus live stall warning (`⚠ idle 1m15s` / `⚠ 停滞`) after 60s.
  - Parent-death orphan guard: automatically reaps worker process group if parent terminal/agent crashes.
  - CLI management: `agy-worker ps`, `agy-worker kill <job_id|all>`, and `agy-worker stats`.
- **Persistent Per-Session Modes & Worker Intervention Ratio (`⚡ W:46% (-82k)`)**:
  - Configure per-session delegation strategy (`agy-worker session set solo|auto|heavy [--backend codex|claude] [--model ...]`) without mutating global defaults; persists across `/compact` and renders crisp badges (`🔒 Solo`, `🔥 W:heavy`, `📌 W:codex`) directly in AGY-Hud.
  - Displays live Worker intervention ratio & saved tokens (`⚡ W:46% (-82k)` / `⚡ W:46% (省82k)`) plus active worker tool step (`· Edit index.html`) in AGY-Hud.

---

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
