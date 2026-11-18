"""Command-line interface and interactive TUI configurator for AGY-Hud."""

from __future__ import annotations
import copy
import json
import os
import shutil
import subprocess
import sys
from typing import Any, Dict, List, Tuple

from . import __version__
from .config import (
    AGY_SETTINGS_PATH,
    BAR_CHARS,
    CONFIG_PATH,
    DEFAULT_CONFIG,
    PRESETS,
    THEMES,
    apply_preset,
    load_config,
    save_config,
    set_by_dotted_key,
)
from .renderer import render_hud

SAMPLE_STATE: Dict[str, Any] = {
    "cwd": os.getcwd(),
    "version": "1.4.5",
    "model": {
        "id": "Gemini 4 Carbon (High)",
        "display_name": "Gemini 4 Carbon (High)",
        "effort": "high",
    },
    "context_window": {
        "total_input_tokens": 88244,
        "total_output_tokens": 61074,
        "context_window_size": 1048576,
        "used_percentage": 14.2,
        "remaining_percentage": 85.8,
    },
    "quota": {
        "gemini-5h": {
            "remaining_fraction": 0.942,
            "reset_in_seconds": 8154,
        },
        "gemini-weekly": {
            "remaining_fraction": 0.885,
            "reset_in_seconds": 512400,
        },
        "3p-5h": {
            "remaining_fraction": 1.0,
            "reset_in_seconds": 17800,
        },
        "3p-weekly": {
            "remaining_fraction": 0.96,
            "reset_in_seconds": 590000,
        },
    },
    "agent_state": "working",
    "cycle_mode": "auto",
    "plan_tier": "Google AI Ultra",
    "task_count": 1,
    "cost": {"total_usd": 0.18},
    "terminal_width": 96,
}


def get_bin_script_path() -> str:
    pkg_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    candidate = os.path.join(pkg_root, "bin", "agy-hud")
    if os.path.exists(candidate):
        return candidate
    which_p = shutil.which("agy-hud")
    if which_p:
        return os.path.abspath(which_p)
    return candidate


def get_repo_root() -> str:
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def cmd_render() -> int:
    try:
        raw = sys.stdin.read()
        data = json.loads(raw) if raw.strip() else {}
        cfg = load_config()
        sys.stdout.write(render_hud(data, cfg))
    except Exception:
        sys.stdout.write("\033[36m[AGY-Hud]\033[0m \033[90m│\033[0m \033[33mauto\033[0m\n")
    return 0


def cmd_preview(show_all: bool = False) -> int:
    cols = shutil.get_terminal_size((100, 24)).columns
    sample = copy.deepcopy(SAMPLE_STATE)
    sample["terminal_width"] = cols
    sample["cwd"] = os.getcwd()

    cfg = load_config()
    if not show_all:
        print(f"\033[90m── AGY-Hud Preview (preset={cfg.get('preset')}, theme={cfg.get('theme')}, width={cols}) ──\033[0m")
        sys.stdout.write(render_hud(sample, cfg))
        print("\033[90m" + "─" * min(cols, 72) + "\033[0m")
        return 0

    for pname in PRESETS:
        pcfg = apply_preset(cfg, pname)
        print(f"\033[1;36m▸ Preset: {pname}\033[0m")
        sys.stdout.write(render_hud(sample, pcfg))
        print()
    return 0


