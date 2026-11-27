"""Backend resolution, CLI command construction, Devin SQLite probe, and Codex/Claude JSONL stream parser."""

from __future__ import annotations

import json
import os
import re
import sqlite3
import time
from typing import Any, Dict, List, Optional, Tuple

from .config import DEVIN_SESSIONS_DB, resolve_bin


def resolve_backend_and_model(
    backend_arg: Optional[str],
    model_arg: Optional[str],
    cfg: Dict[str, Any],
    session_mode: Dict[str, Any],
) -> Tuple[str, str]:
    raw_model = (model_arg or "").strip()
    raw_backend = (backend_arg or "").strip().lower()

    if not raw_backend and not raw_model:
        raw_backend = str(session_mode.get("backend") or "").strip().lower()
        raw_model = str(session_mode.get("model") or "").strip()

    if not raw_backend:
        lower = raw_model.lower()
        if lower == "codex" or lower.startswith("codex:"):
            raw_backend = "codex"
            raw_model = raw_model.split(":", 1)[1].strip() if ":" in raw_model else ""
        elif lower == "claude" or lower.startswith("claude:"):
            raw_backend = "claude"
            raw_model = raw_model.split(":", 1)[1].strip() if ":" in raw_model else ""
        elif lower.startswith("devin:"):
            raw_backend = "devin"
            raw_model = raw_model.split(":", 1)[1].strip()
        else:
            raw_backend = str(cfg.get("defaultBackend") or "devin").lower()

    if raw_backend == "devin":
        if not raw_model:
            raw_model = str(cfg.get("defaultModel") or "swe-2-1-max")
    elif raw_backend in ("codex", "claude"):
        raw_model = raw_model or "default"
    else:
        raise ValueError(f"Unsupported backend: {raw_backend}. Use devin, codex, or claude.")

    return raw_backend, raw_model


def build_command(
    backend: str,
    model: str,
    prompt_text: Optional[str],
    prompt_file: Optional[str],
    cwd: str,
    mode: Optional[str],
    bypass: bool,
    sandbox: bool,
    verbosity: int,
) -> Tuple[List[str], Optional[str]]:
    if backend == "devin":
        bin_path = resolve_bin("devin", "~/.local/bin/devin")
        if not bin_path:
            raise FileNotFoundError("devin CLI not found on PATH or ~/.local/bin/devin")
        perm_mode = mode or ("dangerous" if bypass else "accept-edits")
        cmd = [
            bin_path,
            "-p",
            "--model",
            model,
            "--permission-mode",
            perm_mode,
            "--verbosity",
            str(verbosity),
        ]
        if bypass:
            cmd.extend(["--respect-workspace-trust", "false"])
        if sandbox:
            cmd.append("--sandbox")
        if prompt_file:
            cmd.extend(["--prompt-file", os.path.abspath(prompt_file)])
        else:
            cmd.extend(["--", prompt_text or ""])
        return cmd, None

    full_prompt = prompt_text or ""
    if prompt_file:
        with open(prompt_file, "r", encoding="utf-8") as fh:
            full_prompt = fh.read()

    if backend == "codex":
        bin_path = resolve_bin("codex", "/opt/homebrew/bin/codex")
        if not bin_path:
            raise FileNotFoundError("codex CLI not found on PATH or /opt/homebrew/bin/codex")
        cmd = [bin_path, "exec", "--json", "-C", cwd, "--skip-git-repo-check"]
        if bypass:
            cmd.append("--dangerously-bypass-approvals-and-sandbox")
        else:
            cmd.extend(["-s", "workspace-write"])
        if model and model != "default":
            cmd.extend(["-m", model])
        cmd.append("-")
        return cmd, full_prompt

    if backend == "claude":
        bin_path = resolve_bin("claude", "~/.local/bin/claude")
        if not bin_path:
            raise FileNotFoundError("claude CLI not found on PATH or ~/.local/bin/claude")
        cmd = [bin_path, "-p", "--output-format", "stream-json", "--verbose"]
        if bypass:
            cmd.append("--dangerously-skip-permissions")
        elif mode:
            cmd.extend(["--permission-mode", mode])
        if model and model != "default":
            cmd.extend(["--model", model])
        return cmd, full_prompt

    raise ValueError(f"Unsupported backend: {backend}")


