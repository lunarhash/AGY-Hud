"""Unit tests for AGY-Worker modular package (guards, verify loop, JSONL streams, worktree, retention)."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from agy_worker.backends import StreamEventTracker, build_command, resolve_backend_and_model
from agy_worker.config import prune_artifacts
from agy_worker.git_ops import (
    apply_worktree_changes,
    create_isolated_worktree,
    remove_isolated_worktree,
)
from agy_worker.guards import (
    check_frontend_guard,
    enforce_path_guard,
    evaluate_path_guard,
    match_path_pattern,
    parse_path_patterns,
)
from agy_worker.runner import run_verify_command


def _init_temp_git_repo() -> str:
    tmp = tempfile.mkdtemp(prefix="agy-worker-test-")
    subprocess.run(["git", "init", "-q"], cwd=tmp, check=True)
    subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=tmp, check=True)
    subprocess.run(["git", "config", "user.name", "Test"], cwd=tmp, check=True)
    os.makedirs(os.path.join(tmp, "backend"), exist_ok=True)
    os.makedirs(os.path.join(tmp, "frontend"), exist_ok=True)
    with open(os.path.join(tmp, "backend", "api.py"), "w", encoding="utf-8") as fh:
        fh.write("def ok():\n    return 1\n")
    with open(os.path.join(tmp, "frontend", "styles.css"), "w", encoding="utf-8") as fh:
        fh.write("body { color: #000; }\n")
    subprocess.run(["git", "add", "."], cwd=tmp, check=True)
    subprocess.run(["git", "commit", "-q", "-m", "init"], cwd=tmp, check=True)
    return tmp


class TestFrontendAndPathGuards(unittest.TestCase):
    def test_frontend_guard_blocks_ui_and_allows_backend(self) -> None:
        self.assertIsNotNone(check_frontend_guard("18Cat 首页重做", None, None))
        self.assertIsNotNone(
            check_frontend_guard(
                "task-1",
                "请做黑曜石视觉重做，使用 tailwind 卡片样式和响应式布局，然后 wrangler deploy 打包发布",
                None,
            )
        )
        self.assertIsNone(check_frontend_guard("批量生成后端 CRUD 接口与单测", "编写 Go backend handler 与单元测试", None))

    def test_path_pattern_matching(self) -> None:
        self.assertTrue(match_path_pattern("frontend/src/App.tsx", "frontend/**"))
        self.assertTrue(match_path_pattern("frontend/styles.css", "frontend/"))
        self.assertTrue(match_path_pattern("apps/web/theme.css", "*.css"))
        self.assertTrue(match_path_pattern("backend/service/user.go", "backend/**"))
        self.assertFalse(match_path_pattern("backend/service/user.go", "frontend/**"))

    def test_evaluate_and_enforce_path_guard_auto_revert(self) -> None:
        repo = _init_temp_git_repo()
        self.addCleanup(shutil.rmtree, repo, True)
        # Modify one allowed backend file, one denied CSS file, and create one denied new untracked file
        with open(os.path.join(repo, "backend", "api.py"), "w", encoding="utf-8") as fh:
            fh.write("def ok():\n    return 2\n")
        with open(os.path.join(repo, "frontend", "styles.css"), "w", encoding="utf-8") as fh:
            fh.write("body { color: red; }\n")
        untracked_css = os.path.join(repo, "frontend", "extra.css")
        with open(untracked_css, "w", encoding="utf-8") as fh:
            fh.write(".x { display: none; }\n")

        changed = ["backend/api.py", "frontend/styles.css", "frontend/extra.css"]
        violations = evaluate_path_guard(changed, allow_paths=["backend/**"], deny_paths=["*.css"])
        self.assertEqual([v["path"] for v in violations], ["frontend/extra.css", "frontend/styles.css"])

        report = enforce_path_guard(
            repo,
            changed,
            allow_paths=parse_path_patterns("backend/**"),
            deny_paths=parse_path_patterns("*.css"),
            restore_ref="HEAD",
            auto_revert=True,
        )
        self.assertEqual(len(report["violations"]), 2)
        self.assertEqual(sorted(report["reverted"]), ["frontend/extra.css", "frontend/styles.css"])
        self.assertFalse(os.path.exists(untracked_css))
        with open(os.path.join(repo, "frontend", "styles.css"), "r", encoding="utf-8") as fh:
            self.assertEqual(fh.read(), "body { color: #000; }\n")
        with open(os.path.join(repo, "backend", "api.py"), "r", encoding="utf-8") as fh:
            self.assertIn("return 2", fh.read())


class TestStreamEventTracker(unittest.TestCase):
    def test_codex_jsonl_stream_parsing(self) -> None:
        tr = StreamEventTracker("codex")
        events = [
            {"type": "turn.started"},
            {"type": "item.completed", "item": {"id": "r1", "type": "reasoning", "text": "Checking tests first"}},
            {"type": "item.started", "item": {"id": "c1", "type": "command_execution", "command": "pytest -q"}},
            {
                "type": "item.completed",
                "item": {
                    "id": "c1",
                    "type": "command_execution",
                    "command": "pytest -q",
                    "aggregated_output": "3 passed",
                    "exit_code": 0,
                },
            },
            {"type": "item.completed", "item": {"id": "m1", "type": "agent_message", "text": "All tests pass."}},
            {"type": "turn.completed", "usage": {"input_tokens": 4200, "output_tokens": 350}},
        ]
        for ev in events:
            tr.feed_line(json.dumps(ev))

        self.assertEqual(tr.turns, 1)
        self.assertEqual(tr.total_tokens, 4550)
        self.assertTrue(tr.exact_tokens)
        msgs = tr.messages()
        self.assertEqual(len(msgs), 1)
        self.assertIn("Checking tests first", msgs[0]["thinking"])
        self.assertEqual(msgs[0]["content"], "All tests pass.")
        self.assertEqual(msgs[0]["tools"][0]["output"], "3 passed")

    def test_claude_stream_json_parsing(self) -> None:
        tr = StreamEventTracker("claude")
        events = [
            {
                "type": "assistant",
                "message": {
                    "id": "msg_1",
                    "usage": {"input_tokens": 1000, "cache_read_input_tokens": 2500, "output_tokens": 200},
                    "content": [
                        {"type": "thinking", "thinking": "Inspecting module"},
                        {"type": "tool_use", "id": "tu_1", "name": "Bash", "input": {"command": "go test ./..."}},
                    ],
                },
            },
            {
                "type": "user",
                "message": {
                    "content": [
                        {"type": "tool_result", "tool_use_id": "tu_1", "content": "ok   example/pkg 0.2s"}
                    ]
                },
            },
            {
                "type": "assistant",
                "message": {
                    "id": "msg_2",
                    "usage": {"input_tokens": 1200, "output_tokens": 100},
                    "content": [{"type": "text", "text": "Done implementing handlers."}],
                },
            },
        ]
        for ev in events:
            tr.feed_line(json.dumps(ev))

        self.assertEqual(tr.turns, 2)
        self.assertEqual(tr.total_tokens, 5000)
        self.assertTrue(tr.exact_tokens)
        msgs = tr.messages()
        self.assertEqual(len(msgs), 2)
        self.assertEqual(msgs[0]["tools"][0]["output"], "ok   example/pkg 0.2s")
        self.assertEqual(msgs[1]["content"], "Done implementing handlers.")


class TestVerifyAndWorktreeAndRetention(unittest.TestCase):
    def test_verify_command_pass_and_fail(self) -> None:
        ok, rc, out = run_verify_command("python3 -c \"print('VERIFY_OK')\"", REPO_ROOT, timeout_sec=10)
        self.assertTrue(ok)
        self.assertEqual(rc, 0)
        self.assertIn("VERIFY_OK", out)

        ok2, rc2, out2 = run_verify_command("python3 -c \"import sys; print('BOOM'); sys.exit(2)\"", REPO_ROOT, timeout_sec=10)
        self.assertFalse(ok2)
        self.assertEqual(rc2, 2)
        self.assertIn("BOOM", out2)

    def test_isolated_worktree_apply_and_cleanup(self) -> None:
        repo = _init_temp_git_repo()
        wt_base = tempfile.mkdtemp(prefix="agy-wt-base-")
        self.addCleanup(shutil.rmtree, repo, True)
        self.addCleanup(shutil.rmtree, wt_base, True)
        repo_root, wt_root, wt_cwd = create_isolated_worktree("test-job-1", repo, base_dir=wt_base)
        self.assertTrue(os.path.isdir(wt_cwd))

        # Edit tracked file & create new file inside worktree only
        with open(os.path.join(wt_cwd, "backend", "api.py"), "w", encoding="utf-8") as fh:
            fh.write("def ok():\n    return 42\n")
        with open(os.path.join(wt_cwd, "backend", "new_mod.py"), "w", encoding="utf-8") as fh:
            fh.write("VAL = 99\n")

        # Main repo is completely untouched while worker runs in worktree
        with open(os.path.join(repo, "backend", "api.py"), "r", encoding="utf-8") as fh:
            self.assertIn("return 1", fh.read())

        res = apply_worktree_changes(repo_root, wt_root)
        self.assertTrue(res["applied"], res)
        self.assertIn("backend/new_mod.py", res["untracked_copied"])
        with open(os.path.join(repo, "backend", "api.py"), "r", encoding="utf-8") as fh:
            self.assertIn("return 42", fh.read())
        self.assertTrue(os.path.isfile(os.path.join(repo, "backend", "new_mod.py")))

        self.assertTrue(remove_isolated_worktree(repo_root, wt_root))
        self.assertFalse(os.path.exists(wt_root))

    def test_prune_artifacts_retention(self) -> None:
        tmp = tempfile.mkdtemp(prefix="agy-prune-")
        self.addCleanup(shutil.rmtree, tmp, True)
        r_dir = os.path.join(tmp, "replays")
        s_dir = os.path.join(tmp, "snaps")
        l_dir = os.path.join(tmp, "logs")
        os.makedirs(r_dir)
        os.makedirs(s_dir)
        os.makedirs(l_dir)

        now = time.time()
        old_ts = now - 20 * 86400
        for i in range(4):
            mp = os.path.join(r_dir, f"job-{i}.meta.json")
            hp = os.path.join(r_dir, f"job-{i}.html")
            with open(mp, "w", encoding="utf-8") as fh:
                fh.write("{}")
            with open(hp, "w", encoding="utf-8") as fh:
                fh.write("<html/>")
            ts = old_ts if i == 0 else now - i * 10
            os.utime(mp, (ts, ts))
            os.utime(hp, (ts, ts))

        old_log = os.path.join(l_dir, "old.log")
        new_log = os.path.join(l_dir, "new.log")
        with open(old_log, "w", encoding="utf-8") as fh:
            fh.write("x")
        with open(new_log, "w", encoding="utf-8") as fh:
            fh.write("y")
        os.utime(old_log, (old_ts, old_ts))

        counts = prune_artifacts(
            {"maxReplays": 2, "maxSnapshots": 2, "retentionDays": 14},
            now=now,
            replays_dir=r_dir,
            snapshots_dir=s_dir,
            log_dir=l_dir,
            state_dir=os.path.join(tmp, "missing-states"),
        )
        self.assertEqual(counts["replays"], 2)  # 1 expired + 1 over maxReplays
        self.assertEqual(counts["logs"], 1)
        self.assertFalse(os.path.exists(old_log))
        self.assertTrue(os.path.exists(new_log))

    def test_backend_resolution_and_cli_flags(self) -> None:
        be, mdl = resolve_backend_and_model(None, "codex:o3", {"defaultBackend": "devin"}, {})
        self.assertEqual((be, mdl), ("codex", "o3"))
        be2, mdl2 = resolve_backend_and_model(None, "claude", {"defaultBackend": "devin"}, {})
        self.assertEqual((be2, mdl2), ("claude", "default"))

        if os.path.exists("/opt/homebrew/bin/codex"):
            cmd, stdin_txt = build_command("codex", "default", "hello", None, REPO_ROOT, None, True, False, 1)
            self.assertIn("--json", cmd)
            self.assertEqual(stdin_txt, "hello")
        if os.path.exists(os.path.expanduser("~/.local/bin/claude")):
            cmd2, stdin_txt2 = build_command("claude", "default", "hello", None, REPO_ROOT, None, True, False, 1)
            self.assertIn("stream-json", cmd2)
            self.assertIn("--verbose", cmd2)
            self.assertEqual(stdin_txt2, "hello")


class TestAutoRouterHook(unittest.TestCase):
    def test_auto_router_triggers_and_respects_switches(self) -> None:
        from hooks.auto_router import evaluate_hook

        tmp = tempfile.mkdtemp(prefix="agy-hook-test-")
        self.addCleanup(shutil.rmtree, tmp, True)
        cfg_path = os.path.join(tmp, "agy-worker.json")
        sm_dir = os.path.join(tmp, "session-modes")
        os.makedirs(sm_dir)

        with open(cfg_path, "w", encoding="utf-8") as fh:
            json.dump({"enabled": True, "autoNudge": True}, fh)

        # 1. Backend EDM module -> triggers on invocationNum == 0
        out = evaluate_hook(
            {
                "conversationId": "conv-a",
                "invocationNum": 0,
                "lastUserInput": "后台增加一个邮件EDM的功能模块，支持群发和退订，全面开始",
            },
            worker_cfg_path=cfg_path,
            session_modes_dir=sm_dir,
        )
        self.assertIn("injectSteps", out)
        self.assertIn("agy-worker", out["injectSteps"][0]["systemMessage"]["systemMessage"])

        # 2. Tool loop (invocationNum > 0) -> silent (0 tokens)
        self.assertEqual(
            evaluate_hook(
                {"conversationId": "conv-a", "invocationNum": 2, "lastUserInput": "后台增加一个邮件EDM模块"},
                worker_cfg_path=cfg_path,
                session_modes_dir=sm_dir,
            ),
            {},
        )

        # 3. Pure frontend UI polish -> silent (0 tokens)
        self.assertEqual(
            evaluate_hook(
                {"conversationId": "conv-a", "invocationNum": 0, "lastUserInput": "首页背景用纯白色，手机端样式和对齐优化一下"},
                worker_cfg_path=cfg_path,
                session_modes_dir=sm_dir,
            ),
            {},
        )

        # 4. Pure read-only Q&A -> silent (0 tokens)
        self.assertEqual(
            evaluate_hook(
                {"conversationId": "conv-a", "invocationNum": 0, "lastUserInput": "看看最近后台有没有新用户注册吗"},
                worker_cfg_path=cfg_path,
                session_modes_dir=sm_dir,
            ),
            {},
        )

        # 5. Per-session solo mode -> silent (0 tokens)
        with open(os.path.join(sm_dir, "conv-solo.json"), "w", encoding="utf-8") as fh:
            json.dump({"mode": "solo", "auto_nudge": True}, fh)
        self.assertEqual(
            evaluate_hook(
                {"conversationId": "conv-solo", "invocationNum": 0, "lastUserInput": "补全全部后端 CRUD 接口与单元测试"},
                worker_cfg_path=cfg_path,
                session_modes_dir=sm_dir,
            ),
            {},
        )

        # 6. Per-session nudge off (while still in auto mode) -> silent (0 tokens)
        with open(os.path.join(sm_dir, "conv-quiet.json"), "w", encoding="utf-8") as fh:
            json.dump({"mode": "auto", "auto_nudge": False}, fh)
        self.assertEqual(
            evaluate_hook(
                {"conversationId": "conv-quiet", "invocationNum": 0, "lastUserInput": "补全全部后端 CRUD 接口与单元测试"},
                worker_cfg_path=cfg_path,
                session_modes_dir=sm_dir,
            ),
            {},
        )

        # 7. Short confirmation ("可以的 全面开始") peeks at previous assistant plan in transcriptPath
        tx_path = os.path.join(tmp, "transcript.jsonl")
        with open(tx_path, "w", encoding="utf-8") as fh:
            fh.write(
                json.dumps(
                    {
                        "type": "PLANNER_RESPONSE",
                        "content": "方案已就绪：1. 统一账号中心后端接口与数据库迁移；2. 单元测试与前端接入。",
                    },
                    ensure_ascii=False,
                )
                + "\n"
            )
        out_confirm = evaluate_hook(
            {
                "conversationId": "conv-a",
                "invocationNum": 0,
                "lastUserInput": "可以的 然后的话全面开始 1 2都要",
                "transcriptPath": tx_path,
            },
            worker_cfg_path=cfg_path,
            session_modes_dir=sm_dir,
        )
        self.assertIn("injectSteps", out_confirm)

        # Pure UI previous plan + short confirmation -> stays silent
        tx_ui_path = os.path.join(tmp, "transcript_ui.jsonl")
        with open(tx_ui_path, "w", encoding="utf-8") as fh:
            fh.write(
                json.dumps(
                    {"type": "PLANNER_RESPONSE", "content": "方案：把首页背景改成纯白色并调优手机端字体和圆角卡片。"},
                    ensure_ascii=False,
                )
                + "\n"
            )
        self.assertEqual(
            evaluate_hook(
                {
                    "conversationId": "conv-a",
                    "invocationNum": 0,
                    "lastUserInput": "可以的 全面开始",
                    "transcriptPath": tx_ui_path,
                },
                worker_cfg_path=cfg_path,
                session_modes_dir=sm_dir,
            ),
            {},
        )

        # 8. Global autoNudge=false -> silent (0 tokens)
        with open(cfg_path, "w", encoding="utf-8") as fh:
            json.dump({"enabled": True, "autoNudge": False}, fh)
        self.assertEqual(
            evaluate_hook(
                {"conversationId": "conv-a", "invocationNum": 0, "lastUserInput": "补全全部后端 CRUD 接口与单元测试"},
                worker_cfg_path=cfg_path,
                session_modes_dir=sm_dir,
            ),
            {},
        )

        # 9. Zero-tool instant solo/heavy/auto persistence + Orchestrator Plan-Mode awareness
        with open(cfg_path, "w", encoding="utf-8") as fh:
            json.dump({"enabled": True, "autoNudge": True}, fh)
        self.assertEqual(
            evaluate_hook(
                {"conversationId": "conv-live", "invocationNum": 0, "lastUserInput": "这个会话你全权做"},
                worker_cfg_path=cfg_path,
                session_modes_dir=sm_dir,
            ),
            {},
        )
        with open(os.path.join(sm_dir, "conv-live.json"), "r", encoding="utf-8") as fh:
            self.assertEqual(json.load(fh)["mode"], "solo")
        # Subsequent backend turn in conv-live stays silent automatically
        self.assertEqual(
            evaluate_hook(
                {"conversationId": "conv-live", "invocationNum": 0, "lastUserInput": "批量补全后端 CRUD 接口与单元测试"},
                worker_cfg_path=cfg_path,
                session_modes_dir=sm_dir,
            ),
            {},
        )
        # Re-enable via natural language and verify Orchestrator Plan-Mode wording
        evaluate_hook(
            {"conversationId": "conv-live", "invocationNum": 0, "lastUserInput": "开启 worker"},
            worker_cfg_path=cfg_path,
            session_modes_dir=sm_dir,
        )
        with open(os.path.join(sm_dir, "conv-live.json"), "r", encoding="utf-8") as fh:
            self.assertEqual(json.load(fh)["mode"], "auto")
        out_orch = evaluate_hook(
            {
                "conversationId": "conv-live",
                "invocationNum": 0,
                "model": "Orchestrator (Neon)",
                "lastUserInput": "批量补全后端 CRUD 接口与单元测试",
            },
            worker_cfg_path=cfg_path,
            session_modes_dir=sm_dir,
        )
        self.assertIn("injectSteps", out_orch)
        orch_msg = out_orch["injectSteps"][0]["systemMessage"]["systemMessage"]
        self.assertIn("Orchestrator Plan Mode", orch_msg)
        self.assertIn("exit_plan_mode", orch_msg)

        # 10. Fresh install (missing agy-worker.json) is disabled by default -> 0 tokens silent,
        #     while per-session "开启 worker" opts that session in cleanly.
        missing_cfg = os.path.join(tmp, "nonexistent-worker.json")
        self.assertEqual(
            evaluate_hook(
                {
                    "conversationId": "conv-fresh",
                    "invocationNum": 0,
                    "lastUserInput": "批量补全后端 CRUD 接口与单元测试",
                },
                worker_cfg_path=missing_cfg,
                session_modes_dir=sm_dir,
            ),
            {},
        )
        evaluate_hook(
            {"conversationId": "conv-fresh", "invocationNum": 0, "lastUserInput": "开启 worker"},
            worker_cfg_path=missing_cfg,
            session_modes_dir=sm_dir,
        )
        out_optin = evaluate_hook(
            {
                "conversationId": "conv-fresh",
                "invocationNum": 0,
                "lastUserInput": "批量补全后端 CRUD 接口与单元测试",
            },
            worker_cfg_path=missing_cfg,
            session_modes_dir=sm_dir,
        )
        self.assertIn("injectSteps", out_optin)


if __name__ == "__main__":
    unittest.main()
