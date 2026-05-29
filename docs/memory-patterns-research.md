# Memory Patterns for Agentic Tools — Research Synthesis

A cross-analysis of three open-source agent-memory systems, distilled into a set of
reusable design paradigms and a recommended **lightweight** implementation.

Repositories studied (cloned locally under `research-repos/`, gitignored):

1. **mem0** (`mem0ai/mem0`) — a "memory layer for AI agents" library; LLM-driven
   fact extraction + hybrid retrieval over 30 vector-store backends.
2. **mempalace** (`mempalace/mempalace`) — a memory plugin for coding agents
   (Claude Code / Codex / Cursor); verbatim chunks in ChromaDB + a temporal
   knowledge graph, driven entirely by lifecycle hooks.
3. **claudesidian** (`heyitsnoah/claudesidian`) — a markdown vault (PARA + git)
   turned into an agent knowledge base; **no vector DB at all**.

---

## 0. The six concepts that unify all three

Three systems built from opposite philosophies converge on the same six principles.
These are the organizing frame for the rest of this document.

| Concept | One-line definition | Where it lives in code |
|---|---|---|
| **Decay** | Old memories fade over time unless touched. | mempalace `dynamics.py` — Ebbinghaus `strength *= exp(-days/stability)`. |
| **Salience** | Memories you *use* stay sharp; unused ones fade fast. | mempalace Hebbian potentiation + Cepeda spacing on graph edges. |
| **Promotion** | A pattern seen enough times (~3×) becomes a permanent rule. | claudesidian PARA promotion (Inbox→Resources); mempalace importance tiers. |
| **Progressive disclosure** | Load identity always; search knowledge on demand; full history rarely. | mempalace `layers.py` L0–L3; claudesidian always-loaded `CLAUDE.md`. |
| **Compaction survival** | When context is squeezed, identity + critical context re-inject. | mempalace `PreCompact` hook re-mines and re-injects before compaction. |
| **Add-only** | Never overwrite. Keep both versions; let the stale one decay. | mem0 v3 single-pass ADD-only pipeline + `linked_memory_ids`. |

The deepest cross-cutting finding: **decay is conflict resolution.** You never need a
risky "update/delete" step. When a fact changes, you *add* the new version; the old one
simply stops being reinforced and fades. (mem0 reaches this via add-only + recency;
mempalace via Hebbian decay; the two are the same idea.)

---

## 1. The Memory Stack (progressive disclosure)

All three independently implement the same tiered stack, gated by **how** a memory
enters the context window:

| Access mode | Tier | Metaphor | How it reaches context | Decays? |
|---|---|---|---|---|
| **Always on** | `identity` | name badge | injected verbatim every session | never |
| **Always on** | `critical` | sticky note | injected verbatim every session | never |
| **On demand** | `working` | messy desk | current-session scratchpad | flushed |
| **Searched** | `long_term` | filing cabinet | hybrid semantic search | slow |
| **Searched** | `episodic` | journal | hybrid semantic search | fast |
| **Background** | — | hourglass + trophy | the decay + promotion engine | — |

**mempalace `layers.py`** is the most literal implementation:

- `L0` ~100 tok — `~/.mempalace/identity.txt`, always loaded.
- `L1` ~500 tok — top-15 drawers by `importance`/`emotional_weight`, always loaded,
  grouped by room, hard-capped at 3,200 chars.
- `L2` ~200 tok — wing/room-filtered `get()`, on demand.
- `L3` unlimited — full hybrid search.
- `MemoryStack.wake_up()` returns L0 + L1 for session injection (~600–900 tokens).

**claudesidian** achieves the same with files: a gitignored personalized `CLAUDE.md`
(always loaded persona) + `vault-config.json` (durable profile) at the top, PARA
folders searched on demand below.

**mem0** expresses tiers as `MemoryType` (`semantic` / `episodic` / `procedural`),
though only `procedural` is routed differently (a compacted agent execution trace).

> **Compaction survival** is the same stack viewed under pressure: mempalace's
> `PreCompact` hook fires *before* Claude Code compresses context, re-mining the
> transcript and ensuring the always-on tier (identity + critical context) survives
> the squeeze. The lesson: the always-on tier must be re-injected after any compaction.

---

## 2. Capture / ingestion

### 2.1 Hook-driven, background, zero in-context cost (mempalace)

The most consequential capture pattern. mempalace does **all** memory work in OS-level
subprocesses triggered by Claude Code lifecycle hooks, so it spends **zero tokens** in
the chat window.

- `Stop` hook (`hooks.json` → `mempal-stop-hook.sh` → `mempalace hook run`): fires on
  session end; counts human messages; when `since_last >= SAVE_INTERVAL` (default 15)
  it writes a compressed checkpoint and background-spawns `mempalace mine`.
