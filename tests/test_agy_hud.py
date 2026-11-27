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

    def test_version(self) -> None:
        self.assertEqual(__version__, "1.8.3")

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
                cfg_en["display"]["checkUpdates"] = False
                out_en = strip_ansi(render_hud(state, cfg_en))
                self.assertIn("⚡ W:50% (-100k)", out_en)

                cfg_zh = copy.deepcopy(DEFAULT_CONFIG)
                cfg_zh["language"] = "zh"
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


if __name__ == "__main__":
    unittest.main()
