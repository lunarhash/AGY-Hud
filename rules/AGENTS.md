# AGY Worker Delegation Rules (Global Default + Persistent Per-Session Modes)

Use the `agy-worker` CLI (`~/.local/bin/agy-worker`, alias `devin-worker`) to offload high-volume mechanical backend/test/script work to local worker CLIs while keeping **100% of frontend UI/UX, architecture, core logic, and deployments** in the main Antigravity agent.

## HARD PROHIBITIONS — NEVER DELEGATE TO `agy-worker`

Unless the user **explicitly** commands *"let Devin/Codex/Claude write this frontend"*, you MUST **NEVER** delegate any of the following to `agy-worker` (this applies in **ALL** modes, including `heavy`):

1. **NO Frontend UI / Visual / Styling / Layout Work**: Never delegate HTML/CSS/SCSS/Tailwind, Vue/React/Svelte UI components, landing pages, pricing sections, dashboards, visual redesigns, typography, responsive layout, animations, or interactive frontend UX — even if you wrote a detailed spec first. **Writing a spec and handing UI implementation to Devin is strictly forbidden.**
2. **NO Production Deployments / Releases / Live Verification**: Never delegate `deploy`, `wrangler deploy`, Docker/server rollouts, or browser visual screenshot QA to `agy-worker`.
3. **NO Small Edits or Core Architecture/Logic**: Never delegate edits under ~50 lines / 1–2 files, system architecture, data modeling, API/TS/Zod contracts, or tricky auth/payment/concurrency logic.

> **How to split mixed full-stack tasks**: If a task combines frontend UI + heavy boilerplate (e.g., a new page + 10 backend CRUD endpoints + i18n JSON dictionaries + unit tests), **you MUST write 100% of the frontend UI/CSS/components yourself**, and ONLY delegate the pure backend CRUD, pure translation JSON entries, or unit test suites to `agy-worker`.

## Session & Global Scope Control

- **Global default**: Active across all sessions (`auto` mode) unless disabled in `~/.gemini/config/agy-worker.json` (`"enabled": false`) or via `agy plugin disable agy-hud`.
- **Per-session persistent modes (never mutates global config, survives `/compact`, shown live in AGY-Hud)**:
  - **"全权做" / "这个会话你全做" / "关闭 worker" / `/agy-worker off`**: Run `agy-worker session set solo` immediately so AGY-Hud shows `🔒 Solo` and `agy-worker` enforces a hard guard; do 100% of work directly for this session.
  - **"恢复默认" / "开启 worker" / `/agy-worker on`**: Run `agy-worker session set auto`.
  - **"重度省流" / "尽量丢给 worker"**: Run `agy-worker session set heavy` (AGY-Hud shows `🔥 W:heavy`) — offload all non-UI backend, test, migration, and mechanical code (still **NEVER** frontend UI/styling).
  - **"这个会话只用 codex / claude / swe-2-1-xhigh"**: Run `agy-worker session set auto --backend codex` (or `--model swe-2-1-xhigh`) so AGY-Hud shows `📌 W:...` and all subsequent worker calls in this session use that backend/model.
  - **"这个会话关闭自动派单提醒" / "开启自动派单提醒"**: Run `agy-worker session nudge off` or `agy-worker session nudge on` (toggles the per-session `PreInvocation` auto-router hook immediately without mutating global config; `solo` mode also automatically silences it).

## AUTO-DISPATCH TRIGGER — WHEN YOU MUST DELEGATE (Default: Devin Free `swe-2-1-max`)

Unless the current session is in `🔒 Solo` mode, **DO NOT reflexively hand-write large batches of non-UI code via `apply_edits` / `write_file`**. Once you have written the data/API contract and (if helpful) **1 reference sample file**, you **MUST** proactively dispatch via `agy-worker` whenever a task or phase includes any of the following:

- **≥2 pure backend CRUD routes, handlers, services, adapters, or repositories** (or **≥150 lines** of non-UI mechanical backend code) following an established pattern/spec.
- **Unit / integration test suites** (creating or expanding `*_test.go`, `*.test.ts`, `test_*.py`, etc. — especially ≥2 test files or multi-turn test-fix loops).
- **Large mechanical refactors, codemods, pure i18n JSON dictionary fills, seed/migration scripts, or CLI helper scripts** (e.g. `scripts/*.py`, `scripts/*.ts`).
- **Bulk lint / typecheck / build error-fix loops** across multiple files.

> **Decision check before calling `apply_edits` / `write_file` on a multi-file phase**: Ask *"Are there ≥2 non-UI backend/test/script files (or ≥150 lines of boilerplate) here that follow a clear spec?"* If **YES** and not in `Solo` mode → write a crisp spec to `/tmp/worker-spec.md` and dispatch `agy-worker` (with `--allow-paths`/`--deny-paths` + `--verify`) **in parallel** while you author the frontend UI or next planning step!

## Invocation & Anti-Hang Protocol

Always use `agy-worker` (never raw `devin`/`codex`/`claude`) so AGY-Hud displays live steps, intervention ratio & saved tokens (`⚡ W:46% (-82k)`), clickable live-watch chat monitor, free-model & frontend guardrails, git snapshot rollback (`agy-worker undo`), and the anti-hang watchdog:

```bash
# Default: Devin free swe-2-1-max + automated verify self-heal + path guardrails
agy-worker --task "批量生成后端 CRUD 接口" --cwd "<repo>" --prompt-file /tmp/worker-spec.md \
  --allow-paths "backend/**,tests/**" --deny-paths "frontend/**,*.css,wrangler.toml" \
  --verify "go test ./..." --verify-retries 1

# Parallel conflict-free run inside an isolated temporary git worktree
agy-worker --task "补全单测套件" --cwd "<repo>" --worktree --verify "pytest -q" --prompt-file /tmp/worker-spec.md

# Faster / lighter free Devin tiers or local Codex / Claude CLIs (with live JSONL stream)
agy-worker --task "批量修 TS 类型报错" --model swe-2-1-xhigh --cwd "<repo>" --prompt-file /tmp/worker-spec.md
agy-worker --task "Codex 后端实现" --backend codex --cwd "<repo>" --prompt-file /tmp/worker-spec.md
agy-worker --task "Claude 单测补全" --backend claude --cwd "<repo>" --prompt-file /tmp/worker-spec.md

# Inspect, watch, rollback, worktrees, or kill workers
agy-worker ps
agy-worker kill <job_id|all>
agy-worker undo [job_id|latest]
agy-worker worktree list
agy-worker stats
```

- **Always use `--verify` & `--allow-paths`/`--deny-paths` on full-stack repos**: When delegating backend/test work inside a full-stack repo, pass `--deny-paths "frontend/**,*.css"` (or `--allow-paths`) so accidental out-of-scope edits are auto-reverted, and pass `--verify "<test/typecheck cmd>"` so the worker self-heals failures before returning.
- **Parallel jobs**: Pass `--worktree` when launching 2+ concurrent workers on the same git repo so they never collide.
- **Cost guard**: Never pass `--allow-paid` (or `-lightning` / paid Devin models) unless the user explicitly asks for that paid model.
- **Frontend guard**: Never pass `--allow-frontend` unless the user explicitly asked for a worker to write frontend UI/CSS.
- **Timeout recovery**: If a worker exits with `TIMEOUT` (code 124) or `VERIFY_FAILED` (code 5), inspect its `last_action` / offline replay (`agy-worker open`) and either retry with a tighter scope or take over directly.
- **Always review `git diff`** after worker tasks finish before reporting done.
