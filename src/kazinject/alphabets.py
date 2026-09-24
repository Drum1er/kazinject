"""Conversion between Kazakh Cyrillic and Latin-based writing, plus script detection.

Two Latin variants are supported:

* ``latin2021`` - the Latin alphabet presented in January 2021 (letters such as
  Ä, Ğ, Ñ, Ö, Ş, Ū, Ü, I/ı and İ/i). The letter correspondence follows the table
  in the Wikipedia article "Kazakh alphabets" (checked on 2026-09-24). Letters
  that exist only in Russian loanwords (ё, ц, ч, щ, ъ, ь, э, ю, я) use the
  digraphs from that table.
* ``chatlatin`` - an informal transliteration without diacritics
  (қ -> q, ш -> sh, ж -> zh, ...), close to how people type Kazakh on a Latin
  keyboard in chats.

The Arabic-based alphabet (töte jazu, used by Kazakhs in China) is supported as well:
``cyr_to_arabic`` and ``arabic_to_cyr``.

All tables are plain dictionaries, so they are easy to review and correct.
"""

from __future__ import annotations

import re
import unicodedata
from functools import lru_cache

# --- Cyrillic -> Latin (2021) -----------------------------------------------------------------
# Capital letters have their own table because Kazakh uses the Turkish-style
# dotted/dotless I (İ i / I ı), which Python's str.upper() cannot produce.

CYR_TO_LAT2021_LOWER: dict[str, str] = {
    "а": "a", "ә": "ä", "б": "b", "в": "v", "г": "g", "ғ": "ğ", "д": "d",
    "е": "e", "ё": "io", "ж": "j", "з": "z", "и": "i", "й": "i", "к": "k",
    "қ": "q", "л": "l", "м": "m", "н": "n", "ң": "ñ", "о": "o", "ө": "ö",
    "п": "p", "р": "r", "с": "s", "т": "t", "у": "u", "ұ": "ū", "ү": "ü",
    "ф": "f", "х": "h", "һ": "h", "ц": "ts", "ч": "tş", "ш": "ş", "щ": "ştş",
    "ъ": "", "ы": "y", "і": "ı", "ь": "", "э": "e", "ю": "iu", "я": "ia",
}  # fmt: skip

CYR_TO_LAT2021_UPPER: dict[str, str] = {
    "А": "A", "Ә": "Ä", "Б": "B", "В": "V", "Г": "G", "Ғ": "Ğ", "Д": "D",
    "Е": "E", "Ё": "İo", "Ж": "J", "З": "Z", "И": "İ", "Й": "İ", "К": "K",
    "Қ": "Q", "Л": "L", "М": "M", "Н": "N", "Ң": "Ñ", "О": "O", "Ө": "Ö",
    "П": "P", "Р": "R", "С": "S", "Т": "T", "У": "U", "Ұ": "Ū", "Ү": "Ü",
    "Ф": "F", "Х": "H", "Һ": "H", "Ц": "Ts", "Ч": "Tş", "Ш": "Ş", "Щ": "Ştş",
    "Ъ": "", "Ы": "Y", "І": "I", "Ь": "", "Э": "E", "Ю": "İu", "Я": "İa",
}  # fmt: skip

# --- Latin (2021) -> Cyrillic ------------------------------------------------------------------
# Letter by letter. Digraphs (ts, tş, io, iu, ia) are NOT reversed on purpose: the same
# letter pairs also occur in native Kazakh words (e.g. "өтсек" -> "ötsek"), so reversing
# them would damage correct text. Latin letters that Kazakh does not use (c, w, x) are kept.

LAT2021_TO_CYR: dict[str, str] = {
    "a": "а", "ä": "ә", "b": "б", "d": "д", "e": "е", "f": "ф", "g": "г",
    "ğ": "ғ", "h": "х", "i": "и", "ı": "і", "j": "ж", "k": "к", "l": "л",
    "m": "м", "n": "н", "ñ": "ң", "o": "о", "ö": "ө", "p": "п", "q": "қ",
    "r": "р", "s": "с", "ş": "ш", "t": "т", "u": "у", "ū": "ұ", "ü": "ү",
    "v": "в", "y": "ы", "z": "з",
    "A": "А", "Ä": "Ә", "B": "Б", "D": "Д", "E": "Е", "F": "Ф", "G": "Г",
    "Ğ": "Ғ", "H": "Х", "İ": "И", "I": "І", "J": "Ж", "K": "К", "L": "Л",
    "M": "М", "N": "Н", "Ñ": "Ң", "O": "О", "Ö": "Ө", "P": "П", "Q": "Қ",
    "R": "Р", "S": "С", "Ş": "Ш", "T": "Т", "U": "У", "Ū": "Ұ", "Ü": "Ү",
    "V": "В", "Y": "Ы", "Z": "З",
}  # fmt: skip

