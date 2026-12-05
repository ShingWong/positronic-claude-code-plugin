# =====================================================================
# Project Positronic — Polytemporal Cognitive Engram Memory Substrate
# Copyright (C) 2026 Shing Wong. All Rights Reserved.
# =====================================================================
# SPDX-License-Identifier: AGPL-3.0-or-later OR LicenseRef-Commercial
"""Unit tests for the shared Claude Code hook runtime.

These tests use injected dependencies, so they run without PAI or a live brain.
"""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))

import hook


def make_deps(cfg=None, *, recorder=None):
    cfg = cfg if cfg is not None else {"live": True, "capture_user": True, "brains": {"brain": {}}}
    calls = recorder if recorder is not None else []
    state = tempfile.mkdtemp(prefix="positronic-hook-test-")

    def ingest(root, text, **kwargs):
        calls.append(("ingest", root, text, kwargs))
        return {"ok": True}

    def consolidate(root, text, **kwargs):
        calls.append(("consolidate", root, text, kwargs))
        return {"ok": True}

    def wake(root):
        calls.append(("wake", root))
        return {"brief": "recent decisions"}

    def query(root, *, sql):
        calls.append(("query", root, sql))
        if "is_anchor" in sql:
            return {"results": [{"t": "we chose the python runtime"}]}
        return {"results": [{"canonical_name": "positronic"}]}

    def spawn(root, session_id):
        calls.append(("spawn", root, session_id))

    def load_config(root):
        calls.append(("load_config", root))
        if isinstance(cfg, Exception):
            raise cfg
        return cfg

    return {
        "deps": {
            "load_config": load_config,
            "ingest": ingest,
            "consolidate": consolidate,
            "wake": wake,
            "query": query,
            "spawn_prune_worker": spawn,
            "state_dir": lambda: Path(state),
        },
        "calls": calls,
    }


