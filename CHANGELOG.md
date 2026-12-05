<!-- SPDX-License-Identifier: AGPL-3.0-or-later OR LicenseRef-Commercial -->
<!-- Copyright (C) 2026 Shing Wong -->

# Changelog

## 0.2.0 — 2026-12-05

Major update aligning the Claude Code adapter with the AGY adapter.

### Added

- `PostCompact` hook: stores the real Claude Code compaction summary, with an
  anchor/object marker fallback. This replaces the pre-compaction marker.
- Shared Python hook runtime (`scripts/hook.py`) with injected dependencies and
  unit tests.
- Session state (`~/.cache/positronic/claude-code/state`) for prompt, assistant,
  and subagent deduplication. State stores hashes and cursors only.
- Detached prune worker (`scripts/compact-worker.py`) that logs to
  `~/.cache/positronic/prune.log`.
- `PreCompact` compaction instructions that tell the summarizer which memory
  facts to preserve.
- Synchronous capture hooks, so one-shot `claude -p` runs still ingest their
  final assistant message. Only pruning runs in a detached worker.
- Curated skill catalog: `memory`, `recall`, `ask`, `consolidate`, and `prune`.
- Bundled `bin/positronic` CLI wrapper.
- `marketplace.json` for Claude Code plugin distribution.
- `docs/commands.md`, `CHANGELOG.md`, and CI coverage for unit and shell tests.

### Changed

- Project root and Python resolution now match the AGY adapter, including
  noise-directory rejection, `POSITRONIC_PROJECT_DIR`, and
  `~/.config/positronic/project`.
- `Stop` prefers `last_assistant_message` and skips when `stop_hook_active`.
- `SessionStart` emits the post-compaction reminder when `source=compact`.
- The installer creates a dedicated venv, verifies PAI, validates the bundle,
  and supports `--marketplace`, `--project`, and `--uninstall`.
- Version bumped to 0.2.0.

### Removed

- Flat `commands/*.md` files; skills replace them under `/positronic:<name>`.
- Inline Python in each shell hook; one shared runtime replaces it.
