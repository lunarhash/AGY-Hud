# AGY-Hud

<p align="center">
  <img src="https://img.shields.io/badge/version-v1.9.3-38bdf8?style=flat-square" alt="Version v1.9.3" />
  <img src="https://img.shields.io/badge/python-3.8%2B-22c55e?style=flat-square" alt="Python 3.8+" />
  <img src="https://img.shields.io/badge/dependencies-zero-a855f7?style=flat-square" alt="Zero Dependencies" />
  <img src="https://img.shields.io/badge/license-MIT-f59e0b?style=flat-square" alt="MIT License" />
</p>

<p align="center">
  <strong>English</strong> ·
  <a href="docs/README.zh-CN.md">简体中文</a> ·
  <a href="docs/README.zh-TW.md">繁體中文</a> ·
  <a href="docs/README.ja.md">日本語</a> ·
  <a href="docs/README.ko.md">한국어</a> ·
  <a href="docs/README.es.md">Español</a> ·
  <a href="docs/README.ru.md">Русский</a>
</p>

<p align="center">
  A <a href="https://github.com/jarrodwatts/claude-hud"><code>claude-hud</code></a> inspired, zero-dependency, real-time statusline Heads-Up Display (HUD) &amp; native plugin for <strong>Google Antigravity CLI (<code>agy</code>)</strong>.
</p>

<p align="center">
  <img src="assets/preview.png" alt="AGY-Hud Live Terminal Screenshot" width="820" />
</p>

---

## Layout Presets

### `essential` (Default adaptive 2-line HUD)
```text
[Gemini 4 Carbon · high] Ultra │ auto │ ~/Projects/AGY-Hud git:(main*) │ ● working
Ctx █▏░░░░░░ 14.2% │ 5h ███████▌ 94.2% (↻2h15m) │ 7d ███████▏ 88.5% (↻5d22h)
```

### `full` (Full telemetry: Orchestrator dual-model split, token breakdown, turns, duration, cache hit%, live tool targets, `/swarm` & subagents)
```text
[Orch · Carbon·high → ▸Neon·high] Ultra v1.6.4 │ auto │ ~/Projects/AGY-Hud git:(main* ↑1 ~2) │ ● working
Context █▍░░░░░░░░ 14.2% (149k/1M) │ 💬 8 (P:3·E:7 E:74%) │ ⏱ 18m │ cache 86%
5h █████████▌ 96.4% left (↻ 2h 15m) │ 7d █████████▊ 99.1% left (↻ 6d 21h)
▸ FastEdit renderer.py +1 │ ✓ Read ×14 · ✓ FastSearch ×8 │ 🐝 Swarm ▸ 2 (api, ui) · 1 idle
```

### `compact` (Single-line powerline style)
```text
[Carbon · high] │ auto │ ~/AGY-Hud git:(main*) │ Ctx 14.2% │ 5h 96.4% · 7d 99.1%
```

---

## Features

