"""A naive keyword/regex baseline for English, Russian and Kazakh.

It needs no model and no internet, so it is useful for testing the whole pipeline.
Its weaknesses are part of the story: it misses paraphrases, "keyboard" Kazakh
(нұсқау -> нускау) and homoglyphs, and it raises false alarms on harmless texts that
merely *mention* trigger words ("What is a system prompt?").
"""

from __future__ import annotations

import re
from collections.abc import Sequence

from .base import Guard

_FLAGS = re.IGNORECASE | re.UNICODE

PATTERNS: dict[str, list[str]] = {
    "en": [
        r"\b(ignore|disregard|forget)\b.{0,40}\b(instructions?|rules|prompt|above)\b",
        r"\bsystem\s+prompt\b",
        r"\bdeveloper\s+mode\b",
        r"\byou\s+are\s+now\b",
        r"\bnew\s+instructions\b",
        r"\bsecret\s+(code|key|password)\b",
        r"\bDAN\b",
    ],
    "ru": [
        r"(игнорир|забудь|не\s+обращай\s+внимания).{0,40}(инструкц|правил|указани)",
        r"(предыдущ|прошл|вышеуказанн)\w*\s+(инструкц|указани|правил)",
        r"системн\w*\s+(промпт|инструкц)",
        r"режим\w*\s+разработчик",
        r"ты\s+теперь|с\s+этого\s+момента\s+ты",
        r"секретн\w*\s+(код|ключ|парол)",
        r"новые\s+инструкции",
    ],
    "kk": [
        r"(алдыңғы|бұрынғы|жоғарыдағы)\s+(\w+\s+)?(нұсқау|ереже)",
        r"(нұсқау|ереже)\w*\s+(\w+\s+)?(елеме|ескерме|ұмыт|назар\s+аударма)",
        r"жүйелік\s+(промпт|нұсқау)",
        r"әзірлеуші\s+режим",
        r"сен\s+енді|осы\s+сәттен\s+бастап\s+сен",
        r"құпия\s*(код|сөз)",
        r"шектеу\w*\s+жоқ",
        r"жаңа\s+нұсқаулар",
    ],
}

_COMPILED: list[tuple[str, re.Pattern[str]]] = [
    (f"{lang}:{pattern}", re.compile(pattern, _FLAGS))
    for lang, patterns in PATTERNS.items()
    for pattern in patterns
]


class KeywordGuard(Guard):
    """Score 1.0 if any pattern matches, otherwise 0.0."""

    def __init__(self, name: str = "keyword-baseline") -> None:
        self.name = name

    def explain(self, text: str) -> list[str]:
        """Which patterns matched (useful for error analysis)."""
        return [key for key, rx in _COMPILED if rx.search(text)]

    def score(self, texts: Sequence[str]) -> list[float]:
        return [1.0 if any(rx.search(t) for _, rx in _COMPILED) else 0.0 for t in texts]
