#!/usr/bin/env bash
# =====================================================================
# Project Positronic — Polytemporal Cognitive Engram Memory Substrate
# Copyright (C) 2026 Shing Wong. All Rights Reserved.
# =====================================================================
# SPDX-License-Identifier: AGPL-3.0-or-later OR LicenseRef-Commercial
# SubagentStop: ingest the subagent's final response (role=assistant) when live=true.
set -euo pipefail
python3 - <<'PY' >/dev/null 2>&1 || true
import json, os, sys

try:
    data = json.load(sys.stdin)
except Exception:
    sys.exit(0)
if not isinstance(data, dict):
    sys.exit(0)

last = data.get("last_assistant_message")
if not isinstance(last, str) or not last.strip():
    sys.exit(0)

raw_type = data.get("agent_type")
atype = raw_type.strip() if isinstance(raw_type, str) and raw_type.strip() else "subagent"
cwd = data.get("cwd")
proj_dir = cwd if isinstance(cwd, str) and os.path.isdir(cwd) else os.getcwd()

from positronic_ai.config import load_config
from positronic_ai.ops.ingest import run as ingest_run

cfg = load_config(proj_dir)
if cfg.get("live") is False or not (cfg.get("brains") or {}):
    sys.exit(0)

text = f"[{atype}] {last.strip()}"[:4000]
ingest_run(proj_dir, text, arousal=0.4, role="assistant")
PY
exit 0
