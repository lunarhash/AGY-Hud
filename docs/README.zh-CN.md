# AGY-Hud

<p align="center">
  <img src="https://img.shields.io/badge/version-v1.9.3-38bdf8?style=flat-square" alt="Version v1.9.3" />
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

### `full`（全量遥测预设：含 Orchestrator 双模型分流、Token 明细、对话轮数、耗时、缓存命中率、操作目标、`/swarm` 与子智能体）
```text
[Orch · Carbon·high → ▸Neon·high] Ultra v1.6.4 │ auto │ ~/Projects/AGY-Hud git:(main* ↑1 ~2) │ ● working
Context █▍░░░░░░░░ 14.2% (149k/1M) │ 💬 8 (P:3·E:7 E:74%) │ ⏱ 18m │ cache 86%
5h █████████▌ 96.4% left (↻ 2h 15m) │ 7d █████████▊ 99.1% left (↻ 6d 21h)
▸ FastEdit renderer.py +1 │ ✓ Read ×14 · ✓ FastSearch ×8 │ 🐝 Swarm ▸ 2 (api, ui) · 1 待命
```

### `compact`（单行紧凑预设）
```text
[Carbon · high] │ auto │ ~/AGY-Hud git:(main*) │ Ctx 14.2% │ 5h 96.4% · 7d 99.1%
```

---

## 核心特性

- **Orchestrator 双模型拓扑 & 分阶段遥测**：直接读取 `settings.json` 中的 Planner / Executor 及各自 Effort 等级，实时高亮当前活跃端（`[Orch · Carbon·high → ▸Neon·high]`，支持 `display.orchestratorStyle` 切换），精准路由 Gemini / `3p` 额度池，并展示分阶段步数与 Executor Token 分流占比（`💬 8 (P:3·E:7 E:74%)`）。
- **高精度亚像素进度条 (`smooth` & `braille`)**：默认支持 80 级精细刻度的 1/8 步进平滑块（`█▉▊▋▌▍▎▏`）与盲文点阵（`⣿⣷⣧⣇`），同时提供 `block`、`dot`、`line`、`shaded` 共 6 种样式。
- **双周期额度 (`5h` + `7d`)、配速刻度与预计耗尽倒计时**：同屏常驻短期滚动窗口与周额度，高速消耗面临提前见底时自动显示预计耗尽倒计时（`⚡~1h15m空`）与进度条目标刻度（`│`）。
- **原生 `agy v1.6+` 遥测、`/swarm` 蜂群与 MCP 工具美化**：优先采用零 I/O 的 `current_usage` 缓存命中率、原生运行中/已完成子智能体区分、原生 `/swarm` 成员状态（`🐝 Swarm`）、`⚠ 待确认` / `📥 +N` / `vim.mode` 提醒、`agy-fast` & MCP 工具短名（`FastSearch`、`FastEdit`、`srv:tool`）以及 Git Worktree (`⎇`) / `REBASE` / 大仓库超时降级保护。
- **两段式上下文预警、`agy` CLI 静默预升级、原分屏秒重载 (`agy-r`) & 缓存自动回收**：突破 `200k`（`exceeds_200k_tokens`）先行黄色预警，高水位给出 `(/compact)` 提示；每 6 小时后台静默运行官方 `agy update` 预装新版（不影响已打开的任何老窗口），状态栏精准区分待下载（`v1.6.4→1.6.5`）与已装好待重载（`v1.6.4↻1.6.5` / `↻agy v1.6.5`），老窗口空闲时 `Ctrl+D` 后敲 `agy-r`（`agy-reload`）1 秒原地无损接回当前对话；同时支持 AGY-Hud 静默自动更新（`display.autoUpdate: true`）与每日孤儿缓存自动回收。
- **8 套主题、4 种分隔符与 7 国语言标签**：内置 `default`、`catppuccin`、`tokyo-night`、`dracula`、`rose-pine`、`nord`、`gruvbox`、`solarized` 主题，原生支持 `en` / `zh` / `zh-tw` / `ja` / `ko` / `es` / `ru` 七种语言标签对齐。
- **交互式 TUI 面板、诊断自检与跨机同步**：内置 `agy-hud config` 实时彩色预览面板、`agy-hud doctor` 性能自检，以及 `agy-hud export` / `import` 多设备配置同步。
- **可选多后端派单引擎 (`agy-worker`，默认关闭按需开启)**：全新安装默认关闭（`enabled: false`、`autoNudge: false`、`showDevin: false`），让 AGY-Hud 开箱即纯净无干扰；需要把批量后端 CRUD/单测卸载给本机 Devin / Codex / Claude CLI 时，随时说一句“**开启 worker**” / `agy-worker session set auto` 单会话开启，或执行 `agy-worker config set enabled true` 全局启用。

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

# 切换 Orchestrator 显示样式: both (默认双端) | active (仅活跃端) | mini (超窄紧凑)
agy-hud set display.orchestratorStyle both

# 环境自检、渲染耗时基准测试与 agy CLI 版本检测
agy-hud doctor