- `PreCompact` hook: fires before compression; synchronous mine (60s timeout) so files
  are indexed before context is lost.
- Background mining uses per-target PID files claimed atomically with `O_CREAT|O_EXCL`
  to dedupe concurrent hook fires; stale slots reclaimed after a timeout.

From `MISSION.md`: *"What used to cost ~$1.13/session in re-transmitted diary blocks is
now zero, because the content never enters the chat window at all."*

### 2.2 LLM fact-extraction pipeline (mem0)

mem0's `add()` runs an 8-phase "V3 phased batch pipeline" (`memory/main.py:662`):
gather last-10 messages for context → embed + search existing → **one** LLM call
(`ADDITIVE_EXTRACTION_PROMPT`) emitting JSON facts → batch-embed → MD5 hash dedup →
batch-persist → spaCy entity linking → save raw messages. With `infer=False` it stores
verbatim, skipping the LLM entirely.

### 2.3 Capture-first, organize-later (claudesidian)

A bounded `00_Inbox/` (<20 items) is the zero-friction entry point. Web content is saved
**in full** (Firecrawl `onlyMainContent`, yt-dlp transcripts) rather than summarized —
*"disk is cheap, context is scarce."* An `inbox-processor` skill later files items into
PARA.

**Convergent rule:** *store verbatim at capture time; never lossy-summarize the source.*
mempalace stores raw chunks; claudesidian stores full text; mem0 supports `infer=False`.

---

## 3. Retrieval — multi-signal rank fusion

All three converge on **hybrid retrieval**: combine independent signals and fuse, rather
than trusting embeddings alone. "Three signals. One answer. ~70% fewer tokens."

| Signal | What it catches | mem0 | mempalace |
|---|---|---|---|
| **Semantic** (vector) | meaning / paraphrase | dense cosine, over-fetch `max(k*4, 60)` | ChromaDB cosine, over-fetch `k*3` |
| **Keyword** (BM25) | exact terms, names, IDs | Qdrant sparse BM25 (`Modifier.IDF`) on lemmatized text | FTS5 `embedding_fulltext_search` + Okapi BM25 rerank |
| **Entity** | people, places | sibling entity vector store + `linked_memory_ids` | closets index + hallways/tunnels graph |

**mem0 fusion** (`utils/scoring.py`): `combined = (semantic + bm25 + entity_boost) /
max_possible`, where `max_possible` adapts to which signals are active (1.0 / 2.0 / 2.5).
BM25 is normalized through a **query-length-adaptive logistic sigmoid** (short queries →
steeper). The entity boost is quadratically attenuated by link count
(`1/(1 + 0.001*(n-1)^2)`) so "hub" entities don't dominate.

**mempalace fusion** (`searcher.py`): vector floor (always runs) + closet boost that is
**rank-based, not distance-based** (`[0.40, 0.25, 0.15, 0.08, 0.04]`) because closet
embedding distances cluster in 1.2–1.5 regardless of quality. Closets are a *ranking
signal, never a gate* — they can only help, never hide a result the vector path found.
Final score `0.6*vec_sim + 0.4*bm25_norm`, with a pure-FTS5 fallback if HNSW diverges.

**claudesidian** has no index: retrieval is the agent running search/grep over markdown +
frontmatter, plus `.base` saved queries.

**Design takeaways:**
- Over-fetch candidates (3–4×), then re-rank — don't trust top-k from one signal.
- Add a recency/decay term to the fusion so fresh memories surface (see §5).
- Rank-order across signals is more reliable than absolute distance on short docs.

---

## 4. Add-only & conflict handling

**mem0 v3's biggest architectural change:** it removed UPDATE/DELETE from the pipeline.
Where v2 made two LLM calls (extract facts, then decide ADD/UPDATE/DELETE/NONE against
existing memories), v3 makes **one** call that only *adds*. Contradictions create a new
memory linked to the old via `linked_memory_ids`; which one is "current" is resolved at
query time by recency. Rationale: the update/delete prompt over-deleted and hallucinated
edits; add-only halves LLM calls and removes that error class. *"Memories accumulate;
nothing is overwritten"* (NY-in-Jan vs SF-in-Apr → the system infers you moved).

**mempalace** does the same for facts via a **temporal knowledge graph** (SQLite triples
with `valid_from` / `valid_to`): `invalidate()` sets `valid_to` rather than deleting, and
an `as_of` filter returns only currently-valid facts. Facts are never destroyed, only
time-bounded.

