"""Corpus loading, index auto-build and benchmark plumbing:  pytest -q"""
import gzip
import json

import pytest

from core import build_index, eval as bench, search
from core.fetch_dataset import extract_codes, normalise, primary_code

RECORDS = [
    {"id": "CROSS-000001", "question": "What is the HTS US Code for a stainless steel vacuum bottle?",
     "answer": "HTS US Code -> 9617.00.1000\nReasoning -> Vacuum flasks.", "code": "9617001000"},
    {"id": "CROSS-000002", "question": "What is the HTS US Code for wireless bluetooth headphones?",
     "answer": "HTS US Code -> 8518.30.2000\nReasoning -> Headphones.", "code": "8518302000"},
]


def write_gz(path, lines):
    with gzip.open(path, "wt", encoding="utf-8") as handle:
        for line in lines:
            handle.write((line if isinstance(line, str) else json.dumps(line)) + "\n")


@pytest.fixture()
def corpus(tmp_path, monkeypatch):
    gz = tmp_path / "rulings.jsonl.gz"
    write_gz(gz, RECORDS)
    monkeypatch.setattr(search, "CORPUS_GZ", gz)
    monkeypatch.setattr(search, "DB_PATH", tmp_path / "index" / "rulings.sqlite")
    return gz


# ---------- code extraction ----------

@pytest.mark.parametrize("answer, expected", [
    ("HTS US Code -> 8477.10.9015; 8480.71.8045\nReasoning -> under 9999.99.9999", ["8477109015", "8480718045"]),
    ("HTS US Code -> 6111.20.1000\nReasoning -> x", ["6111201000"]),
    ("HTS US Code -> 7307.19.90\nReasoning -> x", ["73071990"]),
    ("HTS US Code -> 8518.30\nReasoning -> x", ["851830"]),
    ("HTS US Code -> 6210.40.50.31", ["6210405031"]),
    ("HTS US Code -> unknown\nReasoning -> maybe 8518.30.2000", []),
    ("HTS US Code -> 12345.67.8901, 1.2.3", []),
])
def test_extract_codes(answer, expected):
    assert extract_codes(answer) == expected


def test_primary_code_prefers_ten_digits():
    assert primary_code(["851830", "8518302000"]) == "8518302000"
    assert primary_code(["73071990"]) == "73071990"
    assert primary_code([]) is None


def test_normalise_ignores_case_and_punctuation():
    assert normalise("Boys' Rain-Jacket,  100% polyester!") == "boys rain jacket 100 polyester"


@pytest.mark.parametrize("reply, expected", [
    ('{"hts_code": "8518.30.2000"}', "8518302000"),
    ("The code is 6210405031.", "6210405031"),
    ("Heading 8518, subheading 8518.30", "851830"),
    ("no idea", None),
    ("", None),
])
def test_eval_extract_code(reply, expected):
    assert bench.extract_code(reply) == expected


# ---------- load_records ----------

def test_load_records_streams_valid_rows_and_skips_bad_ones(tmp_path):
    gz = tmp_path / "c.jsonl.gz"
    write_gz(gz, [RECORDS[0], "", {"id": "X", "question": "q"}, {**RECORDS[1], "extra": "dropped"},
                  {"id": 5, "question": "q", "answer": "a", "code": "1"}])
    rows = list(build_index.load_records(gz))
    assert [row["id"] for row in rows] == ["CROSS-000001", "CROSS-000002"]
    assert set(rows[1]) == {"id", "question", "answer", "code"}


def test_bundled_corpus_and_heldout_do_not_overlap():
    corpus_questions = {normalise(row["question"]) for row in build_index.load_records()}
    heldout = bench.load_heldout(10_000)
    assert len(corpus_questions) > 10_000 and len(heldout) == 400
    assert not corpus_questions & {normalise(row["question"]) for row in heldout}
    assert all(len(row["code"]) in (8, 10) for row in heldout)


# ---------- ensure_index ----------

