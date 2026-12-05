#!/usr/bin/env bash
# =====================================================================
# Project Positronic — Polytemporal Cognitive Engram Memory Substrate
# Copyright (C) 2026 Shing Wong. All Rights Reserved.
# =====================================================================
# SPDX-License-Identifier: AGPL-3.0-or-later OR LicenseRef-Commercial
# SessionStart (matcher "compact"): reintroduce the brain-first rule after a
# compaction, via hookSpecificOutput.additionalContext. Read-only.
set -euo pipefail
python3 - <<'PY' 2>/dev/null || true
import json, sys

try:
    data = json.load(sys.stdin)
except Exception:
    sys.exit(0)
if isinstance(data, dict) and data.get("source") == "compact":
    print(json.dumps({
        "hookSpecificOutput": {
            "hookEventName": "SessionStart",
            "additionalContext": (
                "Memory rule: query the positronic brain first "
                "(slash /recall, /ask, or: python3 -m positronic_ai recall \"<topic>\" --json) "
                "before answering project questions — do not re-derive from files what "
                "the brain already holds."
            ),
        }
    }))
PY
exit 0
