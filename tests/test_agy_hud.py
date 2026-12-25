"""Unit tests for AGY-Hud core renderer, transcript parser, and config system."""

from __future__ import annotations
import copy
import json
import os
import tempfile
import unittest

from agy_hud import __version__
from agy_hud.config import BAR_STYLES, DEFAULT_CONFIG, PRESETS, THEMES, apply_preset, set_by_dotted_key
from agy_hud.renderer import ANSI_RE, display_width, render_hud
from agy_hud.transcript import parse_transcript


def strip_ansi(s: str) -> str:
    return ANSI_RE.sub("", s)


class TestAGYHud(unittest.TestCase):
    def setUp(self) -> None:
        self._orig_conv_env = os.environ.pop("ANTIGRAVITY_CONVERSATION_ID", None)
        self.sample_state = {
            "cwd": "/Users/demo/Projects/app",
            "model": {"display_name": "Gemini 4 Carbon (High)", "effort": "high"},
            "context_window": {"context_window_size": 1048576, "used_percentage": 14.2},
            "quota": {
                "gemini-5h": {"remaining_fraction": 0.942, "reset_in_seconds": 8154},
                "gemini-weekly": {"remaining_fraction": 0.885, "reset_in_seconds": 512400},
                "3p-5h": {"remaining_fraction": 0.75, "reset_in_seconds": 9000},
                "3p-weekly": {"remaining_fraction": 0.91, "reset_in_seconds": 400000},
            },
            "agent_state": "working",
            "cycle_mode": "auto",
            "plan_tier": "Google AI Ultra",
            "task_count": 2,
            "terminal_width": 96,
        }

    def tearDown(self) -> None:
        if self._orig_conv_env is None:
            os.environ.pop("ANTIGRAVITY_CONVERSATION_ID", None)
        else:
            os.environ["ANTIGRAVITY_CONVERSATION_ID"] = self._orig_conv_env

    def test_version(self) -> None:
        self.assertEqual(__version__, "1.9.3")

    def test_gemini_vs_3p_quota_routing(self) -> None:
        cfg = copy.deepcopy(DEFAULT_CONFIG)
        out_gem = strip_ansi(render_hud(self.sample_state, cfg))
        self.assertIn("94.2%", out_gem)
        self.assertIn("88.5%", out_gem)
        self.assertNotIn("3p 5h", out_gem)

        claude_state = copy.deepcopy(self.sample_state)
        claude_state["model"] = {"display_name": "Claude Sonnet 4.6", "effort": "high"}
        out_3p = strip_ansi(render_hud(claude_state, cfg))
        self.assertIn("3p 5h", out_3p)
        self.assertIn("75%", out_3p)
        self.assertIn("3p 7d", out_3p)

    def test_omitempty_exhausted_zero_quota(self) -> None:
        state = copy.deepcopy(self.sample_state)
        state["quota"] = {"gemini-5h": {"reset_in_seconds": 3600}}
        out = strip_ansi(render_hud(state, DEFAULT_CONFIG))
        self.assertIn("0.0%", out)

    def test_compact_hint_above_85_percent(self) -> None:
        state = copy.deepcopy(self.sample_state)
        state["context_window"]["used_percentage"] = 88.0
        out = strip_ansi(render_hud(state, DEFAULT_CONFIG))
        self.assertIn("(/compact)", out)

    def test_all_presets_themes_bars_languages(self) -> None:
        for preset in PRESETS:
            cfg = apply_preset(DEFAULT_CONFIG, preset)
            for theme in THEMES:
                cfg["theme"] = theme
                out = render_hud(self.sample_state, cfg)
                self.assertTrue(out.endswith("\n"))

        for style in BAR_STYLES:
            cfg = copy.deepcopy(DEFAULT_CONFIG)
            cfg["barStyle"] = style
            out = render_hud(self.sample_state, cfg)
            self.assertTrue(len(out) > 10)

        for lang in ("en", "zh", "zh-tw", "ja", "ko", "es", "ru"):
            cfg = copy.deepcopy(DEFAULT_CONFIG)
            cfg["language"] = lang
            out = render_hud(self.sample_state, cfg)
            for line in out.splitlines():
                self.assertGreater(display_width(line), 0)

    def test_transcript_parsing_and_targets(self) -> None:
        with tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False, encoding="utf-8") as tf:
            tpath = tf.name
            tf.write(json.dumps({"step_index": 0, "type": "USER_INPUT", "created_at": "2026-11-18T08:00:00Z"}) + "\n")
            tf.write(
                json.dumps(
                    {
                        "step_index": 1,
                        "type": "PLANNER_RESPONSE",
                        "input_tokens": 2000,
                        "cache_read_tokens": 8000,
                        "tool_calls": [
                            {"name": "read_file", "args": {"Path": '"/tmp/foo.py"'}},
                            {"name": "edit_file", "args": {"Path": '"/tmp/renderer.py"'}},
                        ],
                    }
                )
                + "\n"
            )
            # Only 1 GENERIC result -> 2nd tool (edit_file renderer.py) is still running!
            tf.write(json.dumps({"step_index": 2, "type": "GENERIC"}) + "\n")

        try:
            tx = parse_transcript(tpath)
            self.assertEqual(tx["turn_count"], 1)
            self.assertAlmostEqual(tx["cache_hit_pct"], 80.0)
            self.assertEqual(tx["tool_counts"], [("read_file", 1)])
            self.assertEqual(tx["running_tools"], [("edit_file", "renderer.py")])

            state = copy.deepcopy(self.sample_state)
            state["transcript_path"] = tpath
            cfg = apply_preset(DEFAULT_CONFIG, "full")
            rendered = strip_ansi(render_hud(state, cfg))
            self.assertIn("▸ Edit renderer.py", rendered)
            self.assertIn("✓ Read", rendered)
        finally:
            os.unlink(tpath)

    def test_dotted_key_setter(self) -> None:
        cfg = copy.deepcopy(DEFAULT_CONFIG)
        cfg = set_by_dotted_key(cfg, "quota.mode", "used")
        self.assertEqual(cfg["quota"]["mode"], "used")

    def test_worker_hud_line_and_session_isolation(self) -> None:
        import time
        from agy_hud.devin_info import extract_conversation_id, format_devin_line, get_devin_workers

        pal = THEMES["default"]
        workers = [
            {
                "id": "t1",
                "backend": "devin",
                "model": "swe-2-1-max",
                "task": "批量重构 API 层",
                "status": "running",
                "elapsed": 42.0,
                "changed_files": 0,
                "exit_code": None,
                "watch_url": "http://127.0.0.1:54321",
            }
        ]
        line = format_devin_line(workers, pal, term_width=100)
        plain = strip_ansi(line)
        self.assertIn("Devin [swe-2-1-max]", plain)
        self.assertIn("批量重构 API 层", plain)
        self.assertIn("http://127.0.0.1:54321", plain)
        self.assertEqual(display_width(line), display_width(plain))

        # Verify conversation_id extraction from transcript_path
        conv_a = "11111111-2222-3333-4444-555555555555"
        conv_b = "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"
        self.assertEqual(
            extract_conversation_id({"transcript_path": f"/Users/demo/.gemini/antigravity-cli/brain/{conv_a}/.system_generated/logs/transcript.jsonl"}),
            conv_a,
        )

        # Verify session isolation: conv_a worker must NOT appear in conv_b HUD
        with tempfile.TemporaryDirectory() as tmp_cache:
            wdir = os.path.join(tmp_cache, "agy-workers")
            os.makedirs(wdir, exist_ok=True)
            with open(os.path.join(wdir, "job1.json"), "w", encoding="utf-8") as fh:
                json.dump(
                    {
                        "id": "job1",
                        "pid": os.getpid(),
                        "conversation_id": conv_a,
                        "backend": "devin",
                        "model": "swe-2-1-max",
                        "task": "会话A任务",
                        "cwd": "/tmp/proj-a",
                        "status": "running",
                        "started_at": time.time() - 5,
                        "watch_url": "http://127.0.0.1:55555",
                    },
                    fh,
                )
            self.assertEqual(len(get_devin_workers(tmp_cache, conversation_id=conv_a, scope="session")), 1)
            self.assertEqual(len(get_devin_workers(tmp_cache, conversation_id=conv_b, scope="session")), 0)
            self.assertEqual(len(get_devin_workers(tmp_cache, conversation_id=conv_b, scope="all")), 1)

    def test_token_savings_badge_and_session_modes(self) -> None:
        import agy_hud.renderer as renderer_mod
        from agy_hud.devin_info import format_devin_line

        conv_id = "22222222-3333-4444-5555-666666666666"
        with tempfile.TemporaryDirectory() as tmp_cache:
            sdir = os.path.join(tmp_cache, "agy-workers-stats")
            mdir = os.path.join(tmp_cache, "agy-session-modes")
            os.makedirs(sdir, exist_ok=True)
            os.makedirs(mdir, exist_ok=True)
            with open(os.path.join(sdir, f"{conv_id}.json"), "w", encoding="utf-8") as fh:
                json.dump({"conversation_id": conv_id, "jobs": 2, "saved_tokens": 100000, "saved_turns": 5}, fh)

            orig_cache = renderer_mod.CACHE_DIR
            renderer_mod.CACHE_DIR = tmp_cache
            try:
                state = copy.deepcopy(self.sample_state)
                state["conversation_id"] = conv_id
                # 100k main tokens + 100k saved tokens -> 50% worker intervention ratio
                state["context_window"] = {"total_input_tokens": 90000, "total_output_tokens": 10000, "context_window_size": 1048576, "used_percentage": 10.0}

                cfg_en = copy.deepcopy(DEFAULT_CONFIG)
                cfg_en["language"] = "en"
                cfg_en["display"]["showDevin"] = True
                cfg_en["display"]["showSavings"] = True
                cfg_en["display"]["checkUpdates"] = False
                out_en = strip_ansi(render_hud(state, cfg_en))
                self.assertIn("⚡ W:50% (-100k)", out_en)

                cfg_zh = copy.deepcopy(DEFAULT_CONFIG)
                cfg_zh["language"] = "zh"
                cfg_zh["display"]["showDevin"] = True
                cfg_zh["display"]["showSavings"] = True
                cfg_zh["display"]["checkUpdates"] = False
                out_zh = strip_ansi(render_hud(state, cfg_zh))
                self.assertIn("⚡ W:50% (省100k)", out_zh)

                # Solo session mode badge
                with open(os.path.join(mdir, f"{conv_id}.json"), "w", encoding="utf-8") as fh:
                    json.dump({"mode": "solo", "backend": "", "model": ""}, fh)
                self.assertIn("🔒 Solo", strip_ansi(render_hud(state, cfg_en)))
                self.assertIn("🔒 全权", strip_ansi(render_hud(state, cfg_zh)))

                # Heavy session mode badge
                with open(os.path.join(mdir, f"{conv_id}.json"), "w", encoding="utf-8") as fh:
                    json.dump({"mode": "heavy", "backend": "", "model": ""}, fh)
                self.assertIn("🔥 W:heavy", strip_ansi(render_hud(state, cfg_en)))

                # Pinned backend mode badge
                with open(os.path.join(mdir, f"{conv_id}.json"), "w", encoding="utf-8") as fh:
                    json.dump({"mode": "auto", "backend": "codex", "model": ""}, fh)
                self.assertIn("📌 W:codex", strip_ansi(render_hud(state, cfg_en)))

                # Idle session with 0 worker tokens shows subtle ready badge ⚙ W:0%
                idle_state = copy.deepcopy(self.sample_state)
                idle_state["conversation_id"] = "idle-conv-0000-0000"
                self.assertIn("⚙ W:0%", strip_ansi(render_hud(idle_state, cfg_en)))
            finally:
                renderer_mod.CACHE_DIR = orig_cache

        # Live step + stall warning rendering
        pal = THEMES["default"]
        stalled_worker = [
            {
                "id": "w1",
                "backend": "devin",
                "model": "swe-2-1-max",
                "task": "写番茄钟页面",
                "status": "running",
                "elapsed": 125.0,
                "idle_seconds": 75,
                "current_action": "Edit index.html",
                "changed_files": 0,
                "tokens_saved": 0,
                "exit_code": None,
                "watch_url": "http://127.0.0.1:54321",
            }
        ]
        plain_en = strip_ansi(format_devin_line(stalled_worker, pal, term_width=120, lang="en"))
        self.assertIn("· Edit index.html", plain_en)
        self.assertIn("⚠ idle 1m15s", plain_en)
        plain_zh = strip_ansi(format_devin_line(stalled_worker, pal, term_width=120, lang="zh"))
        self.assertIn("⚠ 停滞 1m15s", plain_zh)

        # Narrow terminal must NEVER clip the clickable http://127.0.0.1:<port> URL
        narrow_line = format_devin_line(stalled_worker, pal, term_width=86, lang="en")
        narrow_plain = strip_ansi(narrow_line)
        self.assertIn("http://127.0.0.1:54321", narrow_plain)
        self.assertLessEqual(display_width(narrow_line), 92)

    def test_live_running_tokens_and_cwd_fallback_savings(self) -> None:
        import time
        import agy_hud.renderer as renderer_mod

        with tempfile.TemporaryDirectory() as tmp_cache:
            wdir = os.path.join(tmp_cache, "agy-workers")
            os.makedirs(wdir, exist_ok=True)
            with open(os.path.join(wdir, "live1.json"), "w", encoding="utf-8") as fh:
                json.dump(
                    {
                        "id": "live1",
                        "pid": os.getpid(),
                        "backend": "devin",
                        "model": "swe-2-1-max",
                        "task": "大重构",
                        "cwd": "/tmp/demo-repo",
                        "status": "running",
                        "started_at": time.time() - 30,
                        "live_tokens": 300000,
                        "watch_url": "http://127.0.0.1:61234",
                    },
                    fh,
                )
            orig_cache = renderer_mod.CACHE_DIR
            renderer_mod.CACHE_DIR = tmp_cache
            try:
                state = copy.deepcopy(self.sample_state)
                state["cwd"] = "/tmp/demo-repo"
                state["context_window"] = {"total_input_tokens": 90000, "total_output_tokens": 10000, "context_window_size": 1048576, "used_percentage": 10.0}
                cfg = copy.deepcopy(DEFAULT_CONFIG)
                cfg["display"]["showDevin"] = True
                cfg["display"]["showSavings"] = True
                cfg["display"]["checkUpdates"] = False
                out = strip_ansi(render_hud(state, cfg))
                # 300k live saved / (100k main + 300k saved) = 75%
                self.assertIn("⚡ W:75% (-300k)", out)
            finally:
                renderer_mod.CACHE_DIR = orig_cache

    def test_github_update_checker_cached(self) -> None:
        import time
        from agy_hud.updater import check_for_update_cached, is_newer_version

        self.assertTrue(is_newer_version("1.5.0", "1.4.0"))
        self.assertFalse(is_newer_version("1.4.0", "1.4.0"))
        self.assertFalse(is_newer_version("1.3.9", "1.4.0"))

        with tempfile.TemporaryDirectory() as tmp_cache:
            with open(os.path.join(tmp_cache, "update-check.json"), "w", encoding="utf-8") as fh:
                json.dump({"checked_at": time.time(), "latest": "1.5.2"}, fh)
            self.assertEqual(check_for_update_cached(tmp_cache, "1.4.0", enabled=True, allow_spawn=False), "1.5.2")
            self.assertIsNone(check_for_update_cached(tmp_cache, "1.5.2", enabled=True, allow_spawn=False))

    def test_line1_narrow_pane_preserves_savings_badge(self) -> None:
        from agy_hud import renderer

        cfg = copy.deepcopy(DEFAULT_CONFIG)
        cfg["display"]["showDevin"] = True
        cfg["display"]["showSavings"] = True
        cfg["display"]["checkUpdates"] = False
        conv_uuid = "11111111-2222-3333-4444-555555555555"
        with tempfile.TemporaryDirectory() as tmp:
            stats_dir = os.path.join(tmp, "agy-workers-stats")
            os.makedirs(stats_dir, exist_ok=True)
            with open(os.path.join(stats_dir, f"{conv_uuid}.json"), "w", encoding="utf-8") as fh:
                json.dump(
                    {
                        "conversation_id": conv_uuid,
                        "jobs": 3,
                        "saved_tokens": 9_420_000,
                        "saved_turns": 68,
                    },
                    fh,
                )
            data = copy.deepcopy(self.sample_state)
            data["agent_state"] = "idle"
            data["task_count"] = 0
            data["terminal_width"] = 76
            data["plan_tier"] = "Google AI Ultra"
            data["transcript_path"] = f"/tmp/brain/{conv_uuid}/.system_generated/logs/transcript.jsonl"
            data["workspace"] = {"current_dir": "/Users/zakzak/Documents/MSelf/laki-workspace"}
            old_cache = renderer.CACHE_DIR
            renderer.CACHE_DIR = tmp
            try:
                out = strip_ansi(render_hud(data, cfg))
            finally:
                renderer.CACHE_DIR = old_cache
            line1 = out.splitlines()[0]
            self.assertIn("(-9.4M)", line1)
            self.assertLessEqual(display_width(line1), 76)

    def test_resolve_transcript_from_conversation_id(self) -> None:
        from agy_hud.transcript import resolve_transcript_path

        with tempfile.TemporaryDirectory() as tmp:
            tx = os.path.join(tmp, ".system_generated", "logs", "transcript.jsonl")
            os.makedirs(os.path.dirname(tx), exist_ok=True)
            with open(tx, "w", encoding="utf-8") as fh:
                fh.write('{"type":"USER_INPUT","created_at":"2026-11-27T10:00:00Z"}\n')
            # Directory transcript_path resolves to nested transcript.jsonl
            self.assertEqual(resolve_transcript_path({"transcript_path": tmp}), tx)
            # camelCase transcriptPath works
            self.assertEqual(resolve_transcript_path({"transcriptPath": tx}), tx)

    def test_orchestrator_dual_model_and_phase_switching(self) -> None:
        import agy_hud.config as config_mod
        import agy_hud.renderer as renderer_mod

        with tempfile.TemporaryDirectory() as tmp:
            settings_path = os.path.join(tmp, "settings.json")
            with open(settings_path, "w", encoding="utf-8") as fh:
                json.dump(
                    {
                        "model": "Orchestrator (Neon)",
                        "orchestrator": {
                            "planner": "Gemini Carbon (High)",
                            "executor": "Gemini Neon (High)",
                        },
                    },
                    fh,
                )
            tx_path = os.path.join(tmp, "transcript.jsonl")
            with open(tx_path, "w", encoding="utf-8") as fh:
                fh.write(json.dumps({"step_index": 0, "type": "USER_INPUT", "created_at": "2026-12-25T07:00:00Z"}) + "\n")
                fh.write(json.dumps({"step_index": 1, "type": "PLANNER_RESPONSE", "model": "gemini-4-carbon-high"}) + "\n")

            old_settings = config_mod.AGY_SETTINGS_PATH
            old_env = os.environ.get("AGY_SETTINGS_PATH")
            old_cache = renderer_mod.CACHE_DIR
            config_mod.AGY_SETTINGS_PATH = settings_path
            os.environ["AGY_SETTINGS_PATH"] = settings_path
            renderer_mod.CACHE_DIR = tmp
            try:
                cfg = copy.deepcopy(DEFAULT_CONFIG)
                cfg["display"]["checkUpdates"] = False

                state = copy.deepcopy(self.sample_state)
                state["model"] = {"id": "orchestrator-neon", "display_name": "Orchestrator (Neon)"}
                state["transcript_path"] = tx_path
                out_plan = strip_ansi(render_hud(state, cfg))
                self.assertIn("[Orch · ▸Carbon·high → Neon·high]", out_plan)

                # Switch to executor via exit_plan_mode tool call
                with open(tx_path, "a", encoding="utf-8") as fh:
                    fh.write(
                        json.dumps(
                            {
                                "step_index": 2,
                                "type": "PLANNER_RESPONSE",
                                "model": "gemini-4-carbon-high",
                                "tool_calls": [{"name": "exit_plan_mode", "args": {"plan": "do it"}}],
                            }
                        )
                        + "\n"
                    )
                out_exec_handoff = strip_ansi(render_hud(state, cfg))
                self.assertIn("[Orch · Carbon·high → ▸Neon·high]", out_exec_handoff)

                # Subsequent executor turn on gemini-4-neon-high keeps executor highlighted
                with open(tx_path, "a", encoding="utf-8") as fh:
                    fh.write(json.dumps({"step_index": 3, "type": "PLANNER_RESPONSE", "model": "gemini-4-neon-high"}) + "\n")
                out_exec = strip_ansi(render_hud(state, cfg))
                self.assertIn("[Orch · Carbon·high → ▸Neon·high]", out_exec)

                # Mixed effort levels: Carbon (High) -> Neon (Medium)
                mixed_state = copy.deepcopy(state)
                mixed_state["orchestrator"] = {
                    "planner": "Gemini Carbon (High)",
                    "executor": "Gemini Neon (Medium)",
                }
                mixed_state["transcript_path"] = ""
                out_mixed = strip_ansi(render_hud(mixed_state, cfg))
                self.assertIn("[Orch · ▸Carbon·high → Neon·medium]", out_mixed)

                # Narrow pane protection shrinks to [Orch ▸C(H)→N(H)] without clipping savings badge
                conv_uuid = "33333333-4444-5555-6666-777777777777"
                stats_dir = os.path.join(tmp, "agy-workers-stats")
                os.makedirs(stats_dir, exist_ok=True)
                with open(os.path.join(stats_dir, f"{conv_uuid}.json"), "w", encoding="utf-8") as fh:
                    json.dump({"conversation_id": conv_uuid, "jobs": 2, "saved_tokens": 2_400_000, "saved_turns": 15}, fh)
                narrow_state = copy.deepcopy(self.sample_state)
                narrow_state["model"] = {"id": "orchestrator-neon", "display_name": "Orchestrator (Neon)"}
                narrow_state["agent_state"] = "idle"
                narrow_state["task_count"] = 0
                narrow_state["terminal_width"] = 72
                narrow_state["conversation_id"] = conv_uuid
                narrow_state["workspace"] = {"current_dir": "/Users/zakzak/Documents/MSelf/very-long-workspace-name"}
                narrow_cfg = copy.deepcopy(cfg)
                narrow_cfg["display"]["showDevin"] = True
                narrow_cfg["display"]["showSavings"] = True
                narrow_line1 = strip_ansi(render_hud(narrow_state, narrow_cfg)).splitlines()[0]
                self.assertIn("[Orch ▸C(H)→N(H)]", narrow_line1)
                self.assertIn("(-2.4M)", narrow_line1)
                self.assertLessEqual(display_width(narrow_line1), 72)
            finally:
                config_mod.AGY_SETTINGS_PATH = old_settings
                if old_env is None:
                    os.environ.pop("AGY_SETTINGS_PATH", None)
                else:
                    os.environ["AGY_SETTINGS_PATH"] = old_env
                renderer_mod.CACHE_DIR = old_cache

    def test_orchestrator_quota_routing_fix(self) -> None:
        cfg = copy.deepcopy(DEFAULT_CONFIG)
        cfg["display"]["checkUpdates"] = False

        # Orchestrator (Neon) with Gemini Carbon + Gemini Neon must select Gemini quota, NOT 3p
        state = copy.deepcopy(self.sample_state)
        state["model"] = {"id": "orchestrator-neon", "display_name": "Orchestrator (Neon)"}
        state["orchestrator"] = {
            "planner": "Gemini Carbon (High)",
            "executor": "Gemini Neon (High)",
        }
        out_gem = strip_ansi(render_hud(state, cfg))
        self.assertIn("94.2%", out_gem)
        self.assertIn("88.5%", out_gem)
        self.assertNotIn("3p 5h", out_gem)

        # Mixed provider Orchestrator: Claude Opus Planner -> 3p quota; Gemini Helium Executor -> Gemini quota
        with tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False, encoding="utf-8") as tf:
            tpath = tf.name
            tf.write(json.dumps({"step_index": 0, "type": "USER_INPUT"}) + "\n")
            tf.write(json.dumps({"step_index": 1, "type": "PLANNER_RESPONSE", "model": "claude-opus-4-6-high"}) + "\n")
        try:
            mixed = copy.deepcopy(self.sample_state)
            mixed["model"] = {"id": "orchestrator", "display_name": "Orchestrator"}
            mixed["orchestrator"] = {
                "planner": "Claude Opus 4.6 (High)",
                "executor": "Gemini Helium (High)",
            }
            mixed["transcript_path"] = tpath
            out_p = strip_ansi(render_hud(mixed, cfg))
            self.assertIn("3p 5h", out_p)
            self.assertIn("75%", out_p)

            with open(tpath, "a", encoding="utf-8") as fh:
                fh.write(json.dumps({"step_index": 2, "type": "PLANNER_RESPONSE", "model": "gemini-4-helium-high"}) + "\n")
            out_e = strip_ansi(render_hud(mixed, cfg))
            self.assertIn("94.2%", out_e)
            self.assertNotIn("3p 5h", out_e)
        finally:
            os.unlink(tpath)

    def test_mcp_tool_shortening_and_targets(self) -> None:
        with tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False, encoding="utf-8") as tf:
            tpath = tf.name
            tf.write(json.dumps({"step_index": 0, "type": "USER_INPUT", "created_at": "2026-12-25T07:00:00Z"}) + "\n")
            tf.write(
                json.dumps(
                    {
                        "step_index": 1,
                        "type": "PLANNER_RESPONSE",
                        "model": "gemini-4-neon-high",
                        "tool_calls": [
                            {"name": "mcp_agy-fast_fast_batch_search", "args": {"toolSummary": "Search model logic"}},
                            {"name": "mcp_cbx_cbx_get_status", "args": {}},
                            {
                                "name": "mcp_agy-fast_fast_apply_edits",
                                "args": {"edits": [{"path": "/tmp/renderer.py"}, {"path": "/tmp/cli.py"}]},
                            },
                        ],
                    }
                )
                + "\n"
            )
            # 2 completed results -> 3rd tool (FastEdit) is still running
            tf.write(json.dumps({"step_index": 2, "type": "GENERIC"}) + "\n")
            tf.write(json.dumps({"step_index": 3, "type": "GENERIC"}) + "\n")

        try:
            state = copy.deepcopy(self.sample_state)
            state["transcript_path"] = tpath
            cfg = apply_preset(DEFAULT_CONFIG, "full")
            cfg["display"]["checkUpdates"] = False
            rendered = strip_ansi(render_hud(state, cfg))
            self.assertIn("▸ FastEdit renderer.py +1", rendered)
            self.assertIn("✓ FastSearch", rendered)
            self.assertIn("✓ cbx:get_status", rendered)
        finally:
            os.unlink(tpath)

    def test_native_v16_fields_and_two_stage_context(self) -> None:
        cfg = apply_preset(DEFAULT_CONFIG, "full")
        cfg["display"]["checkUpdates"] = False

        state = copy.deepcopy(self.sample_state)
        state["subagents"] = [
            {"name": "research", "role": "Researcher", "status": "running"},
            {"name": "self", "role": "Verifier", "status": "completed"},
        ]
        state["context_window"] = {
            "context_window_size": 1048576,
            "used_percentage": 21.0,
            "current_usage": {
                "input_tokens": 50000,
                "cache_creation_input_tokens": 0,
                "cache_read_input_tokens": 150000,
                "output_tokens": 1200,
            },
        }
        state["exceeds_200k_tokens"] = True
        state["tool_confirmation_pending"] = True
        state["pending_input_count"] = 2
        state["vim"] = {"mode": "INSERT"}

        raw_en = render_hud(state, cfg)
        plain_en = strip_ansi(raw_en)
        self.assertIn("🤖 ▸ Researcher · ✓1", plain_en)
        self.assertIn("cache 75%", plain_en)
        self.assertIn("⚠ Approve", plain_en)
        self.assertIn("📥 +2", plain_en)
        self.assertIn("INSERT", plain_en)
        # 21% + exceeds_200k_tokens -> amber warn color, no premature (/compact)
        self.assertIn(THEMES["default"]["warn"] + "21%", raw_en)
        self.assertNotIn("(/compact)", plain_en)

        # zh locale approve label
        cfg_zh = copy.deepcopy(cfg)
        cfg_zh["language"] = "zh"
        self.assertIn("⚠ 待确认", strip_ansi(render_hud(state, cfg_zh)))

        # error state renders ✗ error when not confirmation pending
        err_state = copy.deepcopy(state)
        err_state["tool_confirmation_pending"] = False
        err_state["agent_state"] = "error"
        self.assertIn("✗ error", strip_ansi(render_hud(err_state, cfg)))

        # High-water mark on 1M window (~482k at 46%) triggers (/compact)
        high_state = copy.deepcopy(state)
        high_state["context_window"]["used_percentage"] = 46.0
        self.assertIn("(/compact)", strip_ansi(render_hud(high_state, cfg)))

    def test_orchestrator_split_telemetry_and_styles(self) -> None:
        with tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False, encoding="utf-8") as tf:
            tpath = tf.name
            tf.write(json.dumps({"step_index": 0, "type": "USER_INPUT", "created_at": "2026-12-25T07:00:00Z"}) + "\n")
            tf.write(
                json.dumps(
                    {
                        "step_index": 1,
                        "type": "PLANNER_RESPONSE",
                        "model": "gemini-4-carbon-high",
                        "input_tokens": 10000,
                        "cache_read_tokens": 0,
                        "output_tokens": 0,
                        "tool_calls": [{"name": "exit_plan_mode", "args": {"plan": "go"}}],
                    }
                )
                + "\n"
            )
            tf.write(
                json.dumps(
                    {
                        "step_index": 2,
                        "type": "PLANNER_RESPONSE",
                        "model": "gemini-4-neon-high",
                        "input_tokens": 15000,
                        "cache_read_tokens": 0,
                        "output_tokens": 0,
                    }
                )
                + "\n"
            )
            tf.write(
                json.dumps(
                    {
                        "step_index": 3,
                        "type": "PLANNER_RESPONSE",
                        "model": "gemini-4-neon-high",
                        "input_tokens": 15000,
                        "cache_read_tokens": 0,
                        "output_tokens": 0,
                    }
                )
                + "\n"
            )
        try:
            state = copy.deepcopy(self.sample_state)
            state["model"] = {"id": "orchestrator-neon", "display_name": "Orchestrator (Neon)"}
            state["orchestrator"] = {
                "planner": "Gemini Carbon (High)",
                "executor": "Gemini Neon (High)",
            }
            state["transcript_path"] = tpath
            state["terminal_width"] = 124
            cfg = apply_preset(DEFAULT_CONFIG, "full")
            cfg["display"]["checkUpdates"] = False

            out_both = strip_ansi(render_hud(state, cfg))
            self.assertIn("[Orch · Carbon·high → ▸Neon·high]", out_both)
            self.assertIn("💬 1 (P:1·E:2 E:75%)", out_both)

            cfg_active = copy.deepcopy(cfg)
            cfg_active["display"]["orchestratorStyle"] = "active"
            out_active = strip_ansi(render_hud(state, cfg_active))
            self.assertIn("[Orch · ▸Neon·high]", out_active)
            self.assertNotIn("Carbon·high", out_active)

            cfg_mini = copy.deepcopy(cfg)
            cfg_mini["display"]["orchestratorStyle"] = "mini"
            out_mini = strip_ansi(render_hud(state, cfg_mini))
            self.assertIn("[Orch C(H)→▸N(H)]", out_mini)
        finally:
            os.unlink(tpath)

    def test_native_swarm_roster_detection(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            swarm_dir = os.path.join(tmp, ".system_generated", "swarm")
            os.makedirs(swarm_dir, exist_ok=True)
            with open(os.path.join(swarm_dir, "members.json"), "w", encoding="utf-8") as fh:
                json.dump(
                    {
                        "title": "Build v2",
                        "members": {
                            "coordinator": {"role": "coordinator", "state": "working"},
                            "api-worker": {"role": "worker", "state": "working"},
                            "qa-verifier": {"role": "worker", "state": "waiting"},
                            "old-worker": {"role": "worker", "killed": True, "state": "working"},
                        },
                    },
                    fh,
                )
            state = copy.deepcopy(self.sample_state)
            state["swarm_dir"] = swarm_dir
            cfg = apply_preset(DEFAULT_CONFIG, "full")
            cfg["display"]["checkUpdates"] = False

            out_en = strip_ansi(render_hud(state, cfg))
            self.assertIn("🐝 Swarm ▸ 1 (api-worker) · 1 idle", out_en)
            self.assertNotIn("old-worker", out_en)

            cfg_zh = copy.deepcopy(cfg)
            cfg_zh["language"] = "zh"
            self.assertIn("🐝 Swarm ▸ 1 (api-worker) · 1 待命", strip_ansi(render_hud(state, cfg_zh)))

    def test_quota_burn_eta_warning(self) -> None:
        cfg = copy.deepcopy(DEFAULT_CONFIG)
        cfg["display"]["checkUpdates"] = False

        # 80% used in 1.5h (3.5h left of 5h window) -> ~22m until 0%, well before 3.5h reset
        fast_state = copy.deepcopy(self.sample_state)
        fast_state["terminal_width"] = 120
        fast_state["quota"] = {
            "gemini-5h": {"remaining_fraction": 0.20, "reset_in_seconds": int(3.5 * 3600)},
            "gemini-weekly": {"remaining_fraction": 0.90, "reset_in_seconds": int(5 * 86400)},
        }
        out_en = strip_ansi(render_hud(fast_state, cfg))
        self.assertIn("⚡~22m→0%", out_en)

        cfg_zh = copy.deepcopy(cfg)
        cfg_zh["language"] = "zh"
        out_zh = strip_ansi(render_hud(fast_state, cfg_zh))
        self.assertIn("⚡~22m空", out_zh)

        # Healthy quota (85% left) -> no exhaustion ETA warning
        healthy = copy.deepcopy(self.sample_state)
        self.assertNotIn("→0%", strip_ansi(render_hud(healthy, cfg)))

    def test_git_head_timeout_fallback_worktree_and_rebase(self) -> None:
        import subprocess
        from unittest import mock
        import agy_hud.git_info as git_mod

        with tempfile.TemporaryDirectory() as tmp:
            # Simulate a git worktree: `.git` is a file pointing to actual gitdir with HEAD + rebase-merge
            actual_gd = os.path.join(tmp, "main-git", "worktrees", "wt1")
            os.makedirs(os.path.join(actual_gd, "rebase-merge"), exist_ok=True)
            with open(os.path.join(actual_gd, "HEAD"), "w", encoding="utf-8") as fh:
                fh.write("ref: refs/heads/feat/hud-v19\n")

            wt_dir = os.path.join(tmp, "wt-repo")
            os.makedirs(wt_dir, exist_ok=True)
            with open(os.path.join(wt_dir, ".git"), "w", encoding="utf-8") as fh:
                fh.write(f"gitdir: {actual_gd}\n")

            old_cache = git_mod.CACHE_DIR
            git_mod.CACHE_DIR = os.path.join(tmp, "cache")
            try:
                with mock.patch.object(
                    git_mod.subprocess, "run", side_effect=subprocess.TimeoutExpired(cmd="git", timeout=0.25)
                ):
                    badge = strip_ansi(
                        git_mod.get_git_status(wt_dir, "git", DEFAULT_CONFIG["gitStatus"], THEMES["default"])
                    )
                self.assertIn("⎇ feat/hud-v19|REBASE", badge)
            finally:
                git_mod.CACHE_DIR = old_cache

    def test_prune_hud_cache(self) -> None:
        import time
        from agy_hud.config import prune_hud_cache

        with tempfile.TemporaryDirectory() as tmp:
            now = time.time()
            old_ts = now - 20 * 86400
            os.makedirs(os.path.join(tmp, "agy-session-modes"), exist_ok=True)
            os.makedirs(os.path.join(tmp, "agy-workers-stats"), exist_ok=True)

            old_tx = os.path.join(tmp, "tx_old123.json")
            new_tx = os.path.join(tmp, "tx_new456.json")
            old_sm = os.path.join(tmp, "agy-session-modes", "old-conv.json")
            old_st = os.path.join(tmp, "agy-workers-stats", "old-stat.json")
            for p in (old_tx, new_tx, old_sm, old_st):
                with open(p, "w", encoding="utf-8") as fh:
                    fh.write("{}")
            for p in (old_tx, old_sm, old_st):
                os.utime(p, (old_ts, old_ts))

            res = prune_hud_cache(tmp, retention_days=14, now=now)
            self.assertEqual(res, {"hud_caches": 1, "session_modes": 1, "worker_stats": 1})
            self.assertFalse(os.path.exists(old_tx))
            self.assertTrue(os.path.exists(new_tx))

    def test_worker_disabled_by_default_and_auto_update(self) -> None:
        from unittest import mock
        from agy_worker.config import DEFAULT_USER_CONFIG
        from agy_hud.updater import try_auto_update_repo

        # Opt-in defaults across HUD & worker configs
        self.assertFalse(DEFAULT_CONFIG["display"]["showDevin"])
        self.assertFalse(DEFAULT_CONFIG["display"]["showSavings"])
        self.assertTrue(DEFAULT_CONFIG["display"]["autoUpdate"])
        self.assertFalse(DEFAULT_USER_CONFIG["enabled"])
        self.assertFalse(DEFAULT_USER_CONFIG["autoNudge"])

        for pname in PRESETS:
            pcfg = apply_preset(DEFAULT_CONFIG, pname)
            pcfg["display"]["checkUpdates"] = False
            self.assertFalse(pcfg["display"]["showDevin"])
            self.assertNotIn("W:0%", strip_ansi(render_hud(self.sample_state, pcfg)))

        # try_auto_update_repo skips dirty trees and fast-forwards clean trees
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, ".git"), exist_ok=True)
            dirty_res = mock.MagicMock(returncode=0, stdout=" M agy_hud/renderer.py\n")
            with mock.patch("agy_hud.updater.subprocess.run", return_value=dirty_res) as m_run:
                self.assertFalse(try_auto_update_repo(tmp))
                self.assertEqual(m_run.call_count, 1)

            clean_status = mock.MagicMock(returncode=0, stdout="")
            pull_ok = mock.MagicMock(returncode=0, stdout="")
            with mock.patch("agy_hud.updater.subprocess.run", side_effect=[clean_status, pull_ok]) as m_run2:
                self.assertTrue(try_auto_update_repo(tmp))
                self.assertEqual(m_run2.call_count, 2)

    def test_v191_subagent_multiline_prompt_guard_and_resumed_duration(self) -> None:
        import datetime
        import agy_hud.renderer as renderer_mod

        cfg = apply_preset(DEFAULT_CONFIG, "full")
        cfg["display"]["checkUpdates"] = False

        # 1. Upstream agy v1.6.4 subagent bug: multi-line prompt inside `role`, short title in `name`
        state = copy.deepcopy(self.sample_state)
        state["terminal_width"] = 120
        state["subagents"] = [
            {
                "name": "AI v11 Wave1 Visual QA Reviewer",
                "role": (
                    "Inspect all 9 screenshots in `/tmp/qa-ai-v11/`\n"
                    "Files:\n"
                    "1. `/tmp/qa-ai-v11/01-landing-models-desktop.png`\n"
                    "2. `/tmp/qa-ai-v11/02-landing-mobile.png`\n"
                ),
                "status": "running",
            }
        ]
        rendered = strip_ansi(render_hud(state, cfg))
        lines = rendered.splitlines()
        self.assertLessEqual(len(lines), 4)
        self.assertIn("🤖 ▸ AI v11 Wave1 Visual", rendered)
        self.assertNotIn("Files:", rendered)
        self.assertNotIn("01-landing-models-desktop.png", rendered)

        # 2. Stale solo session file must NOT show 🔒 Solo when showDevin is False (default)
        with tempfile.TemporaryDirectory() as tmp:
            mdir = os.path.join(tmp, "agy-session-modes")
            os.makedirs(mdir, exist_ok=True)
            conv_id = "solo-stale-conv-1234"
            with open(os.path.join(mdir, f"{conv_id}.json"), "w", encoding="utf-8") as fh:
                json.dump({"mode": "solo"}, fh)
            old_cache = renderer_mod.CACHE_DIR
            renderer_mod.CACHE_DIR = tmp
            try:
                solo_state = copy.deepcopy(self.sample_state)
                solo_state["conversation_id"] = conv_id
                self.assertNotIn("🔒 Solo", strip_ansi(render_hud(solo_state, cfg)))
                cfg_on = copy.deepcopy(cfg)
                cfg_on["display"]["showDevin"] = True
                self.assertIn("🔒 Solo", strip_ansi(render_hud(solo_state, cfg_on)))
            finally:
                renderer_mod.CACHE_DIR = old_cache

        # 3. Resumed month-old transcript computes active-bout duration (~25m), NOT 30d
        now_dt = datetime.datetime.now(datetime.timezone.utc)
        t_start = (now_dt - datetime.timedelta(minutes=25)).strftime("%Y-%m-%dT%H:%M:%SZ")
        t_last = (now_dt - datetime.timedelta(minutes=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
        with tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False, encoding="utf-8") as tf:
            tpath = tf.name
            tf.write(json.dumps({"step_index": 0, "type": "USER_INPUT", "created_at": "2026-11-25T06:16:03Z"}) + "\n")
            tf.write(json.dumps({"step_index": 1, "type": "PLANNER_RESPONSE", "created_at": "2026-11-25T06:20:00Z"}) + "\n")
            tf.write(json.dumps({"step_index": 2, "type": "USER_INPUT", "created_at": t_start}) + "\n")
            tf.write(json.dumps({"step_index": 3, "type": "PLANNER_RESPONSE", "created_at": t_last}) + "\n")
        try:
            tx = parse_transcript(tpath)
            self.assertIsNotNone(tx["duration_seconds"])
            self.assertGreaterEqual(tx["duration_seconds"], 1400.0)
            self.assertLessEqual(tx["duration_seconds"], 1600.0)
        finally:
            os.unlink(tpath)

    def test_agy_cli_version_display_and_update_check(self) -> None:
        import time
        import agy_hud.renderer as renderer_mod
        from agy_hud.updater import get_agy_manifest_url

        self.assertTrue(get_agy_manifest_url("darwin", "arm64").endswith("/manifests/darwin_arm64.json"))
        self.assertTrue(get_agy_manifest_url("win32", "AMD64").endswith("/manifests/windows_amd64.json"))
        self.assertTrue(get_agy_manifest_url("linux", "x86_64").endswith("/manifests/linux_amd64.json"))

        with tempfile.TemporaryDirectory() as tmp:
            now = time.time()
            with open(os.path.join(tmp, "update-check.json"), "w", encoding="utf-8") as fh:
                json.dump(
                    {
                        "checked_at": now,
                        "latest": "1.9.2",
                        "agy_checked_at": now,
                        "agy_latest": "1.6.5",
                    },
                    fh,
                )

            old_cache = renderer_mod.CACHE_DIR
            renderer_mod.CACHE_DIR = tmp
            try:
                # 1. essential preset (showVersion=False) + older agy -> shows ↑agy v1.6.5
                state = copy.deepcopy(self.sample_state)
                state["version"] = "1.6.4"
                cfg_ess = apply_preset(DEFAULT_CONFIG, "essential")
                out_ess = strip_ansi(render_hud(state, cfg_ess))
                self.assertIn("↑agy v1.6.5", out_ess)

                # 2. full preset (showVersion=True) + older agy -> shows v1.6.4→1.6.5
                cfg_full = apply_preset(DEFAULT_CONFIG, "full")
                state["terminal_width"] = 124
                out_full_old = strip_ansi(render_hud(state, cfg_full))
                self.assertIn("v1.6.4→1.6.5", out_full_old)
                self.assertNotIn("↑agy v1.6.5", out_full_old)

                # 3. Disk already upgraded to 1.6.5 while this old window still runs 1.6.4 -> cyan ↻ relaunch badge
                with open(os.path.join(tmp, "update-check.json"), "w", encoding="utf-8") as fh:
                    json.dump(
                        {
                            "checked_at": now,
                            "latest": "1.9.3",
                            "agy_checked_at": now,
                            "agy_latest": "1.6.5",
                            "agy_disk_version": "1.6.5",
                        },
                        fh,
                    )
                state["version"] = "1.6.4"
                out_full_ready = strip_ansi(render_hud(state, cfg_full))
                self.assertIn("v1.6.4↻1.6.5", out_full_ready)
                out_ess_ready = strip_ansi(render_hud(state, cfg_ess))
                self.assertIn("↻agy v1.6.5", out_ess_ready)

                # 4. Up-to-date agy (1.6.5): full shows clean v1.6.5, essential stays clean
                state["version"] = "1.6.5"
                out_full_ok = strip_ansi(render_hud(state, cfg_full))
                self.assertIn("v1.6.5", out_full_ok)
                self.assertNotIn("→", out_full_ok)
                self.assertNotIn("↻1.6.5", out_full_ok)
                self.assertNotIn("↑agy", strip_ansi(render_hud(state, cfg_ess)))
                self.assertNotIn("↻agy", strip_ansi(render_hud(state, cfg_ess)))
            finally:
                renderer_mod.CACHE_DIR = old_cache

    def test_in_pane_session_reloader_and_dry_run(self) -> None:
        import io
        from contextlib import redirect_stdout
        from unittest import mock
        import agy_hud.reloader as reloader_mod

        with tempfile.TemporaryDirectory() as tmp:
            cache_dir = os.path.join(tmp, "cache")
            proj_dir = os.path.join(tmp, "repo")
            sub_dir = os.path.join(proj_dir, "src", "components")
            os.makedirs(sub_dir, exist_ok=True)

            # Two distinct panes in the SAME directory each preserve their own conversation_id
            reloader_mod.record_active_session(
                cache_dir, "conv-pane-1111", proj_dir, version="1.6.4", env={"TERM_SESSION_ID": "pane-A"}
            )
            reloader_mod.record_active_session(
                cache_dir, "conv-pane-2222", proj_dir, version="1.6.4", env={"TERM_SESSION_ID": "pane-B"}
            )

            res_a = reloader_mod.resolve_reload_session(cache_dir, cwd=proj_dir, env={"TERM_SESSION_ID": "pane-A"})
            res_b = reloader_mod.resolve_reload_session(cache_dir, cwd=proj_dir, env={"TERM_SESSION_ID": "pane-B"})
            res_sub = reloader_mod.resolve_reload_session(cache_dir, cwd=sub_dir, env={})
            self.assertEqual((res_a or {}).get("conversation_id"), "conv-pane-1111")
            self.assertEqual((res_b or {}).get("conversation_id"), "conv-pane-2222")
            self.assertEqual((res_sub or {}).get("conversation_id"), "conv-pane-2222")

            # Verify --dry-run JSON output without executing agy
            old_cache = reloader_mod.CACHE_DIR
            reloader_mod.CACHE_DIR = cache_dir
            buf = io.StringIO()
            try:
                with mock.patch.object(reloader_mod, "locate_agy_binary", return_value="/usr/local/bin/agy"), mock.patch.object(
                    reloader_mod, "read_disk_agy_version", return_value=("1.6.5", 100, 200)
                ), mock.patch.object(os, "getcwd", return_value=proj_dir), mock.patch.dict(
                    os.environ, {"TERM_SESSION_ID": "pane-A"}, clear=False
                ), redirect_stdout(buf):
                    rc = reloader_mod.main(["--dry-run", "--no-update"])
            finally:
                reloader_mod.CACHE_DIR = old_cache
            self.assertEqual(rc, 0)
            parsed = json.loads(buf.getvalue())
            self.assertEqual(parsed["conversation_id"], "conv-pane-1111")
            self.assertEqual(parsed["command"], ["/usr/local/bin/agy", "--conversation", "conv-pane-1111"])


if __name__ == "__main__":
    unittest.main()
