# AGY-Hud

<p align="center">
  <img src="https://img.shields.io/badge/version-v1.1.0-38bdf8?style=flat-square" alt="Version v1.1.0" />
  <img src="https://img.shields.io/badge/python-3.8%2B-22c55e?style=flat-square" alt="Python 3.8+" />
  <img src="https://img.shields.io/badge/dependencies-zero-a855f7?style=flat-square" alt="Zero Dependencies" />
  <img src="https://img.shields.io/badge/license-MIT-f59e0b?style=flat-square" alt="MIT License" />
</p>

<p align="center">
  <strong>English</strong> ·
  <a href="docs/README.zh-CN.md">简体中文</a> ·
  <a href="docs/README.ja.md">日本語</a> ·
  <a href="docs/README.ko.md">한국어</a> ·
  <a href="docs/README.es.md">Español</a>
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
Ctx █░░░░░░░ 14% │ 5h ███████░ 96.4% (↻2h15m) │ 7d ███████░ 99.1% (↻6d21h)
```

### `full` (Full telemetry: token breakdown, duration, cache hit%, live tools & subagents)
```text
[Gemini 4 Carbon · high] Ultra │ auto │ ~/Projects/AGY-Hud git:(main* ↑1 ~2) │ ⏱ 18m │ cache 86% │ ● working
Context █░░░░░░░░░ 14% (149k/1M) │ 5h █████████░ 96.4% left (↻ 2h 15m) │ 7d █████████░ 99.1% left (↻ 6d 21h)
▸ Bash │ ✓ Read ×6 · ✓ Write ×4 · ✓ Web ×3 │ 🤖 Image Generator
```

### `compact` (Single-line powerline style)
```text
[Carbon · high] │ auto │ ~/AGY-Hud git:(main*) │ Ctx 14% │ 5h 96.4% · 7d 99.1%
```

---

## Features

- **Dual Quota Gauges (`5h` + `7d` Weekly)**: Displays both short-term 5-hour rolling limits and 7-day weekly ceilings side by side, complete with live reset countdowns (`↻`) and burn-rate pace warnings (`⚡`).
- **Model-Aware Quota Pools**: Automatically tracks `gemini-5h` / `gemini-weekly` when running Gemini models and switches to `3p 5h` / `3p 7d` when using Claude or GPT third-party models (or set `quota.windows = all` to show everything).
- **Responsive Width & Multi-Language Labels (`en`, `zh`, `ja`, `ko`, `es`)**: Adapts seamlessly across 80-column standard terminals, wide monitors (auto-expanding to 10-segment bars + `149k/1M` token counts), and narrow split panes with exact CJK double-width cell alignment.
- **Real-Time Transcript Telemetry**: Millisecond tail-scanning of `transcript.jsonl` to display currently executing tools (`▸ Bash`), aggregated completed tool counts (`✓ Write ×20`), active subagents (`🤖 Image Generator`), session duration, and cache hit ratio.
- **Interactive TUI Configurator (`agy-hud config`)**: Arrow-key terminal UI with **live color HUD preview** at the top of the screen while toggling 18 settings across 5 color themes and 4 progress bar styles.
- **Native Antigravity Plugin & `/agy-hud` Skill**: Validated with `agy plugin validate --strict`. Ask `agy` in natural language to change themes, presets, or languages anytime.
- **Zero External Dependencies**: Pure Python 3.8+ standard library (`~25ms` render time) — no `npm`, `node`, or `pip` required.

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

> If `agy` is already running during installation, run `/statusline enable` inside `agy` (or restart `agy`) to activate immediately.

---

## Usage & Configuration

### 1. Interactive TUI Configurator (with Live Preview)
```bash
agy-hud config
```
Use `↑/↓` to select, `←/→/Space/Enter` to cycle values, `s/q` to save & quit, and `r` to reset defaults.

### 2. CLI Shortcuts
```bash
# Preview all 4 presets in your terminal
agy-hud preview --all

# Switch preset: essential (default) | full | compact | minimal
agy-hud preset full

# Switch color theme (8 built-in): default | catppuccin | tokyo-night | dracula | rose-pine | nord | gruvbox | solarized
agy-hud set theme dracula
agy-hud themes

# Switch progress bar style (6 built-in): smooth (█▋░) | block (█░) | dot (●○) | line (━─) | shaded (▓░) | braille (⣿⣄⣀)
agy-hud set barStyle smooth
agy-hud bars

# Run health diagnostics & render speed benchmark
agy-hud doctor

# Export / Import personal config across computers
agy-hud export my-hud.json
agy-hud import my-hud.json

# Switch HUD label language: en | zh | ja | ko | es
agy-hud set language en

# Switch quota display mode: remaining (battery style) | used (consumption style)
agy-hud set quota.mode remaining

# Pull latest updates on any machine
agy-hud update
```

### 3. Configure Directly Inside `agy`
Because AGY-Hud installs the global `/agy-hud` skill, you can tell `agy` directly:
- *"Use `/agy-hud` to switch to the catppuccin theme with dot progress bars"*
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
  "barStyle": "block",
  "barWidth": "auto",
  "pathLevels": 2,
  "quota": {
    "mode": "remaining",
    "windows": "both",
    "showReset": true,
    "showPaceWarning": true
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
    "showQuota": true,
    "quotaBarEnabled": true,
    "showTools": "working",
    "showAgents": true,
    "showTasks": true,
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
