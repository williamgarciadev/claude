"""Tests for the memory_core reference engine.

Covers the three required cases from CLAUDE.md: expected use, an edge case, and a
failure case. Run with: ``pytest memory-architect/templates/tests -v``.

The engine module lives one directory up; we import it by path so the tests run
regardless of the install location.
"""

from __future__ import annotations

import importlib.util
import time
from pathlib import Path

import pytest

# Load memory_core.py by path (it is a template, not an installed package).
_CORE_PATH = Path(__file__).resolve().parents[1] / "memory_core.py"
_spec = importlib.util.spec_from_file_location("memory_core", _CORE_PATH)
mc = importlib.util.module_from_spec(_spec)
assert _spec and _spec.loader
_spec.loader.exec_module(mc)  # type: ignore[union-attr]


@pytest.fixture()
def db(tmp_path: Path) -> Path:
    """Return a fresh, isolated database path for each test."""
    return tmp_path / "memory.db"


def test_expected_use_remember_and_recall(db: Path) -> None:
    """Storing a fact and recalling it by keyword returns that fact."""
    mc.remember("The deploy script lives at scripts/deploy.sh", db_path=db)
    mc.remember("User prefers TypeScript over JavaScript", tier="long_term", db_path=db)

    hits = mc.recall("deploy script", db_path=db)

    assert hits, "expected at least one recall hit"
    assert "deploy.sh" in hits[0]["content"]


def test_edge_case_decay_then_promotion(db: Path) -> None:
    """An untouched memory is forgotten; a thrice-seen one is promoted."""
    forget_id = mc.remember("ephemeral note nobody references again", db_path=db)
    keep_id = mc.remember("important recurring fact about the auth flow", db_path=db)

    conn = mc.connect(db)
    # Age the forgettable memory far past its episodic half-life.
    old = time.time() - 30 * mc.DAY
    with conn:
        conn.execute("UPDATE memories SET last_seen_at=? WHERE id=?", (old, forget_id))
        # Make the keeper look "seen 3x" and recently used.
        conn.execute(
            "UPDATE memories SET access_count=3, last_seen_at=? WHERE id=?",
            (time.time(), keep_id),
        )

    summary = mc.maintain(db_path=db)

    assert summary["forgotten"] >= 1
    assert summary["promoted"] >= 1
    row = mc.connect(db).execute(
        "SELECT tier FROM memories WHERE id=?", (keep_id,)
    ).fetchone()
    assert row["tier"] == "long_term"


def test_failure_case_empty_and_duplicate(db: Path) -> None:
    """Empty content raises; exact duplicates reinforce rather than duplicate."""
    with pytest.raises(ValueError):
        mc.remember("   ", db_path=db)

    first = mc.remember("a single unique fact", db_path=db)
    second = mc.remember("a single unique fact", db_path=db)  # exact dup

    assert first == second  # same row reinforced, not a new insert
    count = mc.connect(db).execute("SELECT COUNT(*) AS c FROM memories").fetchone()["c"]
    assert count == 1
