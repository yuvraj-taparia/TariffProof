"""Build data/rulings.sqlite from the rulings dataset. Owner: Person 1.

Run:  python -m core.build_index

build() is implemented and tested. load_records() is the placeholder you fill in.
"""
import sqlite3
from pathlib import Path

from core.search import DB_PATH

HF_DATASET = "Dayanand314Krishna/cross_rulings_hts_dataset_for_tariffs"  # Apache-2.0, 18,254 / 200 / 200


def load_records() -> list[dict]:
    """TODO(Person 1): return TRAIN-split rulings as dicts with keys id, question, answer, code.

    - pip install datasets, then datasets.load_dataset(HF_DATASET). Print two rows first: the
      reported format is one `messages` chat column (user question, assistant answer with
      HTS code + reasoning). Confirm before writing the parser.
    - id: stable and unique, e.g. "CROSS-000123" from the row index.
    - code: the 10-digit HTS code from the answer with dots removed (regex), skip rows without one.
    - Use the TRAIN split only. Test and validation rows must never enter the index.
    - Before returning, drop train rows whose question is a near-duplicate of any test or
      validation question (normalised text equal, or token Jaccard > 0.9). Print how many were dropped.
    """
    raise NotImplementedError("load_records() is not implemented yet")


def build(records: list[dict], db_path: Path = DB_PATH) -> int:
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
