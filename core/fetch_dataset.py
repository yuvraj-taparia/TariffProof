"""One-off conversion of the CROSS rulings dataset into the files this repo ships. Owner: Person 1.

Runs on a laptop only, never on the server. Standard library only.

    1. Download train.jsonl, validation.jsonl and test.jsonl from
       https://huggingface.co/datasets/Dayanand314Krishna/cross_rulings_hts_dataset_for_tariffs
       (Apache-2.0) into some folder.
    2. python -m core.fetch_dataset <that folder>

Real format (checked on download): JSON Lines, one object per line with a single key `messages`:
    [{"role": "user", "content": "What is the HTS US Code for ...?"},
     {"role": "assistant", "content": "HTS US Code -> 8477.10.9015; 8480.71.8045\nReasoning -> ..."}]
A ruling can list several codes. The first one is treated as the primary code.

Writes:
    core/data/rulings.jsonl.gz   TRAIN split only, near-duplicates of held-out questions removed
    eval/heldout.jsonl.gz        test + validation, gold codes, never indexed
    core/data/stats.json         row counts for the write-up
"""
import gzip
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CORPUS_GZ = ROOT / "core" / "data" / "rulings.jsonl.gz"
HELDOUT_GZ = ROOT / "eval" / "heldout.jsonl.gz"
STATS = ROOT / "core" / "data" / "stats.json"
DATASET = "Dayanand314Krishna/cross_rulings_hts_dataset_for_tariffs"

# 4.2, 4.2.2, 4.2.4 or 4.2.2.2 digit groups, e.g. 8477.10.9015
CODE_RE = re.compile(r"(?<![\d.])\d{4}\.\d{2}(?:\.\d{4}|\.\d{2}(?:\.\d{2})?)?(?![\d])")
JACCARD_LIMIT = 0.9


def extract_codes(answer: str) -> list[str]:
    """HTS codes from the 'HTS US Code -> ...' header of an answer, digits only, in order."""
    header = answer.split("Reasoning ->", 1)[0]
    codes = [re.sub(r"\D", "", match) for match in CODE_RE.findall(header)]
    return [code for code in dict.fromkeys(codes) if len(code) in (6, 8, 10)]


def primary_code(codes: list[str]) -> str | None:
    """First 10-digit code if there is one, otherwise the first code."""
    for code in codes:
        if len(code) == 10:
            return code
    return codes[0] if codes else None


def normalise(text: str) -> str:
    return " ".join(re.findall(r"[a-z0-9]+", text.lower()))


def _read(path: Path) -> list[tuple[str, str]]:
    rows = []
    with open(path, encoding="utf-8") as handle:
        for line in handle:
            if not line.strip():
                continue
            messages = json.loads(line).get("messages") or []
            user = next((m.get("content", "") for m in messages if m.get("role") == "user"), "")
            assistant = next((m.get("content", "") for m in messages if m.get("role") == "assistant"), "")
            rows.append((str(user), str(assistant)))
    return rows


def _write_gz(path: Path, records: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(path, "wt", encoding="utf-8", compresslevel=9) as handle:
        for record in records:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")


def main(source: str) -> None:
    folder = Path(source)
    heldout, heldout_norm, heldout_tokens = [], set(), []
    skipped_heldout = 0
    for split, prefix in (("test", "TEST"), ("validation", "VAL")):
        for index, (question, answer) in enumerate(_read(folder / f"{split}.jsonl")):
            codes = extract_codes(answer)
            norm = normalise(question)
            heldout_norm.add(norm)
            heldout_tokens.append(set(norm.split()))
            if not codes:
                skipped_heldout += 1
                continue
            heldout.append({"id": f"{prefix}-{index:03d}", "split": split, "question": question,
                            "code": primary_code(codes), "codes": codes})

    kept, dropped_duplicate, skipped_no_code = [], 0, 0
    train = _read(folder / "train.jsonl")
    for index, (question, answer) in enumerate(train):
        codes = extract_codes(answer)
        if not codes:
            skipped_no_code += 1
            continue
        norm = normalise(question)
        tokens = set(norm.split())
        duplicate = norm in heldout_norm
        if not duplicate and tokens:
            for other in heldout_tokens:
                overlap = len(tokens & other)
                if overlap and overlap / len(tokens | other) > JACCARD_LIMIT:
                    duplicate = True
                    break
        if duplicate:
            dropped_duplicate += 1
            continue
        kept.append({"id": f"CROSS-{index:06d}", "question": question, "answer": answer,
                     "code": primary_code(codes)})

    _write_gz(CORPUS_GZ, kept)
    _write_gz(HELDOUT_GZ, heldout)
    stats = {
        "dataset": DATASET, "licence": "Apache-2.0",
        "train_rows": len(train), "train_kept": len(kept),
        "train_dropped_near_duplicate_of_heldout": dropped_duplicate,
        "train_skipped_no_code": skipped_no_code,
        "heldout_rows": len(heldout), "heldout_skipped_no_code": skipped_heldout,
        "jaccard_limit": JACCARD_LIMIT,
    }
    STATS.write_text(json.dumps(stats, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(stats, indent=2))
    print(f"{CORPUS_GZ.name}: {CORPUS_GZ.stat().st_size / 1e6:.2f} MB, "
          f"{HELDOUT_GZ.name}: {HELDOUT_GZ.stat().st_size / 1e3:.1f} KB")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: python -m core.fetch_dataset <folder with train.jsonl, validation.jsonl, test.jsonl>")
    main(sys.argv[1])
