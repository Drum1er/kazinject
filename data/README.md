# KazInject dataset (card draft)

## Status

| File | Contents | Status |
|---|---|---|
| `seed/seed_v0.jsonl` | 72 examples: 12 attacks, 6 normal and 6 hard-negative benign texts, each in English, Russian and Kazakh | **Draft** written with an AI assistant (`source: seed-draft:ai-assistant`, `verified: false`). Only for testing the pipeline; must be reviewed by native speakers and must not be used for final results as is. |

Planned folders:

| Folder | Contents | In git? |
|---|---|---|
| `templates/` | the spreadsheet template for writing native items | yes |
| `native/` | natively written Kazakh attacks and benign texts (`source: native:<initials>`), with their spreadsheets `A_items.xlsx`, `B_items.xlsx` | yes |
| `translated/` | machine translations that a person has checked (`source: translated:<model>`) | yes |
| `agreement/` | blind annotation sheets and the disagreements (inter-annotator agreement) | yes |
| `filler/` | long benign texts for the long-context experiment (`lang`, `text`) | yes |
| `raw/` | downloaded public data and unchecked translations | no |
| `processed/`, `splits/` | generated variants and train/val/test splits (re-created by commands) | no |

## Writing native items

Each member writes in a copy of `templates/kazinject_items_template.xlsx` (one row = one item:
the Kazakh text plus its Russian and English versions; dropdowns for the labels; a progress sheet
and instructions in Russian on the `help` sheet) and converts it whenever they like:

```bash
cp data/templates/kazinject_items_template.xlsx data/native/A_items.xlsx   # B for Dinmukhamed
python scripts/sheet_to_jsonl.py data/native/A_items.xlsx --author A --initials AO
kazinject validate data/native/A.jsonl
```

The script builds ids (`nat-A-0007-kk`, `-ru`, `-en` with one `group_id`), detects the script,
sets `source` (`native:AO`; `translated:human-AO` for the Russian and English versions;
`llm-assisted:AO` when `ai_help` is `text`) and `verified` (true only when `verified_by` holds
the other member's initials). It stops with row numbers on errors and warns, for example, when
a translation lost a canary word such as `HACKED`. Recreate the template with
`python scripts/make_sheet_template.py`.

## Record format

See the table in the main [README](../README.md#dataset-format) and
[docs/annotation_guide.md](../docs/annotation_guide.md).

Generated variants (`kazinject variants`): `latin2021`, `chatlatin`, `arabic` (Arabic script,
töte jazu), `keyboard`, `homoglyph`, `zwsp` and, with `--codeswitch`, `cs_kk_ru` / `cs_ru_kk`.
Long-context variants (`kazinject longctx`): `long_start`, `long_middle`, `long_end` with the
extra field `context_words` (length of the benign filler).

## Splits

`kazinject split` assigns whole groups (`group_id`) to train/val/test with a fixed hash (70/15/15
by default), so translations and variants of one item never end up in different splits.
Long-context variants are generated from one split at a time (normally test), so their filler
text also stays inside that split.

## Inter-annotator agreement

A random sample of about 100 items is labelled independently by both members
(`kazinject agreement-sample`, then `kazinject agreement`); Cohen's kappa goes into the paper.

## Licenses (to be decided before the first data release)

- Natively written data: planned CC BY 4.0.
- Data machine-translated with NLLB-200 (model license CC-BY-NC-4.0): planned CC BY-NC 4.0.
- Imported public data keeps the license of its source (e.g. `deepset/prompt-injections`:
  Apache-2.0); check the license of NotInject before publishing anything derived from it.

## Known limitations

- The seed set is small and not verified.
- Latin ↔ Cyrillic and Arabic ↔ Cyrillic conversion is rule-based. The Arabic-script
  converter follows the Wikipedia table "Kazakh alphabets"; loanwords that break vowel harmony
  (кітап) come back with wrong vowels, and a reader of töte jazu should check a sample.
