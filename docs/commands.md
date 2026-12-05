<!-- SPDX-License-Identifier: AGPL-3.0-or-later OR LicenseRef-Commercial -->
<!-- Copyright (C) 2026 Shing Wong -->

# Positronic Commands & Skills Reference (Claude Code)

`positronic-claude-code-plugin` is a thin adapter over `positronic_ai`
(`positronic-agent-interface`). Retrieval and compaction actions ship as Claude
Code skills. Setup and administrative actions run through the bundled
`bin/positronic` CLI wrapper.

## Bundled skills (5-skill catalog budget)

| Skill | Purpose | Underlying PAI command |
| --- | --- | --- |
| `memory` (auto-discovered) | Positronic-first guidance for retrieving prior context before scanning files | `recall`, `ask`, `query` |
| `/positronic:recall` | Fuzzy recall across federated brains (`--consolidation only\|first`, `--k`, `--context`) | `python3 -m positronic_ai recall "<topic>" --json` |
| `/positronic:ask` | Full polytemporal dossier ordered by `tau` and `wall` | `python3 -m positronic_ai ask "<object>" --json` |
| `/positronic:consolidate` | Write a `kind='consolidation'` milestone summary | `python3 -m positronic_ai consolidate "<summary>" --arousal 0.4 --json` |
| `/positronic:prune` | Run `tau`-decay pruning per the retention profile | `python3 -m positronic_ai prune --json` |

## CLI reference (`positronic <verb>`)

`bin/positronic` forwards every verb to `<python> -m positronic_ai`:

| Command | Description | Example |
| --- | --- | --- |
| `positronic init` | Create or configure a local brain under `.positronic/` | `positronic init --brain kairos --profile balanced --embed lexical --json` |
| `positronic info` | Show version, `engram_tag`, brains, and embedding tiers | `positronic info --json` |
| `positronic stats` | Show episode counts and profiles per brain | `positronic stats --brain kairos --json` |
| `positronic config` | Read or update retention profile, embed tier, or live mode | `positronic config profile archival --brain kairos --confirm --json` |
| `positronic recall` | Fused recall across federated brains | `positronic recall "compaction worker" --consolidation only --json` |
| `positronic ask` | Full entity dossier with all `tau`-ordered sightings | `positronic ask "positronic-claude-code-plugin" --json` |
| `positronic query` | FTS5+RRF search, read-only `--sql`, `--anchors`, `--objects`, `--sightings` | `positronic query --anchors --brain kairos --json` |
| `positronic ingest` | Manually ingest a note | `positronic ingest "shipped v0.2.0" --arousal 0.5 --json` |
| `positronic prune` | Run `tau`-decay pruning | `positronic prune --json` |
| `positronic consolidate` | Record a consolidation summary | `positronic consolidate "Phase 3 complete" --arousal 0.4 --json` |
| `positronic wake` | Print the startup orientation brief | `positronic wake --json` |
| `positronic brain-test` | Probe encode and recall latency | `positronic brain-test --k 3 --json` |
| `positronic llm-stat` | Check BGE-M3 and llama embedding tier health | `positronic llm-stat --json` |
| `positronic llm-setup` | Show setup instructions for embedding tiers | `positronic llm-setup --tier 3 --json` |
| `positronic update` | Check or run background updates | `positronic update --check --json` |
| `positronic delete` | Delete a brain and its SQLite store | `positronic delete --brain scratch --force` |

## Runtime behavior

### Python resolution

1. `POSITRONIC_PYTHON`
2. `~/.local/share/positronic/venv/bin/python3` (if executable)
3. `python3` on `PATH`

### Project root resolution

1. `payload.cwd` (skipped for noise directories such as `$HOME`, `/`, temp)
2. First non-noise `workspacePaths` entry
3. `POSITRONIC_PROJECT_DIR`
4. First non-comment path in `~/.config/positronic/project`
5. `payload.cwd` as a last resort

### Lifecycle hooks

- **SessionStart** (`scripts/wake.sh`): read-only `wake --json`. Injects the
  brief through `hookSpecificOutput.additionalContext`. On `source=compact`,
  also injects the positronic-first rule.
- **UserPromptSubmit** (`scripts/ingest.sh`): ingests `prompt` when
  `capture_user` is true, capped at 4000 characters and deduped by a session
  hash. Honors `live: false`.
- **PreCompact** (`scripts/compact.sh`): spawns detached
  `scripts/compact-worker.py` (logging to `~/.cache/positronic/prune.log`) and
  prints compaction instructions that ask the summarizer to preserve brain
  paths, decisions, open tasks, and user constraints.
- **PostCompact** (`scripts/post_compact.sh`): consolidates the real
  `compact_summary`. When the summary is empty, composes a marker from recent
  anchors and object names.
- **Stop** (`scripts/stop.sh`): ingests `last_assistant_message`
  (`--role assistant`), deduped. Skips when `stop_hook_active` is true. Falls
  back to `consolidate "turn boundary"` when no text is present.
- **SubagentStop** (`scripts/subagent_stop.sh`): ingests the subagent's final
  message with an `[agent_type]` prefix.

Optional fixed-cadence counters for long sessions that never compact:

```bash
positronic config consolidate_every 300
positronic config prune_every 1000
```

### PII firewall

Local brain state lives in `.positronic/brains/<name>/memory.db`. Keep
`.positronic/` and `*.db` in `.gitignore` and never commit brain databases.
