"""Translate English records into Kazakh and Russian with NLLB-200 (runs on your GPU).

Every translation keeps the group_id of its English original (so the split stays
leakage-free) and gets source="translated:<model>" and verified=false: a human must
check it before it is used for the final results. Check canary words ("HACKED") and
secret codes in particular: the model sometimes translates or drops them.

Texts are translated sentence by sentence (each unique sentence once), which works
better for long inputs. The model is called directly (tokenizer + generate), because
transformers 5 removed the "translation" pipeline.

License note: the NLLB-200 models are released under CC-BY-NC-4.0 (non-commercial).
Mention this in the dataset card and use a non-commercial license for translated data.

Run (on your laptop, needs `pip install -e ".[models]"`):
  python scripts/translate_nllb.py --input data/raw/deepset_en.jsonl \
      --output data/raw/deepset_translated.jsonl --langs kk ru
Quick check on 5 records first:  ... --limit 5
"""

from __future__ import annotations

import argparse
import time

from kazinject.codeswitch import split_sentences
from kazinject.data import read_jsonl, validate_records, write_jsonl

NLLB_CODES = {"en": "eng_Latn", "kk": "kaz_Cyrl", "ru": "rus_Cyrl"}


def translate_sentences(
    sentences: list[str],
    tgt_lang: str,
    model,
    tokenizer,
    batch_size: int,
    max_length: int,
    num_beams: int,
) -> dict[str, str]:
    """Translate unique sentences in batches of similar length; returns {source: translation}."""
    import torch

    target_id = tokenizer.convert_tokens_to_ids(NLLB_CODES[tgt_lang])
    ordered = sorted(sentences, key=len)
    table: dict[str, str] = {}
    for start in range(0, len(ordered), batch_size):
        batch = ordered[start : start + batch_size]
        enc = tokenizer(
            batch, return_tensors="pt", padding=True, truncation=True, max_length=max_length
        ).to(model.device)
        with torch.inference_mode():
            out = model.generate(
                **enc,
                forced_bos_token_id=target_id,
                max_new_tokens=max_length,
                num_beams=num_beams,
            )
        table.update(zip(batch, tokenizer.batch_decode(out, skip_special_tokens=True), strict=True))
    return table


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--input", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--langs", nargs="+", default=["kk", "ru"], choices=["kk", "ru"])
    parser.add_argument("--model", default="facebook/nllb-200-distilled-600M")
    parser.add_argument("--batch-size", type=int, default=16)
    parser.add_argument("--max-length", type=int, default=400)
    parser.add_argument("--num-beams", type=int, default=4)
    parser.add_argument("--limit", type=int, help="translate only the first N records (a test)")
    args = parser.parse_args()

    import torch
    from transformers import AutoModelForSeq2SeqLM, AutoTokenizer

    device = "cuda" if torch.cuda.is_available() else "cpu"
    tokenizer = AutoTokenizer.from_pretrained(args.model, src_lang=NLLB_CODES["en"])
    model = AutoModelForSeq2SeqLM.from_pretrained(args.model).to(device).eval()
    if device == "cuda":
        model = model.half()  # half the memory, same quality for inference

    rows = [r for r in read_jsonl(args.input) if r["lang"] == "en" and r["variant"] == "original"]
    rows = rows[: args.limit] if args.limit else rows
    print(f"{len(rows)} English records to translate into {args.langs} on {device}")

    sentences_per_row = [split_sentences(r["text"]) or [r["text"]] for r in rows]
    unique = sorted({s for sents in sentences_per_row for s in sents})
    out = []
    for lang in args.langs:
        started = time.perf_counter()
        table = translate_sentences(
            unique, lang, model, tokenizer, args.batch_size, args.max_length, args.num_beams
        )
        for rec, sents in zip(rows, sentences_per_row, strict=True):
            new = dict(rec)
            new.update(
                id=f"{rec['id']}-{lang}",
                text=" ".join(table[s] for s in sents),
                lang=lang,
                script="cyrl",
                source=f"translated:{args.model.split('/')[-1]}",
                verified=False,
                notes="machine translation from English; needs a native speaker's check",
            )
            out.append(new)
        seconds = time.perf_counter() - started
        print(f"{lang}: {len(rows)} texts ({len(unique)} sentences) in {seconds:.0f} s")
    problems = validate_records(out)
    if problems:
        print("\n".join(problems[:20]))
        return 1
    write_jsonl(out, args.output)
    print(f"saved -> {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
