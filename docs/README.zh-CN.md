# AGY-Hud

<p align="center">
  <img src="https://img.shields.io/badge/version-v1.6.0-38bdf8?style=flat-square" alt="Version v1.6.0" />
  <img src="https://img.shields.io/badge/python-3.8%2B-22c55e?style=flat-square" alt="Python 3.8+" />
  <img src="https://img.shields.io/badge/dependencies-zero-a855f7?style=flat-square" alt="Zero Dependencies" />
  <img src="https://img.shields.io/badge/license-MIT-f59e0b?style=flat-square" alt="MIT License" />
</p>

<p align="center">
  <a href="../README.md">English</a> ·
  <strong>简体中文</strong> ·
  <a href="README.zh-TW.md">繁體中文</a> ·
  <a href="README.ja.md">日本語</a> ·
  <a href="README.ko.md">한국어</a> ·
  <a href="README.es.md">Español</a> ·
  <a href="README.ru.md">Русский</a>
</p>

<p align="center">
  参考 <a href="https://github.com/jarrodwatts/claude-hud"><code>claude-hud</code></a> 设计的 <strong>Google Antigravity CLI (<code>agy</code>)</strong> 实时多行状态栏仪表盘插件 —— 零第三方依赖（纯 Python 标准库），支持高精度平滑进度条、<code>5h</code> + <code>7d</code>（周额度）双进度条、实时操作目标文件追踪、8 套主题与交互式 TUI 设置面板。
</p>

<p align="center">
  <img src="../assets/preview.png" alt="AGY-Hud 终端实机效果预览" width="820" />
</p>

---

## 预设布局预览

### `essential`（默认双行自适应预设）
```text
[Gemini 4 Carbon · high] Ultra │ auto │ ~/Projects/AGY-Hud git:(main*) │ ● working
Ctx █▏░░░░░░ 14.2% │ 5h ███████▌ 94.2% (↻2h15m) │ 7d ███████▏ 88.5% (↻5d22h)
```

### `full`（全量遥测预设：含 Token 明细、对话轮数、耗时、缓存命中率、操作目标与子智能体）
```text
[Gemini 4 Carbon · high] Ultra │ auto │ ~/Projects/AGY-Hud git:(main* ↑1 ~2) │ 💬 8 │ ⏱ 18m │ cache 86% │ ● working
Context █▍░░░░░░░░ 14.2% (149k/1M) │ 5h █████████▌ 96.4% left (↻ 2h 15m) │ 7d █████████▊ 99.1% left (↻ 6d 21h)
▸ Edit renderer.py │ ✓ Write ×20 · ✓ Bash ×19 · ✓ Read ×14 │ 🤖 Image Generator
```

### `compact`（单行紧凑预设）
```text
[Carbon · high] │ auto │ ~/AGY-Hud git:(main*) │ Ctx 14.2% │ 5h 96.4% · 7d 99.1%
```

---

## 核心特性

- **高精度亚像素进度条 (`smooth` & `braille`)**：默认支持 80 级精细刻度的 1/8 步进平滑块（`█▉▊▋▌▍▎▏`）与盲文点阵（`⣿⣷⣧⣇`），同时提供 `block`、`dot`、`line`、`shaded` 共 6 种样式。
- **双周期额度同屏常驻 (`5h` + `7d` 周额度) & 配速刻度**：实时显示短期滚动窗口（`5h`）与周度上限（`7d` / `weekly`），支持重置倒计时（`↻`）、超速消耗预警（`⚡`）与进度条内嵌目标刻度线（`│`）。
- **智能模型池切换**：使用 Gemini 模型时展示 `gemini-5h` / `gemini-weekly`；切换到 Claude / GPT 等第三方模型时自动切换为 `3p 5h` / `3p 7d` 额度池。
- **实时目标文件追踪与增量缓存（热渲染 `0.10ms`）**：对 `transcript.jsonl` 与 Git 状态提供智能增量缓存，实时展示正在修改的目标文件或命令（`▸ Edit renderer.py`）、按频次排序的工具统计（`✓ Write ×20`）、子智能体（`🤖 Image Generator`）、对话轮数（`💬 8`）与缓存命中率。
- **上下文满载提醒 (`/compact`)**：当上下文使用率达到 `≥85%` 时自动显示 `(/compact)` 压缩建议提示。
- **8 套主题、4 种分隔符与 7 国语言标签**：内置 `default`、`catppuccin`、`tokyo-night`、`dracula`、`rose-pine`、`nord`、`gruvbox`、`solarized` 主题，原生支持 `en` / `zh` / `zh-tw` / `ja` / `ko` / `es` / `ru` 七种语言标签对齐。
- **交互式 TUI 面板、诊断自检与跨机同步**：内置 `agy-hud config` 实时彩色预览面板、`agy-hud doctor` 性能自检，以及 `agy-hud export` / `import` 多设备配置同步。
- **内置多后端粗活派单引擎 (`agy-worker` + 状态栏 `[围观]` 点击弹终端)**：自动将大批量 CRUD、单测、迁移与批量修错卸载到本机 **Devin（免费 `swe-2-1-high`/`xhigh`/`max`，默认 Bypass 启动 + 付费模型防呆锁）**、**Codex** 或 **Claude Code** CLI；状态栏实时显示进度，**Cmd+Click `[围观]`**（或 `agy-worker watch`）即刻弹出独立终端盯屏；默认全局会话开启，任意对话说一句“**这个会话你全权做**”或 `/agy-worker off` 即可单会话关闭。

