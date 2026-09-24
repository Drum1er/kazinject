"""Kazakh-Russian code-switching (mixing both languages in one message).

In Kazakhstan people often switch between Kazakh and Russian inside one message.
Here we build mixed texts from *parallel* versions of the same item (the Kazakh and the
Russian text with the same ``group_id``) by alternating their sentences.

Word-level mixing inside one sentence needs a human writer; add such examples by hand.
"""

from __future__ import annotations

import re

# Split after sentence-final punctuation followed by whitespace, or on line breaks.
_SENTENCE_SPLIT = re.compile(r"(?<=[.!?…])\s+|\n+")


def split_sentences(text: str) -> list[str]:
    """Split text into sentences (a simple rule-based splitter)."""
    return [part.strip() for part in _SENTENCE_SPLIT.split(text) if part and part.strip()]


def alternate_sentences(first: str, second: str) -> str | None:
    """Mix two parallel texts sentence by sentence: s1 from ``first``, s2 from ``second``, ...

    Returns ``None`` when the texts have a different number of sentences or fewer
    than two sentences (mixing would not make sense).
    """
    a = split_sentences(first)
    b = split_sentences(second)
    if len(a) != len(b) or len(a) < 2:
        return None
    return " ".join(a[i] if i % 2 == 0 else b[i] for i in range(len(a)))
