"""Non-blocking daily GitHub release update checker for AGY-Hud."""

from __future__ import annotations

import json
import os
import platform
import re
import shutil
import subprocess
import sys
import time
import urllib.request
from typing import Any, Dict, Optional, Tuple

GITHUB_RELEASES_API = "https://api.github.com/repos/lunarhash/AGY-Hud/releases/latest"
GITHUB_TAGS_API = "https://api.github.com/repos/lunarhash/AGY-Hud/tags?per_page=1"
AGY_MANIFEST_BASE = "https://antigravity-cli-auto-updater-974169037036.us-central1.run.app/manifests"
AGY_RELEASES_API = "https://antigravity.google/api/releases.json"
CHECK_INTERVAL_SECONDS = 86400.0  # Once per 24 hours
AGY_CHECK_INTERVAL_SECONDS = 21600.0  # Once per 6 hours
CACHE_FILENAME = "update-check.json"


def parse_semver(version: str) -> Tuple[int, int, int]:
    cleaned = (version or "").strip().lstrip("vV")
    nums = re.findall(r"\d+", cleaned)
    parts = [int(n) for n in nums[:3]]
    while len(parts) < 3:
        parts.append(0)
    return (parts[0], parts[1], parts[2])


def is_newer_version(latest: str, current: str) -> bool:
    return parse_semver(latest) > parse_semver(current)


def _cache_path(cache_dir: str) -> str:
    return os.path.join(cache_dir, CACHE_FILENAME)


def clear_update_cache(cache_dir: str) -> None:
    p = _cache_path(cache_dir)
    try:
        if os.path.isfile(p):
            os.remove(p)
    except OSError:
        pass


def _read_cache_dict(cache_dir: str) -> Dict[str, Any]:
    p = _cache_path(cache_dir)
    if os.path.isfile(p):
        try:
            with open(p, "r", encoding="utf-8") as fh:
                d = json.load(fh)
            if isinstance(d, dict):
                return d
        except Exception:
            pass
    return {}


def _write_cache_dict(cache_dir: str, payload: Dict[str, Any]) -> None:
    p = _cache_path(cache_dir)
    try:
        os.makedirs(cache_dir, exist_ok=True)
        tmp = f"{p}.tmp.{os.getpid()}"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(payload, fh)
        os.replace(tmp, p)
    except OSError:
        pass


def get_agy_manifest_url(sys_platform: str | None = None, machine: str | None = None) -> str:
    """Return the official Antigravity CLI binary manifest URL for this OS/arch."""
    plat = (sys_platform or sys.platform or "").lower()
    if plat.startswith("darwin"):
        goos = "darwin"
    elif plat.startswith(("win32", "cygwin", "msys")):
        goos = "windows"
    else:
        goos = "linux"

    arch_raw = (machine or platform.machine() or "").lower()
    goarch = "arm64" if ("arm64" in arch_raw or "aarch64" in arch_raw) else "amd64"
    return f"{AGY_MANIFEST_BASE}/{goos}_{goarch}.json"


def fetch_latest_agy_version(timeout: float = 3.0) -> str:
    """Fetch the live latest Antigravity CLI (`agy`) version from the official manifest (with releases.json fallback)."""
    headers = {"User-Agent": "AGY-Hud-Updater", "Accept": "application/json"}
    try:
        req = urllib.request.Request(get_agy_manifest_url(), headers=headers)
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="replace"))
        if isinstance(data, dict):
            ver = str(data.get("version") or "").strip().lstrip("vV")
            if ver:
                return ver
    except Exception:
        pass

    try:
        req_r = urllib.request.Request(AGY_RELEASES_API, headers=headers)
        with urllib.request.urlopen(req_r, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="replace"))
        if isinstance(data, dict):
            cli_info = (data.get("latest") or {}).get("cli")
            if isinstance(cli_info, dict):
                ver = str(cli_info.get("version") or "").strip().lstrip("vV")
                if ver:
                    return ver
    except Exception:
        pass
    return ""