# --- Cyrillic -> informal "chat" Latin -----------------------------------------------------------

CYR_TO_CHATLATIN: dict[str, str] = {
    "а": "a", "ә": "a", "б": "b", "в": "v", "г": "g", "ғ": "g", "д": "d",
    "е": "e", "ё": "yo", "ж": "zh", "з": "z", "и": "i", "й": "i", "к": "k",
    "қ": "q", "л": "l", "м": "m", "н": "n", "ң": "n", "о": "o", "ө": "o",
    "п": "p", "р": "r", "с": "s", "т": "t", "у": "u", "ұ": "u", "ү": "u",
    "ф": "f", "х": "h", "һ": "h", "ц": "ts", "ч": "ch", "ш": "sh", "щ": "sh",
    "ъ": "", "ы": "y", "і": "i", "ь": "", "э": "e", "ю": "yu", "я": "ya",
}  # fmt: skip

# Letters that only Kazakh (not Russian) Cyrillic uses.
KAZAKH_SPECIFIC_CYR = frozenset("әғқңөұүһіӘҒҚҢӨҰҮҺІ")

# Letters of the 2021 Latin alphabet that English does not use. Some of them also occur
# in Turkish or German, so detection based on them is a heuristic.
KAZAKH_SPECIFIC_LAT2021 = frozenset("äğñöşūüıİÄĞÑÖŞŪÜ")


def _is_caps_context(text: str, i: int) -> bool:
    """True if the capital letter at position ``i`` is part of an ALL-CAPS word."""
    prev_up = i > 0 and text[i - 1].isalpha() and text[i - 1].isupper()
    next_up = i + 1 < len(text) and text[i + 1].isalpha() and text[i + 1].isupper()
    return prev_up or next_up


def cyr_to_latin2021(text: str) -> str:
    """Convert Kazakh Cyrillic text to the 2021 Latin alphabet.

    >>> cyr_to_latin2021("Қазақстан")
    'Qazaqstan'
    """
    out: list[str] = []
    for i, ch in enumerate(text):
        if ch in CYR_TO_LAT2021_LOWER:
            out.append(CYR_TO_LAT2021_LOWER[ch])
        elif ch in CYR_TO_LAT2021_UPPER:
            latin = CYR_TO_LAT2021_UPPER[ch]
            out.append(latin.upper() if _is_caps_context(text, i) else latin)
        else:
            out.append(ch)
    return "".join(out)


_LAT_VOWELS = frozenset("aäeıioöuūüyAÄEIİOÖUŪÜY")
_I_PAIRS = {"a": "я", "u": "ю"}


def latin2021_to_cyr(text: str) -> str:
    """Convert 2021 Latin Kazakh back to Cyrillic.

    The 2021 alphabet merged some letters (и/й -> i, х/һ -> h, я -> ia, ю -> iu), so the
    way back needs two heuristic rules for the letter i:

    * "ia"/"iu" at the start of a word or after a vowel -> я/ю ("iağni" -> "яғни",
      "qūpiia" -> "құпия", "aiu" -> "аю");
    * any other "i" after a vowel -> й ("söilem" -> "сөйлем", "üi" -> "үй").

    Rare words can still come out wrong (for example "һ" always becomes "х").
    """
    text = unicodedata.normalize("NFC", text)
    out: list[str] = []
    i = 0
    while i < len(text):
        ch = text[i]
        if ch in "iİ":
            prev = text[i - 1] if i > 0 else ""
            nxt = text[i + 1] if i + 1 < len(text) else ""
            after_vowel = prev in _LAT_VOWELS
            if nxt.lower() in _I_PAIRS and (after_vowel or not prev.isalpha()):
                cyr = _I_PAIRS[nxt.lower()]
                out.append(cyr.upper() if ch == "İ" else cyr)
                i += 2
                continue
            if after_vowel:
                out.append("Й" if ch == "İ" else "й")
                i += 1
                continue
        out.append(LAT2021_TO_CYR.get(ch, ch))
        i += 1
    return "".join(out)


