"""CLI entrypoint and subcommands for `agy-worker`."""

from __future__ import annotations

import argparse
import json
import os
import signal
import sys
import time
from typing import Any, Dict, List, Optional

from .config import (
    CONFIG_PATH,
    DEFAULT_USER_CONFIG,
    DEVIN_SESSIONS_DB,
    LOG_DIR,
    REPLAYS_DIR,
    SESSION_MODES_DIR,
    STATS_DIR,
    atomic_write_json,
    fmt_elapsed,
    fmt_tokens,
    kill_process_group,
    list_worker_files,
    load_session_mode,
    load_user_config,
    open_in_browser,
    pid_alive,
    prune_artifacts,
    resolve_bin,
    save_session_mode,
    save_user_config,
)
from .git_ops import (
    get_git_toplevel,
    list_managed_worktrees,
    remove_isolated_worktree,
    undo_snapshot,
)
from .monitor import (
    cmd_hub,
    list_replay_metas,
    list_running_peers,
    open_watch_terminal,
)
from .runner import dispatch_worker


def cmd_session(raw_args: List[str]) -> int:
    parser = argparse.ArgumentParser(prog="agy-worker session")
    parser.add_argument("action", nargs="?", default="show", choices=["show", "set", "reset", "nudge"])
    parser.add_argument("mode", nargs="?", help="For 'set': auto|solo|heavy. For 'nudge': on|off")
    parser.add_argument("--backend", "-b", default="", choices=["", "devin", "codex", "claude"])
    parser.add_argument("--model", "-m", default="")
    parser.add_argument("--no-nudge", action="store_true", help="Disable per-session PreInvocation auto-nudge")
    parser.add_argument("--nudge", action="store_true", help="Enable per-session PreInvocation auto-nudge")
    parser.add_argument("--session", "-s", default=os.environ.get("ANTIGRAVITY_CONVERSATION_ID", "").strip())
    args = parser.parse_args(raw_args)

    conv_id = args.session.strip()
    if not conv_id:
        print("Error: no conversation ID found (pass --session <id> or run inside an Antigravity session).", file=sys.stderr)
        return 2

    if args.action == "show":
        sm = load_session_mode(conv_id)
        print(json.dumps({"conversation_id": conv_id, **sm}, indent=2, ensure_ascii=False))
        return 0

    if args.action == "reset":
        p = os.path.join(SESSION_MODES_DIR, f"{conv_id}.json")
        if os.path.isfile(p):
            os.remove(p)
        print(f"Reset session {conv_id[:8]} to default (auto, auto_nudge=true).")
        return 0

    if args.action == "nudge":
        val = (args.mode or "").strip().lower()
        if val not in ("on", "off", "true", "false", "1", "0"):
            parser.error("Usage: agy-worker session nudge <on|off>")
        enabled = val in ("on", "true", "1")
        cur = load_session_mode(conv_id)
        save_session_mode(
            conv_id,
            str(cur.get("mode") or "auto"),
            backend=str(cur.get("backend") or ""),
            model=str(cur.get("model") or ""),
            auto_nudge=enabled,
        )
        print(f"Updated session {conv_id[:8]} auto_nudge -> {'on' if enabled else 'off'} (mode={cur.get('mode', 'auto')})")
        return 0

    if args.mode not in ("auto", "solo", "heavy"):
        parser.error("Provide mode: auto | solo | heavy")
    nudge_opt: Optional[bool] = False if args.no_nudge else (True if args.nudge else None)
    save_session_mode(conv_id, args.mode, backend=args.backend, model=args.model, auto_nudge=nudge_opt)
    pin = f" (backend={args.backend or 'default'}, model={args.model or 'default'})" if (args.backend or args.model) else ""
    nudge_note = " [auto-nudge=off]" if nudge_opt is False else (" [auto-nudge=on]" if nudge_opt is True else "")
    print(f"Updated session {conv_id[:8]} mode -> {args.mode}{pin}{nudge_note}")
    return 0


