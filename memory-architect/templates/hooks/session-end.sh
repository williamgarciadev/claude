#!/usr/bin/env bash
# SessionEnd hook — "state saved for next session" (save, promote, update).
# The Living System: on session end, run the background loop (decay + promotion)
# and refresh the always-on PRIME context so the next session starts warm.
set -euo pipefail

MEM_DIR="${MEMORY_DIR:-${CLAUDE_PROJECT_DIR:-.}/memory}"
CORE="${MEMORY_CORE:-$MEM_DIR/memory_core.py}"

# 1) Decay faded memories + promote ones proven useful (seen 3x = rule).
if [ -f "$CORE" ]; then
    python3 "$CORE" maintain >/dev/null 2>&1 || true
    # 2) Refresh the always-on context file Claude reads next session start.
    python3 "$CORE" context > "$MEM_DIR/PRIME.md" 2>/dev/null || true
fi
exit 0
