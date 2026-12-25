"""Zero-loss in-pane session tracker and `agy-reload` (`agy-r`) launcher for AGY-Hud."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import time
from typing import Any, Dict, List, Mapping, Optional

from .config import CACHE_DIR
from .updater import (
    _read_cache_dict,
    _write_cache_dict,
    fetch_latest_agy_version,
    is_newer_version,
    locate_agy_binary,
    read_disk_agy_version,
)

PANE_ENV_VARS = (
    "TMUX_PANE",
    "ITERM_SESSION_ID",
    "TERM_SESSION_ID",
    "WEZTERM_PANE",
    "KITTY_WINDOW_ID",
    "ZELLIJ_PANE_ID",
    "WT_SESSION",
)


def get_pane_key(env: Optional[Mapping[str, str]] = None) -> str:
    src = os.environ if env is None else env
    for key in PANE_ENV_VARS:
        val = str(src.get(key) or "").strip()
        if val:
            return f"{key}:{val}"
    return ""


def _hash_key(val: str) -> str:
    return hashlib.md5(val.encode("utf-8", errors="ignore")).hexdigest()[:12]


def _read_session_file(path: str) -> Optional[Dict[str, Any]]:
    if not path or not os.path.isfile(path):
        return None
    try:
        with open(path, "r", encoding="utf-8") as fh:
            d = json.load(fh)
        if isinstance(d, dict) and str(d.get("conversation_id") or "").strip():
            return d
    except Exception:
        pass
    return None


def _atomic_write_json(path: str, payload: Dict[str, Any]) -> None:
    try:
        os.makedirs(os.path.dirname(path), mode=0o700, exist_ok=True)
        tmp = f"{path}.tmp.{os.getpid()}"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, ensure_ascii=False)
        os.replace(tmp, path)
    except OSError:
        pass


def record_active_session(
    cache_dir: str,
    conversation_id: str,
    cwd: str,
    version: str = "",
    env: Optional[Mapping[str, str]] = None,
) -> None:
    """Throttled (<0.01ms) recorder mapping terminal pane & workspace cwd to active conversation_id."""
    cid = (conversation_id or "").strip()
    if not cid or not cache_dir:
        return
    rdir = os.path.join(cache_dir, "agy-reload")
    real_cwd = os.path.realpath(cwd) if cwd else ""
    pane_key = get_pane_key(env)

    pane_file = os.path.join(rdir, f"pane_{_hash_key(pane_key)}.json") if pane_key else ""
    cwd_file = os.path.join(rdir, f"cwd_{_hash_key(real_cwd)}.json") if real_cwd else ""
    latest_file = os.path.join(rdir, "latest.json")

    now = time.time()
    primary = pane_file or cwd_file or latest_file
    existing = _read_session_file(primary)
    if (
        existing
        and existing.get("conversation_id") == cid
        and existing.get("cwd") == real_cwd
        and (now - float(existing.get("updated_at") or 0.0)) < 60.0
    ):
        return

    payload = {
        "conversation_id": cid,
        "cwd": real_cwd,
        "pane_key": pane_key,
        "version": (version or "").strip().lstrip("vV"),
        "updated_at": now,
    }
    for target in (pane_file, cwd_file, latest_file):
        if target:
            _atomic_write_json(target, payload)


def resolve_reload_session(
    cache_dir: str,
    cwd: Optional[str] = None,
    env: Optional[Mapping[str, str]] = None,
    prefer_latest: bool = False,
) -> Optional[Dict[str, Any]]:
    """Resolve the exact conversation_id to resume in this terminal pane / directory."""
    rdir = os.path.join(cache_dir, "agy-reload")
    if not os.path.isdir(rdir):
        return None

    if prefer_latest:
        return _read_session_file(os.path.join(rdir, "latest.json"))

    cur_cwd = os.path.realpath(cwd or os.getcwd())
    pane_key = get_pane_key(env)
    p_entry: Optional[Dict[str, Any]] = None

    # 1. Exact terminal pane + matching workspace directory (disambiguates multi-tab same repo)
    if pane_key:
        p_entry = _read_session_file(os.path.join(rdir, f"pane_{_hash_key(pane_key)}.json"))
        if p_entry:
            saved_cwd = str(p_entry.get("cwd") or "")
            if not saved_cwd or saved_cwd == cur_cwd or cur_cwd.startswith(saved_cwd + os.sep):
                return p_entry

    # 2. Exact directory match
    c_entry = _read_session_file(os.path.join(rdir, f"cwd_{_hash_key(cur_cwd)}.json"))
    if c_entry:
        return c_entry

    # 3. Parent workspace walk-up (if invoked from a subdirectory inside a project)
    probe = cur_cwd
    for _ in range(6):
        parent = os.path.dirname(probe)
        if not parent or parent == probe:
            break
        probe = parent
        par_entry = _read_session_file(os.path.join(rdir, f"cwd_{_hash_key(probe)}.json"))
        if par_entry:
            return par_entry

    # 4. Fallback to pane entry if user cd'd temporarily
    if p_entry:
        return p_entry
    return None


HELP_TEXT = """\033[1;36magy-reload\033[0m (alias: \033[36magy-r\033[0m) — Zero-loss in-pane reload for Antigravity CLI (agy)

\033[1mUsage:\033[0m
  agy-reload [options] [-- <extra agy flags>]
  agy-r      [options]

\033[1mWorkflow:\033[0m
  Press Ctrl+D (or /exit) inside an old agy window, then run \033[36magy-r\033[0m in the same
  terminal pane to switch onto the latest agy binary and resume the exact same
  conversation in-place without closing tabs or losing split layouts.

\033[1mOptions:\033[0m
  -u, --update      Force-check and run `agy update` before relaunching
  --no-update       Skip pre-launch update check and relaunch immediately
  --last            Resume the globally most recent conversation regardless of cwd
  --dry-run         Print resolved agy version, conversation_id, and command as JSON
  -h, --help        Show this help message
"""


def main(argv: Optional[List[str]] = None) -> int:
    raw = list(sys.argv[1:] if argv is None else argv)
    dry_run = False
    no_update = False
    force_update = False
    use_last = False
    forward_args: List[str] = []

    i = 0
    while i < len(raw):
        tok = raw[i]
        if tok == "--":
            forward_args.extend(raw[i + 1 :])
            break
        if tok in ("-h", "--help"):
            print(HELP_TEXT)
            return 0
        if tok in ("--dry-run", "--status"):
            dry_run = True
        elif tok == "--no-update":
            no_update = True
        elif tok in ("-u", "--update"):
            force_update = True
        elif tok == "--last":
            use_last = True
        else:
            forward_args.append(tok)
        i += 1

    agy_bin = locate_agy_binary()
    if not agy_bin:
        print("Error: 'agy' binary not found on PATH or ~/.local/bin/agy.", file=sys.stderr)
        return 1

    ucache = _read_cache_dict(CACHE_DIR)
    disk_ver, disk_sz, disk_mtime = read_disk_agy_version(agy_bin)
    agy_latest = str(ucache.get("agy_latest") or "").strip().lstrip("vV")
    if force_update and not no_update:
        fetched = fetch_latest_agy_version(timeout=3.0)
        if fetched:
            agy_latest = fetched

    need_update = (not no_update) and (
        force_update or (bool(agy_latest) and bool(disk_ver) and is_newer_version(agy_latest, disk_ver))
    )
    if need_update and not dry_run:
        target_lbl = f"v{agy_latest}" if agy_latest else "latest"
        print(f"\033[33m↑ Updating agy CLI (v{disk_ver or '?'} → {target_lbl})...\033[0m")
        subprocess.run([agy_bin, "update"])
        new_dv, new_sz, new_mt = read_disk_agy_version(agy_bin)
        if new_dv:
            disk_ver, disk_sz, disk_mtime = new_dv, new_sz, new_mt

    if disk_ver:
        ucache["agy_disk_version"] = disk_ver
        ucache["agy_disk_size"] = disk_sz
        ucache["agy_disk_mtime_ns"] = disk_mtime
        if agy_latest:
            ucache["agy_latest"] = agy_latest
        _write_cache_dict(CACHE_DIR, ucache)

    sess = resolve_reload_session(CACHE_DIR, cwd=os.getcwd(), prefer_latest=use_last)
    cid = str((sess or {}).get("conversation_id") or "").strip()
    if cid:
        cmd = [agy_bin, "--conversation", cid, *forward_args]
        desc = f"resuming conversation {cid[:8]}…"
    else:
        cmd = [agy_bin, "-c", *forward_args]
        desc = "continuing latest workspace conversation (-c)"

    if dry_run:
        print(
            json.dumps(
                {
                    "agy_bin": agy_bin,
                    "disk_version": disk_ver,
                    "latest_version": agy_latest,
                    "conversation_id": cid,
                    "command": cmd,
                },
                ensure_ascii=False,
            )
        )
        return 0

    print(f"\033[1;36m↻ AGY-Reload\033[0m \033[90m(agy v{disk_ver or '?'})\033[0m → {desc}")
    os.execvp(agy_bin, cmd)
    return 0
