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

### `full`（フルテレメトリ：トークン内訳・ターン数・経過時間・キャッシュ率・操作対象ファイル＆サブエージェント）
```text
[Gemini 4 Carbon · high] Ultra │ auto │ ~/Projects/AGY-Hud git:(main* ↑1 ~2) │ 💬 8 │ ⏱ 18m │ cache 86% │ ● working
Context █▍░░░░░░░░ 14.2% (149k/1M) │ 5h █████████▌ 96.4% left (↻ 2h 15m) │ 7d █████████▊ 99.1% left (↻ 6d 21h)
▸ Edit renderer.py │ ✓ Write ×20 · ✓ Bash ×19 · ✓ Read ×14 │ 🤖 Image Generator
```

### `compact`（省スペースな1行レイアウト）
```text
[Carbon · high] │ auto │ ~/AGY-Hud git:(main*) │ Ctx 14.2% │ 5h 96.4% · 7d 99.1%
```

---

## 主な特徴

- **高精細サブピクセルゲージ (`smooth` & `braille`)**：1/8ステップの滑らかなプログレスバー（`█▉▊▋▌▍▎▏`）と点字バー（`⣿⣷⣧⣇`）を含む全6種類のスタイルを搭載。
- **2種類のクォータゲージ常時表示 (`5h` + `7d` 週間枠) ＆ ペース目盛り**：5時間枠と7日間週間枠を並べて表示し、リセットカウントダウン（`↻`）、過速警告（`⚡`）、バー内の目標ペース目盛り（`│`）を表示します。
- **モデルに応じたクォータプール自動切替**：Gemini 使用時は `gemini-5h` / `gemini-weekly`、Claude や GPT などのサードパーティモデル使用時は `3p 5h` / `3p 7d` へ自動的に切り替わります。
- **リアルタイム操作対象表示＆高速キャッシュ (`0.10ms`)**：現在編集中のファイルやコマンド（`▸ Edit renderer.py`）、完了ツールの頻度順集計（`✓ Write ×20`）、サブエージェント（`🤖 Image Generator`）、ターン数（`💬 8`）、キャッシュ率を増分キャッシュで超高速に描画します。
- **コンテキスト圧縮ヒント (`/compact`)**：コンテキスト使用率が `≥85%` に達すると自動的に `(/compact)` ヒントを表示します。
- **8種類のカラーテーマ・4種類の区切り文字・7言語対応**：`default`, `catppuccin`, `tokyo-night`, `dracula`, `rose-pine`, `nord`, `gruvbox`, `solarized` を収録し、7言語（`en`, `zh`, `zh-tw`, `ja`, `ko`, `es`, `ru`）に完全対応。
- **対話型 TUI 設定パネル・環境診断・設定同期**：`agy-hud config` ライブプレビュー画面、`agy-hud doctor` 診断コマンド、`export` / `import` による複数PC間の設定同期をサポート。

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

# テーマ・バースタイル・言語の変更
agy-hud set theme dracula
agy-hud set barStyle smooth
agy-hud set language ja

# 環境診断・設定のエクスポート／インポート・アップデート
agy-hud doctor
agy-hud export my-hud.json
agy-hud import my-hud.json
agy-hud update
```

## アンインストール ＆ ライセンス

```bash
agy-hud uninstall
```

MIT License
