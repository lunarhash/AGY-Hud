#!/usr/bin/env python3
"""Lightweight PreInvocation auto-router hook for AGY-Worker.

Fires only on `invocationNum == 0` (start of a new user turn):
- Silent (0 tokens) when worker is disabled, `autoNudge` is false, session is in `solo` mode,
  or session has `auto_nudge: false`.
- Silent (0 tokens) on pure Q&A, slash commands, or pure frontend UI/CSS/visual polish.
- Injects a compact (~65-token) routing reminder ONLY when the prompt looks like a backend,
  test suite, migration, i18n, script, or full-stack module task.
"""

from __future__ import annotations

import json
import os
import re
import sys
from typing import Any, Dict, Optional

HUD_CONFIG_DIR = os.environ.get(
    "AGY_HUD_CONFIG_DIR",
    os.path.expanduser("~/.gemini/antigravity-cli/agy-hud"),
)
SESSION_MODES_DIR = os.path.join(HUD_CONFIG_DIR, ".cache", "agy-session-modes")
WORKER_CONFIG_PATH = os.path.expanduser("~/.gemini/config/agy-worker.json")

SOLO_INTENT_RE = re.compile(
    r"(全权做|关闭\s*worker|关掉\s*worker|不要用\s*(?:worker|devin)|停止自动派单|关闭自动派单|session\s+set\s+solo|/agy-worker\s+off)",
    re.I,
)

# Pure frontend / visual / layout tweaks (never nudge unless backend/test keywords are also present)
PURE_UI_RE = re.compile(
    r"(配色|颜色|纯白|深色|浅色|对齐|没对齐|字体|动画|动效|渐入|图标|icon|sparkles|间距|圆角|卡片|页眉|导航栏|菜单|抽屉|弹窗样式|手机端样式|视觉|排版|层次感|太凌乱|css|tailwind|scss|hover|阴影|光晕)",
    re.I,
)

# Strong backend / test / script / full-stack module signals
BACKEND_WORK_RE = re.compile(
    r"(后端|backend|接口|api\b|crud|edm|群发|订阅|退订|newsletter|webhook|定时任务|cron|备份|backup|"
    r"单测|单元测试|集成测试|vitest|pytest|go\s+test|test\s*suite|unit\s*test|"
    r"迁移|migration|schema|数据库|d1\b|sql\b|词库|seed|种子数据|i18n|多语言包|翻译词条|"
    r"脚本|script|批量修|typecheck|类型报错|lint\s*fix|大重构|refactor|"
    r"功能模块|后台模块|后台.*模块|phase\s*[2-9])",
    re.I,
)

# Action verbs distinguishing build tasks from pure read-only questions
ACTION_VERB_RE = re.compile(
    r"(增加|新增|加一个|加个|加上|加上去|写|做|实现|补全|重构|生成|开发|全面开始|开始做|修复|创建|搭建|接入|改造|支持|补充|"
    r"\b(?:add|implement|create|write|build|generate|refactor|fix|migrate|setup|wire)\b)",
    re.I,
)

# Read-only / inspection question phrasing
READONLY_Q_RE = re.compile(
    r"^(看看|查一下|查下|看下|有没有|是不是|为什么|怎么回事|什么意思|解释|介绍一下|对比|评估|最近.*吗|影响大吗)",
    re.I,
)

HEAVY_BUILD_RE = re.compile(
    r"(全面开始|实现|开发|搭建|重构|补全|批量|新增.*功能|增加.*功能|build|implement|refactor)",
    re.I,
)

# Short go-ahead / approval replies that confirm a plan proposed in the previous assistant turn
CONFIRM_GO_RE = re.compile(
    r"(全面开始|开始吧|开始做|就按这个|按这个来|都做|都要|1\s*[和与,， ]\s*2|好的.*开始|可以.*开始|嗯.*开始|没问题.*开始|"
    r"\b(?:go ahead|proceed|start|do both|sounds good|looks good|let'?s do it)\b)",
    re.I,
)


