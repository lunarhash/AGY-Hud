"""Live AGY Worker (Devin / Codex / Claude) status reader & OSC-8 clickable HUD formatter."""

from __future__ import annotations

import json
import os
import time
import unicodedata
from typing import Any, Dict, List
from urllib.parse import quote

SPINNER_FRAMES = ("◐", "◓", "◑", "◒")
DONE_TTL_SECONDS = 15.0

BACKEND_LABELS = {
    "devin": "Devin",
    "codex": "Codex",
    "claude": "Claude",
}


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


def _osc8_link(path: str, label: str) -> str:
    """Wrap label in an OSC 8 terminal hyperlink (Cmd+Click in Ghostty/iTerm2/Warp/Terminal)."""
    if not path:
        return label
    url = "file://" + quote(os.path.abspath(path))
    return f"\x1b]8;;{url}\x07{label}\x1b]8;;\x07"


def get_devin_workers(cache_dir: str) -> List[Dict[str, Any]]:
    """Return active running and recently finished (<=15s) AGY workers.

    Reads both `agy-workers/` and legacy `devin-workers/` inside cache_dir.
    Auto-prunes dead PIDs and expired finished entries. Fast no-op (<0.2ms)
    when no workers are active.
    """
    now = time.time()
    active: List[Dict[str, Any]] = []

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

            watch_cmd = str(data.get("watch_cmd") or "")
            if watch_cmd and not os.path.isfile(watch_cmd):
                watch_cmd = ""

            backend = str(data.get("backend") or "devin").lower()
            active.append(
                {
                    "id": str(data.get("id") or entry.name),
                    "backend": backend,
                    "model": str(data.get("model") or "swe-2.1"),
                    "task": str(data.get("task") or "task"),
                    "status": status,
                    "elapsed": elapsed,
                    "started_at": started_at,
                    "exit_code": data.get("exit_code"),
                    "changed_files": int(data.get("changed_files") or 0),
                    "watch_cmd": watch_cmd,
                }
            )

    active.sort(key=lambda w: (0 if w["status"] == "running" else 1, w["started_at"]))
    return active


def format_devin_compact_badge(workers: List[Dict[str, Any]], pal: Dict[str, str]) -> str:
    """Short badge for compact single-line HUD layout (clickable if watch_cmd exists)."""
    if not workers:
        return ""
    rst = pal["reset"]
    acc = pal["accent"]
    ok = pal["ok"]
    warn = pal["warn"]
    crit = pal["crit"]

    backends = {w.get("backend", "devin") for w in workers}
    label = BACKEND_LABELS.get(next(iter(backends)), "Worker") if len(backends) == 1 else "Worker"
    first_watch = workers[0].get("watch_cmd", "")

    running = [w for w in workers if w["status"] == "running"]
    if running:
        spin = SPINNER_FRAMES[int(time.time() * 3) % len(SPINNER_FRAMES)]
        suffix = f" ×{len(running)}" if len(running) > 1 else ""
        badge = f"{acc}⚙ {label}{rst} {warn}{spin}{suffix}{rst}"
        return _osc8_link(first_watch, badge) if first_watch else badge

    failed = [w for w in workers if w["status"] == "failed"]
    if failed:
        badge = f"{acc}⚙ {label}{rst} {crit}✗{rst}"
    else:
        badge = f"{acc}⚙ {label}{rst} {ok}✓{rst}"
    return _osc8_link(first_watch, badge) if first_watch else badge


def format_devin_line(
    workers: List[Dict[str, Any]],
    pal: Dict[str, str],
    term_width: int = 100,
) -> str:
    """Render a dedicated, theme-matched worker status line with OSC-8 clickable [围观] links."""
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

    pairs = {(w.get("backend", "devin"), w["model"]) for w in workers}
    backends = {w.get("backend", "devin") for w in workers}
    single_pair = len(pairs) == 1
    single_backend = len(backends) == 1

    if single_pair:
        be, mdl = next(iter(pairs))
        be_label = BACKEND_LABELS.get(be, be.capitalize())
        count_tag = f" {sec}×{len(workers)}{rst}" if len(workers) > 1 else ""
        model_seg = f" {acc}[{rst}{sec}{mdl}{rst}{count_tag}{acc}]{rst}" if mdl != "default" else (
            f" {acc}[{rst}{sec}×{len(workers)}{rst}{acc}]{rst}" if len(workers) > 1 else ""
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

    avail = max(term_width - 38, 34)
    per_task_cols = max(10, min(30, (avail // max(1, len(shown))) - 14))

    items: List[str] = []
    for w in shown:
        st = w["status"]
        dur = _fmt_elapsed(w["elapsed"])
        title = _truncate_display(w["task"], per_task_cols)
        meta_parts: List[str] = []
        if not single_pair:
            be_lbl = BACKEND_LABELS.get(w.get("backend", "devin"), w.get("backend", "devin"))
            if w["model"] and w["model"] != "default":
                meta_parts.append(f"{be_lbl}:{w['model']}" if not single_backend else w["model"])
            elif not single_backend:
                meta_parts.append(be_lbl)
        meta_parts.append(dur)

        if st == "running":
            icon = f"{warn}{spin}{rst}"
            text_col = lbl
        elif st == "done":
            icon = f"{ok}✓{rst}"
            text_col = ok
            cf = w.get("changed_files", 0)
            if cf > 0:
                meta_parts.append(f"{cf}f")
        else:
            icon = f"{crit}✗{rst}"
            text_col = crit
            ec = w.get("exit_code")
            if ec is not None:
                meta_parts.append(f"exit {ec}")

        meta = f"{dim}({' · '.join(meta_parts)}){rst}"
        watch_cmd = w.get("watch_cmd", "")
        if watch_cmd:
            title_part = _osc8_link(watch_cmd, f"{text_col}{title}{rst}")
            watch_badge = " " + _osc8_link(watch_cmd, f"{acc}[围观]{rst}")
        else:
            title_part = f"{text_col}{title}{rst}"
            watch_badge = ""

        items.append(f"{icon} {title_part} {meta}{watch_badge}")

    if extra > 0:
        items.append(f"{dim}+{extra}{rst}")

    dot_sep = f" {dim}·{rst} "
    return f"{header} {dot_sep.join(items)}"
