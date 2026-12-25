# AGY-Hud

<p align="center">
  <img src="https://img.shields.io/badge/version-v1.9.3-38bdf8?style=flat-square" alt="Version v1.9.3" />
  <img src="https://img.shields.io/badge/python-3.8%2B-22c55e?style=flat-square" alt="Python 3.8+" />
  <img src="https://img.shields.io/badge/dependencies-zero-a855f7?style=flat-square" alt="Zero Dependencies" />
  <img src="https://img.shields.io/badge/license-MIT-f59e0b?style=flat-square" alt="MIT License" />
</p>

<p align="center">
  <a href="../README.md">English</a> ·
  <a href="README.zh-CN.md">简体中文</a> ·
  <strong>繁體中文</strong> ·
  <a href="README.ja.md">日本語</a> ·
  <a href="README.ko.md">한국어</a> ·
  <a href="README.es.md">Español</a> ·
  <a href="README.ru.md">Русский</a>
</p>

<p align="center">
  參考 <a href="https://github.com/jarrodwatts/claude-hud"><code>claude-hud</code></a> 設計的 <strong>Google Antigravity CLI (<code>agy</code>)</strong> 即時多行狀態列儀表板外掛 —— 零第三方相依套件（純 Python 標準函式庫），支援高精細平滑進度條、<code>5h</code> + <code>7d</code>（週額度）雙量表、即時操作目標檔案追蹤、8 套主題與互動式 TUI 設定面板。
</p>

<p align="center">
  <img src="../assets/preview.png" alt="AGY-Hud 終端機實機預覽" width="820" />
</p>

---

## 預設版面預覽

### `essential`（預設雙行自適應版面）
```text
[Gemini 4 Carbon · high] Ultra │ auto │ ~/Projects/AGY-Hud git:(main*) │ ● working
Ctx █▏░░░░░░ 14.2% │ 5h ███████▌ 94.2% (↻2h15m) │ 7d ███████▏ 88.5% (↻5d22h)
```

### `full`（全量遙測版面：含 Orchestrator 雙模型分流、Token 明細、對話輪數、耗時、快取命中率、操作目標、`/swarm` 與子代理）
```text
[Orch · Carbon·high → ▸Neon·high] Ultra v1.6.4 │ auto │ ~/Projects/AGY-Hud git:(main* ↑1 ~2) │ ● working
Context █▍░░░░░░░░ 14.2% (149k/1M) │ 💬 8 (P:3·E:7 E:74%) │ ⏱ 18m │ cache 86%
5h █████████▌ 96.4% left (↻ 2h 15m) │ 7d █████████▊ 99.1% left (↻ 6d 21h)
▸ FastEdit renderer.py +1 │ ✓ Read ×14 · ✓ FastSearch ×8 │ 🐝 Swarm ▸ 2 (api, ui) · 1 idle
```

### `compact`（單行精簡版面）
```text
[Carbon · high] │ auto │ ~/AGY-Hud git:(main*) │ Ctx 14.2% │ 5h 96.4% · 7d 99.1%
```

---

## 核心特色

