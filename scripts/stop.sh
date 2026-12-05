#!/usr/bin/env bash
# =====================================================================
# Project Positronic — Polytemporal Cognitive Engram Memory Substrate
# Copyright (C) 2026 Shing Wong. All Rights Reserved.
# =====================================================================
# SPDX-License-Identifier: AGPL-3.0-or-later OR LicenseRef-Commercial
# Stop: ingest the assistant's final response (role=assistant) when live=true.
# Falls back to a turn boundary marker if no final text is present. Never blocks.
set -euo pipefail
python3 - <<'PY' >/dev/null 2>&1 || true
import json, os, sys

try:
    data = json.load(sys.stdin)
except Exception:
    data = {}
if not isinstance(data, dict):
    data = {}

cwd = data.get("cwd")
proj_dir = cwd if isinstance(cwd, str) and os.path.isdir(cwd) else os.getcwd()

from positronic_ai.config import load_config
from positronic_ai.ops.consolidate import run as consolidate_run
from positronic_ai.ops.ingest import run as ingest_run

cfg = load_config(proj_dir)
if cfg.get("live") is False or not (cfg.get("brains") or {}):
    sys.exit(0)

last = data.get("last_assistant_message")
if isinstance(last, str) and last.strip():
    ingest_run(proj_dir, last.strip()[:4000], arousal=0.5, role="assistant")
else:
    consolidate_run(proj_dir, "turn boundary", arousal=0.2)
PY
exit 0
