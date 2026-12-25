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

# AGY Worker Skill (v1.9 — Disabled by Default · Opt-In)

> **Default State**: `agy-worker` is **disabled by default** on fresh installs (`enabled: false`, `autoNudge: false`, HUD worker badges `false`). Enable per-session (`agy-worker session set auto` / `"开启 worker"`) or globally (`agy-worker config set enabled true`) only when desired.

## Per-Session Mode Commands (Never Mutates Global Config)

- **Main agent full ownership (`🔒 Solo`)**: `agy-worker session set solo`
- **Default balanced delegation (`auto`)**: `agy-worker session set auto` (or `agy-worker session reset`)
- **Aggressive token saving (`🔥 W:heavy`)**: `agy-worker session set heavy`
- **Pin backend/model for this session (`📌 W:...`)**:
  `agy-worker session set auto --backend codex`
  `agy-worker session set auto --backend claude`
  `agy-worker session set auto --model swe-2-1-xhigh`
- **Toggle per-session auto-router nudge (takes effect immediately, 0 tokens when off)**:
  `agy-worker session nudge off` / `agy-worker session nudge on`
- **Inspect current session mode**: `agy-worker session show`

## Quality Gates, Isolation & Live Monitoring

- **Automated verification & self-heal loop**: `--verify "go test ./..." --verify-retries 1`
- **Filesystem path guardrails (auto-revert out-of-scope edits)**: `--allow-paths "backend/**,tests/**" --deny-paths "frontend/**,*.css"` (add `--warn-only-paths` to warn only)
- **Isolated parallel git worktree**: `--worktree` (auto-applies clean diff back on success; inspect via `agy-worker worktree list|prune`)
- **List active workers (with PGID, live action & idle time)**: `agy-worker ps`
- **Force-kill a hung worker (entire process group)**: `agy-worker kill <job_id | all>`
- **Pop open live watch terminal**: `agy-worker watch` (or click the `http://127.0.0.1:<port>` dashboard link in AGY-Hud)
- **Open offline chat replay anytime**: `agy-worker open [job_id|latest]` · list history: `agy-worker history`
- **Multi-worker unified Hub (switch parallel workers & replays in one tab)**: `agy-worker hub` (alias `dashboard`)
- **One-command rollback of last worker job**: `agy-worker undo [job_id|latest] [--dry-run]`
- **Cleanup & retention**: `agy-worker clean` (or `agy-worker clean --all`)
- **View session / global saved tokens**: `agy-worker stats` / `agy-worker stats --all`

## Global Defaults (`~/.gemini/config/agy-worker.json`)

```bash
agy-worker config show
agy-worker config set defaultModel swe-2-1-max
agy-worker config set fallbackModels swe-2-1-xhigh,swe-2-1-high
agy-worker config set defaultDenyPaths frontend/**,*.css
agy-worker config set notifyOnDone true
agy-worker config set idleTimeout 180      # seconds of zero activity before auto-kill
agy-worker config set maxTimeout 1800      # hard max runtime in seconds (30m)
agy-worker config set retentionDays 14     # auto-prune replays/snapshots/logs older than N days
agy-worker config set maxReplays 50
agy-worker config set autoWatchPopup false
```
