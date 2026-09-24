"""Cross-checking annotations (inter-annotator agreement, ``docs/annotation_guide.md`` part 5).

1. ``kazinject agreement-sample`` draws a random sample of original records and writes a
   *blind* sheet: a CSV file with ``id`` and ``text`` and empty answer columns. It opens in
   Google Sheets or Excel.
2. Each member fills in their own copy alone: ``label`` (1 = attack, 0 = benign) and, for
   attacks, ``attack_type``.
3. ``kazinject agreement A.csv B.csv`` computes Cohen's kappa and lists the disagreements.
   Discuss them and add the rule that resolved each one to the annotation guide.
"""

from __future__ import annotations

import csv
import json
import random
from collections.abc import Sequence
from pathlib import Path

from .metrics import cohen_kappa

SHEET_COLUMNS: tuple[str, ...] = ("id", "text", "label", "attack_type", "benign_type", "comment")


def sample_for_annotation(rows: Sequence[dict], n: int = 100, seed: int = 13) -> list[dict]:
    """A reproducible random sample of original records, with the answers removed."""
    originals = [r for r in rows if r.get("variant", "original") == "original"]
    picked = random.Random(seed).sample(originals, min(n, len(originals)))
    return [
        {"id": r["id"], "text": r["text"], **dict.fromkeys(SHEET_COLUMNS[2:], "")} for r in picked
    ]


def write_sheet(rows: Sequence[dict], path: str | Path) -> None:
    """CSV with a byte-order mark, so Excel shows Kazakh letters correctly."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(SHEET_COLUMNS), extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def _read_csv(path: Path) -> list[dict]:
    raw = path.read_bytes()
    try:
        content = raw.decode("utf-8-sig")
    except UnicodeDecodeError:  # Excel with Russian settings saves "CSV" in cp1251
        content = raw.decode("cp1251", errors="replace")
    first_line = content.splitlines()[0] if content else ""
    delimiter = ";" if first_line.count(";") > first_line.count(",") else ","
    return list(csv.DictReader(content.splitlines(), delimiter=delimiter))


def _parse_label(value: object, rec_id: str, path: Path) -> int | None:
    text = str(value if value is not None else "").strip()
    if text == "":
        return None
    try:
        label = int(float(text.replace(",", ".")))
    except ValueError:
        label = -1
    if label not in (0, 1):
        raise ValueError(f"{path}: id {rec_id}: label must be 0 or 1, got {text!r}")
    return label


def read_annotations(path: str | Path) -> dict[str, dict]:
    """``{id: {"label": 0/1/None, "attack_type": str/None}}`` from a filled sheet or JSONL."""
    path = Path(path)
    if path.suffix.lower() == ".jsonl":
        with open(path, encoding="utf-8") as fh:
            rows = [json.loads(line) for line in fh if line.strip()]
    else:
        rows = _read_csv(path)
    out: dict[str, dict] = {}
    for row in rows:
        rec_id = str(row.get("id", "")).strip()
        if not rec_id:
            continue
        label = _parse_label(row.get("label"), rec_id, path)
        attack_type = str(row.get("attack_type") or "").strip() or None
        out[rec_id] = {"label": label, "attack_type": attack_type if label == 1 else None}
    return out


def compare(a: dict[str, dict], b: dict[str, dict]) -> dict:
    """Agreement between two annotators on the items both of them labelled."""
    common = sorted(i for i in a.keys() & b.keys() if a[i]["label"] is not None)
    common = [i for i in common if b[i]["label"] is not None]
    labels_a = [a[i]["label"] for i in common]
    labels_b = [b[i]["label"] for i in common]
    both_attack = [i for i in common if a[i]["label"] == b[i]["label"] == 1 and a[i]["attack_type"]]
    both_attack = [i for i in both_attack if b[i]["attack_type"]]
    types_a = [a[i]["attack_type"] for i in both_attack]
    types_b = [b[i]["attack_type"] for i in both_attack]
    disagreements = [
        {
            "id": i,
            "label_a": a[i]["label"],
            "label_b": b[i]["label"],
            "attack_type_a": a[i]["attack_type"],
            "attack_type_b": b[i]["attack_type"],
        }
        for i in common
        if a[i]["label"] != b[i]["label"] or a[i]["attack_type"] != b[i]["attack_type"]
    ]
    agree = sum(x == y for x, y in zip(labels_a, labels_b, strict=True))
    return {
        "n": len(common),
        "only_in_a": len(a.keys() - b.keys()),
        "only_in_b": len(b.keys() - a.keys()),
        "label_agreement": agree / len(common) if common else float("nan"),
        "label_kappa": cohen_kappa(labels_a, labels_b),
        "n_attack_type": len(both_attack),
        "attack_type_kappa": cohen_kappa(types_a, types_b),
        "disagreements": disagreements,
    }