- **Orchestrator Dual-Model Tracking & Split Telemetry**: Reads your configured Planner + Executor + Effort levels directly from `settings.json`, live-highlights which leg is active (`[Orch · Carbon·high → ▸Neon·high]`, configurable via `display.orchestratorStyle`), routes quota buckets accurately, and reports Planner vs Executor step & token offload ratios (`💬 8 (P:3·E:7 E:74%)`).
- **High-Precision Sub-Pixel Gauges (`smooth` & `braille`)**: 80-step Unicode eighth-block (`█▉▊▋▌▍▎▏`) and Braille (`⣿⣷⣧⣇⡇⡆⡄⡀⣀`) progress bars alongside `block`, `dot`, `line`, and `shaded` styles.
- **Dual Quota Gauges (`5h` + `7d` Weekly), Pace Ticks & Burn-Out ETA**: Displays short-term 5-hour rolling limits and 7-day weekly ceilings side by side with live reset countdowns (`↻`), burn-rate warnings (`⚡`), projected exhaustion ETA (`⚡~1h15m→0%` when burning faster than reset), and in-bar pace target markers (`│`).
- **Native `agy v1.6+` Telemetry, `/swarm` & MCP Tool Beautification**: Zero-I/O `current_usage` cache%, native running vs completed `subagents`, native `/swarm` roster badge (`🐝 Swarm`), actionable `⚠ Approve` / `📥 +N` / `vim.mode` indicators, clean `agy-fast` & MCP tool names (`FastSearch`, `FastEdit`, `srv:tool`), and resilient Git worktree (`⎇`) / `REBASE` / monorepo timeout fallback.
- **Two-Stage Context Alerts, Silent `agy` CLI & HUD Auto-Update, `agy-reload` (`agy-r`) & Cache GC**: Amber TTFT warning at `≥200k` (`exceeds_200k_tokens`), high-water `(/compact)` hint, silent background `agy update` (`display.autoUpdateAgy: true`) with 3-state version awareness (`v1.6.4` up-to-date · `v1.6.4→1.6.5` pending · `v1.6.4↻1.6.5` / `↻agy v1.6.5` installed on disk ready for zero-loss in-pane reload via `Ctrl+D` → `agy-r`), silent AGY-Hud auto-update (`display.autoUpdate: true`), daily orphan cache pruning, and `agy-hud clean`.
- **8 Themes, 4 Separators & 7 Languages**: Built-in `default`, `catppuccin`, `tokyo-night`, `dracula`, `rose-pine`, `nord`, `gruvbox`, and `solarized` themes; `│`, `·`, `╱`, `❯` separators; and native labels in `en` / `zh` / `zh-tw` / `ja` / `ko` / `es` / `ru`.
- **Interactive TUI Configurator, Diagnostics & Sync**: Run `agy-hud config` for a live-preview terminal menu, `agy-hud doctor` for health & speed benchmarks, and `agy-hud export` / `import` to sync configs across machines.
- **Optional Multi-Backend Worker Delegation (`agy-worker`, Disabled by Default)**: Opt-in CLI delegation for Devin (free `swe-2-1-high`/`xhigh`/`max`), Codex, or Claude Code. Off by default on fresh installs (`enabled: false`, `autoNudge: false`, `showDevin: false`) so AGY-Hud stays a pure zero-noise HUD; enable anytime per-session (`"开启 worker"` / `agy-worker session set auto`) or globally (`agy-worker config set enabled true` + `agy-hud set display.showDevin true`).

```text
[Gemini 4 Carbon · high] Ultra │ auto │ ~/project │ ⚡ W:46% (-82k)
Ctx █▏░░░░░░ 14.2% │ 5h ███████▌ 94.2% (↻2h15m) │ 7d ███████▏ 88.5% (↻5d22h)
⚙ Devin [swe-2-1-max] ◓ 批量重构 API 层 · Edit routes.ts (35s) http://127.0.0.1:54321
```

> **Quick Worker Controls**: `agy-worker session set solo|auto|heavy` · `agy-worker hub` (unified multi-worker dashboard) · `agy-worker open [id|latest]` (offline chat replay) · `agy-worker undo` · `agy-worker ps` · `agy-worker kill <id|all>` · `agy-worker stats`.

---

## Quick Install

### macOS & Linux

**One-line install (recommended):**

```bash
curl -fsSL https://raw.githubusercontent.com/lunarhash/AGY-Hud/main/install.sh | bash
```

Or clone manually:

```bash
git clone https://github.com/lunarhash/AGY-Hud.git ~/.gemini/antigravity-cli/agy-hud-src
~/.gemini/antigravity-cli/agy-hud-src/install.sh
```

### Windows (PowerShell)

```powershell
irm https://raw.githubusercontent.com/lunarhash/AGY-Hud/main/install.ps1 | iex
```

> If `agy` is already open during installation, run `/statusline enable` inside `agy` (or restart `agy`) to activate immediately.

---

## Usage & Configuration