# 清理超过 N 天的孤儿会话/转录缓存
agy-hud clean --days 14

# 后台预升级 agy CLI 后的原分屏无损秒重载（在 agy 内 Ctrl+D 后执行）
agy-r          # agy-reload 短别名

# 导出 / 导入配置与一键更新
agy-hud export my-hud.json
agy-hud import my-hud.json
agy-hud update
```

### 3. 在 `agy` 内直接对话配置
安装后会自动注册 `/agy-hud` 技能（及按需开启的 `/agy-worker` 技能），你可以直接在 `agy` 中说：
- *“用 `/agy-hud` 把状态栏切成 dracula 主题、平滑进度条”*
- *“把 AGY-Hud 切换成 full 模式、改成中文显示并显示 agy 版本号”*
- *“跑一下 `agy-hud doctor` 检查 HUD 和 agy CLI 版本状态”*
- *（可选，需要派单时）* *“开启 worker”* / *“/agy-worker on”*

---

## 可选：AGY-Worker 多后端派单与省流引擎（默认关闭 · 按需开启）

AGY-Hud 附带了**可选**的 `agy-worker`（别名 `devin-worker`，新安装**默认关闭**），让你在需要时把**架构、前端 UI/UX、核心逻辑与最终 Diff 审查全部留在顶配主模型**，同时把大批量机械流水线活（批量 CRUD、单测、迁移脚本、大规模重构、批量修报错）按需卸载给本机 **Devin（免费 `swe-2-1-max` / `xhigh`）**、**Codex** 或 **Claude Code** CLI。

### 完整工作派发流程

```text
你提需求
  │
  ▼
[1. 主模型分工决策]  (rules/AGENTS.md)
  ├─ 架构 / 前端 UI / 核心逻辑 / 1个样板文件 / <50行小改 ──▶ 主模型亲自写
  ├─ 当前会话为 🔒 Solo 全权模式 ──────────────────────────▶ 100% 主模型亲自写
  └─ 批量 CRUD / 单测 / 重构 / 迁移 / 批量修错 ────────────▶ 写清 Spec，调用 agy-worker
                                                                 │
                                                                 ▼
[2. 派单前置保护]  (bin/agy-worker)
  ├─ 校验单会话 solo 硬拦截 + Devin 免费模型白名单（硬拦截付费 -lightning）
  ├─ 无感 git stash create 快照（不脏工作区，留好 agy-worker undo 一键回滚）
  └─ 启动安静本地聊天监控页 http://127.0.0.1:<port>（不自动弹终端警告）+ 会话隔离状态
                                                                 │
                                                                 ▼
[3. 独立进程组执行 + 1.5s 实时探针 + 四层防死进程看门狗]
  ├─ Bypass 免弹窗启动，隔离在独立进程组 PGID（回收零孤儿孙进程）
  ├─ 每 1.5s 只读探针同步：思考过程、配对工具入参/输出、git status、实时 Token
  │    ├─ 聊天监控页：对话流 + 点击文件看红绿 Diff + 并行任务自动切换条
  │    └─ AGY-Hud：平时显示 ⚙ W:0%，干活时实时跳动 ⚡ W:46% (省82k) + 停滞预警
  └─ 看门狗：静默超 idleTimeout → 整组强杀 → [4. 自动降级重试]；
     支持总时长上限 maxTimeout、父进程退出守护与网页/CLI 一键强杀
                                                                 │
                                                                 ▼
[4. 自动降级重试 Auto-Fallback]
  └─ 若因卡死超时或异常崩溃（非手动 Kill），自动按 fallbackModels 链
     （如 swe-2-1-max → swe-2-1-xhigh → codex）切换重试
                                                                 │
                                                                 ▼
[5. 结算省 Token、离线回放与主模型终审]
  ├─ 实时计入真实省下的 Token，更新状态栏介入比例
  ├─ 自动落盘单文件静态离线回放 HTML（含内嵌 Diff，随时 agy-worker open）+ macOS 桌面通知
  └─ 仅向主模型返回精简摘要 + git diff --stat（不撑爆上下文），主模型终审交付
