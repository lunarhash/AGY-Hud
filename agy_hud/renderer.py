"""Core claude-hud style statusline renderer for AGY-Hud v1.1."""

from __future__ import annotations
import datetime
import os
import re
import unicodedata
from typing import Any, Dict, List, Optional, Tuple

from . import __version__
from .config import BAR_CHARS, CACHE_DIR, SEPARATORS, THEMES, load_agy_settings
from .devin_info import (
    extract_conversation_id,
    format_devin_compact_badge,
    format_devin_line,
    get_devin_workers,
    get_session_worker_mode,
    get_session_worker_savings,
)
from .git_info import get_git_status
from .reloader import record_active_session
from .transcript import get_swarm_status, parse_transcript, resolve_transcript_path
from .updater import check_for_update_cached, get_agy_version_status_cached

ANSI_RE = re.compile(r"\x1b\[[0-9;]*m|\x1b\]8;;.*?(?:\x07|\x1b\\)")

SMOOTH_BLOCKS = ["", "▏", "▎", "▍", "▌", "▋", "▊", "▉", "█"]
BRAILLE_STEPS = ["⣀", "⣄", "⣤", "⣦", "⣶", "⣷", "⣿"]

TOOL_DISPLAY_NAMES = {
    "read_file": "Read",
    "write_file": "Write",
    "edit_file": "Edit",
    "run_command": "Bash",
    "search_web": "Web",
    "invoke_subagent": "Agent",
    "define_subagent": "DefAgent",
    "manage_subagents": "Agents",
    "send_message": "Msg",
    "manage_task": "Task",
    "ask_question": "Ask",
    "run_workflow": "Workflow",
    "grep_search": "Grep",
    "find_by_name": "Find",
    "list_dir": "Ls",
    "exit_plan_mode": "PlanExit",
    "update_steps": "Steps",
    "schedule": "Cron",
    "swarm": "Swarm",
    "call_mcp_tool": "MCP",
    "list_resources": "MCPRes",
    "read_resource": "MCPRead",
    "mcp_agy-fast_fast_batch_search": "FastSearch",
    "mcp_agy-fast_fast_apply_edits": "FastEdit",
    "mcp_agy-fast_fast_run_checks": "FastCheck",
    "mcp_agy-fast_fast_quick_outline": "Outline",
    "mcp_agy-fast_fast_read_slices": "Slices",
}

GEMINI_TOKENS = {"gemini", "neon", "carbon", "helium", "hydrogen", "argon", "flash", "pro"}
EFFORT_ABBR = {"low": "L", "medium": "M", "high": "H", "xhigh": "XH", "max": "MAX"}
TINY_MODEL_MAP = {
    "carbon": "C",
    "neon": "N",
    "helium": "He",
    "hydrogen": "Hy",
    "argon": "Ar",
    "flash": "Fl",
    "pro": "P",
    "opus": "Op",
    "sonnet": "So",
    "haiku": "Ha",
}


def short_tool_name(name: str) -> str:
    if name in TOOL_DISPLAY_NAMES:
        return TOOL_DISPLAY_NAMES[name]
    if name.startswith("mcp_"):
        rest = name[4:]
        if rest.startswith("agy-fast_fast_"):
            sub = rest[len("agy-fast_fast_") :]
            return "Fast" + "".join(w.capitalize() for w in sub.split("_") if w)
        if "_" in rest:
            srv, tool = rest.split("_", 1)
            if tool.startswith(f"{srv}_"):
                tool = tool[len(srv) + 1 :]
            if len(tool) > 14:
                tool = tool[:13] + "…"
            return f"{srv}:{tool}"
        return rest[:16]
    return name


def parse_model_spec(raw: str, default_effort: str = "") -> Dict[str, str]:
    text = (raw or "").strip()
    effort = (default_effort or "").strip().lower()
    if effort == "extra":
        effort = "xhigh"

    m_paren = re.search(r"\s*\((low|medium|high|xhigh|extra|max)\)\s*$", text, flags=re.IGNORECASE)
    if m_paren:
        eff_found = m_paren.group(1).lower()
        effort = "xhigh" if eff_found == "extra" else eff_found
        text = text[: m_paren.start()].strip()
    elif " " not in text and "-" in text:
        m_slug = re.search(r"-(low|medium|high|xhigh|extra|max)$", text, flags=re.IGNORECASE)
        if m_slug:
            eff_found = m_slug.group(1).lower()
            effort = "xhigh" if eff_found == "extra" else eff_found
            text = text[: m_slug.start()].strip()
        text = " ".join(w.capitalize() for w in text.split("-") if w)

    full = text or "Gemini"
    short = re.sub(r"^(?:Gemini(?:\s+\d+(?:\.\d+)?)?|Claude)\s+", "", full, flags=re.IGNORECASE).strip() or full
    toks = re.findall(r"[a-zA-Z]+", short.lower())
    tiny = TINY_MODEL_MAP.get(toks[0], short[:2]) if toks else short[:2]
    return {"full": full, "short": short, "tiny": tiny, "effort": effort}


def resolve_orchestrator(
    data: Dict[str, Any],
    raw_model_name: str,
    raw_model_id: str,
    tx_info: Dict[str, Any],
) -> Dict[str, Any] | None:
    if "orchestrator" not in raw_model_name.lower() and "orchestrator" not in raw_model_id.lower():
        return None

    orch_obj = data.get("orchestrator") if isinstance(data.get("orchestrator"), dict) else None
    if not orch_obj:
        sdata = load_agy_settings()
        orch_obj = sdata.get("orchestrator") if isinstance(sdata.get("orchestrator"), dict) else {}

    hint_planner = ""
    m_hint = re.search(r"\(([^)]+)\)", raw_model_name)
    if m_hint:
        h = m_hint.group(1).strip()
        if h.lower() not in ("low", "medium", "high", "xhigh", "extra", "max"):
            if " " in h or "gemini" in h.lower() or "claude" in h.lower():
                hint_planner = h
            elif h.lower() in GEMINI_TOKENS:
                hint_planner = f"Gemini {h}"
            else:
                hint_planner = h

    planner_raw = str(orch_obj.get("planner") or "").strip() or hint_planner or "Gemini Neon"
    executor_raw = str(orch_obj.get("executor") or "").strip() or "Gemini Helium"
    p_spec = parse_model_spec(planner_raw)
    e_spec = parse_model_spec(executor_raw)

    active_role = "planner"
    if tx_info.get("exited_plan_mode"):
        active_role = "executor"
    elif tx_info.get("latest_model"):
        m_low = str(tx_info["latest_model"]).lower()
        m_toks = set(re.findall(r"[a-z0-9]+", m_low))
        p_key = p_spec["short"].lower().split()[0]
        e_key = e_spec["short"].lower().split()[0]
        p_match = p_key in m_toks or p_key in m_low
        e_match = e_key in m_toks or e_key in m_low
        if p_match and not e_match:
            active_role = "planner"
        elif e_match and not p_match:
            active_role = "executor"
        elif p_spec["effort"] != e_spec["effort"]:
            if e_spec["effort"] and e_spec["effort"] in m_toks:
                active_role = "executor"
            elif p_spec["effort"] and p_spec["effort"] in m_toks:
                active_role = "planner"
            else:
                active_role = str(tx_info.get("orch_phase") or "planner")
        else:
            active_role = str(tx_info.get("orch_phase") or "planner")
    elif tx_info.get("orch_phase") in ("planner", "executor"):
        active_role = str(tx_info["orch_phase"])

    return {"planner": p_spec, "executor": e_spec, "active": active_role}


