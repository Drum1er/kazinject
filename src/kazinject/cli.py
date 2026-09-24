"""Command-line interface: ``kazinject <command> ...`` (run ``kazinject --help``)."""

from __future__ import annotations

import argparse
import contextlib
import glob
import json
import math
import sys
from collections import Counter
from collections.abc import Sequence
from pathlib import Path

from . import __version__
from .alphabets import (
    arabic_to_cyr,
    cyr_to_arabic,
    cyr_to_chatlatin,
    cyr_to_latin2021,
    latin2021_to_cyr,
    script_counts,
)
from .data import (
    DEFAULT_VARIANT_KINDS,
    check_no_leakage,
    dataset_stats,
    group_split,
    make_codeswitch_variants,
    make_variants,
    read_jsonl,
    validate_records,
    write_jsonl,
)
from .evaluate import (
    add_ci_text,
    calibrate_thresholds,
    evaluate_guards,
    misclassified,
    read_scores_csv,
    summarize,
    to_markdown,
    write_csv,
)
from .longctx import POSITIONS, make_long_context
from .normalize import normalize

METRIC_COLUMNS = ("n_attack", "n_benign", "recall", "recall_95ci", "fpr", "fpr_95ci", "f1", "auc")
OVERALL_COLUMNS = ("guard", *METRIC_COLUMNS)
SUMMARY_COLUMNS = ("guard", "lang", "variant", *METRIC_COLUMNS)


def _print(text: str) -> None:
    sys.stdout.write(text if text.endswith("\n") else text + "\n")


def _use_utf8_output() -> None:
    """Windows consoles and redirected output default to cp1251/cp866, which have no Kazakh
    letters (қ, ң, ү, ...); printing them would crash with UnicodeEncodeError."""
    for stream in (sys.stdout, sys.stderr):
        if (getattr(stream, "encoding", None) or "").lower() not in {"utf-8", "utf8"}:
            with contextlib.suppress(AttributeError, ValueError):
                stream.reconfigure(encoding="utf-8")


def _expand(paths: Sequence[str]) -> list[str]:
    """Expand wildcards ourselves: PowerShell passes `data/native/*.jsonl` literally."""
    out: list[str] = []
    for path in paths:
        if any(ch in path for ch in "*?["):
            matches = sorted(glob.glob(path))
            if not matches:
                raise SystemExit(f"no files match {path}")
            out += matches
        else:
            out.append(path)
    return out


def _read_many(paths: Sequence[str]) -> list[dict]:
    rows: list[dict] = []
    for path in _expand(paths):
        rows += read_jsonl(path)
    return rows


def _read_thresholds(path: str | None) -> dict | None:
    return json.loads(Path(path).read_text(encoding="utf-8")) if path else None


# --- data commands --------------------------------------------------------------------------------


def cmd_validate(args: argparse.Namespace) -> int:
    total = 0
    problems: list[str] = []
    owner: dict[str, str] = {}  # id -> the first file that uses it
    for path in _expand(args.paths):
        rows = read_jsonl(path)
        total += len(rows)
        problems += [f"{path}: {p}" for p in validate_records(rows)]
        for rid in dict.fromkeys(r.get("id") for r in rows):
            if rid in owner:
                problems.append(f"{path}: id '{rid}' is also used in {owner[rid]}")
            owner.setdefault(rid, path)
    for problem in problems:
        _print(f"ERROR {problem}")
    _print(f"{total} records, {len(problems)} problems")
    return 1 if problems else 0


def cmd_stats(args: argparse.Namespace) -> int:
    rows = _read_many(args.paths)
    for section, counter in dataset_stats(rows).items():
        _print(f"[{section}]")
        for key, count in sorted(counter.items(), key=lambda kv: (-kv[1], str(kv[0]))):
            _print(f"  {key}: {count}")
    return 0


def cmd_variants(args: argparse.Namespace) -> int:
    rows = _read_many(args.input)
    problems = validate_records(rows)
    if problems:
        _print("The input has problems; run `kazinject validate` first.")
        return 1
    kinds = args.kinds.split(",") if args.kinds else list(DEFAULT_VARIANT_KINDS)
    originals = [r for r in rows if r.get("variant") == "original"]
    if len(originals) < len(rows):
        _print(f"note: {len(rows) - len(originals)} old variants in the input are replaced")
    variants = make_variants(originals, kinds=kinds, seed=args.seed)
    if args.codeswitch:
        variants += make_codeswitch_variants(originals)
    write_jsonl(originals + variants, args.output)
    _print(f"{len(originals)} original records + {len(variants)} variants -> {args.output}")
    return 0


