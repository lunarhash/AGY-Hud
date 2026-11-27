"""Git status, diffs, pre-dispatch snapshots, undo rollback, and isolated worktree helpers."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
from typing import Any, Dict, List, Optional, Tuple

from .config import SNAPSHOTS_DIR, WORKTREES_DIR, atomic_write_json


def git_status_lines(cwd: str) -> Optional[List[str]]:
    try:
        res = subprocess.run(
            ["git", "status", "--porcelain"],
            cwd=cwd,
            capture_output=True,
            text=True,
            timeout=2.5,
        )
        if res.returncode != 0:
            return None
        return [line.rstrip() for line in res.stdout.splitlines() if line.strip()]
    except Exception:
        return None


def git_changed_files(cwd: str) -> Optional[set[str]]:
    lines = git_status_lines(cwd)
    if lines is None:
        return None
    out: set[str] = set()
    for line in lines:
        if len(line) >= 4:
            rel = line[3:].strip()
            if " -> " in rel:
                rel = rel.split(" -> ", 1)[1].strip()
            out.add(rel)
    return out


def git_diff_stat(cwd: str) -> str:
    try:
        res = subprocess.run(
            ["git", "diff", "--stat"],
            cwd=cwd,
            capture_output=True,
            text=True,
            timeout=3,
        )
        if res.returncode == 0 and res.stdout.strip():
            return "\n".join(res.stdout.strip().splitlines()[-12:])
    except Exception:
        pass
    return ""


def collect_file_diff(work_cwd: str, rel_path: str) -> str:
    rel_clean = rel_path.strip()
    if not rel_clean or not work_cwd:
        return ""
    if len(rel_clean) > 3 and rel_clean[2] == " " and rel_clean[0] in " MADRCU?!":
        rel_clean = rel_clean[3:].strip()
    if " -> " in rel_clean:
        rel_clean = rel_clean.split(" -> ", 1)[1].strip()
    abs_p = os.path.abspath(os.path.join(work_cwd, rel_clean))
    if not abs_p.startswith(os.path.abspath(work_cwd) + os.sep):
        return "(blocked: path outside workspace)"
    try:
        res = subprocess.run(
            ["git", "diff", "--", rel_clean],
            cwd=work_cwd,
            capture_output=True,
            text=True,
            timeout=3,
        )
        if res.returncode == 0 and res.stdout.strip():
            return res.stdout[:65536]
    except Exception:
        pass
    if os.path.isfile(abs_p):
        try:
            with open(abs_p, "r", encoding="utf-8", errors="replace") as fh:
                lines = fh.read(48000).splitlines()
            return "\n".join(f"+ {ln}" for ln in lines[:400])
        except OSError:
            pass
    return "(no diff available)"


def create_git_snapshot(
    job_id: str,
    cwd: str,
    task_label: str,
    backend: str,
    model: str,
    max_snapshots: int = 30,
) -> Optional[Dict[str, Any]]:
    """Capture a non-intrusive pre-dispatch git snapshot via `git stash create`."""
    try:
        head_res = subprocess.run(["git", "rev-parse", "HEAD"], cwd=cwd, capture_output=True, text=True, timeout=3)
        if head_res.returncode != 0:
            return None
        base_head = head_res.stdout.strip()
        stash_res = subprocess.run(
            ["git", "stash", "create", f"agy-worker-pre-{job_id}"],
            cwd=cwd,
            capture_output=True,
            text=True,
            timeout=5,
        )
        stash_ref = stash_res.stdout.strip() if stash_res.returncode == 0 else ""
        untracked_res = subprocess.run(
            ["git", "ls-files", "--others", "--exclude-standard"],
            cwd=cwd,
            capture_output=True,
            text=True,
            timeout=3,
        )
        untracked_before = (
            [line.strip() for line in untracked_res.stdout.splitlines() if line.strip()]
            if untracked_res.returncode == 0
            else []
        )

        os.makedirs(SNAPSHOTS_DIR, exist_ok=True)
        snap_path = os.path.join(SNAPSHOTS_DIR, f"{job_id}.json")
        payload = {
            "id": job_id,
            "cwd": cwd,
            "task": task_label,
            "backend": backend,
            "model": model,
            "base_head": base_head,
            "stash_ref": stash_ref,
            "restore_ref": stash_ref or base_head,
            "untracked_before": untracked_before,
            "created_at": time.time(),
            "snap_path": snap_path,
        }
        atomic_write_json(snap_path, payload)
        atomic_write_json(os.path.join(SNAPSHOTS_DIR, "latest.json"), payload)

        try:
            snaps = sorted(
                (f for f in os.listdir(SNAPSHOTS_DIR) if f.endswith(".json") and f != "latest.json"),
                key=lambda n: os.path.getmtime(os.path.join(SNAPSHOTS_DIR, n)),
                reverse=True,
            )
            for old in snaps[max(1, max_snapshots) :]:
                os.remove(os.path.join(SNAPSHOTS_DIR, old))
        except OSError:
            pass
        return payload
    except Exception:
        return None


def undo_snapshot(target: str = "latest", dry_run: bool = False) -> int:
    if not os.path.isdir(SNAPSHOTS_DIR):
        print("No worker git snapshots available yet.", file=sys.stderr)
        return 1

    target = target.strip() or "latest"
    snap_path = (
        os.path.join(SNAPSHOTS_DIR, "latest.json")
        if target == "latest"
        else os.path.join(SNAPSHOTS_DIR, f"{target}.json")
    )
    if not os.path.isfile(snap_path):
        for name in sorted(os.listdir(SNAPSHOTS_DIR), reverse=True):
            if name.startswith(target) and name.endswith(".json"):
                snap_path = os.path.join(SNAPSHOTS_DIR, name)
                break
    if not os.path.isfile(snap_path):
        print(f"Snapshot not found for '{target}'.", file=sys.stderr)
        return 1

    with open(snap_path, "r", encoding="utf-8") as fh:
        snap = json.load(fh)

    cwd = snap["cwd"]
    restore_ref = snap["restore_ref"]
    untracked_before = set(snap.get("untracked_before") or [])

    cur_untracked_res = subprocess.run(
        ["git", "ls-files", "--others", "--exclude-standard"],
        cwd=cwd,
        capture_output=True,
        text=True,
        timeout=3,
    )
    cur_untracked = (
        [line.strip() for line in cur_untracked_res.stdout.splitlines() if line.strip()]
        if cur_untracked_res.returncode == 0
        else []
    )
    new_untracked = [f for f in cur_untracked if f not in untracked_before]

    diff_res = subprocess.run(["git", "diff", "--name-only", restore_ref], cwd=cwd, capture_output=True, text=True, timeout=3)
    changed_tracked = [line.strip() for line in diff_res.stdout.splitlines() if line.strip()] if diff_res.returncode == 0 else []

    print(f"Snapshot: {snap['id']} | {snap.get('backend')}:{snap.get('model')} | {snap.get('task')} | cwd={cwd}")
    if dry_run:
        print(f"[dry-run] Would restore {len(changed_tracked)} tracked file(s): {', '.join(changed_tracked[:10]) or '(none)'}")
        print(f"[dry-run] Would delete {len(new_untracked)} new untracked file(s): {', '.join(new_untracked[:10]) or '(none)'}")
        return 0

    if changed_tracked:
        res = subprocess.run(["git", "checkout", restore_ref, "--", "."], cwd=cwd, capture_output=True, text=True, timeout=10)
        if res.returncode != 0:
            print(f"Error restoring tracked files: {res.stderr.strip()}", file=sys.stderr)
            return 1

    removed = 0
    for rel in new_untracked:
        full = os.path.abspath(os.path.join(cwd, rel))
        if full.startswith(os.path.abspath(cwd) + os.sep) and not rel.startswith(".git") and os.path.isfile(full):
            try:
                os.remove(full)
                removed += 1
            except OSError:
                pass

    print(f"✓ Reverted job {snap['id']}: restored {len(changed_tracked)} tracked file(s), removed {removed} new file(s).")
    return 0


# ---------------------------------------------------------------------------
# Isolated Git Worktree support (`--worktree`) for parallel conflict-free jobs
# ---------------------------------------------------------------------------

def get_git_toplevel(cwd: str) -> Optional[str]:
    try:
        res = subprocess.run(
            ["git", "rev-parse", "--show-toplevel"],
            cwd=cwd,
            capture_output=True,
            text=True,
            timeout=3,
        )
        if res.returncode == 0 and res.stdout.strip():
            return os.path.realpath(res.stdout.strip())
    except Exception:
        pass
    return None


def create_isolated_worktree(job_id: str, cwd: str, base_dir: Optional[str] = None) -> Tuple[str, str, str]:
    """Create a detached temporary git worktree for isolated execution.

    Returns (repo_root, worktree_root, worktree_cwd). Raises RuntimeError if not a git repo or add fails.
    """
    repo_root = get_git_toplevel(cwd)
    if not repo_root:
        raise RuntimeError(f"--worktree requires a git repository (cwd={cwd})")

    rel_sub = os.path.relpath(os.path.realpath(cwd), repo_root)
    wt_parent = base_dir or WORKTREES_DIR
    os.makedirs(wt_parent, exist_ok=True)
    wt_root = os.path.join(wt_parent, f"wt-{job_id}")

    res = subprocess.run(
        ["git", "worktree", "add", "--detach", wt_root, "HEAD"],
        cwd=repo_root,
        capture_output=True,
        text=True,
        timeout=20,
    )
    if res.returncode != 0:
        raise RuntimeError(f"git worktree add failed: {res.stderr.strip() or res.stdout.strip()}")

    wt_cwd = wt_root if rel_sub in (".", "") else os.path.join(wt_root, rel_sub)
    if not os.path.isdir(wt_cwd):
        wt_cwd = wt_root
    return repo_root, wt_root, wt_cwd


def apply_worktree_changes(repo_root: str, wt_root: str) -> Dict[str, Any]:
    """Apply tracked diffs and new untracked files from `wt_root` cleanly back into `repo_root`."""
    result: Dict[str, Any] = {
        "applied": False,
        "tracked_applied": False,
        "untracked_copied": [],
        "error": "",
    }
    try:
        diff_res = subprocess.run(
            ["git", "diff", "--binary", "HEAD"],
            cwd=wt_root,
            capture_output=True,
            timeout=15,
        )
        patch_bytes = diff_res.stdout if diff_res.returncode == 0 else b""

        untracked_res = subprocess.run(
            ["git", "ls-files", "--others", "--exclude-standard"],
            cwd=wt_root,
            capture_output=True,
            text=True,
            timeout=5,
        )
        untracked_files = (
            [ln.strip() for ln in untracked_res.stdout.splitlines() if ln.strip()]
            if untracked_res.returncode == 0
            else []
        )

        if not patch_bytes and not untracked_files:
            result["applied"] = True
            return result

        if patch_bytes:
            chk = subprocess.run(
                ["git", "apply", "--check", "--3way", "-"],
                cwd=repo_root,
                input=patch_bytes,
                capture_output=True,
                timeout=15,
            )
            if chk.returncode != 0:
                # Fallback check without --3way
                chk2 = subprocess.run(
                    ["git", "apply", "--check", "-"],
                    cwd=repo_root,
                    input=patch_bytes,
                    capture_output=True,
                    timeout=15,
                )
                if chk2.returncode != 0:
                    err = (chk.stderr or chk2.stderr).decode("utf-8", errors="replace").strip()
                    result["error"] = f"patch conflict against main workspace: {err}"
                    return result
                apply_cmd = ["git", "apply", "-"]
            else:
                apply_cmd = ["git", "apply", "--3way", "-"]

            app = subprocess.run(
                apply_cmd,
                cwd=repo_root,
                input=patch_bytes,
                capture_output=True,
                timeout=15,
            )
            if app.returncode != 0:
                result["error"] = app.stderr.decode("utf-8", errors="replace").strip()
                return result
            result["tracked_applied"] = True

        copied: List[str] = []
        abs_wt = os.path.abspath(wt_root)
        abs_repo = os.path.abspath(repo_root)
        for rel in untracked_files:
            src = os.path.abspath(os.path.join(wt_root, rel))
            dst = os.path.abspath(os.path.join(repo_root, rel))
            if not src.startswith(abs_wt + os.sep) or not dst.startswith(abs_repo + os.sep):
                continue
            if os.path.isfile(src):
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                shutil.copy2(src, dst)
                copied.append(rel)

        result["untracked_copied"] = copied
        result["applied"] = True
        return result
    except Exception as exc:
        result["error"] = str(exc)
        return result


def remove_isolated_worktree(repo_root: str, wt_root: str) -> bool:
    try:
        res = subprocess.run(
            ["git", "worktree", "remove", "--force", wt_root],
            cwd=repo_root,
            capture_output=True,
            text=True,
            timeout=15,
        )
        if res.returncode == 0:
            return True
    except Exception:
        pass
    try:
        if os.path.isdir(wt_root):
            shutil.rmtree(wt_root, ignore_errors=True)
        subprocess.run(["git", "worktree", "prune"], cwd=repo_root, capture_output=True, timeout=5)
        return not os.path.exists(wt_root)
    except Exception:
        return False


def list_managed_worktrees(base_dir: Optional[str] = None) -> List[Dict[str, str]]:
    wt_parent = base_dir or WORKTREES_DIR
    out: List[Dict[str, str]] = []
    if not os.path.isdir(wt_parent):
        return out
    for name in sorted(os.listdir(wt_parent)):
        p = os.path.join(wt_parent, name)
        if os.path.isdir(p):
            out.append({"name": name, "path": p})
    return out
