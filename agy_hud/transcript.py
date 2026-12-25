"""Fast, mtime-cached parser for Antigravity conversation transcript.jsonl."""

from __future__ import annotations
from collections import OrderedDict
import datetime
import hashlib
import json
import os
import re
from typing import Any, Dict, List, Tuple

from .config import CACHE_DIR

MAX_TAIL_BYTES = 1_500_000  # Cap scan at 1.5MB so cold parse always finishes in <4ms
TRANSCRIPT_CACHE_VERSION = 4
SESSION_IDLE_GAP_SEC = 7200.0  # Idle gap > 2h starts a new active session bout
_CREATED_AT_RE = re.compile(r'"created_at"\s*:\s*"([^"]+)"')
_SWARM_MEM_CACHE: Dict[str, Tuple[int, int, Any]] = {}


def _clean_arg_str(val: Any) -> str:
    if val is None:
        return ""
    s = str(val).strip()
    if len(s) >= 2 and s[0] == '"' and s[-1] == '"':
        s = s[1:-1]
    s = s.replace('\\"', '"').replace("\\r", " ").replace("\\n", " ").replace("\\t", " ")
    return re.sub(r"[\r\n\t\s]+", " ", s).strip()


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
    if tname == "exit_plan_mode":
        return "→ Executor"
    if tname == "swarm":
        act = _clean_arg_str(args.get("action"))
        nm = _clean_arg_str(args.get("name"))
        if act and nm:
            return f"{act} {nm}"[:22]
        return act[:22]
    if tname == "call_mcp_tool":
        srv = _clean_arg_str(args.get("ServerName"))
        tool = _clean_arg_str(args.get("ToolName"))
        if srv == "agy-fast_fast":
            srv = "fast"
        if srv and tool.startswith(f"{srv}_"):
            tool = tool[len(srv) + 1 :]
        if srv and tool:
            return f"{srv}:{tool}"[:22]
        return (tool or srv)[:22]
    if tname == "mcp_agy-fast_fast_apply_edits":
        edits = args.get("edits")
        if isinstance(edits, list) and edits and isinstance(edits[0], dict):
            b = os.path.basename(_clean_arg_str(edits[0].get("path")))
            if b:
                return f"{b} +{len(edits) - 1}" if len(edits) > 1 else b
        summary = _clean_arg_str(args.get("toolSummary"))
        return summary[:22] if summary else ""
    if tname in ("mcp_agy-fast_fast_quick_outline", "mcp_agy-fast_fast_read_slices"):
        items = args.get("paths") or args.get("outlines") or args.get("lineRanges") or args.get("slices")
        if isinstance(items, list) and items:
            first = items[0]
            raw_p = first.get("path") if isinstance(first, dict) else first
            clean_p = _clean_arg_str(raw_p).split(":", 1)[0]
            b = os.path.basename(clean_p)
            if b:
                return f"{b} +{len(items) - 1}" if len(items) > 1 else b
        summary = _clean_arg_str(args.get("toolSummary"))
        return summary[:22] if summary else ""
    summary = _clean_arg_str(args.get("toolSummary"))
    if summary:
        return summary[:22]
    raw_p = _clean_arg_str(args.get("path") or args.get("Path"))
    if raw_p:
        return os.path.basename(raw_p)[:22]
    return ""


def _iso_to_epoch(iso_str: str | None) -> float | None:
    if not iso_str:
        return None
    try:
        dt = datetime.datetime.fromisoformat(iso_str.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=datetime.timezone.utc)
        return dt.timestamp()
    except Exception:
        return None


def _compute_active_duration(
    bout_start_ts: float | None,
    last_step_ts: float | None,
    now_ts: float | None = None,
) -> float | None:
    """Compute active sitting duration, freezing when idle > 2h instead of showing calendar age."""
    if bout_start_ts is None:
        return None
    cur = datetime.datetime.now(datetime.timezone.utc).timestamp() if now_ts is None else float(now_ts)
    if last_step_ts is not None and (cur - last_step_ts) > SESSION_IDLE_GAP_SEC:
        return max(0.0, last_step_ts - bout_start_ts)
    return max(0.0, cur - bout_start_ts)


