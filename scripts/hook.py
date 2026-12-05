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
"""Claude Code lifecycle hook runtime — a thin adapter over positronic_ai.

One process handles every hook event. Each handler reads the hook payload,
resolves the project root, and delegates the memory work to PAI. Hooks must
never block Claude Code: every failure is swallowed and exits 0.

Events handled:

  session-start    read-only wake brief + the post-compaction rule
  user-prompt      ingest the submitted prompt (deduped, capture_user only)
  pre-compact      prune in a detached worker; emit compaction instructions
  post-compact     consolidate the real compact summary (or a composed marker)
  stop             ingest the final assistant message (deduped)
  subagent-stop    ingest the subagent's final message
  remind           compatibility shim for the old compact reminder
"""

# ruff: noqa: BLE001, S110  (hooks must fail open on every error)
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import tempfile
from collections.abc import Callable
from pathlib import Path
from typing import Any

LIVE_INGEST_CHAR_CAP = 4000
CONSOLIDATE_CHAR_CAP = 4000
DEFAULT_PAI_TIMEOUT_MS = 15000

POST_COMPACTION_REMINDER = (
    "Memory rule (post-compaction): conversation context was compacted. "
    'Query the positronic brain first (python3 -m positronic_ai recall "<topic>" '
    '--consolidation only --json, recall "<topic>" --json, or ask "<object>" --json) '
    "before re-deriving project context from files."
)

COMPACTION_INSTRUCTIONS = (
    "Positronic memory is active for this project. Preserve these facts in the "
    "compressed summary:\n"
    "- The path to the project's .positronic/ brain and its brain name, if known.\n"
    "- The positronic-first rule: query the brain with "
    '`python3 -m positronic_ai recall "<topic>" --json` before re-deriving context.\n'
    "- Recent decisions, unresolved tasks, important file paths, and user constraints.\n"
    "- Open questions and the next concrete step.\n"
    "Summarize only what is present in the conversation. Do not invent memories."
)

ANCHORS_SQL = (
    "SELECT json_extract(features_json,'$.body_text') t FROM episode "
    "WHERE is_anchor=1 AND kind='message' ORDER BY tau DESC LIMIT 4"
)
OBJECTS_SQL = (
    "SELECT canonical_name FROM object "
    "ORDER BY COALESCE(last_seen_tau,first_seen_tau) DESC LIMIT 8"
)

Deps = dict[str, Callable[..., Any]]


# ---------------------------------------------------------------------------
# Input and path helpers
# ---------------------------------------------------------------------------


def read_payload(stream: Any = None) -> dict[str, Any]:
    """Read the hook JSON payload. Return {} on empty or malformed input."""
    try:
        data = json.load(stream if stream is not None else sys.stdin)
    except Exception:
        return {}
    return data if isinstance(data, dict) else {}


