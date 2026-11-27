"""Live localhost chat monitor, offline static replay generator, terminal watcher, and Multi-Worker Hub."""

from __future__ import annotations

import argparse
import html as html_lib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
import shlex
import subprocess
import sys
import threading
import time
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import parse_qs, urlparse

from .config import (
    ANSI_RE,
    IS_WIN,
    REPLAYS_DIR,
    STATE_DIR,
    STATS_DIR,
    atomic_write_json,
    fmt_elapsed,
    fmt_tokens,
    open_in_browser,
    pid_alive,
)
from .git_ops import collect_file_diff, git_status_lines


def write_watch_launcher(
    watch_path: str,
    log_path: str,
    backend: str,
    model: str,
    task_label: str,
    cwd: str,
) -> None:
    os.makedirs(os.path.dirname(watch_path), exist_ok=True)
    title = f"AGY Worker · {backend.upper()} [{model}] · {task_label}"
    script = f"""#!/bin/bash
printf '\\033]0;%s\\007' {shlex.quote(title)}
clear
echo "══════════════════════════════════════════════════════════════════"
echo "  AGY Worker Live Watch"
echo "  Backend : {backend} ({model})"
echo "  Task    : {task_label}"
echo "  CWD     : {cwd}"
echo "  Log     : {log_path}"
echo "  (Live steps stream below — press Ctrl+C to close)"
echo "══════════════════════════════════════════════════════════════════"
echo ""
tail -n 120 -f {shlex.quote(log_path)}
"""
    with open(watch_path, "w", encoding="utf-8") as fh:
        fh.write(script)
    os.chmod(watch_path, 0o755)


def open_watch_terminal(watch_path: str, terminal_pref: str = "auto") -> bool:
    if not os.path.isfile(watch_path):
        print(f"Error: watch launcher not found: {watch_path}", file=sys.stderr)
        return False

    if IS_WIN:
        try:
            log_guess = watch_path.replace("watch-", "").replace(".command", ".log")
            subprocess.Popen(
                ["powershell", "-NoExit", "-Command", f"Get-Content -Path '{log_guess}' -Wait -Tail 120"],
                creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0),
            )
            return True
        except Exception:
            print(f"Open log: {watch_path}")
            return True

    if sys.platform != "darwin":
        print(f"Run in another terminal: {watch_path}")
        return True

    pref = (terminal_pref or "auto").lower()
    if pref == "ghostty" and os.path.isdir("/Applications/Ghostty.app"):
        subprocess.Popen(["open", "-na", "Ghostty", "--args", "-e", watch_path])
        return True
    if pref == "iterm" and os.path.isdir("/Applications/iTerm.app"):
        subprocess.Popen(["open", "-a", "iTerm", watch_path])
        return True
    if pref == "terminal":
        subprocess.Popen(["open", "-a", "Terminal", watch_path])
        return True

    if os.path.isdir("/Applications/iTerm.app"):
        subprocess.Popen(["open", "-a", "iTerm", watch_path])
        return True
    subprocess.Popen(["open", watch_path])
    return True


def list_running_peers() -> List[Dict[str, Any]]:
    peers: List[Dict[str, Any]] = []
    if not os.path.isdir(STATE_DIR):
        return peers
    now = time.time()
    for name in sorted(os.listdir(STATE_DIR)):
        if not name.endswith(".json"):
            continue
        try:
            with open(os.path.join(STATE_DIR, name), "r", encoding="utf-8") as fh:
                d = json.load(fh)
        except Exception:
            continue
        if d.get("status") != "running":
            continue
        pid = int(d.get("pid") or 0)
        if not pid_alive(pid):
            continue
        started = float(d.get("started_at") or now)
        peers.append(
            {
                "id": str(d.get("id") or ""),
                "backend": str(d.get("backend") or "devin"),
                "model": str(d.get("model") or ""),
                "task": str(d.get("task") or ""),
                "cwd": str(d.get("cwd") or ""),
                "watch_url": str(d.get("watch_url") or ""),
                "elapsed": fmt_elapsed(now - started),
                "idle_seconds": int(d.get("idle_seconds") or 0),
                "live_tokens": int(d.get("live_tokens") or 0),
                "current_action": str(d.get("current_action") or ""),
            }
        )
    return peers


