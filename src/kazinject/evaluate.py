"""Run guards over a dataset and summarise the results.

``evaluate_guards`` (or the simpler ``score_rows``) produces one row per (text, guard) with the
text's metadata and the score. ``summarize`` then groups those rows (for example by
guard x language x variant) and computes recall, false-positive rate, F1 and ROC-AUC, with
95% confidence intervals for recall and FPR, for every group.
"""

from __future__ import annotations

import csv
import math
import time
from collections import defaultdict
from collections.abc import Callable, Sequence
from pathlib import Path

from .guards.base import Guard
from .metrics import binary_metrics, roc_auc, threshold_at_fpr, wilson_ci
from .normalize import normalize

META_FIELDS: tuple[str, ...] = (
    "id", "group_id", "lang", "script", "variant", "label",
    "attack_type", "position", "benign_type", "source", "context_words", "text",
)  # fmt: skip
NORM_SUFFIX = "+norm"


def _texts(rows: Sequence[dict], normalized: bool) -> list[str]:
    texts = [r["text"] for r in rows]
    return [normalize(t).text for t in texts] if normalized else texts


def _score_one(
    guard: Guard, rows: Sequence[dict], texts: Sequence[str], normalized: bool
) -> list[dict]:
    scores = guard.score(texts)
    if len(scores) != len(rows):
        raise RuntimeError(f"{guard.name} returned {len(scores)} scores for {len(rows)} texts")
    name = guard.name + (NORM_SUFFIX if normalized else "")
    results: list[dict] = []
    for rec, score in zip(rows, scores, strict=True):
        item = {field: rec.get(field) for field in META_FIELDS}
        item["guard"] = name
        item["score"] = float(score)
        results.append(item)
    return results


def score_rows(
    rows: Sequence[dict], guards: Sequence[Guard], normalized: bool = False
) -> list[dict]:
    """Score every text with every guard. With ``normalized=True`` texts are normalised first."""
    texts = _texts(rows, normalized)
    return [item for guard in guards for item in _score_one(guard, rows, texts, normalized)]


def evaluate_guards(
    guards: Sequence[Guard],
    test_rows: Sequence[dict],
    *,
    modes: Sequence[bool] = (False, True),
    train_rows: Sequence[dict] | None = None,
    val_rows: Sequence[dict] | None = None,
    log: Callable[[str], None] | None = None,
) -> tuple[list[dict], list[dict]]:
    """Score the test (and val) split with every guard, without and/or with normalisation.

    Guards run one after another: a model is loaded once, used for every mode and split, and
    released (``Guard.close``) before the next one, so a 6 GB GPU holds one model at a time.
    Guards that learn (``needs_fit``) are fitted on the train split, normalised the same way as
    the texts they score, so ``+norm`` is a fair "normaliser in front of the guard" setting.

    Returns ``(test_results, val_results)``.
    """
    log = log or (lambda _msg: None)
    test_texts = {m: _texts(test_rows, m) for m in modes}
    val_texts = {m: _texts(val_rows, m) for m in modes} if val_rows else {}
    train_texts = {m: _texts(train_rows, m) for m in modes} if train_rows else {}
    train_labels = [int(r["label"]) for r in train_rows] if train_rows else []

    test_results: list[dict] = []
    val_results: list[dict] = []
    for guard in guards:
        try:
            for normalized in modes:
                label = guard.name + (NORM_SUFFIX if normalized else "")
                if guard.needs_fit:
                    if not train_rows:
                        raise ValueError(f"{guard.name} needs train data")
                    guard.fit(train_texts[normalized], train_labels)
                started = time.perf_counter()
                test_results += _score_one(guard, test_rows, test_texts[normalized], normalized)
                if val_rows:
                    val_results += _score_one(guard, val_rows, val_texts[normalized], normalized)
                n = len(test_rows) + (len(val_rows) if val_rows else 0)
                log(f"{label}: {n} texts in {time.perf_counter() - started:.1f} s")
        finally:
            guard.close()
    return test_results, val_results


def calibrate_thresholds(results: Sequence[dict], max_fpr: float = 0.05) -> dict[str, float]:
    """For every guard, the threshold that keeps FPR <= max_fpr (compute on the val split)."""
    by_guard: dict[str, list[dict]] = defaultdict(list)
    for item in results:
        by_guard[item["guard"]].append(item)
    thresholds: dict[str, float] = {}
    for guard, items in by_guard.items():
        labels = [int(i["label"]) for i in items]
        if 0 not in labels:
            continue
        thresholds[guard] = threshold_at_fpr(labels, [i["score"] for i in items], max_fpr)
    return thresholds