**Supporting techniques worth stealing:**
- **MD5 hash dedup** before insert (mem0) — exact-duplicate rejection is free.
- **Semantic dedup** as a second pass: mempalace `dedup.py` deletes a chunk if cosine
  distance < `0.15` to a kept chunk in the same source file.
- **Anti-hallucination UUID→int mapping** (mem0): show the LLM `id: "0"` not a real UUID
  so its references are reliably parseable.
- **Dual date anchoring** (mem0): pass `Observation Date` (when it happened) separately
  from `Current Date` so relative time ("last week") isn't re-anchored to today.

---

## 5. Lifecycle — decay, salience, promotion

This is where the cognitive-science grounding lives, and where the user's "fade vs.
persist" requirement is satisfied.

**mempalace `dynamics.py`** implements three named effects:

- **Hebbian potentiation:** on co-access, `strength += 0.05` (floored 0.05, capped 5.0).
- **Ebbinghaus decay:** `strength *= exp(-days_since / stability)` — higher stability,
  slower forgetting.
- **Cepeda spacing effect:** `stability += 0.1` **only if** the gap since last activation
  ≥ 1 hour. *Massed repetition does not build durability — spaced reinforcement does.*

This is **salience** ("memories you use stay sharp") and **decay** ("old memories fade")
as one coupled loop. The corrected reinforcement rule:

```python
def reinforce(m, now):
    m.access_count += 1
    if now - m.last_seen_at >= 1 * HOUR:        # Cepeda: only spaced reps build durability
        m.stability = min(m.stability + 0.1, MAX_STABILITY)
    m.last_seen_at = now
```

**Promotion** ("seen 3× = permanent"): claudesidian promotes Inbox → PARA → and crucially
*extracts reusable insights to Resources before archiving* (a distillation, not a move).
The recurrence threshold (~3 sightings across distinct sessions) is the trigger to lift a
memory up a tier — and on promotion you may **compress** (progressive summarization, 4
passes: highlight → bold → summarize → extract).

---

## 6. Notable / novel ideas catalog

- **mempalace — verbatim beats LLM extraction.** Claims **96.6% on LongMemEval R@5
  storing raw text + default embeddings, zero LLM** managing memory. The strongest
  evidence that the heavy LLM pipeline is optional.
- **mempalace — AAAK dialect.** A hand-designed compact symbolic index format
  (`topic|entities|date:Lx-Ly|→drawer_ids`, emotion/flag codes) that any LLM can scan
  without a decoder — Zettelkasten index cards pointing at verbatim drawers.
- **mempalace — virtual line numbers at read time.** Drawers stored unnumbered; line
  grid + `L42-L78` slicing applied on retrieval, enabling sub-drawer navigation without
  rewriting stored content.
- **mempalace — HNSW integrity defense-in-depth.** BLOB-seqid migration fix, whitelist-
  only pickle unpickler, bloat detection (`link_lists.bin/data_level0.bin > 10×`),
  stale-segment quarantine, count-divergence probe → automatic BM25-only fallback.
- **mem0 — entity store as graph substitute.** Dropped Neo4j; entities are a sibling
  vector collection with `linked_memory_ids` arrays. No schema, no extra infra, enables
  entity-boosted retrieval. (If you ever want "graph-lite," do this, not a graph DB.)
- **mem0 — procedural memory.** A distinct path that compacts an agent's full execution
  trace into one structured document so it can resume a long task across sessions.
- **mem0 — factory + lazy import abstraction.** `LlmFactory`/`EmbedderFactory`/
  `VectorStoreFactory` map provider strings → class paths, `importlib`-loaded lazily so
  unused backends need no dependencies; `register_provider()` for runtime extension.
- **claudesidian — multi-runtime skills via symlinks.** One `.agents/skills/<n>/SKILL.md`
  symlinked into `.claude/` and `.pi/` serves five agent runtimes; the `description:`
  field doubles as the routing signal.
- **claudesidian — hook-injected context.** `UserPromptSubmit`/`SessionStart` bash hooks
  write to stdout, which becomes extra context — dynamic injection without touching the
  system prompt. `FIRST_RUN` sentinel file = zero-config onboarding.
- **claudesidian — de-ai-ify skill.** A meta-skill to strip AI writing tics from notes,
  recognizing that AI prose degrades a knowledge base.

---

## 7. Recommended design — light, elegant, "no nuclear bomb for a fistfight"

Goal: runs light locally (SQLite), some memories fade and some persist, always
semantically searchable, but minimal. The synthesis below uses **one SQLite table** plus
two background functions. The forgetting/persisting behavior is *one column and one
formula*, not a subsystem.

### 7.1 Schema

