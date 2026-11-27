"""Pre-dispatch frontend/deploy guardrail and post-run filesystem path guardrails."""

from __future__ import annotations

import fnmatch
import os
import re
import subprocess
from typing import Any, Dict, Iterable, List, Optional, Sequence


def check_frontend_guard(
    task_label: str,
    prompt_text: Optional[str],
    prompt_file: Optional[str],
) -> Optional[str]:
    """Return a refusal reason if task or prompt head targets frontend UI/styling/deployment."""
    exempt_re = re.compile(
        r"(单测|单元测试|集成测试|test\s*suite|unit\s*test|i18n|翻译|词条|typecheck|类型报错|lint\s*fix|backend|后端|crud|migration|迁移|脚本|script)"
    )
    title_block_re = re.compile(
        r"(前端页面|前端重构|前端重做|前端样式|页面重做|页面重构|页面设计|ui\s*重|ui\s*设计|视觉设计|视觉重做|样式重做|落地页|首页重做|定价页|pricing\s*section|landing\s*page|frontend\s*ui|css\s*redesign|打包发布|线上发布|部署发布)"
    )
    t_lower = (task_label or "").strip().lower()
    if t_lower and exempt_re.search(t_lower):
        return None
    if t_lower and title_block_re.search(t_lower):
        return f"task title '{task_label}' matches frontend UI/styling or deployment"

    body_head = ""
    if prompt_text:
        body_head = "\n".join(prompt_text.splitlines()[:45])[:3500]
    elif prompt_file and os.path.isfile(prompt_file):
        try:
            with open(prompt_file, "r", encoding="utf-8", errors="replace") as fh:
                lines = []
                for _ in range(45):
                    ln = fh.readline()
                    if not ln:
                        break
                    lines.append(ln)
            body_head = "".join(lines)[:3500]
        except OSError:
            body_head = ""

    if not body_head:
        return None
    b_lower = body_head.lower()
    if exempt_re.search(b_lower) and not title_block_re.search(b_lower):
        return None

    signal_patterns = [
        r"(黑曜石|光晕|视觉设计|视觉重做|视觉继承|配色方案|排版细节)",
        r"(html/css|tailwind|scss|卡片样式|响应式布局|segmented\s*tabs|css\s*样式)",
        r"(定价页|落地页|首页重做|pricing\s*section|landing\s*page|推倒重做)",
        r"(打包发布|线上实景截图|wrangler\s+deploy|production\s+deploy|部署发布)",
    ]
    hits = [pat for pat in signal_patterns if re.search(pat, b_lower)]
    if len(hits) >= 2:
        return "prompt/spec content strongly targets frontend UI/styling or production deployment"
    return None


def _normalize_rel_path(path: str) -> str:
    p = (path or "").strip().replace("\\", "/")
    if " -> " in p:
        p = p.split(" -> ", 1)[1].strip()
    if p.startswith("./"):
        p = p[2:]
    return p.strip("/")


def parse_path_patterns(raw: Optional[str], extra: Optional[Sequence[str]] = None) -> List[str]:
    out: List[str] = []
    if raw:
        for item in raw.split(","):
            cleaned = item.strip()
            if cleaned and cleaned not in out:
                out.append(cleaned)
    for item in extra or []:
        cleaned = str(item).strip()
        if cleaned and cleaned not in out:
            out.append(cleaned)
    return out


def match_path_pattern(rel_path: str, pattern: str) -> bool:
    """Glob-like path matching supporting `**`, directory prefixes (`frontend/`), and basename globs (`*.css`)."""
    norm = _normalize_rel_path(rel_path)
    pat = (pattern or "").strip().replace("\\", "/")
    if not norm or not pat:
        return False
    if pat.startswith("./"):
        pat = pat[2:]

    # Directory prefix shorthand: "frontend/" matches anything under frontend/
    if pat.endswith("/"):
        prefix = pat.rstrip("/")
        return norm == prefix or norm.startswith(prefix + "/")

    # Handle ** recursive globs via regex conversion
    if "**" in pat:
        parts = pat.split("**")
        regex_parts = []
        for idx, part in enumerate(parts):
            escaped = fnmatch.translate(part)
            # Strip trailing \Z(?ms) or \Z
            escaped = re.sub(r"\\Z(\(\?[a-zA-Z]+\))?$", "", escaped)
            escaped = re.sub(r"^\(\?s:(.*)\)$", r"\1", escaped)
            regex_parts.append(escaped)
            if idx < len(parts) - 1:
                regex_parts.append(".*")
        full_re = "^" + "".join(regex_parts) + "$"
        if re.match(full_re, norm):
            return True
        # Also allow "dir/**" to match "dir/file" when pat is "dir/**" and norm is "dir/file"
        if pat.endswith("/**"):
            prefix = pat[:-3].rstrip("/")
            if norm == prefix or norm.startswith(prefix + "/"):
                return True
        return False

    # Patterns without '/' match either full path or basename (e.g., "*.css", "wrangler.toml")
    if "/" not in pat:
        return fnmatch.fnmatch(norm, pat) or fnmatch.fnmatch(os.path.basename(norm), pat)

    return fnmatch.fnmatch(norm, pat)


