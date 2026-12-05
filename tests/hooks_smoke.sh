#!/usr/bin/env bash
# =====================================================================
# Project Positronic — Polytemporal Cognitive Engram Memory Substrate
# Copyright (C) 2026 Shing Wong. All Rights Reserved.
# =====================================================================
# SPDX-License-Identifier: AGPL-3.0-or-later OR LicenseRef-Commercial
# Smoke-test every Claude Code hook entry point. The hooks fail open, so this
# test asserts exit 0, valid JSON where output is expected, and the manifest.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

export HOME="$TMP/home"
export POSITRONIC_CACHE_DIR="$TMP/cache"
export POSITRONIC_PYTHON="${POSITRONIC_PYTHON:-python3}"
mkdir -p "$HOME"
PROJECT="$TMP/project"
mkdir -p "$PROJECT/.positronic"
cat > "$PROJECT/.positronic/config.json" <<'JSON'
{
  "brains": {"test": {"profile": "balanced", "embed": "lexical"}},
  "live": true,
  "capture_user": true
}
JSON

run_hook() {
  local script="$1" payload="$2"
  ( cd "$PROJECT" && printf '%s' "$payload" | bash "$ROOT/scripts/$script" >"$TMP/out" 2>"$TMP/err" )
}

# Every hook exits 0 even when PAI or a brain database is absent.
run_hook wake.sh '{"session_id":"s1","source":"startup","cwd":"'"$PROJECT"'"}'
run_hook ingest.sh '{"session_id":"s1","prompt":"hello memory","cwd":"'"$PROJECT"'"}'
run_hook compact.sh '{"session_id":"s1","trigger":"manual","cwd":"'"$PROJECT"'"}'
run_hook post_compact.sh '{"session_id":"s1","compact_summary":"test summary","cwd":"'"$PROJECT"'"}'
run_hook stop.sh '{"session_id":"s1","last_assistant_message":"done","cwd":"'"$PROJECT"'"}'
run_hook subagent_stop.sh '{"session_id":"s1","agent_type":"Explore","agent_id":"a1","last_assistant_message":"found","cwd":"'"$PROJECT"'"}'

# PreCompact prints plain-text instructions (used as compaction guidance).
run_hook compact.sh '{"session_id":"s1","cwd":"'"$PROJECT"'"}'
grep -q "positronic-first" "$TMP/out"

# remind.sh is silent unless source=compact, then emits valid JSON.
run_hook remind.sh '{"source":"startup"}'
[ ! -s "$TMP/out" ]
run_hook remind.sh '{"source":"compact"}'
python3 -c "import json,sys; d=json.load(open('$TMP/out')); assert 'additionalContext' in d['hookSpecificOutput']"

# Manifest sanity: new hooks are present and the JSON parses.
python3 - "$ROOT/hooks/hooks.json" <<'PY'
import json, sys
hooks = json.load(open(sys.argv[1]))["hooks"]
for name in ("SessionStart", "UserPromptSubmit", "PreCompact", "PostCompact", "Stop", "SubagentStop"):
    assert name in hooks, name
PY
python3 -m json.tool "$ROOT/.claude-plugin/plugin.json" >/dev/null
python3 -m json.tool "$ROOT/.claude-plugin/marketplace.json" >/dev/null

echo "hooks smoke OK"