def _compute_duration(start_iso: str | None) -> float | None:
    ts = _iso_to_epoch(start_iso)
    return _compute_active_duration(ts, None)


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
        "latest_model": "",      # Latest PLANNER_RESPONSE model slug
        "orch_phase": "planner", # "planner" | "executor"
        "exited_plan_mode": False,
        "model_stats": {},       # Dict[slug, {"steps": int, "tokens": int}]
        "phase_stats": {"planner": {"steps": 0, "tokens": 0}, "executor": {"steps": 0, "tokens": 0}},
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
                    and cached.get("v") == TRANSCRIPT_CACHE_VERSION
                    and cached.get("size") == size
                    and cached.get("mtime_ns") == mtime_ns
                ):
                    payload = cached["payload"]
                    payload["duration_seconds"] = _compute_active_duration(
                        payload.get("bout_start_ts"), payload.get("last_step_ts")
                    )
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
        latest_model = ""
        orch_phase = "planner"
        exited_plan_mode = False
        model_stats: Dict[str, Dict[str, int]] = {}
        phase_stats: Dict[str, Dict[str, int]] = {
            "planner": {"steps": 0, "tokens": 0},
            "executor": {"steps": 0, "tokens": 0},
        }

        bout_start_ts = _iso_to_epoch(start_iso)
        last_step_ts = bout_start_ts

        for idx, line in enumerate(lines):
            m_ts = _CREATED_AT_RE.search(line)
            if m_ts:
                ts_val = _iso_to_epoch(m_ts.group(1))
                if ts_val is not None:
                    if bout_start_ts is None or (
                        last_step_ts is not None and (ts_val - last_step_ts) > SESSION_IDLE_GAP_SEC
                    ):
                        bout_start_ts = ts_val
                    if last_step_ts is None or ts_val >= last_step_ts:
                        last_step_ts = ts_val

            if '"USER_INPUT"' in line:
                turn_count += 1
                orch_phase = "planner"
                exited_plan_mode = False
                latest_model = ""
                last_planner_idx = -1
                last_planner_tools = []
            elif '"SYSTEM_MESSAGE"' in line and "[plan review]" in line:
                orch_phase = "planner"
                exited_plan_mode = False
                latest_model = ""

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
                step_phase = orch_phase
                m_slug = str(obj.get("model") or "").strip()
                if m_slug:
                    latest_model = m_slug
                exited_plan_mode = False
                in_tok = float(obj.get("input_tokens") or 0)
                cache_tok = float(obj.get("cache_read_tokens") or 0)
                out_tok = float(obj.get("output_tokens") or 0)
                step_tok = int(in_tok + cache_tok + out_tok)
                total_tokens += step_tok
                phase_stats[step_phase]["steps"] += 1
                phase_stats[step_phase]["tokens"] += step_tok
                if m_slug:
                    ms = model_stats.setdefault(m_slug, {"steps": 0, "tokens": 0})
                    ms["steps"] += 1
                    ms["tokens"] += step_tok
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
                        if tname == "exit_plan_mode":
                            orch_phase = "executor"
                            exited_plan_mode = True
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
            "bout_start_ts": bout_start_ts,
            "last_step_ts": last_step_ts,
            "duration_seconds": _compute_active_duration(bout_start_ts, last_step_ts),
            "turn_count": turn_count,
            "tool_counts": sorted_counts,
            "running_tools": running_tools,
            "subagents": subagents[-3:],
            "cache_hit_pct": latest_cache_pct,
            "total_tokens": total_tokens,
            "latest_model": latest_model,
            "orch_phase": orch_phase,
            "exited_plan_mode": exited_plan_mode,
            "model_stats": model_stats,
            "phase_stats": phase_stats,
        }

        try:
            os.makedirs(CACHE_DIR, mode=0o700, exist_ok=True)
            with open(cfile, "w", encoding="utf-8") as cf:
                json.dump({"v": TRANSCRIPT_CACHE_VERSION, "size": size, "mtime_ns": mtime_ns, "payload": payload}, cf)
        except Exception:
            pass

        return payload
    except Exception:
        return empty


