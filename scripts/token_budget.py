"""How much Kazakh, Russian and English text fits into a guard's context window?

Research question 4 ("token budget"): Llama Prompt Guard 2 reads only 512 tokens.
If Kazakh needs more tokens than English for the same content, a guard "sees" less of a
Kazakh text, and an injection placed at the end may be cut off.

The script uses *parallel* texts (the same group_id in several languages), so the
comparison is fair: same content, different language.

Run (on your laptop, needs `pip install -e ".[models]"`):
  python scripts/token_budget.py --data data/seed/seed_v0.jsonl \
      --models meta-llama/Llama-Prompt-Guard-2-86M Qwen/Qwen3Guard-Gen-0.6B
"""

from __future__ import annotations

import argparse
import statistics
from collections import defaultdict

from kazinject.data import read_jsonl


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--data", required=True)
    parser.add_argument("--models", nargs="+", required=True)
    parser.add_argument("--window", type=int, default=512)
    args = parser.parse_args()

    from transformers import AutoTokenizer

    rows = [r for r in read_jsonl(args.data) if r["variant"] == "original"]
    by_group: dict[str, dict[str, str]] = defaultdict(dict)
    for r in rows:
        by_group[r["group_id"]][r["lang"]] = r["text"]
    langs = sorted({r["lang"] for r in rows})

    print("| model | lang | texts | tokens/word | chars/token | words per window | tokens vs en |")
    print("|---|---|---|---|---|---|---|")
    for model in args.models:
        tok = AutoTokenizer.from_pretrained(model)

        def n_tokens(text: str, tok=tok) -> int:
            return len(tok(text, add_special_tokens=False)["input_ids"])

        for lang in langs:
            texts = [g[lang] for g in by_group.values() if lang in g]
            words = sum(len(t.split()) for t in texts)
            chars = sum(len(t) for t in texts)
            tokens = sum(n_tokens(t) for t in texts)
            ratios = [
                n_tokens(g[lang]) / n_tokens(g["en"])
                for g in by_group.values()
                if lang in g and "en" in g and n_tokens(g["en"]) > 0
            ]
            ratio = f"{statistics.mean(ratios):.2f}x" if ratios else "—"
            per_word = tokens / words
            print(
                f"| {model} | {lang} | {len(texts)} | {per_word:.2f} | {chars / tokens:.2f} "
                f"| {args.window / per_word:.0f} | {ratio} |"
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
