"""Fast, non-locking, TTL-cached Git repository status inspection for AGY-Hud."""

from __future__ import annotations
import hashlib
import json
import os
import re
import subprocess
import time
from typing import Any, Dict

from .config import CACHE_DIR

GIT_TTL_SECONDS = 2.0


def find_git_dir(cwd: str) -> str | None:
    cur = os.path.abspath(cwd)
    for _ in range(14):
        dot_git = os.path.join(cur, ".git")
        if os.path.exists(dot_git):
            return dot_git
        parent = os.path.dirname(cur)
        if parent == cur:
            break
        cur = parent
    return None


def _cache_file_for(cwd: str) -> str:
    digest = hashlib.md5(os.path.abspath(cwd).encode("utf-8", errors="ignore")).hexdigest()[:12]
    return os.path.join(CACHE_DIR, f"git_{digest}.json")


def _query_git_raw(cwd: str) -> Dict[str, Any] | None:
    cfile = _cache_file_for(cwd)
    now = time.time()
    try:
        if os.path.isfile(cfile):
            with open(cfile, "r", encoding="utf-8") as f:
                cached = json.load(f)
            if isinstance(cached, dict) and (now - float(cached.get("ts") or 0)) < GIT_TTL_SECONDS:
                return cached.get("data")
    except Exception:
        pass

    try:
        proc = subprocess.run(
            ["git", "--no-optional-locks", "-C", cwd, "status", "--porcelain", "-b"],
            capture_output=True,
            text=True,
            timeout=0.25,
        )
        if proc.returncode != 0 or not proc.stdout:
            return None

        lines = proc.stdout.splitlines()
        header = lines[0] if lines else ""
        branch = "HEAD"
        ahead = 0
        behind = 0

        if header.startswith("## "):
            h_body = header[3:]
            m_ab = re.search(r"\[(.*?)\]", h_body)
            if m_ab:
                ab_text = m_ab.group(1)
                m_a = re.search(r"ahead\s+(\d+)", ab_text)
                m_b = re.search(r"behind\s+(\d+)", ab_text)
                if m_a:
                    ahead = int(m_a.group(1))
                if m_b:
                    behind = int(m_b.group(1))
                h_body = h_body[: m_ab.start()].strip()

            b_part = h_body.split("...")[0].strip()
            if b_part.startswith("No commits yet on "):
                branch = b_part.replace("No commits yet on ", "", 1)
            elif "HEAD (no branch)" in b_part:
                branch = "detached"
            elif b_part:
                branch = b_part.split()[0]

        file_lines = lines[1:]
        staged = 0
        modified = 0
        untracked = 0
        for fl in file_lines:
            if len(fl) < 2:
                continue
            xy = fl[:2]
            if xy == "??":
                untracked += 1
            else:
                if xy[0] not in (" ", "?"):
                    staged += 1
                if xy[1] not in (" ", "?"):
                    modified += 1

        data = {
            "branch": branch,
            "dirty": len(file_lines) > 0,
            "ahead": ahead,
            "behind": behind,
            "staged": staged,
            "modified": modified,
            "untracked": untracked,
        }
        try:
            os.makedirs(CACHE_DIR, mode=0o700, exist_ok=True)
            with open(cfile, "w", encoding="utf-8") as f:
                json.dump({"ts": now, "data": data}, f)
        except Exception:
            pass
        return data
    except Exception:
        return None


def get_git_status(cwd: str, vcs_type: str, git_cfg: Dict[str, Any], palette: Dict[str, str]) -> str:
    if not git_cfg.get("enabled", True):
        return ""
    if not cwd or not os.path.isdir(cwd):
        return ""
    if vcs_type != "git" and not find_git_dir(cwd):
        return ""

    raw = _query_git_raw(cwd)
    if not raw:
        return ""

    dim = palette["dim"]
    rst = palette["reset"]
    sec = palette["secondary"]
    warn = palette["warn"]
    ok = palette["ok"]
    acc = palette["accent"]

    parts = [f"{sec}{raw['branch']}{rst}"]

    if git_cfg.get("showDirty", True) and raw.get("dirty"):
        parts.append(f"{warn}*{rst}")

    ahead = int(raw.get("ahead") or 0)
    behind = int(raw.get("behind") or 0)
    if git_cfg.get("showAheadBehind", True) and (ahead > 0 or behind > 0):
        ab_str = (f"↑{ahead}" if ahead > 0 else "") + (f"↓{behind}" if behind > 0 else "")
        parts.append(f" {acc}{ab_str}{rst}")

    if git_cfg.get("showFileStats", False):
        stat_bits = []
        if raw.get("staged"):
            stat_bits.append(f"{ok}+{raw['staged']}{rst}")
        if raw.get("modified"):
            stat_bits.append(f"{warn}~{raw['modified']}{rst}")
        if raw.get("untracked"):
            stat_bits.append(f"{dim}?{raw['untracked']}{rst}")
        if stat_bits:
            parts.append(" " + " ".join(stat_bits))

    inner = "".join(parts)
    return f" {dim}git:({rst}{inner}{dim}){rst}"