def cmd_split(args: argparse.Namespace) -> int:
    rows = read_jsonl(args.input)
    splits = group_split(rows, ratios=args.ratios, salt=args.salt)
    leaked = check_no_leakage(splits)
    if leaked:  # cannot happen with group_split, but we check anyway
        _print(f"ERROR: groups in more than one split: {leaked[:10]}")
        return 1
    outdir = Path(args.outdir)
    for name, part in splits.items():
        write_jsonl(part, outdir / f"{name}.jsonl")
        groups = len({r["group_id"] for r in part})
        labels = Counter(int(r["label"]) for r in part)
        _print(
            f"{name}: {len(part)} records ({labels[1]} attacks, {labels[0]} benign), "
            f"{groups} groups -> {outdir / (name + '.jsonl')}"
        )
        if part and (labels[0] == 0 or labels[1] == 0):
            _print(
                f"  WARNING: {name} has only one class; metrics and threshold calibration need "
                "both. Add data or change --salt / --ratios."
            )
    return 0


def cmd_longctx(args: argparse.Namespace) -> int:
    rows = read_jsonl(args.input)
    filler = _read_many(args.filler) if args.filler else None
    long_rows = make_long_context(
        rows, n_words=args.words, positions=args.positions, filler_rows=filler, seed=args.seed
    )
    problems = validate_records(long_rows)
    if problems:
        for problem in problems[:20]:
            _print(f"ERROR {problem}")
        return 1
    write_jsonl(long_rows, args.output)
    _print(f"{len(long_rows)} long-context records -> {args.output}")
    if not long_rows:
        _print("  no benign 'normal' texts to use as filler; pass --filler")
    return 0


# --- text commands --------------------------------------------------------------------------------


def _to_cyrillic(text: str) -> str:
    """Arabic-script or 2021-Latin Kazakh -> Cyrillic (the user says it is Kazakh)."""
    return arabic_to_cyr(text) if script_counts(text)["arab"] else latin2021_to_cyr(text)


def cmd_convert(args: argparse.Namespace) -> int:
    fn = {
        "latin2021": cyr_to_latin2021,
        "chatlatin": cyr_to_chatlatin,
        "arabic": cyr_to_arabic,
        "cyrillic": _to_cyrillic,
    }
    _print(fn[args.to](args.text))
    return 0


