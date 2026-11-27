# AGY Worker Delegation Rules (Global Default + Per-Session Override)

Use the `agy-worker` CLI (`~/.local/bin/agy-worker`, alias `devin-worker`) to offload high-volume mechanical coding tasks to local worker CLIs while keeping architecture, frontend UI/UX, and core business logic in the main Antigravity agent.

## Session & Global Scope Control

- **Global default**: Active across all sessions unless disabled in `~/.gemini/config/agy-worker.json` (`"enabled": false`) or disabled via `agy plugin disable agy-worker`.
- **Per-session override (highest priority, never mutates global config)**:
  - If the user says in the current conversation **"全权做" / "这个会话你全做" / "关闭 worker" / "不用外部模型" / `/agy-worker off`**, immediately disable worker delegation **for the rest of this conversation only** and execute 100% of work directly.
  - If the user re-enables it in the same conversation (`"开启 worker"` / `/agy-worker on`), resume delegating.
  - If the user specifies a model or backend for a task or the current session (e.g., `swe-2-1-xhigh`, `swe-2-1-max`, `codex`, `claude`, or a specific paid Devin model), honor that choice immediately.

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

## Invocation Protocol

Always use `agy-worker` (never raw `devin`/`codex`/`claude`) so AGY-Hud displays live status, clickable terminal live-watch (`[围观]`), and free-model guardrails work automatically:

```bash
# Default: Devin free swe-2-1-max (bypass startup enabled by default)
agy-worker --task "批量生成 CRUD 接口" --cwd "<repo>" --prompt-file /tmp/worker-spec.md

# Faster / lighter free Devin tiers if requested
agy-worker --task "批量修类型报错" --model swe-2-1-xhigh --cwd "<repo>" --prompt-file /tmp/worker-spec.md
agy-worker --task "简单脚本任务" --model swe-2-1-high --cwd "<repo>" --prompt-file /tmp/worker-spec.md

# Local Codex CLI or Claude Code CLI
agy-worker --task "Codex 后端实现" --backend codex --cwd "<repo>" --prompt-file /tmp/worker-spec.md
agy-worker --task "Claude 代码重构" --backend claude --cwd "<repo>" --prompt-file /tmp/worker-spec.md

# Pop open a live terminal window immediately to watch
agy-worker --watch --task "补全单测" --cwd "<repo>" --prompt-file /tmp/worker-spec.md
```

- **Cost guard**: Never pass `--allow-paid` (or `-lightning` / paid Devin models) unless the user explicitly asks for that paid model.
- **Spec quality**: Include target file paths, the reference file to imitate, strict constraints (no `any`, reuse existing helpers), and the verification command.
- **Always review `git diff`** after worker tasks finish before reporting done.
