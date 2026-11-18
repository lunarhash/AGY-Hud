---
name: agy-hud
description: >-
  Configure, customize, preview, diagnose, update, or troubleshoot AGY-Hud
  (the claude-hud style real-time statusline HUD for Antigravity CLI `agy`).
  Activate this skill when the user mentions AGY-Hud, `/agy-hud`, statusline
  themes, presets, progress bar styles, quota display modes, or status bar customization.
---

# AGY-Hud Skill (v1.1)

AGY-Hud renders a real-time multi-line (or compact single-line) heads-up display
beneath the `agy` CLI prompt, showing model & effort, plan tier, mode, workspace
path & Git status, context window meter (with `/compact` alerts), `5h` + `7d`
(weekly) quota meters with pace ticks & reset timers, and live tool/subagent activity.

## CLI Commands

Use `~/.local/bin/agy-hud` (or `agy-hud` if on `PATH`):

- **Run diagnostics & render latency benchmark**:
  `~/.local/bin/agy-hud doctor`
- **Preview current config, all presets, themes, or bar styles**:
  `~/.local/bin/agy-hud preview` / `--all` / `themes` / `bars`
- **Switch preset** (`essential` | `full` | `compact` | `minimal`):
  `~/.local/bin/agy-hud preset full`
- **Update individual settings**:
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
