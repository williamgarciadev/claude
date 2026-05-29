#!/usr/bin/env bash
# PreCompact hook — "memory survives context compression".
# The Living System: fires when the context window fills up, before compaction.
# Re-injects the always-on tier so identity + critical context survive the squeeze.
set -euo pipefail

CORE="${MEMORY_CORE:-${CLAUDE_PROJECT_DIR:-.}/memory/memory_core.py}"
[ -f "$CORE" ] || exit 0

python3 "$CORE" context 2>/dev/null || true
exit 0
