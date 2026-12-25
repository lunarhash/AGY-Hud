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
GIT_SLOW_TTL_SECONDS = 15.0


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


def _read_git_head_and_state(cwd: str) -> Dict[str, Any] | None:
    """Pure-Python (<0.05ms) reader for HEAD branch, git worktree detection, and rebase/merge state."""
    dot_git = find_git_dir(cwd)
    if not dot_git:
        return None

    is_worktree = os.path.isfile(dot_git)
    actual_git_dir = dot_git
    if is_worktree:
        try:
            with open(dot_git, "r", encoding="utf-8", errors="ignore") as fh:
                first_line = fh.readline().strip()
            if first_line.lower().startswith("gitdir:"):
                gd = first_line.split(":", 1)[1].strip()
                actual_git_dir = gd if os.path.isabs(gd) else os.path.normpath(os.path.join(os.path.dirname(dot_git), gd))
        except Exception:
            return None

    branch = "HEAD"
    head_path = os.path.join(actual_git_dir, "HEAD")
    try:
        with open(head_path, "r", encoding="utf-8", errors="ignore") as fh:
            head_txt = fh.readline().strip()
        if head_txt.startswith("ref: refs/heads/"):
            branch = head_txt[len("ref: refs/heads/") :].strip() or "HEAD"
        elif head_txt.startswith("ref: "):
            branch = head_txt.split("/")[-1].strip() or "HEAD"
        elif head_txt:
            branch = head_txt[:7]
    except Exception:
        pass

    op_state = ""
    if os.path.exists(os.path.join(actual_git_dir, "rebase-merge")) or os.path.exists(
        os.path.join(actual_git_dir, "rebase-apply")
    ):
        op_state = "REBASE"
    elif os.path.exists(os.path.join(actual_git_dir, "MERGE_HEAD")):
        op_state = "MERGE"
    elif os.path.exists(os.path.join(actual_git_dir, "CHERRY_PICK_HEAD")):
        op_state = "PICK"
    elif os.path.exists(os.path.join(actual_git_dir, "BISECT_LOG")):
        op_state = "BISECT"

    return {"branch": branch, "worktree": is_worktree, "state": op_state}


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
            ttl = float(cached.get("ttl") or GIT_TTL_SECONDS) if isinstance(cached, dict) else GIT_TTL_SECONDS
            if isinstance(cached, dict) and (now - float(cached.get("ts") or 0)) < ttl:
                return cached.get("data")
    except Exception:
        pass

    head_meta = _read_git_head_and_state(cwd) or {"branch": "HEAD", "worktree": False, "state": ""}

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

        if branch in ("HEAD", "detached") and head_meta["branch"] not in ("HEAD", ""):
            branch = head_meta["branch"]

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
            "worktree": bool(head_meta["worktree"]),
            "state": str(head_meta["state"]),
        }
        try:
            os.makedirs(CACHE_DIR, mode=0o700, exist_ok=True)
            with open(cfile, "w", encoding="utf-8") as f:
                json.dump({"ts": now, "ttl": GIT_TTL_SECONDS, "data": data}, f)
        except Exception:
            pass
        return data
    except subprocess.TimeoutExpired:
        # Huge monorepo fallback: keep branch & state visible without stuttering every 2s
        if not head_meta["branch"]:
            return None
        data = {
            "branch": head_meta["branch"],
            "dirty": False,
            "ahead": 0,
            "behind": 0,
            "staged": 0,
            "modified": 0,
            "untracked": 0,
            "worktree": bool(head_meta["worktree"]),
            "state": str(head_meta["state"]),
            "slow": True,
        }
        try:
            os.makedirs(CACHE_DIR, mode=0o700, exist_ok=True)
            with open(cfile, "w", encoding="utf-8") as f:
                json.dump({"ts": now, "ttl": GIT_SLOW_TTL_SECONDS, "data": data}, f)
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
    crit = palette["crit"]

    wt_prefix = f"{acc}⎇ {rst}" if raw.get("worktree") else ""
    parts = [f"{wt_prefix}{sec}{raw['branch']}{rst}"]

    if git_cfg.get("showDirty", True) and raw.get("dirty"):
        parts.append(f"{warn}*{rst}")

    if raw.get("state"):
        parts.append(f"{crit}|{raw['state']}{rst}")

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
