"""Fast, mtime-cached parser for Antigravity conversation transcript.jsonl."""

from __future__ import annotations
from collections import OrderedDict
import datetime
import hashlib
import json
import os
from typing import Any, Dict, List, Tuple

from .config import CACHE_DIR

MAX_TAIL_BYTES = 1_500_000  # Cap scan at 1.5MB so cold parse always finishes in <4ms


def _clean_arg_str(val: Any) -> str:
    if val is None:
        return ""
    s = str(val).strip()
    if len(s) >= 2 and s[0] == '"' and s[-1] == '"':
        s = s[1:-1]
    return s.replace('\\"', '"')


def _extract_tool_target(tname: str, args: Dict[str, Any]) -> str:
    if tname in ("read_file", "write_file", "edit_file"):
        p = _clean_arg_str(args.get("Path"))
        return os.path.basename(p) if p else ""
    if tname == "run_command":
        summary = _clean_arg_str(args.get("toolSummary"))
        if summary:
            return summary[:22]
        cmd = _clean_arg_str(args.get("CommandLine"))
        if cmd:
            first_word = cmd.strip().split()[0]
            return os.path.basename(first_word)[:18]
    if tname == "search_web":
        q = _clean_arg_str(args.get("query"))
        return (q[:18] + "…") if len(q) > 18 else q
    if tname == "invoke_subagent":
        return _clean_arg_str(args.get("Role")) or _clean_arg_str(args.get("TypeName"))
    return ""


def _compute_duration(start_iso: str | None) -> float | None:
    if not start_iso:
        return None
    try:
        dt = datetime.datetime.fromisoformat(start_iso.replace("Z", "+00:00"))
        now = datetime.datetime.now(datetime.timezone.utc)
        return max(0.0, (now - dt).total_seconds())
    except Exception:
        return None


def resolve_transcript_path(data: Dict[str, Any], conversation_id: str = "") -> str | None:
    """Resolve transcript.jsonl from payload fields or standard Antigravity brain directories."""
    raw_candidates: List[str] = []
    for k in ("transcript_path", "transcriptPath"):
        v = data.get(k)
        if isinstance(v, str) and v.strip():
            raw_candidates.append(os.path.expanduser(v.strip()))
    sess = data.get("session")
    if isinstance(sess, dict):
        for k in ("transcript_path", "transcriptPath"):
            v = sess.get(k)
            if isinstance(v, str) and v.strip():
                raw_candidates.append(os.path.expanduser(v.strip()))

    for cand in raw_candidates:
        if os.path.isfile(cand):
            return cand
        if os.path.isdir(cand):
            for sub in (".system_generated/logs/transcript.jsonl", "transcript.jsonl"):
                p = os.path.join(cand, sub)
                if os.path.isfile(p):
                    return p

    cid = (conversation_id or "").strip()
    if cid:
        for base in (
            os.path.expanduser("~/.gemini/antigravity-cli/brain"),
            os.path.expanduser("~/.gemini/antigravity/brain"),
            os.path.expanduser("~/.gemini/antigravity-ide/brain"),
        ):
            for sub in (".system_generated/logs/transcript.jsonl", "transcript.jsonl"):
                p = os.path.join(base, cid, sub)
                if os.path.isfile(p):
                    return p
    return None


