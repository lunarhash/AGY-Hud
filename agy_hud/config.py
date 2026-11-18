"""Configuration schema, presets, themes, and persistence for AGY-Hud."""

from __future__ import annotations
import copy
import json
import os
from typing import Any, Dict

CONFIG_DIR = os.environ.get(
    "AGY_HUD_CONFIG_DIR",
    os.path.expanduser("~/.gemini/antigravity-cli/agy-hud"),
)
CONFIG_PATH = os.path.join(CONFIG_DIR, "config.json")
AGY_SETTINGS_PATH = os.environ.get(
    "AGY_SETTINGS_PATH",
    os.path.expanduser("~/.gemini/antigravity-cli/settings.json"),
)

DEFAULT_CONFIG: Dict[str, Any] = {
    "preset": "essential",
    "language": "en",          # "en" | "zh"
    "lineLayout": "auto",      # "auto" | "expanded" | "compact"
    "theme": "default",        # "default" | "catppuccin" | "tokyo-night" | "nord" | "gruvbox"
    "barStyle": "block",       # "block" (█░) | "dot" (●○) | "line" (━─) | "shaded" (▓░)
    "barWidth": "auto",        # "auto" | int (5..20)
    "pathLevels": 2,           # 1..4
    "quota": {
        "mode": "remaining",   # "remaining" (battery style) | "used" (consumption style)
        "windows": "both",     # "both" (5h + 7d) | "5h" | "7d" | "all" (include 3p too)
        "showReset": True,
        "showPaceWarning": True,
    },
    "gitStatus": {
        "enabled": True,
        "showDirty": True,
        "showAheadBehind": True,
        "showFileStats": False,
    },
    "display": {
        "showModel": True,
        "showEffort": True,
        "showTier": True,
        "showMode": True,
        "showPath": True,
        "showContextBar": True,
        "contextValue": "auto",    # "auto" | "percent" | "tokens" | "both" | "remaining"
        "showQuota": True,
        "quotaBarEnabled": True,
        "showTools": "working",    # "working" | True | False
        "showAgents": True,
        "showTasks": True,
        "showDuration": False,
        "showCache": False,
        "showCost": False,
        "showVersion": False,
    },
}

PRESETS: Dict[str, Dict[str, Any]] = {
    "essential": {
        "preset": "essential",
        "lineLayout": "auto",
        "gitStatus": {
            "enabled": True,
            "showDirty": True,
            "showAheadBehind": True,
            "showFileStats": False,
        },
        "display": {
            "showModel": True,
            "showEffort": True,
            "showTier": True,
            "showMode": True,
            "showPath": True,
            "showContextBar": True,
            "contextValue": "auto",
            "showQuota": True,
            "quotaBarEnabled": True,
            "showTools": "working",
            "showAgents": True,
            "showTasks": True,
            "showDuration": False,
            "showCache": False,
            "showCost": False,
            "showVersion": False,
        },
    },
    "full": {
        "preset": "full",
        "lineLayout": "expanded",
        "gitStatus": {
            "enabled": True,
            "showDirty": True,
            "showAheadBehind": True,
            "showFileStats": True,
        },
        "display": {
            "showModel": True,
            "showEffort": True,
            "showTier": True,
            "showMode": True,
            "showPath": True,
            "showContextBar": True,
            "contextValue": "both",
            "showQuota": True,
            "quotaBarEnabled": True,
            "showTools": True,
            "showAgents": True,
            "showTasks": True,
            "showDuration": True,
            "showCache": True,
            "showCost": True,
            "showVersion": False,
        },
    },
    "compact": {
        "preset": "compact",
        "lineLayout": "compact",
        "gitStatus": {
            "enabled": True,
            "showDirty": True,
            "showAheadBehind": False,
            "showFileStats": False,
        },
        "display": {
            "showModel": True,
            "showEffort": True,
            "showTier": False,
            "showMode": True,
            "showPath": True,
            "showContextBar": False,
            "contextValue": "percent",
            "showQuota": True,
            "quotaBarEnabled": False,
            "showTools": False,
            "showAgents": False,
            "showTasks": True,
            "showDuration": False,
            "showCache": False,
            "showCost": False,
            "showVersion": False,
        },
    },
    "minimal": {
        "preset": "minimal",
        "lineLayout": "compact",
        "gitStatus": {
            "enabled": False,
            "showDirty": False,
            "showAheadBehind": False,
            "showFileStats": False,
        },
        "display": {
            "showModel": True,
            "showEffort": False,
            "showTier": False,
            "showMode": False,
            "showPath": False,
            "showContextBar": True,
            "contextValue": "percent",
            "showQuota": True,
            "quotaBarEnabled": True,
            "showTools": False,
            "showAgents": False,
            "showTasks": False,
            "showDuration": False,
            "showCache": False,
            "showCost": False,
            "showVersion": False,
        },
    },
}