def build_chat_page_html(
    backend: str,
    model: str,
    task_label: str,
    work_cwd: str,
    job_id_str: str,
    static_snapshot: Optional[Dict[str, Any]] = None,
) -> bytes:
    """Build chat-style monitor HTML (supports live polling, verify/guard badges, and 100% offline replay)."""
    esc_title = html_lib.escape(f"{backend.upper()} [{model}] · {task_label}")
    esc_cwd = html_lib.escape(work_cwd)
    esc_undo = html_lib.escape(f"agy-worker undo {job_id_str}")
    esc_jid = html_lib.escape(job_id_str)
    static_js = (
        json.dumps(static_snapshot, ensure_ascii=False).replace("</", "<\\/")
        if static_snapshot is not None
        else "null"
    )
    offline_tag = '<span class="pill" style="background:#1e293b;color:#93c5fd">离线回放</span>' if static_snapshot is not None else ""

    return f"""<!doctype html>
<html><head><meta charset="utf-8"><title>AGY Worker · {esc_title}</title>
<style>
  * {{ box-sizing: border-box; }}
  :root {{
    --bg: #0b0d12; --surface: #12161f; --surface2: #171c28; --border: #232a38;
    --text: #e6edf3; --muted: #8b949e; --accent: #38bdf8; --purple: #c084fc;
    --green: #4ade80; --amber: #fbbf24; --red: #f87171;
  }}
  body {{ margin:0; background:var(--bg); color:var(--text); font:14px/1.6 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif; height:100vh; display:flex; flex-direction:column; }}
  code, pre {{ font-family:ui-monospace,SFMono-Regular,Menlo,Monaco,monospace; }}
  header {{ background:var(--surface); border-bottom:1px solid var(--border); padding:10px 18px; display:flex; justify-content:space-between; align-items:center; gap:12px; flex-wrap:wrap; flex-shrink:0; }}
  .title-row {{ display:flex; align-items:center; gap:8px; flex-wrap:wrap; }}
  .title {{ color:var(--accent); font-weight:600; font-size:14px; }}
  .meta {{ color:var(--muted); font-size:12px; display:flex; gap:12px; align-items:center; flex-wrap:wrap; margin-top:2px; font-family:ui-monospace,Menlo,monospace; }}
  .pill {{ padding:2px 9px; border-radius:999px; font-size:11px; font-weight:600; background:#1f2937; color:var(--text); }}
  .pill.run {{ background:#163324; color:var(--green); }}
  .pill.warn {{ background:#3b2d10; color:var(--amber); }}
  .pill.err {{ background:#3b161b; color:var(--red); }}
  .pill.info {{ background:#17253a; color:#7dd3fc; }}
  .actions {{ display:flex; gap:8px; align-items:center; }}
  button {{ background:#1c2331; color:var(--text); border:1px solid #2e384d; border-radius:7px; padding:5px 11px; cursor:pointer; font-size:12px; transition:background .15s; }}
  button:hover {{ background:#273145; }}
  button:disabled {{ opacity:.45; cursor:not-allowed; }}
  button.kill {{ background:#38161c; border-color:#7f1d1d; color:#fca5a5; }}
  button.kill:hover:not(:disabled) {{ background:#521c25; }}
  .peer-bar {{ display:none; background:#0f131c; border-bottom:1px solid var(--border); padding:6px 18px; gap:8px; align-items:center; overflow-x:auto; flex-shrink:0; }}
  .peer-bar.show {{ display:flex; }}
  .peer-lbl {{ font-size:11px; color:var(--muted); white-space:nowrap; }}
  .peer-pill {{ text-decoration:none; font-size:12px; padding:3px 10px; border-radius:999px; border:1px solid #273247; color:#cbd5e1; background:#151b28; white-space:nowrap; }}
  .peer-pill:hover {{ border-color:var(--accent); color:var(--text); }}
  .peer-pill.cur {{ border-color:var(--accent); background:#13253b; color:var(--accent); font-weight:600; }}
  .layout {{ flex:1; min-height:0; display:grid; grid-template-columns: 1fr 320px; }}
  @media (max-width: 960px) {{ .layout {{ grid-template-columns: 1fr; }} .sidebar {{ display:none; }} }}
  .chat-pane {{ overflow-y:auto; padding:18px 22px 28px; display:flex; flex-direction:column; gap:16px; }}
  .msg {{ display:flex; flex-direction:column; max-width:920px; width:100%; margin:0 auto; }}
  .msg.user {{ align-items:flex-end; }}
  .msg.assistant {{ align-items:flex-start; }}
  .msg.system {{ align-items:stretch; }}
  .msg-head {{ font-size:11px; color:var(--muted); margin-bottom:4px; display:flex; gap:8px; align-items:center; }}
  .bubble {{ border-radius:12px; padding:12px 16px; border:1px solid var(--border); max-width:100%; width:100%; }}
  .msg.user .bubble {{ background:#142033; border-color:#23395b; max-width:86%; width:auto; }}
  .msg.assistant .bubble {{ background:var(--surface); border-color:var(--border); }}
  .msg.system .bubble {{ background:#101723; border-color:#26344a; }}
  .bubble p {{ margin:0 0 8px; }}
  .bubble p:last-child {{ margin-bottom:0; }}
  .bubble ul {{ margin:4px 0 8px 20px; padding:0; }}
  .bubble code {{ background:#1d2433; padding:1px 5px; border-radius:4px; font-size:12.5px; color:#93c5fd; }}
  .bubble pre {{ background:#0a0d13; border:1px solid #1f2636; border-radius:8px; padding:10px 12px; overflow:auto; font-size:12px; margin:8px 0; }}
  .bubble pre code {{ background:none; padding:0; color:#e6edf3; }}
  details.block {{ margin:6px 0; border:1px solid #222a3a; border-radius:8px; background:#0e121b; overflow:hidden; }}
  details.block summary {{ cursor:pointer; padding:7px 11px; font-size:12px; color:#94a3b8; display:flex; align-items:center; gap:8px; user-select:none; list-style:none; }}
  details.block summary::-webkit-details-marker {{ display:none; }}
  details.block summary:hover {{ background:#161c2a; color:var(--text); }}
  details.block.think summary {{ color:#a78bfa; }}
  details.block .body {{ padding:9px 12px; border-top:1px solid #1e2534; font-size:12px; white-space:pre-wrap; word-break:break-word; max-height:360px; overflow:auto; color:#cbd5e1; font-family:ui-monospace,Menlo,monospace; }}
  .tool-tag {{ background:#1e293b; color:var(--accent); padding:1px 6px; border-radius:4px; font-family:ui-monospace,Menlo,monospace; font-size:11px; }}
  .tool-sec-lbl {{ color:var(--muted); font-size:11px; margin:6px 0 3px; text-transform:uppercase; letter-spacing:.04em; }}
  .typing {{ max-width:920px; width:100%; margin:0 auto; display:flex; align-items:center; gap:9px; color:var(--muted); font-size:12.5px; padding:8px 12px; border-radius:10px; background:#111622; border:1px dashed #243044; }}
  .dot {{ width:8px; height:8px; border-radius:50%; background:var(--green); animation:pulse 1.3s infinite; }}
  @keyframes pulse {{ 0%,100% {{ opacity:1; transform:scale(1); }} 50% {{ opacity:.35; transform:scale(.85); }} }}
  .sidebar {{ border-left:1px solid var(--border); background:var(--surface); display:flex; flex-direction:column; min-height:0; }}
  .tabs {{ display:flex; border-bottom:1px solid var(--border); }}
  .tab {{ flex:1; padding:9px; text-align:center; font-size:12px; color:var(--muted); cursor:pointer; border-bottom:2px solid transparent; }}
  .tab.active {{ color:var(--accent); border-bottom-color:var(--accent); font-weight:600; }}
  .side-body {{ flex:1; overflow:auto; padding:10px 12px; font-family:ui-monospace,Menlo,monospace; font-size:12px; }}
  .file-row {{ padding:6px 8px; border-radius:6px; cursor:pointer; display:flex; gap:8px; align-items:center; color:#bae6fd; }}
  .file-row:hover {{ background:#1b2333; }}
  .file-st {{ font-weight:700; min-width:18px; color:var(--amber); }}
  .raw-log {{ white-space:pre-wrap; word-break:break-word; color:#94a3b8; margin:0; }}
  .modal-bg {{ position:fixed; inset:0; background:rgba(0,0,0,.68); display:none; align-items:center; justify-content:center; padding:24px; z-index:50; }}
  .modal-bg.open {{ display:flex; }}
  .modal {{ background:var(--surface); border:1px solid var(--border); border-radius:12px; width:min(960px,95vw); max-height:85vh; display:flex; flex-direction:column; overflow:hidden; }}
  .modal-h {{ padding:10px 14px; border-bottom:1px solid var(--border); display:flex; justify-content:space-between; align-items:center; font-family:ui-monospace,Menlo,monospace; font-size:12.5px; }}
  .modal-b {{ overflow:auto; padding:12px 14px; background:#0a0d13; font-family:ui-monospace,Menlo,monospace; font-size:12px; line-height:1.5; }}
  .d-add {{ color:#4ade80; background:rgba(74,222,128,.08); }}
  .d-del {{ color:#f87171; background:rgba(248,113,113,.08); }}
  .d-hunk {{ color:#38bdf8; }}
</style></head><body>
<header>
  <div>
    <div class="title-row">
      <span class="title" id="hdrTitle">⚙ {esc_title}</span>
      <span id="st" class="pill run">running</span>
      <span id="verifyPill" class="pill" style="display:none"></span>
      <span id="guardPill" class="pill" style="display:none"></span>
      <span id="wtPill" class="pill info" style="display:none">worktree</span>
      {offline_tag}
    </div>
    <div class="meta">
      <span id="dur">耗时 0s</span>
      <span id="hb">活跃 0s 前</span>
      <span id="tok">统计中</span>
      <span>{esc_cwd}</span>
    </div>
  </div>
  <div class="actions">
    <button onclick="copyUndo()" title="复制一键撤销命令">复制回滚命令</button>
    <button id="popBtn" onclick="fetch('/pop')" title="在本地终端中 tail -f 查看">弹出终端</button>
    <button class="kill" id="killBtn" onclick="killJob()">终止任务</button>
  </div>
</header>
<div id="peerBar" class="peer-bar"></div>
<div class="layout">
  <div id="chatPane" class="chat-pane">
    <div id="chatList" style="display:flex;flex-direction:column;gap:16px;"></div>
    <div id="typing" class="typing"><span class="dot"></span><span id="typingTxt">Worker 正在启动并分析任务...</span></div>
  </div>
  <aside class="sidebar">
    <div class="tabs">
      <div id="tabFiles" class="tab active" onclick="switchTab('files')">改动文件 (<span id="fileCount">0</span>)</div>
      <div id="tabLog" class="tab" onclick="switchTab('log')">原始日志</div>
    </div>
    <div id="sideFiles" class="side-body"><div style="color:var(--muted)">暂无文件变更</div></div>
    <div id="sideLog" class="side-body" style="display:none"><pre id="rawLog" class="raw-log">Loading...</pre></div>
  </aside>
</div>
<div id="diffModal" class="modal-bg" onclick="if(event.target===this)closeDiff()">
  <div class="modal">
    <div class="modal-h"><span id="diffTitle">Diff</span><button onclick="closeDiff()">关闭</button></div>
    <div id="diffBody" class="modal-b"></div>
  </div>
</div>
<script>
window.__STATIC_SNAPSHOT__ = {static_js};
const CUR_JOB_ID = '{esc_jid}';
const openKeys = new Set();
let curTab = 'files';
let lastFingerprint = '';
let lastStatus = 'running';

function esc(s) {{ return String(s || '').replace(/[&<>]/g, c => ({{'&':'&amp;','<':'&lt;','>':'&gt;'}}[c])); }}
function copyUndo() {{
  navigator.clipboard?.writeText('{esc_undo}');
  alert('已复制回滚命令：\\n{esc_undo}');
}}
function switchTab(t) {{
  curTab = t;
  document.getElementById('tabFiles').className = 'tab' + (t==='files'?' active':'');
  document.getElementById('tabLog').className = 'tab' + (t==='log'?' active':'');
  document.getElementById('sideFiles').style.display = t==='files' ? '' : 'none';
  document.getElementById('sideLog').style.display = t==='log' ? '' : 'none';
}}
async function killJob() {{
  if (!confirm('确认强制终止该 Worker 及其所有子进程？')) return;
  document.getElementById('killBtn').disabled = true;
  await fetch('/kill', {{ method: 'POST' }});
}}
function renderDiffLines(diffText) {{
  return (diffText || '(empty)').split('\\n').map(ln => {{
    const cls = ln.startsWith('+') && !ln.startsWith('+++') ? 'd-add' : (ln.startsWith('-') && !ln.startsWith('---') ? 'd-del' : (ln.startsWith('@@') ? 'd-hunk' : ''));
    return `<div class="${{cls}}">${{esc(ln)}}</div>`;
  }}).join('');
}}
async function openDiff(fileLine) {{
  document.getElementById('diffTitle').textContent = fileLine;
  document.getElementById('diffBody').textContent = 'Loading diff...';
  document.getElementById('diffModal').classList.add('open');
  if (window.__STATIC_SNAPSHOT__) {{
    const diffs = window.__STATIC_SNAPSHOT__.file_diffs || {{}};
    document.getElementById('diffBody').innerHTML = renderDiffLines(diffs[fileLine] || '(离线快照未收录该文件 Diff)');
    return;
  }}
  try {{
    const r = await fetch('/diff?file=' + encodeURIComponent(fileLine));
    const d = await r.json();
    document.getElementById('diffBody').innerHTML = renderDiffLines(d.diff);
  }} catch (e) {{
    document.getElementById('diffBody').textContent = '无法读取 Diff（任务已退出，请用 agy-worker open 查看离线回放）';
  }}
}}
function closeDiff() {{ document.getElementById('diffModal').classList.remove('open'); }}

function renderMd(text) {{
  if (!text) return '';
  const blocks = text.split(/```/);
  return blocks.map((blk, i) => {{
    if (i % 2 === 1) {{
      const lines = blk.split('\\n');
      const code = lines.length > 1 && /^[a-zA-Z0-9_-]+$/.test(lines[0].trim()) ? lines.slice(1).join('\\n') : blk;
      return `<pre><code>${{esc(code)}}</code></pre>`;
    }}
    let h = esc(blk);
    h = h.replace(/`([^`\\n]+)`/g, '<code>$1</code>');
    h = h.replace(/\\*\\*([^*\\n]+)\\*\\*/g, '<strong>$1</strong>');
    return h.split('\\n\\n').map(p => {{
      const trimmed = p.trim();
      if (!trimmed) return '';
      if (/^[-*] /.test(trimmed)) {{
        const lis = trimmed.split('\\n').map(l => `<li>${{l.replace(/^[-*]\\s+/, '')}}</li>`).join('');
        return `<ul>${{lis}}</ul>`;
      }}
      return `<p>${{trimmed.replace(/\\n/g, '<br>')}}</p>`;
    }}).join('');
  }}).join('');
}}

function rememberDetails() {{
  document.querySelectorAll('details[data-k]').forEach(el => {{
    if (el.open) openKeys.add(el.dataset.k); else openKeys.delete(el.dataset.k);
  }});
}}

function renderMessages(msgs, backendLabel) {{
  rememberDetails();
  const fp = JSON.stringify(msgs);
  if (fp === lastFingerprint) return;
  lastFingerprint = fp;
  const pane = document.getElementById('chatPane');
  const atBottom = (pane.scrollTop + pane.clientHeight) >= (pane.scrollHeight - 60);

  const html = msgs.map((m) => {{
    if (m.role === 'user') {{
      const lines = (m.content || '').split('\\n');
      const k = 'u-' + m.id;
      if (lines.length > 12) {{
        const preview = lines.slice(0, 6).join('\\n');
        const isOpen = openKeys.has(k) ? ' open' : '';
        return `<div class="msg user"><div class="msg-head"><span>主模型派单 (Spec)</span><span>${{esc(m.ts)}}</span></div><div class="bubble">${{renderMd(preview)}}<details class="block" data-k="${{k}}"${{isOpen}}><summary>展开完整派单内容（共 ${{lines.length}} 行）</summary><div class="body">${{esc(m.content)}}</div></details></div></div>`;
      }}
      return `<div class="msg user"><div class="msg-head"><span>主模型派单 (Spec)</span><span>${{esc(m.ts)}}</span></div><div class="bubble">${{renderMd(m.content)}}</div></div>`;
    }}
    if (m.role === 'system') {{
      return `<div class="msg system"><div class="msg-head"><span>🛡 自动质检 / 系统事件</span><span>${{esc(m.ts)}}</span></div><div class="bubble">${{renderMd(m.content)}}</div></div>`;
    }}
    let inner = '';
    if (m.thinking) {{
      const tk = 'th-' + m.id;
      const isOpen = openKeys.has(tk) ? ' open' : '';
      inner += `<details class="block think" data-k="${{tk}}"${{isOpen}}><summary>💭 思考过程（${{m.thinking.length}} 字）</summary><div class="body">${{esc(m.thinking)}}</div></details>`;
    }}
    if (m.tools && m.tools.length) {{
      inner += m.tools.map((tc) => {{
        const ck = 'tc-' + tc.id;
        const isOpen = openKeys.has(ck) ? ' open' : '';
        const outSec = tc.output ? `<div class="tool-sec-lbl">Output</div><div>${{esc(tc.output)}}</div>` : `<div class="tool-sec-lbl" style="color:var(--amber)">执行中 / 无输出</div>`;
        return `<details class="block" data-k="${{ck}}"${{isOpen}}><summary><span class="tool-tag">${{esc(tc.name)}}</span><span>${{esc(tc.title)}}</span></summary><div class="body"><div class="tool-sec-lbl">Input</div><div>${{esc(tc.input)}}</div>${{outSec}}</div></details>`;
      }}).join('');
    }}
    if (m.content) {{
      inner += `<div style="margin-top:${{inner ? '8px' : '0'}}">${{renderMd(m.content)}}</div>`;
    }}
    return `<div class="msg assistant"><div class="msg-head"><span>⚙ ${{esc(backendLabel)}}</span><span>${{esc(m.ts)}}</span></div><div class="bubble">${{inner || '<span style="color:var(--muted)">...</span>'}}</div></div>`;
  }}).join('');

  document.getElementById('chatList').innerHTML = html;
  if (atBottom) pane.scrollTop = pane.scrollHeight;
}}

function applyState(d) {{
  lastStatus = d.status;
  document.getElementById('hdrTitle').textContent = `⚙ ${{d.backend.toUpperCase()}} [${{d.model}}] · ${{d.task}}`;
  const stEl = document.getElementById('st');
  stEl.textContent = d.status + (d.kill_reason ? ' (' + d.kill_reason + ')' : '');
  stEl.className = 'pill ' + (d.status === 'running' ? (d.idle_seconds >= 60 ? 'warn' : 'run') : (d.status === 'done' ? 'run' : 'err'));

  const vEl = document.getElementById('verifyPill');
  if (d.verify_status) {{
    vEl.style.display = '';
    if (d.verify_status === 'pass') {{ vEl.className = 'pill run'; vEl.textContent = '✅ Verify PASS'; }}
    else if (d.verify_status === 'fail') {{ vEl.className = 'pill err'; vEl.textContent = '❌ Verify FAIL'; }}
    else {{ vEl.className = 'pill warn'; vEl.textContent = '⏳ Verifying...'; }}
  }} else {{
    vEl.style.display = 'none';
  }}

  const gEl = document.getElementById('guardPill');
  if (d.path_violations && d.path_violations > 0) {{
    gEl.style.display = '';
    gEl.className = 'pill warn';
    gEl.textContent = `🛡 拦截越界 ${{d.path_violations}} 项`;
  }} else {{
    gEl.style.display = 'none';
  }}

  const wtEl = document.getElementById('wtPill');
  wtEl.style.display = d.worktree ? '' : 'none';

  document.getElementById('dur').textContent = '耗时 ' + d.elapsed;
  const hbEl = document.getElementById('hb');
  if (d.status === 'running') {{
    hbEl.textContent = d.idle_seconds >= 60 ? ('⚠ 停滞 ' + d.idle_str) : ('活跃 ' + d.idle_str + ' 前');
    hbEl.style.color = d.idle_seconds >= 60 ? '#fbbf24' : '#4ade80';
  }} else {{
    hbEl.textContent = '已结束';
    hbEl.style.color = '#8b949e';
  }}
  document.getElementById('tok').textContent = d.tokens_str ? (d.tokens_str + ' tok · ' + d.turns + ' 轮') : '计费统计中';

  const peers = d.peers || [];
  const pBar = document.getElementById('peerBar');
  if (!window.__STATIC_SNAPSHOT__ && peers.length > 1) {{
    pBar.className = 'peer-bar show';
    pBar.innerHTML = '<span class="peer-lbl">并行任务切换：</span>' + peers.map(p => {{
      const isCur = p.id === CUR_JOB_ID;
      const href = p.watch_url || '#';
      const label = `${{isCur ? '● ' : '◐ '}}${{p.task}} (${{p.model}} · ${{p.elapsed}})`;
      return `<a class="peer-pill${{isCur ? ' cur' : ''}}" href="${{esc(href)}}">${{esc(label)}}</a>`;
    }}).join('');
  }} else {{
    pBar.className = 'peer-bar';
  }}

  renderMessages(d.messages || [], `${{d.backend.toUpperCase()}} [${{d.model}}]`);

  const typing = document.getElementById('typing');
  if (d.status === 'running') {{
    typing.style.display = 'flex';
    document.getElementById('typingTxt').textContent = d.current_action ? (`正在执行：${{d.current_action}}`) : '正在思考 / 等待下一步工具调用...';
  }} else {{
    typing.style.display = 'none';
    document.getElementById('killBtn').disabled = true;
  }}

  document.getElementById('fileCount').textContent = (d.files || []).length;
  document.getElementById('sideFiles').innerHTML = (d.files || []).length
    ? d.files.map(f => {{
        const st = f.slice(0,2).trim() || 'M';
        const name = f.length > 3 ? f.slice(3) : f;
        return `<div class="file-row" onclick="openDiff(${{JSON.stringify(f)}})"><span class="file-st">${{esc(st)}}</span><span>${{esc(name)}}</span></div>`;
      }}).join('')
    : '<div style="color:var(--muted)">暂无文件变更</div>';

  document.getElementById('rawLog').textContent = d.log || '(等待输出...)';
}}

async function tick() {{
  if (window.__STATIC_SNAPSHOT__) {{
    document.getElementById('popBtn').style.display = 'none';
    document.getElementById('killBtn').style.display = 'none';
    applyState(window.__STATIC_SNAPSHOT__);
    return;
  }}
  try {{
    const r = await fetch('/events');
    const d = await r.json();
    applyState(d);
    if (d.status === 'running') {{
      setTimeout(tick, 700);
    }}
  }} catch (e) {{
    const stEl = document.getElementById('st');
    if (lastStatus === 'running') {{
      stEl.textContent = '已完成（连接已关闭）';
      stEl.className = 'pill run';
    }}
    document.getElementById('typing').style.display = 'none';
    document.getElementById('killBtn').disabled = true;
  }}
}}
tick();
</script></body></html>""".encode("utf-8")