def _member_transcript_is_waiting(tx_file: str) -> bool:
    """Fast tail check (<0.1ms) to infer whether a swarm worker turn has ended or parked in swarm_wait."""
    if not tx_file or not os.path.isfile(tx_file):
        return True
    try:
        sz = os.path.getsize(tx_file)
        if sz == 0:
            return True
        with open(tx_file, "rb") as fh:
            fh.seek(max(0, sz - 4096))
            chunk = fh.read().decode("utf-8", errors="ignore")
        lines = [ln for ln in chunk.splitlines() if ln.strip()]
        results = 0
        for raw in reversed(lines):
            try:
                step = json.loads(raw)
            except Exception:
                return False
            if not isinstance(step, dict):
                return False
            st = step.get("type")
            if st == "SYSTEM_MESSAGE" and not step.get("content"):
                continue
            if st == "GENERIC":
                results += 1
                continue
            if st != "PLANNER_RESPONSE":
                return False
            calls = step.get("tool_calls")
            if not isinstance(calls, list) or not calls:
                return results == 0
            has_wait = any(isinstance(c, dict) and c.get("name") == "swarm_wait" for c in calls)
            return has_wait and results >= len(calls)
    except Exception:
        return True
    return False


def get_swarm_status(
    data: Dict[str, Any],
    tx_path: str | None = None,
    conversation_id: str = "",
) -> Dict[str, Any] | None:
    """Read native Antigravity `/swarm` roster (`members.json`) for the active conversation."""
    swarm_dir = ""
    raw_dir = data.get("swarm_dir")
    if isinstance(raw_dir, str) and raw_dir.strip():
        swarm_dir = os.path.expanduser(raw_dir.strip())
    elif tx_path:
        swarm_dir = os.path.join(os.path.dirname(os.path.dirname(tx_path)), "swarm")
    elif conversation_id:
        cid = conversation_id.strip()
        for base in (
            os.path.expanduser("~/.gemini/antigravity-cli/brain"),
            os.path.expanduser("~/.gemini/antigravity/brain"),
            os.path.expanduser("~/.gemini/antigravity-ide/brain"),
        ):
            cand = os.path.join(base, cid, ".system_generated", "swarm")
            if os.path.isfile(os.path.join(cand, "members.json")):
                swarm_dir = cand
                break

    if not swarm_dir:
        return None
    members_file = os.path.join(swarm_dir, "members.json")
    if not os.path.isfile(members_file):
        return None

    try:
        st = os.stat(members_file)
        cached = _SWARM_MEM_CACHE.get(members_file)
        if cached and cached[0] == st.st_size and cached[1] == st.st_mtime_ns:
            roster = cached[2]
        else:
            with open(members_file, "r", encoding="utf-8") as fh:
                roster = json.load(fh)
            if not isinstance(roster, dict):
                return None
            _SWARM_MEM_CACHE[members_file] = (st.st_size, st.st_mtime_ns, roster)

        members = roster.get("members")
        if not isinstance(members, dict) or not members:
            return None

        brain_root = os.path.dirname(os.path.dirname(os.path.dirname(swarm_dir)))
        working_names: List[str] = []
        waiting_count = 0

        for name, info in members.items():
            if not isinstance(info, dict):
                continue
            role = str(info.get("role") or "").strip().lower()
            if name == "coordinator" or role == "coordinator" or bool(info.get("killed")):
                continue
            raw_st = str(info.get("state") or info.get("status") or "").strip().lower()
            if raw_st in ("working", "running", "active"):
                is_wait = False
            elif raw_st in ("waiting", "idle", "stopped", "paused"):
                is_wait = True
            else:
                m_conv = str(info.get("conversation_id") or "").strip()
                m_tx = (
                    os.path.join(brain_root, m_conv, ".system_generated", "logs", "transcript.jsonl")
                    if m_conv
                    else ""
                )
                is_wait = _member_transcript_is_waiting(m_tx)

            if is_wait:
                waiting_count += 1
            else:
                working_names.append(str(name))

        if not working_names and waiting_count == 0:
            return None
        return {
            "title": str(roster.get("title") or "").strip(),
            "working": working_names,
            "waiting": waiting_count,
        }
    except Exception:
        return None
