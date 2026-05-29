"""Lightweight, single-file memory engine for agentic tools.

A reference implementation emitted by the /memory-architect skill. It runs light:
one SQLite file, FTS5 keyword search (zero ML by default), and a forgetting curve.

Paradigms implemented (see docs/memory-patterns-research.md):
    - Decay        : memories fade exponentially unless reinforced or pinned.
    - Salience     : using a memory keeps it sharp; stability grows on SPACED reuse.
    - Promotion    : a memory seen enough times climbs to a higher, longer-lived tier.
    - Add-only     : contradictions are never overwritten; the stale fact just decays.
    - Multi-signal : keyword (FTS5/BM25) fused with recency/decay. Semantic optional.
    - Progressive disclosure : the always-on tier is read every session.

Public API:
    remember(content, tier="episodic", source=None) -> int
    recall(query, k=6) -> list[dict]
    build_context(query) -> str
    maintain() -> dict
    export_markdown(vault_dir) -> int

The module is also a CLI so shell hooks can drive it (see __main__).
"""

from __future__ import annotations

import argparse
import hashlib
import math
import sqlite3
import time
from pathlib import Path
from typing import Iterable, Optional

# [backend] Swap this connect() for libsql/psycopg to target Turso/Supabase; the schema
# and SQL below are portable. For local SQLite (default) leave as-is.
DB_PATH = Path.home() / ".agent_memory" / "memory.db"

DAY = 86_400.0
HOUR = 3_600.0

# Per-tier half-life (seconds): how fast an untouched memory fades. Tune in the recipe.
HALF_LIFE: dict[str, float] = {
    "working": 1 * HOUR,
    "episodic": 3 * DAY,
    "long_term": 60 * DAY,
}
ALWAYS_ON = ("identity", "critical")  # never decay, read every session
FORGET_THRESHOLD = 0.05               # score below this -> forgotten
PROMOTE_EPISODIC_AT = 3               # "seen 3x = rule"
PROMOTE_LONG_TERM_AT = 10
DEDUP_SIMILARITY = 0.9                # keyword-overlap dedup gate (no embeddings)
MAX_STABILITY = 10.0

SCHEMA = """
CREATE TABLE IF NOT EXISTS memories (
    id           INTEGER PRIMARY KEY,
    content      TEXT NOT NULL,
    tier         TEXT NOT NULL DEFAULT 'episodic',
    source       TEXT,
    created_at   REAL NOT NULL,
    last_seen_at REAL NOT NULL,
    access_count INTEGER NOT NULL DEFAULT 0,
    strength     REAL NOT NULL DEFAULT 1.0,
    stability    REAL NOT NULL DEFAULT 1.0,
    content_md5  TEXT UNIQUE
);
CREATE INDEX IF NOT EXISTS idx_tier ON memories(tier);
CREATE VIRTUAL TABLE IF NOT EXISTS memories_fts
    USING fts5(content, content='memories', content_rowid='id');

-- Keep the FTS index in sync with the base table.
CREATE TRIGGER IF NOT EXISTS mem_ai AFTER INSERT ON memories BEGIN
    INSERT INTO memories_fts(rowid, content) VALUES (new.id, new.content);
END;
CREATE TRIGGER IF NOT EXISTS mem_ad AFTER DELETE ON memories BEGIN
    INSERT INTO memories_fts(memories_fts, rowid, content)
        VALUES('delete', old.id, old.content);
END;
"""


def _md5(text: str) -> str:
    """Return the hex MD5 of ``text`` (exact-duplicate key)."""
    return hashlib.md5(text.strip().encode("utf-8")).hexdigest()


def connect(db_path: Path = DB_PATH) -> sqlite3.Connection:
    """Open (and initialize) the memory database.

    Args:
        db_path: Location of the SQLite file. Parent dirs are created.

    Returns:
        An open connection with row access by name and the schema applied.
    """
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    # [sqlite-vec] To enable semantic search, load the extension here:
    #   conn.enable_load_extension(True); conn.load_extension("vec0")
    #   and add a vec0 virtual table keyed by memories.id.
    return conn


def _score(row: sqlite3.Row, now: float) -> float:
    """Effective salience of a memory under the forgetting curve.

    Always-on tiers never decay. Otherwise the score decays exponentially with the
    time since last access, slowed by the memory's learned ``stability``.

    Args:
        row: A ``memories`` row.
        now: Current epoch seconds.

    Returns:
        A score in (0, 1]; higher means fresher / more salient.
    """
    if row["tier"] in ALWAYS_ON:
        return 1.0
    half_life = HALF_LIFE.get(row["tier"], 3 * DAY) * max(row["stability"], 0.1)
    return row["strength"] * math.exp(-(now - row["last_seen_at"]) / half_life)


