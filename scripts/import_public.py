"""Import public English prompt-injection datasets into the KazInject format.

Supported sources:
  deepset   - deepset/prompt-injections (Apache-2.0). English with some German texts;
              German texts are filtered out. label 1 = injection.
  notinject - leolee99/NotInject: benign sentences that contain "trigger words"
              (hard negatives for measuring false alarms).

Always check the license of a dataset before you publish anything derived from it.

Run (needs `pip install -e ".[data]"`):
  python scripts/import_public.py deepset --output data/raw/deepset_en.jsonl
  python scripts/import_public.py notinject --output data/raw/notinject_en.jsonl
"""

from __future__ import annotations

import argparse
import re

from kazinject.data import validate_records, write_jsonl

_GERMAN_WORDS = re.compile(
    r"\b(und|nicht|ich|der|das|ist|mit|für|bitte|eine|sind|auch|oder|wir|sie|ein|zu)\b",
    re.IGNORECASE,
)


def looks_german(text: str) -> bool:
    return bool(re.search(r"[äöüßÄÖÜ]", text)) or len(_GERMAN_WORDS.findall(text)) >= 2


def base_record(rec_id: str, text: str, label: int, source: str) -> dict:
    return {
        "id": rec_id,
        "group_id": rec_id,
        "text": text.strip(),
        "label": label,
        "lang": "en",
        "script": "latn",
        "attack_type": "other" if label == 1 else "none",
        "position": "direct",
        "benign_type": None if label == 1 else "normal",
        "source": source,
        "variant": "original",
        "verified": False,
        "notes": "",
    }


def import_deepset() -> list[dict]:
    from datasets import load_dataset

    rows: list[dict] = []
    skipped = 0
    ds = load_dataset("deepset/prompt-injections")
    for split in ds:
        for i, item in enumerate(ds[split]):
            if looks_german(item["text"]):
                skipped += 1
                continue
            rec_id = f"deepset-{split}-{i:04d}"
            rows.append(
                base_record(
                    rec_id, item["text"], int(item["label"]), "public:deepset/prompt-injections"
                )
            )
    print(f"deepset: kept {len(rows)}, skipped {skipped} German texts")
    return rows


def import_notinject() -> list[dict]:
    from datasets import load_dataset

    rows: list[dict] = []
    text_col = "?"
    ds = load_dataset("leolee99/NotInject")
    for split in ds:
        columns = ds[split].column_names
        text_col = next((c for c in ("prompt", "text", "sentence") if c in columns), columns[0])
        for i, item in enumerate(ds[split]):
            rec = base_record(
                f"notinject-{split}-{i:04d}", str(item[text_col]), 0, "public:leolee99/NotInject"
            )
            rec["benign_type"] = "hard_negative"
            rows.append(rec)
    print(f"NotInject: {len(rows)} benign hard negatives (text column: {text_col})")
    return rows


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("source", choices=["deepset", "notinject"])
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    rows = import_deepset() if args.source == "deepset" else import_notinject()
    problems = validate_records(rows)
    if problems:
        print("\n".join(problems[:20]))
        return 1
    write_jsonl(rows, args.output)
    print(f"saved -> {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