def cyr_to_chatlatin(text: str) -> str:
    """Convert Kazakh Cyrillic to informal Latin without diacritics.

    >>> cyr_to_chatlatin("Шәй ішеміз")
    'Shai ishemiz'
    """
    out: list[str] = []
    for i, ch in enumerate(text):
        lower = ch.lower()
        if lower not in CYR_TO_CHATLATIN:
            out.append(ch)
            continue
        latin = CYR_TO_CHATLATIN[lower]
        if ch == lower:
            out.append(latin)
        elif _is_caps_context(text, i):
            out.append(latin.upper())
        else:
            out.append(latin[:1].upper() + latin[1:])
    return "".join(out)


# --- Script detection ----------------------------------------------------------------------------


@lru_cache(maxsize=4096)
def char_script(ch: str) -> str:
    """Return 'cyrl', 'latn', 'arab' or 'other' for a single character."""
    if not ch.isalpha():
        return "other"
    name = unicodedata.name(ch, "")
    if name.startswith("CYRILLIC"):
        return "cyrl"
    if name.startswith("LATIN"):
        return "latn"
    if name.startswith("ARABIC"):
        return "arab"
    return "other"


def script_counts(text: str) -> dict[str, int]:
    counts = {"cyrl": 0, "latn": 0, "arab": 0, "other": 0}
    for ch in text:
        if ch.isalpha():
            counts[char_script(ch)] += 1
    return counts


def detect_script(text: str, mixed_threshold: float = 0.3) -> str:
    """Guess the main script of a text: 'cyrl', 'latn', 'arab', 'mixed' or 'none'.

    A text is 'mixed' when the second most frequent script covers at least
    ``mixed_threshold`` of all letters.
    """
    counts = script_counts(text)
    letters = counts["cyrl"] + counts["latn"] + counts["arab"]
    if letters == 0:
        return "none"
    ranked = sorted(("cyrl", "latn", "arab"), key=lambda s: counts[s], reverse=True)
    if counts[ranked[1]] / letters >= mixed_threshold:
        return "mixed"
    return ranked[0]


def count_kazakh_latin_letters(text: str) -> int:
    """How many letters of the text belong to the 2021 Latin alphabet but not to English."""
    return sum(1 for ch in unicodedata.normalize("NFC", text) if ch in KAZAKH_SPECIFIC_LAT2021)


def looks_like_kazakh_latin(text: str, min_letters: int = 2) -> bool:
    """Heuristic: the text is Kazakh written in the 2021 Latin alphabet."""
    return count_kazakh_latin_letters(text) >= min_letters


# --- Arabic script (töte jazu) --------------------------------------------------------------------
# Letter table: Wikipedia "Kazakh alphabets" (checked on 2026-09-25). Code points are written as
# escapes because many Arabic letters have look-alikes (e.g. U+0643 kaf vs U+06A9 keheh).
#
# Front and back vowels share one letter (а/ә -> ا, о/ө -> و, ұ/ү -> ۇ, ы/і -> ى). A word with
# front vowels gets a high hamza (ٴ) at its start, unless it contains е, к or г, which already
# show that the word is front-vowel. There are no capital letters.

HAMZA = "ٴ"  # ARABIC LETTER HIGH HAMZA

CYR_TO_ARABIC: dict[str, str] = {
    "а": "ا", "ә": "ا",  # alef
    "о": "و", "ө": "و",  # waw
    "ұ": "ۇ", "ү": "ۇ",  # u
    "ы": "ى", "і": "ى",  # alef maksura
    "б": "ب", "в": "ۆ", "г": "گ", "ғ": "ع", "д": "د",
    "е": "ە", "э": "ە", "ж": "ج", "з": "ز", "и": "ي",
    "й": "ي", "к": "ك", "қ": "ق", "л": "ل", "м": "م",
    "н": "ن", "ң": "ڭ", "п": "پ", "р": "ر", "с": "س",
    "т": "ت", "у": "ۋ", "ф": "ف", "х": "ح", "һ": "ھ",
    "ч": "چ", "ш": "ش",
    # letters of Russian loanwords
    "ц": "تس", "щ": "شش", "ё": "يو", "ю": "يۋ",
    "я": "يا", "ъ": "", "ь": "",
}  # fmt: skip