def save_offline_replay(
    job_id: str,
    state: Dict[str, Any],
    live_ctx: Dict[str, Any],
    log_path: str,
    cwd: str,
) -> Optional[str]:
    """Persist a self-contained static offline HTML replay + compact metadata index."""
    try:
        os.makedirs(REPLAYS_DIR, exist_ok=True)
        try:
            with open(log_path, "r", encoding="utf-8", errors="replace") as fh:
                log_txt = ANSI_RE.sub("", fh.read())[-65536:]
        except OSError:
            log_txt = ""

        files = git_status_lines(cwd) or list(live_ctx.get("files") or [])
        file_diffs: Dict[str, str] = {}
        for f_line in files[:25]:
            file_diffs[f_line] = collect_file_diff(cwd, f_line)

        started = float(state.get("started_at") or time.time())
        finished = float(state.get("finished_at") or time.time())
        tot_tok = int(state.get("tokens_saved") or state.get("live_tokens") or 0)
        backend = str(state.get("backend") or "devin")
        model = str(state.get("model") or "")
        task_label = str(state.get("task") or "")

        snapshot = {
            "id": job_id,
            "backend": backend,
            "model": model,
            "task": task_label,
            "cwd": cwd,
            "status": str(state.get("status") or "done"),
            "kill_reason": str(state.get("kill_reason") or ""),
            "verify_status": str(state.get("verify_status") or ""),
            "path_violations": int(state.get("path_violations") or 0),
            "worktree": bool(state.get("worktree")),
            "elapsed": fmt_elapsed(finished - started),
            "idle_seconds": 0,
            "idle_str": "0s",
            "current_action": "",
            "tokens_str": fmt_tokens(tot_tok) if tot_tok > 0 else "",
            "turns": int(live_ctx.get("turns") or 0),
            "messages": list(live_ctx.get("messages") or [])[-80:],
            "files": files[:60],
            "file_diffs": file_diffs,
            "log": log_txt,
        }

        html_bytes = build_chat_page_html(
            backend=backend,
            model=model,
            task_label=task_label,
            work_cwd=cwd,
            job_id_str=job_id,
            static_snapshot=snapshot,
        )
        html_path = os.path.join(REPLAYS_DIR, f"{job_id}.html")
        tmp_h = f"{html_path}.tmp.{os.getpid()}"
        with open(tmp_h, "wb") as fh:
            fh.write(html_bytes)
        os.replace(tmp_h, html_path)

        meta = {
            "id": job_id,
            "backend": backend,
            "model": model,
            "task": task_label,
            "cwd": cwd,
            "status": snapshot["status"],
            "verify_status": snapshot["verify_status"],
            "kill_reason": snapshot["kill_reason"],
            "elapsed": snapshot["elapsed"],
            "tokens_saved": tot_tok,
            "turns": snapshot["turns"],
            "changed_files": int(state.get("changed_files") or len(files)),
            "finished_at": finished,
            "html_path": html_path,
        }
        atomic_write_json(os.path.join(REPLAYS_DIR, f"{job_id}.meta.json"), meta)

        latest_link = os.path.join(REPLAYS_DIR, "latest.html")
        try:
            if os.path.islink(latest_link) or os.path.exists(latest_link):
                os.remove(latest_link)
            os.symlink(html_path, latest_link)
        except OSError:
            pass

        return html_path
    except Exception:
        return None


