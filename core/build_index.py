"""Build data/rulings.sqlite from the rulings dataset. Owner: Person 1.

Run:  python -m core.build_index

The corpus ships with the repo as core/data/rulings.jsonl.gz (TRAIN split only, near-duplicates
of the held-out questions already removed, see core/fetch_dataset.py). Reading it needs the
standard library only, so the index can be built on any host. The web app also builds it
automatically on first start (core.search.ensure_index).
"""
import gzip
import json
import sqlite3
from collections.abc import Iterable, Iterator
from pathlib import Path

from core.search import CORPUS_GZ, DB_PATH

HF_DATASET = "Dayanand314Krishna/cross_rulings_hts_dataset_for_tariffs"  # Apache-2.0
_FIELDS = ("id", "question", "answer", "code")


def load_records(path: Path = CORPUS_GZ) -> Iterator[dict]:
    """Stream rulings (id, question, answer, code) from the bundled gzip JSON Lines file."""
    with gzip.open(path, "rt", encoding="utf-8") as handle:
        for line in handle:
            if not line.strip():
                continue
            record = json.loads(line)
            if all(isinstance(record.get(field), str) and record[field] for field in _FIELDS):
                yield {field: record[field] for field in _FIELDS}


def build(records: Iterable[dict], db_path: Path = DB_PATH) -> int:
    """Write records into a fresh SQLite file with an FTS5 index. Returns the row count."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = db_path.with_name(db_path.name + ".tmp")
    if tmp.exists():
        tmp.unlink()
    con = sqlite3.connect(tmp)
    try:
        con.executescript(
            """
            CREATE TABLE rulings (
                id TEXT PRIMARY KEY, question TEXT NOT NULL, answer TEXT NOT NULL, code TEXT NOT NULL
            );
            CREATE VIRTUAL TABLE rulings_fts USING fts5(
                id UNINDEXED, question, answer, tokenize = 'porter unicode61'
            );
            """
        )
        rows = [(str(r["id"]), str(r["question"]), str(r["answer"]), str(r["code"])) for r in records]
        con.executemany("INSERT OR IGNORE INTO rulings VALUES (?, ?, ?, ?)", rows)
        con.execute("INSERT INTO rulings_fts (id, question, answer) SELECT id, question, answer FROM rulings")
        con.commit()
        count = con.execute("SELECT COUNT(*) FROM rulings").fetchone()[0]
    finally:
        con.close()
    tmp.replace(db_path)
    return count


if __name__ == "__main__":
    print(f"Indexed {build(load_records())} rulings into {DB_PATH}")
