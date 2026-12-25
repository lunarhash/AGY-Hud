"""Configuration, paths, process helpers, session modes, stats, and auto-retention."""

from __future__ import annotations

import json
import os
import re
import shutil
import signal
import subprocess
import sys
import threading
import time
from typing import Any, Dict, List, Optional

HUD_CONFIG_DIR = os.environ.get(
    "AGY_HUD_CONFIG_DIR",
    os.path.expanduser("~/.gemini/antigravity-cli/agy-hud"),
)
STATE_DIR = os.path.join(HUD_CONFIG_DIR, ".cache", "agy-workers")
STATS_DIR = os.path.join(HUD_CONFIG_DIR, ".cache", "agy-workers-stats")
SESSION_MODES_DIR = os.path.join(HUD_CONFIG_DIR, ".cache", "agy-session-modes")
SNAPSHOTS_DIR = os.path.join(HUD_CONFIG_DIR, ".cache", "agy-workers-snapshots")
REPLAYS_DIR = os.path.join(HUD_CONFIG_DIR, ".cache", "agy-workers-replays")
WORKTREES_DIR = os.path.join(HUD_CONFIG_DIR, ".cache", "agy-workers-worktrees")
LEGACY_STATE_DIR = os.path.join(HUD_CONFIG_DIR, ".cache", "devin-workers")
DEVIN_SESSIONS_DB = os.path.expanduser("~/.local/share/devin/cli/sessions.db")
CONFIG_PATH = os.path.expanduser("~/.gemini/config/agy-worker.json")
LOG_DIR = os.environ.get("AGY_WORKER_LOG_DIR", "/tmp/agy-workers")

DEFAULT_USER_CONFIG: Dict[str, Any] = {
    "enabled": False,
    "defaultBackend": "devin",
    "defaultModel": "swe-2-1-max",
    "fallbackModels": ["swe-2-1-xhigh"],
    "bypass": True,
    "freeOnlyOnDevin": True,
    "autoWatchPopup": False,
    "notifyOnDone": True,
    "terminal": "auto",
    "idleTimeout": 180,
    "maxTimeout": 1800,
    "autoNudge": False,
    "defaultDenyPaths": [],
    "maxReplays": 50,
    "maxSnapshots": 30,
    "retentionDays": 14,
}

DEVIN_FREE_MODELS = {
    "swe-2-1-low",
    "swe-2-1-medium",
    "swe-2-1",
    "swe-2-1-high",
    "swe-2-1-xhigh",
    "swe-2-1-max",
    "swe-2.1",
    "swe-2-medium",
    "swe-2-high",
    "swe-2-max",
    "swe-2",
    "swe",
    "swe-2-flash-medium",
    "swe-2-flash-high",
    "swe-2-flash-max",
    "swe-2-flash",
}

ANSI_RE = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]|\x1b\]8;;.*?(?:\x07|\x1b\\)")
IS_WIN = os.name == "nt"


def load_user_config() -> Dict[str, Any]:
    cfg = dict(DEFAULT_USER_CONFIG)
    try:
        if os.path.isfile(CONFIG_PATH):
            with open(CONFIG_PATH, "r", encoding="utf-8") as fh:
                user_cfg = json.load(fh)
            if isinstance(user_cfg, dict):
                cfg.update(user_cfg)
    except Exception:
        pass
    return cfg


def save_user_config(cfg: Dict[str, Any]) -> None:
    os.makedirs(os.path.dirname(CONFIG_PATH), exist_ok=True)
    tmp = f"{CONFIG_PATH}.tmp.{os.getpid()}"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(cfg, fh, indent=2, ensure_ascii=False)
        fh.write("\n")
    os.replace(tmp, CONFIG_PATH)


def atomic_write_json(path: str, payload: Dict[str, Any]) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = f"{path}.tmp.{os.getpid()}.{threading.get_ident()}"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False)
    os.replace(tmp, path)


def pid_alive(pid: int) -> bool:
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


def kill_process_group(pgid: int, grace_sec: float = 3.0) -> None:
    """Terminate the entire worker process tree (os.killpg on POSIX, taskkill /T on Windows)."""
    if pgid <= 1:
        return
    if IS_WIN:
        try:
            subprocess.run(
                ["taskkill", "/F", "/T", "/PID", str(pgid)],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=5,
            )
        except Exception:
            pass
        return
    try:
        os.killpg(pgid, signal.SIGTERM)
    except ProcessLookupError:
        return
    except PermissionError:
        try:
            os.kill(pgid, signal.SIGTERM)
        except OSError:
            return
    deadline = time.time() + grace_sec
    while time.time() < deadline:
        if not pid_alive(pgid):
            return
        time.sleep(0.15)
    try:
        os.killpg(pgid, signal.SIGKILL)
    except OSError:
        try:
            os.kill(pgid, signal.SIGKILL)
        except OSError:
            pass


def resolve_bin(name: str, fallback: str = "") -> Optional[str]:
    found = shutil.which(name)
    if found:
        return found
    if fallback:
        exp = os.path.expanduser(fallback)
        if os.path.isfile(exp) and os.access(exp, os.X_OK):
            return exp
    return None