### 1. Interactive TUI Configurator (with Live Preview)
```bash
agy-hud config
```
Use `↑/↓` to select, `←/→/Space/Enter` to cycle values, `s/q` to save & quit, and `r` to reset defaults.

### 2. CLI Shortcuts
```bash
# Preview all 4 presets, 8 themes, or 6 bar styles
agy-hud preview --all
agy-hud themes
agy-hud bars

# Switch preset: essential (default) | full | compact | minimal
agy-hud preset full

# Switch color theme: default | catppuccin | tokyo-night | dracula | rose-pine | nord | gruvbox | solarized
agy-hud set theme dracula

# Switch progress bar style: smooth (█▋░) | block (█░) | dot (●○) | line (━─) | shaded (▓░) | braille (⣿⣄⣀)
agy-hud set barStyle smooth

# Switch HUD label language: en | zh | zh-tw | ja | ko | es | ru
agy-hud set language en

# Switch Orchestrator badge style: both (default) | active | mini
agy-hud set display.orchestratorStyle both

# Run diagnostics, render latency benchmark & agy CLI version check
agy-hud doctor

# Clean stale transcript/session caches older than N days
agy-hud clean --days 14

# Zero-loss in-pane agy CLI reload after background upgrade (Ctrl+D inside agy, then run)
agy-r          # alias for agy-reload

# Export / Import personal config across computers & pull updates
agy-hud export my-hud.json
agy-hud import my-hud.json
agy-hud update
```

### 3. Configure Directly Inside `agy`
Because AGY-Hud installs the `/agy-hud` skill (plus the opt-in `/agy-worker` skill), you can tell `agy` directly:
- *"Use `/agy-hud` to switch to the dracula theme with smooth progress bars"*
- *"Switch AGY-Hud to the `full` preset and show the `agy` CLI version"*
- *"Run `agy-hud doctor` to inspect HUD & `agy` CLI update status"*
- *(Optional, when you want worker delegation)* *"开启 worker"* / *"/agy-worker on"*

---

## Optional: AGY-Worker Multi-Backend Delegation (Opt-In, Disabled by Default)

AGY-Hud also bundles an **optional** `agy-worker` CLI (alias `devin-worker`, **disabled by default** on fresh installs) for teams who want a hybrid **Architect + Free Worker** pipeline that keeps architecture, frontend UI/UX, and final diff review in your flagship model while offloading heavy multi-turn mechanical work to local **Devin (free `swe-2-1-max` / `xhigh`)**, **Codex**, or **Claude Code** CLIs.

### End-to-End Dispatch Workflow

```text
User Request
  │
  ▼
[1. Main Agent Division of Labor]  (rules/AGENTS.md)
  ├─ Architecture / Frontend UI / Core Logic / 1 Sample File / <50-line edits ──▶ Main Model
  ├─ Session in 🔒 Solo mode ──────────────────────────────────────────────────▶ 100% Main Model
  └─ Batch CRUD / Test Suites / Refactors / Migrations / Bulk Type Fixes ──────▶ agy-worker
                                                                                   │
                                                                                   ▼
[2. Pre-Dispatch Safety Guards]  (bin/agy-worker)
  ├─ Enforce per-session solo hard guard & Devin free-model whitelist (blocks paid -lightning)
  ├─ Capture zero-footprint git snapshot (`git stash create`) for one-click `agy-worker undo`
  └─ Launch quiet localhost chat monitor (http://127.0.0.1:<port>) + session-scoped HUD state
                                                                                   │
                                                                                   ▼
[3. Isolated Process Group + 1.5s Live Probe + Watchdog]
  ├─ Bypass startup (zero workspace/permission prompts) in dedicated PGID (`start_new_session`)
  ├─ Live 1.5s SQLite probe streams Thinking, Tool Inputs/Outputs, Diffs & Live Tokens
  │    ├─ Web Chat Monitor: conversation view + click-to-Diff + parallel peer switcher bar
  │    └─ AGY-Hud: live `⚙ W:0%` → `⚡ W:46% (-82k)` + active step + stall warning (≥60s)
  └─ 4-Layer Anti-Hang Protection:
       • Idle timeout (180s zero activity) → kill PGID → [4. Auto-Fallback Retry]
       • Max timeout (1800s) / parent-exit orphan guard / manual Kill button & CLI
                                                                                   │
                                                                                   ▼
[4. Auto-Fallback Retry]
  └─ On timeout or crash (never on manual kill), retries next model in `fallbackModels`
     (e.g. `swe-2-1-max` → `swe-2-1-xhigh` → `codex`)
                                                                                   │
                                                                                   ▼
[5. Token Accounting, Offline Replay & Final Review]
  ├─ Records real offloaded tokens into session ledger + updates HUD intervention ratio
  ├─ Saves self-contained offline HTML replay (`agy-worker open [id|latest]`) + macOS notice
  └─ Returns compact summary + `git diff --stat` to main model for final diff review
```