THEMES: Dict[str, Dict[str, str]] = {
    "default": {
        "reset": "\033[0m",
        "bold": "\033[1m",
        "dim": "\033[90m",
        "label": "\033[37m",
        "accent": "\033[36m",
        "secondary": "\033[35m",
        "path": "\033[94m",
        "ok": "\033[32m",
        "warn": "\033[33m",
        "crit": "\033[31m",
    },
    "catppuccin": {
        "reset": "\033[0m",
        "bold": "\033[1m",
        "dim": "\033[38;5;243m",
        "label": "\033[38;5;253m",
        "accent": "\033[38;5;117m",     # Sky / Sapphire
        "secondary": "\033[38;5;183m",  # Mauve
        "path": "\033[38;5;111m",       # Blue
        "ok": "\033[38;5;150m",         # Green
        "warn": "\033[38;5;223m",       # Yellow / Peach
        "crit": "\033[38;5;211m",       # Red / Maroon
    },
    "tokyo-night": {
        "reset": "\033[0m",
        "bold": "\033[1m",
        "dim": "\033[38;5;60m",
        "label": "\033[38;5;189m",
        "accent": "\033[38;5;117m",     # Cyan
        "secondary": "\033[38;5;141m",  # Purple
        "path": "\033[38;5;111m",       # Blue
        "ok": "\033[38;5;114m",         # Green
        "warn": "\033[38;5;215m",       # Orange/Amber
        "crit": "\033[38;5;204m",       # Red
    },
    "nord": {
        "reset": "\033[0m",
        "bold": "\033[1m",
        "dim": "\033[38;5;60m",
        "label": "\033[38;5;254m",
        "accent": "\033[38;5;110m",     # Frost Cyan
        "secondary": "\033[38;5;139m",  # Aurora Purple
        "path": "\033[38;5;109m",       # Frost Blue
        "ok": "\033[38;5;108m",         # Aurora Green
        "warn": "\033[38;5;222m",       # Aurora Yellow
        "crit": "\033[38;5;174m",       # Aurora Red
    },
    "gruvbox": {
        "reset": "\033[0m",
        "bold": "\033[1m",
        "dim": "\033[38;5;245m",
        "label": "\033[38;5;223m",
        "accent": "\033[38;5;108m",     # Aqua
        "secondary": "\033[38;5;175m",  # Purple
        "path": "\033[38;5;109m",       # Blue
        "ok": "\033[38;5;142m",         # Green
        "warn": "\033[38;5;214m",       # Yellow
        "crit": "\033[38;5;167m",       # Red
    },
}

BAR_CHARS: Dict[str, tuple[str, str]] = {
    "block": ("█", "░"),
    "dot": ("●", "○"),
    "line": ("━", "─"),
    "shaded": ("▓", "░"),
}


def deep_merge(base: Dict[str, Any], override: Dict[str, Any]) -> Dict[str, Any]:
    result = copy.deepcopy(base)
    for k, v in override.items():
        if isinstance(v, dict) and isinstance(result.get(k), dict):
            result[k] = deep_merge(result[k], v)
        else:
            result[k] = copy.deepcopy(v)
    return result


def load_config(path: str | None = None) -> Dict[str, Any]:
    cfg_path = path or CONFIG_PATH
    cfg = copy.deepcopy(DEFAULT_CONFIG)
    if os.path.isfile(cfg_path):
        try:
            with open(cfg_path, "r", encoding="utf-8") as f:
                user_cfg = json.load(f)
            if isinstance(user_cfg, dict):
                preset_name = user_cfg.get("preset")
                if isinstance(preset_name, str) and preset_name in PRESETS:
                    cfg = deep_merge(cfg, PRESETS[preset_name])
                cfg = deep_merge(cfg, user_cfg)
        except Exception:
            pass
    return cfg


def save_config(cfg: Dict[str, Any], path: str | None = None) -> str:
    cfg_path = path or CONFIG_PATH
    os.makedirs(os.path.dirname(cfg_path), exist_ok=True)
    with open(cfg_path, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2, ensure_ascii=False)
        f.write("\n")
    return cfg_path


def apply_preset(cfg: Dict[str, Any], preset_name: str) -> Dict[str, Any]:
    if preset_name not in PRESETS:
        raise ValueError(f"Unknown preset '{preset_name}'. Choose from: {', '.join(PRESETS)}")
    # Preserve user's personal theme, language, barStyle, pathLevels, quota mode
    preserved = {
        "language": cfg.get("language", "en"),
        "theme": cfg.get("theme", "default"),
        "barStyle": cfg.get("barStyle", "block"),
        "barWidth": cfg.get("barWidth", "auto"),
        "pathLevels": cfg.get("pathLevels", 2),
        "quota": copy.deepcopy(cfg.get("quota", DEFAULT_CONFIG["quota"])),
    }
    merged = deep_merge(DEFAULT_CONFIG, PRESETS[preset_name])
    return deep_merge(merged, preserved)


def parse_scalar(val_str: str) -> Any:
    low = val_str.strip().lower()
    if low in ("true", "on", "yes"):
        return True
    if low in ("false", "off", "no"):
        return False
    if low.isdigit():
        return int(low)
    try:
        return float(val_str)
    except ValueError:
        return val_str


def set_by_dotted_key(cfg: Dict[str, Any], dotted_key: str, raw_value: str) -> Dict[str, Any]:
    val = parse_scalar(raw_value)
    if dotted_key == "preset":
        return apply_preset(cfg, str(val))
    parts = dotted_key.split(".")
    cur = cfg
    for p in parts[:-1]:
        if p not in cur or not isinstance(cur[p], dict):
            cur[p] = {}
        cur = cur[p]
    cur[parts[-1]] = val
    return cfg
