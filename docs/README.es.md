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
  <strong>Español</strong> ·
  <a href="README.ru.md">Русский</a>
</p>

<p align="center">
  Un Heads-Up Display (HUD) de línea de estado en tiempo real y plugin nativo para <strong>Google Antigravity CLI (<code>agy</code>)</strong>, inspirado en <a href="https://github.com/jarrodwatts/claude-hud"><code>claude-hud</code></a> y sin dependencias externas.
</p>

<p align="center">
  <img src="../assets/preview.png" alt="Vista previa de AGY-Hud" width="820" />
</p>

---

## Vista Previa de Presets

### `essential` (HUD adaptable de 2 líneas por defecto)
```text
[Gemini 4 Carbon · high] Ultra │ auto │ ~/Projects/AGY-Hud git:(main*) │ ● working
Ctx █▏░░░░░░ 14.2% │ 5h ███████▌ 94.2% (↻2h15m) │ 7d ███████▏ 88.5% (↻5d22h)
```

### `full` (Telemetría completa: Orchestrator dual, tokens, turnos, duración, caché, objetivos, `/swarm` y subagentes)
```text
[Orch · Carbon·high → ▸Neon·high] Ultra v1.6.4 │ auto │ ~/Projects/AGY-Hud git:(main* ↑1 ~2) │ ● working
Context █▍░░░░░░░░ 14.2% (149k/1M) │ 💬 8 (P:3·E:7 E:74%) │ ⏱ 18m │ cache 86%
5h █████████▌ 96.4% left (↻ 2h 15m) │ 7d █████████▊ 99.1% left (↻ 6d 21h)
▸ FastEdit renderer.py +1 │ ✓ Read ×14 · ✓ FastSearch ×8 │ 🐝 Swarm ▸ 2 (api, ui) · 1 idle
```

### `compact` (Diseño compacto en una sola línea)
```text
[Carbon · high] │ auto │ ~/AGY-Hud git:(main*) │ Ctx 14.2% │ 5h 96.4% · 7d 99.1%
```

---

## Características Principales

- **Seguimiento Dual de Orchestrator y Telemetría Dividida**: Lee Planner, Executor y niveles de Effort desde `settings.json`, resalta en vivo el modelo activo (`[Orch · Carbon·high → ▸Neon·high]`, configurable con `display.orchestratorStyle`), asigna la cuota correcta y muestra pasos y proporción de descarga del Executor (`💬 8 (P:3·E:7 E:74%)`).
- **Barras Subpíxel de Alta Precisión (`smooth` y `braille`)**: Barras suaves con resolución de 1/8 de bloque (`█▉▊▋▌▍▎▏`) y Braille (`⣿⣷⣧⣇`), además de `block`, `dot`, `line` y `shaded`.
- **Medidores Dobles de Cuota (`5h` + `7d` Semanal), Marca de Ritmo y ETA de Agotamiento**: Muestra los límites de 5 horas y 7 días con cuenta regresiva (`↻`), alerta de consumo rápido (`⚡`), estimación de agotamiento (`⚡~1h15m→0%`) y marca de ritmo objetivo (`│`).
- **Telemetría Nativa `agy v1.6+`, `/swarm` y Nombres Cortos de Herramientas MCP**: Usa `current_usage` sin I/O para tasa de caché, distingue subagentes activos/completados, muestra `/swarm` (`🐝 Swarm`), indicadores `⚠ Approve` / `📥 +N` / `vim.mode`, nombres limpios para `agy-fast` y MCP (`FastSearch`, `FastEdit`, `srv:tool`), y soporte resiliente para Git worktrees (`⎇`), `REBASE` y repositorios grandes.
- **Alertas de Contexto en 2 Fases, Auto-Actualización Silenciosa de `agy` CLI y HUD, Recarga Sin Pérdida (`agy-r`) y Limpieza de Caché**: Aviso temprano a `≥200k` y sugerencia `(/compact)`; pre-actualización silenciosa de `agy` CLI cada 6 h sin interrumpir ventanas abiertas (`v1.6.4→1.6.5` vs `v1.6.4↻1.6.5`), recarga instantánea en el mismo panel con `Ctrl+D` → `agy-r` (`agy-reload`), auto-actualización del HUD y `agy-hud clean`.
- **8 Temas, 4 Separadores y 7 Idiomas**: Incluye `default`, `catppuccin`, `tokyo-night`, `dracula`, `rose-pine`, `nord`, `gruvbox` y `solarized`, con soporte nativo para `en`, `zh`, `zh-tw`, `ja`, `ko`, `es` y `ru`.
- **Configurador TUI, Diagnóstico y Sincronización**: Incluye `agy-hud config` con vista previa en vivo, `agy-hud doctor` (latencia y versión de `agy`) y `export` / `import` entre equipos.
- **Delegación Multi-Backend Opcional (`agy-worker`, Desactivada por Defecto)**: Desactivada de fábrica (`enabled: false`, `showDevin: false`) para mantener un HUD limpio; actívala solo cuando la necesites por sesión (`agy-worker session set auto`) o globalmente (`agy-worker config set enabled true`) con Devin / Codex / Claude CLI.

---

## Instalación Rápida

### macOS y Linux

```bash
curl -fsSL https://raw.githubusercontent.com/lunarhash/AGY-Hud/main/install.sh | bash
```

### Windows (PowerShell)

```powershell
irm https://raw.githubusercontent.com/lunarhash/AGY-Hud/main/install.ps1 | iex
```

---

## Uso y Configuración

```bash
# Abrir configurador interactivo TUI con vista previa en vivo
agy-hud config

# Previsualizar presets, 8 temas y 6 estilos de barra
agy-hud preview --all
agy-hud themes
agy-hud bars

# Cambiar preset: essential | full | compact | minimal
agy-hud preset full

# Cambiar tema, barra, idioma y estilo de Orchestrator
agy-hud set theme dracula
agy-hud set barStyle smooth
agy-hud set language es
agy-hud set display.orchestratorStyle both

# Diagnóstico, limpieza de caché, recarga sin pérdida de agy CLI, sincronización y actualización
agy-hud doctor
agy-hud clean --days 14
agy-r                  # alias de agy-reload (tras Ctrl+D en agy)
agy-hud export my-hud.json
agy-hud import my-hud.json
agy-hud update
```

## Desinstalación y Licencia

```bash
agy-hud uninstall
```

Licencia MIT