def compute_orch_split(
    orch_info: Dict[str, Any], tx_info: Dict[str, Any]
) -> Tuple[int, int, Optional[int]]:
    """Compute (planner_steps, executor_steps, executor_token_pct) for Orchestrator sessions."""
    p_key = orch_info["planner"]["short"].lower().split()[0]
    e_key = orch_info["executor"]["short"].lower().split()[0]
    m_stats = tx_info.get("model_stats")
    p_steps = 0
    e_steps = 0
    p_tok = 0
    e_tok = 0

    if isinstance(m_stats, dict) and m_stats and p_key != e_key:
        for slug, st in m_stats.items():
            if not isinstance(st, dict):
                continue
            s_low = str(slug).lower()
            s_toks = set(re.findall(r"[a-z0-9]+", s_low))
            steps = int(st.get("steps") or 0)
            toks = int(st.get("tokens") or 0)
            p_hit = p_key in s_toks or p_key in s_low
            e_hit = e_key in s_toks or e_key in s_low
            if p_hit and not e_hit:
                p_steps += steps
                p_tok += toks
            elif e_hit and not p_hit:
                e_steps += steps
                e_tok += toks

    if (p_steps + e_steps) == 0:
        ph = tx_info.get("phase_stats")
        if isinstance(ph, dict):
            p_obj = ph.get("planner") if isinstance(ph.get("planner"), dict) else {}
            e_obj = ph.get("executor") if isinstance(ph.get("executor"), dict) else {}
            p_steps = int(p_obj.get("steps") or 0)
            e_steps = int(e_obj.get("steps") or 0)
            p_tok = int(p_obj.get("tokens") or 0)
            e_tok = int(e_obj.get("tokens") or 0)

    exec_pct: Optional[int] = None
    if e_steps > 0 and (p_tok + e_tok) > 0:
        exec_pct = int(round((e_tok / (p_tok + e_tok)) * 100.0))
    return p_steps, e_steps, exec_pct


I18N = {
    "en": {
        "ctx_long": "Context",
        "ctx_short": "Ctx",
        "5h": "5h",
        "24h": "24h",
        "7d": "7d",
        "30d": "30d",
        "wtu_7d": "WTU(7d)",
        "quota": "Quota",
        "left": "left",
        "used": "used",
        "task": "task",
        "tasks": "tasks",
        "cache": "cache",
        "turns": "turns",
        "saved": "saved",
        "approve": "Approve",
    },
    "zh": {
        "ctx_long": "上下文",
        "ctx_short": "上下文",
        "5h": "5h额度",
        "24h": "日额度",
        "7d": "周额度",
        "30d": "月额度",
        "wtu_7d": "WTU周额度",
        "quota": "额度",
        "left": "剩余",
        "used": "已用",
        "task": "任务",
        "tasks": "任务",
        "cache": "缓存",
        "turns": "轮",
        "saved": "省",
        "approve": "待确认",
    },
    "zh-tw": {
        "ctx_long": "上下文",
        "ctx_short": "上下文",
        "5h": "5h額度",
        "24h": "日額度",
        "7d": "週額度",
        "30d": "月額度",
        "wtu_7d": "WTU週額度",
        "quota": "額度",
        "left": "剩餘",
        "used": "已用",
        "task": "任務",
        "tasks": "任務",
        "cache": "快取",
        "turns": "輪",
        "saved": "省",
        "approve": "待確認",
    },
    "ja": {
        "ctx_long": "コンテキスト",
        "ctx_short": "Ctx",
        "5h": "5h枠",
        "24h": "日次枠",
        "7d": "週間枠",
        "30d": "月間枠",
        "wtu_7d": "WTU週間",
        "quota": "上限",
        "left": "残り",
        "used": "使用",
        "task": "タスク",
        "tasks": "タスク",
        "cache": "キャッシュ",
        "turns": "ターン",
        "saved": "節約",
        "approve": "承認待ち",
    },
    "ko": {
        "ctx_long": "컨텍스트",
        "ctx_short": "Ctx",
        "5h": "5시간",
        "24h": "일간",
        "7d": "주간",
        "30d": "월간",
        "wtu_7d": "WTU주간",
        "quota": "한도",
        "left": "남음",
        "used": "사용",
        "task": "작업",
        "tasks": "작업",
        "cache": "캐시",
        "turns": "턴",
        "saved": "절약",
        "approve": "승인대기",
    },
    "es": {
        "ctx_long": "Contexto",
        "ctx_short": "Ctx",
        "5h": "5h",
        "24h": "24h",
        "7d": "7d",
        "30d": "30d",
        "wtu_7d": "WTU(7d)",
        "quota": "Cuota",
        "left": "disp.",
        "used": "usado",
        "task": "tarea",
        "tasks": "tareas",
        "cache": "caché",
        "turns": "turnos",
        "saved": "ahorrado",
        "approve": "Aprobar",
    },
    "ru": {
        "ctx_long": "Контекст",
        "ctx_short": "Ctx",
        "5h": "5ч",
        "24h": "24ч",
        "7d": "7дн",
        "30d": "30дн",
        "wtu_7d": "WTU(7дн)",
        "quota": "Лимит",
        "left": "ост.",
        "used": "исп.",
        "task": "задача",
        "tasks": "задач",
        "cache": "кэш",
        "turns": "ходов",
        "saved": "экон.",
        "approve": "Подтв.",
    },
}

LANG_ALIASES = {
    "zh-cn": "zh",
    "zh_cn": "zh",
    "chs": "zh",
    "zh-tw": "zh-tw",
    "zh_tw": "zh-tw",
    "zh-hk": "zh-tw",
    "cht": "zh-tw",
    "tc": "zh-tw",
}


def display_width(text: str) -> int:
    clean = ANSI_RE.sub("", text)
    w = 0
    for ch in clean:
        if unicodedata.east_asian_width(ch) in ("W", "F"):
            w += 2
        else:
            w += 1
    return w


def truncate_display_width(text: str, max_cols: int) -> str:
    if max_cols <= 2 or display_width(text) <= max_cols:
        return text
    cols = 0
    out: List[str] = []
    for ch in text:
        cw = 2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1
        if cols + cw > max_cols - 1:
            return "".join(out).rstrip() + "…"
        out.append(ch)
        cols += cw
    return "".join(out)


def clean_subagent_label(sub: Dict[str, Any], max_cols: int = 24) -> str:
    """Extract a guaranteed single-line, compact label from native/transcript subagent records.

    Handles upstream agy v1.6.4 payloads where `subagents[].role` can contain the full
    multi-line prompt text while `name` carries the short role title.
    """
    raw_role = str(sub.get("role") or "")
    raw_name = str(sub.get("name") or "")

    def _first_line(s: str) -> str:
        s = s.replace("\\r", "\n").replace("\\n", "\n").replace("\\t", " ")
        first = next((ln.strip() for ln in s.splitlines() if ln.strip()), "")
        first = first.replace("`", "")
        return re.sub(r"\s+", " ", first).strip()

    c_role = _first_line(raw_role)
    c_name = _first_line(raw_name)
    role_is_prompt = ("\n" in raw_role) or ("\r" in raw_role) or ("\\n" in raw_role) or (len(raw_role.strip()) > 42)

    if role_is_prompt:
        if c_name and c_name.lower() not in ("self", "research", "subagent", "agent"):
            chosen = c_name
        else:
            chosen = c_role or c_name or "agent"
    else:
        chosen = c_role or c_name or "agent"

    return truncate_display_width(chosen, max_cols)