def cmd_install() -> int:
    bin_path = get_bin_script_path()
    os.chmod(bin_path, 0o755)
    render_cmd = f'"{bin_path}" render' if " " in bin_path else f"{bin_path} render"

    # 1. Ensure default config.json exists
    if not os.path.isfile(CONFIG_PATH):
        save_config(copy.deepcopy(DEFAULT_CONFIG))

    # 2. Wire statusLine into ~/.gemini/antigravity-cli/settings.json
    settings: Dict[str, Any] = {}
    if os.path.isfile(AGY_SETTINGS_PATH):
        try:
            with open(AGY_SETTINGS_PATH, "r", encoding="utf-8") as f:
                loaded = json.load(f)
            if isinstance(loaded, dict):
                settings = loaded
        except Exception as exc:
            print(f"⚠ Failed to parse existing {AGY_SETTINGS_PATH}: {exc}", file=sys.stderr)
            return 1

    settings["statusLine"] = {
        "type": "command",
        "command": render_cmd,
        "enabled": True,
        "padding": 0,
        "stack_with_default": False,
    }
    os.makedirs(os.path.dirname(AGY_SETTINGS_PATH), exist_ok=True)
    with open(AGY_SETTINGS_PATH, "w", encoding="utf-8") as f:
        json.dump(settings, f, indent=2, ensure_ascii=False)
        f.write("\n")

    # 3. Install global Antigravity skill so `/agy-hud` works in any workspace
    repo_root = get_repo_root()
    src_skill = os.path.join(repo_root, "skills", "agy-hud")
    dst_skill = os.path.expanduser("~/.gemini/config/skills/agy-hud")
    if os.path.isdir(src_skill):
        os.makedirs(os.path.dirname(dst_skill), exist_ok=True)
        if os.path.islink(dst_skill) or os.path.exists(dst_skill):
            if os.path.islink(dst_skill):
                os.unlink(dst_skill)
            else:
                shutil.rmtree(dst_skill)
        shutil.copytree(src_skill, dst_skill)

    # 4. Symlink ~/.local/bin/agy-hud for convenient terminal usage
    local_bin_dir = os.path.expanduser("~/.local/bin")
    os.makedirs(local_bin_dir, exist_ok=True)
    symlink_target = os.path.join(local_bin_dir, "agy-hud")
    try:
        if os.path.abspath(bin_path) != os.path.abspath(symlink_target):
            if os.path.islink(symlink_target) or os.path.exists(symlink_target):
                os.unlink(symlink_target)
            os.symlink(bin_path, symlink_target)
    except Exception:
        pass

    print(f"\033[32m✓ AGY-Hud v{__version__} installed successfully!\033[0m")
    print(f"  • StatusLine wired in: {AGY_SETTINGS_PATH}")
    print(f"  • HUD Config file:     {CONFIG_PATH}")
    print(f"  • CLI executable:      {symlink_target}")
    print()
    cmd_preview(show_all=False)
    print("\nTip: Run \033[36magy-hud config\033[0m anytime to open the interactive settings menu.")
    return 0


def cmd_uninstall() -> int:
    if os.path.isfile(AGY_SETTINGS_PATH):
        try:
            with open(AGY_SETTINGS_PATH, "r", encoding="utf-8") as f:
                settings = json.load(f)
            if isinstance(settings, dict) and "statusLine" in settings:
                del settings["statusLine"]
                with open(AGY_SETTINGS_PATH, "w", encoding="utf-8") as f:
                    json.dump(settings, f, indent=2, ensure_ascii=False)
                    f.write("\n")
        except Exception as exc:
            print(f"⚠ Could not update {AGY_SETTINGS_PATH}: {exc}", file=sys.stderr)
            return 1

    dst_skill = os.path.expanduser("~/.gemini/config/skills/agy-hud")
    if os.path.islink(dst_skill):
        os.unlink(dst_skill)
    elif os.path.isdir(dst_skill):
        shutil.rmtree(dst_skill)

    print("\033[32m✓ AGY-Hud removed from Antigravity settings.json (reverted to default statusline).\033[0m")
    return 0


def cmd_update() -> int:
    repo_root = get_repo_root()
    if not os.path.isdir(os.path.join(repo_root, ".git")):
        print(f"⚠ {repo_root} is not a git repository; cannot git pull.", file=sys.stderr)
        return 1
    proc = subprocess.run(["git", "-C", repo_root, "pull", "--ff-only"])
    if proc.returncode == 0:
        print("\033[32m✓ AGY-Hud updated!\033[0m")
        return cmd_install()
    return proc.returncode


# --- Interactive TUI Configurator ---