# ---------------------------------------------------------------------------
# Devin SQLite live probe & exact token telemetry
# ---------------------------------------------------------------------------

def probe_devin_live(
    cwd: str,
    model: str,
    started_at: float,
    cached_sid: Optional[str] = None,
    db_path: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    """Fast read-only indexed probe into Devin's sessions.db for live steps & heartbeat."""
    target_db = db_path or DEVIN_SESSIONS_DB
    if not os.path.isfile(target_db):
        return None
    target_cwd = os.path.realpath(cwd)
    try:
        conn = sqlite3.connect(f"file:{target_db}?mode=ro", uri=True, timeout=1.5)
        try:
            cur = conn.cursor()
            sid = cached_sid
            last_activity_at = 0.0

            if sid:
                row = cur.execute(
                    "SELECT last_activity_at FROM sessions WHERE id = ?",
                    (sid,),
                ).fetchone()
                if row:
                    last_activity_at = float(row[0] or 0)
                else:
                    sid = None

            if not sid:
                rows = cur.execute(
                    "SELECT id, working_directory, model, created_at, last_activity_at "
                    "FROM sessions ORDER BY last_activity_at DESC LIMIT 20"
                ).fetchall()
                for r_sid, wdir, mdl, created, last_act in rows:
                    try:
                        w_real = os.path.realpath(str(wdir or ""))
                    except Exception:
                        w_real = str(wdir or "")
                    if w_real == target_cwd and float(created or 0) >= (started_at - 15.0):
                        if not mdl or str(mdl).lower() == model.lower():
                            sid = r_sid
                            last_activity_at = float(last_act or 0)
                            break
                        if sid is None:
                            sid = r_sid
                            last_activity_at = float(last_act or 0)
                if not sid:
                    return None

            tc_rows = cur.execute(
                "SELECT tool_call_id, tool_call_json FROM tool_call_state WHERE session_id = ? ORDER BY rowid ASC",
                (sid,),
            ).fetchall()
            tool_events: List[Dict[str, str]] = []
            tc_titles: Dict[str, str] = {}
            for tc_id, tc_json in tc_rows:
                title = ""
                kind = "tool"
                if tc_json:
                    try:
                        obj = json.loads(tc_json)
                        title = str(obj.get("title") or "").strip()
                        kind = str(obj.get("kind") or "tool").strip()
                    except Exception:
                        pass
                if not title:
                    title = str(tc_id).split(":", 1)[0]
                tc_titles[str(tc_id)] = title
                tool_events.append({"id": str(tc_id), "kind": kind, "title": title})

            node_rows = cur.execute(
                "SELECT node_id, json_extract(metadata, '$.num_tokens_preceding'), length(chat_message), created_at "
                "FROM message_nodes "
                "WHERE session_id = ? AND json_extract(metadata, '$.num_tokens_preceding') IS NOT NULL "
                "ORDER BY node_id ASC",
                (sid,),
            ).fetchall()
            in_tok = sum(int(r[1] or 0) for r in node_rows)
            out_tok = sum(max(1, int(r[2] or 0) // 4) for r in node_rows)
            latest_node_ts = max((float(r[3] or 0) for r in node_rows), default=0.0)

            msg_rows = cur.execute(
                "SELECT node_id, chat_message, created_at FROM message_nodes "
                "WHERE session_id = ? AND json_extract(chat_message, '$.role') IN ('user', 'assistant', 'tool') "
                "ORDER BY node_id ASC",
                (sid,),
            ).fetchall()

            dedup_order: List[str] = []
            dedup_map: Dict[str, Tuple[Dict[str, Any], float]] = {}
            tool_outputs: Dict[str, str] = {}
            for nid, raw_msg, m_ts in msg_rows:
                try:
                    m_obj = json.loads(raw_msg)
                except Exception:
                    continue
                role = str(m_obj.get("role") or "")
                mid = str(m_obj.get("message_id") or f"node-{nid}")
                ts_val = float(m_ts or 0)
                if role == "tool":
                    tc_id = str(m_obj.get("tool_call_id") or "")
                    content_str = m_obj.get("content")
                    if not isinstance(content_str, str):
                        content_str = json.dumps(content_str, ensure_ascii=False)
                    if tc_id:
                        tool_outputs[tc_id] = content_str[:6000]
                    continue
                if mid not in dedup_map:
                    dedup_order.append(mid)
                dedup_map[mid] = (m_obj, ts_val)

            messages: List[Dict[str, Any]] = []
            for mid in dedup_order:
                m_obj, ts_val = dedup_map[mid]
                role = str(m_obj.get("role") or "")
                ts_fmt = time.strftime("%H:%M:%S", time.localtime(ts_val)) if ts_val > 0 else ""
                raw_content = m_obj.get("content")
                if isinstance(raw_content, list):
                    parts = []
                    for part in raw_content:
                        if isinstance(part, dict) and part.get("text"):
                            parts.append(str(part["text"]))
                        elif isinstance(part, str):
                            parts.append(part)
                    content_text = "\n".join(parts)
                elif isinstance(raw_content, str):
                    content_text = raw_content
                else:
                    content_text = ""

                content_text = re.sub(
                    r'<ref_file\s+file="([^"]+)"\s*/?>',
                    lambda m: f"`{os.path.basename(m.group(1))}`",
                    content_text,
                )

                if role == "user":
                    if content_text.strip():
                        messages.append(
                            {
                                "id": mid,
                                "role": "user",
                                "ts": ts_fmt,
                                "content": content_text[:16000],
                            }
                        )
                elif role == "assistant":
                    thinking_obj = m_obj.get("thinking")
                    thinking_text = ""
                    if isinstance(thinking_obj, dict):
                        thinking_text = str(thinking_obj.get("thinking") or "").strip()
                    elif isinstance(thinking_obj, str):
                        thinking_text = thinking_obj.strip()

                    tools_list: List[Dict[str, str]] = []
                    for tc in m_obj.get("tool_calls") or []:
                        if not isinstance(tc, dict):
                            continue
                        tc_id = str(tc.get("id") or "")
                        tc_name = str(tc.get("name") or "tool")
                        tc_args = tc.get("arguments")
                        if isinstance(tc_args, dict):
                            if "command" in tc_args and isinstance(tc_args["command"], str):
                                input_preview = tc_args["command"]
                            else:
                                input_preview = json.dumps(tc_args, ensure_ascii=False, indent=2)
                        else:
                            input_preview = str(tc_args or "")
                        title = tc_titles.get(tc_id) or tc_name
                        if title == tc_name and isinstance(tc_args, dict):
                            if tc_args.get("command"):
                                title = str(tc_args["command"]).splitlines()[0][:64]
                            elif tc_args.get("path") or tc_args.get("file_path"):
                                title = os.path.basename(str(tc_args.get("path") or tc_args.get("file_path")))
                            elif tc_args.get("skill"):
                                title = f"skill: {tc_args['skill']}"
                        tools_list.append(
                            {
                                "id": tc_id or f"{mid}-tc-{len(tools_list)}",
                                "name": tc_name,
                                "title": title,
                                "input": input_preview[:4000],
                                "output": tool_outputs.get(tc_id, ""),
                            }
                        )

                    if content_text.strip() or thinking_text or tools_list:
                        messages.append(
                            {
                                "id": mid,
                                "role": "assistant",
                                "ts": ts_fmt,
                                "thinking": thinking_text[:6000],
                                "content": content_text[:16000],
                                "tools": tools_list,
                            }
                        )

            return {
                "session_id": sid,
                "last_activity_at": max(last_activity_at, latest_node_ts),
                "tool_events": tool_events,
                "messages": messages,
                "turns": len(node_rows),
                "input_tokens": in_tok,
                "output_tokens": out_tok,
                "total_tokens": in_tok + out_tok,
                "exact": len(node_rows) > 0,
            }
        finally:
            conn.close()
    except Exception:
        return None


# ---------------------------------------------------------------------------
# Unified live JSONL stream parser for Codex (`--json`) & Claude (`stream-json`)
# ---------------------------------------------------------------------------

class StreamEventTracker:
    """Incrementally parses Codex `--json` and Claude `--output-format stream-json` lines into live chat bubbles & exact token usage."""

    def __init__(self, backend: str, seed_messages: Optional[List[Dict[str, Any]]] = None) -> None:
        self.backend = backend
        self.seed_messages: List[Dict[str, Any]] = list(seed_messages or [])
        self.assistant_messages: List[Dict[str, Any]] = []
        self._msg_index: Dict[str, int] = {}
        self._tool_index: Dict[str, Dict[str, str]] = {}
        self.turns = 0
        self.input_tokens = 0
        self.output_tokens = 0
        self.exact_tokens = False
        self.plain_lines: List[str] = []
        self._cur_codex_turn_id = "codex-turn-0"

    @property
    def total_tokens(self) -> int:
        return self.input_tokens + self.output_tokens

    def usage_dict(self) -> Dict[str, Any]:
        return {
            "turns": max(1, self.turns) if self.total_tokens > 0 else self.turns,
            "input_tokens": self.input_tokens,
            "output_tokens": self.output_tokens,
            "total_tokens": self.total_tokens,
            "exact": self.exact_tokens,
        }

    def messages(self) -> List[Dict[str, Any]]:
        if self.assistant_messages:
            return list(self.seed_messages) + list(self.assistant_messages)
        if self.plain_lines:
            return list(self.seed_messages) + [
                {
                    "id": f"{self.backend}-raw",
                    "role": "assistant",
                    "ts": time.strftime("%H:%M:%S"),
                    "thinking": "",
                    "content": "\n".join(self.plain_lines[-120:]),
                    "tools": [],
                }
            ]
        return list(self.seed_messages)

    def _get_or_create_msg(self, mid: str, ts_str: str) -> Dict[str, Any]:
        idx = self._msg_index.get(mid)
        if idx is not None:
            return self.assistant_messages[idx]
        msg: Dict[str, Any] = {
            "id": mid,
            "role": "assistant",
            "ts": ts_str,
            "thinking": "",
            "content": "",
            "tools": [],
        }
        self._msg_index[mid] = len(self.assistant_messages)
        self.assistant_messages.append(msg)
        return msg

    def feed_line(self, clean_line: str) -> Optional[Dict[str, str]]:
        """Process one cleaned stdout line. Returns an optional step dict `{kind, title, text}`."""
        stripped = clean_line.strip()
        if not stripped:
            return None
        ts_str = time.strftime("%H:%M:%S")
        if stripped.startswith("{") and stripped.endswith("}"):
            try:
                obj = json.loads(stripped)
                if isinstance(obj, dict):
                    if self.backend == "codex":
                        return self._handle_codex(obj, ts_str)
                    if self.backend == "claude":
                        return self._handle_claude(obj, ts_str)
            except Exception:
                pass

        # Fallback: non-JSON diagnostic or plain output line
        self.plain_lines.append(stripped)
        return {"kind": self.backend, "title": stripped[:100], "text": stripped}

    def _handle_codex(self, obj: Dict[str, Any], ts_str: str) -> Optional[Dict[str, str]]:
        ev_type = str(obj.get("type") or "")
        if ev_type == "turn.started":
            self.turns += 1
            self._cur_codex_turn_id = f"codex-turn-{self.turns}"
            return {"kind": "turn", "title": f"Turn {self.turns} started", "text": ""}

        if ev_type == "turn.completed":
            usage = obj.get("usage")
            if isinstance(usage, dict):
                inp = int(usage.get("input_tokens") or 0)
                out = int(usage.get("output_tokens") or 0)
                if inp > 0 or out > 0:
                    self.input_tokens += inp
                    self.output_tokens += out
                    self.exact_tokens = True
            return {"kind": "turn", "title": f"Turn {max(1, self.turns)} completed", "text": ""}

        if ev_type in ("item.started", "item.updated", "item.completed"):
            item = obj.get("item")
            if not isinstance(item, dict):
                return None
            itype = str(item.get("type") or "")
            item_id = str(item.get("id") or f"{self._cur_codex_turn_id}-{itype}-{len(self._tool_index)}")
            msg = self._get_or_create_msg(self._cur_codex_turn_id, ts_str)

            if itype == "reasoning":
                txt = str(item.get("text") or "").strip()
                if txt:
                    msg["thinking"] = (msg["thinking"] + ("\n\n" if msg["thinking"] else "") + txt)[:6000] if ev_type == "item.completed" and txt not in msg["thinking"] else txt[:6000]
                    return {"kind": "thinking", "title": txt.splitlines()[0][:80], "text": ""}
                return None

            if itype == "agent_message":
                txt = str(item.get("text") or "").strip()
                if txt:
                    msg["content"] = txt[:16000]
                    if ev_type == "item.completed":
                        self.plain_lines.append(txt)
                    return {"kind": "message", "title": txt.splitlines()[0][:80], "text": txt if ev_type == "item.completed" else ""}
                return None

            if itype == "command_execution":
                cmd = str(item.get("command") or "")
                out = str(item.get("aggregated_output") or "")
                tc = self._tool_index.get(item_id)
                if tc is None:
                    tc = {
                        "id": item_id,
                        "name": "exec",
                        "title": cmd.splitlines()[0][:64] or "command",
                        "input": cmd[:4000],
                        "output": out[:6000],
                    }
                    self._tool_index[item_id] = tc
                    msg["tools"].append(tc)
                else:
                    if out:
                        tc["output"] = out[:6000]
                return {"kind": "exec", "title": tc["title"], "text": ""}

            if itype == "file_change":
                changes = item.get("changes") or []
                paths = [str(c.get("path") or "") for c in changes if isinstance(c, dict)]
                summary = ", ".join(os.path.basename(p) for p in paths[:4]) or "file_change"
                tc = self._tool_index.get(item_id)
                if tc is None:
                    tc = {
                        "id": item_id,
                        "name": "edit",
                        "title": summary[:64],
                        "input": json.dumps(changes, ensure_ascii=False, indent=2)[:4000],
                        "output": str(item.get("status") or "done"),
                    }
                    self._tool_index[item_id] = tc
                    msg["tools"].append(tc)
                else:
                    tc["output"] = str(item.get("status") or "done")
                return {"kind": "edit", "title": summary[:80], "text": ""}

            if itype == "mcp_tool_call":
                tname = f"{item.get('server', 'mcp')}:{item.get('tool', 'tool')}"
                tc = self._tool_index.get(item_id)
                if tc is None:
                    tc = {
                        "id": item_id,
                        "name": tname,
                        "title": tname[:64],
                        "input": json.dumps(item.get("arguments") or {}, ensure_ascii=False, indent=2)[:4000],
                        "output": "",
                    }
                    self._tool_index[item_id] = tc
                    msg["tools"].append(tc)
                res = item.get("result") or item.get("error")
                if res is not None:
                    tc["output"] = (res if isinstance(res, str) else json.dumps(res, ensure_ascii=False))[:6000]
                return {"kind": "tool", "title": tname[:80], "text": ""}

        if ev_type in ("error", "turn.failed"):
            err = obj.get("error")
            em = err.get("message") if isinstance(err, dict) else (obj.get("message") or str(err or "error"))
            self.plain_lines.append(f"[codex error] {em}")
            return {"kind": "error", "title": str(em)[:100], "text": f"[codex error] {em}"}

        return None

    def _handle_claude(self, obj: Dict[str, Any], ts_str: str) -> Optional[Dict[str, str]]:
        ev_type = str(obj.get("type") or "")

        if ev_type == "assistant":
            m_obj = obj.get("message")
            if not isinstance(m_obj, dict):
                return None
            mid = str(m_obj.get("id") or f"claude-{len(self.assistant_messages) + 1}")
            is_new = mid not in self._msg_index
            msg = self._get_or_create_msg(mid, ts_str)
            if is_new:
                self.turns += 1

            usage = m_obj.get("usage")
            if isinstance(usage, dict):
                inp = (
                    int(usage.get("input_tokens") or 0)
                    + int(usage.get("cache_creation_input_tokens") or 0)
                    + int(usage.get("cache_read_input_tokens") or 0)
                )
                out = int(usage.get("output_tokens") or 0)
                if inp > 0 or out > 0:
                    self.input_tokens += inp
                    self.output_tokens += out
                    self.exact_tokens = True

            last_step: Optional[Dict[str, str]] = None
            blocks = m_obj.get("content") or []
            if isinstance(blocks, list):
                text_parts: List[str] = []
                think_parts: List[str] = []
                for blk in blocks:
                    if not isinstance(blk, dict):
                        continue
                    btype = str(blk.get("type") or "")
                    if btype == "thinking":
                        t = str(blk.get("thinking") or "").strip()
                        if t:
                            think_parts.append(t)
                            last_step = {"kind": "thinking", "title": t.splitlines()[0][:80], "text": ""}
                    elif btype == "text":
                        t = str(blk.get("text") or "").strip()
                        if t:
                            text_parts.append(t)
                            self.plain_lines.append(t)
                            last_step = {"kind": "message", "title": t.splitlines()[0][:80], "text": t}
                    elif btype == "tool_use":
                        tid = str(blk.get("id") or f"{mid}-tc-{len(msg['tools'])}")
                        tname = str(blk.get("name") or "tool")
                        targs = blk.get("input")
                        if isinstance(targs, dict):
                            if isinstance(targs.get("command"), str):
                                inp_prev = targs["command"]
                                title = targs["command"].splitlines()[0][:64]
                            elif targs.get("file_path") or targs.get("path"):
                                inp_prev = json.dumps(targs, ensure_ascii=False, indent=2)
                                title = os.path.basename(str(targs.get("file_path") or targs.get("path")))
                            else:
                                inp_prev = json.dumps(targs, ensure_ascii=False, indent=2)
                                title = tname
                        else:
                            inp_prev = str(targs or "")
                            title = tname
                        if tid not in self._tool_index:
                            tc = {
                                "id": tid,
                                "name": tname,
                                "title": title,
                                "input": inp_prev[:4000],
                                "output": "",
                            }
                            self._tool_index[tid] = tc
                            msg["tools"].append(tc)
                        last_step = {"kind": tname, "title": title[:80], "text": ""}
                if think_parts:
                    msg["thinking"] = "\n\n".join(think_parts)[:6000]
                if text_parts:
                    msg["content"] = "\n\n".join(text_parts)[:16000]
            return last_step

        if ev_type == "user":
            m_obj = obj.get("message")
            blocks = (m_obj.get("content") if isinstance(m_obj, dict) else None) or []
            if isinstance(blocks, list):
                for blk in blocks:
                    if not isinstance(blk, dict) or blk.get("type") != "tool_result":
                        continue
                    tid = str(blk.get("tool_use_id") or "")
                    content = blk.get("content")
                    if isinstance(content, list):
                        out_str = "\n".join(
                            str(p.get("text") or "") if isinstance(p, dict) else str(p) for p in content
                        )
                    elif isinstance(content, str):
                        out_str = content
                    else:
                        out_str = json.dumps(content, ensure_ascii=False)
                    if tid in self._tool_index:
                        self._tool_index[tid]["output"] = out_str[:6000]
            return None

        if ev_type == "result":
            usage = obj.get("usage")
            if isinstance(usage, dict) and not self.exact_tokens:
                inp = (
                    int(usage.get("input_tokens") or 0)
                    + int(usage.get("cache_creation_input_tokens") or 0)
                    + int(usage.get("cache_read_input_tokens") or 0)
                )
                out = int(usage.get("output_tokens") or 0)
                if inp > 0 or out > 0:
                    self.input_tokens = inp
                    self.output_tokens = out
                    self.exact_tokens = True
            if obj.get("num_turns"):
                self.turns = max(self.turns, int(obj["num_turns"]))
            res_txt = str(obj.get("result") or "").strip()
            if res_txt and (not self.plain_lines or self.plain_lines[-1] != res_txt):
                self.plain_lines.append(res_txt)
            return {"kind": "turn", "title": f"Completed ({max(1, self.turns)} turns)", "text": ""}

        return None