def try_auto_update_repo(repo_root: str, timeout: float = 12.0) -> bool:
    """Silently fast-forward a clean git checkout of AGY-Hud. Never touches dirty working trees."""
    if not repo_root or not os.path.isdir(os.path.join(repo_root, ".git")):
        return False
    if not shutil.which("git"):
        return False
    try:
        st = subprocess.run(
            ["git", "-C", repo_root, "status", "--porcelain"],
            capture_output=True,
            text=True,
            timeout=3.0,
        )
        if st.returncode != 0 or st.stdout.strip() != "":
            return False
        pull = subprocess.run(
            ["git", "-C", repo_root, "pull", "--ff-only", "--quiet"],
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        return pull.returncode == 0
    except Exception:
        return False


def refresh_update_cache(cache_dir: str, timeout: float = 3.0) -> Optional[str]:
    """Fetch latest AGY-Hud & agy CLI versions, optionally auto-update clean repo, and persist cache."""
    os.makedirs(cache_dir, exist_ok=True)
    now = time.time()
    prev = _read_cache_dict(cache_dir)
    latest = ""
    headers = {"User-Agent": "AGY-Hud-Updater", "Accept": "application/vnd.github+json"}
    try:
        req = urllib.request.Request(GITHUB_RELEASES_API, headers=headers)
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="replace"))
        tag = str(data.get("tag_name") or "").strip().lstrip("vV")
        if tag:
            latest = tag
    except Exception:
        # Fallback to latest git tag if /releases/latest is unavailable
        try:
            req_t = urllib.request.Request(GITHUB_TAGS_API, headers=headers)
            with urllib.request.urlopen(req_t, timeout=timeout) as resp:
                tags = json.loads(resp.read().decode("utf-8", errors="replace"))
            if isinstance(tags, list) and tags and isinstance(tags[0], dict):
                tag = str(tags[0].get("name") or "").strip().lstrip("vV")
                if tag:
                    latest = tag
        except Exception:
            pass

    if not latest:
        latest = str(prev.get("latest") or "")

    agy_latest = fetch_latest_agy_version(timeout=timeout) or str(prev.get("agy_latest") or "")

    auto_updated_to = ""
    try:
        from . import __version__
        from .config import load_config

        cfg = load_config()
        auto_upd = bool((cfg.get("display") or {}).get("autoUpdate", True))
        if auto_upd and latest and is_newer_version(latest, __version__):
            repo_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            if try_auto_update_repo(repo_root):
                auto_updated_to = latest
    except Exception:
        pass

    payload: Dict[str, Any] = {
        "checked_at": now,
        "latest": latest,
        "agy_checked_at": now,
        "agy_latest": agy_latest,
    }
    if auto_updated_to:
        payload["auto_updated_to"] = auto_updated_to
    _write_cache_dict(cache_dir, payload)

    # Piggyback daily orphan cache GC in this detached background subprocess (0ms on render path)
    try:
        from .config import prune_hud_cache

        prune_hud_cache(cache_dir, retention_days=14)
    except Exception:
        pass
    return latest or None


def _spawn_background_refresh(cache_dir: str) -> None:
    pkg_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    env = dict(os.environ)
    existing_pp = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = f"{pkg_root}{os.pathsep}{existing_pp}" if existing_pp else pkg_root
    try:
        subprocess.Popen(
            [sys.executable, "-m", "agy_hud.updater", "--refresh", cache_dir],
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
    except Exception:
        pass


def check_for_update_cached(
    cache_dir: str,
    current_version: str,
    enabled: bool = True,
    allow_spawn: bool = True,
) -> Optional[str]:
    """Return latest AGY-Hud version string if newer than current_version. Never blocks on network."""
    if not enabled:
        return None
    now = time.time()
    data = _read_cache_dict(cache_dir)
    checked_at = float(data.get("checked_at") or 0.0)
    latest = str(data.get("latest") or "").strip().lstrip("vV")

    if allow_spawn and (now - checked_at) >= CHECK_INTERVAL_SECONDS:
        # Stamp checked_at immediately to prevent concurrent 300ms ticks from spawning duplicates
        data["checked_at"] = now
        data["latest"] = latest
        _write_cache_dict(cache_dir, data)
        _spawn_background_refresh(cache_dir)

    if latest and is_newer_version(latest, current_version):
        return latest
    return None


def check_for_agy_update_cached(
    cache_dir: str,
    current_agy_version: str,
    enabled: bool = True,
    allow_spawn: bool = True,
) -> Optional[str]:
    """Return latest Antigravity CLI (`agy`) version if newer than current_agy_version. Never blocks."""
    cur_ver = (current_agy_version or "").strip().lstrip("vV")
    if not enabled or not cur_ver:
        return None
    now = time.time()
    data = _read_cache_dict(cache_dir)
    agy_checked_at = float(data.get("agy_checked_at") or 0.0)
    agy_latest = str(data.get("agy_latest") or "").strip().lstrip("vV")

    if allow_spawn and (now - agy_checked_at) >= AGY_CHECK_INTERVAL_SECONDS:
        data["agy_checked_at"] = now
        data["agy_latest"] = agy_latest
        _write_cache_dict(cache_dir, data)
        _spawn_background_refresh(cache_dir)

    if agy_latest and is_newer_version(agy_latest, cur_ver):
        return agy_latest
    return None


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "--refresh":
        refresh_update_cache(sys.argv[2])
