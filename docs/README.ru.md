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
  <a href="README.ja.md">日本語</a> ·
  <a href="README.ko.md">한국어</a> ·
  <a href="README.es.md">Español</a> ·
  <strong>Русский</strong>
</p>

<p align="center">
  Информативная статусная панель реального времени (HUD) и нативный плагин для <strong>Google Antigravity CLI (<code>agy</code>)</strong> без внешних зависимостей, вдохновлённый <a href="https://github.com/jarrodwatts/claude-hud"><code>claude-hud</code></a>.
</p>

<p align="center">
  <img src="../assets/preview.png" alt="Скриншот AGY-Hud в терминале" width="820" />
</p>

---

## Пресеты отображения

### `essential` (Адаптивный двухстрочный HUD по умолчанию)
```text
[Gemini 4 Carbon · high] Ultra │ auto │ ~/Projects/AGY-Hud git:(main*) │ ● working
Ctx █▏░░░░░░ 14.2% │ 5h ███████▌ 94.2% (↻2h15m) │ 7d ███████▏ 88.5% (↻5d22h)
```

### `full` (Полная телеметрия: токены, ходы, время сессии, кэш, активные файлы и субагенты)
```text
[Gemini 4 Carbon · high] Ultra │ auto │ ~/Projects/AGY-Hud git:(main* ↑1 ~2) │ 💬 8 │ ⏱ 18m │ cache 86% │ ● working
Context █▍░░░░░░░░ 14.2% (149k/1M) │ 5h █████████▌ 96.4% left (↻ 2h 15m) │ 7d █████████▊ 99.1% left (↻ 6d 21h)
▸ Edit renderer.py │ ✓ Write ×20 · ✓ Bash ×19 · ✓ Read ×14 │ 🤖 Image Generator
```

### `compact` (Компактный однострочный режим)
```text
[Carbon · high] │ auto │ ~/AGY-Hud git:(main*) │ Ctx 14.2% │ 5h 96.4% · 7d 99.1%
```

---

## Основные возможности

- **Плавные субпиксельные индикаторы (`smooth` и `braille`)**: Шкалы высокой точности с шагом 1/8 символа (`█▉▊▋▌▍▎▏`) и шрифтом Брайля (`⣿⣷⣧⣇`), а также стили `block`, `dot`, `line` и `shaded`.
- **Двойной мониторинг квот (`5h` + `7d` недельная квота) и метка темпа**: Одновременно отображает 5-часовой скользящий лимит и 7-дневный недельный лимит с таймером сброса (`↻`), предупреждением о быстром расходе (`⚡`) и целевой засечкой темпа внутри шкалы (`│`).
- **Автоматическое переключение пулов по модели**: Показывает `gemini-5h` / `gemini-weekly` для моделей Gemini и автоматически переключается на `3p 5h` / `3p 7d` при выборе сторонних моделей (Claude, GPT).
- **Отслеживание целей инструментов и мгновенный кэш (`0.10 мс`)**: Инкрементальный парсинг `transcript.jsonl` показывает редактируемые файлы в реальном времени (`▸ Edit renderer.py`), статистику вызовов инструментов (`✓ Write ×20`), субагентов (`🤖 Image Generator`), счётчик ходов (`💬 8`) и процент попаданий в кэш.
- **Умная подсказка сжатия контекста (`/compact`)**: Автоматически выводит подсказку `(/compact)` при заполнении контекстного окна на `≥85%`.
- **8 цветовых тем, 4 разделителя и 7 языков**: Встроенные темы `default`, `catppuccin`, `tokyo-night`, `dracula`, `rose-pine`, `nord`, `gruvbox`, `solarized` и локализация меток на русском (`ru`), английском, китайском (упр./трад.), японском, корейском и испанском языках.
- **Интерактивный TUI-конфигуратор, диагностика и синхронизация**: Меню `agy-hud config` с живым предпросмотром, диагностика `agy-hud doctor` и команды `export` / `import` для переноса настроек между компьютерами.

---

## Быстрая установка

### macOS и Linux

**Установка одной командой (рекомендуется):**

```bash
curl -fsSL https://raw.githubusercontent.com/lunarhash/AGY-Hud/main/install.sh | bash
```

Или ручное клонирование:

```bash
git clone https://github.com/lunarhash/AGY-Hud.git ~/.gemini/antigravity-cli/agy-hud-src
~/.gemini/antigravity-cli/agy-hud-src/install.sh
```

### Windows (PowerShell)

```powershell
irm https://raw.githubusercontent.com/lunarhash/AGY-Hud/main/install.ps1 | iex
```

> Если окно `agy` уже открыто во время установки, выполните `/statusline enable` внутри `agy` (или перезапустите `agy`) для мгновенной активации.

---

## Использование и настройка

### 1. Интерактивный TUI-конфигуратор (с живым предпросмотром)
```bash
agy-hud config
```
Клавиши `↑/↓` — выбор пункта, `←/→/Пробел/Enter` — переключение значения, `s/q` — сохранить и выйти, `r` — сброс по умолчанию.

### 2. Быстрые команды CLI
```bash
# Предпросмотр всех 4 пресетов, 8 тем или 6 стилей шкалы
agy-hud preview --all
agy-hud themes
agy-hud bars

# Выбрать пресет: essential (по умолчанию) | full | compact | minimal
agy-hud preset full

# Сменить цветовую тему: default | catppuccin | tokyo-night | dracula | rose-pine | nord | gruvbox | solarized
agy-hud set theme dracula

# Сменить стиль шкалы: smooth (█▋░) | block (█░) | dot (●○) | line (━─) | shaded (▓░) | braille (⣿⣄⣀)
agy-hud set barStyle smooth

# Включить русские метки HUD: en | zh | zh-tw | ja | ko | es | ru
agy-hud set language ru

# Диагностика окружения и тест скорости рендеринга
agy-hud doctor

# Экспорт / Импорт конфигурации и обновление на любом компьютере
agy-hud export my-hud.json
agy-hud import my-hud.json
agy-hud update
```

### 3. Настройка прямо из чата `agy`
Благодаря встроенному глобальному навыку `/agy-hud` вы можете просто написать агенту в `agy`:
- *«Через `/agy-hud` включи тему dracula и русский язык статусной строки»*

---

## Удаление

```bash
agy-hud uninstall
```

## Лицензия

MIT
