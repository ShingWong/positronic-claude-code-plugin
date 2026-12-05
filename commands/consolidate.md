---
description: Consolidate memories around a theme or session boundary
argument-hint: <message>
---

<!-- SPDX-License-Identifier: AGPL-3.0-or-later OR LicenseRef-Commercial -->
<!-- Copyright (C) 2026 Shing Wong -->

Run from the project root (pass the summary via `--text=` so leading dashes cannot be parsed as flags):

    python3 -m positronic_ai consolidate --text="$ARGUMENTS" --json

Show the consolidation result (ok, tau, episode_id). If no message was provided,
default the summary to `turn boundary`.