def cmd_status() -> int:
    files = list_worker_files()
    now = time.time()
    entries = []
    for p in files:
        try:
            with open(p, "r", encoding="utf-8") as fh:
                d = json.load(fh)
        except Exception:
            continue
        status = d.get("status", "running")
        pid = int(d.get("pid") or 0)
        pgid = int(d.get("pgid") or d.get("child_pid") or 0)
        if status == "running" and not pid_alive(pid):
            status = "stale"
        started = float(d.get("started_at") or now)
        finished = d.get("finished_at")
        dur = (float(finished) - started) if finished else (now - started)
        idle = int(d.get("idle_seconds") or 0)
        act = d.get("current_action") or ""
        entries.append(
            (
                d.get("id", os.path.basename(p)),
                status,
                d.get("backend", "devin"),
                d.get("model", "?"),
                d.get("task", "?"),
                fmt_elapsed(dur),
                f"idle {fmt_elapsed(idle)}" if status == "running" else "",
                act,
                pgid,
                d.get("watch_url") or d.get("watch_cmd") or d.get("log_file", ""),
            )
        )
    if not entries:
        print("No workers active.")
        return 0
    for jid, st, be, mdl, task, dur, idle_s, act, pgid, watch in entries:
        extra = f" | {act}" if act else ""
        idle_part = f" | {idle_s}" if idle_s else ""
        print(f"[{st}] {jid} (pgid={pgid}) | {be}:{mdl} | {task} ({dur}{idle_part}){extra} | {watch}")
    return 0


def cmd_kill(target: str) -> int:
    if not target:
        print("Usage: agy-worker kill <job_id | all>", file=sys.stderr)
        return 2
    killed = 0
    for p in list_worker_files():
        try:
            with open(p, "r", encoding="utf-8") as fh:
                d = json.load(fh)
        except Exception:
            continue
        jid = str(d.get("id") or "")
        if target != "all" and jid != target and not jid.startswith(target):
            continue
        pid = int(d.get("pid") or 0)
        pgid = int(d.get("pgid") or d.get("child_pid") or 0)
        if pgid > 1:
            kill_process_group(pgid, grace_sec=2.0)
        if pid > 1 and pid_alive(pid):
            try:
                os.kill(pid, signal.SIGTERM)
            except OSError:
                pass
        d["status"] = "killed"
        d["kill_reason"] = "killed via CLI"
        d["finished_at"] = time.time()
        d["watch_url"] = ""
        try:
            atomic_write_json(p, d)
        except Exception:
            pass
        killed += 1
        print(f"Killed worker {jid} (pgid={pgid}, pid={pid}).")
    if killed == 0:
        print(f"No matching worker found for '{target}'.")
    return 0


def cmd_stats(raw_args: List[str]) -> int:
    show_all = "--all" in raw_args
    conv_id = os.environ.get("ANTIGRAVITY_CONVERSATION_ID", "").strip()
    if not os.path.isdir(STATS_DIR):
        print("No worker savings recorded yet.")
        return 0
    if not show_all and conv_id:
        p = os.path.join(STATS_DIR, f"{conv_id}.json")
        if not os.path.isfile(p):
            print(f"No worker jobs recorded in current session ({conv_id[:8]}).")
            return 0
        with open(p, "r", encoding="utf-8") as fh:
            d = json.load(fh)
        print(
            f"Session {conv_id[:8]}: {d.get('jobs', 0)} job(s) | "
            f"saved {fmt_tokens(d.get('saved_tokens', 0))} tokens ({d.get('saved_turns', 0)} turns)"
        )
        for bk, tok in (d.get("backends") or {}).items():
            print(f"  - {bk}: {fmt_tokens(tok)}")
        return 0

    total_jobs = 0
    total_tok = 0
    total_turns = 0
    by_backend: Dict[str, int] = {}
    for name in sorted(os.listdir(STATS_DIR)):
        if not name.endswith(".json"):
            continue
        try:
            with open(os.path.join(STATS_DIR, name), "r", encoding="utf-8") as fh:
                d = json.load(fh)
            total_jobs += int(d.get("jobs") or 0)
            total_tok += int(d.get("saved_tokens") or 0)
            total_turns += int(d.get("saved_turns") or 0)
            for bk, tok in (d.get("backends") or {}).items():
                by_backend[bk] = by_backend.get(bk, 0) + int(tok or 0)
        except Exception:
            continue
    print(f"All sessions: {total_jobs} job(s) | saved {fmt_tokens(total_tok)} tokens ({total_turns} turns)")
    for bk, tok in sorted(by_backend.items(), key=lambda kv: -kv[1]):
        print(f"  - {bk}: {fmt_tokens(tok)}")
    return 0


