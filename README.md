<!-- SPDX-License-Identifier: AGPL-3.0-or-later OR LicenseRef-Commercial -->
<!-- Copyright (C) 2026 Shing Wong -->

# positronic-claude-code-plugin

### Federated, polytemporal memory for Claude Code

Positronic gives Claude Code a local memory that outlives the session. The
plugin is a thin adapter over the Python package `positronic_ai`
(`positronic-agent-interface`). Every hook, skill, and CLI call delegates to
PAI; the plugin never opens SQLite or re-implements engine logic.

Memory lives per project at `.positronic/brains/{name}/memory.db`. Hooks capture
the conversation, `PreCompact` prunes, `PostCompact` stores the real compaction
summary, and skills retrieve prior decisions before Claude re-derives them.

## Design principles

- **Thin adapter over PAI** — hooks and skills call `python3 -m positronic_ai`.
- **No MCP** — lifecycle hooks, skills, and the bundled `positronic` CLI only.
- **Fail open** — every hook returns `{}` and exits 0 on error. Memory never
  blocks Claude Code.
- **Non-blocking pruning** — `PreCompact` spawns a detached prune worker;
  ingestion and consolidation stay synchronous so no turn is lost.
- **Local-first and auditable** — lexical FTS5 recall works with no model setup.
  All state stays in local SQLite tables.
- **PII firewall** — `.positronic/`, `*.db`, and brain state are git-ignored.

## Install

```bash
curl -fsSL https://raw.githubusercontent.com/ShingWong/positronic-claude-code-plugin/main/install.sh | bash
```

The installer is idempotent. It installs PAI into
`~/.local/share/positronic/venv` when possible, clones the plugin to
`~/.local/share/positronic/claude-code-plugin`, links it into
`~/.claude/skills/positronic`, and validates the bundle.

Install as a user-scope marketplace plugin (uses `claude plugin install`):

```bash
curl -fsSL https://raw.githubusercontent.com/ShingWong/positronic-claude-code-plugin/main/install.sh | bash -s -- --marketplace
```

Install into the current repository at project scope:

```bash
curl -fsSL https://raw.githubusercontent.com/ShingWong/positronic-claude-code-plugin/main/install.sh | bash -s -- --project
```

Project scope writes `.claude/settings.json`. Commit that file so teammates get
the same plugin and marketplace.

Local checkout (development):

```bash
POSITRONIC_PLUGIN_ROOT="$PWD" bash install.sh
```

Uninstall the link and any user-scope marketplace install:

```bash
bash install.sh --uninstall
```

Restart Claude Code, or run `/reload-plugins`, after installing.

## Lifecycle hooks

All hooks resolve the project root and delegate to PAI. Ingestion hooks stay
synchronous so `claude -p` runs capture their final turn; only pruning is
detached.

| Hook | Handler | Behavior |
| --- | --- | --- |
| `SessionStart` | `scripts/wake.sh` | Read-only `wake --json`; injects the startup brief. On `source=compact`, also re-injects the positronic-first rule. |
| `UserPromptSubmit` | `scripts/ingest.sh` | Ingests the prompt when `capture_user` is true (`--role user`, 4000-char cap, deduped by session hash). |
| `PreCompact` | `scripts/compact.sh` | Spawns a detached prune worker and prints compaction instructions that tell the summarizer what memory facts to preserve. |
| `PostCompact` | `scripts/post_compact.sh` | Consolidates the real `compact_summary` written by Claude Code. Falls back to a marker composed from anchors and objects when the summary is empty. |
| `Stop` | `scripts/stop.sh` | Ingests `last_assistant_message` (`--role assistant`, deduped). Falls back to `consolidate "turn boundary"` when no text is present. Skips when `stop_hook_active` is true. |
| `SubagentStop` | `scripts/subagent_stop.sh` | Ingests the subagent's final message with an `[agent_type]` prefix. |

Hooks accept only documented Claude Code fields, including `cwd`, `session_id`,
`source`, `trigger`, `compact_summary`, `stop_hook_active`, `agent_type`,
`agent_id`, and `last_assistant_message`.

## Skills

Five curated skills keep the per-turn catalog small. They are invoked as
`/positronic:<name>` and are also model-discoverable.

| Skill | Purpose |
| --- | --- |
| `memory` | Positronic-first retrieval guidance (`recall`, `ask`, `query`). |
| `/positronic:recall` | Fuzzy recall across federated brains. |
| `/positronic:ask` | Full `tau`-ordered object dossier. |
| `/positronic:consolidate` | Write a session checkpoint. |
| `/positronic:prune` | Run `tau`-decay pruning on demand. |

Administrative verbs (`init`, `info`, `stats`, `config`, `query`, `brain-test`,
`llm-stat`, `llm-setup`, `update`, `delete`) run through the bundled CLI:

```bash
~/.local/share/positronic/claude-code-plugin/bin/positronic stats --json
```

## Configuration

Initialize a brain once per project:

```bash
python3 -m positronic_ai init --brain kairos --profile balanced --embed lexical
```

Hooks honor `.positronic/config.json`:

- `live: false` disables ingestion, pruning, and consolidation.
- `capture_user: true` enables user-prompt capture. Assistant capture stays on
  when `live` is true.
- `brains` must be non-empty; an uninitialized project is a silent no-op.

### Python resolution

Hooks and the CLI resolve Python in this order:

1. `POSITRONIC_PYTHON`
2. `~/.local/share/positronic/venv/bin/python3` (if executable)
3. `python3` on `PATH`

### Project root resolution

Hooks resolve the project root in this order:

1. `payload.cwd`, unless it is a noise directory (`$HOME`, `/`, temp)
2. First non-noise entry in `workspacePaths` (when present)
3. `POSITRONIC_PROJECT_DIR`
4. First non-comment path in `~/.config/positronic/project`
5. `payload.cwd` again as a last resort

## Development

```bash
git config core.hooksPath .githooks
python3 -m unittest discover -s tests -p 'test_*.py'
bash tests/hooks_smoke.sh
bash tests/test_compact_marker.sh
claude plugin validate .
```

## Privacy

`.positronic/` holds brain state and may contain PII. It is git-ignored and must
never be committed. The plugin sends no data off the machine by default.

## License

Dual-licensed under **AGPL-3.0-or-later OR LicenseRef-Commercial**. See
[`LICENSE`](LICENSE) and [`CLA.md`](CLA.md).