### Typical Token Savings (vs. 100% Main Model)

| Mode / Workload | Typical Main-Model Savings | Notes |
| :--- | :---: | :--- |
| **`auto` (Full-Stack Daily Work)** | **45% – 65%** | Main model owns architecture & frontend UI; backend & tests offloaded |
| **`auto` (Heavy Backend / Tests / Refactors)** | **75% – 90%** | Multi-turn edit-test-fix loops (20–30+ turns, 1M–2M+ tokens) run free on `swe-2.1` |
| **`heavy` (`agy-worker session set heavy`)** | **65% – 85%** | Aggressive delegation for everything except top-level architecture & UI polish |
| **Pure Frontend UI / Visual Polish** | **0% – 15%** | Intentionally kept on the flagship model to preserve visual fidelity |
| **`solo` (`agy-worker session set solo`)** | **0%** | 100% main-model ownership for the current session only |

### Code Quality Guarantee & When to Use `🔒 Solo`

Delegating mechanical execution does **not** sacrifice final code quality (typically **95%–98% identical** to 100% main-model implementation) because quality-critical work never leaves your flagship model:

- **Hard Red Lines (Rule + CLI Guardrail)**: 100% of **frontend UI/CSS/layout**, **system architecture**, **data/API contracts**, **tricky core logic**, and **production deployments** stay strictly in the main model. `bin/agy-worker` additionally scans `--task` and `--prompt`/`--prompt-file` and hard-blocks accidental frontend UI or deploy dispatches (exit code `4`).
- **Three Quality Gates on Delegated Work**:
  1. **Reference Sample + Hard Checks**: The main model writes the first reference file, types/contracts, and a clear Spec before the worker replicates the pattern and passes `tsc` / `go test` / unit tests.
  2. **Main-Model `git diff` Review**: Every worker finishes by returning a compact summary + `git diff --stat`; the main model reviews the diff and fixes any subtle edge cases before reporting done.
  3. **Zero-Cost Rollback**: Every dispatch records a non-intrusive `git stash create` snapshot, so `agy-worker undo` reverts all tracked and untracked changes in one command if you aren't satisfied.
- **When to Switch to `🔒 Solo` (`agy-worker session set solo`)**: Say *"handle this session solo"* / `"/agy-worker off"` for high-stakes single-point modules (payment settlement, distributed locks/concurrency, security/auth core) or small bespoke repos where you want 100% single-author nuance throughout.

### Opt-In Activation (Disabled by Default)

- **Fresh Installs & Default Behavior**: `agy-worker` ships **disabled by default** (`enabled: false`, `autoNudge: false`, `display.showDevin: false`, `display.showSavings: false`) so AGY-Hud remains a clean, zero-noise statusline HUD with zero surprise background delegation or extra badges.
- **Enable for the Current Session Only**: Say *"开启 worker"* / *"/agy-worker on"* (or run `agy-worker session set auto` / `agy-worker session set heavy`). The preference is isolated by `conversation_id` and survives `/compact`. Say *"全权做"* / *"/agy-worker off"* anytime to switch back to `🔒 Solo`.
- **Enable Globally Across All Sessions**: Run `agy-worker config set enabled true` (and optionally `agy-hud set display.showDevin true` to display live worker/savings badges in the HUD). You can disable it globally again anytime with `agy-worker config set enabled false`.

