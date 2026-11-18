# AGY-Hud

<p align="center">
  <img src="https://img.shields.io/badge/version-v1.1.1-38bdf8?style=flat-square" alt="Version v1.1.1" />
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

### `full`（全量遙測版面：含 Token 明細、對話輪數、耗時、快取命中率、操作目標與子代理）
```text
[Gemini 4 Carbon · high] Ultra │ auto │ ~/Projects/AGY-Hud git:(main* ↑1 ~2) │ 💬 8 │ ⏱ 18m │ cache 86% │ ● working
Context █▍░░░░░░░░ 14.2% (149k/1M) │ 5h █████████▌ 96.4% left (↻ 2h 15m) │ 7d █████████▊ 99.1% left (↻ 6d 21h)
▸ Edit renderer.py │ ✓ Write ×20 · ✓ Bash ×19 · ✓ Read ×14 │ 🤖 Image Generator
```

### `compact`（單行精簡版面）
```text
[Carbon · high] │ auto │ ~/AGY-Hud git:(main*) │ Ctx 14.2% │ 5h 96.4% · 7d 99.1%
```

---

## 核心特色

- **高精細次像素進度條 (`smooth` & `braille`)**：預設採用 80 階精細刻度的 1/8 步進平滑方塊（`█▉▊▋▌▍▎▏`）與點字進度條（`⣿⣷⣧⣇`），共內建 6 種進度條樣式。
- **雙週期額度同螢幕常駐 (`5h` + `7d` 週額度) 與配速刻度**：同時顯示 5 小時滾動額度與 7 天週額度上限，附帶重置倒數計時（`↻`）、超速消耗預警（`⚡`）及進度條內嵌目標配速刻度（`│`）。
- **智慧模型池切換**：使用 Gemini 模型時顯示 `gemini-5h` / `gemini-weekly`；切換至 Claude / GPT 等第三方模型時自動切換為 `3p 5h` / `3p 7d` 額度池。
- **即時目標檔案追蹤與增量快取（熱渲染僅 `0.10ms`）**：針對 `transcript.jsonl` 與 Git 狀態提供增量快取，即時顯示正在編輯的檔案或指令（`▸ Edit renderer.py`）、工具呼叫次數統計（`✓ Write ×20`）、子代理（`🤖 Image Generator`）、對話輪數（`💬 8`）與快取命中率。
- **上下文滿載自動提示 (`/compact`)**：當上下文佔用達 `≥85%` 時，自動顯示 `(/compact)` 壓縮提示。
- **8 套配色主題、4 種分隔符與 7 國語言標籤**：內建 `default`、`catppuccin`、`tokyo-night`、`dracula`、`rose-pine`、`nord`、`gruvbox`、`solarized` 主題，原生支援繁體中文（`zh-tw`）等 7 種語言標籤並精準計算全形字元寬度。
- **互動式 TUI 面板、環境診斷與跨裝置同步**：內建 `agy-hud config` 即時彩色預覽選單、`agy-hud doctor` 效能診斷，以及 `agy-hud export` / `import` 多台電腦設定同步。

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

# 執行環境自我檢查與渲染速度測試
agy-hud doctor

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
