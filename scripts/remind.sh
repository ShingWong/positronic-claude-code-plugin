#!/usr/bin/env bash
# =====================================================================
# Project Positronic — Polytemporal Cognitive Engram Memory Substrate
# Copyright (C) 2026 Shing Wong. All Rights Reserved.
# =====================================================================
# SPDX-License-Identifier: AGPL-3.0-or-later OR LicenseRef-Commercial
# Compatibility shim for the pre-0.2 compact reminder. New installs use the
# session-start handler, which emits the same reminder when source=compact.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
exec "$HERE/_run.sh" remind
