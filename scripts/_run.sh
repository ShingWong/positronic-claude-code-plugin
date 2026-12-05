#!/usr/bin/env bash
# =====================================================================
# Project Positronic — Polytemporal Cognitive Engram Memory Substrate
# Copyright (C) 2026 Shing Wong. All Rights Reserved.
# =====================================================================
# SPDX-License-Identifier: AGPL-3.0-or-later OR LicenseRef-Commercial
# Resolve Python, then run the shared hook runtime. Fails open: if no Python
# is available the hook exits 0 so Claude Code is never blocked.
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

resolve_python() {
  if [ -n "${POSITRONIC_PYTHON:-}" ]; then
    printf '%s\n' "$POSITRONIC_PYTHON"
    return 0
  fi
  if [ -x "$HOME/.local/share/positronic/venv/bin/python3" ]; then
    printf '%s\n' "$HOME/.local/share/positronic/venv/bin/python3"
    return 0
  fi
  if command -v python3 >/dev/null 2>&1; then
    command -v python3
    return 0
  fi
  return 1
}

if ! PYTHON_BIN="$(resolve_python)"; then
  exit 0
fi

exec "$PYTHON_BIN" "$HERE/hook.py" "$@"