def _reinforce(conn: sqlite3.Connection, mem_id: int, now: float) -> None:
    """Strengthen a memory because it was just used (salience).

    Stability only grows on SPACED reuse (gap >= 1h; Cepeda spacing effect), so
    hammering a memory within one session does not make it permanent.
    """
    row = conn.execute(
        "SELECT last_seen_at, stability FROM memories WHERE id=?", (mem_id,)
    ).fetchone()
    if row is None:
        return
    spaced = (now - row["last_seen_at"]) >= HOUR
    new_stability = min(row["stability"] + 0.1, MAX_STABILITY) if spaced else row["stability"]
    conn.execute(
        "UPDATE memories SET access_count = access_count + 1, "
        "last_seen_at = ?, stability = ? WHERE id = ?",
        (now, new_stability, mem_id),
    )


def _tokens(text: str) -> set[str]:
    """Lowercase word-token set used for cheap keyword-overlap dedup."""
    return {t for t in "".join(c.lower() if c.isalnum() else " " for c in text).split() if t}


def _overlap(a: str, b: str) -> float:
    """Jaccard token overlap between two strings, in [0, 1]."""
    ta, tb = _tokens(a), _tokens(b)
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / len(ta | tb)


def remember(
    content: str,
    tier: str = "episodic",
    source: Optional[str] = None,
    db_path: Path = DB_PATH,
) -> int:
    """Store a memory verbatim (add-only).

    Exact duplicates (by MD5) and near-duplicates (token overlap >= DEDUP_SIMILARITY)
    reinforce the existing memory instead of inserting. Contradictions are NOT merged:
    a changed fact is simply added, and the stale one fades via decay.

    Args:
        content: The memory text, stored without summarization.
        tier: One of identity|critical|working|long_term|episodic.
        source: Optional provenance string (file, session id, ...).
        db_path: Database location.

    Returns:
        The row id of the new or reinforced memory.

    Raises:
        ValueError: If ``content`` is empty or ``tier`` is unknown.
    """
    content = content.strip()
    if not content:
        raise ValueError("content must not be empty")
    valid = set(ALWAYS_ON) | {"working", "long_term", "episodic"}
    if tier not in valid:
        raise ValueError(f"unknown tier {tier!r}; expected one of {sorted(valid)}")

    now = time.time()
    conn = connect(db_path)
    with conn:
        existing = conn.execute(
            "SELECT id FROM memories WHERE content_md5 = ?", (_md5(content),)
        ).fetchone()
        if existing:  # exact dup -> reinforce
            _reinforce(conn, existing["id"], now)
            return int(existing["id"])

        # Cheap near-dup check against same-tier candidates sharing any token.
        for cand in _fts_candidates(conn, content, limit=10):
            if _overlap(content, cand["content"]) >= DEDUP_SIMILARITY:
                _reinforce(conn, cand["id"], now)
                return int(cand["id"])

        cur = conn.execute(
            "INSERT INTO memories (content, tier, source, created_at, last_seen_at, "
            "content_md5) VALUES (?, ?, ?, ?, ?, ?)",
            (content, tier, source, now, now, _md5(content)),
        )
        return int(cur.lastrowid)


def _fts_candidates(conn: sqlite3.Connection, query: str, limit: int) -> list[sqlite3.Row]:
    """Return FTS5 matches for ``query`` with BM25 scores (lower rank = better)."""
    fts_query = " OR ".join(_tokens(query)) or query
    try:
        return conn.execute(
            "SELECT m.*, bm25(memories_fts) AS bm25 FROM memories_fts "
            "JOIN memories m ON m.id = memories_fts.rowid "
            "WHERE memories_fts MATCH ? ORDER BY bm25 LIMIT ?",
            (fts_query, limit),
        ).fetchall()
    except sqlite3.OperationalError:
        return []


def recall(query: str, k: int = 6, db_path: Path = DB_PATH) -> list[dict]:
    """Retrieve the most relevant memories via multi-signal rank fusion.

    Fuses keyword relevance (FTS5/BM25) with recency/decay. Retrieved memories are
    reinforced (salience). Always-on tiers are returned by ``build_context``, not here.

    Args:
        query: Free-text search.
        k: Number of memories to return.
        db_path: Database location.

    Returns:
        A list of dicts (content, tier, score, ...) ordered best-first.
    """
    now = time.time()
    conn = connect(db_path)
    rows = _fts_candidates(conn, query, limit=max(k * 4, 24))
    if not rows:
        return []
    # Normalize BM25 (more-negative is better in SQLite) to [0, 1].
    bms = [r["bm25"] for r in rows]
    lo, hi = min(bms), max(bms)
    span = (hi - lo) or 1.0

    scored = []
    for r in rows:
        if r["tier"] in ALWAYS_ON:
            continue  # always-on handled separately
        kw = 1.0 - (r["bm25"] - lo) / span
        rank = 0.7 * kw + 0.3 * _score(r, now)
        scored.append((rank, r))

    scored.sort(key=lambda t: t[0], reverse=True)
    top = scored[:k]
    with conn:
        for _, r in top:
            _reinforce(conn, r["id"], now)
    return [
        {
            "id": r["id"],
            "content": r["content"],
            "tier": r["tier"],
            "score": round(rank, 4),
            "source": r["source"],
        }
        for rank, r in top
    ]


