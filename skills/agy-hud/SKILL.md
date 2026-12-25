---
name: agy-hud
description: >-
  Configure, customize, preview, diagnose, update, or troubleshoot AGY-Hud
  (the claude-hud style real-time statusline HUD for Antigravity CLI `agy`).
  Activate this skill when the user mentions AGY-Hud, `/agy-hud`, statusline
  themes, presets, progress bar styles, quota display modes, or status bar customization.
---

# AGY-Hud Skill (v1.9)

AGY-Hud renders a real-time multi-line (or compact single-line) heads-up display
beneath the `agy` CLI prompt, showing Orchestrator dual-model topology & live
active phase (`[Orch · Carbon·high → ▸Neon·high]`), plan tier, mode, workspace
path & Git status (worktree/rebase-aware), two-stage context meter (200k amber
+ `/compact` alerts), `5h` + `7d` quota meters with burn-out ETA & pace ticks,
and live MCP tool, `/swarm`, and subagent activity.

## CLI Commands

Use `~/.local/bin/agy-hud` (or `agy-hud` if on `PATH`):

- **Run diagnostics & render latency benchmark**:
  `~/.local/bin/agy-hud doctor`
- **Zero-loss in-pane reload onto newly upgraded `agy` CLI** (after `Ctrl+D` in an old window):
  `~/.local/bin/agy-r` (or `agy-reload`; pass `-u` to force `agy update` first, `--dry-run` to inspect)
- **Clean expired transcript/git/session-mode cache files**:
  `~/.local/bin/agy-hud clean --days 14` (or `--all`)
- **Preview current config, all presets, themes, or bar styles**:
  `~/.local/bin/agy-hud preview` / `--all` / `themes` / `bars`
- **Switch preset** (`essential` | `full` | `compact` | `minimal`):
  `~/.local/bin/agy-hud preset full`
- **Update individual settings**:
  - Orchestrator display style (`both` | `active` | `mini`):
    `~/.local/bin/agy-hud set display.orchestratorStyle both`
  - Theme (`default` | `catppuccin` | `tokyo-night` | `dracula` | `rose-pine` | `nord` | `gruvbox` | `solarized`):
    `~/.local/bin/agy-hud set theme dracula`
  - Bar style (`smooth` | `block` | `dot` | `line` | `shaded` | `braille`):
    `~/.local/bin/agy-hud set barStyle smooth`
  - Separator style (`bar` | `dot` | `slash` | `chevron`):
    `~/.local/bin/agy-hud set separatorStyle bar`
  - Language (`en` | `zh` | `zh-tw` | `ja` | `ko` | `es` | `ru`):
    `~/.local/bin/agy-hud set language zh`
  - Quota mode (`remaining` | `used`) & windows (`both` | `5h` | `7d` | `all`):
    `~/.local/bin/agy-hud set quota.mode remaining`
  - Live tool stats (`working` | `true` | `false`):
    `~/.local/bin/agy-hud set display.showTools true`
- **Export / Import config across machines**:
  `~/.local/bin/agy-hud export my-hud.json` / `~/.local/bin/agy-hud import my-hud.json`

## Verification

After applying any change, run `~/.local/bin/agy-hud preview` to verify the
rendered output. Changes take effect automatically in the active `agy` session
on the next statusline tick (~300ms).
