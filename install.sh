#!/usr/bin/env bash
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
#
# One-line installer for the positronic Claude Code plugin.
#
# Usage:
#   curl -fsSL https://raw.githubusercontent.com/ShingWong/positronic-claude-code-plugin/main/install.sh | bash
#   curl -fsSL .../install.sh | bash -s -- --marketplace
#   curl -fsSL .../install.sh | bash -s -- --project
#   POSITRONIC_PLUGIN_ROOT="$PWD" bash install.sh
#   bash install.sh --uninstall
#
# Idempotent and non-interactive: safe to run repeatedly.
set -euo pipefail

PLUGIN_REPO="${POSITRONIC_CLAUDE_REPO:-https://github.com/ShingWong/positronic-claude-code-plugin.git}"
PLUGIN_BRANCH="${POSITRONIC_CLAUDE_BRANCH:-main}"
PAI_URL="${POSITRONIC_PAI_URL:-git+https://github.com/ShingWong/positronic-agent-interface.git}"
INSTALL_ROOT="${POSITRONIC_HOME:-$HOME/.local/share/positronic}"
PLUGIN_DIR="${POSITRONIC_PLUGIN_ROOT:-$INSTALL_ROOT/claude-code-plugin}"
VENV_DIR="$INSTALL_ROOT/venv"
MARKETPLACE="positronic"
PLUGIN_ID="positronic@positronic"

MODE="link"
UNINSTALL=0
for arg in "$@"; do
  case "$arg" in
    --global|--link) MODE="link" ;;
    --marketplace) MODE="marketplace" ;;
    --project) MODE="project" ;;
    --uninstall) UNINSTALL=1 ;;
    --help|-h)
      cat <<'HELP'
Usage: install.sh [--global|--marketplace|--project] [--uninstall]
  --global       Link the plugin into ~/.claude/skills/positronic (default)
  --marketplace  Install as a user-scope marketplace plugin
  --project      Install as a project-scope marketplace plugin in the current repo
  --uninstall    Remove the global link and user-scope plugin install
Environment overrides:
  POSITRONIC_PLUGIN_ROOT  Use an existing local plugin checkout instead of cloning
  POSITRONIC_HOME         Base install directory (default: ~/.local/share/positronic)
  POSITRONIC_PYTHON       Explicit Python executable for positronic_ai
HELP
      exit 0
      ;;
    *)
      echo "positronic: unknown option: $arg (use --help)" >&2
      exit 1
      ;;
  esac
done

have() { command -v "$1" >/dev/null 2>&1; }
log() { printf '[positronic] %s\n' "$*"; }
warn() { printf '[positronic] warning: %s\n' "$*" >&2; }
die() { printf '[positronic] error: %s\n' "$*" >&2; exit 1; }

resolve_python() {
  if [ -n "${POSITRONIC_PYTHON:-}" ]; then
    printf '%s\n' "$POSITRONIC_PYTHON"
    return 0
  fi
  if [ -x "$VENV_DIR/bin/python3" ]; then
    printf '%s\n' "$VENV_DIR/bin/python3"
    return 0
  fi
  if command -v python3 >/dev/null 2>&1; then
    command -v python3
    return 0
  fi
  return 1
}

LINK_PATH="$HOME/.claude/skills/positronic"

if [ "$UNINSTALL" = "1" ]; then
  if [ -L "$LINK_PATH" ]; then
    rm "$LINK_PATH"
    log "Removed $LINK_PATH"
  fi
  if have claude; then
    claude plugin uninstall "$PLUGIN_ID" --scope user >/dev/null 2>&1 || true
    claude plugin marketplace remove "$MARKETPLACE" >/dev/null 2>&1 || true
    log "Removed any user-scope marketplace install"
  fi
  exit 0
fi

# Step 1: fetch or update the plugin source unless a checkout was supplied.
if [ -z "${POSITRONIC_PLUGIN_ROOT:-}" ]; then
  have git || die "git not found"
  mkdir -p "$INSTALL_ROOT"
  if [ -d "$PLUGIN_DIR/.git" ]; then
    log "Updating plugin checkout at $PLUGIN_DIR ($PLUGIN_BRANCH)..."
    git -C "$PLUGIN_DIR" fetch origin "$PLUGIN_BRANCH" --depth 1 2>&1 | tail -n 5 || true
    git -C "$PLUGIN_DIR" checkout "$PLUGIN_BRANCH" 2>&1 | tail -n 5 \
      || git -C "$PLUGIN_DIR" checkout -B "$PLUGIN_BRANCH" "origin/$PLUGIN_BRANCH" 2>&1 | tail -n 5 \
      || true
    git -C "$PLUGIN_DIR" pull --ff-only 2>&1 | tail -n 5 || warn "git pull failed; keeping existing checkout"
  else
    log "Cloning positronic-claude-code-plugin ($PLUGIN_BRANCH) into $PLUGIN_DIR..."
    rm -rf "$PLUGIN_DIR"
    git clone --depth 1 --branch "$PLUGIN_BRANCH" "$PLUGIN_REPO" "$PLUGIN_DIR" 2>&1 | tail -n 5
  fi
