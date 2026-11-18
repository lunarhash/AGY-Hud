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

### `full` (Telemetría completa: tokens, turnos, duración, caché, archivos objetivo y subagentes)
```text
[Gemini 4 Carbon · high] Ultra │ auto │ ~/Projects/AGY-Hud git:(main* ↑1 ~2) │ 💬 8 │ ⏱ 18m │ cache 86% │ ● working
Context █▍░░░░░░░░ 14.2% (149k/1M) │ 5h █████████▌ 96.4% left (↻ 2h 15m) │ 7d █████████▊ 99.1% left (↻ 6d 21h)
▸ Edit renderer.py │ ✓ Write ×20 · ✓ Bash ×19 · ✓ Read ×14 │ 🤖 Image Generator
```

### `compact` (Diseño compacto en una sola línea)
```text
[Carbon · high] │ auto │ ~/AGY-Hud git:(main*) │ Ctx 14.2% │ 5h 96.4% · 7d 99.1%
```

---

## Características Principales

- **Barras Subpíxel de Alta Precisión (`smooth` y `braille`)**: Barras suaves con resolución de 1/8 de bloque (`█▉▊▋▌▍▎▏`) y Braille (`⣿⣷⣧⣇`), además de `block`, `dot`, `line` y `shaded`.
- **Medidores Dobles de Cuota (`5h` + `7d` Semanal) y Marca de Ritmo**: Muestra los límites de 5 horas y 7 días con cuenta regresiva (`↻`), alerta de consumo rápido (`⚡`) y marca visual de ritmo objetivo dentro de la barra (`│`).
- **Detección Automática por Modelo**: Muestra `gemini-5h` / `gemini-weekly` para Gemini y cambia automáticamente a `3p 5h` / `3p 7d` al usar Claude o GPT.
- **Archivos Objetivo en Vivo y Caché Ultrarrápido (`0.10ms`)**: Muestra el archivo o comando activo (`▸ Edit renderer.py`), conteo de herramientas (`✓ Write ×20`), subagentes (`🤖 Image Generator`), turnos (`💬 8`) y tasa de caché.
- **Aviso Inteligente de Compactación (`/compact`)**: Muestra automáticamente `(/compact)` cuando el contexto supera el `85%`.
- **8 Temas, 4 Separadores y 7 Idiomas**: Incluye `default`, `catppuccin`, `tokyo-night`, `dracula`, `rose-pine`, `nord`, `gruvbox` y `solarized`, con soporte nativo para `en`, `zh`, `zh-tw`, `ja`, `ko`, `es` y `ru`.
- **Configurador TUI, Diagnóstico y Sincronización**: Incluye `agy-hud config` con vista previa en vivo, `agy-hud doctor` y `export` / `import` entre equipos.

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

# Cambiar tema, barra e idioma
agy-hud set theme dracula
agy-hud set barStyle smooth
agy-hud set language es

# Diagnóstico, exportar/importar configuración y actualizar
agy-hud doctor
agy-hud export my-hud.json
agy-hud import my-hud.json
agy-hud update
```

## Desinstalación y Licencia

```bash
agy-hud uninstall
```

Licencia MIT