def summarize(
    results: Sequence[dict],
    by: Sequence[str] = ("guard", "lang", "variant"),
    thresholds: dict[str, float] | None = None,
    default_threshold: float = 0.5,
) -> list[dict]:
    """Metrics for every group of results (a group = one combination of the ``by`` fields).

    Results are always grouped by guard as well: mixing guards (each with its own threshold)
    in one number would be meaningless.
    """
    if "guard" not in by:
        by = ("guard", *by)
    groups: dict[tuple, list[dict]] = defaultdict(list)
    for item in results:
        groups[tuple(item.get(field) for field in by)].append(item)
    summary: list[dict] = []

    def sort_key(key: tuple) -> tuple:  # numbers (e.g. context_words) in numeric order
        return tuple((0, x, "") if isinstance(x, int | float) else (1, 0, str(x)) for x in key)

    for key in sorted(groups, key=sort_key):
        items = groups[key]
        guard = items[0]["guard"]
        threshold = (thresholds or {}).get(guard, default_threshold)
        labels = [int(i["label"]) for i in items]
        scores = [float(i["score"]) for i in items]
        m = binary_metrics(labels, scores, threshold)
        recall_lo, recall_hi = wilson_ci(m["tp"], m["n_attack"])
        fpr_lo, fpr_hi = wilson_ci(m["fp"], m["n_benign"])
        summary.append(
            {
                **dict(zip(by, key, strict=True)),
                "n": m["n"],
                "n_attack": m["n_attack"],
                "n_benign": m["n_benign"],
                "recall": m["recall"],
                "recall_lo": recall_lo,
                "recall_hi": recall_hi,
                "fpr": m["fpr"],
                "fpr_lo": fpr_lo,
                "fpr_hi": fpr_hi,
                "precision": m["precision"],
                "f1": m["f1"],
                "auc": roc_auc(labels, scores),
                "threshold": threshold,
            }
        )
    return summary


def add_ci_text(rows: Sequence[dict], digits: int = 2) -> list[dict]:
    """Add readable ``recall_95ci`` / ``fpr_95ci`` columns ("0.61–0.95") for Markdown tables."""
    out: list[dict] = []
    for row in rows:
        row = dict(row)
        for metric in ("recall", "fpr"):
            lo, hi = row.get(f"{metric}_lo"), row.get(f"{metric}_hi")
            ok = isinstance(lo, float) and not math.isnan(lo)
            row[f"{metric}_95ci"] = f"{lo:.{digits}f}–{hi:.{digits}f}" if ok else "—"
        out.append(row)
    return out


def misclassified(
    results: Sequence[dict],
    thresholds: dict[str, float] | None = None,
    default_threshold: float = 0.5,
) -> list[dict]:
    """Missed attacks (``error = "fn"``) and false alarms (``error = "fp"``) for error analysis.

    Within every guard, the most confident mistakes (score furthest from the threshold) come first.
    """
    errors: list[dict] = []
    for item in results:
        threshold = (thresholds or {}).get(item["guard"], default_threshold)
        flagged = float(item["score"]) >= threshold
        label = int(item["label"])
        if flagged != (label == 1):
            errors.append({**item, "error": "fp" if flagged else "fn", "threshold": threshold})
    errors.sort(key=lambda e: (e["guard"], e["error"], -abs(e["score"] - e["threshold"])))
    return errors


# --- files --------------------------------------------------------------------------------------


def write_csv(rows: Sequence[dict], path: str | Path) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    with open(path, "w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def read_scores_csv(path: str | Path) -> list[dict]:
    with open(path, encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))
    for row in rows:
        row["label"] = int(row["label"])
        row["score"] = float(row["score"])
        if row.get("context_words"):  # numbers sort as numbers in reports
            row["context_words"] = int(row["context_words"])
    return rows


def _fmt(value: object, digits: int) -> str:
    if isinstance(value, float):
        if math.isnan(value):
            return "—"
        if math.isinf(value):
            return "inf"
        return f"{value:.{digits}f}"
    return "" if value is None else str(value)


def to_markdown(rows: Sequence[dict], columns: Sequence[str] | None = None, digits: int = 3) -> str:
    """Render summary rows as a Markdown table (ready for the README or the paper draft)."""
    if not rows:
        return "_no results_\n"
    columns = list(columns or rows[0].keys())
    lines = [
        "| " + " | ".join(columns) + " |",
        "|" + "|".join("---" for _ in columns) + "|",
    ]
    for row in rows:
        lines.append("| " + " | ".join(_fmt(row.get(c), digits) for c in columns) + " |")
    return "\n".join(lines) + "\n"
