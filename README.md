# AGY-Hud

> A `claude-hud` inspired, zero-dependency, real-time statusline Heads-Up Display (HUD) & native plugin for **Google Antigravity CLI (`agy`)**.
>
> 参考 [`claude-hud`](https://github.com/jarrodwatts/claude-hud) 设计的 **Google Antigravity CLI (`agy`)** 实时多行状态栏仪表盘插件 —— 零第三方依赖（纯 Python 标准库），支持 `5h` + `7d`（周额度）双进度条、模型池自动跟随、实时工具/子智能体追踪、多主题与交互式 TUI 设置面板。

---

## Preview 效果预览

### `essential`（默认双行自适应预设）
```text
[Gemini 4 Carbon · high] Ultra │ auto │ ~/Projects/AGY-Hud git:(main*) │ ● working
Ctx █░░░░░░░ 14% │ 5h ███████░ 96.4% (↻2h15m) │ 7d ███████░ 99.1% (↻6d21h)
```

### `full`（全量遥测预设：含 Token 明细、耗时、缓存命中率、工具流与子智能体）
```text
[Gemini 4 Carbon · high] Ultra │ auto │ ~/Projects/AGY-Hud git:(main* ↑1 ~2) │ ⏱ 18m │ cache 86% │ ● working
Context █░░░░░░░░░ 14% (149k/1M) │ 5h █████████░ 96.4% left (↻ 2h 15m) │ 7d █████████░ 99.1% left (↻ 6d 21h)
▸ run_command │ ✓ read_file ×6 · ✓ edit_file ×4 · ✓ search_web ×3 │ 🤖 Image Generator
```

### `compact`（单行紧凑预设）
```text
[Carbon · high] │ auto │ ~/AGY-Hud git:(main*) │ Ctx 14% │ 5h 96.4% · 7d 99.1%
```

---

## Features 核心特性

- **双周期额度同屏常驻 (`5h` + `7d` 周额度)**：实时解析 `agy` 状态流中的短期滚动窗口（`5h`）与周度上限（`7d` / `weekly`），附带自动重置倒计时（`↻`）与超速消耗预警图标（`⚡`）。
- **智能模型池切换**：使用 Gemini 模型时自动展示 `gemini-5h` / `gemini-weekly`；切换到 Claude / GPT 等第三方模型时自动切换为 `3p 5h` / `3p 7d` 额度池（也可设为 `all` 全部同屏展示）。
- **自适应终端宽度**：80 列标准终端、宽屏终端（自动展开 10 格进度条与 `149k/1M` Token 明细）、窄分屏终端均不会断行错位；完整支持中英文双语宽度对齐（`language: en | zh`）。
- **实时会话遥测 (`transcript.jsonl`)**：毫秒级尾部扫描，实时展示正在执行的工具（`▸ run_command`）、已完成工具聚合计数（`✓ read_file ×6`）、子智能体（`🤖 Image Generator`）、会话时长与缓存命中率。
- **交互式 TUI 配置面板 (`agy-hud config`)**：方向键上下选择、左右实时切换预设/主题/进度条样式/中英文，顶部实时渲染彩色预览！
- **原生 Antigravity Skill 集成**：内置 `/agy-hud` 技能，在 `agy` 对话框里直接用自然语言即可让 AI 帮你修改状态栏配置。
- **零外部依赖**：仅依赖系统自带 `python3`（3.8+），无需 `npm` 或 `pip install`，新电脑 5 秒装好。

---

## Quick Install 快速安装（多设备通用）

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

## Configuration & CLI 使用与设置

### 1. 打开交互式可视化配置器（带实时预览）
```bash
agy-hud config
```
支持方向键 `↑/↓` 移动、`←/→/Space/Enter` 切换选项、`s/q` 保存退出、`r` 恢复默认。

### 2. 常用命令行快捷切换
```bash
# 预览全部 4 种预设模板效果
agy-hud preview --all

# 一键切换预设: essential (默认) | full | compact | minimal
agy-hud preset full

# 切换配色主题: default | catppuccin | tokyo-night | nord | gruvbox
agy-hud set theme catppuccin

# 切换进度条样式: block (█░) | dot (●○) | line (━─) | shaded (▓░)
agy-hud set barStyle dot

# 切换中英文标签: en | zh
agy-hud set language zh

# 切换额度显示逻辑: remaining (剩余电量模式) | used (已消耗百分比模式)
agy-hud set quota.mode remaining

# 在其他电脑上一键拉取最新更新
agy-hud update
```

### 3. 在 `agy` 内直接对话配置
安装后会自动注册全局 `agy-hud` Skill，你可以直接在 `agy` 中说：
- *“用 `/agy-hud` 把状态栏切成 catppuccin 主题、圆点进度条”*
- *“把 AGY-Hud 切换成 full 模式并改成中文显示”*

---

## `config.json` 完整配置项说明

配置文件默认位于 `~/.gemini/antigravity-cli/agy-hud/config.json`：

```json
{
  "preset": "essential",
  "language": "en",
  "lineLayout": "auto",
  "theme": "default",
  "barStyle": "block",
  "barWidth": "auto",
  "pathLevels": 2,
  "quota": {
    "mode": "remaining",
    "windows": "both",
    "showReset": true,
    "showPaceWarning": true
  },
  "gitStatus": {
    "enabled": true,
    "showDirty": true,
    "showAheadBehind": true,
    "showFileStats": false
  },
  "display": {
    "showModel": true,
    "showEffort": true,
    "showTier": true,
    "showMode": true,
    "showPath": true,
    "showContextBar": true,
    "contextValue": "auto",
    "showQuota": true,
    "quotaBarEnabled": true,
    "showTools": "working",
    "showAgents": true,
    "showTasks": true,
    "showDuration": false,
    "showCache": false,
    "showCost": false,
    "showVersion": false
  }
}
```

---

## Uninstall 卸载

```bash
agy-hud uninstall
# 或运行仓库下的 ./uninstall.sh
```

## License

MIT
