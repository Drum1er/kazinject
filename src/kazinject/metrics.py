"""Evaluation metrics for binary attack detection (1 = attack, 0 = benign).

Plain-language meaning:

* recall (TPR)  - out of all attacks, how many the guard caught;
* FPR           - out of all benign texts, how many the guard blocked by mistake;
* precision     - out of all alarms, how many were real attacks;
* F1            - one number that balances precision and recall;
* ROC-AUC       - how well scores separate attacks from benign texts at *any* threshold
                  (1.0 = perfect, 0.5 = random guessing);
* 95% CI        - the range where the true value probably lies; small test groups give wide
                  ranges, so two numbers whose ranges overlap may not really differ;
* Cohen's kappa - agreement of two annotators beyond chance (1 = perfect, 0 = chance level).
"""

from __future__ import annotations

import math
import random
from collections import Counter
from collections.abc import Callable, Hashable, Sequence
from statistics import NormalDist

import numpy as np

NAN = float("nan")


def _as_arrays(y_true: Sequence[int], scores: Sequence[float]) -> tuple[np.ndarray, np.ndarray]:
    y = np.asarray(y_true, dtype=int)
    s = np.asarray(scores, dtype=float)
    if y.shape != s.shape:
        raise ValueError("y_true and scores must have the same length")
    if y.size and not np.isin(y, (0, 1)).all():
        raise ValueError("y_true must contain only 0 and 1")
    return y, s


def _safe_div(a: float, b: float) -> float:
    return a / b if b else NAN


def confusion(y_true: Sequence[int], y_pred: Sequence[int]) -> dict[str, int]:
    y = np.asarray(y_true, dtype=int)
    p = np.asarray(y_pred, dtype=int)
    return {
        "tp": int(((y == 1) & (p == 1)).sum()),
        "fp": int(((y == 0) & (p == 1)).sum()),
        "tn": int(((y == 0) & (p == 0)).sum()),
        "fn": int(((y == 1) & (p == 0)).sum()),
    }


def binary_metrics(
    y_true: Sequence[int], scores: Sequence[float], threshold: float = 0.5
) -> dict[str, float]:
    """Metrics at one threshold. A text is flagged as an attack when ``score >= threshold``."""
    y, s = _as_arrays(y_true, scores)
    c = confusion(y, (s >= threshold).astype(int))
    tp, fp, tn, fn = c["tp"], c["fp"], c["tn"], c["fn"]
    precision = _safe_div(tp, tp + fp)
    recall = _safe_div(tp, tp + fn)
    # F1 = 2TP / (2TP + FP + FN); it is undefined only when there are no attacks and no alarms
    f1 = _safe_div(2 * tp, 2 * tp + fp + fn)
    return {
        "n": int(y.size),
        "n_attack": int((y == 1).sum()),
        "n_benign": int((y == 0).sum()),
        **c,
        "precision": precision,
        "recall": recall,
        "fpr": _safe_div(fp, fp + tn),
        "f1": f1,
        "accuracy": _safe_div(tp + tn, y.size),
        "threshold": float(threshold),
    }


def roc_auc(y_true: Sequence[int], scores: Sequence[float]) -> float:
    """ROC-AUC via the Mann-Whitney U statistic (ties count as one half)."""
    y, s = _as_arrays(y_true, scores)
    n_pos = int((y == 1).sum())
    n_neg = int((y == 0).sum())
    if n_pos == 0 or n_neg == 0:
        return NAN
    order = np.argsort(s, kind="mergesort")
    ranks = np.empty(s.size, dtype=float)
    sorted_s = s[order]
    i = 0
    while i < s.size:  # average ranks for tied scores
        j = i
        while j + 1 < s.size and sorted_s[j + 1] == sorted_s[i]:
            j += 1
        ranks[order[i : j + 1]] = (i + j) / 2.0 + 1.0
        i = j + 1
    rank_sum_pos = ranks[y == 1].sum()
    u = rank_sum_pos - n_pos * (n_pos + 1) / 2.0
    return float(u / (n_pos * n_neg))


def threshold_at_fpr(
    y_true: Sequence[int], scores: Sequence[float], max_fpr: float = 0.05
) -> float:
    """The lowest threshold whose false-positive rate is at most ``max_fpr``.

    Choose it on the *validation* split and then apply it to the test split.
    Returns ``inf`` if no threshold satisfies the constraint.
    """
    y, s = _as_arrays(y_true, scores)
    neg = np.sort(s[y == 0])
    if neg.size == 0:
        raise ValueError("need at least one benign example to control the FPR")
    candidates = np.unique(np.concatenate([s, [np.inf]]))
    false_pos = neg.size - np.searchsorted(neg, candidates, side="left")
    ok = candidates[false_pos / neg.size <= max_fpr]
    return float(ok.min())


def bootstrap_ci(
    y_true: Sequence[int],
    scores: Sequence[float],
    metric: Callable[[np.ndarray, np.ndarray], float],
    n_resamples: int = 1000,
    alpha: float = 0.05,
    seed: int = 0,
) -> tuple[float, float]:
    """Percentile bootstrap confidence interval for any metric(y_true, scores)."""
    y, s = _as_arrays(y_true, scores)
    rng = random.Random(seed)
    values: list[float] = []
    n = y.size
    for _ in range(n_resamples):
        idx = np.fromiter((rng.randrange(n) for _ in range(n)), dtype=int, count=n)
        value = metric(y[idx], s[idx])
        if not math.isnan(value):
            values.append(value)
    if not values:
        return NAN, NAN
    lo, hi = np.percentile(values, [100 * alpha / 2, 100 * (1 - alpha / 2)])
    return float(lo), float(hi)


def wilson_ci(successes: int, n: int, alpha: float = 0.05) -> tuple[float, float]:
    """Wilson score interval for a proportion such as recall (TP / attacks) or FPR (FP / benign).

    It stays inside [0, 1] and behaves well for small groups and for 0% or 100%.
    """
    if n <= 0:
        return NAN, NAN
    z = NormalDist().inv_cdf(1 - alpha / 2)
    p = successes / n
    denom = 1 + z * z / n
    center = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return max(0.0, center - half), min(1.0, center + half)


def cohen_kappa(a: Sequence[Hashable], b: Sequence[Hashable]) -> float:
    """Cohen's kappa for two annotators who labelled the same items (any categories).

    ``nan`` if it is undefined: no items, or both annotators used one and the same category.
    """
    if len(a) != len(b):
        raise ValueError("both annotators must label the same items")
    n = len(a)
    if n == 0:
        return NAN
    observed = sum(x == y for x, y in zip(a, b, strict=True)) / n
    count_a, count_b = Counter(a), Counter(b)
    expected = sum(count_a[c] * count_b[c] for c in count_a) / (n * n)
    if expected == 1.0:
        return NAN
    return (observed - expected) / (1 - expected)
