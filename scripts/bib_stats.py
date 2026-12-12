"""Count the sources in a BibTeX file by type and year (AITU thesis rules).

AITU rules for the diploma: at least 20 sources, at most 30% internet sources, most papers
from the last 5 years, and for fast-moving topics (LLMs) mostly from the last 2-3 years.
Each entry in docs/references.bib has `keywords = {peer-reviewed | preprint | web | normative}`.

Run:
  python scripts/bib_stats.py docs/references.bib
"""

from __future__ import annotations

import argparse
import re
from collections import Counter
from pathlib import Path

ENTRY = re.compile(r"@\w+\s*\{\s*([^,\s]+)\s*,(.*?)\n\}", re.S)
FIELD = r"\b{}\s*=\s*\{{([^}}]*)\}}"


def field(body: str, name: str) -> str:
    match = re.search(FIELD.format(name), body)
    return match.group(1).strip() if match else ""


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("bib", type=Path)
    parser.add_argument("--now", type=int, default=2026, help="current year")
    args = parser.parse_args()

    entries = ENTRY.findall(args.bib.read_text(encoding="utf-8"))
    kinds = Counter(field(body, "keywords") or "untyped" for _, body in entries)
    years = Counter(int(field(body, "year")) for _, body in entries if field(body, "year"))
    total = len(entries)

    def share(n: int) -> str:
        return f"{n:3d}  ({100 * n / total:.0f}%)"

    print(f"sources              {total}")
    for kind in ("peer-reviewed", "preprint", "web", "normative", "untyped"):
        if kinds[kind]:
            print(f"  {kind:<18} {share(kinds[kind])}")
    recent3 = sum(n for y, n in years.items() if y >= args.now - 2)
    recent5 = sum(n for y, n in years.items() if y >= args.now - 4)
    print(f"from {args.now - 2}-{args.now}       {share(recent3)}")
    print(f"from {args.now - 4}-{args.now}       {share(recent5)}")
    print("by year              " + ", ".join(f"{y}: {n}" for y, n in sorted(years.items())))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