fi

[ -f "$PLUGIN_DIR/.claude-plugin/plugin.json" ] \
  || die "missing $PLUGIN_DIR/.claude-plugin/plugin.json"
[ -f "$PLUGIN_DIR/hooks/hooks.json" ] || die "missing $PLUGIN_DIR/hooks/hooks.json"

# Step 2: install PAI into a dedicated venv when possible, then verify.
PYTHON_BIN="$(resolve_python)" || die "python3 not found"
if ! "$PYTHON_BIN" -m positronic_ai info --json >/dev/null 2>&1; then
  log "Installing positronic-agent-interface (best-effort)..."
  if [ ! -x "$VENV_DIR/bin/python3" ] && command -v python3 >/dev/null 2>&1; then
    python3 -m venv "$VENV_DIR" >/dev/null 2>&1 || warn "venv creation failed; falling back to system Python"
  fi
  if [ -x "$VENV_DIR/bin/python3" ]; then
    "$VENV_DIR/bin/python3" -m pip install -q "$PAI_URL" 2>/dev/null \
      || warn "could not install PAI into $VENV_DIR"
    PYTHON_BIN="$VENV_DIR/bin/python3"
  fi
  if ! "$PYTHON_BIN" -m positronic_ai info --json >/dev/null 2>&1; then
    "$PYTHON_BIN" -m pip install -q --user "$PAI_URL" 2>/dev/null \
      || "$PYTHON_BIN" -m pip install -q --break-system-packages "$PAI_URL" 2>/dev/null \
      || warn "could not auto-install PAI; install it manually with pip"
  fi
fi

if "$PYTHON_BIN" -m positronic_ai info --json >/dev/null 2>&1; then
  log "PAI verified with $PYTHON_BIN"
else
  warn "positronic_ai is not callable with $PYTHON_BIN; hooks will fail open until it is installed"
fi

chmod +x "$PLUGIN_DIR"/scripts/*.sh "$PLUGIN_DIR"/scripts/*.py "$PLUGIN_DIR"/bin/positronic 2>/dev/null || true

# Step 3: install the plugin in the selected mode.
if [ "$MODE" = "marketplace" ] || [ "$MODE" = "project" ]; then
  have claude || die "claude CLI not found; use --global for the skills-directory link"
  SCOPE_FLAG=""
  if [ "$MODE" = "project" ]; then
    SCOPE_FLAG="--scope project"
  fi
  # A skills-directory copy with the same plugin name shadows, or is shadowed
  # by, the marketplace install. Remove it to keep exactly one active copy.
  if [ -L "$LINK_PATH" ]; then
    rm "$LINK_PATH"
    log "Removed skills-directory link to avoid a duplicate plugin name"
  fi
  # shellcheck disable=SC2086  # SCOPE_FLAG is a deliberate two-word flag pair
  claude plugin marketplace add "$PLUGIN_DIR" $SCOPE_FLAG 2>&1 | tail -n 5
  # shellcheck disable=SC2086
  claude plugin install "$PLUGIN_ID" $SCOPE_FLAG 2>&1 | tail -n 8
  log "Installed $PLUGIN_ID ($MODE scope)"
else
  mkdir -p "$(dirname "$LINK_PATH")"
  if [ -e "$LINK_PATH" ] && [ ! -L "$LINK_PATH" ]; then
    die "$LINK_PATH exists and is not a symlink; move or remove it before reinstalling"
  fi
  ln -sfn "$PLUGIN_DIR" "$LINK_PATH"
  log "Linked plugin -> $LINK_PATH"
fi

# Step 4: validate the bundle when the Claude CLI is present.
if have claude; then
  if claude plugin validate "$PLUGIN_DIR" >/dev/null 2>&1; then
    log "claude plugin validate passed"
  else
    warn "claude plugin validate reported issues (run: claude plugin validate $PLUGIN_DIR)"
  fi
fi

cat <<EOF

Done. Next steps in any project workspace:
  "$PLUGIN_DIR/bin/positronic" init --brain kairos --profile balanced --embed lexical
  "$PLUGIN_DIR/bin/positronic" stats --json

Restart Claude Code or run /reload-plugins.
EOF