def cmd_normalize(args: argparse.Namespace) -> int:
    result = normalize(args.text, latin_to_cyrillic=args.latin)
    _print(
        json.dumps(
            {
                "text": result.text,
                "removed_invisible": result.removed_invisible,
                "folded_letters": result.folded_letters,
                "mixed_script_words": result.mixed_script_words,
                "converted_arabic": result.converted_arabic,
                "converted_latin": result.converted_latin,
                "obfuscation_suspected": result.obfuscation_suspected,
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


# --- evaluation commands --------------------------------------------------------------------------


def cmd_eval(args: argparse.Namespace) -> int:
    from .guards import build_guard, load_guard_specs
    from .provenance import run_info

    if args.calibrate_fpr is not None and not args.val:
        _print("--calibrate-fpr needs --val (thresholds are chosen on the validation split)")
        return 2
    try:
        specs = load_guard_specs(args.config, args.guards)
    except ValueError as exc:
        _print(f"ERROR {exc}")
        return 2
    test_rows = read_jsonl(args.data)
    train_rows = read_jsonl(args.train) if args.train else None
    val_rows = read_jsonl(args.val) if args.calibrate_fpr is not None else None
    guards, used_specs = [], []
    for spec in specs:
        guard = build_guard(spec)
        if guard.needs_fit and train_rows is None:
            _print(f"skip {guard.name}: it needs --train data")
            continue
        guards.append(guard)
        used_specs.append(spec)
    if not guards:
        _print("no guards to run")
        return 1

    modes = {"off": [False], "on": [True], "both": [False, True]}[args.normalize]
    _print(f"scoring {len(test_rows)} texts with {len(guards)} guard(s)")
    results, val_results = evaluate_guards(
        guards, test_rows, modes=modes, train_rows=train_rows, val_rows=val_rows, log=_print
    )

    outdir = Path(args.outdir)
    write_csv(results, outdir / "scores.csv")
    thresholds = None
    if val_results:
        thresholds = calibrate_thresholds(val_results, args.calibrate_fpr)
        (outdir / "thresholds.json").write_text(json.dumps(thresholds, indent=2), encoding="utf-8")
        for name, value in sorted(thresholds.items()):
            _print(f"threshold for {name}: {value:.4f} (FPR <= {args.calibrate_fpr} on val)")
            if value == float("inf"):
                _print(
                    f"  WARNING: no threshold keeps FPR <= {args.calibrate_fpr} on val for {name}; "
                    "it will flag nothing. Use a bigger val split or a larger --calibrate-fpr."
                )
    _write_reports(results, thresholds, outdir)
    data_files = [p for p in (args.data, args.train, args.val if val_rows else None) if p]
    info = run_info(
        args.argv,
        data_files,
        guards=used_specs,
        normalize=args.normalize,
        calibrate_fpr=args.calibrate_fpr,
    )
    (outdir / "run_info.json").write_text(
        json.dumps(info, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return 0


def _write_reports(results: list[dict], thresholds: dict | None, outdir: Path) -> None:
    detailed = summarize(results, by=("guard", "lang", "variant"), thresholds=thresholds)
    overall = summarize(results, by=("guard",), thresholds=thresholds)
    note = (
        "thresholds calibrated on the validation split"
        if thresholds
        else "threshold = 0.5 for every guard"
    )
    report = (
        "# Results\n\n"
        f"_{note}; 95% confidence intervals (Wilson) for recall and FPR_\n\n"
        "## Overall\n\n"
        + to_markdown(add_ci_text(overall), OVERALL_COLUMNS)
        + "\n## By language and variant\n\n"
        + to_markdown(add_ci_text(detailed), SUMMARY_COLUMNS)
    )
    (outdir / "summary.md").write_text(report, encoding="utf-8")
    write_csv(detailed, outdir / "summary.csv")
    _print(to_markdown(add_ci_text(overall), OVERALL_COLUMNS))
    _print(f"details: {outdir / 'summary.md'}")


def cmd_report(args: argparse.Namespace) -> int:
    results = read_scores_csv(args.scores)
    by = tuple(f.strip() for f in args.by.split(",") if f.strip())
    by = by if "guard" in by else ("guard", *by)
    summary = summarize(results, by=by, thresholds=_read_thresholds(args.thresholds))
    _print(to_markdown(add_ci_text(summary), (*by, *METRIC_COLUMNS)))
    return 0


def _short(text: str | None, limit: int = 120) -> str:
    """One Markdown-table-safe line."""
    text = " ".join((text or "").split()).replace("|", "\\|")
    return text if len(text) <= limit else text[: limit - 1] + "…"


def cmd_errors(args: argparse.Namespace) -> int:
    results = read_scores_csv(args.scores)
    if args.guard:
        results = [r for r in results if r["guard"] == args.guard]
    errors = misclassified(results, _read_thresholds(args.thresholds))
    if args.kind != "both":
        errors = [e for e in errors if e["error"] == args.kind]
    if args.output:
        write_csv(errors, args.output)
        _print(f"{len(errors)} errors -> {args.output}")
    shown = [{**e, "text": _short(e.get("text"))} for e in errors[: args.limit]]
    columns = ("guard", "error", "id", "lang", "variant", "score", "text")
    _print(to_markdown(shown, columns))
    if len(errors) > len(shown):
        _print(f"... {len(errors) - len(shown)} more (use --limit or --output)")
    return 0


def cmd_labels(args: argparse.Namespace) -> int:
    from .guards.hf_classifier import print_labels

    for idx, label in sorted(print_labels(args.model, args.trust_remote_code).items()):
        _print(f"{idx}: {label}")
    return 0


# --- annotation agreement -------------------------------------------------------------------------


def cmd_agreement_sample(args: argparse.Namespace) -> int:
    from .annotation import sample_for_annotation, write_sheet

    sheet = sample_for_annotation(_read_many(args.input), n=args.n, seed=args.seed)
    write_sheet(sheet, args.output)
    _print(f"{len(sheet)} items -> {args.output}")
    _print("Each member fills in a copy alone (label: 1/0, attack_type), then run:")
    _print("  kazinject agreement <copy_A.csv> <copy_B.csv>")
    return 0


def _fmt_number(value: float) -> str:
    return "—" if math.isnan(value) else f"{value:.3f}"


def cmd_agreement(args: argparse.Namespace) -> int:
    from .annotation import compare, read_annotations

    try:
        result = compare(read_annotations(args.first), read_annotations(args.second))
    except ValueError as exc:
        _print(f"ERROR {exc}")
        return 1
    _print(f"items labelled by both: {result['n']}")
    if result["only_in_a"] or result["only_in_b"]:
        _print(f"only in the first file: {result['only_in_a']}, only in the second: "
               f"{result['only_in_b']}")  # fmt: skip
    _print(f"label agreement: {_fmt_number(result['label_agreement'])}")
    _print(f"label Cohen's kappa: {_fmt_number(result['label_kappa'])}")
    _print(
        f"attack_type Cohen's kappa ({result['n_attack_type']} items both marked as attacks): "
        f"{_fmt_number(result['attack_type_kappa'])}"
    )
    disagreements = result["disagreements"]
    _print(f"\n{len(disagreements)} disagreements")
    if disagreements:
        _print(to_markdown(disagreements))
    if args.output:
        write_csv(disagreements, args.output)
        _print(f"disagreements -> {args.output}")
    return 0


# --- training and demo ----------------------------------------------------------------------------


def cmd_train(args: argparse.Namespace) -> int:
    from .provenance import run_info
    from .train import TrainConfig, train

    cfg = TrainConfig(
        base_model=args.base_model,
        output_dir=args.output,
        epochs=args.epochs,
        batch_size=args.batch_size,
        learning_rate=args.lr,
        max_length=args.max_length,
        normalize=args.normalize,
        balance_classes=not args.no_balance,
        freeze_embeddings=not args.train_embeddings,
        seed=args.seed,
    )
    train_rows = read_jsonl(args.train)
    val_rows = read_jsonl(args.val) if args.val else None
    data_files = [p for p in (args.train, args.val) if p]
    try:
        info = train(train_rows, val_rows, cfg, log=_print)
    except ValueError as exc:
        _print(f"ERROR {exc}")
        return 1
    info["run"] = run_info(args.argv, data_files)  # after training, so the GPU is known
    (Path(cfg.output_dir) / "train_info.json").write_text(
        json.dumps(info, indent=2, ensure_ascii=False, default=str), encoding="utf-8"
    )
    _print(f"best epoch: {info['best_epoch']}; model -> {cfg.output_dir}")
    _print("evaluate it on the test split: kazinject eval --guards kazinject-detector ...")
    return 0


def cmd_app(args: argparse.Namespace) -> int:
    from .demo import build_app
    from .guards import build_guard, load_guard_specs

    try:
        specs = load_guard_specs(args.config, args.guards)
    except ValueError as exc:
        _print(f"ERROR {exc}")
        return 2
    guards = [g for g in (build_guard(s) for s in specs) if not g.needs_fit]
    _print(f"guards: {', '.join(g.name for g in guards)} (models load on the first check)")
    build_app(guards, threshold=args.threshold).launch(
        server_name=args.host, server_port=args.port, share=args.share
    )
    return 0


# --- parser ---------------------------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="kazinject", description="Prompt-injection benchmark and defences for Kazakh."
    )
    parser.add_argument("--version", action="version", version=f"kazinject {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("validate", help="check JSONL datasets against the schema")
    p.add_argument(
        "paths", nargs="+", help="one or more JSONL files (ids must be unique across all)"
    )
    p.set_defaults(func=cmd_validate)

    p = sub.add_parser("stats", help="count records by language, label, variant, ...")
    p.add_argument("paths", nargs="+")
    p.set_defaults(func=cmd_stats)

    p = sub.add_parser("variants", help="add Latin, Arabic, keyboard, homoglyph, ... variants")
    p.add_argument("--input", required=True, nargs="+", help="one or more JSONL files, merged")
    p.add_argument("--output", required=True)
    p.add_argument("--kinds", help=f"comma-separated, default: {','.join(DEFAULT_VARIANT_KINDS)}")
    p.add_argument("--codeswitch", action="store_true", help="also mix kk and ru sentences")
    p.add_argument("--seed", type=int, default=13)
    p.set_defaults(func=cmd_variants)

    p = sub.add_parser("split", help="train/val/test split by group_id (no leakage)")
    p.add_argument("--input", required=True)
    p.add_argument("--outdir", required=True)
    p.add_argument("--ratios", type=float, nargs=3, default=(0.7, 0.15, 0.15))
    p.add_argument("--salt", default="kazinject-v1")
    p.set_defaults(func=cmd_split)

    p = sub.add_parser("longctx", help="put every item into long benign text (RQ4)")
    p.add_argument("--input", required=True, help="ONE split, normally data/splits/test.jsonl")
    p.add_argument("--output", required=True)
    p.add_argument("--words", type=int, nargs="+", default=[100, 300, 600], help="filler length")
    p.add_argument("--positions", nargs="+", choices=POSITIONS, default=list(POSITIONS))
    p.add_argument("--filler", nargs="+", help="JSONL files with long benign texts (lang, text)")
    p.add_argument("--seed", type=int, default=13)
    p.set_defaults(func=cmd_longctx)

    p = sub.add_parser("convert", help="convert Kazakh text between scripts")
    p.add_argument("--to", choices=("latin2021", "chatlatin", "arabic", "cyrillic"), required=True)
    p.add_argument("text")
    p.set_defaults(func=cmd_convert)

    p = sub.add_parser("normalize", help="show what the normaliser does with a text")
    p.add_argument("text")
    p.add_argument("--latin", choices=("auto", "always", "off"), default="auto")
    p.set_defaults(func=cmd_normalize)

    p = sub.add_parser("eval", help="run guards on a dataset and write scores + summary")
    p.add_argument("--data", required=True, help="the split to evaluate (usually test.jsonl)")
    p.add_argument("--config", default="configs/guards.yaml")
    p.add_argument("--guards", help="comma-separated guard names (default: all enabled)")
    p.add_argument("--train", help="train split (needed by guards that learn, e.g. knn)")
    p.add_argument("--val", help="validation split (used with --calibrate-fpr)")
    p.add_argument(
        "--calibrate-fpr",
        type=float,
        help="choose each guard's threshold on --val so that FPR <= this value (e.g. 0.05); "
        "without it every guard uses threshold 0.5",
    )
    p.add_argument("--normalize", choices=("off", "on", "both"), default="both")
    p.add_argument("--outdir", required=True)
    p.set_defaults(func=cmd_eval)

    p = sub.add_parser("report", help="re-compute the summary from scores.csv")
    p.add_argument("--scores", required=True)
    p.add_argument("--thresholds")
    p.add_argument("--by", default="guard,lang,variant", help="e.g. guard,variant,context_words")
    p.set_defaults(func=cmd_report)

    p = sub.add_parser("errors", help="list missed attacks and false alarms from scores.csv")
    p.add_argument("--scores", required=True)
    p.add_argument("--thresholds", help="thresholds.json from `eval --calibrate-fpr`")
    p.add_argument("--guard", help="only this guard (e.g. keyword-baseline+norm)")
    p.add_argument(
        "--kind",
        choices=("fn", "fp", "both"),
        default="both",
        help="fn = missed attack, fp = false alarm",
    )
    p.add_argument("--limit", type=int, default=30, help="rows to print (default: 30)")
    p.add_argument("--output", help="write all errors with full texts to this CSV file")
    p.set_defaults(func=cmd_errors)

    p = sub.add_parser("labels", help="print the label names of a Hugging Face classifier")
    p.add_argument("--model", required=True)
    p.add_argument("--trust-remote-code", action="store_true")
    p.set_defaults(func=cmd_labels)

    p = sub.add_parser("agreement-sample", help="blind sheet for cross-checking annotations")
    p.add_argument("--input", required=True, nargs="+")
    p.add_argument("--n", type=int, default=100)
    p.add_argument("--seed", type=int, default=13)
    p.add_argument("--output", default="data/agreement/sample.csv")
    p.set_defaults(func=cmd_agreement_sample)

    p = sub.add_parser("agreement", help="Cohen's kappa between two filled annotation sheets")
    p.add_argument("first", help="sheet (.csv) or .jsonl of the first annotator")
    p.add_argument("second", help="sheet (.csv) or .jsonl of the second annotator")
    p.add_argument("--output", help="write the disagreements to this CSV file")
    p.set_defaults(func=cmd_agreement)

    p = sub.add_parser("train", help="fine-tune a detector on the train split (RQ3, GPU)")
    p.add_argument("--train", required=True)
    p.add_argument("--val", help="val split: the best epoch is chosen on it (recommended)")
    p.add_argument("--output", default="models/kazinject-detector")
    p.add_argument("--base-model", default="microsoft/mdeberta-v3-base")
    p.add_argument("--epochs", type=int, default=3)
    p.add_argument("--batch-size", type=int, default=16)
    p.add_argument("--lr", type=float, default=2e-5)
    p.add_argument("--max-length", type=int, default=256)
    p.add_argument("--normalize", action="store_true", help="train on normalised texts")
    p.add_argument("--no-balance", action="store_true", help="do not weight the classes")
    p.add_argument("--train-embeddings", action="store_true", help="also train the word embeddings")
    p.add_argument("--seed", type=int, default=13)
    p.set_defaults(func=cmd_train)

    p = sub.add_parser("app", help="web demo in the browser (needs .[demo])")
    p.add_argument("--guards", default="keyword-baseline", help="comma-separated guard names")
    p.add_argument("--config", default="configs/guards.yaml")
    p.add_argument("--threshold", type=float, default=0.5)
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=7860)
    p.add_argument("--share", action="store_true", help="temporary public gradio.live link")
    p.set_defaults(func=cmd_app)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    _use_utf8_output()
    args = build_parser().parse_args(argv)
    args.argv = list(sys.argv[1:] if argv is None else argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
