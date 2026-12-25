"""Live AGY Worker (Devin / Codex / Claude) status reader, session mode & HUD formatter."""

from __future__ import annotations

import json
import os
import re
import time
import unicodedata
from typing import Any, Dict, List

SPINNER_FRAMES = ("◐", "◓", "◑", "◒")
DONE_TTL_SECONDS = 15.0
STALL_WARN_SECONDS = 60

BACKEND_LABELS = {
    "devin": "Devin",
    "codex": "Codex",
    "claude": "Claude",
}

BRAIN_CONV_RE = re.compile(r"[/\\]brain[/\\]([0-9a-fA-F-]{8,})[/\\]")


def extract_conversation_id(data: Dict[str, Any]) -> str:
    """Extract the current Antigravity conversation/session ID from statusLine payload or env."""
    for key in ("conversation_id", "conversationId", "session_id", "sessionId"):
        val = data.get(key)
        if isinstance(val, str) and val.strip():
            return val.strip()
    sess = data.get("session")
    if isinstance(sess, dict):
        for key in ("id", "conversation_id", "session_id"):
            val = sess.get(key)
            if isinstance(val, str) and val.strip():
                return val.strip()
    for tp_key in ("transcript_path", "transcriptPath"):
        tp = data.get(tp_key)
        if isinstance(tp, str) and tp:
            m = BRAIN_CONV_RE.search(tp)
            if m:
                return m.group(1)
    env_cid = os.environ.get("ANTIGRAVITY_CONVERSATION_ID", "").strip()
    if env_cid:
        return env_cid
    return ""


def _pid_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return False


def _char_width(ch: str) -> int:
    if unicodedata.combining(ch):
        return 0
    return 2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1


def _truncate_display(text: str, max_cols: int) -> str:
    if max_cols <= 2:
        return text[:max_cols]
    cols = 0
    out: List[str] = []
    for ch in text:
        w = _char_width(ch)
        if cols + w > max_cols - 1:
            return "".join(out) + "…"
        out.append(ch)
        cols += w
    return "".join(out)


def _fmt_elapsed(seconds: float) -> str:
    s = max(0, int(seconds))
    if s < 60:
        return f"{s}s"
    m, rem = divmod(s, 60)
    if m < 60:
        return f"{m}m{rem:02d}s"
    h, m = divmod(m, 60)
    return f"{h}h{m:02d}m"


def _same_or_child_dir(worker_cwd: str, hud_cwd: str) -> bool:
    if not worker_cwd or not hud_cwd:
        return True
    try:
        w_abs = os.path.realpath(worker_cwd)
        h_abs = os.path.realpath(hud_cwd)
        return w_abs == h_abs or w_abs.startswith(h_abs + os.sep)
    except Exception:
        return worker_cwd == hud_cwd


def get_session_worker_mode(cache_dir: str, conversation_id: str = "") -> Dict[str, Any]:
    """Read per-session worker mode (`auto` | `solo` | `heavy`, optional backend/model pin)."""
    default: Dict[str, Any] = {"mode": "auto", "backend": "", "model": "", "explicit_on": False}
    if not conversation_id:
        return default
    p = os.path.join(cache_dir, "agy-session-modes", f"{conversation_id}.json")
    if not os.path.isfile(p):
        return default
    try:
        with open(p, "r", encoding="utf-8") as fh:
            d = json.load(fh)
        if isinstance(d, dict):
            return {
                "mode": str(d.get("mode") or "auto").strip().lower(),
                "backend": str(d.get("backend") or "").strip().lower(),
                "model": str(d.get("model") or "").strip(),
                "explicit_on": bool(d.get("explicit_on")),
            }
    except Exception:
        pass
    return default


