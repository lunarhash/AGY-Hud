"""Command-line interface, diagnostics, and interactive TUI configurator for AGY-Hud."""

from __future__ import annotations
import copy
import json
import os
import re
import shutil
import subprocess
import sys
import time
from typing import Any, Dict, List, Optional, Tuple

from . import __version__
from .config import (
    AGY_SETTINGS_PATH,
    BAR_STYLES,
    CACHE_DIR,
    CONFIG_PATH,
    DEFAULT_CONFIG,
    PRESETS,
    SEPARATORS,
    THEMES,
    apply_preset,
    load_agy_settings,
    load_config,
    prune_hud_cache,
    save_config,
    set_by_dotted_key,
)
from .renderer import render_hud
from .updater import (
    _read_cache_dict,
    _write_cache_dict,
    check_for_update_cached,
    clear_update_cache,
    fetch_latest_agy_version,
    is_newer_version,
    locate_agy_binary,
    read_disk_agy_version,
)

SAMPLE_STATE: Dict[str, Any] = {
    "cwd": os.getcwd(),
    "version": "1.5.11",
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


def detect_installed_agy_version() -> Tuple[Optional[str], str]:
    """Locate the local `agy` CLI binary and read its installed version."""
    fallback = os.path.expanduser("~/.local/bin/agy")
    agy_bin = shutil.which("agy") or (fallback if os.path.isfile(fallback) else None)
    if not agy_bin:
        return None, ""
    try:
        proc = subprocess.run([agy_bin, "--version"], capture_output=True, text=True, timeout=4.0)
        out = (proc.stdout or proc.stderr or "").strip()
        m = re.search(r"(\d+\.\d+\.\d+(?:[-+][A-Za-z0-9.]+)?)", out)
        return agy_bin, (m.group(1) if m else out.lstrip("vV"))
    except Exception:
        return agy_bin, ""


def build_preview_state(cols: int) -> Dict[str, Any]:
    sample = copy.deepcopy(SAMPLE_STATE)
    sample["terminal_width"] = cols
    sample["cwd"] = os.getcwd()
    _, live_ver = detect_installed_agy_version()
    if live_ver:
        sample["version"] = live_ver
    sdata = load_agy_settings()
    if isinstance(sdata.get("model"), str) and sdata["model"].strip():
        m_val = sdata["model"].strip()
        sample["model"] = {"id": m_val, "display_name": m_val}
    if isinstance(sdata.get("orchestrator"), dict):
        sample["orchestrator"] = copy.deepcopy(sdata["orchestrator"])
    return sample


def cmd_preview(show_all: bool = False) -> int:
    cols = shutil.get_terminal_size((100, 24)).columns
    sample = build_preview_state(cols)

    cfg = load_config()
    if not show_all:
        print(
            f"\033[90m── AGY-Hud v{__version__} Preview "
            f"(preset={cfg.get('preset')}, theme={cfg.get('theme')}, bar={cfg.get('barStyle')}) ──\033[0m"
        )
        sys.stdout.write(render_hud(sample, cfg))
        print("\033[90m" + "─" * min(cols, 76) + "\033[0m")
        return 0

    for pname in PRESETS:
        pcfg = apply_preset(cfg, pname)
        print(f"\033[1;36m▸ Preset: {pname}\033[0m")
        sys.stdout.write(render_hud(sample, pcfg))
        print()
    return 0


def cmd_themes() -> int:
    cols = shutil.get_terminal_size((100, 24)).columns
    sample = build_preview_state(cols)
    base_cfg = load_config()
    for tname in THEMES:
        tcfg = copy.deepcopy(base_cfg)
        tcfg["theme"] = tname
        print(f"\033[1m▸ Theme: {tname}\033[0m")
        sys.stdout.write(render_hud(sample, tcfg))
        print()
    return 0


def cmd_bars() -> int:
    cols = shutil.get_terminal_size((100, 24)).columns
    sample = build_preview_state(cols)
    base_cfg = load_config()
    for bname in BAR_STYLES:
        bcfg = copy.deepcopy(base_cfg)
        bcfg["barStyle"] = bname
        print(f"\033[1m▸ Bar Style: {bname}\033[0m")
        sys.stdout.write(render_hud(sample, bcfg))
        print()
    return 0


def cmd_doctor() -> int:
    print(f"\033[1;36mAGY-Hud v{__version__} Doctor Diagnostics\033[0m\n")
    ok_mark = "\033[32m✓\033[0m"
    warn_mark = "\033[33m!\033[0m"
    err_mark = "\033[31m✗\033[0m"

    # 1. Python
    py_ver = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
    print(f"  {ok_mark} Python runtime: {py_ver} ({sys.executable})")

    # 1b. Antigravity CLI (agy) version & live manifest check
    agy_bin = locate_agy_binary()
    agy_ver, agy_sz, agy_mt = read_disk_agy_version(agy_bin)
    if agy_bin and agy_ver:
        ucache = _read_cache_dict(CACHE_DIR)
        agy_latest = str(ucache.get("agy_latest") or "").strip().lstrip("vV")
        agy_ts = float(ucache.get("agy_checked_at") or 0.0)
        changed_cache = False
        if ucache.get("agy_disk_version") != agy_ver or ucache.get("agy_disk_mtime_ns") != agy_mt:
            ucache["agy_disk_version"] = agy_ver
            ucache["agy_disk_size"] = agy_sz
            ucache["agy_disk_mtime_ns"] = agy_mt
            changed_cache = True
        if not agy_latest or (time.time() - agy_ts) >= 21600.0:
            fetched = fetch_latest_agy_version(timeout=2.5)
            if fetched:
                agy_latest = fetched
                ucache["agy_checked_at"] = time.time()
                ucache["agy_latest"] = agy_latest
                changed_cache = True
        if changed_cache:
            _write_cache_dict(CACHE_DIR, ucache)
        if agy_latest and is_newer_version(agy_latest, agy_ver):
            print(f"  {warn_mark} Antigravity CLI (agy): v{agy_ver} → v{agy_latest} available (run 'agy update' or 'agy-r -u') [{agy_bin}]")
        elif agy_latest:
            print(f"  {ok_mark} Antigravity CLI (agy): v{agy_ver} (up to date, latest=v{agy_latest}) [{agy_bin}]")
        else:
            print(f"  {ok_mark} Antigravity CLI (agy): v{agy_ver} [{agy_bin}]")
    elif agy_bin:
        print(f"  {warn_mark} Antigravity CLI (agy): found at {agy_bin} (could not read version)")
    else:
        print(f"  {warn_mark} Antigravity CLI (agy): not found on PATH")

    # 2. Config file
    if os.path.isfile(CONFIG_PATH):
        cfg = load_config()
        print(f"  {ok_mark} Config loaded: {CONFIG_PATH} (preset={cfg.get('preset')}, theme={cfg.get('theme')})")
    else:
        cfg = load_config()
        print(f"  {warn_mark} Config file not created yet (using defaults): {CONFIG_PATH}")

    # 3. Antigravity settings.json
    if os.path.isfile(AGY_SETTINGS_PATH):
        try:
            with open(AGY_SETTINGS_PATH, "r", encoding="utf-8") as f:
                sdata = json.load(f)
            sl = sdata.get("statusLine") if isinstance(sdata, dict) else None
            if isinstance(sl, dict) and sl.get("enabled", True) and sl.get("command"):
                print(f"  {ok_mark} settings.json statusLine active: {sl.get('command')}")
            else:
                print(f"  {warn_mark} settings.json has no active statusLine (run 'agy-hud install')")
            if isinstance(sdata, dict) and sdata.get("model"):
                active_m = str(sdata.get("model") or "").strip()
                if "orchestrator" in active_m.lower():
                    orch = sdata.get("orchestrator") if isinstance(sdata.get("orchestrator"), dict) else {}
                    print(
                        f"  {ok_mark} Active AGY model: {active_m} "
                        f"(Planner: {orch.get('planner', 'default')} → Executor: {orch.get('executor', 'Gemini Helium')})"
                    )
                else:
                    print(f"  {ok_mark} Active AGY model: {active_m}")
        except Exception as exc:
            print(f"  {err_mark} settings.json parse error: {exc}")
    else:
        print(f"  {warn_mark} {AGY_SETTINGS_PATH} not found")

    # 4. Unified plugin / skills
    plugin_json = os.path.expanduser("~/.gemini/config/plugins/agy-hud/plugin.json")
    skill_md = os.path.expanduser("~/.gemini/config/skills/agy-hud/SKILL.md")
    if os.path.isfile(plugin_json):
        print(f"  {ok_mark} Unified AGY-Hud plugin installed: {os.path.dirname(plugin_json)}")
    elif os.path.isfile(skill_md):
        print(f"  {ok_mark} Global /agy-hud skill installed: {skill_md}")
    else:
        print(f"  {warn_mark} AGY-Hud plugin/skill missing (run 'agy-hud install')")

    # 5. PATH check
    which_bin = shutil.which("agy-hud")
    if which_bin:
        print(f"  {ok_mark} 'agy-hud' found on PATH: {which_bin}")
    else:
        print(f"  {warn_mark} 'agy-hud' not on current shell PATH (check ~/.local/bin)")
    which_reload = shutil.which("agy-reload")
    if which_reload:
        print(f"  {ok_mark} 'agy-reload' (alias 'agy-r') found on PATH: {which_reload}")
    else:
        print(f"  {warn_mark} 'agy-reload' not on current shell PATH (run 'agy-hud install')")
    which_worker = shutil.which("agy-worker")
    if which_worker:
        print(f"  {ok_mark} 'agy-worker' found on PATH: {which_worker}")
    else:
        print(f"  {warn_mark} 'agy-worker' not on current shell PATH (run 'agy-hud install')")

    # 5b. Worker CLI backends check
    be_status = []
    for be_name, fallback in (
        ("devin", "~/.local/bin/devin"),
        ("codex", "/opt/homebrew/bin/codex"),
        ("claude", "~/.local/bin/claude"),
    ):
        found = shutil.which(be_name) or (os.path.expanduser(fallback) if os.path.isfile(os.path.expanduser(fallback)) else None)
        be_status.append(f"{be_name} {'✓' if found else '✗'}")
    print(f"  {ok_mark} Worker backends: {' · '.join(be_status)}")

    # 6. Render latency benchmark
    t0 = time.perf_counter()
    _ = render_hud(SAMPLE_STATE, cfg)
    cold_ms = (time.perf_counter() - t0) * 1000.0
    t1 = time.perf_counter()
    _ = render_hud(SAMPLE_STATE, cfg)
    warm_ms = (time.perf_counter() - t1) * 1000.0
    print(f"  {ok_mark} Render latency: {cold_ms:.2f}ms (first) / {warm_ms:.2f}ms (cached) [budget: <300ms]")
    cache_entries = 0
    if os.path.isdir(CACHE_DIR):
        try:
            cache_entries = sum(1 for _ in os.scandir(CACHE_DIR))
            for sub in ("agy-session-modes", "agy-workers-stats"):
                sd = os.path.join(CACHE_DIR, sub)
                if os.path.isdir(sd):
                    cache_entries += sum(1 for _ in os.scandir(sd))
        except OSError:
            pass
    print(f"  {ok_mark} Cache directory: {CACHE_DIR} ({cache_entries} entries)")
    newer = check_for_update_cached(CACHE_DIR, __version__, enabled=True, allow_spawn=False)
    if newer:
        print(f"  {warn_mark} Update available: v{__version__} → v{newer} (run 'agy-hud update')")
    else:
        print(f"  {ok_mark} Version: v{__version__} (up to date)")
    return 0


def cmd_clean(days: int = 14) -> int:
    res = prune_hud_cache(CACHE_DIR, retention_days=days)
    total = res["hud_caches"] + res["session_modes"] + res["worker_stats"]
    scope = "all cached entries" if days <= 0 else f"entries older than {days}d"
    print(
        f"\033[32m✓ Cleaned {total} stale cache file(s) ({scope}): "
        f"{res['hud_caches']} tx/git, {res['session_modes']} session-modes, {res['worker_stats']} worker-stats.\033[0m"
    )
    return 0


def cmd_export(dest: str | None = None) -> int:
    cfg = load_config()
    text = json.dumps(cfg, indent=2, ensure_ascii=False) + "\n"
    if not dest:
        sys.stdout.write(text)
        return 0
    with open(dest, "w", encoding="utf-8") as f:
        f.write(text)
    print(f"\033[32m✓ Exported AGY-Hud config to {dest}\033[0m")
    return 0


def cmd_import(src: str) -> int:
    if os.path.isfile(src):
        with open(src, "r", encoding="utf-8") as f:
            imported = json.load(f)
    else:
        imported = json.loads(src)
    if not isinstance(imported, dict):
        print("✗ Imported configuration must be a JSON object.", file=sys.stderr)
        return 1
    save_config(imported)
    print(f"\033[32m✓ Imported configuration into {CONFIG_PATH}\033[0m")
    return cmd_preview(show_all=False)


def cmd_install() -> int:
    bin_path = get_bin_script_path()
    os.chmod(bin_path, 0o755)
    render_cmd = f'"{bin_path}" render' if " " in bin_path else f"{bin_path} render"

    if not os.path.isfile(CONFIG_PATH):
        save_config(copy.deepcopy(DEFAULT_CONFIG))

    # On fresh install, seed ~/.gemini/config/agy-worker.json with opt-in disabled defaults
    worker_cfg_path = os.path.expanduser("~/.gemini/config/agy-worker.json")
    if not os.path.isfile(worker_cfg_path):
        try:
            from agy_worker.config import DEFAULT_USER_CONFIG

            os.makedirs(os.path.dirname(worker_cfg_path), exist_ok=True)
            with open(worker_cfg_path, "w", encoding="utf-8") as wf:
                json.dump(DEFAULT_USER_CONFIG, wf, indent=2, ensure_ascii=False)
                wf.write("\n")
        except Exception:
            pass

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

    repo_root = get_repo_root()
    plugins_dir = os.path.expanduser("~/.gemini/config/plugins")
    os.makedirs(plugins_dir, exist_ok=True)
    plugin_link = os.path.join(plugins_dir, "agy-hud")
    if os.path.abspath(repo_root) != os.path.abspath(plugin_link):
        if os.path.islink(plugin_link):
            os.unlink(plugin_link)
        elif os.path.isdir(plugin_link):
            shutil.rmtree(plugin_link)
        elif os.path.exists(plugin_link):
            os.unlink(plugin_link)
        os.symlink(repo_root, plugin_link)

    # Remove legacy standalone skill copy & standalone agy-worker plugin (now bundled in agy-hud)
    for legacy_path in (
        os.path.expanduser("~/.gemini/config/skills/agy-hud"),
        os.path.join(plugins_dir, "agy-worker"),
    ):
        if os.path.islink(legacy_path):
            os.unlink(legacy_path)
        elif os.path.isdir(legacy_path):
            shutil.rmtree(legacy_path)

    # Enable unified agy-hud plugin in ~/.gemini/config/config.json
    agy_cfg_path = os.path.expanduser("~/.gemini/config/config.json")
    if os.path.isfile(agy_cfg_path):
        try:
            with open(agy_cfg_path, "r", encoding="utf-8") as f:
                agy_cfg = json.load(f)
            if isinstance(agy_cfg, dict):
                pl = agy_cfg.setdefault("plugins", {})
                if isinstance(pl, dict):
                    pl.pop("agy-worker", None)
                    pl["agy-hud"] = {"enabled": True}
                    with open(agy_cfg_path, "w", encoding="utf-8") as f:
                        json.dump(agy_cfg, f, indent=2, ensure_ascii=False)
                        f.write("\n")
        except Exception:
            pass

    local_bin_dir = os.path.expanduser("~/.local/bin")
    os.makedirs(local_bin_dir, exist_ok=True)
    symlink_target = os.path.join(local_bin_dir, "agy-hud")
    worker_bin_src = os.path.join(repo_root, "bin", "agy-worker")
    reload_bin_src = os.path.join(repo_root, "bin", "agy-reload")
    if os.path.isfile(worker_bin_src):
        os.chmod(worker_bin_src, 0o755)
    if os.path.isfile(reload_bin_src):
        os.chmod(reload_bin_src, 0o755)
    for link_name, src_path in (
        ("agy-hud", bin_path),
        ("agy-reload", reload_bin_src),
        ("agy-r", reload_bin_src),
        ("agy-worker", worker_bin_src),
        ("devin-worker", worker_bin_src),
    ):
        if not os.path.isfile(src_path):
            continue
        dst = os.path.join(local_bin_dir, link_name)
        try:
            if os.name == "nt":
                cmd_shim = os.path.join(local_bin_dir, f"{link_name}.cmd")
                with open(cmd_shim, "w", encoding="utf-8") as cf:
                    cf.write(f'@echo off\r\npython "{src_path}" %*\r\n')
            elif os.path.abspath(src_path) != os.path.abspath(dst):
                if os.path.islink(dst) or os.path.exists(dst):
                    os.unlink(dst)
                os.symlink(src_path, dst)
        except Exception:
            pass

    print(f"\033[32m✓ AGY-Hud v{__version__} (HUD + Reload + Opt-In Worker) installed successfully!\033[0m")
    print(f"  • StatusLine wired in: {AGY_SETTINGS_PATH}")
    print(f"  • Unified plugin:      {plugin_link}")
    print(f"  • HUD Config file:     {CONFIG_PATH}")
    print(f"  • CLI executables:     {symlink_target}, agy-reload (alias: agy-r), agy-worker (alias: devin-worker)")
    print()
    cmd_preview(show_all=False)
    print("\nTip: Run \033[36magy-hud config\033[0m for HUD settings, or \033[36magy-worker config show\033[0m for worker settings.")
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

    for rm_path in (
        os.path.expanduser("~/.gemini/config/plugins/agy-hud"),
        os.path.expanduser("~/.gemini/config/skills/agy-hud"),
        os.path.expanduser("~/.local/bin/agy-hud"),
        os.path.expanduser("~/.local/bin/agy-reload"),
        os.path.expanduser("~/.local/bin/agy-r"),
        os.path.expanduser("~/.local/bin/agy-worker"),
        os.path.expanduser("~/.local/bin/devin-worker"),
    ):
        if os.path.islink(rm_path) or os.path.isfile(rm_path):
            os.unlink(rm_path)
        elif os.path.isdir(rm_path):
            shutil.rmtree(rm_path)

    agy_cfg_path = os.path.expanduser("~/.gemini/config/config.json")
    if os.path.isfile(agy_cfg_path):
        try:
            with open(agy_cfg_path, "r", encoding="utf-8") as f:
                agy_cfg = json.load(f)
            if isinstance(agy_cfg, dict) and isinstance(agy_cfg.get("plugins"), dict):
                if "agy-hud" in agy_cfg["plugins"]:
                    del agy_cfg["plugins"]["agy-hud"]
                    with open(agy_cfg_path, "w", encoding="utf-8") as f:
                        json.dump(agy_cfg, f, indent=2, ensure_ascii=False)
                        f.write("\n")
        except Exception:
            pass

    print("\033[32m✓ AGY-Hud & AGY-Worker removed cleanly.\033[0m")
    return 0


def cmd_update() -> int:
    repo_root = get_repo_root()
    repo_url = os.environ.get("AGY_HUD_REPO", "https://github.com/lunarhash/AGY-Hud.git")
    if os.path.isdir(os.path.join(repo_root, ".git")):
        proc = subprocess.run(["git", "-C", repo_root, "pull", "--ff-only"])
        if proc.returncode != 0:
            return proc.returncode
    else:
        if not shutil.which("git"):
            print("⚠ git is required to update from GitHub.", file=sys.stderr)
            return 1
        print(f"↻ Migrating {repo_root} to git tracking ({repo_url})...")
        init_cmd = (
            f'git -C "{repo_root}" init -b main && '
            f'git -C "{repo_root}" remote add origin "{repo_url}" && '
            f'git -C "{repo_root}" fetch origin --tags && '
            f'git -C "{repo_root}" reset --hard origin/main && '
            f'git -C "{repo_root}" branch --set-upstream-to=origin/main main'
        )
        proc = subprocess.run(["/bin/bash", "-c", init_cmd])
        if proc.returncode != 0:
            return proc.returncode

    clear_update_cache(CACHE_DIR)
    print("\033[32m✓ AGY-Hud updated from GitHub!\033[0m")
    return cmd_install()


# --- Interactive TUI Configurator ---

MENU_ITEMS: List[Tuple[str, str, List[Any]]] = [
    ("Preset 预设模板", "preset", list(PRESETS.keys())),
    ("Language 界面语言", "language", ["en", "zh", "zh-tw", "ja", "ko", "es", "ru"]),
    ("Theme 配色主题", "theme", list(THEMES.keys())),
    ("Bar Style 进度条样式", "barStyle", BAR_STYLES),
    ("Separator 分隔符样式", "separatorStyle", list(SEPARATORS.keys())),
    ("Layout 布局模式", "lineLayout", ["auto", "expanded", "compact"]),
    ("Orchestrator Style 双模型样式", "display.orchestratorStyle", ["both", "active", "mini"]),
    ("Quota Mode 额度显示方式", "quota.mode", ["remaining", "used"]),
    ("Quota Windows 额度周期", "quota.windows", ["both", "5h", "7d", "all"]),
    ("Quota Reset Timer 刷新倒计时", "quota.showReset", [True, False]),
    ("Pace Warning 超速消耗预警(⚡)", "quota.showPaceWarning", [True, False]),
    ("In-Bar Pace Tick 进度条目标刻度", "quota.showPaceMarker", [True, False]),
    ("Context Value 上下文数值", "display.contextValue", ["auto", "percent", "both", "tokens", "remaining"]),
    ("Compact Hint 满载压缩提示(/compact)", "display.showCompactHint", [True, False]),
    ("Show Worker Status 显示Worker任务行", "display.showDevin", [True, False]),
    ("Show Worker Savings 显示介入比例与省Token", "display.showSavings", [True, False]),
    ("Worker Scope 会话隔离范围", "display.workerScope", ["session", "workspace", "all"]),
    ("Check Updates GitHub新版提醒", "display.checkUpdates", [True, False]),
    ("Auto Update 自动静默更新", "display.autoUpdate", [True, False]),
    ("Show AGY Version 显示agy版本号", "display.showVersion", [True, False]),
    ("Check AGY Updates 检测agy新版提醒", "display.checkAgyUpdates", [True, False]),
    ("Auto Update AGY 自动静默升级agy", "display.autoUpdateAgy", [True, False]),
    ("Show Tools 工具调用统计", "display.showTools", ["working", True, False]),
    ("Show Tool Targets 显示操作目标文件", "display.showToolTargets", [True, False]),
    ("Show Subagents 子智能体状态", "display.showAgents", [True, False]),
    ("Show Git Status 显示Git分支", "gitStatus.enabled", [True, False]),
    ("Git File Stats 显示Git文件增改", "gitStatus.showFileStats", [True, False]),
    ("Show Turn Count 显示对话轮数", "display.showTurns", [True, False]),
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
            cols, rows = shutil.get_terminal_size((100, 30))
            sample = build_preview_state(cols)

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

            # Scrollable viewport when terminal height is small
            max_visible = max(8, rows - 11)
            start_idx = max(0, min(cursor - max_visible // 2, len(MENU_ITEMS) - max_visible))
            end_idx = min(len(MENU_ITEMS), start_idx + max_visible)

            for i in range(start_idx, end_idx):
                title, dotted, _ = MENU_ITEMS[i]
                val = _get_nested(cfg, dotted)
                pointer = "\033[1;36m❯\033[0m" if i == cursor else " "
                title_col = "\033[1;37m" if i == cursor else "\033[37m"
                if val is True:
                    v_disp = "\033[32mon\033[0m"
                elif val is False:
                    v_disp = "\033[90moff\033[0m"
                else:
                    v_disp = f"\033[36m{val}\033[0m"
                sys.stdout.write(f" {pointer} {title_col}{title:<36}\033[0m ◀ {v_disp} ▶\n")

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
  agy-hud themes                 Preview all 8 color themes in your terminal
  agy-hud bars                   Preview all 6 progress bar styles (smooth, braille, etc.)
  agy-hud set <key> <value>      Update a setting (e.g. agy-hud set theme dracula)
  agy-hud get [key]              Show current configuration JSON (or a dotted key)
  agy-hud export [file]          Export config JSON for syncing across computers
  agy-hud import <file|json>     Import a saved config file or JSON string
  agy-hud preview [--all]        Preview HUD in terminal (--all previews every preset)
  agy-hud doctor                 Run environment diagnostics & render speed benchmark
  agy-hud clean [--days N|--all] Prune expired transcript/git/session cache files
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
    if sub == "themes":
        return cmd_themes()
    if sub == "bars":
        return cmd_bars()
    if sub == "doctor":
        return cmd_doctor()
    if sub == "clean":
        days = 14
        if "--all" in rest:
            days = 0
        else:
            for idx, tok in enumerate(rest):
                if tok == "--days" and idx + 1 < len(rest) and rest[idx + 1].isdigit():
                    days = int(rest[idx + 1])
                elif tok.startswith("--days=") and tok.split("=", 1)[1].isdigit():
                    days = int(tok.split("=", 1)[1])
        return cmd_clean(days=days)
    if sub == "export":
        return cmd_export(rest[0] if rest else None)
    if sub == "import":
        if not rest:
            print("Usage: agy-hud import <file-or-json>", file=sys.stderr)
            return 1
        return cmd_import(rest[0])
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