def make_bar(
    pct: float,
    color: str,
    palette: Dict[str, str],
    width: int = 10,
    style: str = "smooth",
    cap_99: bool = False,
    pace_pct: float | None = None,
) -> str:
    pct = max(0.0, min(100.0, pct))
    rst = palette["reset"]
    dim = palette["dim"]
    warn = palette["warn"]

    pace_idx: int | None = None
    if pace_pct is not None and 0.0 < pace_pct < 100.0:
        pace_idx = min(width - 1, max(0, int(round((pace_pct / 100.0) * (width - 1)))))

    # High-resolution smooth 1/8th fractional block bar
    if style == "smooth":
        exact_cells = (pct / 100.0) * width
        if cap_99 and 96.0 <= pct < 99.6:
            full_cells = width - 1
            eighth = 5
        else:
            total_eighths = int(round(exact_cells * 8))
            if cap_99 and pct < 99.6 and total_eighths >= width * 8:
                total_eighths = width * 8 - 2
            elif 0.05 < pct and total_eighths == 0:
                total_eighths = 1
            full_cells = total_eighths // 8
            eighth = total_eighths % 8

        cells: List[str] = []
        for i in range(width):
            if i < full_cells:
                cells.append(f"{color}█{rst}")
            elif i == full_cells and eighth > 0:
                cells.append(f"{color}{SMOOTH_BLOCKS[eighth]}{rst}")
            elif pace_idx is not None and i == pace_idx:
                cells.append(f"{warn}│{rst}")
            else:
                cells.append(f"{dim}░{rst}")
        return "".join(cells)

    # High-resolution Braille bar
    if style == "braille":
        exact_cells = (pct / 100.0) * width
        steps_per_cell = len(BRAILLE_STEPS) - 1  # 6 sub-steps
        total_steps = int(round(exact_cells * steps_per_cell))
        if cap_99 and pct < 99.5 and total_steps >= width * steps_per_cell:
            total_steps = width * steps_per_cell - 1
        elif 0.05 < pct and total_steps == 0:
            total_steps = 1
        full_cells = total_steps // steps_per_cell
        rem_step = total_steps % steps_per_cell

        cells = []
        for i in range(width):
            if i < full_cells:
                cells.append(f"{color}⣿{rst}")
            elif i == full_cells and rem_step > 0:
                cells.append(f"{color}{BRAILLE_STEPS[rem_step]}{rst}")
            elif pace_idx is not None and i == pace_idx:
                cells.append(f"{warn}⡇{rst}")
            else:
                cells.append(f"{dim}⣀{rst}")
        return "".join(cells)

    # Discrete cell styles: block, dot, line, shaded
    fill_ch, empty_ch = BAR_CHARS.get(style, BAR_CHARS["block"])
    if cap_99 and 88.0 <= pct < 99.5:
        filled = width - 1
    elif cap_99 and 0.05 < pct < (100.0 / width / 2.0):
        filled = 1
    else:
        filled = int(round((pct / 100.0) * width))
    filled = max(0, min(width, filled))

    cells = []
    for i in range(width):
        if i < filled:
            cells.append(f"{color}{fill_ch}{rst}")
        elif pace_idx is not None and i == pace_idx:
            cells.append(f"{warn}│{rst}")
        else:
            cells.append(f"{dim}{empty_ch}{rst}")
    return "".join(cells)


def fmt_tokens(n: float) -> str:
    if n >= 999_500:
        val = n / 1_048_576.0 if abs(n - 1_048_576) < 60_000 else n / 1_000_000.0
        return f"{val:.0f}M" if abs(val - round(val)) < 0.05 else f"{val:.1f}M"
    if n >= 1_000:
        return f"{int(round(n / 1_000.0))}k"
    return str(int(n))


def fmt_duration(seconds: float, compact: bool = False) -> str:
    sec = int(max(0, seconds))
    sp = "" if compact else " "
    if sec < 60:
        return f"{sec}s" if sec > 0 and not compact else "<1m"
    if sec < 3600:
        return f"{sec // 60}m"
    if sec < 86400:
        h = sec // 3600
        m = (sec % 3600) // 60
        return f"{h}h{sp}{m}m" if m > 0 else f"{h}h"
    d = sec // 86400
    h = (sec % 86400) // 3600
    return f"{d}d{sp}{h}h" if h > 0 else f"{d}d"


def shorten_path(path: str, levels: int = 2) -> str:
    if not path:
        return "~"
    levels = max(1, int(levels))
    home = os.path.expanduser("~")
    if path == home:
        return "~"
    if path.startswith(home + os.sep):
        rel = path[len(home) + 1 :]
        parts = [p for p in rel.split(os.sep) if p]
        if len(parts) <= levels:
            return "~/" + "/".join(parts)
        return "~/…/" + "/".join(parts[-levels:])
    parts = [p for p in path.split(os.sep) if p]
    if len(parts) <= levels:
        return path
    return "/…/" + "/".join(parts[-levels:])


def parse_reset_seconds(info: Dict[str, Any]) -> float | None:
    sec = info.get("reset_in_seconds")
    if isinstance(sec, (int, float)) and sec >= 0:
        return float(sec)
    ts = info.get("reset_time")
    if isinstance(ts, str) and ts:
        try:
            dt = datetime.datetime.fromisoformat(ts.replace("Z", "+00:00"))
            now = datetime.datetime.now(datetime.timezone.utc)
            return max(0.0, (dt - now).total_seconds())
        except Exception:
            return None
    return None


def window_total_seconds(key: str) -> float | None:
    k = key.lower()
    if "5h" in k or "5hr" in k or "hourly" in k:
        return 5 * 3600.0
    if "daily" in k or "24h" in k or "1d" in k:
        return 24 * 3600.0
    if "weekly" in k or "7d" in k or "week" in k:
        return 7 * 86400.0
    return None


def bucket_label(key: str, lang: str, show_provider_prefix: bool) -> str:
    tr = I18N.get(lang, I18N["en"])
    k = key.lower()
    prefix = ""
    if show_provider_prefix:
        if k.startswith("3p"):
            prefix = "3p "
        elif k.startswith("gemini"):
            prefix = "Gem "

    if "5h" in k or "5hr" in k or "hourly" in k:
        return f"{prefix}{tr['5h']}"
    if "daily" in k or "24h" in k or "1d" in k:
        return f"{prefix}{tr['24h']}"
    if "weekly" in k or "7d" in k or "week" in k:
        if "wtu" in k:
            return tr["wtu_7d"]
        return f"{prefix}{tr['7d']}"
    if "monthly" in k or "30d" in k:
        return f"{prefix}{tr['30d']}"
    cleaned = k.replace("-", " ").replace("_", " ").strip()
    return cleaned.title() if len(cleaned) <= 10 else tr["quota"]