- **Orchestrator 雙模型拓撲與分階段遙測**：直接讀取 `settings.json` 中的 Planner / Executor 與 Effort 等級，即時高亮目前活躍端（`[Orch · Carbon·high → ▸Neon·high]`，支援 `display.orchestratorStyle` 切換），精準對應 Gemini / `3p` 額度池，並統計分階段步數與 Executor 分流比例（`💬 8 (P:3·E:7 E:74%)`）。
- **高精細次像素進度條 (`smooth` & `braille`)**：預設採用 80 階精細刻度的 1/8 步進平滑方塊（`█▉▊▋▌▍▎▏`）與點字進度條（`⣿⣷⣧⣇`），共內建 6 種進度條樣式。
- **雙週期額度 (`5h` + `7d` 週額度)、配速刻度與預計耗盡倒數**：同時顯示 5 小時滾動額度與 7 天週額度上限，附帶重置倒數（`↻`）、超速消耗預警（`⚡`）、預計耗盡時間（`⚡~1h15m→0%`）與條內配速目標刻度（`│`）。
- **原生 `agy v1.6+` 遙測、`/swarm` 蜂群與 MCP 工具美化**：採用零 I/O 的 `current_usage` 快取命中率、原生運行中／已完成子代理、原生 `/swarm` 狀態徽章（`🐝 Swarm`）、`⚠ Approve` / `📥 +N` / `vim.mode` 提示、`agy-fast` 與 MCP 短名稱（`FastSearch`、`FastEdit`、`srv:tool`），並內建 Git Worktree (`⎇`) / `REBASE` 與大型儲存庫逾時降級保護。
- **兩段式上下文預警、`agy` CLI 與 HUD 靜默自動更新、原分屏秒重載 (`agy-r`) 與快取回收**：達 `≥200k` 先行黃色預警並於高水位提示 `(/compact)`；每 6 小時背景靜默預裝新版 `agy` CLI（不影響已開啟視窗），狀態列區分 `v1.6.4→1.6.5` 與已就緒待重載的 `v1.6.4↻1.6.5`，閒置時 `Ctrl+D` 後執行 `agy-r`（`agy-reload`）即可原地無損接回對話；同時支援 AGY-Hud 靜默自動更新與 `agy-hud clean` 快取清理。
- **8 套配色主題、4 種分隔符與 7 國語言標籤**：內建 `default`、`catppuccin`、`tokyo-night`、`dracula`、`rose-pine`、`nord`、`gruvbox`、`solarized` 主題，原生支援繁體中文（`zh-tw`）等 7 種語言標籤並精準計算全形字元寬度。
- **互動式 TUI 面板、環境診斷與跨裝置同步**：內建 `agy-hud config` 即時彩色預覽選單、`agy-hud doctor` 效能與版本診斷，以及 `agy-hud export` / `import` 多台電腦設定同步。
- **可選多後端派單引擎 (`agy-worker`，預設關閉、按需開啟)**：全新安裝預設關閉（`enabled: false`、`showDevin: false`）以維持純淨狀態列；需要將大量後端 CRUD 或單元測試交由本機 Devin / Codex / Claude CLI 時，可隨時透過 `agy-worker session set auto` 或 `agy-worker config set enabled true` 啟用。

---

## 快速安裝（多台電腦通用）

### macOS / Linux

**一行指令直接安裝（推薦）：**

```bash
curl -fsSL https://raw.githubusercontent.com/lunarhash/AGY-Hud/main/install.sh | bash
```

或手動複製儲存庫安裝：

```bash
git clone https://github.com/lunarhash/AGY-Hud.git ~/.gemini/antigravity-cli/agy-hud-src
~/.gemini/antigravity-cli/agy-hud-src/install.sh
```

### Windows (PowerShell)

```powershell
irm https://raw.githubusercontent.com/lunarhash/AGY-Hud/main/install.ps1 | iex
```

> 安裝後若已開啟 `agy` 視窗，可在 `agy` 輸入 `/statusline enable`（或重新啟動一次 `agy`）即可立即生效。

---

## 使用與設定

### 1. 開啟互動式視覺化設定面板（含即時預覽）
```bash
agy-hud config
```
使用方向鍵 `↑/↓` 選擇項目、`←/→/Space/Enter` 切換數值、`s/q` 儲存並離開、`r` 恢復預設值。

### 2. 常用 CLI 快捷指令
```bash
# 一次預覽全部 4 種版面、8 套主題或 6 種進度條樣式
agy-hud preview --all
agy-hud themes
agy-hud bars

# 切換版面預設: essential (預設) | full | compact | minimal
agy-hud preset full

# 切換配色主題: default | catppuccin | tokyo-night | dracula | rose-pine | nord | gruvbox | solarized
agy-hud set theme dracula

# 切換進度條樣式: smooth (█▋░) | block (█░) | dot (●○) | line (━─) | shaded (▓░) | braille (⣿⣄⣀)
agy-hud set barStyle smooth

# 切換為繁體中文介面標籤: en | zh | zh-tw | ja | ko | es | ru
agy-hud set language zh-tw

# 切換 Orchestrator 顯示樣式: both | active | mini
agy-hud set display.orchestratorStyle both

# 執行環境自我檢查、渲染速度與 agy CLI 版本檢查
agy-hud doctor

# 清理超過 N 天的過期工作階段快取
agy-hud clean --days 14

# 背景預升級 agy CLI 後的原分屏無損重載（在 agy 內按 Ctrl+D 後執行）
agy-r          # agy-reload 別名

# 匯出 / 匯入個人設定與一鍵更新
agy-hud export my-hud.json
agy-hud import my-hud.json
agy-hud update
```

### 3. 在 `agy` 對話框內直接調整
安裝後會自動註冊全域 `/agy-hud` 技能，你可以直接在 `agy` 中說：
- *「用 `/agy-hud` 把狀態列換成 dracula 主題並改成繁體中文標籤」*

---

## 解除安裝

```bash
agy-hud uninstall
```

## 授權條款

MIT
