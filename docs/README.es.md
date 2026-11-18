# AGY-Hud

<p align="center">
  <a href="../README.md">English</a> ·
  <a href="README.zh-CN.md">简体中文</a> ·
  <a href="README.ja.md">日本語</a> ·
  <a href="README.ko.md">한국어</a> ·
  <strong>Español</strong>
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
Ctx █░░░░░░░ 14% │ 5h ███████░ 96.4% (↻2h15m) │ 7d ███████░ 99.1% (↻6d21h)
```

### `full` (Telemetría completa: tokens, duración, caché, herramientas en vivo y subagentes)
```text
[Gemini 4 Carbon · high] Ultra │ auto │ ~/Projects/AGY-Hud git:(main* ↑1 ~2) │ ⏱ 18m │ cache 86% │ ● working
Context █░░░░░░░░░ 14% (149k/1M) │ 5h █████████░ 96.4% left (↻ 2h 15m) │ 7d █████████░ 99.1% left (↻ 6d 21h)
▸ Bash │ ✓ Read ×6 · ✓ Write ×4 · ✓ Web ×3 │ 🤖 Image Generator
```

### `compact` (Diseño compacto en una sola línea)
```text
[Carbon · high] │ auto │ ~/AGY-Hud git:(main*) │ Ctx 14% │ 5h 96.4% · 7d 99.1%
```

---

## Características Principales

- **Medidores Dobles de Cuota (`5h` + `7d` Semanal)**: Muestra simultáneamente el límite móvil de 5 horas y el límite semanal de 7 días, junto con cuenta regresiva de reinicio (`↻`) y alerta de ritmo de consumo (`⚡`).
- **Detección Automática por Modelo**: Muestra `gemini-5h` / `gemini-weekly` al usar modelos Gemini y cambia automáticamente a `3p 5h` / `3p 7d` al usar modelos de terceros como Claude o GPT.
- **Diseño Adaptable y Multilenguaje (`en`, `zh`, `ja`, `ko`, `es`)**: Se adapta automáticamente a terminales estándar de 80 columnas, monitores anchos (expandiendo a barras de 10 bloques y conteo de tokens `149k/1M`) y paneles divididos.
- **Telemetría en Tiempo Real (`transcript.jsonl`)**: Escaneo ultrarrápido de herramientas en ejecución (`▸ Bash`), conteo agregado de herramientas completadas (`✓ Write ×20`), subagentes activos (`🤖 Image Generator`), duración de sesión y porcentaje de aciertos de caché.
- **Configurador Interactivo TUI (`agy-hud config`)**: Menú interactivo con teclas de dirección y **vista previa en color en tiempo real** para personalizar 5 temas y 4 estilos de barra.
- **Cero Dependencias Externas**: Funciona únicamente con la biblioteca estándar de Python 3.8+ sin necesidad de `npm`, `node` ni `pip install`.

---

## Instalación Rápida

### macOS y Linux

**Instalación en una sola línea (recomendado):**

```bash
curl -fsSL https://raw.githubusercontent.com/lunarhash/AGY-Hud/main/install.sh | bash
```

O clonando manualmente el repositorio:

```bash
git clone https://github.com/lunarhash/AGY-Hud.git ~/.gemini/antigravity-cli/agy-hud-src
~/.gemini/antigravity-cli/agy-hud-src/install.sh
```

### Windows (PowerShell)

```powershell
irm https://raw.githubusercontent.com/lunarhash/AGY-Hud/main/install.ps1 | iex
```

> Si ya tienes una ventana de `agy` abierta durante la instalación, ejecuta `/statusline enable` dentro de `agy` (o reinicia `agy`) para activarlo al instante.

---

## Uso y Configuración

### 1. Configurador Interactivo TUI (con vista previa en vivo)
```bash
agy-hud config
```
Usa `↑/↓` para navegar, `←/→/Espacio/Enter` para cambiar valores, `s/q` para guardar y salir, y `r` para restaurar los valores por defecto.

### 2. Comandos Rápidos de CLI
```bash
# Ver vista previa de los 4 presets
agy-hud preview --all

# Cambiar preset: essential (por defecto) | full | compact | minimal
agy-hud preset full

# Cambiar tema de color (8 incluidos): default | catppuccin | tokyo-night | dracula | rose-pine | nord | gruvbox | solarized
agy-hud set theme dracula
agy-hud themes

# Cambiar estilo de barra (6 incluidos): smooth (█▋░) | block (█░) | dot (●○) | line (━─) | shaded (▓░) | braille (⣿⣄⣀)
agy-hud set barStyle smooth
agy-hud bars

# Diagnóstico de entorno y benchmark de velocidad
agy-hud doctor

# Cambiar etiquetas del HUD a español: en | zh | ja | ko | es
agy-hud set language es

# Actualizar AGY-Hud en cualquier equipo
agy-hud update
```

### 3. Configurar directamente desde el chat de `agy`
Al instalar AGY-Hud se registra automáticamente la skill global `/agy-hud`. Puedes pedirle directamente al agente:
- *"Usa `/agy-hud` para cambiar al tema catppuccin y poner las etiquetas en español"*

---

## Desinstalación

```bash
agy-hud uninstall
```

## Licencia

MIT