def cmd_clean(raw_args: List[str], cfg: Dict[str, Any]) -> int:
    removed_states = 0
    for p in list_worker_files():
        try:
            with open(p, "r", encoding="utf-8") as fh:
                d = json.load(fh)
            if d.get("status") == "running" and pid_alive(int(d.get("pid") or 0)):
                continue
        except Exception:
            pass
        try:
            os.remove(p)
            removed_states += 1
        except OSError:
            pass

    pruned = prune_artifacts(cfg)
    if "--all" in raw_args:
        # Also aggressively prune replays/snapshots older than 1 day if requested
        aggr = dict(cfg)
        aggr["retentionDays"] = 1
        extra = prune_artifacts(aggr)
        for k in pruned:
            pruned[k] += extra[k]

    hud_pruned = 0
    try:
        from agy_hud.config import prune_hud_cache

        hres = prune_hud_cache(retention_days=(1 if "--all" in raw_args else int(cfg.get("retentionDays", 14) or 14)))
        hud_pruned = sum(hres.values())
    except Exception:
        pass

    print(
        f"Cleaned {removed_states} stale worker state file(s); "
        f"pruned {pruned['replays']} replay(s), {pruned['snapshots']} snapshot(s), "
        f"{pruned['logs']} log(s), {hud_pruned} HUD cache(s)."
    )
    return 0


def cmd_watch(target: Optional[str], cfg: Dict[str, Any]) -> int:
    watch_path = os.path.join(LOG_DIR, "watch-latest.command")
    if target:
        cand = os.path.join(LOG_DIR, f"watch-{target}.command")
        if os.path.isfile(cand):
            watch_path = cand
        elif os.path.isfile(target):
            watch_path = target
    if not os.path.isfile(watch_path):
        print("No recent worker watch session found yet.", file=sys.stderr)
        return 1
    ok = open_watch_terminal(watch_path, str(cfg.get("terminal") or "auto"))
    if ok:
        print(f"Opened watch terminal: {watch_path}")
        return 0
    return 1


def cmd_config(args: List[str], cfg: Dict[str, Any]) -> int:
    if not args or args[0] == "show":
        print(json.dumps(cfg, indent=2, ensure_ascii=False))
        return 0
    if args[0] == "set" and len(args) >= 3:
        key, raw_val = args[1], args[2]
        if key not in DEFAULT_USER_CONFIG:
            print(f"Unknown key '{key}'. Allowed: {', '.join(DEFAULT_USER_CONFIG.keys())}", file=sys.stderr)
            return 2
        default_v = DEFAULT_USER_CONFIG[key]
        val: Any = raw_val
        if isinstance(default_v, bool):
            val = raw_val.lower() in ("1", "true", "yes", "on")
        elif isinstance(default_v, int):
            val = int(raw_val)
        elif isinstance(default_v, list):
            val = [] if raw_val.strip().lower() in ("", "none", "[]") else [x.strip() for x in raw_val.split(",") if x.strip()]
        cfg[key] = val
        save_user_config(cfg)
        print(f"Updated {key} = {val!r} in {CONFIG_PATH}")
        return 0
    print("Usage: agy-worker config [show | set <key> <value>]", file=sys.stderr)
    return 2


def cmd_undo(raw_args: List[str]) -> int:
    parser = argparse.ArgumentParser(prog="agy-worker undo")
    parser.add_argument("target", nargs="?", default="latest", help="Job ID or 'latest' (default: latest)")
    parser.add_argument("--dry-run", action="store_true", help="Preview files without modifying disk")
    args = parser.parse_args(raw_args)
    return undo_snapshot(target=args.target, dry_run=args.dry_run)


def cmd_worktree(raw_args: List[str]) -> int:
    action = raw_args[0] if raw_args else "list"
    wts = list_managed_worktrees()
    if action == "list":
        if not wts:
            print("No active/kept managed worktrees.")
            return 0
        for item in wts:
            print(f"  - {item['name']}  ({item['path']})")
        return 0
    if action == "prune":
        removed = 0
        for item in wts:
            repo_root = get_git_toplevel(item["path"]) or os.getcwd()
            if remove_isolated_worktree(repo_root, item["path"]):
                removed += 1
        print(f"Pruned {removed} managed worktree(s).")
        return 0
    print("Usage: agy-worker worktree [list | prune]", file=sys.stderr)
    return 2