MENU_ITEMS: List[Tuple[str, str, List[Any]]] = [
    ("Preset 预设模板", "preset", list(PRESETS.keys())),
    ("Language 界面语言", "language", ["en", "zh", "ja", "ko", "es"]),
    ("Theme 配色主题", "theme", list(THEMES.keys())),
    ("Bar Style 进度条样式", "barStyle", list(BAR_CHARS.keys())),
    ("Layout 布局模式", "lineLayout", ["auto", "expanded", "compact"]),
    ("Quota Mode 额度显示方式", "quota.mode", ["remaining", "used"]),
    ("Quota Windows 额度周期", "quota.windows", ["both", "5h", "7d", "all"]),
    ("Quota Reset Timer 刷新倒计时", "quota.showReset", [True, False]),
    ("Pace Warning 超速消耗预警(⚡)", "quota.showPaceWarning", [True, False]),
    ("Context Value 上下文数值", "display.contextValue", ["auto", "percent", "both", "tokens", "remaining"]),
    ("Show Tools 工具调用统计", "display.showTools", ["working", True, False]),
    ("Show Subagents 子智能体状态", "display.showAgents", [True, False]),
    ("Show Git Status 显示Git分支", "gitStatus.enabled", [True, False]),
    ("Git File Stats 显示Git文件增改", "gitStatus.showFileStats", [True, False]),
    ("Show Session Duration 会话时长", "display.showDuration", [True, False]),
    ("Show Cache Hit% 缓存命中率", "display.showCache", [True, False]),
    ("Show Cost 显示账单估算", "display.showCost", [True, False]),
    ("Path Depth 目录层级深度", "pathLevels", [1, 2, 3]),
]


def _get_nested(cfg: Dict[str, Any], dotted: str) -> Any:
    cur: Any = cfg
    for p in dotted.split("."):
        if not isinstance(cur, dict):
            return None
        cur = cur.get(p)
    return cur


def _cycle_option(cfg: Dict[str, Any], dotted: str, choices: List[Any], step: int) -> Dict[str, Any]:
    cur_val = _get_nested(cfg, dotted)
    try:
        idx = choices.index(cur_val)
    except ValueError:
        idx = 0
    next_val = choices[(idx + step) % len(choices)]
    if dotted == "preset":
        return apply_preset(cfg, str(next_val))
    parts = dotted.split(".")
    target = cfg
    for p in parts[:-1]:
        if p not in target or not isinstance(target[p], dict):
            target[p] = {}
        target = target[p]
    target[parts[-1]] = next_val
    return cfg


def _read_key() -> str:
    import termios
    import tty

    fd = sys.stdin.fileno()
    old = termios.tcgetattr(fd)
    try:
        tty.setraw(fd)
        ch = sys.stdin.read(1)
        if ch == "\x1b":
            seq = sys.stdin.read(2)
            if seq == "[A":
                return "UP"
            if seq == "[B":
                return "DOWN"
            if seq == "[C":
                return "RIGHT"
            if seq == "[D":
                return "LEFT"
            return "ESC"
        if ch in ("\r", "\n"):
            return "ENTER"
        if ch == " ":
            return "SPACE"
        if ch == "\x03":
            return "CTRL_C"
        return ch
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, old)


def cmd_interactive_config() -> int:
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        print(json.dumps(load_config(), indent=2, ensure_ascii=False))
        return 0

    cfg = load_config()
    cursor = 0

    try:
        while True:
            cols = shutil.get_terminal_size((100, 28)).columns
            sample = copy.deepcopy(SAMPLE_STATE)
            sample["terminal_width"] = cols
            sample["cwd"] = os.getcwd()

            sys.stdout.write("\033[2J\033[H")
            sys.stdout.write(
                f"\033[1;36mAGY-Hud v{__version__} Interactive Configurator\033[0m "
                f"\033[90m({CONFIG_PATH})\033[0m\n"
            )
            sys.stdout.write("\033[90m" + "─" * min(cols, 78) + "\033[0m\n")
            sys.stdout.write("\033[90mLive Preview 实时预览:\033[0m\n")
            sys.stdout.write(render_hud(sample, cfg))
            sys.stdout.write("\033[90m" + "─" * min(cols, 78) + "\033[0m\n")
            sys.stdout.write(
                "\033[90m[↑/↓] 选择项   [←/→/Space/Enter] 切换值   [s/q] 保存退出   [r] 恢复默认\033[0m\n\n"
            )

            for i, (title, dotted, choices) in enumerate(MENU_ITEMS):
                val = _get_nested(cfg, dotted)
                pointer = "\033[1;36m❯\033[0m" if i == cursor else " "
                title_col = "\033[1;37m" if i == cursor else "\033[37m"
                val_str = str(val)
                if val is True:
                    v_disp = "\033[32mon\033[0m"
                elif val is False:
                    v_disp = "\033[90moff\033[0m"
                else:
                    v_disp = f"\033[36m{val_str}\033[0m"
                sys.stdout.write(f" {pointer} {title_col}{title:<34}\033[0m ◀ {v_disp} ▶\n")

            sys.stdout.flush()
            key = _read_key()
            if key in ("UP", "k"):
                cursor = (cursor - 1) % len(MENU_ITEMS)
            elif key in ("DOWN", "j"):
                cursor = (cursor + 1) % len(MENU_ITEMS)
            elif key in ("RIGHT", "SPACE", "ENTER", "l"):
                _, dotted, choices = MENU_ITEMS[cursor]
                cfg = _cycle_option(cfg, dotted, choices, +1)
            elif key in ("LEFT", "h"):
                _, dotted, choices = MENU_ITEMS[cursor]
                cfg = _cycle_option(cfg, dotted, choices, -1)
            elif key in ("r", "R"):
                cfg = copy.deepcopy(DEFAULT_CONFIG)
            elif key in ("s", "S", "q", "Q"):
                save_config(cfg)
                sys.stdout.write("\n\033[32m✓ Saved configuration to " + CONFIG_PATH + "\033[0m\n")
                return 0
            elif key in ("ESC", "CTRL_C"):
                sys.stdout.write("\n\033[90mCancelled without saving.\033[0m\n")
                return 0
    except Exception as exc:
        print(f"\n⚠ Interactive terminal unavailable ({exc}). Use 'agy-hud set <key> <value>'.", file=sys.stderr)
        return 1


