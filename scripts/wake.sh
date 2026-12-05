#!/usr/bin/env bash
# =====================================================================
# Project Positronic — Polytemporal Cognitive Engram Memory Substrate
# Copyright (C) 2026 Shing Wong. All Rights Reserved.
# =====================================================================
# SPDX-License-Identifier: AGPL-3.0-or-later OR LicenseRef-Commercial
# SessionStart: wake the brain and emit hookSpecificOutput.additionalContext.
set -euo pipefail
python3 - <<'PY' || printf 'positronic: wake unavailable (brain not seeded or PAI absent)\n'
import json, os, sys

try:
    data = json.load(sys.stdin)
except Exception:
    data = {}
if not isinstance(data, dict):
    data = {}

cwd = data.get("cwd")
proj_dir = cwd if isinstance(cwd, str) and os.path.isdir(cwd) else os.getcwd()

try:
    from positronic_ai.ops.wake import run as wake_run
    out = wake_run(proj_dir)
except Exception:
    print("positronic: wake unavailable (brain not seeded or PAI absent)")
    sys.exit(0)

brief = out.get("brief") if isinstance(out, dict) else None
ctx = brief if isinstance(brief, str) and brief.strip() else json.dumps(out, default=str)
print(json.dumps({
    "hookSpecificOutput": {
        "hookEventName": "SessionStart",
        "additionalContext": f"positronic brief:\n{ctx}",
    }
}))
PY
exit 0
