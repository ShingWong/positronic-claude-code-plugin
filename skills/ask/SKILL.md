---
name: ask
description: >-
  Retrieve the full polytemporal dossier for a named entity or object from the
  local positronic brain. Use for the complete history of a component, project,
  or decision.
argument-hint: <object>
---

<!-- SPDX-License-Identifier: AGPL-3.0-or-later OR LicenseRef-Commercial -->
<!-- Copyright (C) 2026 Shing Wong -->

# Positronic Ask

Run from the project root (pass the object via `--text=` so leading dashes cannot
be parsed as flags):

```bash
python3 -m positronic_ai ask --text="$ARGUMENTS" --json
```

## Steps

1. If no object or entity name was provided, ask which entity to inspect.
2. Execute the command from the project root.
3. Present the canonical name, kind, status, and key sightings ordered by `tau`
   and `wall`, distinguishing latest consolidations from earlier turns.
4. If the entity is not found, report that plainly and suggest `recall` with a
   broader query.
