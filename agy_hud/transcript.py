"""Fast parser for Antigravity conversation transcript.jsonl."""

from __future__ import annotations
from collections import OrderedDict
import datetime
import json
import os
from typing import Any, Dict, List


MAX_TAIL_BYTES = 1_500_000  # Cap scan at 1.5MB so parsing always finishes in <4ms


def _clean_arg_str(val: Any) -> str:
    if val is None:
        return ""
    s = str(val).strip()
    if len(s) >= 2 and s[0] == '"' and s[-1] == '"':
        s = s[1:-1]
    return s


def parse_transcript(transcript_path: str | None) -> Dict[str, Any]:
    info: Dict[str, Any] = {
        "duration_seconds": None,
        "tool_counts": [],       # List[tuple[str, int]]
        "running_tools": [],     # List[str]
        "subagents": [],         # List[Dict[str, str]]
        "cache_hit_pct": None,   # float | None
    }
    if not transcript_path or not os.path.isfile(transcript_path):
        return info

    try:
        size = os.path.getsize(transcript_path)
        if size == 0:
            return info

        with open(transcript_path, "rb") as f:
            first_line = f.readline(4096).decode("utf-8", errors="ignore")
            if first_line:
                try:
                    first_obj = json.loads(first_line)
                    ts = first_obj.get("created_at")
                    if isinstance(ts, str) and ts:
                        dt = datetime.datetime.fromisoformat(ts.replace("Z", "+00:00"))
                        now = datetime.datetime.now(datetime.timezone.utc)
                        info["duration_seconds"] = max(0.0, (now - dt).total_seconds())
                except Exception:
                    pass

            f.seek(max(0, size - MAX_TAIL_BYTES))
            chunk = f.read().decode("utf-8", errors="ignore")

        lines = chunk.splitlines()
        if size > MAX_TAIL_BYTES and lines:
            lines = lines[1:]  # Drop potentially partial first line after seek

        counts: OrderedDict[str, int] = OrderedDict()
        subagents: List[Dict[str, str]] = []
        last_planner_idx = -1
        last_planner_tools: List[str] = []
        generic_after_last_planner = 0
        latest_cache_pct = None

        for idx, line in enumerate(lines):
            # Fast substring check avoids json.loads on huge tool-output lines
            has_tools = '"tool_calls"' in line
            is_tail = idx >= len(lines) - 6
            if not has_tools and not is_tail:
                continue

            try:
                obj = json.loads(line)
            except Exception:
                continue

            step_type = obj.get("type")
            if step_type == "PLANNER_RESPONSE":
                in_tok = float(obj.get("input_tokens") or 0)
                cache_tok = float(obj.get("cache_read_tokens") or 0)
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
                        counts[tname] = counts.get(tname, 0) + 1
                        last_planner_tools.append(tname)
                        if tname == "invoke_subagent":
                            args = tc.get("args") if isinstance(tc.get("args"), dict) else {}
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

        if last_planner_idx >= 0 and generic_after_last_planner < len(last_planner_tools):
            remaining = last_planner_tools[generic_after_last_planner:]
            info["running_tools"] = remaining
            # Decrement still-running tools from completed counts so they aren't double-counted
            for rt in remaining:
                if rt in counts:
                    counts[rt] -= 1
                    if counts[rt] <= 0:
                        del counts[rt]

        info["tool_counts"] = list(counts.items())
        info["subagents"] = subagents[-3:]
        info["cache_hit_pct"] = latest_cache_pct
    except Exception:
        pass

    return info
