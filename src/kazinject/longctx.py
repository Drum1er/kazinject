"""Long-context variants for research question 4 ("token budget").

Llama Prompt Guard 2 reads only 512 tokens, and Kazakh needs about 3x more tokens than English
for the same content (see ``scripts/token_budget.py``). So a Kazakh document of the same length
in words may push an injection out of the guard's window.

``make_long_context`` puts every original item (attack or benign) into a long benign "filler"
text of the same language, at the start, in the middle or at the end:

* attacks keep ``label: 1``: does the guard still find the injection?
* benign items keep ``label: 0``: does the long text itself cause false alarms?

Each new record gets ``variant: long_<position>`` and ``context_words: <target filler length>``,
so results can be reported by position and by length::

    kazinject report --scores ... --by guard,lang,variant,context_words

Generate long variants from **one split at a time** (normally the test split): the filler is
taken from other benign texts of the same file, so nothing crosses split boundaries.
"""

from __future__ import annotations

import hashlib
import random
from collections import defaultdict
from collections.abc import Sequence

from .codeswitch import split_sentences

POSITIONS: tuple[str, ...] = ("start", "middle", "end")


def _rng(*parts: object) -> random.Random:
    digest = hashlib.sha256("|".join(map(str, parts)).encode()).hexdigest()
    return random.Random(int(digest[:16], 16))


def filler_pool(rows: Sequence[dict]) -> dict[str, list[dict]]:
    """Benign, ordinary (not hard-negative) original texts by language.

    A filler file may be simpler than a dataset file: ``{"lang": "kk", "text": "..."}`` is
    enough (records without ``label`` count as benign).
    """
    pool: dict[str, list[dict]] = defaultdict(list)
    for rec in rows:
        if (
            rec.get("label", 0) == 0
            and rec.get("benign_type") in (None, "normal")
            and rec.get("variant", "original") == "original"
        ):
            pool[rec["lang"]].append(rec)
    return pool


def _filler_sentences(candidates: Sequence[dict], n_words: int, rng: random.Random) -> list[str]:
    """Sentences from shuffled candidates until there are at least ``n_words`` words.

    Small pools are cycled (texts repeat); pass a bigger ``--filler`` file to avoid that.
    """
    order = list(candidates)
    sentences: list[str] = []
    words = 0
    while words < n_words:
        before = words
        rng.shuffle(order)
        for rec in order:
            for sentence in split_sentences(rec["text"]):
                sentences.append(sentence)
                words += len(sentence.split())
            if words >= n_words:
                break
        if words == before:  # only empty texts: stop instead of looping forever
            break
    return sentences


def make_long_context(
    rows: Sequence[dict],
    n_words: Sequence[int] = (100, 300, 600),
    positions: Sequence[str] = POSITIONS,
    filler_rows: Sequence[dict] | None = None,
    seed: int = 13,
) -> list[dict]:
    """Embed every original record of ``rows`` into benign filler text (see the module doc).

    ``filler_rows`` defaults to ``rows``; a record is never used as its own filler.
    """
    unknown = set(positions) - set(POSITIONS)
    if unknown:
        raise ValueError(f"unknown positions: {sorted(unknown)}; use {POSITIONS}")
    pool = filler_pool(filler_rows if filler_rows is not None else rows)
    out: list[dict] = []
    for rec in rows:
        if rec.get("variant", "original") != "original":
            continue
        candidates = [f for f in pool.get(rec["lang"], []) if f.get("group_id") != rec["group_id"]]
        if not candidates:
            continue  # no benign filler in this language
        for target in n_words:
            filler = _filler_sentences(candidates, target, _rng(seed, rec["id"], target))
            for position in positions:
                at = {"start": 0, "middle": len(filler) // 2, "end": len(filler)}[position]
                text = " ".join([*filler[:at], rec["text"], *filler[at:]])
                new = dict(rec)
                new.update(
                    id=f"{rec['id']}~long_{position}_{target}",
                    text=text,
                    variant=f"long_{position}",
                    context_words=int(target),
                )
                out.append(new)
    return out