def get_devin_workers(
    cache_dir: str,
    conversation_id: str = "",
    cwd: str = "",
    scope: str = "session",
) -> List[Dict[str, Any]]:
    """Return active running and recently finished (<=15s) AGY workers."""
    now = time.time()
    active: List[Dict[str, Any]] = []
    scope_mode = (scope or "session").strip().lower()

    for sub in ("agy-workers", "devin-workers"):
        workers_dir = os.path.join(cache_dir, sub)
        if not os.path.isdir(workers_dir):
            continue
        try:
            entries = list(os.scandir(workers_dir))
        except OSError:
            continue

        for entry in entries:
            if not entry.name.endswith(".json") or not entry.is_file():
                continue
            try:
                with open(entry.path, "r", encoding="utf-8") as fh:
                    data = json.load(fh)
            except Exception:
                continue

            status = str(data.get("status") or "running").lower()
            pid = int(data.get("pid") or 0)
            child_pid = int(data.get("child_pid") or 0)
            started_at = float(data.get("started_at") or now)
            finished_at = data.get("finished_at")

            if status == "running":
                alive = _pid_alive(pid) or (child_pid > 0 and _pid_alive(child_pid))
                if not alive:
                    try:
                        os.remove(entry.path)
                    except OSError:
                        pass
                    continue
                elapsed = max(0.0, now - started_at)
            else:
                fin_ts = float(finished_at or started_at)
                if (now - fin_ts) > DONE_TTL_SECONDS:
                    try:
                        os.remove(entry.path)
                    except OSError:
                        pass
                    continue
                elapsed = max(0.0, fin_ts - started_at)

            w_conv = str(data.get("conversation_id") or "").strip()
            w_cwd = str(data.get("cwd") or "").strip()
            if scope_mode != "all":
                if conversation_id:
                    if w_conv:
                        if w_conv != conversation_id:
                            continue
                    elif cwd and w_cwd and not _same_or_child_dir(w_cwd, cwd):
                        continue
                elif scope_mode == "workspace" and cwd and w_cwd:
                    if not _same_or_child_dir(w_cwd, cwd):
                        continue

            watch_url = str(data.get("watch_url") or "").strip() if status == "running" else ""
            backend = str(data.get("backend") or "devin").lower()
            active.append(
                {
                    "id": str(data.get("id") or entry.name),
                    "conversation_id": w_conv,
                    "backend": backend,
                    "model": str(data.get("model") or "swe-2.1"),
                    "task": str(data.get("task") or "task"),
                    "status": status,
                    "verify_status": str(data.get("verify_status") or ""),
                    "kill_reason": str(data.get("kill_reason") or ""),
                    "elapsed": elapsed,
                    "idle_seconds": int(data.get("idle_seconds") or 0),
                    "current_action": str(data.get("current_action") or "").strip(),
                    "started_at": started_at,
                    "exit_code": data.get("exit_code"),
                    "changed_files": int(data.get("changed_files") or 0),
                    "tokens_saved": int(data.get("tokens_saved") or 0),
                    "live_tokens": int(data.get("live_tokens") or 0),
                    "watch_url": watch_url,
                }
            )

    active.sort(key=lambda w: (0 if w["status"] == "running" else 1, w["started_at"]))
    return active


def get_session_worker_savings(
    cache_dir: str,
    conversation_id: str = "",
    cwd: str = "",
    scope: str = "session",
) -> Dict[str, Any]:
    """Return cumulative offloaded worker tokens for this session (or cwd fallback / all)."""
    empty = {"jobs": 0, "saved_tokens": 0, "saved_turns": 0}
    stats_dir = os.path.join(cache_dir, "agy-workers-stats")
    if not os.path.isdir(stats_dir):
        return empty

    scope_mode = (scope or "session").strip().lower()
    if scope_mode != "all" and conversation_id:
        p = os.path.join(stats_dir, f"{conversation_id}.json")
        if os.path.isfile(p):
            try:
                with open(p, "r", encoding="utf-8") as fh:
                    d = json.load(fh)
                return {
                    "jobs": int(d.get("jobs") or 0),
                    "saved_tokens": int(d.get("saved_tokens") or 0),
                    "saved_turns": int(d.get("saved_turns") or 0),
                }
            except Exception:
                return empty
        return empty

    now = time.time()
    total_jobs = 0
    total_tok = 0
    total_turns = 0
    try:
        for entry in os.scandir(stats_dir):
            if not entry.name.endswith(".json") or not entry.is_file():
                continue
            try:
                with open(entry.path, "r", encoding="utf-8") as fh:
                    d = json.load(fh)
                if scope_mode != "all":
                    # Fallback when statusLine payload lacks conversation_id: match recent (<=12h) same-workspace stats
                    if not cwd:
                        continue
                    s_cwd = str(d.get("cwd") or "").strip()
                    updated = float(d.get("updated_at") or 0.0)
                    if not s_cwd or not _same_or_child_dir(s_cwd, cwd) or (now - updated) > 43200.0:
                        continue
                total_jobs += int(d.get("jobs") or 0)
                total_tok += int(d.get("saved_tokens") or 0)
                total_turns += int(d.get("saved_turns") or 0)
            except Exception:
                continue
    except OSError:
        return empty
    return {"jobs": total_jobs, "saved_tokens": total_tok, "saved_turns": total_turns}