def parse_transcript(transcript_path: str | None) -> Dict[str, Any]:
    empty: Dict[str, Any] = {
        "duration_seconds": None,
        "turn_count": 0,
        "tool_counts": [],       # List[Tuple[str, int]]
        "running_tools": [],     # List[Tuple[str, str]] -> (tool_name, target)
        "subagents": [],         # List[Dict[str, str]]
        "cache_hit_pct": None,   # float | None
        "total_tokens": 0,       # Cumulative main-model input + cache_read + output tokens
    }
    if not transcript_path or not os.path.isfile(transcript_path):
        return empty

    try:
        st = os.stat(transcript_path)
        size = st.st_size
        mtime_ns = st.st_mtime_ns
        if size == 0:
            return empty

        digest = hashlib.md5(transcript_path.encode("utf-8", errors="ignore")).hexdigest()[:12]
        cfile = os.path.join(CACHE_DIR, f"tx_{digest}.json")

        # Fast path: return cached parse when file size & mtime_ns are unchanged
        try:
            if os.path.isfile(cfile):
                with open(cfile, "r", encoding="utf-8") as cf:
                    cached = json.load(cf)
                if (
                    isinstance(cached, dict)
                    and cached.get("size") == size
                    and cached.get("mtime_ns") == mtime_ns
                ):
                    payload = cached["payload"]
                    payload["duration_seconds"] = _compute_duration(payload.get("start_iso"))
                    payload["tool_counts"] = [tuple(x) for x in payload.get("tool_counts", [])]
                    payload["running_tools"] = [tuple(x) for x in payload.get("running_tools", [])]
                    return payload
        except Exception:
            pass

        start_iso: str | None = None
        with open(transcript_path, "rb") as f:
            first_line = f.readline(4096).decode("utf-8", errors="ignore")
            if first_line:
                try:
                    first_obj = json.loads(first_line)
                    ts = first_obj.get("created_at")
                    if isinstance(ts, str) and ts:
                        start_iso = ts
                except Exception:
                    pass

            f.seek(max(0, size - MAX_TAIL_BYTES))
            chunk = f.read().decode("utf-8", errors="ignore")

        lines = chunk.splitlines()
        if size > MAX_TAIL_BYTES and lines:
            lines = lines[1:]

        counts: OrderedDict[str, int] = OrderedDict()
        subagents: List[Dict[str, str]] = []
        turn_count = 0
        last_planner_idx = -1
        last_planner_tools: List[Tuple[str, str]] = []
        generic_after_last_planner = 0
        latest_cache_pct = None
        total_tokens = 0

        for idx, line in enumerate(lines):
            if '"USER_INPUT"' in line:
                turn_count += 1

            has_tools = '"tool_calls"' in line
            is_planner = '"PLANNER_RESPONSE"' in line
            is_tail = idx >= len(lines) - 6
            if not has_tools and not is_planner and not is_tail:
                continue

            try:
                obj = json.loads(line)
            except Exception:
                continue

            step_type = obj.get("type")
            if step_type == "PLANNER_RESPONSE":
                in_tok = float(obj.get("input_tokens") or 0)
                cache_tok = float(obj.get("cache_read_tokens") or 0)
                out_tok = float(obj.get("output_tokens") or 0)
                total_tokens += int(in_tok + cache_tok + out_tok)
                if (in_tok + cache_tok) > 0:
                    latest_cache_pct = (cache_tok / (in_tok + cache_tok)) * 100.0

                tcalls = obj.get("tool_calls")
                if isinstance(tcalls, list) and tcalls:
                    last_planner_idx = idx
                    last_planner_tools = []
                    generic_after_last_planner = 0
                    for tc in tcalls:
                        if not isinstance(tc, dict):
                            continue
                        tname = str(tc.get("name") or "").strip()
                        if not tname:
                            continue
                        args = tc.get("args") if isinstance(tc.get("args"), dict) else {}
                        target = _extract_tool_target(tname, args)
                        counts[tname] = counts.get(tname, 0) + 1
                        last_planner_tools.append((tname, target))
                        if tname == "invoke_subagent":
                            role = _clean_arg_str(args.get("Role")) or _clean_arg_str(args.get("TypeName")) or "subagent"
                            stype = _clean_arg_str(args.get("TypeName"))
                            subagents.append({"role": role, "type": stype})
                else:
                    last_planner_idx = -1
                    last_planner_tools = []
            elif step_type == "GENERIC" and last_planner_idx >= 0:
                generic_after_last_planner += 1
            elif step_type in ("USER_INPUT", "SYSTEM_MESSAGE"):
                last_planner_idx = -1
                last_planner_tools = []

        running_tools: List[Tuple[str, str]] = []
        if last_planner_idx >= 0 and generic_after_last_planner < len(last_planner_tools):
            running_tools = last_planner_tools[generic_after_last_planner:]
            for rt_name, _ in running_tools:
                if rt_name in counts:
                    counts[rt_name] -= 1
                    if counts[rt_name] <= 0:
                        del counts[rt_name]

        # Sort completed tools by frequency descending so the heaviest tools stand out cleanly
        sorted_counts = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))

        payload = {
            "start_iso": start_iso,
            "duration_seconds": _compute_duration(start_iso),
            "turn_count": turn_count,
            "tool_counts": sorted_counts,
            "running_tools": running_tools,
            "subagents": subagents[-3:],
            "cache_hit_pct": latest_cache_pct,
            "total_tokens": total_tokens,
        }

        try:
            os.makedirs(CACHE_DIR, mode=0o700, exist_ok=True)
            with open(cfile, "w", encoding="utf-8") as cf:
                json.dump({"size": size, "mtime_ns": mtime_ns, "payload": payload}, cf)
        except Exception:
            pass

        return payload
    except Exception:
        return empty
