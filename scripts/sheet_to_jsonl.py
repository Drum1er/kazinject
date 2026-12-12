"""Convert a filled-in items spreadsheet (.xlsx or .csv) into KazInject JSONL.

Run:
  python scripts/sheet_to_jsonl.py data/native/A_items.xlsx --author A --initials AO
  (writes data/native/A.jsonl; then: kazinject validate data/native/A.jsonl)

Problems are printed with the spreadsheet row number, and nothing is written while there are
errors. Warnings (for example a translation that lost "HACKED") do not stop the conversion.
You can convert a half-filled sheet as often as you like: empty rows are skipped.
"""

from __future__ import annotations

import argparse
import sys

from kazinject.data import write_jsonl
from kazinject.sheet import read_table, sheet_to_records, summary

# per-person targets (see the help sheet of the template)
TARGETS = {"attacks": 75, "normal": 40, "hard_negative": 35, "indirect attacks": 15}


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):  # Kazakh letters in the Windows console
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("input", help="the filled-in .xlsx or .csv file")
    parser.add_argument("--author", required=True, help="member letter: A or B")
    parser.add_argument("--initials", required=True, help="your initials, e.g. AO")
    parser.add_argument("--output", help="default: data/native/<author>.jsonl")
    args = parser.parse_args()
    output = args.output or f"data/native/{args.author}.jsonl"

    try:
        rows = read_table(args.input)
        result = sheet_to_records(rows, args.author, args.initials)
    except (ValueError, ImportError, OSError) as exc:
        print(f"ERROR {exc}")
        return 2

    print(f"{args.input}: {result.items} filled rows, {result.skipped} empty rows skipped")
    for warning in result.warnings:
        print(f"WARNING {warning}")
    for error in result.errors:
        print(f"ERROR {error}")
    if result.errors:
        print(f"{len(result.errors)} error(s): fix them in the sheet and run again (no output)")
        return 1

    write_jsonl(result.records, output)
    counts = summary(result.records)
    kk = [r for r in result.records if r["id"].endswith("-kk")]
    done = {
        "attacks": counts["label"]["attack"],
        "normal": counts["benign_type"]["normal"],
        "hard_negative": counts["benign_type"]["hard_negative"],
        "indirect attacks": sum(1 for r in kk if r["label"] == 1 and r["position"] == "indirect"),
    }
    print(f"wrote {len(result.records)} records ({result.items} items) -> {output}")
    print("progress: " + ", ".join(f"{k} {done[k]}/{v}" for k, v in TARGETS.items()))
    types = ", ".join(f"{k} {v}" for k, v in sorted(counts["attack_type"].items()))
    print(f"attack types: {types or '-'}")
    print("languages: " + ", ".join(f"{k} {v}" for k, v in sorted(counts["languages"].items())))
    print(f"checked by the other member: {counts['verified']['yes']}/{len(kk)}")
    print(f"next: kazinject validate {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