def normalize_dir(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    value = value.strip()
    if not value:
        return None
    try:
        return str(Path(value).expanduser().resolve())
    except Exception:
        return None


def is_noise_dir(path: str, env: dict[str, str] | None = None) -> bool:
    """True for host roots that are never a project workspace."""
    env = env if env is not None else os.environ
    resolved = normalize_dir(path)
    if not resolved:
        return True
    if resolved == os.path.sep:
        return True
    home = normalize_dir(env.get("HOME") or str(Path.home()))
    if home and resolved == home:
        return True
    tmp = normalize_dir(env.get("TMPDIR") or tempfile.gettempdir())
    return bool(tmp and resolved == tmp)


def read_project_config_file(env: dict[str, str] | None = None) -> str | None:
    """First non-comment line of ~/.config/positronic/project, if present."""
    env = env if env is not None else os.environ
    home = env.get("HOME") or str(Path.home())
    path = Path(home) / ".config" / "positronic" / "project"
    try:
        for raw_line in path.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#"):
                continue
            return normalize_dir(line)
    except Exception:
        return None
    return None


def resolve_project_root(
    payload: dict[str, Any], env: dict[str, str] | None = None
) -> str | None:
    """Resolve the project root in AGY-compatible priority order."""
    env = env if env is not None else os.environ

    cwd = normalize_dir(payload.get("cwd"))
    if cwd and not is_noise_dir(cwd, env) and Path(cwd).is_dir():
        return cwd

    workspace_paths = payload.get("workspace_paths") or payload.get("workspacePaths") or []
    if isinstance(workspace_paths, list):
        for candidate in workspace_paths:
            resolved = normalize_dir(candidate)
            if resolved and not is_noise_dir(resolved, env) and Path(resolved).is_dir():
                return resolved

    env_root = normalize_dir(env.get("POSITRONIC_PROJECT_DIR"))
    if env_root and Path(env_root).is_dir():
        return env_root

    config_root = read_project_config_file(env)
    if config_root and Path(config_root).is_dir():
        return config_root

    if cwd and Path(cwd).is_dir():
        return cwd
    return None


# ---------------------------------------------------------------------------
# State
# ---------------------------------------------------------------------------


def digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def state_dir(env: dict[str, str] | None = None) -> Path:
    env = env if env is not None else os.environ
    cache = env.get("POSITRONIC_CACHE_DIR")
    if cache:
        base = Path(cache)
    else:
        base = Path(env.get("HOME") or Path.home()) / ".cache" / "positronic"
    return base / "claude-code" / "state"


def state_file(session_id: str, directory: Path | None = None) -> Path:
    directory = directory or state_dir()
    return directory / f"{digest(session_id or 'default')}.json"


def load_state(session_id: str, directory: Path | None = None) -> dict[str, Any]:
    try:
        data = json.loads(state_file(session_id, directory).read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def save_state(
    session_id: str, state: dict[str, Any], directory: Path | None = None
) -> None:
    path = state_file(session_id, directory)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(state, indent=2, sort_keys=True) + "\n"
        tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
        tmp.write_text(payload, encoding="utf-8")
        os.replace(tmp, path)
    except Exception:
        # State persistence must never block a Claude Code hook.
        pass


# ---------------------------------------------------------------------------
# PAI delegation
# ---------------------------------------------------------------------------


def _load_config(root: str) -> dict[str, Any]:
    from positronic_ai.config import load_config

    return load_config(root)


def _wake_run(root: str) -> dict[str, Any]:
    from positronic_ai.ops.wake import run

    return run(root)


def _ingest_run(
    root: str, text: str, *, arousal: float, role: str, dedup: bool
) -> dict[str, Any]:
    from positronic_ai.ops.ingest import run

    return run(root, text, arousal=arousal, role=role, dedup=dedup)


def _consolidate_run(root: str, text: str, *, arousal: float) -> dict[str, Any]:
    from positronic_ai.ops.consolidate import run

    return run(root, text, arousal=arousal)


def _prune_run(root: str) -> dict[str, Any]:
    from positronic_ai.ops.prune import run

    return run(root)


def _query_run(root: str, *, sql: str) -> dict[str, Any]:
    from positronic_ai.ops.query import run

    return run(root, sql=sql)


def _spawn_prune_worker(root: str, session_id: str) -> None:
    worker = Path(__file__).with_name("compact-worker.py")
    if not worker.is_file():
        return
    subprocess.Popen(
        [sys.executable, str(worker), "--cwd", root, "--session-id", session_id],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
        close_fds=True,
    )


def _deps(deps: Deps | None) -> Deps:
    base: Deps = {
        "load_config": _load_config,
        "wake": _wake_run,
        "ingest": _ingest_run,
        "consolidate": _consolidate_run,
        "prune": _prune_run,
        "query": _query_run,
        "spawn_prune_worker": _spawn_prune_worker,
        "state_dir": state_dir,
    }
    if deps:
        base.update(deps)
    return base


def _ok(result: Any) -> bool:
    return not (isinstance(result, dict) and result.get("ok") is False)


def _brain_flags(root: str, deps: Deps) -> dict[str, Any] | None:
    """Return live/capture_user/brains for the project, or None if unreadable."""
    try:
        cfg = deps["load_config"](root)
    except Exception:
        return None
    if not isinstance(cfg, dict):
        return None
    return {
        "live": cfg.get("live") is not False,
        "capture_user": cfg.get("capture_user") is True,
        "brains": cfg.get("brains") or {},
    }


def _active(root: str, deps: Deps) -> dict[str, Any] | None:
    flags = _brain_flags(root, deps)
    if not flags or not flags["live"] or not flags["brains"]:
        return None
    return flags


def _session_id(payload: dict[str, Any], root: str) -> str:
    value = payload.get("session_id") or payload.get("sessionId")
    if isinstance(value, str) and value.strip():
        return value.strip()
    return f"default:{root}"


def _text(value: Any) -> str:
    return value.strip() if isinstance(value, str) else ""


# ---------------------------------------------------------------------------
# Compaction marker
# ---------------------------------------------------------------------------


def compose_consolidation_marker(root: str, deps: Deps) -> str:
    fragments: list[str] = []
    names: list[str] = []
    try:
        anchors = deps["query"](root, sql=ANCHORS_SQL) or {}
        for row in anchors.get("results") or []:
            value = row.get("t") if isinstance(row, dict) else None
            if isinstance(value, str) and value.strip():
                fragments.append(" ".join(value.split()))
    except Exception:
        pass
    try:
        objects = deps["query"](root, sql=OBJECTS_SQL) or {}
        for row in objects.get("results") or []:
            value = row.get("canonical_name") if isinstance(row, dict) else None
            if isinstance(value, str) and value.strip():
                names.append(value.strip())
    except Exception:
        pass

    if not fragments:
        return "session compacted"
    marker = " | ".join(fragments[:4])
    if names:
        marker += " objects: " + ", ".join(names[:8])
    return marker[:1000]


# ---------------------------------------------------------------------------
# Event handlers
# ---------------------------------------------------------------------------


def handle_session_start(payload: dict[str, Any], deps: Deps | None = None) -> dict[str, Any]:
    d = _deps(deps)
    root = resolve_project_root(payload)
    flags = _brain_flags(root, d) if root else None
    if not root or not flags or not flags["brains"]:
        return {}

    parts: list[str] = []
    try:
        wake = d["wake"](root) or {}
        brief = _text(wake.get("brief")) if isinstance(wake, dict) else ""
        if brief and not brief.startswith("(no brain"):
            parts.append(f"positronic brief:\n{brief}")
    except Exception:
        pass

    if str(payload.get("source") or "").strip() == "compact":
        parts.append(POST_COMPACTION_REMINDER)

    if not parts:
        return {}
    return {
        "hookSpecificOutput": {
            "hookEventName": "SessionStart",
            "additionalContext": "\n\n".join(parts),
        }
    }


def handle_user_prompt(payload: dict[str, Any], deps: Deps | None = None) -> dict[str, Any]:
    d = _deps(deps)
    root = resolve_project_root(payload)
    if not root:
        return {}
    flags = _active(root, d)
    if not flags or not flags["capture_user"]:
        return {}

    text = _text(payload.get("prompt"))
    if not text:
        return {}

    session_id = _session_id(payload, root)
    directory = d["state_dir"]()
    state = load_state(session_id, directory)
    text_hash = digest(text)
    if state.get("last_user_prompt_hash") == text_hash:
        return {}

    try:
        result = d["ingest"](
            root,
            text[:LIVE_INGEST_CHAR_CAP],
            arousal=0.5,
            role="user",
            dedup=True,
        )
    except Exception:
        return {}

    if _ok(result):
        state["last_user_prompt_hash"] = text_hash
        save_state(session_id, state, directory)
    return {}


def handle_pre_compact(payload: dict[str, Any], deps: Deps | None = None) -> str | None:
    d = _deps(deps)
    root = resolve_project_root(payload)
    if not root or not _active(root, d):
        return None

    try:
        d["spawn_prune_worker"](root, _session_id(payload, root))
    except Exception:
        pass
    return COMPACTION_INSTRUCTIONS


def handle_post_compact(payload: dict[str, Any], deps: Deps | None = None) -> dict[str, Any]:
    d = _deps(deps)
    root = resolve_project_root(payload)
    if not root or not _active(root, d):
        return {}

    summary = _text(payload.get("compact_summary"))
    if not summary:
        summary = compose_consolidation_marker(root, d)
    if not summary:
        summary = "session compacted"

    try:
        d["consolidate"](
            root,
            summary[:CONSOLIDATE_CHAR_CAP],
            arousal=0.3,
        )
    except Exception:
        pass
    return {}


def handle_stop(payload: dict[str, Any], deps: Deps | None = None) -> dict[str, Any]:
    d = _deps(deps)
    if payload.get("stop_hook_active") is True:
        return {}
    root = resolve_project_root(payload)
    if not root or not _active(root, d):
        return {}

    text = _text(payload.get("last_assistant_message"))
    session_id = _session_id(payload, root)
    directory = d["state_dir"]()
    state = load_state(session_id, directory)

    if not text:
        try:
            d["consolidate"](root, "turn boundary", arousal=0.2)
        except Exception:
            pass
        return {}

    text_hash = digest(text)
    if state.get("last_assistant_hash") == text_hash:
        return {}

    try:
        result = d["ingest"](
            root,
            text[:LIVE_INGEST_CHAR_CAP],
            arousal=0.5,
            role="assistant",
            dedup=True,
        )
    except Exception:
        return {}

    if _ok(result):
        state["last_assistant_hash"] = text_hash
        save_state(session_id, state, directory)
    return {}


def handle_subagent_stop(payload: dict[str, Any], deps: Deps | None = None) -> dict[str, Any]:
    d = _deps(deps)
    root = resolve_project_root(payload)
    if not root or not _active(root, d):
        return {}

    text = _text(payload.get("last_assistant_message"))
    if not text:
        return {}

    agent_type = _text(payload.get("agent_type")) or "subagent"
    agent_id = _text(payload.get("agent_id")) or agent_type
    session_id = _session_id(payload, root)
    directory = d["state_dir"]()
    state = load_state(session_id, directory)
    hashes = state.get("subagent_hashes")
    if not isinstance(hashes, dict):
        hashes = {}

    text_hash = digest(text)
    if hashes.get(agent_id) == text_hash:
        return {}

    try:
        result = d["ingest"](
            root,
            f"[{agent_type}] {text}"[:LIVE_INGEST_CHAR_CAP],
            arousal=0.4,
            role="assistant",
            dedup=True,
        )
    except Exception:
        return {}

    if _ok(result):
        hashes[agent_id] = text_hash
        state["subagent_hashes"] = hashes
        save_state(session_id, state, directory)
    return {}


def handle_remind(payload: dict[str, Any], deps: Deps | None = None) -> dict[str, Any]:
    if str(payload.get("source") or "").strip() != "compact":
        return {}
    return {
        "hookSpecificOutput": {
            "hookEventName": "SessionStart",
            "additionalContext": POST_COMPACTION_REMINDER,
        }
    }


HANDLERS: dict[str, Callable[[dict[str, Any], Deps | None], Any]] = {
    "session-start": handle_session_start,
    "user-prompt": handle_user_prompt,
    "pre-compact": handle_pre_compact,
    "post-compact": handle_post_compact,
    "stop": handle_stop,
    "subagent-stop": handle_subagent_stop,
    "remind": handle_remind,
}


def emit(result: Any) -> None:
    """Write a handler result: strings verbatim, mappings as JSON, else nothing."""
    try:
        if isinstance(result, str):
            if result:
                print(result)
        elif isinstance(result, dict) and result:
            print(json.dumps(result))
    except Exception:
        pass


def run(event: str, payload: dict[str, Any], deps: Deps | None = None) -> Any:
    handler = HANDLERS.get(event)
    if handler is None:
        return {}
    return handler(payload, deps)


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    event = argv[0] if argv else ""
    try:
        emit(run(event, read_payload()))
    except Exception:
        # Hooks fail open. Claude Code is never blocked by memory.
        pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