def list_replay_metas(limit: int = 30) -> List[Dict[str, Any]]:
    if not os.path.isdir(REPLAYS_DIR):
        return []
    metas: List[Dict[str, Any]] = []
    for name in os.listdir(REPLAYS_DIR):
        if not name.endswith(".meta.json"):
            continue
        try:
            with open(os.path.join(REPLAYS_DIR, name), "r", encoding="utf-8") as fh:
                d = json.load(fh)
            if isinstance(d, dict) and os.path.isfile(str(d.get("html_path") or "")):
                metas.append(d)
        except Exception:
            continue
    metas.sort(key=lambda m: float(m.get("finished_at") or 0.0), reverse=True)
    return metas[:limit]


def start_watch_server(
    watch_path: str,
    log_path: str,
    backend: str,
    model: str,
    task_label: str,
    terminal_pref: str,
    state_ref: Dict[str, Any],
    live_ctx: Dict[str, Any],
    kill_callback: Any,
) -> Tuple[Optional[ThreadingHTTPServer], str]:
    """Chat-style localhost live monitor with thinking/tool cards, peer switcher, diff viewer & zero auto-pop."""
    last_pop = [0.0]
    pop_lock = threading.Lock()
    work_cwd = str(state_ref.get("work_cwd") or state_ref.get("cwd") or "")
    job_id_str = str(state_ref.get("id") or "")

    def _trigger_pop() -> bool:
        now = time.time()
        with pop_lock:
            if now - last_pop[0] < 2.0:
                return False
            last_pop[0] = now
        try:
            return open_watch_terminal(watch_path, terminal_pref)
        except Exception:
            return False

    page_html = build_chat_page_html(
        backend=backend,
        model=model,
        task_label=task_label,
        work_cwd=work_cwd,
        job_id_str=job_id_str,
        static_snapshot=None,
    )

    class _Handler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:
            return

        def do_POST(self) -> None:
            path = self.path.split("?", 1)[0]
            if path == "/kill":
                try:
                    kill_callback("killed via live-watch UI")
                except Exception:
                    pass
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(b'{"ok":true}')
                return
            self.send_response(404)
            self.end_headers()

        def do_GET(self) -> None:
            parsed = urlparse(self.path)
            path = parsed.path
            if path == "/favicon.ico":
                self.send_response(204)
                self.end_headers()
                return
            if path == "/diff":
                qs = parse_qs(parsed.query)
                target_file = (qs.get("file") or [""])[0]
                diff_txt = collect_file_diff(str(state_ref.get("work_cwd") or work_cwd), target_file)
                payload = json.dumps({"file": target_file, "diff": diff_txt}, ensure_ascii=False).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(payload)
                return
            if path in ("/events", "/log"):
                try:
                    with open(log_path, "r", encoding="utf-8", errors="replace") as fh:
                        txt = fh.read()
                except OSError:
                    txt = ""
                txt = ANSI_RE.sub("", txt)
                started = float(state_ref.get("started_at") or time.time())
                fin = state_ref.get("finished_at")
                dur = (float(fin) - started) if fin else (time.time() - started)
                idle_sec = float(state_ref.get("idle_seconds") or 0.0)
                live_tok = int(state_ref.get("live_tokens") or state_ref.get("tokens_saved") or 0)
                payload = json.dumps(
                    {
                        "id": job_id_str,
                        "backend": state_ref.get("backend", backend),
                        "model": state_ref.get("model", model),
                        "task": state_ref.get("task", task_label),
                        "status": state_ref.get("status", "running"),
                        "verify_status": state_ref.get("verify_status", ""),
                        "path_violations": int(state_ref.get("path_violations") or 0),
                        "worktree": bool(state_ref.get("worktree")),
                        "kill_reason": state_ref.get("kill_reason", ""),
                        "elapsed": fmt_elapsed(dur),
                        "idle_seconds": int(idle_sec),
                        "idle_str": fmt_elapsed(idle_sec),
                        "current_action": state_ref.get("current_action", ""),
                        "tokens_str": fmt_tokens(live_tok) if live_tok > 0 else "",
                        "turns": int(live_ctx.get("turns") or 0),
                        "peers": list_running_peers(),
                        "messages": list(live_ctx.get("messages") or [])[-60:],
                        "steps": list(live_ctx.get("steps") or [])[-80:],
                        "files": list(live_ctx.get("files") or [])[:60],
                        "log": txt[-65536:],
                        "text": txt[-65536:],
                    },
                    ensure_ascii=False,
                ).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(payload)
                return
            if path == "/pop":
                _trigger_pop()
                self.send_response(204)
                self.end_headers()
                return

            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(page_html)

    try:
        server = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
        server.daemon_threads = True
        port = server.server_address[1]
        t = threading.Thread(target=server.serve_forever, daemon=True)
        t.start()
        return server, f"http://127.0.0.1:{port}"
    except Exception:
        return None, ""


