---
name: agy-worker
description: >-
  Control AGY Worker multi-backend delegation (Devin free SWE-2.1, local Codex,
  local Claude Code), toggle per-session full-ownership mode, switch default
  models, pop open live watch terminals, or share/install the plugin on other
  machines. Activate when the user mentions /agy-worker, worker mode, devin
  delegation, switching to swe-2-1-max/xhigh/codex/claude, or watching live
  worker logs.
---

# AGY Worker Skill

## Quick Actions

- **Disable for current session only (main agent does 100% of work)**:
  Acknowledge and do NOT invoke `agy-worker` for the rest of this conversation. Do NOT modify `~/.gemini/config/agy-worker.json`.
- **Switch model/backend for current task or session**:
  - Free Devin tiers: `--model swe-2-1-low` | `swe-2-1-medium` | `swe-2-1-high` | `swe-2-1-xhigh` | `swe-2-1-max`
  - Local Codex CLI: `--backend codex` (optional `--model <codex-model>`)
  - Local Claude Code CLI: `--backend claude` (optional `--model <claude-model>`)
  - Paid Devin models (ONLY when user explicitly asks): `--model <slug> --allow-paid`
- **Pop open a terminal window to watch live worker output**:
  ```bash
  agy-worker watch
  ```
  (Users can also Cmd+Click the `[围观]` link directly in AGY-Hud.)
- **Change global defaults (persists across all sessions)**:
  ```bash
  agy-worker config show
  agy-worker config set defaultModel swe-2-1-max
  agy-worker config set defaultBackend devin
  agy-worker config set bypass true
  agy-worker config set autoWatchPopup false
  agy-worker config set enabled true
  ```
- **Check active/recent workers or clean stale files**:
  ```bash
  agy-worker status
  agy-worker clean
  ```
- **Share with colleagues or install on another Mac**:
  Copy or push `~/.gemini/config/plugins/agy-worker` to a Git repo and run `./install.sh` on the target machine.
