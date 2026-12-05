#!/usr/bin/env bash
# =====================================================================
# Project Positronic — Polytemporal Cognitive Engram Memory Substrate
# Copyright (C) 2026 Shing Wong. All Rights Reserved.
# =====================================================================
# SPDX-License-Identifier: AGPL-3.0-or-later OR LicenseRef-Commercial
# PreCompact: prune the brain then record a content-carrying consolidation
# marker composed from engram's own anchors + object graph.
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
from positronic_ai.ops.prune import run as prune_run
from positronic_ai.ops.query import run as query_run

cfg = load_config(proj_dir)
if cfg.get("live") is False or not (cfg.get("brains") or {}):
    sys.exit(0)

try:
    prune_run(proj_dir)
except Exception:
    pass

anchors = query_run(
    proj_dir,
    sql="SELECT json_extract(features_json,'$.body_text') t FROM episode WHERE is_anchor=1 AND kind='message' ORDER BY tau DESC LIMIT 4",
)
objs = query_run(
    proj_dir,
    sql="SELECT canonical_name FROM object ORDER BY COALESCE(last_seen_tau,first_seen_tau) DESC LIMIT 8",
)
frags = [r.get("t") for r in (anchors.get("results") or []) if isinstance(r.get("t"), str) and r.get("t").strip()]
names = [r.get("canonical_name") for r in (objs.get("results") or []) if isinstance(r.get("canonical_name"), str) and r.get("canonical_name").strip()]
if not frags:
    marker = "session compacted"
else:
    marker = " | ".join(frags[:4])
    if names:
        marker += " objects: " + ", ".join(names[:8])
    marker = marker[:1000]

if marker:
    consolidate_run(proj_dir, marker, arousal=0.3)
PY
exit 0
