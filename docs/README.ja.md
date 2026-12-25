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
  <a href="README.zh-TW.md">繁體中文</a> ·
  <strong>日本語</strong> ·
  <a href="README.ko.md">한국어</a> ·
  <a href="README.es.md">Español</a> ·
  <a href="README.ru.md">Русский</a>
</p>

<p align="center">
  <a href="https://github.com/jarrodwatts/claude-hud"><code>claude-hud</code></a> にインスパイアされた、<strong>Google Antigravity CLI (<code>agy</code>)</strong> 向けの外部依存ゼロ・リアルタイムステータスライン HUD ＆ ネイティブプラグインです。
</p>

<p align="center">
  <img src="../assets/preview.png" alt="AGY-Hud プレビュー" width="820" />
</p>

---

## レイアウトプリセット

### `essential`（デフォルトの2行アダプティブ HUD）
```text
[Gemini 4 Carbon · high] Ultra │ auto │ ~/Projects/AGY-Hud git:(main*) │ ● working
Ctx █▏░░░░░░ 14.2% │ 5h ███████▌ 94.2% (↻2h15m) │ 7d ███████▏ 88.5% (↻5d22h)
```

### `full`（フルテレメトリ：Orchestrator デュアルモデル・トークン内訳・ターン数・経過時間・キャッシュ率・操作対象・`/swarm` ＆サブエージェント）
```text
[Orch · Carbon·high → ▸Neon·high] Ultra v1.6.4 │ auto │ ~/Projects/AGY-Hud git:(main* ↑1 ~2) │ ● working
Context █▍░░░░░░░░ 14.2% (149k/1M) │ 💬 8 (P:3·E:7 E:74%) │ ⏱ 18m │ cache 86%
5h █████████▌ 96.4% left (↻ 2h 15m) │ 7d █████████▊ 99.1% left (↻ 6d 21h)
▸ FastEdit renderer.py +1 │ ✓ Read ×14 · ✓ FastSearch ×8 │ 🐝 Swarm ▸ 2 (api, ui) · 1 idle
```

### `compact`（省スペースな1行レイアウト）
```text
[Carbon · high] │ auto │ ~/AGY-Hud git:(main*) │ Ctx 14.2% │ 5h 96.4% · 7d 99.1%
```

---

## 主な特徴

- **Orchestrator デュアルモデル追跡＆フェーズ別テレメトリ**：`settings.json` から Planner / Executor とそれぞれの Effort レベルを取得し、稼働中のモデルを強調表示（`[Orch · Carbon·high → ▸Neon·high]`、`display.orchestratorStyle` で切替可）。クォータ枠を正確に振り分け、Planner / Executor のステップ数とトークン分担率（`💬 8 (P:3·E:7 E:74%)`）を表示します。
- **高精細サブピクセルゲージ (`smooth` & `braille`)**：1/8ステップの滑らかなプログレスバー（`█▉▊▋▌▍▎▏`）と点字バー（`⣿⣷⣧⣇`）を含む全6種類のスタイルを搭載。
- **デュアルクォータ (`5h` + `7d` 週間枠)・ペース目盛り＆枯渇予測 ETA**：5時間枠と7日間週間枠を並べて表示し、リセットカウントダウン（`↻`）、過速警告（`⚡`）、枯渇予測 ETA（`⚡~1h15m→0%`）、バー内の目標ペース目盛り（`│`）を表示します。
- **ネイティブ `agy v1.6+` テレメトリ・`/swarm`・MCP ツール短縮表示**：ゼロ I/O の `current_usage` キャッシュ率、実行中／完了サブエージェント、ネイティブ `/swarm` バッジ（`🐝 Swarm`）、`⚠ Approve` / `📥 +N` / `vim.mode` 通知、`agy-fast` や MCP ツール名の短縮（`FastSearch`、`FastEdit`、`srv:tool`）、Git Worktree (`⎇`) / `REBASE` / タイムアウト時のフォールバックに対応。
- **2段階コンテキスト警告・`agy` CLI＆HUD サイレント自動更新・無損失リロード (`agy-r`) ＆キャッシュ掃除**：`≥200k` での事前警告と高水位時の `(/compact)` ヒントに加え、6時間ごとの `agy` CLI サイレント事前更新（実行中ウィンドウに影響なし）と 3 状態バージョン表示（`v1.6.4→1.6.5` / 準備完了 `v1.6.4↻1.6.5`）、`Ctrl+D` 後に `agy-r`（`agy-reload`）で同一ペインから会話をそのまま再開できるリローダー、HUD 自動更新、`agy-hud clean` を内蔵。
- **8種類のカラーテーマ・4種類の区切り文字・7言語対応**：`default`, `catppuccin`, `tokyo-night`, `dracula`, `rose-pine`, `nord`, `gruvbox`, `solarized` を収録し、7言語（`en`, `zh`, `zh-tw`, `ja`, `ko`, `es`, `ru`）に完全対応。
- **対話型 TUI 設定パネル・環境診断・設定同期**：`agy-hud config` ライブプレビュー画面、`agy-hud doctor` 診断・バージョン確認、`export` / `import` による複数PC間の設定同期をサポート。
- **オプションのマルチバックエンド委譲 (`agy-worker`、デフォルト無効・オプトイン)**：初期状態では無効（`enabled: false`、`showDevin: false`）で純粋な HUD として動作します。必要な時だけ `agy-worker session set auto` または `agy-worker config set enabled true` で Devin / Codex / Claude CLI への委譲を有効化できます。

---

## クイックインストール

### macOS / Linux

```bash
curl -fsSL https://raw.githubusercontent.com/lunarhash/AGY-Hud/main/install.sh | bash
```

### Windows (PowerShell)

```powershell
irm https://raw.githubusercontent.com/lunarhash/AGY-Hud/main/install.ps1 | iex
```

---

## 使い方・カスタマイズ

```bash
# 対話型 TUI 設定パネルを起動（リアルタイムプレビュー付き）
agy-hud config

# 全プリセット・テーマ・バースタイルをプレビュー
agy-hud preview --all
agy-hud themes
agy-hud bars

# プリセット変更: essential | full | compact | minimal
agy-hud preset full

# テーマ・バースタイル・言語・Orchestrator 表示の変更
agy-hud set theme dracula
agy-hud set barStyle smooth
agy-hud set language ja
agy-hud set display.orchestratorStyle both

# 環境診断・キャッシュ掃除・agy CLI 無損失リロード・設定同期・アップデート
agy-hud doctor
agy-hud clean --days 14
agy-r                  # agy-reload エイリアス（Ctrl+D 後に同一ペインで再接続）
agy-hud export my-hud.json
agy-hud import my-hud.json
agy-hud update
```

## アンインストール ＆ ライセンス

```bash
agy-hud uninstall
```

MIT License