def test_ensure_index_builds_once_and_searches(corpus):
    assert search.backend() == "mock"
    assert search.ensure_index() == "sqlite"
    built = search.DB_PATH.stat().st_mtime_ns
    assert search.ensure_index() == "sqlite" and search.DB_PATH.stat().st_mtime_ns == built

    hits = search.search_rulings("What is the HTS US Code for a vacuum bottle of stainless steel?", k=3)
    assert hits[0]["ruling_id"] == "CROSS-000001" and hits[0]["code"] == "9617001000"
    assert search.ruling_exists("CROSS-000002") and not search.ruling_exists("CROSS-999999")
    assert search.ruling_exists("MOCK-0001")       # mock-mode answers stay valid next to a real index


def test_ensure_index_survives_a_corrupt_corpus(corpus):
    corpus.write_bytes(b"this is not gzip")
    assert search.ensure_index() == "mock"
    assert not search.DB_PATH.exists()
    assert not search.DB_PATH.with_name(search.DB_PATH.name + ".tmp").exists()
    assert search.search_rulings("wireless bluetooth headphones")[0]["ruling_id"].startswith("MOCK-")


def test_ensure_index_without_corpus_stays_on_mock(tmp_path, monkeypatch):
    monkeypatch.setattr(search, "CORPUS_GZ", tmp_path / "missing.jsonl.gz")
    monkeypatch.setattr(search, "DB_PATH", tmp_path / "rulings.sqlite")
    assert search.ensure_index() == "mock"


def test_stopwords_are_dropped_but_never_empty_the_query():
    assert search._keywords("What is the HTS US Code for a steel bottle?") == "steel bottle"
    assert search._keywords("the of a") == ""


# ---------- benchmark plumbing ----------

def test_retrieval_arm_and_model_arm_with_a_fake_model(corpus):
    search.ensure_index()
    rows = [
        {"id": "T1", "question": "What is the HTS US Code for a vacuum insulated steel bottle?",
         "code": "9617001000", "codes": ["9617001000"]},
        {"id": "T2", "question": "What is the HTS US Code for bluetooth headphones with microphone?",
         "code": "8518309000", "codes": ["8518309000"]},
    ]
    arm = bench.retrieval_arm(rows)
    assert arm["name"] == "bm25_top1_no_model" and arm["n"] == 2
    assert arm["acc6"] == 1.0 and arm["acc10"] == 0.5 and arm["top3_acc6"] == 1.0
    assert arm["cost_per_1k_usd"] == 0.0 and len(arm["acc6_ci"]) == 2

    seen = []

    def fake(messages):
        seen.append(messages)
        if "bottle" in messages[1]["content"]:
            return '{"hts_code": "9617.00.1000"}', 0.002
        raise TimeoutError("slow")

    result = bench.run_model_arm("open_retrieval", "fake/model", rows, fake, use_retrieval=True,
                                 workers=1, cache_dir=None)
    assert result["acc6"] == 0.5 and result["errors"] == 1 and result["coverage"] == 0.5
    assert result["cost_per_1k_usd"] == 2.0
    assert "CROSS-000001" in seen[0][1]["content"] and seen[0][0]["role"] == "system"


def test_model_arms_exit_cleanly_without_keys(monkeypatch):
    for name in ("NEBIUS_API_KEY", "BASELINE_API_KEY", "BASELINE_MODEL"):
        monkeypatch.delenv(name, raising=False)
    with pytest.raises(SystemExit) as open_exit:
        bench._open_call()
    with pytest.raises(SystemExit) as closed_exit:
        bench._closed_call()
    assert "NEBIUS_API_KEY" in str(open_exit.value) and "BASELINE_API_KEY" in str(closed_exit.value)


def test_bootstrap_interval_brackets_the_mean():
    low, high = bench.bootstrap_ci([True] * 60 + [False] * 40)
    assert 0.45 < low < 0.6 < high < 0.75
