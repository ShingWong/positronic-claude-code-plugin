# =====================================================================
# Project Positronic — Polytemporal Cognitive Engram Memory Substrate
# Copyright (C) 2026 Shing Wong. All Rights Reserved.
# =====================================================================
# SPDX-License-Identifier: AGPL-3.0-or-later OR LicenseRef-Commercial
"""Unit tests for the detached prune worker."""

from __future__ import annotations

import importlib.util
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
spec = importlib.util.spec_from_file_location(
    "compact_worker", SCRIPTS / "compact-worker.py"
)
worker = importlib.util.module_from_spec(spec)
assert spec.loader is not None
spec.loader.exec_module(worker)


class WorkerTests(unittest.TestCase):
    def test_parse_args(self):
        parsed = worker.parse_args(["--cwd", "/p", "--session-id", "s", "--log-path", "/l"])
        self.assertEqual(parsed, {"cwd": "/p", "session_id": "s", "log_path": "/l"})

    def test_inactive_brain_skips_prune(self):
        called = []
        with tempfile.TemporaryDirectory() as tmp:
            result = worker.run_prune(
                tmp,
                log_path=Path(tmp) / "prune.log",
                deps={"load_config": lambda root: {"live": False, "brains": {"b": {}}}},
                prune=lambda root: called.append(root),
            )
        self.assertFalse(result["pruned"])
        self.assertEqual(called, [])

    def test_active_brain_prunes(self):
        called = []
        with tempfile.TemporaryDirectory() as tmp:
            result = worker.run_prune(
                tmp,
                log_path=Path(tmp) / "prune.log",
                deps={"load_config": lambda root: {"live": True, "brains": {"b": {}}}},
                prune=lambda root: called.append(root) or {"expired": 1},
            )
            log = (Path(tmp) / "prune.log").read_text(encoding="utf-8")
        self.assertTrue(result["pruned"])
        self.assertEqual(called, [tmp])
        self.assertIn("prune ok", log)

    def test_missing_cwd_is_safe(self):
        result = worker.run_prune(None, log_path=Path(tempfile.mkdtemp()) / "prune.log")
        self.assertFalse(result["pruned"])


if __name__ == "__main__":
    unittest.main()