def select_quota_buckets(
    quota_obj: Any,
    model_name: str,
    windows_filter: str,
    orch_info: Dict[str, Any] | None = None,
) -> Tuple[List[Tuple[str, float, float | None]], bool]:
    if not isinstance(quota_obj, dict) or not quota_obj:
        return [], False

    if orch_info:
        active_role = str(orch_info.get("active") or "planner")
        standby_role = "executor" if active_role == "planner" else "planner"
        active_tokens = set(re.findall(r"[a-z0-9]+", orch_info[active_role]["full"].lower()))
        standby_tokens = set(re.findall(r"[a-z0-9]+", orch_info[standby_role]["full"].lower()))
        is_gemini = bool(active_tokens & GEMINI_TOKENS)
        model_tokens = active_tokens | (
            standby_tokens if bool(standby_tokens & GEMINI_TOKENS) == is_gemini else set()
        )
    else:
        model_low = model_name.lower()
        model_tokens = set(re.findall(r"[a-z0-9]+", model_low))
        is_gemini = bool(model_tokens & GEMINI_TOKENS)
    win_mode = str(windows_filter or "both").lower()

    parsed: List[Tuple[str, float, float | None]] = []
    for key, info in quota_obj.items():
        if not isinstance(info, dict):
            continue
        rem_pct = None
        if "remaining_fraction" in info and info["remaining_fraction"] is not None:
            val = float(info["remaining_fraction"])
            rem_pct = val if val > 1.0001 else val * 100.0
        elif "remaining_percentage" in info and info["remaining_percentage"] is not None:
            rem_pct = float(info["remaining_percentage"])
        elif "reset_time" in info or "reset_in_seconds" in info:
            rem_pct = 0.0

        if rem_pct is None:
            continue

        rem_pct = max(0.0, min(100.0, rem_pct))
        reset_sec = parse_reset_seconds(info)
        parsed.append((key, rem_pct, reset_sec))

    if not parsed:
        return [], False

    if win_mode == "all":
        relevant = parsed
        show_prefix = True
    else:
        relevant = []
        for key, rem_pct, reset_sec in parsed:
            k_low = key.lower()
            key_tokens = set(re.findall(r"[a-z0-9]+", k_low))
            if is_gemini:
                if k_low.startswith("3p") or any(x in key_tokens for x in ("claude", "gpt")):
                    continue
                sub_models = key_tokens & {"argon", "carbon", "flash", "lite", "pro"}
                if sub_models and not sub_models.issubset(model_tokens):
                    continue
                relevant.append((key, rem_pct, reset_sec))
            else:
                if k_low.startswith("gemini"):
                    continue
                relevant.append((key, rem_pct, reset_sec))

        if not relevant:
            relevant = parsed
        show_prefix = not is_gemini

        if win_mode == "5h":
            filtered = [x for x in relevant if "5h" in x[0].lower() or "hourly" in x[0].lower()]
            if filtered:
                relevant = filtered
        elif win_mode in ("7d", "weekly"):
            filtered = [x for x in relevant if "weekly" in x[0].lower() or "7d" in x[0].lower()]
            if filtered:
                relevant = filtered

    def sort_key(item: Tuple[str, float, float | None]):
        key, _, reset_sec = item
        k_low = key.lower()
        prov_order = 0 if k_low.startswith("gemini") else 1
        if "5h" in k_low or "hourly" in k_low:
            win_order = 0
        elif "daily" in k_low or "24h" in k_low:
            win_order = 1
        elif "weekly" in k_low or "7d" in k_low:
            win_order = 2
        else:
            win_order = 3
        return (prov_order if win_mode == "all" else 0, win_order, reset_sec if reset_sec is not None else 1e12, key)

    relevant.sort(key=sort_key)
    return relevant, show_prefix


def format_pct(val: float) -> str:
    if val >= 99.95:
        return "100%"
    if 0.0 < val <= 0.04:
        return "<0.1%"
    if val >= 10.0 and abs(val - round(val)) < 0.05:
        return f"{val:.0f}%"
    return f"{val:.1f}%"


