# /memory-architect

An interactive Claude Code skill that builds a **personalized, lightweight memory system**
instead of handing you a generic one. It interviews you, derives a recipe from a fixed
catalog of paradigms, builds the files/scripts/hooks, and proves the memory works.

Run it from Claude Code:

```
/memory-architect            # or: /memory-architect a memory for my coding agent
```

## The four stages
1. **Interview** — who are you, what must never be forgotten, what should fade, how light,
   which backend, which injection approach.
2. **Recipe** — pick tiers (the Memory Stack) + patterns (decay, salience, promotion,
   add-only, multi-signal) + storage + injection. Light by default.
3. **Build** — instantiate `templates/` into `<project>/memory/` (+ `CLAUDE.md` block,
   hooks, tests).
4. **Alive** — run the tests and a smoke loop; show a memory decay and another get promoted.

## What it can build
- **Storage:** `grep` (Vault Only, `scripts/search.sh`) or `sqlite` (the FTS5
  `memory_core.py` engine with decay + salience + promotion). Optional `sqlite-vec`
  embeddings; optional Turso/Supabase/GitHub backends; optional Obsidian markdown mirror.
- **Injection:** Approach 1 `CLAUDE.md` (simplest), Approach 2 hooks (SessionStart /
  PreCompact / SessionEnd — "The Living System"), Approach 3 agent-scoped (shared identity
  + per-agent slices).

## Design basis
Every paradigm is distilled from a study of **mem0**, **mempalace**, and **claudesidian**
in [`../docs/memory-patterns-research.md`](../docs/memory-patterns-research.md). The guiding
rule: *no nuclear bomb for a fist fight* — add nothing beyond decay + salience unless the
interview calls for it.

## Layout
```
.claude/commands/memory-architect.md   # the skill (the 4-stage flow)
memory-architect/templates/            # what BUILD instantiates
  memory_core.py                       # FTS5 engine: remember/recall/build_context/maintain
  memory/{PRIME,identity,context}.md   # the always-on markdown layer
  hooks/{session-start,pre-compact,session-end}.sh
  scripts/search.sh                    # grep/ripgrep fallback search
  settings-snippet.json                # hook registration
  CLAUDE-md-snippet.md                 # Approach 1 injection block
  MEMORY_BUILD_PLAN.md                 # recipe record template
  tests/test_memory_core.py            # verified: 3 passed
```