def fmt_elapsed(seconds: float) -> str:
    s = max(0, int(round(seconds)))
    if s < 60:
        return f"{s}s"
    m, rem = divmod(s, 60)
    if m < 60:
        return f"{m}m{rem:02d}s"
    h, m = divmod(m, 60)
    return f"{h}h{m:02d}m"


def fmt_tokens(n: float) -> str:
    if n >= 1_000_000:
        return f"{n / 1_000_000:.2f}M"
    if n >= 10_000:
        return f"{n / 1_000:.0f}k"
    if n >= 1_000:
        return f"{n / 1_000:.1f}k"
    return str(int(round(n)))


def list_worker_files() -> List[str]:
    files: List[str] = []
    for d in (STATE_DIR, LEGACY_STATE_DIR):
        if os.path.isdir(d):
            for name in sorted(os.listdir(d)):
                if name.endswith(".json"):
                    files.append(os.path.join(d, name))
    return files


# ---------------------------------------------------------------------------
# Per-session mode persistence (`auto` | `solo` | `heavy`, optional pin)
# ---------------------------------------------------------------------------

def load_session_mode(conv_id: str) -> Dict[str, Any]:
    default = {"mode": "auto", "backend": "", "model": "", "auto_nudge": True, "updated_at": 0.0}
    if not conv_id:
        return default
    p = os.path.join(SESSION_MODES_DIR, f"{conv_id}.json")
    if not os.path.isfile(p):
        return default
    try:
        with open(p, "r", encoding="utf-8") as fh:
            d = json.load(fh)
        if isinstance(d, dict):
            out = dict(default)
            out.update(d)
            return out
    except Exception:
        pass
    return default


def save_session_mode(
    conv_id: str,
    mode: str,
    backend: str = "",
    model: str = "",
    auto_nudge: Optional[bool] = None,
) -> str:
    os.makedirs(SESSION_MODES_DIR, exist_ok=True)
    p = os.path.join(SESSION_MODES_DIR, f"{conv_id}.json")
    existing = load_session_mode(conv_id)
    nudge_val = bool(existing.get("auto_nudge", True)) if auto_nudge is None else bool(auto_nudge)
    payload = {
        "conversation_id": conv_id,
        "mode": mode,
        "backend": backend,
        "model": model,
        "auto_nudge": nudge_val,
        "updated_at": time.time(),
    }
    atomic_write_json(p, payload)
    return p


# ---------------------------------------------------------------------------
# Token savings accounting
# ---------------------------------------------------------------------------

