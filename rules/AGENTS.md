# AGY Worker Delegation Rules (Disabled by Default · Opt-In Only)

`agy-worker` (`~/.local/bin/agy-worker`, alias `devin-worker`) is an **optional** multi-backend CLI delegation tool bundled with AGY-Hud.

## DEFAULT STATE — DISABLED BY DEFAULT (OPT-IN ONLY)

- **Global default is OFF** (`~/.gemini/config/agy-worker.json` has `"enabled": false`, `"autoNudge": false`, and HUD worker badges default to `false` on fresh installs).
- **Do NOT call `agy-worker`**, write `/tmp/worker-spec.md`, or propose offloading tasks unless:
  1. The user **explicitly asks** to enable/use `agy-worker` (or Devin/Codex/Claude worker) in the conversation (e.g., `"开启 worker"`, `"/agy-worker on"`, `"重度省流"`, `"用 devin/codex/claude worker 跑"`), **OR**
  2. The user has explicitly enabled `"enabled": true` in `~/.gemini/config/agy-worker.json` or enabled it for the current session (`agy-worker session set auto|heavy`).

## HARD PROHIBITIONS — NEVER DELEGATE TO `agy-worker` (Even When Enabled)

Unless the user **explicitly** commands *"let Devin/Codex/Claude write this frontend"*, NEVER delegate any of the following to `agy-worker`:

1. **NO Frontend UI / Visual / Styling / Layout Work**: Never delegate HTML/CSS/SCSS/Tailwind, Vue/React/Svelte UI components, landing pages, dashboards, visual redesigns, typography, responsive layout, animations, or terminal HUD/ANSI layout.
2. **NO Production Deployments / Releases / Live Verification**: Never delegate `deploy`, `wrangler deploy`, Docker/server rollouts, or browser visual screenshot QA.
3. **NO Small Edits or Core Architecture/Logic**: Never delegate edits under ~50 lines / 1–2 files, system architecture, data modeling, API/TS/Zod contracts, or sensitive auth/payment/concurrency logic.

## Opt-In Controls & Invocation Protocol (When Explicitly Enabled)

- **Enable/disable per session** (zero-tool persisted by the `PreInvocation` hook or via CLI):
  - `"开启 worker"` / `"/agy-worker on"` → `agy-worker session set auto`
  - `"重度省流"` / `"尽量丢给 worker"` → `agy-worker session set heavy`
  - `"全权做"` / `"关闭 worker"` / `"/agy-worker off"` → `agy-worker session set solo`
  - Pin backend/model: `agy-worker session set auto --backend codex` (or `claude` / `--model swe-2-1-xhigh`)
- **Enable/disable globally**: `agy-worker config set enabled true` / `agy-worker config set enabled false` (and `agy-hud set display.showDevin true` to show HUD badges permanently).
- **Safe invocation when opted in**: Always use `agy-worker` with `--allow-paths` / `--deny-paths`, `--verify`, and `--worktree` for parallel jobs; never pass `--allow-paid` or `--allow-frontend` unless explicitly requested by the user; always review `git diff` after completion.

```bash
agy-worker --task "批量生成后端 CRUD 接口" --cwd "<repo>" --prompt-file /tmp/worker-spec.md \
  --allow-paths "backend/**,tests/**" --deny-paths "frontend/**,*.css,wrangler.toml" \
  --verify "go test ./..." --verify-retries 1
```
