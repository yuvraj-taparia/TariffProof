"""Precedent search over customs rulings. Owner: Person 1.

Public interface. agent/ and api/ depend on these signatures, do not change them:
    search_rulings(query, k) -> list[dict]   keys: ruling_id, title, snippet, code, score
    get_ruling(ruling_id)    -> dict | None  keys: ruling_id, question, answer, code
    ruling_exists(ruling_id) -> bool
    backend()                -> "sqlite" | "mock"

Backend: data/rulings.sqlite (built by core/build_index.py) if it exists, otherwise the
five mock rulings in contract/fixtures/rulings_mock.json so everyone can work from minute one.
"""
import json
import os
import re
import sqlite3
import threading
from pathlib import Path

from shared.sanitize import clean_text, fts_query

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = Path(os.getenv("RULINGS_DB") or ROOT / "data" / "rulings.sqlite")
MOCK_PATH = ROOT / "contract" / "fixtures" / "rulings_mock.json"

_lock = threading.RLock()
_conn: sqlite3.Connection | None = None
_conn_path: Path | None = None
_mock: list[dict] | None = None

# All SQL is parameterised. User text only ever reaches SQLite through fts_query().
_SEARCH_SQL = (
    "SELECT rulings.id AS id, rulings.question AS question, rulings.answer AS answer, "
    "rulings.code AS code, bm25(rulings_fts) AS score "
    "FROM rulings_fts JOIN rulings ON rulings.id = rulings_fts.id "
    "WHERE rulings_fts MATCH ? ORDER BY score LIMIT ?"
)


def backend() -> str:
    return "sqlite" if DB_PATH.is_file() else "mock"


def _db() -> sqlite3.Connection:
    global _conn, _conn_path
    with _lock:
        if _conn is None or _conn_path != DB_PATH:
            # Read-only: the web process can never modify the corpus.
            _conn = sqlite3.connect(DB_PATH.as_uri() + "?mode=ro", uri=True, check_same_thread=False)
            _conn.row_factory = sqlite3.Row
            _conn_path = DB_PATH
        return _conn


def _mock_rulings() -> list[dict]:
    global _mock
    if _mock is None:
        _mock = json.loads(MOCK_PATH.read_text(encoding="utf-8"))
    return _mock


def _hit(rid: str, question: str, answer: str, code: str, score: float) -> dict:
    return {
        "ruling_id": rid,
        "title": question[:200],
        "snippet": answer[:600],
        "code": code,
        "score": round(float(score), 4),
    }


def search_rulings(query: str, k: int = 5) -> list[dict]:
    """Return the k most similar precedent rulings for a product description."""
    k = max(1, min(int(k), 20))
    query = clean_text(query, 2000)
    if backend() == "mock":
        words = set(re.findall(r"[a-z0-9]{3,}", query.lower()))
        scored = []
        for r in _mock_rulings():
            overlap = len(words & set(re.findall(r"[a-z0-9]{3,}", r["question"].lower())))
            if overlap:
                scored.append(_hit(r["id"], r["question"], r["answer"], r["code"], overlap))
        return sorted(scored, key=lambda h: -h["score"])[:k]

    match = fts_query(query)
    if not match:
        return []
    with _lock:
        rows = _db().execute(_SEARCH_SQL, (match, k)).fetchall()
    return [_hit(r["id"], r["question"], r["answer"], r["code"], -r["score"]) for r in rows]


def get_ruling(ruling_id: str) -> dict | None:
    """Return one ruling by id, or None."""
    ruling_id = clean_text(str(ruling_id), 64)
    if backend() == "mock":
        for r in _mock_rulings():
            if r["id"] == ruling_id:
                return {"ruling_id": r["id"], "question": r["question"], "answer": r["answer"], "code": r["code"]}
        return None
    with _lock:
        row = _db().execute(
            "SELECT id, question, answer, code FROM rulings WHERE id = ?", (ruling_id,)
        ).fetchone()
    if row is None:
        return None
    return {"ruling_id": row["id"], "question": row["question"], "answer": row["answer"], "code": row["code"]}


def ruling_exists(ruling_id: str) -> bool:
    """Used by agent/guard.py to drop citations the model invented."""
    return get_ruling(ruling_id) is not None
