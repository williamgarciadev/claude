#!/usr/bin/env bash
# search.sh — zero-dependency knowledge search (Vault Only / grep path).
# The lightest possible retrieval: ripgrep if available, plain grep as fallback.
# Use this when you did NOT install the SQLite engine (memory_core.py). It is keyword
# only (no ranking, no decay) — upgrade to `memory_core.py recall` for multi-signal.
#
# Usage: search.sh "<query>" [knowledge_dir]
set -euo pipefail

QUERY="${1:-}"
DIR="${2:-${MEMORY_DIR:-./memory}/knowledge}"
[ -z "$QUERY" ] && { echo "usage: search.sh \"<query>\" [dir]" >&2; exit 2; }
[ -d "$DIR" ] || { echo "no knowledge dir at $DIR" >&2; exit 0; }

if command -v rg >/dev/null 2>&1; then
    rg -i --max-count 3 -C 1 --color never "$QUERY" "$DIR" || echo "(no matches)"
else
    grep -rin -m 3 -C 1 "$QUERY" "$DIR" || echo "(no matches)"
fi
