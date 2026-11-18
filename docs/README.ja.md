# AGY-Hud

<p align="center">
  <a href="../README.md">English</a> ·
  <a href="README.zh-CN.md">简体中文</a> ·
  <strong>日本語</strong> ·
  <a href="README.ko.md">한국어</a> ·
  <a href="README.es.md">Español</a>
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
Ctx █░░░░░░░ 14% │ 5h ███████░ 96.4% (↻2h15m) │ 7d ███████░ 99.1% (↻6d21h)
```

### `full`（フルテレメトリ：トークン内訳・経過時間・キャッシュ率・ツール＆サブエージェント表示）
```text
[Gemini 4 Carbon · high] Ultra │ auto │ ~/Projects/AGY-Hud git:(main* ↑1 ~2) │ ⏱ 18m │ cache 86% │ ● working
Context █░░░░░░░░░ 14% (149k/1M) │ 5h █████████░ 96.4% left (↻ 2h 15m) │ 7d █████████░ 99.1% left (↻ 6d 21h)
▸ Bash │ ✓ Read ×6 · ✓ Write ×4 · ✓ Web ×3 │ 🤖 Image Generator
```

### `compact`（省スペースな1行レイアウト）
```text
[Carbon · high] │ auto │ ~/AGY-Hud git:(main*) │ Ctx 14% │ 5h 96.4% · 7d 99.1%
```

---

## 主な特徴

- **2種類のクォータゲージ常時表示 (`5h` + `7d` 週間枠)**：5時間のローリング枠と7日間の週間上限を同時に可視化し、リセットまでのカウントダウン（`↻`）や消費ペース警告（`⚡`）を表示します。
- **モデルに応じたクォータプール自動切替**：Gemini 使用時は `gemini-5h` / `gemini-weekly` を表示し、Claude や GPT などのサードパーティモデルに切り替えると自動的に `3p 5h` / `3p 7d` プールへ切り替わります。
- **ターミナル幅への自動適応＆多言語ラベル (`en`, `zh`, `ja`, `ko`, `es`)**：80列の標準ターミナルからワイド画面（10段階バー＋`149k/1M` トークン表示に自動展開）、狭い分割ペインまで崩れずに描画します。日本語などの全角文字幅も正確に計算します。
- **リアルタイム実行テレメトリ (`transcript.jsonl`)**：現在実行中のツール（`▸ Bash`）、完了したツールの集計（`✓ Write ×20`）、稼働中のサブエージェント（`🤖 Image Generator`）、セッション時間、キャッシュヒット率をミリ秒単位で高速表示します。
- **対話型 TUI 設定パネル (`agy-hud config`)**：矢印キーで操作しながら、画面上部の**リアルタイムカラープレビュー**で5種類のテーマや4種類のバースタイルを即座に確認できます。
- **外部依存ゼロ**：Python 3.8+ 標準ライブラリのみで動作し、`npm` や `pip install` は一切不要です。

---

## クイックインストール

### macOS / Linux

**ワンライナーでインストール（推奨）：**

```bash
curl -fsSL https://raw.githubusercontent.com/lunarhash/AGY-Hud/main/install.sh | bash
```

または手動でクローンしてインストール：

```bash
git clone https://github.com/lunarhash/AGY-Hud.git ~/.gemini/antigravity-cli/agy-hud-src
~/.gemini/antigravity-cli/agy-hud-src/install.sh
```

### Windows (PowerShell)

```powershell
irm https://raw.githubusercontent.com/lunarhash/AGY-Hud/main/install.ps1 | iex
```

> すでに `agy` を起動中の場合は、`agy` 内で `/statusline enable` を実行（または再起動）するとすぐに反映されます。

---

## 使い方・カスタマイズ

### 1. 対話型 TUI コンフィギュレータを起動
```bash
agy-hud config
```
`↑/↓` で項目選択、`←/→/Space/Enter` で値の切り替え、`s/q` で保存して終了、`r` で初期設定に戻します。

### 2. よく使う CLI コマンド
```bash
# 全4種類のプリセットをプレビュー表示
agy-hud preview --all

# プリセット変更: essential (デフォルト) | full | compact | minimal
agy-hud preset full

# カラーテーマ変更 (全8種): default | catppuccin | tokyo-night | dracula | rose-pine | nord | gruvbox | solarized
agy-hud set theme dracula
agy-hud themes

# プログレスバーのスタイル変更 (全6種): smooth (█▋░) | block (█░) | dot (●○) | line (━─) | shaded (▓░) | braille (⣿⣄⣀)
agy-hud set barStyle smooth
agy-hud bars

# 環境診断＆レンダリング速度ベンチマーク
agy-hud doctor

# 表示言語を日本語に変更: en | zh | ja | ko | es
agy-hud set language ja

# 最新版へアップデート
agy-hud update
```

### 3. `agy` のチャットから直接設定
グローバルスキル `/agy-hud` が自動登録されるため、`agy` に自然言語で指示するだけで設定を変更できます：
- *「`/agy-hud` でテーマを catppuccin にして、日本語ラベルに変えて」*

---

## アンインストール

```bash
agy-hud uninstall
```

## ライセンス

MIT
