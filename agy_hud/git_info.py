"""Fast, non-locking Git repository status inspection for AGY-Hud."""

from __future__ import annotations
import os
import re
import subprocess
from typing import Any, Dict


def has_git_dir(cwd: str) -> bool:
    cur = os.path.abspath(cwd)
    for _ in range(14):
        if os.path.exists(os.path.join(cur, ".git")):
            return True
        parent = os.path.dirname(cur)
        if parent == cur:
            break
        cur = parent
    return False


def get_git_status(cwd: str, vcs_type: str, git_cfg: Dict[str, Any], palette: Dict[str, str]) -> str:
    if not git_cfg.get("enabled", True):
        return ""
    if not cwd or not os.path.isdir(cwd):
        return ""
    if vcs_type != "git" and not has_git_dir(cwd):
        return ""

    try:
        proc = subprocess.run(
            ["git", "--no-optional-locks", "-C", cwd, "status", "--porcelain", "-b"],
            capture_output=True,
            text=True,
            timeout=0.2,
        )
        if proc.returncode != 0 or not proc.stdout:
            return ""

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
        is_dirty = len(file_lines) > 0

        dim = palette["dim"]
        rst = palette["reset"]
        sec = palette["secondary"]
        warn = palette["warn"]
        ok = palette["ok"]
        acc = palette["accent"]

        parts = [f"{sec}{branch}{rst}"]

        if git_cfg.get("showDirty", True) and is_dirty:
            parts.append(f"{warn}*{rst}")

        if git_cfg.get("showAheadBehind", True) and (ahead > 0 or behind > 0):
            ab_str = ""
            if ahead > 0:
                ab_str += f"↑{ahead}"
            if behind > 0:
                ab_str += f"↓{behind}"
            parts.append(f" {acc}{ab_str}{rst}")

        if git_cfg.get("showFileStats", False) and file_lines:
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
            stat_bits = []
            if staged:
                stat_bits.append(f"{ok}+{staged}{rst}")
            if modified:
                stat_bits.append(f"{warn}~{modified}{rst}")
            if untracked:
                stat_bits.append(f"{dim}?{untracked}{rst}")
            if stat_bits:
                parts.append(" " + " ".join(stat_bits))

        inner = "".join(parts)
        return f" {dim}git:({rst}{inner}{dim}){rst}"
    except Exception:
        return ""