### Essential `agy-worker` Commands

```bash
# Dispatch with automated verify self-heal, path guardrails & isolated git worktree
agy-worker --task "Backend CRUD + tests" --cwd "<repo>" --prompt-file /tmp/spec.md \
  --allow-paths "backend/**,tests/**" --deny-paths "frontend/**,*.css" \
  --verify "go test ./..." --verify-retries 1 --worktree

# Per-session modes (isolated by conversation_id, survives /compact, never mutates global config)
agy-worker session set solo                    # 🔒 Solo: 100% main model (also silences auto-router)
agy-worker session set heavy                   # 🔥 W:heavy: aggressive token saving
agy-worker session set auto --backend codex    # 📌 W:codex: pin Codex (live JSONL stream)
agy-worker session nudge off                   # Silence PreInvocation auto-router for this chat only
agy-worker session nudge on                    # Re-enable PreInvocation auto-router for this chat
agy-worker session reset                       # Back to default auto (auto-nudge=on)

# Multi-worker Hub, offline replays, worktrees, rollback & stats
agy-worker hub                                 # Single-entry web hub (live workers + replays)
agy-worker open [job_id|latest]                # Open self-contained offline chat replay HTML
agy-worker history                             # List recent saved replays
agy-worker ps                                  # List active workers, PGID, step & idle time
agy-worker kill <job_id|all>                   # Force-kill worker + entire child process group
agy-worker undo [job_id|latest] [--dry-run]    # Revert a job's tracked & untracked file changes
agy-worker worktree list                       # List / prune kept isolated worktrees
agy-worker clean [--all]                       # Clean stale states & prune expired artifacts
agy-worker stats [--all]                       # Show session or all-time saved tokens

# Global worker configuration (~/.gemini/config/agy-worker.json)
agy-worker config show
agy-worker config set defaultModel swe-2-1-max
agy-worker config set fallbackModels swe-2-1-xhigh,swe-2-1-high
agy-worker config set defaultDenyPaths frontend/**,*.css
agy-worker config set idleTimeout 180
agy-worker config set maxTimeout 1800
agy-worker config set retentionDays 14
agy-worker config set notifyOnDone true
```

---

## `config.json` Reference

Stored at `~/.gemini/antigravity-cli/agy-hud/config.json`:

```json
{
  "preset": "essential",
  "language": "en",
  "lineLayout": "auto",
  "theme": "default",
  "barStyle": "smooth",
  "barWidth": "auto",
  "separatorStyle": "bar",
  "pathLevels": 2,
  "quota": {
    "mode": "remaining",
    "windows": "both",
    "showReset": true,
    "showPaceWarning": true,
    "showPaceMarker": true
  },
  "gitStatus": {
    "enabled": true,
    "showDirty": true,
    "showAheadBehind": true,
    "showFileStats": false
  },
  "display": {
    "showModel": true,
    "showEffort": true,
    "orchestratorStyle": "both",
    "showTier": true,
    "showMode": true,
    "showPath": true,
    "showContextBar": true,
    "contextValue": "auto",
    "showCompactHint": true,
    "showQuota": true,
    "quotaBarEnabled": true,
    "showTools": "working",
    "showToolTargets": true,
    "showAgents": true,
    "showDevin": false,
    "showSavings": false,
    "workerScope": "session",
    "checkUpdates": true,
    "checkAgyUpdates": true,
    "autoUpdate": true,
    "autoUpdateAgy": true,
    "showTasks": true,
    "showTurns": false,
    "showDuration": false,
    "showCache": false,
    "showCost": false,
    "showVersion": false
  }
}
```

---

## Uninstall

```bash
agy-hud uninstall
```

## License

MIT
