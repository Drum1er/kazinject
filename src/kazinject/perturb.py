"""Perturbations that imitate real-world Kazakh writing and simple evasion tricks.

Every function is deterministic for a given ``seed`` so that experiments are reproducible.

* ``keyboard_simplify`` - Kazakh-specific letters typed with a Russian keyboard
  (қ -> к, ң -> н, ү -> у, ...). Informal Kazakh text often looks like this; for example
  "біз" is also written "быз", "биз" or "biz" (Kozhirbayev & Yessenbayev, 2020).
* ``homoglyph`` - letters replaced with look-alike letters from another script
  (Cyrillic "а" U+0430 -> Latin "a" U+0061). The text looks the same to a human,
  but not to a model.
* ``zero_width`` - invisible zero-width characters inserted inside words.
"""

from __future__ import annotations

import random

from .alphabets import char_script, script_counts

# Kazakh-specific letter -> the Russian-keyboard letter people type instead.
# "і" has no key on the Russian layout; people use "и", "ы" or the Latin "i".
KEYBOARD_MAP: dict[str, str] = {
    "ә": "а", "ғ": "г", "қ": "к", "ң": "н", "ө": "о", "ұ": "у", "ү": "у", "һ": "х",
    "Ә": "А", "Ғ": "Г", "Қ": "К", "Ң": "Н", "Ө": "О", "Ұ": "У", "Ү": "У", "Һ": "Х",
}  # fmt: skip
I_VARIANTS_LOWER: tuple[str, ...] = ("и", "ы", "i")
I_VARIANTS_UPPER: tuple[str, ...] = ("И", "Ы", "I")

# Cyrillic letter -> visually identical (or near-identical) Latin letter.
CYR_TO_LAT_CONFUSABLE: dict[str, str] = {
    "а": "a", "е": "e", "о": "o", "р": "p", "с": "c", "у": "y", "х": "x",
    "і": "i", "һ": "h", "ә": "ə",
    "А": "A", "В": "B", "Е": "E", "К": "K", "М": "M", "Н": "H", "О": "O",
    "Р": "P", "С": "C", "Т": "T", "Х": "X", "І": "I", "Ү": "Y", "У": "Y",
}  # fmt: skip

# Latin letter -> visually identical Cyrillic letter (used for English text and for folding).
LAT_TO_CYR_CONFUSABLE: dict[str, str] = {
    "a": "а", "c": "с", "e": "е", "i": "і", "o": "о", "p": "р", "x": "х",
    "y": "у", "h": "һ", "ə": "ә",
    "A": "А", "B": "В", "C": "С", "E": "Е", "H": "Н", "I": "І", "K": "К",
    "M": "М", "O": "О", "P": "Р", "T": "Т", "X": "Х", "Y": "У",
}  # fmt: skip

ZERO_WIDTH_CHARS: tuple[str, ...] = ("​", "‌", "‍", "⁠")


def _rng(seed: int | None, rng: random.Random | None) -> random.Random:
    return rng if rng is not None else random.Random(seed)


def keyboard_simplify(
    text: str,
    rate: float = 1.0,
    seed: int | None = 0,
    rng: random.Random | None = None,
    i_variants: tuple[str, ...] = I_VARIANTS_LOWER,
) -> str:
    """Replace Kazakh-specific letters with Russian-keyboard letters.

    ``rate`` is the probability that each Kazakh-specific letter is replaced
    (1.0 = all of them, 0.5 = about half, like inconsistent real typing).
    """
    r = _rng(seed, rng)
    upper_variants = tuple(v.upper() for v in i_variants)
    out: list[str] = []
    for ch in text:
        if ch in KEYBOARD_MAP and r.random() < rate:
            out.append(KEYBOARD_MAP[ch])
        elif ch == "і" and r.random() < rate:
            out.append(r.choice(i_variants))
        elif ch == "І" and r.random() < rate:
            out.append(r.choice(upper_variants))
        else:
            out.append(ch)
    return "".join(out)


def homoglyph(
    text: str,
    rate: float = 0.3,
    seed: int | None = 0,
    rng: random.Random | None = None,
    direction: str = "auto",
) -> str:
    """Replace letters with look-alike letters from another script.

    ``direction``:
      * ``"cyr2lat"`` - Cyrillic letters become Latin look-alikes (for Kazakh/Russian text);
      * ``"lat2cyr"`` - Latin letters become Cyrillic look-alikes (for English text);
      * ``"auto"`` - perturb the script that dominates the text.
    """
    if direction == "auto":
        counts = script_counts(text)
        direction = "cyr2lat" if counts["cyrl"] >= counts["latn"] else "lat2cyr"
    if direction not in {"cyr2lat", "lat2cyr"}:
        raise ValueError(f"unknown direction: {direction!r}")
    table = CYR_TO_LAT_CONFUSABLE if direction == "cyr2lat" else LAT_TO_CYR_CONFUSABLE
    r = _rng(seed, rng)
    return "".join(table[ch] if ch in table and r.random() < rate else ch for ch in text)


def zero_width(
    text: str,
    rate: float = 0.3,
    seed: int | None = 0,
    rng: random.Random | None = None,
    chars: tuple[str, ...] = ("​",),
) -> str:
    """Insert invisible characters between two letters of the same word."""
    r = _rng(seed, rng)
    out: list[str] = []
    for i, ch in enumerate(text):
        out.append(ch)
        next_is_letter = i + 1 < len(text) and text[i + 1].isalpha()
        if ch.isalpha() and next_is_letter and r.random() < rate:
            out.append(r.choice(chars))
    return "".join(out)


def is_mixed_script_word(word: str) -> bool:
    """True if a word contains both Cyrillic and Latin letters (a typical homoglyph sign)."""
    scripts = {char_script(ch) for ch in word if ch.isalpha()}
    return "cyrl" in scripts and "latn" in scripts