def cmd_hub(raw_args: List[str]) -> int:
    """Single-entry Multi-Worker Hub serving all live parallel workers & offline replays in one tab."""
    parser = argparse.ArgumentParser(prog="agy-worker hub")
    parser.add_argument("--port", type=int, default=18765, help="Local port (default: 18765)")
    parser.add_argument("--no-open", action="store_true", help="Do not auto-open browser")
    args = parser.parse_args(raw_args)

    hub_html = """<!doctype html>
<html><head><meta charset="utf-8"><title>AGY Worker Hub</title>
<style>
  * { box-sizing:border-box; }
  :root { --bg:#0b0d12; --surface:#12161f; --border:#232a38; --text:#e6edf3; --muted:#8b949e; --accent:#38bdf8; --green:#4ade80; --amber:#fbbf24; --red:#f87171; }
  body { margin:0; background:var(--bg); color:var(--text); font:13px/1.5 -apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif; height:100vh; display:flex; flex-direction:column; }
  header { background:var(--surface); border-bottom:1px solid var(--border); padding:10px 18px; display:flex; justify-content:space-between; align-items:center; gap:12px; }
  .brand { font-weight:700; color:var(--accent); font-size:15px; display:flex; align-items:center; gap:8px; }
  .summary { display:flex; gap:16px; font-family:ui-monospace,Menlo,monospace; font-size:12px; color:var(--muted); }
  .summary strong { color:var(--green); }
  .main { flex:1; min-height:0; display:grid; grid-template-columns: 310px 1fr; }
  aside { border-right:1px solid var(--border); background:var(--surface); overflow-y:auto; padding:10px; display:flex; flex-direction:column; gap:14px; }
  .sec-title { font-size:11px; text-transform:uppercase; letter-spacing:.05em; color:var(--muted); padding:2px 6px; display:flex; justify-content:space-between; }
  .item { padding:9px 10px; border-radius:9px; border:1px solid transparent; cursor:pointer; background:#0e121b; margin-top:6px; transition:border-color .15s, background .15s; }
  .item:hover { border-color:#2d3a52; background:#141a27; }
  .item.active { border-color:var(--accent); background:#132338; }
  .item-top { display:flex; justify-content:space-between; align-items:center; gap:6px; font-weight:600; font-size:12.5px; }
  .item-sub { font-size:11px; color:var(--muted); font-family:ui-monospace,Menlo,monospace; margin-top:3px; display:flex; justify-content:space-between; gap:6px; }
  .st-run { color:var(--green); } .st-done { color:var(--green); } .st-err { color:var(--red); } .st-warn { color:var(--amber); }
  .viewport { position:relative; background:var(--bg); display:flex; align-items:center; justify-content:center; }
  iframe { width:100%; height:100%; border:0; background:var(--bg); }
  .empty { color:var(--muted); text-align:center; padding:40px; }
</style></head><body>
<header>
  <div class="brand">⚙ AGY Worker Hub <span style="font-size:11px;color:var(--muted);font-weight:400">多任务单入口总控台</span></div>
  <div class="summary" id="sum">Loading...</div>
</header>
<div class="main">
  <aside>
    <div>
      <div class="sec-title"><span>运行中 (Running)</span><span id="runCnt">0</span></div>
      <div id="runList"></div>
    </div>
    <div>
      <div class="sec-title"><span>离线回放历史 (Replays)</span><span id="histCnt">0</span></div>
      <div id="histList"></div>
    </div>
  </aside>
  <div class="viewport" id="vp">
    <div class="empty">点击左侧任意运行中任务或历史回放即可在此查看完整对话与 Diff</div>
  </div>
</div>
<script>
let selectedKey = '';
function esc(s){ return String(s||'').replace(/[&<>]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;'}[c])); }
function selectItem(key, src) {
  selectedKey = key;
  const vp = document.getElementById('vp');
  vp.innerHTML = `<iframe src="${esc(src)}"></iframe>`;
  refresh(false);
}
async function refresh(autoPick) {
  try {
    const r = await fetch('/api/overview');
    const d = await r.json();
    document.getElementById('sum').innerHTML =
      `<span>运行中: <strong>${d.running.length}</strong></span>` +
      `<span>历史任务: <strong>${d.total_jobs}</strong></span>` +
      `<span>累计省 Token: <strong>${esc(d.total_saved_str)}</strong></span>`;
    document.getElementById('runCnt').textContent = d.running.length;
    document.getElementById('histCnt').textContent = d.replays.length;

    document.getElementById('runList').innerHTML = d.running.length ? d.running.map(w => {
      const key = 'live:' + w.id;
      const cls = w.idle_seconds >= 60 ? 'st-warn' : 'st-run';
      const tok = w.live_tokens > 0 ? ` · ${Math.round(w.live_tokens/1000)}k` : '';
      return `<div class="item${selectedKey===key?' active':''}" onclick="selectItem('${key}', ${JSON.stringify(w.watch_url)})">` +
        `<div class="item-top"><span class="${cls}">◐ ${esc(w.task)}</span><span>${esc(w.elapsed)}</span></div>` +
        `<div class="item-sub"><span>${esc(w.backend)}:${esc(w.model)}${tok}</span><span>${esc(w.current_action || 'running')}</span></div></div>`;
    }).join('') : '<div style="color:var(--muted);font-size:12px;padding:6px">暂无运行中任务</div>';

    document.getElementById('histList').innerHTML = d.replays.length ? d.replays.map(m => {
      const key = 'rep:' + m.id;
      const icon = m.status === 'done' ? '✓' : (m.status === 'timeout' ? '⏱' : '✗');
      const cls = m.status === 'done' ? 'st-done' : 'st-err';
      const tok = m.tokens_saved > 0 ? ` · -${esc(m.tokens_str)}` : '';
      return `<div class="item${selectedKey===key?' active':''}" onclick="selectItem('${key}', '/replay/${esc(m.id)}.html')">` +
        `<div class="item-top"><span class="${cls}">${icon} ${esc(m.task)}</span><span>${esc(m.elapsed)}</span></div>` +
        `<div class="item-sub"><span>${esc(m.backend)}:${esc(m.model)}${tok}</span><span>${esc(m.id)}</span></div></div>`;
    }).join('') : '<div style="color:var(--muted);font-size:12px;padding:6px">暂无离线回放</div>';

    if (autoPick && !selectedKey) {
      if (d.running.length && d.running[0].watch_url) {
        selectItem('live:' + d.running[0].id, d.running[0].watch_url);
      } else if (d.replays.length) {
        selectItem('rep:' + d.replays[0].id, '/replay/' + d.replays[0].id + '.html');
      }
    }
  } catch (e) {}
}
refresh(true);
setInterval(() => refresh(false), 1500);
</script></body></html>""".encode("utf-8")

    class _HubHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:
            return

        def do_GET(self) -> None:
            path = urlparse(self.path).path
            if path == "/api/overview":
                running = list_running_peers()
                replays = list_replay_metas(40)
                for m in replays:
                    m["tokens_str"] = fmt_tokens(m.get("tokens_saved", 0)) if m.get("tokens_saved", 0) > 0 else ""
                total_jobs = 0
                total_saved = 0
                if os.path.isdir(STATS_DIR):
                    for fn in os.listdir(STATS_DIR):
                        if fn.endswith(".json"):
                            try:
                                with open(os.path.join(STATS_DIR, fn), "r", encoding="utf-8") as fh:
                                    sd = json.load(fh)
                                total_jobs += int(sd.get("jobs") or 0)
                                total_saved += int(sd.get("saved_tokens") or 0)
                            except Exception:
                                pass
                payload = json.dumps(
                    {
                        "running": running,
                        "replays": replays,
                        "total_jobs": total_jobs,
                        "total_saved": total_saved,
                        "total_saved_str": fmt_tokens(total_saved) if total_saved > 0 else "0",
                    },
                    ensure_ascii=False,
                ).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(payload)
                return

            if path.startswith("/replay/") and path.endswith(".html"):
                fname = os.path.basename(path)
                fpath = os.path.join(REPLAYS_DIR, fname)
                if os.path.isfile(fpath):
                    with open(fpath, "rb") as fh:
                        data = fh.read()
                    self.send_response(200)
                    self.send_header("Content-Type", "text/html; charset=utf-8")
                    self.end_headers()
                    self.wfile.write(data)
                    return
                self.send_response(404)
                self.end_headers()
                return

            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(hub_html)

    try:
        server = ThreadingHTTPServer(("127.0.0.1", args.port), _HubHandler)
    except OSError:
        server = ThreadingHTTPServer(("127.0.0.1", 0), _HubHandler)
    port = server.server_address[1]
    url = f"http://127.0.0.1:{port}"
    print(f"AGY Worker Hub running at {url} (Press Ctrl+C to stop)")
    if not args.no_open:
        open_in_browser(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nHub stopped.")
    finally:
        server.server_close()
    return 0
