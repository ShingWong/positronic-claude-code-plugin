---
description: Recall memories matching a topic across federated brains
argument-hint: <topic>
---

<!-- SPDX-License-Identifier: AGPL-3.0-or-later OR LicenseRef-Commercial -->
<!-- Copyright (C) 2026 Shing Wong -->

Run from the project root (pass the topic via `--text=` so leading dashes cannot be parsed as flags):

    python3 -m positronic_ai recall --text="$ARGUMENTS" --json

Show the recalled memories, noting which brain(s) each came from. If no topic was
provided, ask the user for one before running.