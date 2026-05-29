#!/usr/bin/env bash
# SessionStart hook — "memory loads".
# The Living System: at session start, the always-on tier is read into context.
# How Memory Gets Injected (ROW 2): SessionStart -> read identity/critical memory.
# stdout from a SessionStart hook is added to Claude's context.
set -euo pipefail

CORE="${MEMORY_CORE:-${CLAUDE_PROJECT_DIR:-.}/memory/memory_core.py}"
[ -f "$CORE" ] || exit 0

# Print the always-on tier (no query) so identity + critical context are always present.
python3 "$CORE" context 2>/dev/null || true
exit 0
