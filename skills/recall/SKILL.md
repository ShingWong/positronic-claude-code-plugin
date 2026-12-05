---
name: recall
description: >-
  Recall memories matching a topic across federated local positronic brains. Use
  when asked to recall prior project context, decisions, or history.
argument-hint: <topic>
---

<!-- SPDX-License-Identifier: AGPL-3.0-or-later OR LicenseRef-Commercial -->
<!-- Copyright (C) 2026 Shing Wong -->

# Positronic Recall

Run from the project root (pass the topic via `--text=` so leading dashes cannot
be parsed as flags):

```bash
python3 -m positronic_ai recall --text="$ARGUMENTS" --json
```

Useful options:

- `--consolidation only` — return distilled consolidation memories only.
- `--consolidation first` — rank consolidations ahead of live turns.
- `--k <N>` — limit matches (default 8).
- `--context <N>` — expand each hit with adjacent `tau` context episodes.

## Steps

1. If no topic was provided, ask the user what to recall before running.
2. Execute the command from the project root and parse the JSON output.
3. Summarize the relevant matches, naming the source brain and `tau` for each
   recalled item. If an `object` digest is present and deeper history would
   help, offer to run `ask "<object>"`.
4. If no matches are found, state that clearly without guessing.
