"""Non-blocking daily GitHub release update checker for AGY-Hud."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
import urllib.request
from typing import Optional, Tuple

GITHUB_RELEASES_API = "https://api.github.com/repos/lunarhash/AGY-Hud/releases/latest"
CHECK_INTERVAL_SECONDS = 86400.0  # Once per 24 hours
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


def refresh_update_cache(cache_dir: str, timeout: float = 3.0) -> Optional[str]:
    """Fetch latest release tag from GitHub and persist to local cache."""
    os.makedirs(cache_dir, exist_ok=True)
    p = _cache_path(cache_dir)
    now = time.time()
    latest = ""
    try:
        req = urllib.request.Request(
            GITHUB_RELEASES_API,
            headers={"User-Agent": "AGY-Hud-Updater", "Accept": "application/vnd.github+json"},
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="replace"))
        tag = str(data.get("tag_name") or "").strip().lstrip("vV")
        if tag:
            latest = tag
    except Exception:
        # Preserve previous latest version on transient network error so we don't spam retries
        try:
            if os.path.isfile(p):
                with open(p, "r", encoding="utf-8") as fh:
                    prev = json.load(fh)
                latest = str(prev.get("latest") or "")
        except Exception:
            pass

    payload = {"checked_at": now, "latest": latest}
    tmp = f"{p}.tmp.{os.getpid()}"
    try:
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(payload, fh)
        os.replace(tmp, p)
    except OSError:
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
    """Return latest version string if newer than current_version. Never blocks on network."""
    if not enabled:
        return None
    p = _cache_path(cache_dir)
    now = time.time()
    checked_at = 0.0
    latest = ""

    if os.path.isfile(p):
        try:
            with open(p, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            if isinstance(data, dict):
                checked_at = float(data.get("checked_at") or 0.0)
                latest = str(data.get("latest") or "").strip().lstrip("vV")
        except Exception:
            pass

    if allow_spawn and (now - checked_at) >= CHECK_INTERVAL_SECONDS:
        # Stamp checked_at immediately to prevent concurrent 300ms ticks from spawning duplicates
        try:
            os.makedirs(cache_dir, exist_ok=True)
            tmp = f"{p}.tmp.{os.getpid()}"
            with open(tmp, "w", encoding="utf-8") as fh:
                json.dump({"checked_at": now, "latest": latest}, fh)
            os.replace(tmp, p)
        except OSError:
            pass
        _spawn_background_refresh(cache_dir)

    if latest and is_newer_version(latest, current_version):
        return latest
    return None


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "--refresh":
        refresh_update_cache(sys.argv[2])