def estimate_fallback_tokens(prompt_bytes: int, log_path: str, cwd: str) -> Dict[str, Any]:
    log_bytes = 0
    try:
        log_bytes = os.path.getsize(log_path)
    except OSError:
        pass
    diff_bytes = 0
    try:
        res = subprocess.run(["git", "diff"], cwd=cwd, capture_output=True, text=True, timeout=2)
        if res.returncode == 0:
            diff_bytes = len(res.stdout.encode("utf-8", errors="ignore"))
    except Exception:
        pass
    in_tok = max(300, prompt_bytes // 3)
    out_tok = max(200, (log_bytes + diff_bytes) // 4)
    return {
        "turns": 1,
        "input_tokens": in_tok,
        "output_tokens": out_tok,
        "total_tokens": in_tok + out_tok,
        "exact": False,
    }


def record_session_savings(
    conv_id: str,
    cwd: str,
    backend: str,
    model: str,
    usage: Dict[str, Any],
) -> None:
    key = conv_id if conv_id else "_global"
    os.makedirs(STATS_DIR, exist_ok=True)
    stats_path = os.path.join(STATS_DIR, f"{key}.json")
    cur: Dict[str, Any] = {
        "conversation_id": conv_id,
        "cwd": cwd,
        "jobs": 0,
        "saved_tokens": 0,
        "saved_input_tokens": 0,
        "saved_output_tokens": 0,
        "saved_turns": 0,
        "backends": {},
        "updated_at": time.time(),
    }
    try:
        if os.path.isfile(stats_path):
            with open(stats_path, "r", encoding="utf-8") as fh:
                loaded = json.load(fh)
            if isinstance(loaded, dict):
                cur.update(loaded)
    except Exception:
        pass

    tot = int(usage.get("total_tokens") or 0)
    cur["jobs"] = int(cur.get("jobs") or 0) + 1
    cur["saved_tokens"] = int(cur.get("saved_tokens") or 0) + tot
    cur["saved_input_tokens"] = int(cur.get("saved_input_tokens") or 0) + int(usage.get("input_tokens") or 0)
    cur["saved_output_tokens"] = int(cur.get("saved_output_tokens") or 0) + int(usage.get("output_tokens") or 0)
    cur["saved_turns"] = int(cur.get("saved_turns") or 0) + int(usage.get("turns") or 1)
    cur["updated_at"] = time.time()
    backends = cur.get("backends") if isinstance(cur.get("backends"), dict) else {}
    bkey = f"{backend}:{model}"
    backends[bkey] = int(backends.get(bkey) or 0) + tot
    cur["backends"] = backends
    try:
        atomic_write_json(stats_path, cur)
    except Exception:
        pass


# ---------------------------------------------------------------------------
# Notifications, browser helper, and automatic artifact retention cleanup
# ---------------------------------------------------------------------------

def send_macos_notification(title: str, subtitle: str, message: str) -> None:
    if sys.platform != "darwin" or not shutil.which("osascript"):
        return

    def _esc(s: str) -> str:
        return s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ")[:180]

    script = f'display notification "{_esc(message)}" with title "{_esc(title)}" subtitle "{_esc(subtitle)}"'
    try:
        subprocess.Popen(
            ["osascript", "-e", script],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
    except Exception:
        pass


def open_in_browser(target: str) -> None:
    if IS_WIN:
        try:
            os.startfile(target)  # type: ignore[attr-defined]
            return
        except Exception:
            pass
    if sys.platform == "darwin":
        subprocess.Popen(["open", target], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    elif shutil.which("xdg-open"):
        subprocess.Popen(["xdg-open", target], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    else:
        print(f"Open in browser: {target}")


def prune_artifacts(
    cfg: Optional[Dict[str, Any]] = None,
    *,
    now: Optional[float] = None,
    replays_dir: Optional[str] = None,
    snapshots_dir: Optional[str] = None,
    log_dir: Optional[str] = None,
    state_dir: Optional[str] = None,
) -> Dict[str, int]:
    """Prune expired/excess offline replays, git snapshots, stale state files, and temp logs."""
    c = cfg if cfg is not None else load_user_config()
    cur_now = time.time() if now is None else now
    max_replays = max(1, int(c.get("maxReplays", 50) or 50))
    max_snapshots = max(1, int(c.get("maxSnapshots", 30) or 30))
    retention_days = max(0, int(c.get("retentionDays", 14) or 0))
    cutoff = (cur_now - retention_days * 86400.0) if retention_days > 0 else 0.0

    r_dir = replays_dir or REPLAYS_DIR
    s_dir = snapshots_dir or SNAPSHOTS_DIR
    l_dir = log_dir or LOG_DIR
    st_dir = state_dir or STATE_DIR

    counts = {"replays": 0, "snapshots": 0, "logs": 0, "states": 0}

    # 1. Replays (keep <= max_replays and newer than retentionDays)
    if os.path.isdir(r_dir):
        try:
            metas = sorted(
                (f for f in os.listdir(r_dir) if f.endswith(".meta.json")),
                key=lambda n: os.path.getmtime(os.path.join(r_dir, n)),
                reverse=True,
            )
            for idx, m_name in enumerate(metas):
                m_path = os.path.join(r_dir, m_name)
                try:
                    mtime = os.path.getmtime(m_path)
                except OSError:
                    continue
                if idx >= max_replays or (cutoff > 0 and mtime < cutoff):
                    base_id = m_name[: -len(".meta.json")]
                    for ext in (".meta.json", ".html"):
                        p = os.path.join(r_dir, base_id + ext)
                        if os.path.exists(p):
                            try:
                                os.remove(p)
                            except OSError:
                                pass
                    counts["replays"] += 1
        except OSError:
            pass

    # 2. Snapshots (keep <= max_snapshots and newer than retentionDays)
    if os.path.isdir(s_dir):
        try:
            snaps = sorted(
                (f for f in os.listdir(s_dir) if f.endswith(".json") and f != "latest.json"),
                key=lambda n: os.path.getmtime(os.path.join(s_dir, n)),
                reverse=True,
            )
            for idx, s_name in enumerate(snaps):
                s_path = os.path.join(s_dir, s_name)
                try:
                    mtime = os.path.getmtime(s_path)
                except OSError:
                    continue
                if idx >= max_snapshots or (cutoff > 0 and mtime < cutoff):
                    try:
                        os.remove(s_path)
                        counts["snapshots"] += 1
                    except OSError:
                        pass
        except OSError:
            pass

    # 3. Temp logs & watch launchers
    if os.path.isdir(l_dir) and cutoff > 0:
        try:
            for name in os.listdir(l_dir):
                if name in ("latest.log", "watch-latest.command"):
                    continue
                if not (name.endswith(".log") or name.endswith(".command")):
                    continue
                p = os.path.join(l_dir, name)
                if os.path.islink(p):
                    continue
                try:
                    if os.path.getmtime(p) < cutoff:
                        os.remove(p)
                        counts["logs"] += 1
                except OSError:
                    pass
        except OSError:
            pass

    # 4. Finished/stale worker state JSONs older than retentionDays (never touch running alive PIDs)
    if os.path.isdir(st_dir) and cutoff > 0:
        try:
            for name in os.listdir(st_dir):
                if not name.endswith(".json"):
                    continue
                p = os.path.join(st_dir, name)
                try:
                    if os.path.getmtime(p) >= cutoff:
                        continue
                    with open(p, "r", encoding="utf-8") as fh:
                        d = json.load(fh)
                    if d.get("status") == "running" and pid_alive(int(d.get("pid") or 0)):
                        continue
                    os.remove(p)
                    counts["states"] += 1
                except Exception:
                    pass
        except OSError:
            pass

    return counts