def cmd_doctor(cfg: Dict[str, Any]) -> int:
    print("\033[1;36mAGY-Worker Backend & Health Diagnostics\033[0m\n")
    ok_m = "\033[32m✓\033[0m"
    warn_m = "\033[33m!\033[0m"
    err_m = "\033[31m✗\033[0m"

    devin_bin = resolve_bin("devin", "~/.local/bin/devin")
    devin_creds = os.path.expanduser("~/.local/share/devin/credentials.toml")
    if devin_bin:
        auth_note = "authenticated" if os.path.isfile(devin_creds) else "not logged in (run 'devin auth login')"
        db_note = "sessions.db ok" if os.path.isfile(DEVIN_SESSIONS_DB) else "no sessions.db yet"
        mark = ok_m if os.path.isfile(devin_creds) else warn_m
        print(f"  {mark} devin  : {devin_bin} ({auth_note}, {db_note})")
    else:
        print(f"  {err_m} devin  : not found (default backend for free SWE-2.1)")

    codex_bin = resolve_bin("codex", "/opt/homebrew/bin/codex")
    print(f"  {ok_m if codex_bin else warn_m} codex  : {codex_bin or 'not installed (optional)'} (JSONL stream ready)")

    claude_bin = resolve_bin("claude", "~/.local/bin/claude")
    print(f"  {ok_m if claude_bin else warn_m} claude : {claude_bin or 'not installed (optional)'} (stream-json ready)")

    peers = list_running_peers()
    replays = list_replay_metas(100)
    wts = list_managed_worktrees()
    replay_bytes = sum(os.path.getsize(str(m.get("html_path") or "")) for m in replays if os.path.isfile(str(m.get("html_path") or "")))
    print(f"  {ok_m} Active workers : {len(peers)} running")
    print(f"  {ok_m} Offline replays: {len(replays)} saved ({replay_bytes / 1024:.0f} KB, retention={cfg.get('retentionDays', 14)}d / max {cfg.get('maxReplays', 50)})")
    print(f"  {ok_m} Worktrees      : {len(wts)} kept")
    print(
        f"  {ok_m} Defaults       : backend={cfg.get('defaultBackend')} model={cfg.get('defaultModel')} "
        f"fallback={cfg.get('fallbackModels')} idle={cfg.get('idleTimeout')}s max={cfg.get('maxTimeout')}s"
    )
    return 0


def cmd_open(raw_args: List[str]) -> int:
    target = (raw_args[0].strip() if raw_args else "latest") or "latest"
    if target != "latest":
        for peer in list_running_peers():
            if peer["id"] == target or peer["id"].startswith(target):
                if peer.get("watch_url"):
                    open_in_browser(peer["watch_url"])
                    print(f"Opened live worker {peer['id']}: {peer['watch_url']}")
                    return 0

    if not os.path.isdir(REPLAYS_DIR):
        print("No saved worker replays yet.", file=sys.stderr)
        return 1

    html_path = os.path.join(REPLAYS_DIR, "latest.html") if target == "latest" else os.path.join(REPLAYS_DIR, f"{target}.html")
    if not os.path.isfile(html_path):
        for m in list_replay_metas(50):
            if str(m.get("id") or "").startswith(target):
                html_path = str(m["html_path"])
                break
    if not os.path.isfile(html_path):
        print(f"Replay not found for '{target}'. Run 'agy-worker history' to list available replays.", file=sys.stderr)
        return 1
    open_in_browser(os.path.realpath(html_path))
    print(f"Opened offline replay: {os.path.realpath(html_path)}")
    return 0


def cmd_history(raw_args: List[str]) -> int:
    limit = 15
    if raw_args and raw_args[0].isdigit():
        limit = max(1, min(50, int(raw_args[0])))
    metas = list_replay_metas(limit)
    if not metas:
        print("No saved worker replays yet.")
        return 0
    for m in metas:
        tok = f" · -{fmt_tokens(m['tokens_saved'])}" if m.get("tokens_saved", 0) > 0 else ""
        ver = f" · verify:{m['verify_status']}" if m.get("verify_status") else ""
        print(
            f"[{m.get('status', '?')}] {m.get('id')} | {m.get('backend')}:{m.get('model')} "
            f"| {m.get('task')} ({m.get('elapsed')}{tok}{ver}) -> agy-worker open {m.get('id')}"
        )
    return 0