def _peek_last_assistant_plan(transcript_path: str, max_bytes: int = 12000) -> str:
    """Read only the tail of transcript.jsonl (<2ms) and return the last assistant reply text."""
    if not transcript_path or not os.path.isfile(transcript_path):
        return ""
    try:
        size = os.path.getsize(transcript_path)
        with open(transcript_path, "rb") as fh:
            if size > max_bytes:
                fh.seek(size - max_bytes)
            chunk = fh.read().decode("utf-8", errors="replace")
        lines = chunk.splitlines()
        if size > max_bytes and lines:
            lines = lines[1:]
        for raw in reversed(lines):
            raw = raw.strip()
            if not raw.startswith("{"):
                continue
            try:
                ev = json.loads(raw)
            except Exception:
                continue
            if not isinstance(ev, dict):
                continue
            if ev.get("type") == "PLANNER_RESPONSE" and not ev.get("tool_calls"):
                txt = str(ev.get("content") or "").strip()
                if txt:
                    return txt[:3000]
    except Exception:
        pass
    return ""


def _read_json(path: str) -> Dict[str, Any]:
    try:
        if os.path.isfile(path):
            with open(path, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            if isinstance(data, dict):
                return data
    except Exception:
        pass
    return {}


def evaluate_hook(
    payload: Dict[str, Any],
    *,
    worker_cfg_path: Optional[str] = None,
    session_modes_dir: Optional[str] = None,
) -> Dict[str, Any]:
    """Return hook response dict (`{}` or `{"injectSteps": [...]}`)."""
    # Fire ONLY on the first model invocation of a user turn (zero overhead on tool loops)
    inv_num = payload.get("invocationNum")
    if inv_num is not None and int(inv_num) != 0:
        return {}

    user_input = str(payload.get("lastUserInput") or "").strip()
    if len(user_input) < 4 or user_input.startswith("/"):
        return {}

    if SOLO_INTENT_RE.search(user_input):
        return {}

    wcfg = _read_json(worker_cfg_path or WORKER_CONFIG_PATH)
    if wcfg.get("enabled", True) is False:
        return {}
    if wcfg.get("autoNudge", True) is False:
        return {}

    conv_id = str(payload.get("conversationId") or "").strip()
    sm_dir = session_modes_dir or SESSION_MODES_DIR
    sm = _read_json(os.path.join(sm_dir, f"{conv_id}.json")) if conv_id else {}

    mode = str(sm.get("mode") or "auto").lower()
    if mode == "solo":
        return {}
    if sm.get("auto_nudge") is False:
        return {}

    has_backend_signal = bool(BACKEND_WORK_RE.search(user_input))
    has_action = bool(ACTION_VERB_RE.search(user_input))
    has_ui_only = bool(PURE_UI_RE.search(user_input)) and not has_backend_signal

    if has_ui_only:
        return {}

    # Pure read-only questions without build verbs should stay silent
    if READONLY_Q_RE.search(user_input) and not has_action:
        return {}

    # If user sent a short approval ("可以的 全面开始" / "1 2都要"), peek at the last assistant plan
    plan_confirmed_backend = False
    if not has_backend_signal and len(user_input) <= 60 and CONFIRM_GO_RE.search(user_input):
        last_plan = _peek_last_assistant_plan(str(payload.get("transcriptPath") or ""))
        if last_plan and BACKEND_WORK_RE.search(last_plan):
            plan_confirmed_backend = True

    should_nudge = False
    if mode == "heavy":
        should_nudge = has_backend_signal or plan_confirmed_backend or bool(HEAVY_BUILD_RE.search(user_input))
    else:
        should_nudge = plan_confirmed_backend or (has_backend_signal and (has_action or len(user_input) >= 18))

    if not should_nudge:
        return {}

    pin_be = str(sm.get("backend") or "").strip()
    pin_mdl = str(sm.get("model") or "").strip()
    pin_hint = ""
    if pin_be or pin_mdl:
        pin_hint = f" (session pin: {pin_be or 'default'}:{pin_mdl or 'default'})"

    msg = (
        f"[agy-worker auto-router · mode={mode}{pin_hint}] "
        "This turn involves backend/test/script work. Keep 100% of frontend UI/CSS, architecture, "
        "core security/payment logic, and deploys in the main model; proactively dispatch >=2 pure "
        "backend/CRUD/service/test/i18n/script files (or >=150 lines of non-UI boilerplate) via "
        "`agy-worker` with `--allow-paths`/`--deny-paths` and `--verify` instead of hand-writing all via `apply_edits`."
    )
    return {
        "injectSteps": [
            {
                "systemMessage": {
                    "systemMessage": msg,
                }
            }
        ]
    }


def main() -> int:
    try:
        raw = sys.stdin.read()
        payload = json.loads(raw) if raw.strip() else {}
        if not isinstance(payload, dict):
            payload = {}
        out = evaluate_hook(payload)
    except Exception:
        out = {}
    sys.stdout.write(json.dumps(out, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
