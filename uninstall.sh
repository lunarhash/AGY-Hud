#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
python3 "$SCRIPT_DIR/bin/agy-hud" uninstall
rm -f "$HOME/.local/bin/agy-hud" "$HOME/.local/bin/agy-worker" "$HOME/.local/bin/devin-worker"
echo "✓ Uninstalled AGY-Hud & AGY-Worker."
