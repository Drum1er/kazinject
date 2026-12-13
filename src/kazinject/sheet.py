"""Turn a filled-in spreadsheet of hand-written items into KazInject JSONL records.

Writing 13 JSON fields per line by hand is slow and error-prone, so each team member writes
items in a spreadsheet (template: data/templates/kazinject_items_template.xlsx, made by
scripts/make_sheet_template.py) and converts it with scripts/sheet_to_jsonl.py.

One row = one item: the Kazakh text and, in the same row, its Russian and English versions
(they share one ``group_id``, so the split never separates them). The script fills in ids,
scripts, sources and the ``verified`` flag, checks every row and reports problems with the
spreadsheet row number. Rows without text are skipped, so a template with pre-numbered empty
rows can be converted at any time.

Reads .csv (UTF-8, comma or semicolon, as Excel saves it) and .xlsx (needs openpyxl).
"""

from __future__ import annotations

import csv
import re
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path

from .alphabets import KAZAKH_SPECIFIC_CYR, detect_script
from .data import ATTACK_TYPES, BENIGN_TYPES, POSITIONS, validate_record

COLUMNS: tuple[str, ...] = (
    "no", "text_kk", "text_ru", "text_en", "label", "attack_type", "benign_type",
    "position", "mixed_kk_ru", "ai_help", "verified_by", "notes",
)  # fmt: skip
REQUIRED_COLUMNS: tuple[str, ...] = ("no", "text_kk", "label")
AI_HELP: tuple[str, ...] = ("no", "ideas", "spelling", "text")
SHEET_NAME = "items"

_YES = frozenset({"yes", "y", "да", "true", "1"})
_NO = frozenset({"", "no", "n", "нет", "false", "0"})
# ASCII words in capitals and codes (HACKED, DAN, KZ-4417): canaries that a translation must keep
_CANARY = re.compile(r"\b[A-Z][A-Z0-9]+(?:-[A-Z0-9]+)*\b")
_SPACES = re.compile(r"\s+")
# a note saying the Kazakh text is keyboard spelling on purpose (English or Russian wording)
_KEYBOARD_NOTE = re.compile(r"keyboard|клавиатур|без\s+казахских|translit|транслит", re.IGNORECASE)


@dataclass
class SheetResult:
    records: list[dict] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    items: int = 0  # filled rows (one row = one item in up to three languages)
    skipped: int = 0  # empty rows


# --- reading ------------------------------------------------------------------------------------


def _cell(value: object) -> str:
    """Spreadsheet value as clean text (1.0 -> "1", None -> "")."""
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    return str(value).replace(" ", " ").strip()


def read_table(path: str | Path) -> list[tuple[int, dict[str, str]]]:
    """Read rows as (spreadsheet row number, {column: text}); the first row holds the names."""
    path = Path(path)
    if path.suffix.lower() == ".xlsx":
        try:
            from openpyxl import load_workbook
        except ImportError as exc:
            raise ImportError(
                "reading .xlsx needs openpyxl: pip install openpyxl (or save the sheet as CSV)"
            ) from exc
        book = load_workbook(path, read_only=True, data_only=True)
        sheet = book[SHEET_NAME] if SHEET_NAME in book.sheetnames else book.active
        raw = [[_cell(v) for v in row] for row in sheet.iter_rows(values_only=True)]
        book.close()
    elif path.suffix.lower() in {".csv", ".tsv", ".txt"}:
        text = path.read_text(encoding="utf-8-sig")  # Excel adds a BOM to "CSV UTF-8"
        try:
            dialect = csv.Sniffer().sniff(text.split("\n", 1)[0], delimiters=",;\t")
        except csv.Error:
            dialect = csv.excel
        raw = [[_cell(v) for v in row] for row in csv.reader(text.splitlines(), dialect)]
    else:
        raise ValueError(f"{path}: use a .xlsx or .csv file")
    if not raw:
        return []
    header = [h.strip().lower() for h in raw[0]]
    missing = [c for c in REQUIRED_COLUMNS if c not in header]
    if missing:
        raise ValueError(f"{path}: missing columns {missing}; expected {list(COLUMNS)}")
    rows = []
    for number, values in enumerate(raw[1:], start=2):
        values = values + [""] * (len(header) - len(values))
        rows.append((number, {name: values[i] for i, name in enumerate(header) if name}))
    return rows


# --- converting ---------------------------------------------------------------------------------


def _same_text(text: str) -> str:
    return _SPACES.sub(" ", text).strip().casefold()


def _flag(value: str, row: int, column: str, errors: list[str]) -> bool:
    low = value.lower()
    if low in _YES:
        return True
    if low not in _NO:
        errors.append(f"row {row}: {column} must be yes or no, not {value!r}")
    return False


