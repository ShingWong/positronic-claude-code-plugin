#!/usr/bin/env bash
# =====================================================================
# Project Positronic — Polytemporal Cognitive Engram Memory Substrate
# Copyright (C) 2026 Shing Wong. All Rights Reserved.
# =====================================================================
# SPDX-License-Identifier: AGPL-3.0-or-later OR LicenseRef-Commercial
# PostCompact: the real compaction summary is consolidated. When the summary is
# absent, the marker is composed from anchors and objects (not a bare id).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
DIR="$(mktemp -d)"
trap 'rm -rf "$DIR"' EXIT
cd "$DIR"

if ! python3 -c 'import memeng' >/dev/null 2>&1; then
  for _root in "${POSITRONIC_WORKSPACE:-}" "$ROOT/.."; do
    [ -n "$_root" ] || continue
    if [ -d "$_root/positronic-engram/engine/src/memeng" ]; then
      export PYTHONPATH="${PYTHONPATH:-}:$_root/positronic-engram/engine/src"
      break
    fi
  done
fi

python3 -m positronic_ai init --brain kairos --profile balanced --embed lexical >/dev/null 2>&1
python3 -m positronic_ai ingest "decided: ship the prune fix to main on web2" --arousal 1.0 >/dev/null 2>&1

latest_subject() {
  python3 -m positronic_ai query --sql "SELECT subject_norm FROM episode WHERE kind='consolidation' ORDER BY tau DESC LIMIT 1" --json 2>/dev/null \
    | python3 -c "import sys,json; d=json.load(sys.stdin); print(d.get('results',[{}])[0].get('subject_norm',''))"
}

# 1. A real compact summary is stored verbatim.
printf '{"cwd":"%s","compact_summary":"we shipped the parser and closed issue 42"}' "$DIR" | bash "$ROOT/scripts/post_compact.sh"
summary="$(latest_subject)"
case "$summary" in
  *"shipped the parser"*) ;;
  *) echo "FAIL: compact summary not consolidated: $summary" >&2; exit 1 ;;
esac

# 2. No summary: the fallback marker carries anchor text and object names.
printf '{"cwd":"%s"}' "$DIR" | bash "$ROOT/scripts/post_compact.sh"
marker="$(latest_subject)"
if [ -z "$marker" ]; then
  echo "FAIL: no consolidation episode written" >&2
  exit 1
fi
if [ "$marker" = "session compacted" ]; then
  echo "FAIL: marker is the bare id, not composed content" >&2
  exit 1
fi
case "$marker" in
  *"ship the prune fix to main"*) ;;
  *) echo "FAIL: marker lacks anchor body_text: $marker" >&2; exit 1 ;;
esac

echo "post-compact marker OK: $marker"
