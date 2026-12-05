#!/usr/bin/env python3
# =====================================================================
# Project Positronic — Polytemporal Cognitive Engram Memory Substrate
# Copyright (C) 2026 Shing Wong. All Rights Reserved.
# =====================================================================
# This program is DUAL-LICENSED. You may redistribute and/or modify it
# under the terms of the GNU Affero General Public License as published by the
# Free Software Foundation, either version 3 of the License, or (at your
# option) any later version.
#
# Alternatively, commercial entities, multi-tenant instances, and Managed
# Service Providers (MSPs) may utilize this program under a separate,
# proprietary Commercial License Waiver issued directly by the copyright
# holder, completely exempt from the network-use copyleft restrictions of
# the AGPLv3 Section 13.
#
# This program is distributed in the hope that it will be useful, but
# WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the GNU
# Affero General Public License for more details.
#
# You should have received a copy of the GNU Affero General Public License
# along with this program. If not, see <https://gnu.org>.
# =====================================================================
"""Detached prune worker for the Claude Code plugin.

`PreCompact` spawns this process so slow pruning never delays compaction.
It logs one line per run to ~/.cache/positronic/prune.log and always exits 0.
"""

# ruff: noqa: BLE001, S110  (a background worker must never crash the hook)
from __future__ import annotations

import sys
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from hook import _brain_flags, _deps


def parse_args(argv: list[str]) -> dict[str, str]:
    parsed: dict[str, str] = {}
    index = 0
    while index < len(argv):
        flag = argv[index]
        if flag in ("--cwd", "--session-id", "--log-path") and index + 1 < len(argv):
            parsed[flag[2:].replace("-", "_")] = argv[index + 1]
            index += 2
            continue
        index += 1
    return parsed


def prune_log_path(cwd: str | None = None) -> Path:
    # Keep one log per user, matching the AGY adapter.
    return Path.home() / ".cache" / "positronic" / "prune.log"


def append_log(message: str, path: Path | None = None) -> None:
    path = path or prune_log_path()
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(timezone.utc).isoformat()
        with path.open("a", encoding="utf-8") as handle:
            handle.write(f"[{stamp}] {message}\n")
    except Exception:
        pass


def run_prune(
    cwd: str | None,
    session_id: str | None = None,
    log_path: Path | None = None,
    *,
    deps: dict[str, Callable[..., Any]] | None = None,
    prune: Callable[..., Any] | None = None,
) -> dict[str, Any]:
    """Prune the project brain once. Returns a small status mapping."""
    label = f" session={session_id}" if session_id else ""
    if not cwd:
        append_log(f"skip: no cwd{label}", log_path)
        return {"pruned": False, "reason": "no cwd"}

    d = _deps(deps)
    prune_fn = prune or d["prune"]
    flags = _brain_flags(cwd, d)
    if not flags or not flags["live"] or not flags["brains"]:
        append_log(f"skip: inactive or uninitialized{label}", log_path)
        return {"pruned": False, "reason": "inactive"}

    try:
        result = prune_fn(cwd) or {}
    except Exception as exc:
        append_log(f"prune failed{label} error={exc}", log_path)
        return {"pruned": False, "reason": "error"}

    append_log(f"prune ok{label} result={result}", log_path)
    return {"pruned": True, "result": result}


def main(argv: list[str] | None = None) -> int:
    args = parse_args(list(sys.argv[1:] if argv is None else argv))
    log_path = Path(args["log_path"]) if args.get("log_path") else None
    try:
        run_prune(args.get("cwd"), args.get("session_id"), log_path)
    except Exception as exc:
        append_log(f"compact-worker error: {exc}", log_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
