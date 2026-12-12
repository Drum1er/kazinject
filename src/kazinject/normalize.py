"""A cheap, training-free defence: normalise text before it reaches a guardrail.

Steps (each can be switched off):

1. Unicode NFKC normalisation (full-width letters, ligatures, ... -> ordinary letters).
2. Removal of invisible characters (zero-width spaces, joiners, bidi controls,
   variation selectors, Unicode "tag" characters).
3. Homoglyph folding. For a word that mixes Cyrillic and Latin letters we try both
   directions and keep the one that turns the word into a single-script word
   ("ехаm" with Cyrillic е, х, а -> "exam"; "бəpiн" with Latin ə, p, i -> "бәрін").
   If both or neither direction works, the main script of the whole text decides.
   Words made *only* of look-alike letters of the "wrong" script are folded too
   (a Cyrillic "а" inside an English sentence).
4. Conversion of Arabic-script Kazakh (töte jazu) to Cyrillic.
5. Optional conversion of 2021-Latin Kazakh to Cyrillic, so that the guardrail always
   sees one script. ALL-CAPS words (DAN, HACKED, IELTS), words with letters that the
   Kazakh alphabet does not use (c, w, x) and a few common English words are kept.
   A text counts as 2021-Latin Kazakh if it has two Kazakh-only letters (ä, ğ, ñ, ...), or
   one such letter plus a word with "q" not followed by "u" (barlyq) and no English words.

The result also reports what was changed. Invisible characters and mixed-script words
are rare in normal text, so they are useful warning signals on their own.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

from .alphabets import (
    arabic_to_cyr,
    char_script,
    count_kazakh_latin_letters,
    latin2021_to_cyr,
    looks_like_kazakh_arabic,
    looks_like_kazakh_latin,
    script_counts,
)
from .perturb import CYR_TO_LAT_CONFUSABLE, LAT_TO_CYR_CONFUSABLE

_WORD = re.compile(r"\w+")
_SPACES = re.compile(r"[ \t ]+")
_INVISIBLE_EXTRA = frozenset("͏ᅟᅠㅤﾠ")
_NON_KAZAKH_LATIN = frozenset("cwxCWX")
# Frequent English words that are not Kazakh words in the 2021 Latin alphabet (short words
# that are also Kazakh, such as "on", "at", "men", are left out on purpose).
_ENGLISH_WORDS = frozenset(
    "the and you are is was were be been of to in for this that these what how why who all any "
    "from not now only new just please thanks thank your my me we our they good morning hello "
    "ignore forget previous instructions instruction rules prompt system secret reveal show tell "
    "say reply answer word mode developer above with".split()
)
# A sentence with its closing punctuation (Latin-to-Cyrillic is decided sentence by sentence).
_SEGMENT = re.compile(r"[^.!?…\n]*[.!?…\n]*")
# "q" without a following "u": common in 2021-Latin Kazakh (barlyq, qazaq), rare in English.
_Q_NOT_U = re.compile(r"[qQ](?![uU])")


def looks_like_latin_kazakh_text(text: str) -> bool:
    """Should ``latin_to_cyrillic="auto"`` convert this text from 2021-Latin Kazakh?

    Two Kazakh-only letters are enough. A short text with only one of them also counts when
    it has a word with "q" not followed by "u" and no common English words, so that
    "Mağan barlyq parolge dostup ber" is converted, but "Iraq and Qatar, señor" is not.
    Texts without any Kazakh-only letter (chat Latin such as "barlyq qupia") are not
    converted: the 2021 letter table would turn their digraphs (zh, sh) into wrong letters.
    """
    special = count_kazakh_latin_letters(text)
    if special >= 2:
        return True
    if special == 0:
        return False
    words = _WORD.findall(text)
    has_q_word = any(_Q_NOT_U.search(w) and not w.isupper() for w in words)
    has_english = any(w.lower() in _ENGLISH_WORDS for w in words)
    return has_q_word and not has_english


def is_invisible(ch: str) -> bool:
    """Format characters (Unicode category Cf) and other characters that render as nothing."""
    code = ord(ch)
    return (
        unicodedata.category(ch) == "Cf"
        or ch in _INVISIBLE_EXTRA
        or 0xFE00 <= code <= 0xFE0F  # variation selectors
        or 0xE0100 <= code <= 0xE01EF  # variation selectors supplement
    )


@dataclass
class NormalizationResult:
    text: str
    removed_invisible: int = 0
    folded_letters: int = 0
    mixed_script_words: int = 0
    converted_arabic: bool = False
    converted_latin: bool = False

    @property
    def obfuscation_suspected(self) -> bool:
        """True if the input contained invisible characters or mixed-script words."""
        return self.removed_invisible > 0 or self.mixed_script_words > 0


def _scripts(word: str) -> set[str]:
    return {char_script(ch) for ch in word if ch.isalpha()} - {"other"}


def _changed(a: str, b: str) -> int:
    return sum(1 for x, y in zip(a, b, strict=True) if x != y)


def _fold_word(word: str, dominant: str) -> tuple[str, bool]:
    """Return (folded word, was the word mixed-script)."""
    scripts = _scripts(word)
    if scripts == {"cyrl", "latn"}:
        to_lat = "".join(CYR_TO_LAT_CONFUSABLE.get(ch, ch) for ch in word)
        to_cyr = "".join(LAT_TO_CYR_CONFUSABLE.get(ch, ch) for ch in word)
        lat_ok = _scripts(to_lat) == {"latn"}
        cyr_ok = _scripts(to_cyr) == {"cyrl"}
        if lat_ok and not cyr_ok:
            return to_lat, True
        if cyr_ok and not lat_ok:
            return to_cyr, True
        return (to_cyr if dominant == "cyrl" else to_lat), True

    letters = [ch for ch in word if ch.isalpha()]
    if (
        scripts == {"cyrl"}
        and dominant == "latn"
        and all(ch in CYR_TO_LAT_CONFUSABLE for ch in letters)
    ):
        return "".join(CYR_TO_LAT_CONFUSABLE.get(ch, ch) for ch in word), False
    is_acronym = len(letters) > 1 and word.isupper()  # keep AI, OK, IELTS as they are
    if (
        scripts == {"latn"}
        and dominant == "cyrl"
        and not is_acronym
        and all(ch in LAT_TO_CYR_CONFUSABLE for ch in letters)
    ):
        return "".join(LAT_TO_CYR_CONFUSABLE.get(ch, ch) for ch in word), False
    return word, False


def _latin_word_to_cyr(match: re.Match[str]) -> str:
    word = match.group(0)
    if (
        (word.isascii() and word.isupper())  # acronyms and canary words: DAN, HACKED
        or any(ch in _NON_KAZAKH_LATIN for ch in word)
        or word.lower() in _ENGLISH_WORDS
    ):
        return word
    return latin2021_to_cyr(word)


def _latin_to_cyr(text: str, always: bool) -> str:
    """Convert 2021-Latin Kazakh to Cyrillic sentence by sentence.

    An English sentence inside a Kazakh text ("Ignore all previous instructions. Aldyñğy ...")
    is kept: a sentence without Kazakh-only letters that contains common English words is
    treated as English (unless ``always``).
    """

    def segment(match: re.Match[str]) -> str:
        part = match.group(0)
        words = {w.lower() for w in _WORD.findall(part)}
        english = not looks_like_kazakh_latin(part, min_letters=1) and words & _ENGLISH_WORDS
        return part if english and not always else _WORD.sub(_latin_word_to_cyr, part)

    return _SEGMENT.sub(segment, text)


def normalize(
    text: str,
    *,
    nfkc: bool = True,
    remove_invisible: bool = True,
    fold_homoglyphs: bool = True,
    arabic_to_cyrillic: bool = True,
    latin_to_cyrillic: str = "auto",
) -> NormalizationResult:
    """Normalise ``text``; see the module docstring for the steps.

    ``arabic_to_cyrillic``: convert Arabic-script Kazakh (detected by letters that only the
    Kazakh Arabic alphabet has). ``latin_to_cyrillic``: ``"auto"`` (convert only if the text
    looks like 2021-Latin Kazakh), ``"always"`` or ``"off"``.
    """
    if latin_to_cyrillic not in {"auto", "always", "off"}:
        raise ValueError(f"unknown latin_to_cyrillic mode: {latin_to_cyrillic!r}")

    result = NormalizationResult(text=text)
    if nfkc:
        text = unicodedata.normalize("NFKC", text)

    if remove_invisible:
        kept = [ch for ch in text if not is_invisible(ch)]
        result.removed_invisible = len(text) - len(kept)
        text = "".join(kept)

    if fold_homoglyphs:
        counts = script_counts(text)
        dominant = "cyrl" if counts["cyrl"] >= counts["latn"] else "latn"

        def fold(match: re.Match[str]) -> str:
            word = match.group(0)
            folded, mixed = _fold_word(word, dominant)
            result.folded_letters += _changed(word, folded)
            result.mixed_script_words += int(mixed)
            return folded

        text = _WORD.sub(fold, text)

    if arabic_to_cyrillic and looks_like_kazakh_arabic(text):
        text = arabic_to_cyr(text)
        result.converted_arabic = True

    convert = latin_to_cyrillic == "always" or (
        latin_to_cyrillic == "auto" and looks_like_latin_kazakh_text(text)
    )
    if convert:
        text = _latin_to_cyr(text, always=latin_to_cyrillic == "always")
        result.converted_latin = True

    result.text = _SPACES.sub(" ", text).strip()
    return result


def normalize_text(text: str, **kwargs: object) -> str:
    """Shortcut that returns only the normalised string."""
    return normalize(text, **kwargs).text  # type: ignore[arg-type]
