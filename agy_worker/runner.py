"""Core worker dispatch orchestration: live probes, watchdog, auto-fallback, path guard, verify loop, and worktree."""

from __future__ import annotations

import argparse
import os
import signal
import subprocess
import sys
import threading
import time
import uuid
from typing import Any, Dict, List, Optional, Tuple

from .backends import (
    StreamEventTracker,
    build_command,
    probe_devin_live,
    resolve_backend_and_model,
)
from .config import (
    ANSI_RE,
    DEVIN_FREE_MODELS,
    IS_WIN,
    LOG_DIR,
    STATE_DIR,
    atomic_write_json,
    estimate_fallback_tokens,
    fmt_elapsed,
    fmt_tokens,
    kill_process_group,
    load_session_mode,
    prune_artifacts,
    record_session_savings,
    send_macos_notification,
)
from .git_ops import (
    apply_worktree_changes,
    create_git_snapshot,
    create_isolated_worktree,
    git_changed_files,
    git_diff_stat,
    git_status_lines,
    remove_isolated_worktree,
)
from .guards import (
    check_frontend_guard,
    enforce_path_guard,
    parse_path_patterns,
)
from .monitor import (
    open_watch_terminal,
    save_offline_replay,
    start_watch_server,
    write_watch_launcher,
)


def run_verify_command(cmd_str: str, cwd: str, timeout_sec: int = 180) -> Tuple[bool, int, str]:
    """Execute a post-worker verification command and return (passed, exit_code, combined_output)."""
    try:
        res = subprocess.run(
            cmd_str,
            cwd=cwd,
            shell=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            timeout=max(5, timeout_sec),
        )
        out = ANSI_RE.sub("", res.stdout or "")
        return (res.returncode == 0), int(res.returncode), out
    except subprocess.TimeoutExpired as exc:
        raw = exc.stdout or ""
        if isinstance(raw, bytes):
            raw = raw.decode("utf-8", errors="replace")
        return False, 124, ANSI_RE.sub("", str(raw)) + f"\n[verify timeout after {timeout_sec}s]"
    except Exception as exc:
        return False, 1, f"[verify error] {exc}"


def _build_verify_fix_prompt(task_label: str, verify_cmd: str, exit_code: int, output: str) -> str:
    tail_lines = output.strip().splitlines()[-120:]
    tail_text = "\n".join(tail_lines)
    return (
        f"Your previous changes for task '{task_label}' failed automated verification.\n\n"
        f"Verification command: `{verify_cmd}`\n"
        f"Exit code: {exit_code}\n\n"
        f"Output (tail):\n```\n{tail_text}\n```\n\n"
        "Please fix ONLY the issues reported above without reverting unrelated valid work, "
        "and re-verify that the command passes."
    )


