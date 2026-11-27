# AGY Worker Delegation Rules (Global Default + Persistent Per-Session Modes)

Use the `agy-worker` CLI (`~/.local/bin/agy-worker`, alias `devin-worker`) to offload high-volume mechanical coding tasks to local worker CLIs while keeping architecture, frontend UI/UX, and core business logic in the main Antigravity agent.

## Session & Global Scope Control

- **Global default**: Active across all sessions (`auto` mode) unless disabled in `~/.gemini/config/agy-worker.json` (`"enabled": false`) or via `agy plugin disable agy-hud`.
- **Per-session persistent modes (never mutates global config, survives `/compact`, shown live in AGY-Hud)**:
  - **"全权做" / "这个会话你全做" / "关闭 worker" / `/agy-worker off`**: Run `agy-worker session set solo` immediately so AGY-Hud shows `🔒 Solo` and `agy-worker` enforces a hard guard; do 100% of work directly for this session.
  - **"恢复默认" / "开启 worker" / `/agy-worker on`**: Run `agy-worker session set auto`.
  - **"重度省流" / "尽量丢给 worker"**: Run `agy-worker session set heavy` (AGY-Hud shows `🔥 W:heavy`) — offload everything except top-level architecture and bespoke frontend visual polish.
  - **"这个会话只用 codex / claude / swe-2-1-xhigh"**: Run `agy-worker session set auto --backend codex` (or `--model swe-2-1-xhigh`) so AGY-Hud shows `📌 W:...` and all subsequent worker calls in this session use that backend/model.

## Division of Labor

- **Main Agent owns**:
  - Architecture, data modeling, API/TypeScript/Zod contracts, and tricky core logic (auth, payments, state machines, concurrency).
  - All frontend UI/UX, styling, layout, visual design, animations, and interactive polish.
  - Writing **1 reference sample file** before delegating repetitive siblings so style remains uniform.
  - Small edits (<50 lines or 1–2 files) — do these directly instead of paying dispatch overhead.
  - Final `git diff` review and integration checks.
- **Delegate to `agy-worker` (default: Devin free `swe-2-1-max`, bypass mode)**:
  - Batch CRUD endpoints/services following an established schema + reference file.
  - Writing or expanding unit/integration test suites.
  - Large-scale mechanical refactors, codemods, i18n sweeps, data/migration scripts.
  - Bulk lint/typecheck error-fix loops across many files.

## Invocation & Anti-Hang Protocol

Always use `agy-worker` (never raw `devin`/`codex`/`claude`) so AGY-Hud displays live steps, intervention ratio & saved tokens (`⚡ W:46% (-82k)`), clickable live-watch dashboard, free-model guardrails, and the anti-hang process-group watchdog (`idleTimeout=180s`, `maxTimeout=900s`):

```bash
# Default: Devin free swe-2-1-max (bypass + live probe + watchdog)
agy-worker --task "批量生成 CRUD 接口" --cwd "<repo>" --prompt-file /tmp/worker-spec.md

# Faster / lighter free Devin tiers or local Codex / Claude CLIs
agy-worker --task "批量修类型报错" --model swe-2-1-xhigh --cwd "<repo>" --prompt-file /tmp/worker-spec.md
agy-worker --task "Codex 后端实现" --backend codex --cwd "<repo>" --prompt-file /tmp/worker-spec.md
agy-worker --task "Claude 代码重构" --backend claude --cwd "<repo>" --prompt-file /tmp/worker-spec.md

# Inspect running workers / kill hung worker / view session savings stats
agy-worker ps
agy-worker kill <job_id|all>
agy-worker stats
```

- **Cost guard**: Never pass `--allow-paid` (or `-lightning` / paid Devin models) unless the user explicitly asks for that paid model.
- **Timeout recovery**: If a worker exits with `TIMEOUT` (code 124), inspect its `last_action` / log and either retry with a tighter scope/different model or take over directly.
- **Always review `git diff`** after worker tasks finish before reporting done.