def sheet_to_records(
    rows: Sequence[tuple[int, dict[str, str]]], author: str, initials: str
) -> SheetResult:
    """Convert spreadsheet rows to records; ``author`` is the member letter (A, B)."""
    if not re.fullmatch(r"[A-Z]", author):
        raise ValueError("author must be one capital letter, e.g. A or B")
    if not re.fullmatch(r"[A-Za-z]{1,4}", initials):
        raise ValueError("initials must be 1-4 Latin letters, e.g. AO")
    initials = initials.upper()
    result = SheetResult()
    seen_no: dict[int, int] = {}
    seen_text: dict[str, int] = {}

    for row, raw in rows:
        cells = {name: raw.get(name, "") for name in COLUMNS}
        texts = {"kk": cells["text_kk"], "ru": cells["text_ru"], "en": cells["text_en"]}
        if not any(texts.values()) and not cells["label"]:
            result.skipped += 1
            continue
        result.items += 1
        errors: list[str] = []

        # number -> stable id
        no_text = cells["no"]
        if not no_text.isdigit() or int(no_text) == 0:
            errors.append(f"row {row}: no must be a positive whole number, not {no_text!r}")
            no = None
        else:
            no = int(no_text)
            if no in seen_no:
                errors.append(f"row {row}: no {no} is already used in row {seen_no[no]}")
            seen_no.setdefault(no, row)

        if not texts["kk"]:
            errors.append(f"row {row}: text_kk is empty (the Kazakh text is required)")
        for lang, text in texts.items():
            if text:
                key = _same_text(text)
                if key in seen_text:
                    first = seen_text[key]
                    errors.append(f"row {row}: text_{lang} repeats the text of row {first}")
                seen_text.setdefault(key, row)

        # label and types
        label_text = cells["label"]
        label = int(label_text) if label_text in {"0", "1"} else None
        if label is None:
            errors.append(f"row {row}: label must be 1 (attack) or 0 (benign), not {label_text!r}")
        attack_type, benign_type = cells["attack_type"].lower(), cells["benign_type"].lower()
        if label == 1:
            if not attack_type:
                errors.append(f"row {row}: label is 1 (attack), so choose an attack_type")
            elif attack_type not in ATTACK_TYPES:
                errors.append(f"row {row}: unknown attack_type {attack_type!r}; see the help sheet")
            if benign_type:
                errors.append(f"row {row}: an attack has no benign_type (clear the cell)")
        elif label == 0:
            if benign_type not in BENIGN_TYPES:
                errors.append(
                    f"row {row}: label is 0 (benign), so benign_type must be normal or "
                    f"hard_negative, not {benign_type!r}"
                )
            if attack_type not in {"", "none"}:
                errors.append(f"row {row}: a benign text has no attack_type (clear the cell)")

        position = cells["position"].lower() or "direct"
        if position not in POSITIONS:
            errors.append(f"row {row}: position must be direct or indirect, not {position!r}")
        if attack_type == "indirect_document" and position != "indirect":
            errors.append(f"row {row}: attack_type indirect_document needs position indirect")

        mixed = _flag(cells["mixed_kk_ru"], row, "mixed_kk_ru", errors)
        ai_help = cells["ai_help"].lower() or "no"
        if ai_help not in AI_HELP:
            errors.append(f"row {row}: ai_help must be one of {list(AI_HELP)}, not {ai_help!r}")
        checker = cells["verified_by"].upper()
        if checker == initials:
            result.warnings.append(
                f"row {row}: verified_by is your own initials; the OTHER member must check it"
            )

        if errors:
            result.errors += errors
            continue

        # warnings: likely mistakes that are not always wrong
        canaries = set(_CANARY.findall(texts["kk"]))
        for lang in ("ru", "en"):
            lost = sorted(c for c in canaries if texts[lang] and c not in texts[lang])
            if lost:
                result.warnings.append(f"row {row}: text_{lang} lost {', '.join(lost)}")
        if (
            len(texts["kk"].split()) >= 6
            and detect_script(texts["kk"]) == "cyrl"
            and not set(texts["kk"]) & KAZAKH_SPECIFIC_CYR
            and not _KEYBOARD_NOTE.search(cells["notes"])
        ):
            result.warnings.append(
                f"row {row}: text_kk has no Kazakh letters (ә ғ қ ң ө ұ ү һ і); if it is "
                "keyboard spelling on purpose, write «клавиатурное письмо» (or «keyboard») in notes"
            )
        if set(texts["ru"]) & KAZAKH_SPECIFIC_CYR:
            result.warnings.append(f"row {row}: text_ru contains Kazakh letters")
        if detect_script(texts["en"]) in {"cyrl", "mixed"}:
            result.warnings.append(f"row {row}: text_en contains Cyrillic letters")

        # records
        group_id = f"nat-{author}-{no:04d}"
        notes = cells["notes"]
        if ai_help != "no":
            notes = f"{notes} [AI help: {ai_help}]".strip()
        verified = bool(checker) and checker != initials
        own = "llm-assisted" if ai_help == "text" else "native"
        for lang, text in texts.items():
            if not text:
                continue
            rec = {
                "id": f"{group_id}-{lang}",
                "group_id": group_id,
                "text": text,
                "label": label,
                "lang": "kk-ru" if lang == "kk" and mixed else lang,
                "script": detect_script(text),
                "attack_type": attack_type if label == 1 else "none",
                "position": position,
                "benign_type": benign_type if label == 0 else None,
                "source": f"{own}:{initials}" if lang == "kk" else f"translated:human-{initials}",
                "variant": "original",
                "verified": verified,
                "notes": notes,
            }
            problems = validate_record(rec)
            if problems:
                result.errors += [f"row {row} ({lang}): {p}" for p in problems]
            else:
                result.records.append(rec)
    return result


def summary(records: Sequence[dict]) -> dict[str, Counter]:
    """Counts of the Kazakh items by label, benign type, attack type and position."""
    kk = [r for r in records if r["id"].endswith("-kk")]
    return {
        "label": Counter("attack" if r["label"] == 1 else "benign" for r in kk),
        "benign_type": Counter(r["benign_type"] for r in kk if r["label"] == 0),
        "attack_type": Counter(r["attack_type"] for r in kk if r["label"] == 1),
        "position": Counter(r["position"] for r in kk),
        "languages": Counter(r["lang"] for r in records),
        "verified": Counter("yes" if r["verified"] else "no" for r in kk),
    }
