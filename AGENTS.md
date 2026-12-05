<!-- SPDX-License-Identifier: AGPL-3.0-or-later OR LicenseRef-Commercial -->
<!-- Copyright (C) 2026 Shing Wong -->

# AGENTS.md — positronic-claude-code-plugin

Claude Code plugin for the positron brain. Every file is AGPL-3.0-or-later OR
LicenseRef-Commercial (see `LICENSE`; JSON and Markdown files carry the license
note here or in the manifest).

## Writing style

Write in plain work English. Short sentences. No lab shorthand, no clipped
phrases. Explain each result in one calm line.

## Architecture: thin adapter over PAI

This repository is a **thin adapter** over the Python package `positronic_ai`
(`positronic-agent-interface`).

- Every hook, skill, and CLI call delegates to `python3 -m positronic_ai`.
- Do not import `memeng`, open SQLite databases directly, or parse
  `.positronic/config.json` in shell or TypeScript. Use PAI.
- **No MCP anywhere.** Use native Claude Code hooks, skills, and the bundled
  `bin/positronic` CLI wrapper instead.
- Hooks must fail open: catch errors, print nothing (or `{}` where a JSON object
  is expected), and exit 0 so Claude Code is never blocked.

## Repository layout

```text
positronic-claude-code-plugin/
  .claude-plugin/plugin.json      # manifest (name, version, license)
  .claude-plugin/marketplace.json # marketplace entry for this repository
  hooks/hooks.json                # lifecycle hooks
  scripts/hook.py                 # shared Python hook runtime (all events)
  scripts/compact-worker.py       # detached prune worker
  scripts/*.sh                    # thin entry points for each hook event
  bin/positronic                  # CLI wrapper forwarding to positronic_ai
  skills/<name>/SKILL.md          # slash-invocable and model-discoverable skills
  tests/                          # unittest suite + shell contract tests
  docs/commands.md                # CLI and skill reference
  install.sh                      # one-line installer (global or --project)
  LICENSE  README.md  AGENTS.md  CHANGELOG.md  .gitignore
```

## Hooks table

| Hook | Script | Behavior |
| --- | --- | --- |
| `SessionStart` | `scripts/wake.sh` | read-only `wake`; injects the brief and, on `source=compact`, the brain-first rule |
| `UserPromptSubmit` | `scripts/ingest.sh` | ingests the prompt when `capture_user` is true, deduped by session hash |
| `PreCompact` | `scripts/compact.sh` | spawns a detached prune worker; prints compaction instructions |
| `PostCompact` | `scripts/post_compact.sh` | consolidates `compact_summary`, with an anchor/object marker fallback |
| `Stop` | `scripts/stop.sh` | ingests `last_assistant_message`, deduped; skips when `stop_hook_active` |
| `SubagentStop` | `scripts/subagent_stop.sh` | ingests the subagent reply with an `[agent_type]` prefix |

State is stored under `~/.cache/positronic/claude-code/state`, keyed by session
id. It holds only hashes and cursors, never message text. Prune logs go to
`~/.cache/positronic/prune.log`.

## Skills

Keep the catalog at five skills: `memory`, `recall`, `ask`, `consolidate`, and
`prune`. Do not duplicate skills as flat `commands/*.md` files. Claude Code
invokes plugin skills as `/positronic:<name>`.

## Test

```bash
python3 -m unittest discover -s tests -p 'test_*.py'
bash tests/hooks_smoke.sh
bash tests/test_compact_marker.sh
claude plugin validate .
```

Unit tests inject fake PAI dependencies and need no brain. The shell tests seed
a temporary brain and check the hook contract. `claude plugin validate` checks
the manifest and marketplace entry.

## PII firewall

`.positronic/` contains brain state and may include PII. It is git-ignored.
Never commit it, `*.db`, or a state file.