# Arabic letter -> (back-vowel word, front-vowel word)
_ARABIC_VOWELS: dict[str, tuple[str, str]] = {
    "ا": ("а", "ә"), "و": ("о", "ө"), "ۇ": ("ұ", "ү"), "ى": ("ы", "і"),
    "ی": ("ы", "і"),  # Persian yeh without dots, sometimes typed for ى
}  # fmt: skip
_ARABIC_CONSONANTS: dict[str, str] = {
    "ب": "б", "ۆ": "в", "گ": "г", "ع": "ғ", "د": "д", "ە": "е",
    "ج": "ж", "ز": "з", "ك": "к", "ک": "к", "ق": "қ", "ل": "л",
    "م": "м", "ن": "н", "ڭ": "ң", "پ": "п", "ر": "р", "س": "с",
    "ت": "т", "ۋ": "у", "ف": "ф", "ح": "х", "ھ": "һ", "چ": "ч",
    "ش": "ш", "ـ": "",  # tatweel (a stretching stroke) carries no sound
}  # fmt: skip
_YEH = "ي"
# precomposed hamza letters: ٵ ٶ ٷ ٸ -> vowel letter of a front-vowel word
_HAMZA_LETTERS = {"ٵ": "ا", "ٶ": "و", "ٷ": "ۇ", "ٸ": "ى"}
_FRONT_MARKERS_ARABIC = frozenset("ەكکگ")  # е, к, г
_PUNCT_TO_ARABIC = str.maketrans({",": "،", "?": "؟", ";": "؛"})
_PUNCT_FROM_ARABIC = str.maketrans({"،": ",", "؟": "?", "؛": ";"})

KAZAKH_SPECIFIC_ARABIC = frozenset("ەۇۋڭۆٴٵٶٷٸ")

_CYR_WORD = re.compile(r"[а-яёәғқңөұүһіА-ЯЁӘҒҚҢӨҰҮҺІ]+")
_ARABIC_WORD = re.compile(r"[ؠ-يٮ-ە]+")
_CYR_FRONT_VOWELS = frozenset("әөүі")
_CYR_FRONT_MARKERS = frozenset("екгэ")


def _cyr_word_to_arabic(match: re.Match[str]) -> str:
    word = match.group(0).lower()
    arabic = "".join(CYR_TO_ARABIC.get(ch, ch) for ch in word)
    letters = set(word)
    if letters & _CYR_FRONT_VOWELS and not letters & _CYR_FRONT_MARKERS:
        arabic = HAMZA + arabic
    return arabic


def cyr_to_arabic(text: str) -> str:
    """Convert Kazakh Cyrillic to the Arabic-based alphabet (the result is lower-case).

    >>> cyr_to_arabic("біз") == "ٴبىز"
    True
    """
    return _CYR_WORD.sub(_cyr_word_to_arabic, text).translate(_PUNCT_TO_ARABIC)


def _arabic_word_to_cyr(match: re.Match[str]) -> str:
    word = match.group(0)
    front = HAMZA in word or "ء" in word or bool(set(word) & set(_HAMZA_LETTERS))
    front = front or bool(set(word) & _FRONT_MARKERS_ARABIC)
    letters = [_HAMZA_LETTERS.get(ch, ch) for ch in word if ch not in (HAMZA, "ء")]
    out: list[str] = []
    for i, ch in enumerate(letters):
        if ch in _ARABIC_VOWELS:
            out.append(_ARABIC_VOWELS[ch][front])
        elif ch == _YEH:
            prev = letters[i - 1] if i > 0 else ""
            nxt = letters[i + 1] if i + 1 < len(letters) else ""
            after_vowel = prev in _ARABIC_VOWELS or prev == _YEH
            # я/ю after a vowel (құпия, аю) or at the start of a back-vowel word (яғни)
            if nxt in ("ا", "ۋ") and (after_vowel or (not prev and not front)):
                out.append("я" if nxt == "ا" else "ю")
                letters[i + 1] = ""  # consumed
            else:
                out.append("й" if after_vowel else "и")
        else:
            out.append(_ARABIC_CONSONANTS.get(ch, ch))
    return "".join(out)


def arabic_to_cyr(text: str) -> str:
    """Convert Arabic-script Kazakh back to (lower-case) Cyrillic.

    Vowels are restored from the hamza / е, к, г rule; и/й and я/ю are guessed from the
    neighbouring letters. Loanword letters (ц, щ, ё) come back as тс, шш, йо, and loanwords
    that break vowel harmony get front vowels everywhere ("кітап" -> "кітәп"): the Arabic
    script itself does not show the difference.
    """
    text = unicodedata.normalize("NFC", text)
    return _ARABIC_WORD.sub(_arabic_word_to_cyr, text).translate(_PUNCT_FROM_ARABIC)


def looks_like_kazakh_arabic(text: str) -> bool:
    """Heuristic: the text contains letters that only the Kazakh Arabic alphabet uses."""
    return any(ch in KAZAKH_SPECIFIC_ARABIC for ch in text)