def dispatch_worker(args: argparse.Namespace, cfg: Dict[str, Any]) -> int:
    conv_id = os.environ.get("ANTIGRAVITY_CONVERSATION_ID", "").strip()
    session_mode = load_session_mode(conv_id)
    session_opt_in = bool(session_mode.get("updated_at")) and session_mode.get("mode") in ("auto", "heavy")
    if not bool(cfg.get("enabled", False)) and not session_opt_in and not args.force:
        print(
            "Error: agy-worker is disabled by default (opt-in).\n"
            "Enable for this session with 'agy-worker session set auto' (or globally with "
            "'agy-worker config set enabled true'), or pass --force.",
            file=sys.stderr,
        )
        return 3

    if session_mode.get("mode") == "solo" and not args.force:
        print(
            "Error: current session is in SOLO mode (main agent full ownership).\n"
            "Run 'agy-worker session set auto' to re-enable worker delegation, or pass --force.",
            file=sys.stderr,
        )
        return 3

    if not args.allow_frontend:
        guard_reason = check_frontend_guard(args.task or "", args.prompt, args.prompt_file)
        if guard_reason:
            print(
                f"Error: blocked dispatch ({guard_reason}).\n"
                "Per AGY-Worker rules, frontend UI/UX, styling, layout, and deployments MUST be authored directly by the main model.\n"
                "Split out only pure backend/test/i18n work, or pass --allow-frontend ONLY if the user explicitly requested it.",
                file=sys.stderr,
            )
            return 4

    try:
        backend, model = resolve_backend_and_model(args.backend, args.model, cfg, session_mode)
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    bypass = bool(cfg.get("bypass", True)) and not args.no_bypass
    sandbox = bool(args.sandbox) and not args.no_sandbox
    idle_timeout = int(args.idle_timeout) if args.idle_timeout is not None else int(cfg.get("idleTimeout", 180))
    max_timeout = int(args.timeout) if args.timeout is not None else int(cfg.get("maxTimeout", 1800))

    if backend == "devin" and cfg.get("freeOnlyOnDevin", True) and not args.allow_paid:
        if model.lower() not in DEVIN_FREE_MODELS:
            print(
                f"Error: Devin model '{model}' is not in the free SWE-2.1/SWE-2 whitelist.\n"
                f"Free models: swe-2-1-low, swe-2-1-medium, swe-2-1-high, swe-2-1-xhigh, swe-2-1-max.\n"
                f"Pass --allow-paid to use paid Devin models, or --backend codex / --backend claude.",
                file=sys.stderr,
            )
            return 2

    orig_cwd = os.path.abspath(args.cwd)
    if not os.path.isdir(orig_cwd):
        print(f"Error: cwd does not exist: {orig_cwd}", file=sys.stderr)
        return 2
    if args.prompt_file and not os.path.isfile(args.prompt_file):
        print(f"Error: prompt file does not exist: {args.prompt_file}", file=sys.stderr)
        return 2

    task_label = (args.task or "").strip()
    if not task_label:
        if args.prompt_file:
            task_label = os.path.basename(args.prompt_file)
        else:
            task_label = (args.prompt or f"{backend} task").strip().splitlines()[0][:36]

    os.makedirs(LOG_DIR, exist_ok=True)
    os.makedirs(STATE_DIR, exist_ok=True)
    job_id = f"{time.strftime('%H%M%S')}-{uuid.uuid4().hex[:6]}"

    # Optional P1 isolated git worktree
    work_cwd = orig_cwd
    wt_repo_root: Optional[str] = None
    wt_root: Optional[str] = None
    if getattr(args, "worktree", False):
        try:
            wt_repo_root, wt_root, work_cwd = create_isolated_worktree(job_id, orig_cwd)
        except RuntimeError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 2

    try:
        cmd, stdin_text = build_command(
            backend=backend,
            model=model,
            prompt_text=args.prompt,
            prompt_file=args.prompt_file,
            cwd=work_cwd,
            mode=args.mode,
            bypass=bypass,
            sandbox=sandbox,
            verbosity=args.verbosity,
        )
    except (FileNotFoundError, ValueError) as exc:
        if wt_repo_root and wt_root:
            remove_isolated_worktree(wt_repo_root, wt_root)
        print(f"Error: {exc}", file=sys.stderr)
        return 127

    allow_paths = parse_path_patterns(getattr(args, "allow_paths", None))
    deny_paths = parse_path_patterns(
        getattr(args, "deny_paths", None),
        extra=list(cfg.get("defaultDenyPaths") or []),
    )
    warn_only_paths = bool(getattr(args, "warn_only_paths", False))
    verify_cmd = (getattr(args, "verify", None) or "").strip()
    verify_retries = max(0, int(getattr(args, "verify_retries", 1) if verify_cmd else 0))
    verify_timeout = max(10, int(getattr(args, "verify_timeout", 180) or 180))

    state_path = os.path.join(STATE_DIR, f"{job_id}.json")
    log_path = os.path.join(LOG_DIR, f"{job_id}.log")
    watch_path = os.path.join(LOG_DIR, f"watch-{job_id}.command")
    latest_log_link = os.path.join(LOG_DIR, "latest.log")
    latest_watch_link = os.path.join(LOG_DIR, "watch-latest.command")

    write_watch_launcher(watch_path, log_path, backend, model, task_label, work_cwd)
    for link_path, target_path in ((latest_log_link, log_path), (latest_watch_link, watch_path)):
        try:
            if os.path.islink(link_path) or os.path.exists(link_path):
                os.remove(link_path)
            os.symlink(target_path, link_path)
        except OSError:
            pass

    before_files = git_changed_files(work_cwd)
    snap_info = create_git_snapshot(
        job_id,
        orig_cwd,
        task_label,
        backend,
        model,
        max_snapshots=int(cfg.get("maxSnapshots", 30) or 30),
    )
    started_at = time.time()
    orig_ppid = os.getppid()

    attempt_specs: List[Tuple[str, str]] = [(backend, model)]
    if not args.no_fallback:
        raw_fb = (
            [x.strip() for x in args.fallback.split(",") if x.strip()]
            if args.fallback
            else list(cfg.get("fallbackModels") or [])
        )
        for fb_item in raw_fb:
            try:
                fb_be, fb_mdl = resolve_backend_and_model(None, str(fb_item), cfg, {})
            except ValueError:
                continue
            if fb_be == "devin" and cfg.get("freeOnlyOnDevin", True) and not args.allow_paid:
                if fb_mdl.lower() not in DEVIN_FREE_MODELS:
                    continue
            if (fb_be, fb_mdl) not in attempt_specs:
                attempt_specs.append((fb_be, fb_mdl))

    state: Dict[str, Any] = {
        "id": job_id,
        "pid": os.getpid(),
        "child_pid": None,
        "pgid": None,
        "conversation_id": conv_id,
        "backend": backend,
        "model": model,
        "task": task_label,
        "cwd": orig_cwd,
        "work_cwd": work_cwd,
        "worktree": wt_root or "",
        "status": "running",
        "verify_status": "",
        "path_violations": 0,
        "kill_reason": "",
        "started_at": started_at,
        "finished_at": None,
        "exit_code": None,
        "idle_seconds": 0,
        "current_action": "",
        "live_tokens": 0,
        "log_file": log_path,
        "watch_cmd": watch_path,
        "watch_url": "",
        "changed_files": 0,
        "tokens_saved": 0,
    }

    initial_prompt_text = args.prompt or ""
    if not initial_prompt_text and args.prompt_file:
        try:
            with open(args.prompt_file, "r", encoding="utf-8", errors="replace") as pfh:
                initial_prompt_text = pfh.read(16000)
        except OSError:
            pass

    seed_messages: List[Dict[str, Any]] = []
    if initial_prompt_text.strip():
        seed_messages.append(
            {
                "id": "seed-user",
                "role": "user",
                "ts": time.strftime("%H:%M:%S", time.localtime(started_at)),
                "content": initial_prompt_text,
            }
        )

    live_ctx: Dict[str, Any] = {
        "messages": list(seed_messages),
        "steps": [],
        "files": [],
        "turns": 0,
        "devin_sid": None,
        "last_activity_ts": started_at,
        "kill_requested": False,
        "kill_reason": "",
    }
    log_lock = threading.Lock()
    child_holder: List[Optional[subprocess.Popen[str]]] = [None]
    stop_probe = threading.Event()

    def _request_kill(reason: str) -> None:
        if live_ctx["kill_requested"]:
            return
        live_ctx["kill_requested"] = True
        live_ctx["kill_reason"] = reason
        state["kill_reason"] = reason
        ch = child_holder[0]
        if ch and ch.poll() is None:
            kill_process_group(ch.pid, grace_sec=3.0)

    watch_server, watch_url = start_watch_server(
        watch_path=watch_path,
        log_path=log_path,
        backend=backend,
        model=model,
        task_label=task_label,
        terminal_pref=str(cfg.get("terminal") or "auto"),
        state_ref=state,
        live_ctx=live_ctx,
        kill_callback=_request_kill,
    )
    state["watch_url"] = watch_url
    atomic_write_json(state_path, state)

    if args.watch or cfg.get("autoWatchPopup", False):
        open_watch_terminal(watch_path, str(cfg.get("terminal") or "auto"))

    def _handle_sig(signum: int, _frame: Any) -> None:
        _request_kill(f"signal {signum}")
        state["status"] = "killed"
        state["finished_at"] = time.time()
        state["exit_code"] = 128 + signum
        state["watch_url"] = ""
        try:
            atomic_write_json(state_path, state)
        except Exception:
            pass
        sys.exit(128 + signum)

    signal.signal(signal.SIGTERM, _handle_sig)
    signal.signal(signal.SIGINT, _handle_sig)

    collected_lines: List[str] = []
    exit_code = 1
    active_backend, active_model = backend, model
    attempt_started_at = started_at
    stream_tracker: Optional[StreamEventTracker] = None
    extra_accumulated_tokens = 0
    extra_accumulated_turns = 0
    path_guard_report: Dict[str, Any] = {"violations": [], "reverted": [], "failed_revert": []}
    verify_passed: Optional[bool] = None
    verify_last_output = ""
    wt_apply_result: Optional[Dict[str, Any]] = None

    with open(log_path, "w", encoding="utf-8", buffering=1) as log_fh:
        log_fh.write(
            f"# agy-worker job={job_id} backend={backend} model={model} bypass={bypass} "
            f"idle_timeout={idle_timeout}s max_timeout={max_timeout}s cwd={work_cwd}\n"
        )
        log_fh.write(f"# task={task_label}\n")
        if wt_root:
            log_fh.write(f"# worktree={wt_root} (base={orig_cwd})\n")
        if allow_paths:
            log_fh.write(f"# allow_paths={','.join(allow_paths)}\n")
        if deny_paths:
            log_fh.write(f"# deny_paths={','.join(deny_paths)}\n")
        if verify_cmd:
            log_fh.write(f"# verify={verify_cmd} (retries={verify_retries})\n")
        if len(attempt_specs) > 1:
            fb_str = " -> ".join(f"{b}:{m}" for b, m in attempt_specs)
            log_fh.write(f"# fallback_chain={fb_str}\n")
        if snap_info:
            log_fh.write(f"# undo_cmd=agy-worker undo {job_id}\n")
        if watch_url:
            log_fh.write(f"# live_watch={watch_url}\n")
        log_fh.write("\n")

        def _append_log(line: str) -> None:
            with log_lock:
                try:
                    log_fh.write(line)
                except Exception:
                    pass

        def _execute_single_run(
            run_be: str,
            run_mdl: str,
            run_cmd: List[str],
            run_stdin: Optional[str],
            run_seed: List[Dict[str, Any]],
        ) -> Tuple[int, float, Optional[StreamEventTracker]]:
            run_start = time.time()
            stop_probe.clear()
            live_ctx["kill_requested"] = False
            live_ctx["kill_reason"] = ""
            live_ctx["devin_sid"] = None
            live_ctx["last_activity_ts"] = run_start
            state["backend"] = run_be
            state["model"] = run_mdl
            state["kill_reason"] = ""
            state["idle_seconds"] = 0
            state["current_action"] = ""

            tracker = StreamEventTracker(run_be, seed_messages=run_seed) if run_be in ("codex", "claude") else None

            def _probe_and_watchdog(be: str = run_be, mdl: str = run_mdl, att_start: float = run_start) -> None:
                seen_tc_ids: set[str] = set()
                seen_turns = 0
                tick_idx = 0
                while not stop_probe.wait(1.5):
                    now = time.time()
                    tick_idx += 1

                    if not IS_WIN and orig_ppid > 1 and os.getppid() == 1:
                        _append_log(f"[{time.strftime('%H:%M:%S')}] [watchdog] parent process exited — terminating worker group\n")
                        _request_kill("parent exited (orphan guard)")
                        return

                    if be == "devin":
                        probe = probe_devin_live(work_cwd, mdl, att_start, cached_sid=live_ctx.get("devin_sid"))
                        if probe:
                            live_ctx["devin_sid"] = probe["session_id"]
                            db_act = float(probe.get("last_activity_at") or 0.0)
                            if db_act > float(live_ctx["last_activity_ts"]):
                                live_ctx["last_activity_ts"] = db_act
                            for ev in probe.get("tool_events") or []:
                                if ev["id"] not in seen_tc_ids:
                                    seen_tc_ids.add(ev["id"])
                                    ts_str = time.strftime("%H:%M:%S")
                                    live_ctx["steps"].append({"ts": ts_str, "kind": ev["kind"], "title": ev["title"]})
                                    live_ctx["last_activity_ts"] = max(float(live_ctx["last_activity_ts"]), now)
                                    state["current_action"] = ev["title"][:44]
                                    _append_log(f"[{ts_str}] ▸ [{ev['kind']}] {ev['title']}\n")
                            turns = int(probe.get("turns") or 0)
                            tot_tok = int(probe.get("total_tokens") or 0)
                            state["live_tokens"] = extra_accumulated_tokens + tot_tok
                            live_ctx["turns"] = extra_accumulated_turns + turns
                            if probe.get("messages"):
                                live_ctx["messages"] = probe["messages"]
                            if turns > seen_turns:
                                seen_turns = turns
                                ts_str = time.strftime("%H:%M:%S")
                                live_ctx["steps"].append(
                                    {"ts": ts_str, "kind": "turn", "title": f"Turn {turns} completed ({fmt_tokens(tot_tok)} tok)"}
                                )
                                live_ctx["last_activity_ts"] = max(float(live_ctx["last_activity_ts"]), now)
                                _append_log(f"[{ts_str}] 💬 Turn {turns} ({fmt_tokens(tot_tok)} tok)\n")

                    if tick_idx % 3 == 0:
                        gfiles = git_status_lines(work_cwd)
                        if gfiles is not None:
                            live_ctx["files"] = gfiles

                    idle_sec = max(0.0, now - float(live_ctx["last_activity_ts"]))
                    elapsed = max(0.0, now - started_at)
                    state["idle_seconds"] = int(idle_sec)
                    try:
                        atomic_write_json(state_path, state)
                    except Exception:
                        pass

                    if idle_timeout > 0 and idle_sec >= idle_timeout:
                        msg = f"idle timeout ({int(idle_sec)}s without activity)"
                        _append_log(f"\n[{time.strftime('%H:%M:%S')}] [watchdog] {msg} — killing process group\n")
                        _request_kill(msg)
                        return

                    if max_timeout > 0 and elapsed >= max_timeout:
                        msg = f"max timeout ({int(elapsed)}s)"
                        _append_log(f"\n[{time.strftime('%H:%M:%S')}] [watchdog] {msg} — killing process group\n")
                        _request_kill(msg)
                        return

            probe_thread = threading.Thread(target=_probe_and_watchdog, daemon=True)
            rc = 1
            try:
                popen_kw: Dict[str, Any] = {
                    "cwd": work_cwd,
                    "stdin": subprocess.PIPE if run_stdin is not None else subprocess.DEVNULL,
                    "stdout": subprocess.PIPE,
                    "stderr": subprocess.STDOUT,
                    "text": True,
                    "bufsize": 1,
                }
                if IS_WIN:
                    popen_kw["creationflags"] = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
                else:
                    popen_kw["start_new_session"] = True
                child = subprocess.Popen(run_cmd, **popen_kw)
                child_holder[0] = child
                state["child_pid"] = child.pid
                state["pgid"] = child.pid
                atomic_write_json(state_path, state)
                probe_thread.start()

                if run_stdin is not None and child.stdin is not None:
                    child.stdin.write(run_stdin)
                    child.stdin.close()

                assert child.stdout is not None
                for raw_line in child.stdout:
                    clean = ANSI_RE.sub("", raw_line).rstrip("\r\n")
                    if tracker is not None:
                        step = tracker.feed_line(clean)
                        if clean.strip():
                            live_ctx["last_activity_ts"] = time.time()
                        if step:
                            ts_str = time.strftime("%H:%M:%S")
                            live_ctx["steps"].append({"ts": ts_str, "kind": step["kind"], "title": step["title"]})
                            state["current_action"] = step["title"][:44]
                            if step.get("text"):
                                collected_lines.append(step["text"])
                                _append_log(f"[{ts_str}] {step['text']}\n")
                            else:
                                _append_log(f"[{ts_str}] ▸ [{step['kind']}] {step['title']}\n")
                        state["live_tokens"] = extra_accumulated_tokens + tracker.total_tokens
                        live_ctx["turns"] = extra_accumulated_turns + tracker.turns
                        live_ctx["messages"] = tracker.messages()
                    else:
                        _append_log(raw_line)
                        if clean.strip():
                            live_ctx["last_activity_ts"] = time.time()
                            collected_lines.append(clean)
                rc = child.wait()
            except Exception as exc:
                rc = 1
                collected_lines.append(f"[agy-worker error] {exc}")
            finally:
                stop_probe.set()
                probe_thread.join(timeout=1.0)
                ch = child_holder[0]
                if ch and ch.poll() is None:
                    kill_process_group(ch.pid, grace_sec=2.0)

            return rc, run_start, tracker

        # Primary + auto-fallback execution loop
        for attempt_idx, (cur_be, cur_mdl) in enumerate(attempt_specs):
            active_backend, active_model = cur_be, cur_mdl
            cur_cmd, cur_stdin = cmd, stdin_text
            if attempt_idx > 0:
                ts_str = time.strftime("%H:%M:%S")
                fb_msg = f"Auto-fallback #{attempt_idx} -> {cur_be}:{cur_mdl}"
                live_ctx["steps"].append({"ts": ts_str, "kind": "fallback", "title": fb_msg})
                _append_log(f"\n[{ts_str}] ↻ [fallback] {fb_msg}\n")
                try:
                    cur_cmd, cur_stdin = build_command(
                        backend=cur_be,
                        model=cur_mdl,
                        prompt_text=args.prompt,
                        prompt_file=args.prompt_file,
                        cwd=work_cwd,
                        mode=args.mode,
                        bypass=bypass,
                        sandbox=sandbox,
                        verbosity=args.verbosity,
                    )
                except (FileNotFoundError, ValueError) as exc:
                    _append_log(f"[{ts_str}] [fallback skipped] {exc}\n")
                    continue

            exit_code, attempt_started_at, stream_tracker = _execute_single_run(
                cur_be, cur_mdl, cur_cmd, cur_stdin, list(seed_messages)
            )
            kr = str(live_ctx.get("kill_reason") or "")
            if exit_code == 0 and not live_ctx["kill_requested"]:
                break
            if any(tok in kr for tok in ("killed via", "signal", "orphan", "max timeout")):
                break

        # Helper to run path guard on newly modified files
        def _apply_path_guard() -> Dict[str, Any]:
            if not allow_paths and not deny_paths:
                return {"violations": [], "reverted": [], "failed_revert": []}
            cur_changed = git_changed_files(work_cwd) or set()
            scope_files = (cur_changed - before_files) if before_files is not None else cur_changed
            restore_ref = "HEAD" if wt_root else str((snap_info or {}).get("restore_ref") or "HEAD")
            pre_untracked = set() if wt_root else set((snap_info or {}).get("untracked_before") or [])
            rep = enforce_path_guard(
                work_cwd,
                scope_files,
                allow_paths,
                deny_paths,
                restore_ref=restore_ref,
                untracked_before=pre_untracked,
                auto_revert=not warn_only_paths,
            )
            if rep["violations"]:
                state["path_violations"] = len(rep["violations"])
                ts_str = time.strftime("%H:%M:%S")
                v_lines = [f"- `{v['path']}` ({v['reason']})" for v in rep["violations"]]
                action_note = (
                    f"已自动回滚 {len(rep['reverted'])} 个越界文件。"
                    if rep.get("auto_revert")
                    else "仅告警模式（--warn-only-paths），未自动回滚。"
                )
                msg_body = f"**路径护栏拦截到 {len(rep['violations'])} 个越界文件改动**\n\n" + "\n".join(v_lines) + f"\n\n{action_note}"
                live_ctx["messages"].append({"id": f"guard-{ts_str}", "role": "system", "ts": ts_str, "content": msg_body})
                _append_log(f"\n[{ts_str}] 🛡 [path-guard] {len(rep['violations'])} violation(s) ({action_note})\n")
                for v in rep["violations"]:
                    _append_log(f"    - {v['path']}: {v['reason']}\n")
            return rep

        if exit_code == 0 and not live_ctx["kill_requested"]:
            path_guard_report = _apply_path_guard()

        # P0: Automated post-worker `--verify` + optional self-heal retry loop
        if verify_cmd and exit_code == 0 and not live_ctx["kill_requested"]:
            for v_attempt in range(verify_retries + 1):
                ts_str = time.strftime("%H:%M:%S")
                state["verify_status"] = "running"
                state["current_action"] = f"verify: {verify_cmd[:34]}"
                atomic_write_json(state_path, state)
                _append_log(f"\n[{ts_str}] 🧪 [verify #{v_attempt + 1}] {verify_cmd}\n")

                ok, v_rc, v_out = run_verify_command(verify_cmd, work_cwd, timeout_sec=verify_timeout)
                verify_passed = ok
                verify_last_output = v_out
                ts_done = time.strftime("%H:%M:%S")
                preview = "\n".join(v_out.strip().splitlines()[-40:])
                if ok:
                    state["verify_status"] = "pass"
                    live_ctx["messages"].append(
                        {
                            "id": f"verify-ok-{v_attempt}",
                            "role": "system",
                            "ts": ts_done,
                            "content": f"**✅ 自动验收通过** (`{verify_cmd}`)\n\n```\n{preview or '(no output)'}\n```",
                        }
                    )
                    _append_log(f"[{ts_done}] ✅ [verify PASS]\n")
                    break

                state["verify_status"] = "fail"
                live_ctx["messages"].append(
                    {
                        "id": f"verify-fail-{v_attempt}",
                        "role": "system",
                        "ts": ts_done,
                        "content": f"**❌ 自动验收失败 (exit {v_rc})** (`{verify_cmd}`)\n\n```\n{preview or '(no output)'}\n```",
                    }
                )
                _append_log(f"[{ts_done}] ❌ [verify FAIL exit={v_rc}]\n{preview}\n")

                if v_attempt >= verify_retries:
                    break

                # Accumulate previous run's measured tokens before self-heal retry
                if active_backend == "devin":
                    prev_m = probe_devin_live(work_cwd, active_model, attempt_started_at, cached_sid=live_ctx.get("devin_sid"))
                    if prev_m and prev_m.get("total_tokens", 0) > 0:
                        extra_accumulated_tokens += int(prev_m["total_tokens"])
                        extra_accumulated_turns += int(prev_m.get("turns") or 1)
                elif stream_tracker is not None and stream_tracker.total_tokens > 0:
                    extra_accumulated_tokens += stream_tracker.total_tokens
                    extra_accumulated_turns += max(1, stream_tracker.turns)

                fix_prompt = _build_verify_fix_prompt(task_label, verify_cmd, v_rc, v_out)
                _append_log(f"\n[{ts_done}] 🔧 [self-heal #{v_attempt + 1}] feeding verify errors back to {active_backend}:{active_model}\n")
                try:
                    fix_cmd, fix_stdin = build_command(
                        backend=active_backend,
                        model=active_model,
                        prompt_text=fix_prompt,
                        prompt_file=None,
                        cwd=work_cwd,
                        mode=args.mode,
                        bypass=bypass,
                        sandbox=sandbox,
                        verbosity=args.verbosity,
                    )
                except (FileNotFoundError, ValueError) as exc:
                    _append_log(f"[{ts_done}] [self-heal skipped] {exc}\n")
                    break

                fix_rc, attempt_started_at, stream_tracker = _execute_single_run(
                    active_backend, active_model, fix_cmd, fix_stdin, list(live_ctx["messages"])
                )
                if fix_rc != 0 or live_ctx["kill_requested"]:
                    exit_code = fix_rc
                    break
                path_guard_report = _apply_path_guard()

    backend, model = active_backend, active_model
    finished_at = time.time()
    after_files = git_changed_files(work_cwd)
    changed_count = 0
    if after_files is not None:
        if before_files is not None:
            diff_files = after_files - before_files
            changed_count = len(diff_files) if diff_files else len(after_files)
        else:
            changed_count = len(after_files)

    prompt_bytes = 0
    if args.prompt:
        prompt_bytes = len(args.prompt.encode("utf-8", errors="ignore"))
    elif args.prompt_file:
        try:
            prompt_bytes = os.path.getsize(args.prompt_file)
        except OSError:
            pass

    usage: Dict[str, Any] = {"turns": 0, "input_tokens": 0, "output_tokens": 0, "total_tokens": 0, "exact": False}
    measured = (
        probe_devin_live(work_cwd, model, attempt_started_at, cached_sid=live_ctx.get("devin_sid"))
        if backend == "devin"
        else None
    )
    if measured and measured.get("total_tokens", 0) > 0:
        usage = dict(measured)
        usage["total_tokens"] = int(usage["total_tokens"]) + extra_accumulated_tokens
        usage["turns"] = int(usage.get("turns") or 1) + extra_accumulated_turns
        record_session_savings(conv_id, orig_cwd, backend, model, usage)
    elif stream_tracker is not None and (stream_tracker.total_tokens + extra_accumulated_tokens) > 0:
        usage = stream_tracker.usage_dict()
        usage["total_tokens"] = int(usage["total_tokens"]) + extra_accumulated_tokens
        usage["turns"] = int(usage.get("turns") or 1) + extra_accumulated_turns
        record_session_savings(conv_id, orig_cwd, backend, model, usage)
    elif exit_code == 0 and not live_ctx["kill_requested"]:
        usage = estimate_fallback_tokens(prompt_bytes, log_path, work_cwd)
        record_session_savings(conv_id, orig_cwd, backend, model, usage)

    kill_reason = str(live_ctx.get("kill_reason") or "")
    if kill_reason:
        final_status = "timeout" if "timeout" in kill_reason else "killed"
        if exit_code == 0:
            exit_code = 124 if final_status == "timeout" else 137
    elif verify_passed is False:
        final_status = "verify_failed"
        exit_code = 5
    else:
        final_status = "done" if exit_code == 0 else "failed"

    # P1: Apply worktree changes back to main workspace on success
    wt_kept_reason = ""
    if wt_repo_root and wt_root:
        if final_status == "done":
            wt_apply_result = apply_worktree_changes(wt_repo_root, wt_root)
            if wt_apply_result.get("applied"):
                if not getattr(args, "keep_worktree", False):
                    remove_isolated_worktree(wt_repo_root, wt_root)
                else:
                    wt_kept_reason = "kept via --keep-worktree"
            else:
                wt_kept_reason = f"apply conflict: {wt_apply_result.get('error')}"
        else:
            wt_kept_reason = f"kept for inspection (status={final_status})"

    state["status"] = final_status
    state["kill_reason"] = kill_reason
    state["finished_at"] = finished_at
    state["exit_code"] = exit_code
    state["changed_files"] = changed_count
    state["tokens_saved"] = int(usage.get("total_tokens") or 0)
    state["watch_url"] = ""
    atomic_write_json(state_path, state)

    if measured and measured.get("messages"):
        # Preserve any appended verify/guard system messages after Devin messages
        sys_msgs = [m for m in live_ctx.get("messages") or [] if m.get("role") == "system"]
        live_ctx["messages"] = list(measured["messages"]) + sys_msgs
        live_ctx["turns"] = int(usage.get("turns") or live_ctx.get("turns") or 0)

    replay_cwd = orig_cwd if (wt_apply_result and wt_apply_result.get("applied")) else work_cwd
    replay_path = save_offline_replay(job_id, state, live_ctx, log_path, replay_cwd)

    if watch_server is not None:
        try:
            watch_server.shutdown()
            watch_server.server_close()
        except Exception:
            pass

    # P1: Silent automatic artifact retention cleanup
    try:
        prune_artifacts(cfg)
    except Exception:
        pass

    elapsed_str = fmt_elapsed(finished_at - started_at)
    if final_status == "done":
        status_word = "DONE"
    elif final_status == "verify_failed":
        status_word = "VERIFY_FAILED"
    elif final_status == "timeout":
        status_word = f"TIMEOUT ({kill_reason})"
    elif final_status == "killed":
        status_word = f"KILLED ({kill_reason})"
    else:
        status_word = f"FAILED (exit {exit_code})"

    if cfg.get("notifyOnDone", True) and not args.no_notify:
        if final_status == "done":
            sav_txt = f" · 省 {fmt_tokens(usage['total_tokens'])}" if usage.get("total_tokens", 0) > 0 else ""
            ver_txt = " · ✅Verify" if verify_passed is True else ""
            send_macos_notification("AGY Worker ✅", f"{backend}:{model} ({elapsed_str})", f"{task_label}{sav_txt}{ver_txt}")
        elif final_status == "verify_failed":
            send_macos_notification("AGY Worker ❌ 验收未通过", f"{backend}:{model} ({elapsed_str})", f"{task_label} · {verify_cmd}")
        elif final_status == "timeout":
            send_macos_notification("AGY Worker ⏱ 超时", f"{backend}:{model} ({elapsed_str})", f"{task_label} · {kill_reason}")
        elif final_status == "failed":
            send_macos_notification("AGY Worker ❌ 失败", f"{backend}:{model} (exit {exit_code})", task_label)

    tok_info = (
        f" | saved={fmt_tokens(usage['total_tokens'])} ({usage['turns']} turns)"
        if usage.get("total_tokens", 0) > 0
        else ""
    )
    ver_info = f" | verify={'PASS' if verify_passed else 'FAIL'}" if verify_passed is not None else ""
    guard_info = (
        f" | path_guard=blocked({len(path_guard_report['violations'])}, reverted={len(path_guard_report['reverted'])})"
        if path_guard_report.get("violations")
        else ""
    )
    last_step = f" | last_action={state['current_action']}" if (final_status != "done" and state.get("current_action")) else ""
    print(
        f"[agy-worker] {status_word} | backend={backend} | model={model} | task={task_label} "
        f"| elapsed={elapsed_str} | changed_files={changed_count}{tok_info}{ver_info}{guard_info}{last_step}"
    )
    if wt_root:
        if wt_apply_result and wt_apply_result.get("applied"):
            note = f" ({wt_kept_reason})" if wt_kept_reason else " (cleaned up)"
            print(f"[agy-worker] worktree: applied back to {orig_cwd}{note}")
        else:
            print(f"[agy-worker] worktree: {wt_root} ({wt_kept_reason})")
    undo_hint = f" | undo: agy-worker undo {job_id}" if snap_info else ""
    replay_hint = f" | replay: agy-worker open {job_id}" if replay_path else ""
    print(f"[agy-worker] watch: {watch_path} | log: {log_path}{replay_hint}{undo_hint}")

    if path_guard_report.get("violations"):
        print("\n--- path guard violations ---")
        for v in path_guard_report["violations"]:
            tag = "reverted" if v["path"] in path_guard_report.get("reverted", []) else "kept"
            print(f"  [{tag}] {v['path']} ({v['reason']})")

    if verify_passed is False and verify_last_output.strip():
        tail_v = verify_last_output.strip().splitlines()[-30:]
        print(f"\n--- verify output (last {len(tail_v)} lines) ---")
        print("\n".join(tail_v))

    diff_stat = git_diff_stat(replay_cwd)
    if diff_stat:
        print("\n--- git diff --stat ---")
        print(diff_stat)

    if collected_lines and args.tail_lines > 0:
        tail = collected_lines[-args.tail_lines :]
        print(f"\n--- {backend} output (last {len(tail)} lines) ---")
        print("\n".join(tail))

    return exit_code
