#!/usr/bin/env bash
# =====================================================================
# Project Positronic — Polytemporal Cognitive Engram Memory Substrate
# Copyright (C) 2026 Shing Wong. All Rights Reserved.
# =====================================================================
# SPDX-License-Identifier: AGPL-3.0-or-later OR LicenseRef-Commercial
# UserPromptSubmit: ingest the user prompt when live=true and capture_user=true.
set -euo pipefail
python3 - <<'PY' >/dev/null 2>&1 || true
import json, os, sys

try:
    data = json.load(sys.stdin)
except Exception:
    sys.exit(0)
if not isinstance(data, dict):
    sys.exit(0)

prompt = data.get("prompt")
if not isinstance(prompt, str) or not prompt.strip():
    sys.exit(0)
text = prompt.strip()[:4000]

cwd = data.get("cwd")
proj_dir = cwd if isinstance(cwd, str) and os.path.isdir(cwd) else os.getcwd()

from positronic_ai.config import load_config
from positronic_ai.ops.ingest import run as ingest_run

cfg = load_config(proj_dir)
if cfg.get("live") is False or cfg.get("capture_user") is not True:
    sys.exit(0)
if not (cfg.get("brains") or {}):
    sys.exit(0)
ingest_run(proj_dir, text, arousal=0.5, dedup=True, role="user")
PY
exit 0
