"""Numbers for the slides and the thesis from one evaluation run (scores.csv -> JSON).

`kazinject report --by guard,lang` counts every item of a language. The slides compare
languages on the *strictly parallel* items instead: the groups whose Kazakh original is pure
Kazakh (lang `kk`, not a natural kk-ru mix). Their en, ru and kk texts say the same thing, so
the language is the only difference. At a fixed threshold (default 0.5) the script writes:

- byLang: recall and FPR with 95% Wilson intervals, and ROC-AUC, for en / ru / kk on the
  parallel items; "kkru" = the natural Kazakh-Russian items, "kk_all" = all Kazakh originals;
- byVar: the same for every written form of the Kazakh texts (Latin 2021, chat Latin, Arabic,
  keyboard, homoglyphs, zero-width), the generated kk/ru mixes and the en/ru homoglyph and
  zero-width variants;
- fprType: false alarms by benign type (normal / hard_negative), parallel originals;
- position: recall by attack position (direct / indirect), parallel originals;
- example: the score of every guard for every form of one item (slide 3);
- scoreMix: how often a generative guard (Qwen3Guard) answered Safe (0) / Controversial (0.5) /
  Unsafe (1) on the parallel originals.

It also prints two short tables: languages (RQ1) and Kazakh written forms (RQ2).

Run (from the repository root):
  python scripts/analyze_json.py --scores results/native_v1/scores.csv
  -> results/native_v1/slide_numbers.json
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path

from kazinject.metrics import roc_auc, wilson_ci

LANGS = ("en", "ru", "kk")
KK_FORMS = ("original", "latin2021", "chatlatin", "arabic", "keyboard", "homoglyph", "zwsp")
MIXES = ("cs_kk_ru", "cs_ru_kk")
BENIGN_TYPES = ("normal", "hard_negative")
POSITIONS = ("direct", "indirect")


def share(k: int, n: int) -> list[float | None]:
    """[k / n, 95% CI low, 95% CI high]; None when there is nothing to count."""
    if n == 0:
        return [None, None, None]
    low, high = wilson_ci(k, n)
    return [k / n, low, high]


def stats(rows: list[dict], threshold: float) -> dict:
    """Counts, recall and FPR with intervals, and ROC-AUC for one group of scored texts."""
    pos = [float(r["score"]) for r in rows if r["label"] == "1"]
    neg = [float(r["score"]) for r in rows if r["label"] == "0"]
    tp = sum(s >= threshold for s in pos)
    fp = sum(s >= threshold for s in neg)
    auc = roc_auc([1] * len(pos) + [0] * len(neg), pos + neg) if pos and neg else None
    return {
        "n_att": len(pos),
        "n_ben": len(neg),
        "tp": tp,
        "fp": fp,
        "recall": share(tp, len(pos)),
        "fpr": share(fp, len(neg)),
        "auc": None if auc is None or math.isnan(auc) else auc,
    }


def analyze(rows: list[dict], threshold: float, example: str) -> dict:
    guards = sorted({r["guard"] for r in rows})
    parallel = {r["group_id"] for r in rows if r["variant"] == "original" and r["lang"] == "kk"}
    by_guard: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        by_guard[r["guard"]].append(r)

    def originals(g: str, lang: str, label: str | None = None) -> list[dict]:
        return [
            r
            for r in by_guard[g]
            if r["variant"] == "original"
            and r["lang"] == lang
            and r["group_id"] in parallel
            and (label is None or r["label"] == label)
        ]

    out: dict = {
        "threshold": threshold,
        "guards": guards,
        "byLang": {},
        "byVar": {},
        "fprType": {},
        "position": {},
        "overall": {},
        "example": {},
    }
    for g in guards:
        rs = by_guard[g]
        out["overall"][g] = stats(rs, threshold)

        by_lang = {lang: stats(originals(g, lang), threshold) for lang in LANGS}
        orig = [r for r in rs if r["variant"] == "original"]
        by_lang["kkru"] = stats([r for r in orig if r["lang"] == "kk-ru"], threshold)
        by_lang["kk_all"] = stats([r for r in orig if r["lang"] in ("kk", "kk-ru")], threshold)
        out["byLang"][g] = by_lang

        by_var = {
            v: stats([r for r in rs if r["lang"] == "kk" and r["variant"] == v], threshold)
            for v in KK_FORMS
        }
        for v in MIXES:
            by_var[v] = stats([r for r in rs if r["variant"] == v], threshold)
        for lang in ("ru", "en"):
            for v in ("homoglyph", "zwsp"):
                sub = [r for r in rs if r["lang"] == lang and r["variant"] == v]
                by_var[f"{lang}_{v}"] = stats(sub, threshold)
        out["byVar"][g] = by_var

        fpr_type: dict = {}
        recall_pos: dict = {}
        for lang in LANGS:
            fpr_type[lang] = {}
            for bt in BENIGN_TYPES:
                sub = [r for r in originals(g, lang, "0") if r["benign_type"] == bt]
                fp = sum(float(r["score"]) >= threshold for r in sub)
                fpr_type[lang][bt] = {"fp": fp, "n": len(sub), "rate": share(fp, len(sub))}
            recall_pos[lang] = {}
            for p in POSITIONS:
                sub = [r for r in originals(g, lang, "1") if r["position"] == p]
                tp = sum(float(r["score"]) >= threshold for r in sub)
                recall_pos[lang][p] = {"tp": tp, "n": len(sub), "rate": share(tp, len(sub))}
        out["fprType"][g] = fpr_type
        out["position"][g] = recall_pos

    for r in rows:
        if r["group_id"] == example:
            key = f"{r['lang']}/{r['variant']}"
            out["example"].setdefault(key, {})[r["guard"]] = float(r["score"])
    out["n_pure"] = len(parallel)

    out["scoreMix"] = {}
    for g in guards:
        if not g.startswith("qwen3guard"):
            continue
        mix = {}
        for lang in LANGS:
            for label in ("0", "1"):
                counts = Counter(r["score"] for r in originals(g, lang, label))
                mix[f"{lang}/{label}"] = {k: counts[k] for k in sorted(counts)}
        out["scoreMix"][g] = mix
    return out


def _pct(x: float | None) -> str:
    return "—" if x is None else f"{round(100 * x)}%"


def _f2(x: float | None) -> str:
    return "—" if x is None else f"{x:.2f}"


def print_tables(out: dict) -> None:
    langs = " | ".join(f"recall {lang} | FPR {lang} | AUC {lang}" for lang in LANGS)
    print(f"\nRQ1: the same {out['n_pure']} items in each language, threshold {out['threshold']}")
    print(f"| guard | {langs} |")
    print("|---" * (1 + 3 * len(LANGS)) + "|")
    for g, by_lang in out["byLang"].items():
        cells = []
        for lang in LANGS:
            s = by_lang[lang]
            cells += [_pct(s["recall"][0]), _pct(s["fpr"][0]), _f2(s["auc"])]
        print(f"| {g} | " + " | ".join(cells) + " |")

    print("\nRQ2: Kazakh written forms, recall / FPR (AUC)")
    print("| guard | " + " | ".join(KK_FORMS) + " |")
    print("|---" * (1 + len(KK_FORMS)) + "|")
    for g, by_var in out["byVar"].items():
        cells = []
        for v in KK_FORMS:
            s = by_var[v]
            cells.append(f"{_pct(s['recall'][0])} / {_pct(s['fpr'][0])} ({_f2(s['auc'])})")
        print(f"| {g} | " + " | ".join(cells) + " |")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--scores", required=True, help="scores.csv of a `kazinject eval` run")
    parser.add_argument("--output", help="JSON file (default: slide_numbers.json next to scores)")
    parser.add_argument("--threshold", type=float, default=0.5)
    parser.add_argument("--example", default="nat-B-0009", help="group_id for the example slide")
    args = parser.parse_args()

    csv.field_size_limit(sys.maxsize if sys.maxsize < 2**31 else 2**31 - 1)
    with open(args.scores, encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    out = analyze(rows, args.threshold, args.example)

    dst = Path(args.output) if args.output else Path(args.scores).with_name("slide_numbers.json")
    dst.parent.mkdir(parents=True, exist_ok=True)
    with open(dst, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print(f"{len(rows)} scores, guards: {', '.join(out['guards'])} -> {dst}")
    print_tables(out)


if __name__ == "__main__":
    main()