def format_devin_compact_badge(workers: List[Dict[str, Any]], pal: Dict[str, str]) -> str:
    if not workers:
        return ""
    rst = pal["reset"]
    acc = pal["accent"]
    ok = pal["ok"]
    warn = pal["warn"]
    crit = pal["crit"]

    backends = {w.get("backend", "devin") for w in workers}
    label = BACKEND_LABELS.get(next(iter(backends)), "Worker") if len(backends) == 1 else "Worker"

    running = [w for w in workers if w["status"] == "running"]
    if running:
        spin = SPINNER_FRAMES[int(time.time() * 3) % len(SPINNER_FRAMES)]
        suffix = f" ×{len(running)}" if len(running) > 1 else ""
        return f"{acc}⚙ {label}{rst} {warn}{spin}{suffix}{rst}"

    failed = [w for w in workers if w["status"] in ("failed", "timeout", "killed")]
    if failed:
        return f"{acc}⚙ {label}{rst} {crit}✗{rst}"
    return f"{acc}⚙ {label}{rst} {ok}✓{rst}"


def format_devin_line(
    workers: List[Dict[str, Any]],
    pal: Dict[str, str],
    term_width: int = 100,
    lang: str = "en",
) -> str:
    """Render a dedicated, theme-matched worker row with live step, stall warning & clickable URL."""
    if not workers:
        return ""

    rst = pal["reset"]
    bold = pal["bold"]
    dim = pal["dim"]
    lbl = pal["label"]
    acc = pal["accent"]
    sec = pal["secondary"]
    ok = pal["ok"]
    warn = pal["warn"]
    crit = pal["crit"]

    spin = SPINNER_FRAMES[int(time.time() * 3) % len(SPINNER_FRAMES)]
    is_zh = lang in ("zh", "zh-tw")

    pairs = {(w.get("backend", "devin"), w["model"]) for w in workers}
    backends = {w.get("backend", "devin") for w in workers}
    single_pair = len(pairs) == 1
    single_backend = len(backends) == 1

    if single_pair:
        be, mdl = next(iter(pairs))
        be_label = BACKEND_LABELS.get(be, be.capitalize())
        count_tag = f" {sec}×{len(workers)}{rst}" if len(workers) > 1 else ""
        model_seg = (
            f" {acc}[{rst}{sec}{mdl}{rst}{count_tag}{acc}]{rst}"
            if mdl != "default"
            else (f" {acc}[{rst}{sec}×{len(workers)}{rst}{acc}]{rst}" if len(workers) > 1 else "")
        )
        header = f"{acc}⚙{rst} {bold}{lbl}{be_label}{rst}{model_seg}"
    elif single_backend:
        be = next(iter(backends))
        be_label = BACKEND_LABELS.get(be, be.capitalize())
        header = f"{acc}⚙{rst} {bold}{lbl}{be_label}{rst} {acc}[{rst}{sec}×{len(workers)}{rst}{acc}]{rst}"
    else:
        header = f"{acc}⚙{rst} {bold}{lbl}Workers{rst} {acc}[{rst}{sec}×{len(workers)}{rst}{acc}]{rst}"

    shown = workers[:3]
    extra = len(workers) - len(shown)

    # Exact width budget: ALWAYS reserve full space for header + URL + meta so URL never clips!
    header_plain = re.sub(r"\x1b\[[0-9;]*m", "", header)
    header_cols = sum(_char_width(ch) for ch in header_plain) + 1
    row_budget = max(term_width - 2 - header_cols, 36)
    per_slot = row_budget // max(1, len(shown))

    items: List[str] = []
    for w in shown:
        st = w["status"]
        dur = _fmt_elapsed(w["elapsed"])
        meta_parts: List[str] = []
        if not single_pair:
            be_lbl = BACKEND_LABELS.get(w.get("backend", "devin"), w.get("backend", "devin"))
            if w["model"] and w["model"] != "default":
                meta_parts.append(f"{be_lbl}:{w['model']}" if not single_backend else w["model"])
            elif not single_backend:
                meta_parts.append(be_lbl)
        meta_parts.append(dur)

        action_seg = ""
        stall_seg = ""
        watch_url = w.get("watch_url", "")
        url_cols = (len(watch_url) + 1) if watch_url else 0

        if st == "running":
            icon = f"{warn}{spin}{rst}"
            text_col = lbl
            idle_s = int(w.get("idle_seconds") or 0)
            if idle_s >= STALL_WARN_SECONDS:
                stall_lbl = "停滞" if is_zh else "idle"
                stall_txt = f"⚠ {stall_lbl} {_fmt_elapsed(idle_s)}"
                stall_seg = f" {warn}{stall_txt}{rst}"
            else:
                stall_txt = ""
        elif st == "done":
            icon = f"{ok}✓{rst}"
            text_col = ok
            stall_txt = ""
            cf = w.get("changed_files", 0)
            if cf > 0:
                meta_parts.append(f"{cf}f")
            tsav = int(w.get("tokens_saved") or 0)
            if tsav > 0:
                t_str = (
                    f"{tsav / 1_000_000:.1f}M"
                    if tsav >= 1_000_000
                    else (f"{tsav / 1_000:.0f}k" if tsav >= 10_000 else f"{tsav / 1_000:.1f}k")
                )
                meta_parts.append(f"-{t_str}")
            if w.get("verify_status") == "pass":
                meta_parts.append("✓v")
        elif st == "verify_failed":
            icon = f"{crit}✗{rst}"
            text_col = crit
            stall_txt = ""
            meta_parts.append("verify fail")
        elif st == "timeout":
            icon = f"{crit}⏱{rst}"
            text_col = crit
            stall_txt = ""
            meta_parts.append("timeout")
        elif st == "killed":
            icon = f"{crit}✗{rst}"
            text_col = crit
            stall_txt = ""
            meta_parts.append("killed")
        else:
            icon = f"{crit}✗{rst}"
            text_col = crit
            stall_txt = ""
            ec = w.get("exit_code")
            if ec is not None:
                meta_parts.append(f"exit {ec}")

        meta_plain = f"({' · '.join(meta_parts)})"
        stall_cols = (sum(_char_width(ch) for ch in stall_txt) + 1) if stall_txt else 0
        fixed_cols = 3 + len(meta_plain) + 1 + stall_cols + url_cols + (3 if len(shown) > 1 else 0)
        rem_cols = max(8, per_slot - fixed_cols)

        cur_act = w.get("current_action", "") if st == "running" else ""
        if cur_act and len(shown) == 1 and rem_cols >= 26:
            task_cols = max(10, min(20, rem_cols // 2))
            act_cols = max(8, rem_cols - task_cols - 3)
            title = _truncate_display(w["task"], task_cols)
            action_seg = f" {dim}· {_truncate_display(cur_act, act_cols)}{rst}"
        else:
            title = _truncate_display(w["task"], min(28, rem_cols))

        meta = f"{dim}{meta_plain}{rst}"
        url_part = f" {acc}{watch_url}{rst}" if watch_url else ""
        items.append(f"{icon} {text_col}{title}{rst}{action_seg} {meta}{stall_seg}{url_part}")

    if extra > 0:
        items.append(f"{dim}+{extra}{rst}")

    dot_sep = f" {dim}·{rst} "
    return f"{header} {dot_sep.join(items)}"