def render_hud(data: Dict[str, Any], cfg: Dict[str, Any]) -> str:
    theme_name = str(cfg.get("theme") or "default")
    pal = THEMES.get(theme_name, THEMES["default"])
    rst = pal["reset"]
    bold = pal["bold"]
    dim = pal["dim"]
    lbl = pal["label"]
    acc = pal["accent"]
    sec = pal["secondary"]
    path_col = pal["path"]
    ok = pal["ok"]
    warn = pal["warn"]
    crit = pal["crit"]

    sep_char = SEPARATORS.get(str(cfg.get("separatorStyle") or "bar"), "│")
    sep = f" {dim}{sep_char}{rst} "
    dot_sep = f" {dim}·{rst} "

    raw_lang = str(cfg.get("language") or "en").lower()
    lang = LANG_ALIASES.get(raw_lang, raw_lang)
    tr = I18N.get(lang, I18N["en"])
    disp = cfg.get("display") if isinstance(cfg.get("display"), dict) else {}
    git_cfg = cfg.get("gitStatus") if isinstance(cfg.get("gitStatus"), dict) else {}
    q_cfg = cfg.get("quota") if isinstance(cfg.get("quota"), dict) else {}

    term_width = int(data.get("terminal_width") or 100)
    layout = str(cfg.get("lineLayout") or "auto").lower()
    wide = term_width >= 114

    raw_bw = cfg.get("barWidth", "auto")
    if isinstance(raw_bw, int) and 4 <= raw_bw <= 24:
        bar_width = raw_bw
    else:
        bar_width = 10 if wide else 8
    bar_style = str(cfg.get("barStyle") or "smooth")

    # Parse model & effort
    model_obj = data.get("model")
    raw_model_name = "Gemini"
    raw_model_id = ""
    effort = ""
    if isinstance(model_obj, dict):
        raw_model_name = str(model_obj.get("display_name") or model_obj.get("id") or "Gemini")
        raw_model_id = str(model_obj.get("id") or "")
        effort = str(model_obj.get("effort") or "").strip().lower()
    elif isinstance(model_obj, str) and model_obj:
        raw_model_name = model_obj
        raw_model_id = model_obj

    if effort == "extra":
        effort = "xhigh"

    is_orchestrator = ("orchestrator" in raw_model_name.lower()) or ("orchestrator" in raw_model_id.lower())
    model_name = raw_model_name
    m_paren = re.search(r"\s*\((low|medium|high|xhigh|extra|max)\)\s*$", model_name, flags=re.IGNORECASE)
    if m_paren:
        if not effort:
            eff_p = m_paren.group(1).lower()
            effort = "xhigh" if eff_p == "extra" else eff_p
        model_name = model_name[: m_paren.start()].strip()

    # Pre-parse native context_window.current_usage for zero-I/O cache hit % & 200k detection
    cw = data.get("context_window") if isinstance(data.get("context_window"), dict) else {}
    cu = cw.get("current_usage") if isinstance(cw.get("current_usage"), dict) else None
    native_cache_pct: float | None = None
    cu_total_in = 0.0
    if cu:
        cu_in = float(cu.get("input_tokens") or 0) + float(cu.get("cache_creation_input_tokens") or 0)
        cu_cache = float(cu.get("cache_read_input_tokens") or 0)
        cu_total_in = cu_in + cu_cache
        if cu_total_in > 0:
            native_cache_pct = (cu_cache / cu_total_in) * 100.0

    # Optional worker savings, live running tokens & per-session mode lookup (<0.1ms)
    ws_obj = data.get("workspace") if isinstance(data.get("workspace"), dict) else {}
    hud_cwd = str(ws_obj.get("current_dir") or data.get("cwd") or "")
    hud_conv_id = extract_conversation_id(data)
    worker_scope = str(disp.get("workerScope") or "session")
    session_wmode = get_session_worker_mode(CACHE_DIR, conversation_id=hud_conv_id)
    w_mode_pre = str(session_wmode.get("mode") or "auto")
    w_pin_pre = str(session_wmode.get("model") or session_wmode.get("backend") or "")
    session_opt_in = w_mode_pre == "heavy" or bool(w_pin_pre) or bool(session_wmode.get("explicit_on"))
    show_devin_eff = bool(disp.get("showDevin", False)) or session_opt_in
    show_savings_eff = bool(disp.get("showSavings", False)) or session_opt_in
    devin_workers = (
        get_devin_workers(CACHE_DIR, conversation_id=hud_conv_id, cwd=hud_cwd, scope=worker_scope)
        if show_devin_eff
        else []
    )
    worker_savings = (
        get_session_worker_savings(CACHE_DIR, conversation_id=hud_conv_id, cwd=hud_cwd, scope=worker_scope)
        if show_savings_eff
        else {"jobs": 0, "saved_tokens": 0, "saved_turns": 0}
    )
    live_running_tokens = sum(
        int(w.get("live_tokens") or 0) for w in devin_workers if w.get("status") == "running"
    )
    saved_tokens = int(worker_savings.get("saved_tokens") or 0) + live_running_tokens

    # Optional transcript inspection (cached by size & mtime_ns)
    agent_state = str(data.get("agent_state") or "idle").strip().lower()
    is_working = bool(agent_state and agent_state != "idle")
    show_tools_cfg = disp.get("showTools", "working")
    want_tools = (show_tools_cfg is True) or (show_tools_cfg == "working" and is_working)
    has_native_subagents = isinstance(data.get("subagents"), list)
    need_transcript = bool(
        is_orchestrator
        or want_tools
        or saved_tokens > 0
        or (disp.get("showAgents", True) and not has_native_subagents)
        or disp.get("showDuration", False)
        or (disp.get("showCache", False) and native_cache_pct is None)
        or disp.get("showTurns", False)
    )
    tx_path = resolve_transcript_path(data, hud_conv_id) if need_transcript else None
    tx_info = (
        parse_transcript(tx_path)
        if need_transcript
        else {
            "duration_seconds": None,
            "turn_count": 0,
            "tool_counts": [],
            "running_tools": [],
            "subagents": [],
            "cache_hit_pct": None,
            "total_tokens": 0,
            "latest_model": "",
            "orch_phase": "planner",
            "exited_plan_mode": False,
            "model_stats": {},
            "phase_stats": {"planner": {"steps": 0, "tokens": 0}, "executor": {"steps": 0, "tokens": 0}},
        }
    )
    orch_info = resolve_orchestrator(data, raw_model_name, raw_model_id, tx_info) if is_orchestrator else None

    # --- Line 1: Model / Mode / Path / Session Telemetry ---
    line1_parts: List[str] = []

    raw_agy_ver = str(data.get("version") or "").strip().lstrip("vV")
    if hud_conv_id:
        record_active_session(CACHE_DIR, hud_conv_id, hud_cwd, version=raw_agy_ver)

    agy_vstat = (
        get_agy_version_status_cached(
            CACHE_DIR,
            raw_agy_ver,
            enabled=bool(disp.get("checkAgyUpdates", True)),
        )
        if raw_agy_ver
        else {"newer": None, "disk_ready": False}
    )
    newer_agy = agy_vstat.get("newer")
    agy_disk_ready = bool(agy_vstat.get("disk_ready"))

    model_part_idx: Optional[int] = None
    model_no_tier: Optional[str] = None
    model_ultra_short: str = ""
    if disp.get("showModel", True):
        tier_str = ""
        if disp.get("showTier", True):
            raw_tier = str(data.get("plan_tier") or "").strip()
            tier = re.sub(r"^Google\s+AI\s+", "", raw_tier, flags=re.IGNORECASE).strip()
            if tier:
                tier_str = f" {sec}{tier}{rst}"
        ver_str = ""
        ver_keep_narrow = ""
        if disp.get("showVersion", False) and raw_agy_ver:
            if newer_agy and agy_disk_ready:
                ver_str = f" {acc}v{raw_agy_ver}↻{newer_agy}{rst}"
                ver_keep_narrow = ver_str
            elif newer_agy:
                ver_str = f" {warn}v{raw_agy_ver}→{newer_agy}{rst}"
                ver_keep_narrow = ver_str
            else:
                ver_str = f" {dim}v{raw_agy_ver}{rst}"

        model_part_idx = len(line1_parts)
        if orch_info:
            p_spec = orch_info["planner"]
            e_spec = orch_info["executor"]
            act = orch_info["active"]
            p_eff = p_spec["effort"]
            e_eff = e_spec["effort"]
            show_eff = bool(disp.get("showEffort", True))

            def _eff_col(ev: str) -> str:
                return sec if ev in ("high", "xhigh", "max") else (acc if ev == "medium" else dim)

            p_eff_seg = f"{dim}·{rst}{_eff_col(p_eff)}{p_eff}{rst}" if (show_eff and p_eff) else ""
            e_eff_seg = f"{dim}·{rst}{_eff_col(e_eff)}{e_eff}{rst}" if (show_eff and e_eff) else ""
            p_disp = (
                f"{bold}{acc}▸{p_spec['short']}{rst}" if act == "planner" else f"{lbl}{p_spec['short']}{rst}"
            ) + p_eff_seg
            e_disp = (
                f"{bold}{acc}▸{e_spec['short']}{rst}" if act == "executor" else f"{lbl}{e_spec['short']}{rst}"
            ) + e_eff_seg
            arrow = f"{dim}→{rst}" if layout == "compact" else f" {dim}→{rst} "
            prefix_sep = " " if layout == "compact" else dot_sep
            p_tiny_eff = f"({EFFORT_ABBR.get(p_eff, p_eff)})" if (show_eff and p_eff) else ""
            e_tiny_eff = f"({EFFORT_ABBR.get(e_eff, e_eff)})" if (show_eff and e_eff) else ""
            p_tiny = (
                f"{bold}{acc}▸{p_spec['tiny']}{p_tiny_eff}{rst}"
                if act == "planner"
                else f"{lbl}{p_spec['tiny']}{p_tiny_eff}{rst}"
            )
            e_tiny = (
                f"{bold}{acc}▸{e_spec['tiny']}{e_tiny_eff}{rst}"
                if act == "executor"
                else f"{lbl}{e_spec['tiny']}{e_tiny_eff}{rst}"
            )
            model_ultra_short = f"{acc}[{rst}{sec}Orch{rst} {p_tiny}{dim}→{rst}{e_tiny}{acc}]{rst}"

            orch_style = str(disp.get("orchestratorStyle") or "both").strip().lower()
            if orch_style == "active":
                active_disp = p_disp if act == "planner" else e_disp
                core_badge = f"{acc}[{rst}{sec}Orch{rst}{prefix_sep}{active_disp}{acc}]{rst}"
            elif orch_style == "mini":
                core_badge = model_ultra_short
            else:
                core_badge = f"{acc}[{rst}{sec}Orch{rst}{prefix_sep}{p_disp}{arrow}{e_disp}{acc}]{rst}"
            model_no_tier = f"{core_badge}{ver_keep_narrow}"
            line1_parts.append(f"{core_badge}{tier_str}{ver_str}")
        else:
            short_model = model_name
            if layout == "compact":
                short_model = re.sub(r"^Gemini\s+\d+(\.\d+)?\s+", "", model_name).strip() or model_name
            effort_str = ""
            if disp.get("showEffort", True) and effort:
                e_col = sec if effort in ("high", "xhigh", "max") else (acc if effort == "medium" else dim)
                effort_str = f"{dot_sep}{e_col}{effort}{rst}"
            model_no_tier = f"{acc}[{rst}{bold}{acc}{short_model}{rst}{effort_str}{acc}]{rst}{ver_keep_narrow}"
            ultra_short_model = re.sub(r"^Gemini\s+", "", short_model).strip() or short_model
            model_ultra_short = f"{acc}[{rst}{bold}{acc}{ultra_short_model}{rst}{effort_str}{acc}]{rst}"
            line1_parts.append(f"{acc}[{rst}{bold}{acc}{short_model}{rst}{effort_str}{acc}]{rst}{tier_str}{ver_str}")

    if disp.get("showMode", True):
        mode = str(data.get("cycle_mode") or "auto").strip()
        m_colors = {"auto": warn, "plan": path_col, "accept-edits": ok}
        m_col = m_colors.get(mode.lower(), lbl)
        line1_parts.append(f"{m_col}{mode}{rst}")

    vim_obj = data.get("vim")
    if isinstance(vim_obj, dict) and vim_obj.get("mode"):
        vmode = str(vim_obj.get("mode") or "").strip().upper()
        if vmode:
            vcol = ok if vmode == "INSERT" else (sec if "VISUAL" in vmode else acc)
            line1_parts.append(f"{vcol}{vmode}{rst}")

    path_part_idx: Optional[int] = None
    path_cwd_raw = ""
    path_git_badge = ""
    path_levels_used = int(cfg.get("pathLevels") or 2)
    if disp.get("showPath", True):
        ws = data.get("workspace") if isinstance(data.get("workspace"), dict) else {}
        cwd = str(ws.get("current_dir") or data.get("cwd") or os.getcwd())
        vcs = data.get("vcs") if isinstance(data.get("vcs"), dict) else {}
        vcs_type = str(vcs.get("type") or "")
        git_badge = get_git_status(cwd, vcs_type, git_cfg, pal)
        path_part_idx = len(line1_parts)
        path_cwd_raw = cwd
        path_git_badge = git_badge
        line1_parts.append(f"{path_col}{shorten_path(cwd, path_levels_used)}{rst}{git_badge}")

    telemetry_parts: List[str] = []
    if disp.get("showTurns", False) and tx_info.get("turn_count", 0) > 0:
        t_cnt = int(tx_info["turn_count"])
        if orch_info:
            p_steps, e_steps, exec_pct = compute_orch_split(orch_info, tx_info)
            if (p_steps + e_steps) > 0:
                ratio_bit = f" {ok}E:{exec_pct}%{dim}" if exec_pct is not None else ""
                telemetry_parts.append(f"{dim}💬 {t_cnt} (P:{p_steps}·E:{e_steps}{ratio_bit}){rst}")
            else:
                telemetry_parts.append(f"{dim}💬 {t_cnt}{rst}")
        else:
            telemetry_parts.append(f"{dim}💬 {t_cnt}{rst}")

    if disp.get("showDuration", False) and tx_info.get("duration_seconds") is not None:
        telemetry_parts.append(f"{dim}⏱ {fmt_duration(tx_info['duration_seconds'], compact=True)}{rst}")

    effective_cache_pct = native_cache_pct if native_cache_pct is not None else tx_info.get("cache_hit_pct")
    if disp.get("showCache", False) and effective_cache_pct is not None:
        if effective_cache_pct > 0:
            telemetry_parts.append(f"{dim}{tr['cache']} {effective_cache_pct:.0f}%{rst}")

    if disp.get("showCost", False) and isinstance(data.get("cost"), dict):
        usd = float(data["cost"].get("total_usd") or 0.0)
        if usd > 0:
            telemetry_parts.append(f"{dim}${usd:.2f}{rst}")

    # In compact mode keep telemetry inline on Line 1; in multi-line mode place beside Context when split
    if layout == "compact":
        line1_parts.extend(telemetry_parts)

    sandbox = data.get("sandbox") if isinstance(data.get("sandbox"), dict) else {}
    if sandbox.get("enabled"):
        line1_parts.append(f"{acc}sandbox{rst}")

    if disp.get("showTasks", True):
        task_count = int(data.get("task_count") or 0)
        if task_count > 0:
            t_word = tr["tasks"] if task_count != 1 else tr["task"]
            line1_parts.append(f"{warn}⚙ {task_count} {t_word}{rst}")

    # Per-session worker mode badge (only shown when non-default so auto stays clean)
    w_mode = session_wmode.get("mode", "auto")
    w_pin = session_wmode.get("model") or session_wmode.get("backend")
    if w_mode == "solo":
        if disp.get("showDevin", False):
            solo_lbl = "全权" if lang in ("zh", "zh-tw") else "Solo"
            line1_parts.append(f"{warn}🔒 {solo_lbl}{rst}")
    elif w_mode == "heavy":
        heavy_lbl = "W:省流" if lang in ("zh", "zh-tw") else "W:heavy"
        line1_parts.append(f"{sec}🔥 {heavy_lbl}{rst}")
    elif w_pin:
        line1_parts.append(f"{acc}📌 W:{w_pin}{rst}")

    # Worker intervention ratio & saved tokens badge
    if saved_tokens > 0:
        cw_pre = data.get("context_window") if isinstance(data.get("context_window"), dict) else {}
        main_tokens = int(tx_info.get("total_tokens") or 0)
        if main_tokens <= 0:
            main_tokens = int(float(cw_pre.get("total_input_tokens") or 0) + float(cw_pre.get("total_output_tokens") or 0))
        if main_tokens <= 0 and float(cw_pre.get("context_window_size") or 0) > 0 and cw_pre.get("used_percentage") is not None:
            main_tokens = int((float(cw_pre["used_percentage"]) / 100.0) * float(cw_pre["context_window_size"]))
        denom = main_tokens + saved_tokens
        saved_pct = (saved_tokens / denom) * 100.0 if denom > 0 else 100.0
        saved_pct = max(0.1, min(99.9, saved_pct))
        jobs_cnt = int(worker_savings.get("jobs") or 0)
        if cfg.get("preset") == "full" and jobs_cnt > 0:
            line1_parts.append(f"{ok}⚡ W:{saved_pct:.0f}% · {jobs_cnt}j · -{fmt_tokens(saved_tokens)}{rst}")
        else:
            tok_tag = f"省{fmt_tokens(saved_tokens)}" if lang in ("zh", "zh-tw") else f"-{fmt_tokens(saved_tokens)}"
            line1_parts.append(f"{ok}⚡ W:{saved_pct:.0f}% ({tok_tag}){rst}")
    elif disp.get("showDevin", False) and disp.get("showSavings", False) and w_mode != "solo":
        line1_parts.append(f"{dim}⚙ W:0%{rst}")

    pending_cnt = int(data.get("pending_input_count") or 0)
    if pending_cnt > 0:
        line1_parts.append(f"{acc}📥 +{pending_cnt}{rst}")

    if bool(data.get("tool_confirmation_pending")):
        line1_parts.append(f"{bold}{warn}⚠ {tr['approve']}{rst}")
    elif is_working:
        if agent_state == "error":
            line1_parts.append(f"{crit}✗ error{rst}")
        elif agent_state in ("reviewing", "authenticating"):
            line1_parts.append(f"{warn}● {agent_state}{rst}")
        else:
            line1_parts.append(f"{ok}● {agent_state}{rst}")

    if newer_agy and not disp.get("showVersion", False):
        if agy_disk_ready:
            line1_parts.append(f"{acc}↻agy v{newer_agy}{rst}")
        else:
            line1_parts.append(f"{warn}↑agy v{newer_agy}{rst}")

    if disp.get("checkUpdates", True):
        newer = check_for_update_cached(CACHE_DIR, __version__, enabled=True)
        if newer:
            line1_parts.append(f"{warn}↑hud v{newer}{rst}")

    # --- Line 2: Context & Quota Gauges ---
    win_size = float(cw.get("context_window_size") or 0)
    if cw.get("used_percentage") is not None:
        ctx_pct = float(cw["used_percentage"])
    elif cw.get("remaining_percentage") is not None:
        ctx_pct = 100.0 - float(cw["remaining_percentage"])
    elif win_size > 0:
        used_tok = float(cw.get("total_input_tokens") or 0) + float(cw.get("total_output_tokens") or 0)
        ctx_pct = (used_tok / win_size) * 100.0
    else:
        ctx_pct = 0.0
    ctx_pct = max(0.0, min(100.0, ctx_pct))

    approx_used = (ctx_pct / 100.0) * win_size if win_size > 0 else 0.0
    over_200k = bool(data.get("exceeds_200k_tokens")) or approx_used >= 200_000 or cu_total_in >= 200_000
    high_compact_zone = (ctx_pct >= 85.0) or (
        win_size >= 900_000 and (approx_used >= 450_000 or cu_total_in >= 450_000)
    )

    if high_compact_zone or ctx_pct > 85.0:
        c_col = crit
    elif over_200k or ctx_pct >= 70.0:
        c_col = warn
    else:
        c_col = ok

    ctx_val_mode = str(disp.get("contextValue") or "auto").lower()
    ctx_label = tr["ctx_long"] if (wide or ctx_val_mode == "both") else tr["ctx_short"]

    if ctx_val_mode == "remaining":
        rem_ctx = max(0.0, 100.0 - ctx_pct)
        ctx_num = f"{c_col}{format_pct(rem_ctx)}{rst} {dim}{tr['left']}{rst}"
    elif ctx_val_mode == "tokens" and win_size > 0:
        ctx_num = f"{c_col}{fmt_tokens(approx_used)}/{fmt_tokens(win_size)}{rst}"
    elif ctx_val_mode == "both" or (ctx_val_mode == "auto" and wide and win_size > 0):
        tok_suffix = f" {dim}({fmt_tokens(approx_used)}/{fmt_tokens(win_size)}){rst}" if win_size > 0 else ""
        ctx_num = f"{c_col}{format_pct(ctx_pct)}{rst}{tok_suffix}"
    else:
        ctx_num = f"{c_col}{format_pct(ctx_pct)}{rst}"

    if disp.get("showCompactHint", True) and high_compact_zone:
        ctx_num += f" {warn}(/compact){rst}"

    if disp.get("showContextBar", True):
        cbar = make_bar(ctx_pct, c_col, pal, width=bar_width, style=bar_style)
        ctx_seg = f"{lbl}{ctx_label}{rst} {cbar} {ctx_num}"
    else:
        ctx_seg = f"{lbl}{tr['ctx_short']}{rst} {ctx_num}"

    quota_segs: List[str] = []
    if disp.get("showQuota", True):
        q_mode = str(q_cfg.get("mode") or "remaining").lower()
        win_filter = str(q_cfg.get("windows") or "both")
        show_reset = bool(q_cfg.get("showReset", True))
        show_pace = bool(q_cfg.get("showPaceWarning", True))
        show_pace_marker = bool(q_cfg.get("showPaceMarker", True))
        show_qbar = bool(disp.get("quotaBarEnabled", True))

        buckets, show_prefix = select_quota_buckets(data.get("quota"), model_name, win_filter, orch_info=orch_info)
        if not buckets:
            empty_ch = BAR_CHARS.get(bar_style, BAR_CHARS["block"])[1]
            if show_qbar:
                quota_segs = [
                    f"{lbl}{tr['5h']}{rst} {dim}{empty_ch * bar_width} --%{rst}",
                    f"{lbl}{tr['7d']}{rst} {dim}{empty_ch * bar_width} --%{rst}",
                ]
            else:
                quota_segs = [f"{lbl}{tr['5h']}{rst} {dim}--%{rst}", f"{lbl}{tr['7d']}{rst} {dim}--%{rst}"]
        else:
            max_b = 4 if win_filter == "all" else 3
            for key, rem_pct, reset_sec in buckets[:max_b]:
                q_lbl = bucket_label(key, lang, show_prefix)
                if q_mode == "used":
                    shown_pct = 100.0 - rem_pct
                    q_col = ok if shown_pct < 70.0 else (warn if shown_pct <= 85.0 else crit)
                    mode_tag = f" {dim}{tr['used']}{rst}" if wide else ""
                    cap_flag = False
                else:
                    shown_pct = rem_pct
                    q_col = ok if rem_pct > 30.0 else (warn if rem_pct > 15.0 else crit)
                    mode_tag = f" {dim}{tr['left']}{rst}" if wide else ""
                    cap_flag = True

                pace_icon = ""
                pace_bar_pct: float | None = None
                eta_warn_seg = ""
                if reset_sec is not None:
                    win_tot = window_total_seconds(key)
                    if win_tot and 0 < reset_sec <= win_tot:
                        elapsed_sec = win_tot - reset_sec
                        elapsed_frac = elapsed_sec / win_tot
                        used_frac = 1.0 - (rem_pct / 100.0)
                        if show_pace and 0.0 < rem_pct < 50.0 and elapsed_sec >= max(300.0, win_tot * 0.05):
                            used_pct = 100.0 - rem_pct
                            burn_per_sec = used_pct / elapsed_sec
                            if burn_per_sec > 0:
                                eta_zero_sec = rem_pct / burn_per_sec
                                if eta_zero_sec < reset_sec * 0.88:
                                    eta_dur = fmt_duration(eta_zero_sec, compact=True)
                                    eta_col = crit if (eta_zero_sec < 1800 or rem_pct <= 15.0) else warn
                                    eta_txt = f"~{eta_dur}空" if lang in ("zh", "zh-tw") else f"~{eta_dur}→0%"
                                    eta_warn_seg = f" {dim}·{rst} {eta_col}⚡{eta_txt}{rst}"
                        if show_pace and used_frac > 0.25 and (used_frac - elapsed_frac) > 0.18:
                            if not (eta_warn_seg and show_reset and reset_sec > 0 and layout != "compact"):
                                pace_icon = f"{warn}⚡{rst}"
                        if show_pace_marker and q_mode == "remaining":
                            ideal_rem_pct = (reset_sec / win_tot) * 100.0
                            if ideal_rem_pct > rem_pct + 8.0:
                                pace_bar_pct = ideal_rem_pct

                pct_str = f"{q_col}{format_pct(shown_pct)}{rst}{pace_icon}{mode_tag}"
                if show_qbar:
                    qbar = make_bar(
                        shown_pct,
                        q_col,
                        pal,
                        width=bar_width,
                        style=bar_style,
                        cap_99=cap_flag,
                        pace_pct=pace_bar_pct,
                    )
                    seg = f"{lbl}{q_lbl}{rst} {qbar} {pct_str}"
                else:
                    seg = f"{lbl}{q_lbl}{rst} {pct_str}"

                if show_reset and reset_sec is not None and reset_sec > 0 and layout != "compact":
                    dur = fmt_duration(reset_sec, compact=not wide)
                    sp = " " if wide else ""
                    if eta_warn_seg:
                        seg += f" {dim}(↻{sp}{dur}{rst}{eta_warn_seg}{dim}){rst}"
                    else:
                        seg += f" {dim}(↻{sp}{dur}){rst}"
                quota_segs.append(seg)

    # --- Compact single-line layout ---
    if layout == "compact":
        compact_parts = list(line1_parts)
        compact_parts.append(ctx_seg)
        if quota_segs:
            compact_parts.append(dot_sep.join(quota_segs))
        if devin_workers:
            badge = format_devin_compact_badge(devin_workers, pal)
            if badge:
                compact_parts.append(badge)
        return re.sub(r"[\r\n\t]+", " ", sep.join(compact_parts)) + "\n"

    # --- Expanded / Auto multi-line layout ---
    out_lines: List[str] = []
    if line1_parts:
        line1_max = max(term_width - 2, 52)
        line1_str = sep.join(line1_parts)
        # Protect trailing worker/savings badges (`⚡ W:92% (-9.4M)`) on narrow split panes
        if display_width(line1_str) > line1_max and path_part_idx is not None:
            compact_parts = list(line1_parts)
            base_dir = os.path.basename(os.path.normpath(path_cwd_raw)) or path_cwd_raw
            cur_git = path_git_badge
            # Step 1: shrink multi-level path to single basename (e.g. MSelf/laki -> laki)
            if path_levels_used > 1:
                compact_parts[path_part_idx] = f"{path_col}{base_dir}{rst}{cur_git}"
                line1_str = sep.join(compact_parts)
            # Step 2: drop `git:` prefix -> `(branch)` if still overflowing
            if display_width(line1_str) > line1_max and "git:" in cur_git:
                cur_git = cur_git.replace("git:", "", 1)
                compact_parts[path_part_idx] = f"{path_col}{base_dir}{rst}{cur_git}"
                line1_str = sep.join(compact_parts)
            # Step 3: drop tier badge (e.g. Ultra) if still overflowing
            if display_width(line1_str) > line1_max and model_part_idx is not None and model_no_tier:
                compact_parts[model_part_idx] = model_no_tier
                line1_str = sep.join(compact_parts)
            # Step 4: drop `Gemini ` prefix & truncate long directory basename if still overflowing
            if display_width(line1_str) > line1_max and model_part_idx is not None:
                compact_parts[model_part_idx] = model_ultra_short
                short_base = (base_dir[:10] + "…") if len(base_dir) > 11 else base_dir
                compact_parts[path_part_idx] = f"{path_col}{short_base}{rst}{cur_git}"
                line1_str = sep.join(compact_parts)
        out_lines.append(line1_str)

    line2_items = [ctx_seg] + quota_segs
    combined_line2 = sep.join(line2_items)
    if display_width(combined_line2) <= max(term_width - 2, 74) or not quota_segs:
        if telemetry_parts:
            with_tel = sep.join(line2_items + telemetry_parts)
            if display_width(with_tel) <= max(term_width - 2, 74):
                out_lines.append(with_tel)
            else:
                out_lines.append(combined_line2)
                out_lines.append(sep.join(telemetry_parts))
        else:
            out_lines.append(combined_line2)
    else:
        if telemetry_parts:
            ctx_with_tel = sep.join([ctx_seg] + telemetry_parts)
            if display_width(ctx_with_tel) <= max(term_width - 2, 74):
                out_lines.append(ctx_with_tel)
            else:
                # Fit as many telemetry items beside Context as width allows
                fitted = [ctx_seg]
                for tp in telemetry_parts:
                    cand = sep.join(fitted + [tp])
                    if display_width(cand) <= max(term_width - 2, 74):
                        fitted.append(tp)
                out_lines.append(sep.join(fitted))
        else:
            out_lines.append(ctx_seg)
        out_lines.append(sep.join(quota_segs))

    # --- Optional Line 3: Live Tools (with active targets) & Subagents ---
    activity_parts: List[str] = []
    show_targets = bool(disp.get("showToolTargets", True))
    if want_tools:
        running = tx_info.get("running_tools") or []
        if running:
            run_labels = []
            for item in running[:2]:
                if isinstance(item, (list, tuple)) and len(item) == 2:
                    r_name, r_target = item[0], item[1]
                else:
                    r_name, r_target = str(item), ""
                sname = short_tool_name(r_name)
                if show_targets and r_target:
                    run_labels.append(f"{sname} {dim}{r_target}{rst}{warn}")
                else:
                    run_labels.append(sname)
            activity_parts.append(f"{warn}▸ {', '.join(run_labels)}{rst}")

        t_counts = tx_info.get("tool_counts") or []
        if t_counts:
            max_tools = 4 if wide else 3
            top_tools = t_counts[:max_tools]
            formatted_tools = [
                f"{ok}✓{rst} {dim}{short_tool_name(name)}{rst}" + (f" {sec}×{cnt}{rst}" if cnt > 1 else "")
                for name, cnt in top_tools
            ]
            extra = len(t_counts) - len(top_tools)
            if extra > 0:
                formatted_tools.append(f"{dim}+{extra}{rst}")
            activity_parts.append(dot_sep.join(formatted_tools))

    if disp.get("showAgents", True):
        swarm_info = get_swarm_status(data, tx_path, hud_conv_id)
        if swarm_info:
            w_list = swarm_info.get("working") or []
            wait_cnt = int(swarm_info.get("waiting") or 0)
            idle_word = "待命" if lang in ("zh", "zh-tw") else "idle"
            if w_list:
                w_names = ", ".join(w_list[:2]) + (f" +{len(w_list) - 2}" if len(w_list) > 2 else "")
                w_part = f"{ok}▸ {len(w_list)} ({w_names}){rst}"
            else:
                w_part = f"{dim}0 active{rst}"
            wait_part = f" {dim}· {wait_cnt} {idle_word}{rst}" if wait_cnt > 0 else ""
            activity_parts.append(f"{sec}🐝 Swarm{rst} {w_part}{wait_part}")

        native_subs = data.get("subagents")
        sub_max_cols = 26 if wide else 20
        if isinstance(native_subs, list):
            running_subs = [
                s for s in native_subs if isinstance(s, dict) and str(s.get("status") or "").lower() == "running"
            ]
            done_subs = [
                s for s in native_subs if isinstance(s, dict) and str(s.get("status") or "").lower() != "running"
            ]
            if running_subs:
                names = ", ".join(clean_subagent_label(s, max_cols=sub_max_cols) for s in running_subs[:2])
                more = f" +{len(running_subs) - 2}" if len(running_subs) > 2 else ""
                done_tag = f" {dim}· ✓{len(done_subs)}{rst}" if done_subs else ""
                activity_parts.append(f"{acc}🤖 ▸ {names}{more}{rst}{done_tag}")
            elif done_subs and (show_tools_cfg is True or is_working):
                if len(done_subs) == 1:
                    sub_lbl = clean_subagent_label(done_subs[0], max_cols=sub_max_cols)
                    activity_parts.append(f"{dim}🤖 ✓ {sub_lbl}{rst}")
                else:
                    activity_parts.append(f"{dim}🤖 ✓{len(done_subs)}{rst}")
        else:
            subs = tx_info.get("subagents") or []
            if subs and (show_tools_cfg is True or is_working):
                sub_names = [clean_subagent_label(s, max_cols=sub_max_cols) for s in subs[-2:]]
                activity_parts.append(f"{acc}🤖 {', '.join(sub_names)}{rst}")

    if activity_parts:
        out_lines.append(sep.join(activity_parts))

    if devin_workers:
        devin_line = format_devin_line(devin_workers, pal, term_width=term_width, lang=lang)
        if devin_line:
            out_lines.append(devin_line)

    return "\n".join(re.sub(r"[\r\n\t]+", " ", ln) for ln in out_lines) + "\n"
