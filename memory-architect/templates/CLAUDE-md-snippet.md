<!-- Append this block to your project CLAUDE.md. This is APPROACH 1 (CLAUDE.md
     Injection): simplest, no hooks, no CLI — just instructions Claude reads every
     session. It composes with hooks (Approach 2) if you also install those. -->

## Memory protocol

This project has a persistent memory under `memory/`. Follow this every session.

**At session start (always-on, progressive disclosure):**
1. Read `memory/PRIME.md` — the compact always-on context (~150-200 tokens). This is
   who you are working with and what is currently in flight. It is auto-generated.
2. If `PRIME.md` is thin, read `memory/identity.md` (the owner) and `memory/context.md`
   (current work).

**Before answering a non-trivial question:**
- Search `memory/knowledge/` for relevant facts/decisions/patterns
  (use `memory/scripts/search.sh "<query>"`, or `memory_core.py recall "<query>"` if the
  SQLite engine is installed). Multi-signal: meaning + keyword. Pull before you guess.

**When something durable is learned (add-only):**
- Append a new note to `memory/knowledge/` (or `memory_core.py remember "<fact>"`).
- Never overwrite a contradicting fact — add the new version. The old one decays.
- Update `memory/context.md` with the current state of the work.

**Tiers:** `identity`/`critical` are always loaded and never fade; `long_term` and
`episodic` are searched and decay over time; `working` is this session only.