def evaluate_path_guard(
    changed_files: Iterable[str],
    allow_paths: Sequence[str],
    deny_paths: Sequence[str],
) -> List[Dict[str, str]]:
    """Return a list of violating file records `{path, reason}`."""
    violations: List[Dict[str, str]] = []
    for raw in sorted({_normalize_rel_path(f) for f in changed_files if _normalize_rel_path(f)}):
        matched_deny = next((p for p in deny_paths if match_path_pattern(raw, p)), None)
        if matched_deny:
            violations.append({"path": raw, "reason": f"matches deny pattern '{matched_deny}'"})
            continue
        if allow_paths:
            if not any(match_path_pattern(raw, p) for p in allow_paths):
                violations.append({"path": raw, "reason": "outside --allow-paths whitelist"})
    return violations


def enforce_path_guard(
    cwd: str,
    changed_files: Iterable[str],
    allow_paths: Sequence[str],
    deny_paths: Sequence[str],
    *,
    restore_ref: str = "HEAD",
    untracked_before: Optional[set[str]] = None,
    auto_revert: bool = True,
) -> Dict[str, Any]:
    """Evaluate path guardrails and optionally revert out-of-scope file modifications."""
    violations = evaluate_path_guard(changed_files, allow_paths, deny_paths)
    report: Dict[str, Any] = {
        "violations": violations,
        "reverted": [],
        "failed_revert": [],
        "auto_revert": auto_revert,
    }
    if not violations or not auto_revert:
        return report

    pre_untracked = untracked_before or set()
    ref = restore_ref or "HEAD"
    abs_root = os.path.abspath(cwd)

    # Check which files are currently untracked
    cur_untracked: set[str] = set()
    try:
        res = subprocess.run(
            ["git", "ls-files", "--others", "--exclude-standard"],
            cwd=cwd,
            capture_output=True,
            text=True,
            timeout=3,
        )
        if res.returncode == 0:
            cur_untracked = {_normalize_rel_path(ln) for ln in res.stdout.splitlines() if ln.strip()}
    except Exception:
        pass

    for item in violations:
        rel = item["path"]
        abs_p = os.path.abspath(os.path.join(cwd, rel))
        if not abs_p.startswith(abs_root + os.sep) or rel.startswith(".git"):
            report["failed_revert"].append(rel)
            continue

        # New untracked file created by worker -> remove it
        if rel in cur_untracked and rel not in pre_untracked:
            try:
                if os.path.isfile(abs_p) or os.path.islink(abs_p):
                    os.remove(abs_p)
                report["reverted"].append(rel)
            except OSError:
                report["failed_revert"].append(rel)
            continue

        # Tracked file -> restore from snapshot restore_ref (or HEAD)
        try:
            chk = subprocess.run(
                ["git", "checkout", ref, "--", rel],
                cwd=cwd,
                capture_output=True,
                text=True,
                timeout=8,
            )
            if chk.returncode == 0:
                report["reverted"].append(rel)
            else:
                # Might be a newly staged file not present in restore_ref
                rm_res = subprocess.run(
                    ["git", "rm", "-f", "--", rel],
                    cwd=cwd,
                    capture_output=True,
                    text=True,
                    timeout=8,
                )
                if rm_res.returncode == 0:
                    report["reverted"].append(rel)
                else:
                    report["failed_revert"].append(rel)
        except Exception:
            report["failed_revert"].append(rel)

    return report
