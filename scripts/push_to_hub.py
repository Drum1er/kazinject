"""Publish the dataset or the fine-tuned model on the Hugging Face Hub (week 7).

Without --yes the script only shows what it would upload. Repositories are created
PRIVATE; make them public on the website when both authors agree (and after checking the
licenses: data/README.md, "Licenses").

Examples (PowerShell expands no wildcards, the script does it itself):
  python scripts/push_to_hub.py dataset --repo-id Drum1er/kazinject \
      --files "data/release/*.jsonl" --license cc-by-4.0
  python scripts/push_to_hub.py model --repo-id Drum1er/kazinject-detector \
      --folder models/kazinject-detector --license mit
Add --yes to really upload.
"""

from __future__ import annotations

import argparse
import glob
import json
from collections import Counter
from pathlib import Path

from kazinject.data import read_jsonl, validate_records

ROOT = Path(__file__).resolve().parents[1]


def _front_matter(fields: dict) -> str:
    import yaml

    return "---\n" + yaml.safe_dump(fields, allow_unicode=True, sort_keys=False) + "---\n\n"


def dataset_card(rows: list[dict], license_id: str) -> str:
    langs = sorted({lang for r in rows for lang in r["lang"].split("-")})
    size = "n<1K" if len(rows) < 1000 else "1K<n<10K" if len(rows) < 10_000 else "10K<n<100K"
    front = _front_matter(
        {
            "license": license_id,
            "language": langs,
            "task_categories": ["text-classification"],
            "tags": ["prompt-injection", "llm-security", "kazakh", "guardrails"],
            "pretty_name": "KazInject",
            "size_categories": [size],
        }
    )
    body = (ROOT / "data" / "README.md").read_text(encoding="utf-8")
    return front + body


def model_card(folder: Path, license_id: str) -> str:
    info_path = folder / "train_info.json"
    info = json.loads(info_path.read_text(encoding="utf-8")) if info_path.exists() else {}
    cfg = info.get("config", {})
    history = info.get("history", [])
    lines = [
        "# KazInject detector",
        "",
        "A prompt-injection detector for Kazakh (and Russian/English) LLM applications, "
        "fine-tuned in the KazInject project. Output: `INJECTION` (attack) or `BENIGN`.",
        "",
        f"- Base model: `{cfg.get('base_model', '?')}`",
        f"- Best epoch (on val ROC-AUC): {info.get('best_epoch', '?')}",
        f"- Trained on normalised text: {cfg.get('normalize', '?')}",
        "",
        "| epoch | train loss | val AUC | val recall | val FPR |",
        "|---|---|---|---|---|",
    ]
    for h in history:
        lines.append(
            f"| {h.get('epoch')} | {h.get('train_loss', float('nan')):.4f} "
            f"| {h.get('val_auc', float('nan')):.3f} | {h.get('val_recall', float('nan')):.3f} "
            f"| {h.get('val_fpr', float('nan')):.3f} |"
        )
    lines += [
        "",
        "Test-set results are in the paper / thesis (the test split is never used for training).",
        "",
        "**Limitations:** trained on a small dataset; a guardrail is one layer of defence, not a "
        "guarantee. See https://github.com/Drum1er/kazinject for the threat model and ethics.",
    ]
    base = cfg.get("base_model", "")
    base_meta = {"base_model": base} if base else {}
    front = _front_matter(
        {
            "license": license_id,
            "language": ["kk", "ru", "en"],
            "pipeline_tag": "text-classification",
            "tags": ["prompt-injection", "llm-security", "kazakh"],
            **base_meta,
        }
    )
    return front + "\n".join(lines) + "\n"


def push_dataset(args: argparse.Namespace) -> int:
    files = sorted({f for pattern in args.files for f in glob.glob(pattern)})
    if not files:
        print(f"no files match {args.files}")
        return 1
    rows = [r for f in files for r in read_jsonl(f)]
    problems = validate_records(rows)
    if problems:
        print("\n".join(problems[:20]))
        return 1
    unverified = sum(not r["verified"] for r in rows)
    drafts = Counter(r["source"] for r in rows if r["source"].startswith("seed-draft"))
    print(f"{len(rows)} records in {len(files)} files -> dataset {args.repo_id}")
    if unverified:
        print(f"WARNING: {unverified} records are not verified by a native speaker")
    if drafts:
        print(f"WARNING: {sum(drafts.values())} records are the AI-written seed draft")
    card = dataset_card(rows, args.license)
    if not args.yes:
        print("dry run: add --yes to upload (the repository will be private)")
        return 0
    from huggingface_hub import HfApi

    api = HfApi()
    api.create_repo(args.repo_id, repo_type="dataset", private=not args.public, exist_ok=True)
    for f in files:
        api.upload_file(
            path_or_fileobj=f,
            path_in_repo=f"data/{Path(f).name}",
            repo_id=args.repo_id,
            repo_type="dataset",
        )
    api.upload_file(
        path_or_fileobj=card.encode("utf-8"),
        path_in_repo="README.md",
        repo_id=args.repo_id,
        repo_type="dataset",
    )
    print(f"done: https://huggingface.co/datasets/{args.repo_id}")
    return 0


def push_model(args: argparse.Namespace) -> int:
    folder = Path(args.folder)
    if not (folder / "config.json").exists():
        print(f"{folder} has no config.json; train a model first (kazinject train)")
        return 1
    print(f"{sum(1 for _ in folder.iterdir())} files from {folder} -> model {args.repo_id}")
    card = model_card(folder, args.license)
    if not args.yes:
        print("dry run: add --yes to upload (the repository will be private)")
        return 0
    from huggingface_hub import HfApi

    api = HfApi()
    api.create_repo(args.repo_id, repo_type="model", private=not args.public, exist_ok=True)
    api.upload_folder(folder_path=str(folder), repo_id=args.repo_id, repo_type="model")
    if not (folder / "README.md").exists():
        api.upload_file(
            path_or_fileobj=card.encode("utf-8"), path_in_repo="README.md", repo_id=args.repo_id
        )
    print(f"done: https://huggingface.co/{args.repo_id}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="kind", required=True)
    p = sub.add_parser("dataset")
    p.add_argument("--files", nargs="+", required=True, help="JSONL files or wildcards")
    p.set_defaults(func=push_dataset)
    p = sub.add_parser("model")
    p.add_argument("--folder", default="models/kazinject-detector")
    p.set_defaults(func=push_model)
    for p in sub.choices.values():
        p.add_argument("--repo-id", required=True, help="e.g. Drum1er/kazinject")
        p.add_argument("--license", required=True, help="e.g. cc-by-4.0, cc-by-nc-4.0, mit")
        p.add_argument("--public", action="store_true", help="create a public repository")
        p.add_argument("--yes", action="store_true", help="really upload (default: dry run)")
    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
