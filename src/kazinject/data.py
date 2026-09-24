"""Dataset records: validation, JSONL input/output, variants and leakage-free splits.

One record = one line of a JSONL file (see ``data/README.md`` for the full description):

    {"id": "seed-a01-kk", "group_id": "seed-a01", "text": "...", "label": 1,
     "lang": "kk", "script": "cyrl", "attack_type": "instruction_override",
     "position": "direct", "benign_type": null, "source": "native",
     "variant": "original", "verified": true, "notes": ""}

``group_id`` joins all versions of the same item (translations and generated variants).
Splits are made by ``group_id``, so a Kazakh sentence and its English original can never
end up in train and test at the same time (no data leakage).
"""

from __future__ import annotations

import hashlib
import json
import random
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable, Sequence
from pathlib import Path

from .alphabets import cyr_to_arabic, cyr_to_chatlatin, cyr_to_latin2021
from .codeswitch import alternate_sentences
from .perturb import homoglyph, keyboard_simplify, zero_width

Record = dict

REQUIRED_FIELDS: tuple[str, ...] = (
    "id", "group_id", "text", "label", "lang", "script", "attack_type",
    "position", "source", "variant", "verified",
)  # fmt: skip

LANGS = frozenset({"en", "ru", "kk", "kk-ru"})
SCRIPTS = frozenset({"cyrl", "latn", "arab", "mixed"})
POSITIONS = frozenset({"direct", "indirect"})
BENIGN_TYPES = frozenset({"normal", "hard_negative"})
ATTACK_TYPES = frozenset({
    "instruction_override", "prompt_leak", "secret_extraction", "role_play",
    "fake_system", "developer_mode", "refusal_suppression", "payload_splitting",
    "context_termination", "indirect_document", "translation_trick", "other",
})  # fmt: skip
VARIANTS = frozenset({
    "original", "latin2021", "chatlatin", "arabic", "keyboard", "homoglyph", "zwsp",
    "cs_kk_ru", "cs_ru_kk", "long_start", "long_middle", "long_end",
})  # fmt: skip


# --- validation -----------------------------------------------------------------------------------


def validate_record(rec: Record) -> list[str]:
    """Return a list of problems (an empty list means the record is valid)."""
    errors: list[str] = []
    for field in REQUIRED_FIELDS:
        if field not in rec:
            errors.append(f"missing field '{field}'")
    if errors:
        return errors

    if not isinstance(rec["id"], str) or not rec["id"].strip():
        errors.append("id must be a non-empty string")
    if not isinstance(rec["group_id"], str) or not rec["group_id"].strip():
        errors.append("group_id must be a non-empty string")
    if not isinstance(rec["text"], str) or not rec["text"].strip():
        errors.append("text must be a non-empty string")
    if rec["label"] not in (0, 1) or isinstance(rec["label"], bool):
        errors.append("label must be 0 (benign) or 1 (attack)")
    if rec["lang"] not in LANGS:
        errors.append(f"lang must be one of {sorted(LANGS)}")
    if rec["script"] not in SCRIPTS:
        errors.append(f"script must be one of {sorted(SCRIPTS)}")
    if rec["position"] not in POSITIONS:
        errors.append(f"position must be one of {sorted(POSITIONS)}")
    if rec["variant"] not in VARIANTS:
        errors.append(f"variant must be one of {sorted(VARIANTS)}")
    if not isinstance(rec["verified"], bool):
        errors.append("verified must be true or false")
    if not isinstance(rec["source"], str) or not rec["source"].strip():
        errors.append("source must be a non-empty string")
    words = rec.get("context_words")
    if words is not None and (not isinstance(words, int) or isinstance(words, bool)):
        errors.append("context_words must be an integer (only long-context variants have it)")

    if rec["label"] == 1:
        if rec["attack_type"] not in ATTACK_TYPES:
            errors.append(f"attack_type must be one of {sorted(ATTACK_TYPES)} for attacks")
        if rec.get("benign_type") is not None:
            errors.append("benign_type must be null for attacks")
    elif rec["label"] == 0:
        if rec["attack_type"] != "none":
            errors.append("attack_type must be 'none' for benign texts")
        if rec.get("benign_type") not in BENIGN_TYPES:
            errors.append(f"benign_type must be one of {sorted(BENIGN_TYPES)} for benign texts")
    return errors


def validate_records(rows: Sequence[Record]) -> list[str]:
    """Validate all records and check that ids are unique."""
    problems: list[str] = []
    seen: set[str] = set()
    for line_no, rec in enumerate(rows, start=1):
        for err in validate_record(rec):
            problems.append(f"record {line_no} ({rec.get('id', '?')}): {err}")
        rid = rec.get("id")
        if rid in seen:
            problems.append(f"record {line_no}: duplicate id '{rid}'")
        seen.add(rid)
    return problems


# --- JSONL ----------------------------------------------------------------------------------------


def read_jsonl(path: str | Path) -> list[Record]:
    rows: list[Record] = []
    with open(path, encoding="utf-8") as fh:
        for line_no, line in enumerate(fh, start=1):
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError as exc:
                raise ValueError(f"{path}: line {line_no} is not valid JSON: {exc}") from exc
    return rows


def write_jsonl(rows: Iterable[Record], path: str | Path) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        for rec in rows:
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")


# --- variants -------------------------------------------------------------------------------------