def main(argv: Optional[List[str]] = None) -> int:
    raw_argv = list(sys.argv[1:] if argv is None else argv)
    cfg = load_user_config()

    if raw_argv:
        sub = raw_argv[0]
        if sub == "watch":
            return cmd_watch(raw_argv[1] if len(raw_argv) > 1 else None, cfg)
        if sub in ("status", "ps"):
            return cmd_status()
        if sub == "clean":
            return cmd_clean(raw_argv[1:], cfg)
        if sub == "kill":
            return cmd_kill(raw_argv[1] if len(raw_argv) > 1 else "")
        if sub == "undo":
            return cmd_undo(raw_argv[1:])
        if sub == "open":
            return cmd_open(raw_argv[1:])
        if sub == "history":
            return cmd_history(raw_argv[1:])
        if sub in ("hub", "dashboard"):
            return cmd_hub(raw_argv[1:])
        if sub == "stats":
            return cmd_stats(raw_argv[1:])
        if sub == "doctor":
            return cmd_doctor(cfg)
        if sub == "session":
            return cmd_session(raw_argv[1:])
        if sub == "config":
            return cmd_config(raw_argv[1:], cfg)
        if sub == "worktree":
            return cmd_worktree(raw_argv[1:])

    parser = argparse.ArgumentParser(
        prog="agy-worker",
        description="Dispatch tasks to local Devin / Codex / Claude CLI with live stream/probe, verify loop, path guardrails, worktree isolation, and AGY-Hud telemetry.",
    )
    parser.add_argument("--task", "-t", help="Short label shown in AGY-Hud")
    parser.add_argument("--prompt", "-p", help="Inline prompt text")
    parser.add_argument("--prompt-file", "-f", help="Path to a prompt/spec file")
    parser.add_argument("--backend", "-b", choices=["devin", "codex", "claude"], help="Worker CLI backend")
    parser.add_argument("--model", "-m", help="Model slug (default: swe-2-1-max)")
    parser.add_argument("--mode", choices=["auto", "accept-edits", "smart", "dangerous"], help="Permission mode")
    parser.add_argument("--cwd", default=os.getcwd(), help="Working directory")
    parser.add_argument("--verbosity", type=int, default=1, choices=[0, 1, 2, 3], help="Devin verbosity (default: 1)")
    parser.add_argument("--idle-timeout", type=int, help="Idle/hang timeout in seconds (0=disable)")
    parser.add_argument("--timeout", type=int, help="Hard max runtime in seconds (0=disable)")
    parser.add_argument("--fallback", help="Comma-separated fallback models/backends on timeout/crash (e.g. swe-2-1-xhigh,codex)")
    parser.add_argument("--no-fallback", action="store_true", help="Disable auto-fallback retry for this run")
    parser.add_argument("--verify", help="Post-worker verification shell command (e.g. 'go test ./...' or 'npm test')")
    parser.add_argument("--verify-retries", type=int, default=1, help="Auto self-heal retries if --verify fails (default: 1)")
    parser.add_argument("--verify-timeout", type=int, default=180, help="Timeout per --verify run in seconds (default: 180)")
    parser.add_argument("--allow-paths", help="Comma-separated allowed path globs (e.g. 'backend/**,tests/**')")
    parser.add_argument("--deny-paths", help="Comma-separated forbidden path globs (e.g. 'frontend/**,*.css,wrangler.toml')")
    parser.add_argument("--warn-only-paths", action="store_true", help="Warn instead of auto-reverting out-of-scope file changes")
    parser.add_argument("--worktree", action="store_true", help="Run inside an isolated temporary git worktree and apply clean diff back on success")
    parser.add_argument("--keep-worktree", action="store_true", help="Keep temporary worktree after completion")
    parser.add_argument("--no-notify", action="store_true", help="Disable macOS desktop notification for this run")
    parser.add_argument("--no-bypass", action="store_true", help="Disable bypass startup for this run")
    parser.add_argument("--sandbox", action="store_true", help="Enable Devin --sandbox for this run")
    parser.add_argument("--no-sandbox", action="store_true", help="Keep sandbox disabled")
    parser.add_argument("--allow-paid", action="store_true", help="Allow paid Devin models")
    parser.add_argument("--allow-frontend", action="store_true", help="Allow delegating frontend UI/styling/deploy tasks (blocked by default)")
    parser.add_argument("--force", action="store_true", help="Bypass per-session solo mode guard")
    parser.add_argument("--watch", action="store_true", help="Pop open live terminal window on start")
    parser.add_argument("--tail-lines", type=int, default=35, help="Max final output lines to stdout (default: 35)")
    parser.add_argument("--status", action="store_true", help="Show active/recent workers and exit")
    parser.add_argument("--clean", action="store_true", help="Clean stale worker state files and prune old artifacts")
    args = parser.parse_args(raw_argv)

    if args.status:
        return cmd_status()
    if args.clean:
        return cmd_clean([], cfg)

    if not args.prompt and not args.prompt_file:
        parser.error(
            "Provide --prompt/-p or --prompt-file/-f (or subcommand: ps | kill | hub | open | history | undo | worktree | doctor | session | stats | config | clean)"
        )
    if args.prompt and args.prompt_file:
        parser.error("Provide only one of --prompt/-p or --prompt-file/-f")

    return dispatch_worker(args, cfg)