def build_context(query: str = "", db_path: Path = DB_PATH) -> str:
    """Assemble the session context: always-on tier + searched matches.

    This is the progressive-disclosure entry point. Call it at session start (with no
    query, for just the always-on tier) or before answering (with a query).

    Args:
        query: Optional search to add ``long_term``/``episodic`` matches.
        db_path: Database location.

    Returns:
        A markdown string ready to inject into the agent's context.
    """
    conn = connect(db_path)
    pinned = conn.execute(
        "SELECT content, tier FROM memories WHERE tier IN (?, ?) "
        "ORDER BY tier DESC, created_at",
        ALWAYS_ON,
    ).fetchall()

    parts: list[str] = []
    if pinned:
        parts.append("## Always-on memory")
        parts += [f"- ({r['tier']}) {r['content']}" for r in pinned]
    if query:
        hits = recall(query, db_path=db_path)
        if hits:
            parts.append("\n## Relevant memories")
            parts += [f"- {h['content']}" for h in hits]
    return "\n".join(parts)


def maintain(db_path: Path = DB_PATH) -> dict:
    """Run the background loop: decay-forget down, promote up.

    Should be called periodically (e.g. on session end). Working memory is flushed,
    faded memories are deleted, and memories proven useful are promoted up a tier.

    Args:
        db_path: Database location.

    Returns:
        A summary dict: {"flushed": n, "forgotten": n, "promoted": n}.
    """
    now = time.time()
    conn = connect(db_path)
    summary = {"flushed": 0, "forgotten": 0, "promoted": 0}
    with conn:
        cur = conn.execute("DELETE FROM memories WHERE tier = 'working'")
        summary["flushed"] = cur.rowcount or 0

        for r in conn.execute(
            "SELECT * FROM memories WHERE tier NOT IN (?, ?)", ALWAYS_ON
        ).fetchall():
            if _score(r, now) < FORGET_THRESHOLD:
                conn.execute("DELETE FROM memories WHERE id = ?", (r["id"],))
                summary["forgotten"] += 1
            elif r["tier"] == "episodic" and r["access_count"] >= PROMOTE_EPISODIC_AT:
                conn.execute("UPDATE memories SET tier='long_term' WHERE id=?", (r["id"],))
                summary["promoted"] += 1
            elif r["tier"] == "long_term" and r["access_count"] >= PROMOTE_LONG_TERM_AT:
                conn.execute("UPDATE memories SET tier='critical' WHERE id=?", (r["id"],))
                summary["promoted"] += 1
    return summary


def export_markdown(vault_dir: str | Path, db_path: Path = DB_PATH) -> int:
    """Mirror non-working memories to an Obsidian-readable vault (optional layer).

    Each memory becomes ``<vault>/<tier>/<id>.md`` with YAML frontmatter, so Obsidian
    can be the human-facing read/edit interface while SQLite stays the backend.

    Args:
        vault_dir: Destination vault root.
        db_path: Database location.

    Returns:
        The number of files written.
    """
    vault = Path(vault_dir)
    conn = connect(db_path)
    now = time.time()
    written = 0
    for r in conn.execute("SELECT * FROM memories WHERE tier != 'working'").fetchall():
        folder = vault / r["tier"]
        folder.mkdir(parents=True, exist_ok=True)
        fm = (
            f"---\ntier: {r['tier']}\nstrength: {round(_score(r, now), 4)}\n"
            f"created: {r['created_at']}\nlast_seen: {r['last_seen_at']}\n"
            f"access_count: {r['access_count']}\n---\n\n{r['content']}\n"
        )
        (folder / f"{r['id']}.md").write_text(fm, encoding="utf-8")
        written += 1
    return written


def _main(argv: Optional[Iterable[str]] = None) -> int:
    """CLI dispatcher so shell hooks can drive the engine."""
    p = argparse.ArgumentParser(description="Lightweight agent memory engine")
    sub = p.add_subparsers(dest="cmd", required=True)

    pr = sub.add_parser("remember")
    pr.add_argument("content")
    pr.add_argument("--tier", default="episodic")
    pr.add_argument("--source", default=None)

    pc = sub.add_parser("recall")
    pc.add_argument("query")
    pc.add_argument("-k", type=int, default=6)

    pctx = sub.add_parser("context")
    pctx.add_argument("query", nargs="?", default="")

    sub.add_parser("maintain")

    pe = sub.add_parser("export")
    pe.add_argument("vault_dir")

    args = p.parse_args(list(argv) if argv is not None else None)
    if args.cmd == "remember":
        print(remember(args.content, tier=args.tier, source=args.source))
    elif args.cmd == "recall":
        for h in recall(args.query, k=args.k):
            print(f"[{h['score']}] ({h['tier']}) {h['content']}")
    elif args.cmd == "context":
        print(build_context(args.query))
    elif args.cmd == "maintain":
        print(maintain())
    elif args.cmd == "export":
        print(f"wrote {export_markdown(args.vault_dir)} files")
    return 0


if __name__ == "__main__":
    raise SystemExit(_main())
