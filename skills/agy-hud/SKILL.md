---
name: agy-hud
description: >-
  Configure, customize, preview, update, or troubleshoot AGY-Hud (the claude-hud
  style real-time statusline HUD for Antigravity CLI `agy`). Activate this skill
  when the user mentions AGY-Hud, `/agy-hud`, statusline themes, presets, quota
  display modes, or status bar customization.
---

# AGY-Hud Skill

AGY-Hud renders a real-time multi-line (or compact single-line) heads-up display
beneath the `agy` CLI prompt, showing model & effort, plan tier, mode, workspace
path & Git status, context window meter, `5h` + `7d` (weekly) quota meters with
reset timers, and live tool/subagent activity.

## CLI Commands

Use `~/.local/bin/agy-hud` (or `agy-hud` if on `PATH`):

- **Preview current or all presets**:
  `~/.local/bin/agy-hud preview` or `~/.local/bin/agy-hud preview --all`
- **Switch preset** (`essential` | `full` | `compact` | `minimal`):
  `~/.local/bin/agy-hud preset full`
- **Update individual settings**:
  - Theme (`default` | `catppuccin` | `tokyo-night` | `nord` | `gruvbox`):
    `~/.local/bin/agy-hud set theme catppuccin`
  - Language (`en` | `zh`):
    `~/.local/bin/agy-hud set language zh`
  - Bar style (`block` | `dot` | `line` | `shaded`):
    `~/.local/bin/agy-hud set barStyle dot`
  - Quota mode (`remaining` | `used`):
    `~/.local/bin/agy-hud set quota.mode remaining`
  - Quota windows (`both` | `5h` | `7d` | `all`):
    `~/.local/bin/agy-hud set quota.windows both`
  - Live tool stats (`working` | `true` | `false`):
    `~/.local/bin/agy-hud set display.showTools true`
- **Inspect current config** (`~/.gemini/antigravity-cli/agy-hud/config.json`):
  `~/.local/bin/agy-hud get`
- **Reset to defaults**:
  `~/.local/bin/agy-hud reset`
- **Re-wire into `~/.gemini/antigravity-cli/settings.json` or update**:
  `~/.local/bin/agy-hud install` / `~/.local/bin/agy-hud update`

## Verification

After applying any change with `agy-hud preset` or `agy-hud set`, run
`~/.local/bin/agy-hud preview` to verify the rendered output. Changes take effect
automatically in the active `agy` session on the next statusline tick (~300ms).