```

### 日常省 Token 参考（对比 100% 全用主模型）

| 模式 / 场景 | 预计省掉主模型 Token | 说明 |
| :--- | :---: | :--- |
| **`auto` 默认模式（全栈日常）** | **45% ~ 65%** | 架构与前端由主模型保品质，后端与单测卸载给免费 `swe-2.1` |
| **`auto` 默认模式（重后端 / 单测 / 大重构）** | **75% ~ 90%** | 20~30 轮“改代码→跑测试→修报错”循环（单次可省 1M~2M+ Token）全在免费侧完成 |
| **`heavy` 重度省流模式** | **65% ~ 85%** | 除顶层架构和前端视觉精修外尽量外包 |
| **纯前端 UI / 视觉精修** | **0% ~ 15%** | 故意留在主模型亲自写，保证审美一致 |
| **`solo` 全权模式** | **0%** | 当前会话 100% 主模型直接完成，不影响全局默认 |

### 代码质量保障与 `🔒 Solo` 使用建议

把大批量机械编码卸载给 Worker **不会拉低最终成品质量**（日常全栈与后端工程最终交付质量与 100% 主模型手写基本持平，约 **95%～98% 一致**），核心原因在于决定品质上限的环节全部锁在主模型手里：

- **规则 + CLI 双重硬红线**：**100% 前端 UI / 视觉样式 / 排版布局**、**系统架构**、**数据与接口契约**、**核心难点逻辑**以及**线上部署发布**严禁外包。`bin/agy-worker` 还会深度扫描 `--task` 与 `--prompt`/`--prompt-file`，误派前端或发布任务时直接硬拦截（退出码 `4`）。
- **外包代码的三道质检闸门**：
  1. **样板先行 + 强校验**：主模型先定架构、写好第 1 个标准样板文件和清晰 Spec，Worker 严格照抄规范并自跑 `tsc` / `go test` / 单测直到全绿。
  2. **主模型 `git diff` 终审**：Worker 完成后只回传精简摘要与 `git diff --stat`，由主模型复核改动、收口边界细节后再交付。
  3. **零成本一键回滚**：派单前自动做无感 `git stash create` 快照，任何时候不满意直接 `agy-worker undo` 一键恢复。
- **什么时候建议开 `🔒 Solo`（`这个会话你全权做`）**：涉及**资金/支付核心结算、高风险并发锁、安全鉴权核心**，或体量很小的精品自研核心模块，希望每一行代码保持 100% 单一顶配作者手笔时，随口一句切当前会话 `🔒 Solo` 即可（不影响其他会话默认省流）。

### 按需启用说明（默认关闭）

- **全新安装默认状态**：`agy-worker` 默认处于**关闭状态**（`enabled: false`、`autoNudge: false`、`display.showDevin: false`、`display.showSavings: false`），确保 AGY-Hud 开箱即纯净无打扰，不会擅自派单，也不额外占用状态栏空间。
- **仅在当前会话临时开启**：直接在对话里说 *“开启 worker”* / *“/agy-worker on”*（或执行 `agy-worker session set auto` / `agy-worker session set heavy`）。该设置按 `conversation_id` 独立隔离、`/compact` 不丢失；随时说 *“全权做”* / *“/agy-worker off”* 即可切回 `🔒 Solo`。
- **全局长期开启**：执行 `agy-worker config set enabled true`（如需在状态栏常驻显示 Worker 进度与省流统计，再执行 `agy-hud set display.showDevin true`）；随时可执行 `agy-worker config set enabled false` 关闭。

### 常用 `agy-worker` 命令速查

```bash
# 带自动验收自修 + 路径硬护栏 + 独立 git worktree 隔离派单
agy-worker --task "批量生成后端 CRUD 与单测" --cwd "<repo>" --prompt-file /tmp/spec.md \
  --allow-paths "backend/**,tests/**" --deny-paths "frontend/**,*.css" \
  --verify "go test ./..." --verify-retries 1 --worktree

# 单会话模式切换（按 conversation_id 隔离，/compact 不丢，不改全局默认，下一条消息立即生效）
agy-worker session set solo                    # 🔒 全权：当前会话 100% 主模型做（自动静默路由钩子）
agy-worker session set heavy                   # 🔥 W:省流：重度省流模式
agy-worker session set auto --backend codex    # 📌 W:codex：当前会话锁 Codex（支持实时 JSONL 流）
agy-worker session nudge off                   # 仅关闭当前会话的自动派单提醒钩子（0 Token 零打扰）
agy-worker session nudge on                    # 重新开启当前会话的自动派单提醒钩子
agy-worker session reset                       # 恢复默认 auto（状态栏显示 ⚙ W:0%）

# 多任务总控台、离线回放、worktree、回滚与清理
agy-worker hub                                 # 打开多任务单入口总控台（实时 + 全部历史回放）
agy-worker open [job_id|latest]                # 浏览器打开离线单文件对话回放 HTML
agy-worker history                             # 查看最近离线回放列表
agy-worker ps                                  # 查看存活 worker、PGID、当前动作与静默时长
agy-worker kill <job_id|all>                   # 强杀指定或全部 worker 及其整个子进程组
agy-worker undo [job_id|latest] [--dry-run]    # 一键回滚该任务修改和新建的文件
agy-worker worktree list                       # 查看 / 清理保留的隔离 worktree（worktree prune）
agy-worker clean [--all]                       # 清理过期状态、旧回放、旧快照与临时日志
agy-worker stats [--all]                       # 查看当前会话或全部累计省下的 Token

# 全局配置（~/.gemini/config/agy-worker.json）
agy-worker config show
agy-worker config set defaultModel swe-2-1-max
agy-worker config set fallbackModels swe-2-1-xhigh,swe-2-1-high
agy-worker config set defaultDenyPaths frontend/**,*.css
agy-worker config set idleTimeout 180
agy-worker config set maxTimeout 1800
agy-worker config set retentionDays 14
agy-worker config set notifyOnDone true
```

---

## 卸载

```bash
agy-hud uninstall
```

## 开源协议

MIT
