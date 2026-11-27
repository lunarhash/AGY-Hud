#!/usr/bin/env bash
set -euo pipefail

# AGY-Hud One-Line Installer for macOS & Linux
# Usage:
#   One-line remote:  curl -fsSL https://raw.githubusercontent.com/lunarhash/AGY-Hud/main/install.sh | bash
#   Local clone:      ./install.sh

INSTALL_DIR="${AGY_HUD_INSTALL_DIR:-$HOME/.gemini/antigravity-cli/agy-hud-src}"
REPO_URL="${AGY_HUD_REPO:-https://github.com/lunarhash/AGY-Hud.git}"

if ! command -v python3 >/dev/null 2>&1; then
  echo "❌ Error: python3 is required but was not found on PATH." >&2
  exit 1
fi

SCRIPT_DIR=""
if [ -n "${BASH_SOURCE[0]:-}" ] && [ -f "${BASH_SOURCE[0]}" ]; then
  SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
fi

if [ -n "$SCRIPT_DIR" ] && [ -f "$SCRIPT_DIR/bin/agy-hud" ] && [ -d "$SCRIPT_DIR/agy_hud" ]; then
  TARGET_DIR="$SCRIPT_DIR"
else
  if [ -z "$REPO_URL" ]; then
    echo "❌ Error: AGY_HUD_REPO is not set for remote installation." >&2
    echo "   Set AGY_HUD_REPO=https://github.com/<owner>/AGY-Hud.git and re-run." >&2
    exit 1
  fi
  if ! command -v git >/dev/null 2>&1; then
    echo "❌ Error: git is required for remote installation." >&2
    exit 1
  fi
  mkdir -p "$(dirname "$INSTALL_DIR")"
  if [ -d "$INSTALL_DIR/.git" ]; then
    echo "↻ Updating existing AGY-Hud in $INSTALL_DIR..."
    git -C "$INSTALL_DIR" pull --ff-only
  else
    rm -rf "$INSTALL_DIR"
    echo "⬇ Cloning AGY-Hud into $INSTALL_DIR..."
    git clone --depth 1 "$REPO_URL" "$INSTALL_DIR"
  fi
  TARGET_DIR="$INSTALL_DIR"
fi

chmod +x "$TARGET_DIR/bin/agy-hud"
[ -f "$TARGET_DIR/bin/agy-worker" ] && chmod +x "$TARGET_DIR/bin/agy-worker"
python3 "$TARGET_DIR/bin/agy-hud" install

case ":$PATH:" in
  *":$HOME/.local/bin:"*) ;;
  *)
    echo ""
    echo "💡 Note: Add ~/.local/bin to your PATH to run 'agy-hud' from anywhere:"
    echo "   echo 'export PATH=\"\$HOME/.local/bin:\$PATH\"' >> ~/.zshrc && source ~/.zshrc"
    ;;
esac