HELP_TEXT = f"""\033[1;36mAGY-Hud v{__version__}\033[0m — claude-hud style statusline HUD for Google Antigravity CLI (agy)

\033[1mUsage:\033[0m
  agy-hud                        Open interactive TUI configurator (or render if piped)
  agy-hud config                 Open interactive TUI configurator with live preview
  agy-hud preset [name]          Apply preset: essential | full | compact | minimal
  agy-hud set <key> <value>      Update a setting (e.g. agy-hud set theme catppuccin)
  agy-hud get [key]              Show current configuration JSON (or a dotted key)
  agy-hud preview [--all]        Preview HUD in terminal (--all previews every preset)
  agy-hud reset                  Reset configuration to defaults
  agy-hud install                Wire AGY-Hud into ~/.gemini/antigravity-cli/settings.json
  agy-hud update                 Git pull latest AGY-Hud and re-verify installation
  agy-hud uninstall              Remove AGY-Hud from Antigravity settings.json
  agy-hud render                 Read agy JSON state from stdin and print HUD
"""


def main(argv: List[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)

    if not args:
        if not sys.stdin.isatty():
            return cmd_render()
        return cmd_interactive_config()

    sub = args[0].lower()
    rest = args[1:]

    if sub in ("-h", "--help", "help"):
        print(HELP_TEXT)
        return 0
    if sub in ("-v", "--version", "version"):
        print(f"agy-hud {__version__}")
        return 0
    if sub == "render":
        return cmd_render()
    if sub in ("config", "configure", "tui"):
        return cmd_interactive_config()
    if sub == "preview":
        return cmd_preview(show_all=("--all" in rest or "-a" in rest))
    if sub == "preset":
        cfg = load_config()
        if not rest:
            return cmd_preview(show_all=True)
        cfg = apply_preset(cfg, rest[0].lower())
        save_config(cfg)
        print(f"\033[32m✓ Applied preset '{rest[0].lower()}'\033[0m")
        return cmd_preview(show_all=False)
    if sub == "set":
        if len(rest) < 2:
            print("Usage: agy-hud set <dotted.key> <value>", file=sys.stderr)
            return 1
        cfg = load_config()
        cfg = set_by_dotted_key(cfg, rest[0], rest[1])
        save_config(cfg)
        print(f"\033[32m✓ Set {rest[0]} = {rest[1]}\033[0m")
        return cmd_preview(show_all=False)
    if sub == "get":
        cfg = load_config()
        if not rest:
            print(json.dumps(cfg, indent=2, ensure_ascii=False))
        else:
            print(json.dumps(_get_nested(cfg, rest[0]), indent=2, ensure_ascii=False))
        return 0
    if sub == "reset":
        save_config(copy.deepcopy(DEFAULT_CONFIG))
        print("\033[32m✓ Reset AGY-Hud configuration to defaults.\033[0m")
        return cmd_preview(show_all=False)
    if sub == "install":
        return cmd_install()
    if sub == "uninstall":
        return cmd_uninstall()
    if sub == "update":
        return cmd_update()

    print(f"Unknown command: {sub}\n", file=sys.stderr)
    print(HELP_TEXT)
    return 1
