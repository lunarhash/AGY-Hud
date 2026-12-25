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

### `full` (Полная телеметрия: двойная модель Orchestrator, токены, ходы, время сессии, кэш, активные файлы, `/swarm` и субагенты)
```text
[Orch · Carbon·high → ▸Neon·high] Ultra v1.6.4 │ auto │ ~/Projects/AGY-Hud git:(main* ↑1 ~2) │ ● working
Context █▍░░░░░░░░ 14.2% (149k/1M) │ 💬 8 (P:3·E:7 E:74%) │ ⏱ 18m │ cache 86%
5h █████████▌ 96.4% left (↻ 2h 15m) │ 7d █████████▊ 99.1% left (↻ 6d 21h)
▸ FastEdit renderer.py +1 │ ✓ Read ×14 · ✓ FastSearch ×8 │ 🐝 Swarm ▸ 2 (api, ui) · 1 idle
```

### `compact` (Компактный однострочный режим)
```text
[Carbon · high] │ auto │ ~/AGY-Hud git:(main*) │ Ctx 14.2% │ 5h 96.4% · 7d 99.1%
```

---

## Основные возможности

- **Отслеживание двойной модели Orchestrator и раздельная телеметрия**: Читает Planner, Executor и уровни Effort из `settings.json`, подсвечивает активный этап (`[Orch · Carbon·high → ▸Neon·high]`, настраивается через `display.orchestratorStyle`), точно маршрутизирует пулы квот и показывает соотношение шагов и токенов Executor (`💬 8 (P:3·E:7 E:74%)`).
- **Плавные субпиксельные индикаторы (`smooth` и `braille`)**: Шкалы высокой точности с шагом 1/8 символа (`█▉▊▋▌▍▎▏`) и шрифтом Брайля (`⣿⣷⣧⣇`), а также стили `block`, `dot`, `line` и `shaded`.
- **Двойной мониторинг квот (`5h` + `7d`), метка темпа и ETA исчерпания**: Отображает 5-часовой и 7-дневный лимиты с таймером сброса (`↻`), предупреждением о быстром расходе (`⚡`), прогнозом исчерпания (`⚡~1h15m→0%`) и целевой засечкой внутри шкалы (`│`).
- **Нативная телеметрия `agy v1.6+`, `/swarm` и сокращение имён MCP-инструментов**: Процент кэша без I/O через `current_usage`, разделение активных и завершённых субагентов, индикатор `/swarm` (`🐝 Swarm`), уведомления `⚠ Approve` / `📥 +N` / `vim.mode`, компактные имена `agy-fast` и MCP (`FastSearch`, `FastEdit`, `srv:tool`), а также поддержка Git worktree (`⎇`), `REBASE` и fallback для больших репозиториев.
- **Двухуровневые предупреждения контекста, фоновое обновление `agy` CLI и HUD, перезапуск без потери чата (`agy-r`) и очистка кэша**: Предупреждение на `≥200k` и подсказка `(/compact)`; фоновый `agy update` каждые 6 ч без затрагивания открытых окон (`v1.6.4→1.6.5` / готово к перезапуску `v1.6.4↻1.6.5`), мгновенный возврат в текущий чат в той же панели через `Ctrl+D` → `agy-r` (`agy-reload`), автообновление HUD и команда `agy-hud clean`.
- **8 цветовых тем, 4 разделителя и 7 языков**: Встроенные темы `default`, `catppuccin`, `tokyo-night`, `dracula`, `rose-pine`, `nord`, `gruvbox`, `solarized` и локализация меток на русском (`ru`), английском, китайском (упр./трад.), японском, корейском и испанском языках.
- **Интерактивный TUI-конфигуратор, диагностика и синхронизация**: Меню `agy-hud config` с живым предпросмотром, диагностика `agy-hud doctor` (латентность и версия `agy`) и `export` / `import` между компьютерами.
- **Опциональный мультибэкенд-воркер (`agy-worker`, отключён по умолчанию)**: При новой установке отключён (`enabled: false`, `showDevin: false`), чтобы HUD оставался чистым; при необходимости включается на сессию (`agy-worker session set auto`) или глобально (`agy-worker config set enabled true`) для делегирования в Devin / Codex / Claude CLI.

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

# Стиль отображения Orchestrator: both | active | mini
agy-hud set display.orchestratorStyle both

# Диагностика окружения, тест скорости и проверка версии agy CLI
agy-hud doctor

# Очистка устаревшего кэша сессий старше N дней
agy-hud clean --days 14

# Перезапуск agy CLI в той же панели без потери диалога (после Ctrl+D)
agy-r          # алиас для agy-reload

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
