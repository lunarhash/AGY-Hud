# AGY-Hud

<p align="center">
  <img src="https://img.shields.io/badge/version-v1.6.0-38bdf8?style=flat-square" alt="Version v1.6.0" />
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

### `full` (Full telemetry: token breakdown, turns, duration, cache hit%, live tool targets & subagents)
```text
[Gemini 4 Carbon · high] Ultra │ auto │ ~/Projects/AGY-Hud git:(main* ↑1 ~2) │ 💬 8 │ ⏱ 18m │ cache 86% │ ● working
Context █▍░░░░░░░░ 14.2% (149k/1M) │ 5h █████████▌ 96.4% left (↻ 2h 15m) │ 7d █████████▊ 99.1% left (↻ 6d 21h)
▸ Edit renderer.py │ ✓ Write ×20 · ✓ Bash ×19 · ✓ Read ×14 │ 🤖 Image Generator
```

### `compact` (Single-line powerline style)
```text
[Carbon · high] │ auto │ ~/AGY-Hud git:(main*) │ Ctx 14.2% │ 5h 96.4% · 7d 99.1%
```

---

## Features

- **High-Precision Sub-Pixel Gauges (`smooth` & `braille`)**: 80-step Unicode eighth-block (`█▉▊▋▌▍▎▏`) and Braille (`⣿⣷⣧⣇⡇⡆⡄⡀⣀`) progress bars alongside `block`, `dot`, `line`, and `shaded` styles.
- **Dual Quota Gauges (`5h` + `7d` Weekly) & Pace Target Ticks**: Displays short-term 5-hour rolling limits and 7-day weekly ceilings side by side with live reset countdowns (`↻`), burn-rate warnings (`⚡`), and visual in-bar pace target markers (`│`).
- **Model-Aware Quota Pools**: Automatically tracks `gemini-5h` / `gemini-weekly` on Gemini models and switches to `3p 5h` / `3p 7d` when using Claude or GPT third-party models (or `quota.windows = all` for everything).
- **Rich Live Tool Targets & Transcript Telemetry**: Incremental `(size, mtime_ns)` cached parsing of `transcript.jsonl` (`~0.10ms` warm render!) showing active tool filenames/commands (`▸ Edit renderer.py`), frequency-sorted tool counts (`✓ Write ×20`), subagents (`🤖 Image Generator`), turn count (`💬 8`), duration, and cache hit%.
- **Smart Context Compaction Hint (`/compact`)**: Automatically highlights `(/compact)` next to the context gauge when context usage reaches `≥85%`.
- **8 Themes, 4 Separators & 7 Languages**: Built-in `default`, `catppuccin`, `tokyo-night`, `dracula`, `rose-pine`, `nord`, `gruvbox`, and `solarized` themes; `│`, `·`, `╱`, `❯` separators; and native labels in `en`, `zh`, `zh-tw`, `ja`, `ko`, `es`, and `ru`.
- **Interactive TUI Configurator, Diagnostics & Sync**: Run `agy-hud config` for a live-preview terminal menu, `agy-hud doctor` for health & speed benchmarks, and `agy-hud export` / `import` to sync configs across machines.
- **Built-in Multi-Backend Worker Delegation (`agy-worker` + Live `[围观]` Watch)**: Offload mechanical tasks to local Devin (free `swe-2-1-high`/`xhigh`/`max`), Codex, or Claude Code CLIs in bypass mode, watch live progress directly inside AGY-Hud with Cmd+Click `[围观]` terminal pop-out (or `agy-worker watch`), and toggle full-ownership per session anytime (`这个会话你全权做` / `/agy-worker off`).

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

# Run diagnostics & render latency benchmark
agy-hud doctor

# Export / Import personal config across computers & pull updates
agy-hud export my-hud.json
agy-hud import my-hud.json
agy-hud update
```

### 3. Configure Directly Inside `agy`
Because AGY-Hud installs the global `/agy-hud` skill, you can tell `agy` directly:
- *"Use `/agy-hud` to switch to the dracula theme with smooth progress bars"*
- *"Switch AGY-Hud to the `full` preset"*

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