```sql
CREATE TABLE memories (
  id           INTEGER PRIMARY KEY,
  content      TEXT NOT NULL,             -- stored verbatim & human-readable
  tier         TEXT DEFAULT 'episodic',   -- identity|critical|working|long_term|episodic
  created_at   REAL,
  last_seen_at REAL,
  access_count INTEGER DEFAULT 0,         -- times it proved useful
  strength     REAL DEFAULT 1.0,
  stability    REAL DEFAULT 1.0,          -- decay resistance; grows with SPACED reuse
  content_md5  TEXT,                       -- exact-dedup key (mem0)
  embedding    BLOB                        -- sqlite-vec vector (optional)
);

-- BM25 keyword signal, free, in-DB:
CREATE VIRTUAL TABLE memories_fts USING fts5(content, content='memories', content_rowid='id');
```

`identity` and `critical` never decay and are never searched — they are read every
session (progressive disclosure / compaction survival).

### 7.2 Decay (the forgetting curve)

```python
HALF_LIFE = {'episodic': 3*DAY, 'long_term': 60*DAY, 'working': 1*HOUR}

def score(m, now):
    if m.tier in ('identity', 'critical'):      # always-on: never fades
        return 1.0
    return m.strength * exp(-(now - m.last_seen_at) / (HALF_LIFE[m.tier] * m.stability))
```

### 7.3 Capture (add-only + dedup, no LLM required)

```python
def remember(text, tier='episodic'):
    h = md5(text)
    if exists(content_md5=h):                    # exact dup → reinforce, don't insert
        return reinforce(get_by_md5(h), now())
    near = semantic_search(text, k=3)            # semantic dup?
    if near and near[0].sim > 0.9:
        return reinforce(near[0], now())
    insert(content=text, tier=tier, content_md5=h, embedding=embed(text), ...)
    # NOTE: contradictions are NOT resolved here. Add the new fact; the stale one decays.
```

### 7.4 Retrieval (multi-signal rank fusion + decay)

```python
def recall(query, now, k=6):
    sem = vec_search(query, k*4)                 # sqlite-vec cosine
    kw  = fts_search(query, k*4)                 # FTS5 BM25
    pool = fuse(sem, kw)                          # union by id
    for m in pool:
        m.rank = 0.6*m.sim + 0.2*m.bm25 + 0.2*score(m, now)
        reinforce(m, now)                        # salience: using a memory keeps it sharp
    return top(pool, k)

def build_context(query, now):
    always_on = query_db("SELECT content FROM memories WHERE tier IN ('identity','critical')")
    return always_on + recall(query, now)        # progressive disclosure
```

(Entity is the optional third signal; for a light build, semantic + keyword + decay is
enough. Add entity only if people/places matter.)

### 7.5 Background loop (decay down, promote up)

```python
def maintain(now):
    db.execute("DELETE FROM memories WHERE tier='working'")           # desk clears
    for m in searched_memories():
        if score(m, now) < 0.05:
            forget(m)                                                 # fell off the curve
        elif m.tier == 'episodic'  and m.access_count >= 3:           # seen 3× → promote
            m.tier = 'long_term'
        elif m.tier == 'long_term' and m.access_count >= 10:
            m.tier = 'critical'                                       # becomes always-on
```

### 7.6 What to deliberately leave out

- ❌ Knowledge graph / Neo4j / entity store — skip unless relations are core.
- ❌ The full LLM ADD/UPDATE/DELETE pipeline — verbatim + dedup gets ~96% (mempalace).
- ❌ Multiple vector backends — `sqlite-vec` (one file) is enough.
- ❌ PARA folder hierarchy / wikilinks — one `tier` column replaces seven folders.
- ❌ Rerankers, dual-date anchoring, procedural memory — add later only if needed.

### 7.7 One-sentence summary

> **One SQLite table where each memory has a strength that decays exponentially unless
> pinned (`identity`/`critical`) or used (spaced reinforcement), searched by sqlite-vec +
> FTS5 rank fusion, deduped by MD5 + a 0.9 similarity threshold, and add-only so changed
> facts let the stale version fade instead of being overwritten.**

~250 lines of Python, one `.db` file, an 80 MB embedding model, zero services.

---

*Sources: local clones in `research-repos/` (gitignored). Key files —
mem0: `mem0/memory/main.py`, `mem0/configs/prompts.py`, `mem0/utils/scoring.py`,
`mem0/utils/factory.py`. mempalace: `mempalace/searcher.py`, `mempalace/dynamics.py`,
`mempalace/layers.py`, `mempalace/hooks_cli.py`, `mempalace/knowledge_graph.py`.
claudesidian: `CLAUDE-BOOTSTRAP.md`, `.claude/settings.json`, `.agents/skills/`.*