```text
[Gemini 4 Carbon · high] Ultra │ auto │ ~/project │ ⚡ W:46% (省82k)
Ctx █▏░░░░░░ 14.2% │ 5h ███████▌ 94.2% (↻2h15m) │ 7d ███████▏ 88.5% (↻5d22h)
⚙ Devin [swe-2-1-max] ◓ 批量重构 API 层 · Edit routes.ts (35s) http://127.0.0.1:54321
```

> **常用指令**：`agy-worker session set solo|auto|heavy`（单会话切全权/默认/重度省流）· `agy-worker hub`（多任务单入口总控台）· `agy-worker open [id|latest]`（离线对话回放）· `agy-worker undo`（一键回滚）· `agy-worker ps` · `agy-worker kill <id|all>` · `agy-worker stats`。

---

## 快速安装（多设备通用）

### macOS / Linux

**一行命令直接安装（推荐）：**

```bash
curl -fsSL https://raw.githubusercontent.com/lunarhash/AGY-Hud/main/install.sh | bash
```

或者手动克隆安装：

```bash
git clone https://github.com/lunarhash/AGY-Hud.git ~/.gemini/antigravity-cli/agy-hud-src
~/.gemini/antigravity-cli/agy-hud-src/install.sh
```

### Windows (PowerShell)

```powershell
irm https://raw.githubusercontent.com/lunarhash/AGY-Hud/main/install.ps1 | iex
```

> 安装后，如果当前已打开 `agy` 窗口，在 `agy` 里输入 `/statusline enable`（或重启一次 `agy`）即可立即生效。

---

## 使用与设置

### 1. 打开交互式可视化配置器（带实时预览）
```bash
agy-hud config
```
支持方向键 `↑/↓` 移动、`←/→/Space/Enter` 切换选项、`s/q` 保存退出、`r` 恢复默认。

### 2. 常用命令行快捷切换
```bash
# 预览全部 4 种预设、8 套主题或 6 种进度条样式
agy-hud preview --all
agy-hud themes
agy-hud bars

# 一键切换预设: essential (默认) | full | compact | minimal
agy-hud preset full

# 切换配色主题: default | catppuccin | tokyo-night | dracula | rose-pine | nord | gruvbox | solarized
agy-hud set theme dracula

# 切换进度条样式: smooth (█▋░) | block (█░) | dot (●○) | line (━─) | shaded (▓░) | braille (⣿⣄⣀)
agy-hud set barStyle smooth

# 切换界面语言标签: en | zh | zh-tw | ja | ko | es | ru
agy-hud set language zh

# 环境自检与渲染耗时基准测试
agy-hud doctor

# 导出 / 导入配置与一键更新
agy-hud export my-hud.json
agy-hud import my-hud.json
agy-hud update
```

### 3. 在 `agy` 内直接对话配置
安装后会自动注册全局 `agy-hud` Skill，你可以直接在 `agy` 中说：
- *“用 `/agy-hud` 把状态栏切成 dracula 主题、平滑进度条”*
- *“把 AGY-Hud 切换成 full 模式并改成中文显示”*

---

## 卸载

```bash
agy-hud uninstall
```

## 开源协议

MIT