class ProjectRootTests(unittest.TestCase):
    def test_cwd_wins(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = hook.resolve_project_root({"cwd": tmp}, env={"HOME": "/nonexistent"})
            self.assertEqual(root, str(Path(tmp).resolve()))

    def test_home_is_noise(self):
        with tempfile.TemporaryDirectory() as home, tempfile.TemporaryDirectory() as tmp:
            root = hook.resolve_project_root(
                {"cwd": home}, env={"HOME": home, "POSITRONIC_PROJECT_DIR": tmp}
            )
            self.assertEqual(root, str(Path(tmp).resolve()))

    def test_config_file_fallback(self):
        with tempfile.TemporaryDirectory() as home, tempfile.TemporaryDirectory() as project:
            cfg = Path(home) / ".config" / "positronic" / "project"
            cfg.parent.mkdir(parents=True)
            cfg.write_text(f"# comment\n{project}\n", encoding="utf-8")
            root = hook.resolve_project_root({"cwd": home}, env={"HOME": home})
            self.assertEqual(root, str(Path(project).resolve()))


class SessionStartTests(unittest.TestCase):
    def test_brief_and_compact_reminder(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = make_deps()
            out = hook.handle_session_start(
                {"cwd": tmp, "source": "compact"}, deps=env["deps"]
            )
            text = out["hookSpecificOutput"]["additionalContext"]
            self.assertIn("recent decisions", text)
            self.assertIn("post-compaction", text)
            self.assertIn("wake", [call[0] for call in env["calls"]])

    def test_no_brain_is_silent(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = make_deps(cfg={"live": True, "brains": {}})
            self.assertEqual(hook.handle_session_start({"cwd": tmp}, deps=env["deps"]), {})

    def test_wake_is_read_only_when_live_false(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = make_deps(cfg={"live": False, "brains": {"b": {}}})
            out = hook.handle_session_start({"cwd": tmp}, deps=env["deps"])
            self.assertIn("recent decisions", out["hookSpecificOutput"]["additionalContext"])


class UserPromptTests(unittest.TestCase):
    def test_ingests_once(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = make_deps()
            payload = {"cwd": tmp, "session_id": "s1", "prompt": "remember this"}
            hook.handle_user_prompt(payload, deps=env["deps"])
            hook.handle_user_prompt(payload, deps=env["deps"])
            ingests = [c for c in env["calls"] if c[0] == "ingest"]
            self.assertEqual(len(ingests), 1)
            self.assertEqual(ingests[0][3]["role"], "user")

    def test_capture_user_false_skips(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = make_deps(cfg={"live": True, "capture_user": False, "brains": {"b": {}}})
            hook.handle_user_prompt(
                {"cwd": tmp, "session_id": "s1", "prompt": "private"}, deps=env["deps"]
            )
            self.assertFalse([c for c in env["calls"] if c[0] == "ingest"])

    def test_live_false_skips(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = make_deps(cfg={"live": False, "capture_user": True, "brains": {"b": {}}})
            hook.handle_user_prompt(
                {"cwd": tmp, "session_id": "s1", "prompt": "hello"}, deps=env["deps"]
            )
            self.assertFalse([c for c in env["calls"] if c[0] == "ingest"])


class StopTests(unittest.TestCase):
    def test_stop_hook_active_is_noop(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = make_deps()
            out = hook.handle_stop(
                {"cwd": tmp, "stop_hook_active": True, "last_assistant_message": "done"},
                deps=env["deps"],
            )
            self.assertEqual(out, {})
            self.assertEqual(env["calls"], [])

    def test_assistant_dedup(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = make_deps()
            payload = {"cwd": tmp, "session_id": "s1", "last_assistant_message": "the answer"}
            hook.handle_stop(payload, deps=env["deps"])
            hook.handle_stop(payload, deps=env["deps"])
            ingests = [c for c in env["calls"] if c[0] == "ingest"]
            self.assertEqual(len(ingests), 1)
            self.assertEqual(ingests[0][3]["role"], "assistant")

    def test_empty_message_writes_boundary(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = make_deps()
            hook.handle_stop({"cwd": tmp, "session_id": "s1"}, deps=env["deps"])
            consolidations = [c for c in env["calls"] if c[0] == "consolidate"]
            self.assertEqual(len(consolidations), 1)
            self.assertEqual(consolidations[0][2], "turn boundary")


class CompactionTests(unittest.TestCase):
    def test_pre_compact_spawns_worker_and_returns_instructions(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = make_deps()
            out = hook.handle_pre_compact({"cwd": tmp, "session_id": "s1"}, deps=env["deps"])
            self.assertIn("positronic-first", out)
            self.assertEqual([c[0] for c in env["calls"]].count("spawn"), 1)

    def test_post_compact_uses_real_summary(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = make_deps()
            hook.handle_post_compact(
                {"cwd": tmp, "compact_summary": "we shipped the parser"}, deps=env["deps"]
            )
            consolidations = [c for c in env["calls"] if c[0] == "consolidate"]
            self.assertEqual(consolidations[0][2], "we shipped the parser")

    def test_post_compact_composes_marker_without_summary(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = make_deps()
            hook.handle_post_compact({"cwd": tmp}, deps=env["deps"])
            consolidations = [c for c in env["calls"] if c[0] == "consolidate"]
            self.assertIn("python runtime", consolidations[0][2])
            self.assertIn("positronic", consolidations[0][2])


class SubagentTests(unittest.TestCase):
    def test_subagent_prefix_and_dedup(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = make_deps()
            payload = {
                "cwd": tmp,
                "session_id": "s1",
                "agent_type": "Explore",
                "agent_id": "a1",
                "last_assistant_message": "found it",
            }
            hook.handle_subagent_stop(payload, deps=env["deps"])
            hook.handle_subagent_stop(payload, deps=env["deps"])
            ingests = [c for c in env["calls"] if c[0] == "ingest"]
            self.assertEqual(len(ingests), 1)
            self.assertTrue(ingests[0][2].startswith("[Explore]"))


class RemindTests(unittest.TestCase):
    def test_remind_only_on_compact(self):
        self.assertEqual(hook.handle_remind({"source": "startup"}), {})
        out = hook.handle_remind({"source": "compact"})
        self.assertIn("post-compaction", out["hookSpecificOutput"]["additionalContext"])


if __name__ == "__main__":
    unittest.main()
