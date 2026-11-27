---
name: agy-worker
description: >-
  Control AGY Worker multi-backend delegation (Devin free SWE-2.1, local Codex,
  local Claude Code), set persistent per-session modes (solo/auto/heavy/pinned),
  inspect live worker steps & intervention ratio, kill hung processes, or pop
  open live watch terminals. Activate when the user mentions /agy-worker, worker
  mode, solo/全权做, switching to swe-2-1-max/xhigh/codex/claude, killing stuck
  workers, or checking token savings.
---

# AGY Worker Skill (v1.3)

## Per-Session Mode Commands (Never Mutates Global Config)

- **Main agent full ownership (`🔒 Solo`)**: `agy-worker session set solo`
- **Default balanced delegation (`auto`)**: `agy-worker session set auto` (or `agy-worker session reset`)
- **Aggressive token saving (`🔥 W:heavy`)**: `agy-worker session set heavy`
- **Pin backend/model for this session (`📌 W:...`)**:
  `agy-worker session set auto --backend codex`
  `agy-worker session set auto --backend claude`
  `agy-worker session set auto --model swe-2-1-xhigh`
- **Inspect current session mode**: `agy-worker session show`

## Live Monitoring, Anti-Hang & Stats

- **List active workers (with PGID, live action & idle time)**: `agy-worker ps`
- **Force-kill a hung worker (entire process group)**: `agy-worker kill <job_id | all>`
- **Pop open live watch terminal**: `agy-worker watch` (or click the `http://127.0.0.1:<port>` dashboard link in AGY-Hud)
- **Open offline chat replay anytime**: `agy-worker open [job_id|latest]` · list history: `agy-worker history`
- **Multi-worker unified Hub (switch parallel workers & replays in one tab)**: `agy-worker hub` (alias `dashboard`)
- **One-command rollback of last worker job**: `agy-worker undo [job_id|latest] [--dry-run]`
- **View session / global saved tokens**: `agy-worker stats` / `agy-worker stats --all`

## Global Defaults (`~/.gemini/config/agy-worker.json`)

```bash
agy-worker config show
agy-worker config set defaultModel swe-2-1-max
agy-worker config set fallbackModels swe-2-1-xhigh,swe-2-1-high
agy-worker config set notifyOnDone true
agy-worker config set idleTimeout 180      # seconds of zero activity before auto-kill
agy-worker config set maxTimeout 900       # hard max runtime in seconds
agy-worker config set autoWatchPopup false
```