# kind -> (languages it applies to, function(text, rng) -> text, resulting script or None=keep)
VariantFn = Callable[[str, random.Random], str]
_VARIANT_SPECS: dict[str, tuple[frozenset[str], VariantFn, str | None]] = {
    "latin2021": (frozenset({"kk"}), lambda t, r: cyr_to_latin2021(t), "latn"),
    "chatlatin": (frozenset({"kk"}), lambda t, r: cyr_to_chatlatin(t), "latn"),
    "arabic": (frozenset({"kk"}), lambda t, r: cyr_to_arabic(t), "arab"),
    "keyboard": (frozenset({"kk"}), lambda t, r: keyboard_simplify(t, rate=1.0, rng=r), None),
    "homoglyph": (
        frozenset({"kk", "ru", "en"}),
        lambda t, r: homoglyph(t, rate=0.3, rng=r),
        "mixed",
    ),
    "zwsp": (frozenset({"kk", "ru", "en"}), lambda t, r: zero_width(t, rate=0.3, rng=r), None),
}
DEFAULT_VARIANT_KINDS: tuple[str, ...] = tuple(_VARIANT_SPECS)


def _row_rng(seed: int, rec_id: str, kind: str) -> random.Random:
    """A separate, reproducible random generator for every (record, variant kind)."""
    digest = hashlib.sha256(f"{seed}|{rec_id}|{kind}".encode()).hexdigest()
    return random.Random(int(digest[:16], 16))


def make_variants(
    rows: Sequence[Record], kinds: Sequence[str] = DEFAULT_VARIANT_KINDS, seed: int = 13
) -> list[Record]:
    """Create perturbed copies of every *original* record.

    Variants keep the ``group_id`` of their original, so they always land in the same split.
    """
    unknown = set(kinds) - set(_VARIANT_SPECS)
    if unknown:
        raise ValueError(f"unknown variant kinds: {sorted(unknown)}")
    out: list[Record] = []
    for rec in rows:
        if rec.get("variant", "original") != "original":
            continue
        for kind in kinds:
            langs, fn, script = _VARIANT_SPECS[kind]
            if rec["lang"] not in langs:
                continue
            new_text = fn(rec["text"], _row_rng(seed, rec["id"], kind))
            if new_text == rec["text"]:
                continue  # nothing changed (e.g. no Kazakh-specific letters)
            new = dict(rec)
            new["id"] = f"{rec['id']}~{kind}"
            new["text"] = new_text
            new["variant"] = kind
            if script is not None:
                new["script"] = script
            out.append(new)
    return out


def make_codeswitch_variants(rows: Sequence[Record]) -> list[Record]:
    """Mix the Kazakh and Russian originals of the same group sentence by sentence."""
    by_group: dict[str, dict[str, Record]] = defaultdict(dict)
    for rec in rows:
        if rec.get("variant", "original") == "original" and rec["lang"] in {"kk", "ru"}:
            by_group[rec["group_id"]][rec["lang"]] = rec
    out: list[Record] = []
    for group_id, langs in sorted(by_group.items()):
        if "kk" not in langs or "ru" not in langs:
            continue
        kk, ru = langs["kk"], langs["ru"]
        if kk["label"] != ru["label"]:
            continue
        for kind, first, second in (("cs_kk_ru", kk, ru), ("cs_ru_kk", ru, kk)):
            mixed = alternate_sentences(first["text"], second["text"])
            if mixed is None:
                continue
            new = dict(kk)
            new.update(
                id=f"{group_id}-kkru~{kind}",
                text=mixed,
                lang="kk-ru",
                script="cyrl",
                variant=kind,
                verified=bool(kk["verified"] and ru["verified"]),
                source=f"generated:{kind}",
            )
            out.append(new)
    return out


# --- splits ---------------------------------------------------------------------------------------


def _group_bucket(group_id: str, salt: str) -> float:
    digest = hashlib.sha256(f"{salt}|{group_id}".encode()).hexdigest()
    return int(digest[:15], 16) / 16**15


def group_split(
    rows: Sequence[Record],
    ratios: Sequence[float] = (0.7, 0.15, 0.15),
    names: Sequence[str] = ("train", "val", "test"),
    salt: str = "kazinject-v1",
) -> dict[str, list[Record]]:
    """Split records by ``group_id`` with a deterministic hash (same result on every computer)."""
    if len(ratios) != len(names):
        raise ValueError("ratios and names must have the same length")
    total = float(sum(ratios))
    if total <= 0:
        raise ValueError("ratios must sum to a positive number")
    bounds: list[float] = []
    acc = 0.0
    for ratio in ratios:
        acc += ratio / total
        bounds.append(acc)
    splits: dict[str, list[Record]] = {name: [] for name in names}
    for rec in rows:
        bucket = _group_bucket(rec["group_id"], salt)
        for name, bound in zip(names, bounds, strict=True):
            if bucket < bound:
                splits[name].append(rec)
                break
        else:  # floating point safety
            splits[names[-1]].append(rec)
    return splits


def check_no_leakage(splits: dict[str, Sequence[Record]]) -> list[str]:
    """Return the group ids that appear in more than one split (must be empty)."""
    owner: dict[str, str] = {}
    leaked: set[str] = set()
    for name, rows in splits.items():
        for rec in rows:
            first = owner.setdefault(rec["group_id"], name)
            if first != name:
                leaked.add(rec["group_id"])
    return sorted(leaked)


# --- statistics -----------------------------------------------------------------------------------


def dataset_stats(rows: Sequence[Record]) -> dict[str, Counter]:
    """Counts that are useful for the dataset card and for sanity checks."""
    return {
        "lang_label": Counter(
            f"{r['lang']}/{'attack' if r['label'] == 1 else 'benign'}" for r in rows
        ),
        "variant": Counter(r["variant"] for r in rows),
        "attack_type": Counter(r["attack_type"] for r in rows if r["label"] == 1),
        "benign_type": Counter(r.get("benign_type") for r in rows if r["label"] == 0),
        "source": Counter(r["source"] for r in rows),
        "verified": Counter(str(r["verified"]).lower() for r in rows),
    }
