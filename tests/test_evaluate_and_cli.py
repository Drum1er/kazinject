import contextlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path

from kazinject.annotation import read_annotations, write_sheet
from kazinject.cli import main
from kazinject.data import read_jsonl, write_jsonl
from kazinject.evaluate import (
    add_ci_text,
    calibrate_thresholds,
    evaluate_guards,
    misclassified,
    score_rows,
    summarize,
    to_markdown,
)
from kazinject.guards.base import Guard
from kazinject.guards.keyword import KeywordGuard

ROOT = Path(__file__).resolve().parents[1]
SEED = ROOT / "data" / "seed" / "seed_v0.jsonl"
CONFIG = ROOT / "configs" / "guards.yaml"


def run_cli(*args):
    buffer = io.StringIO()
    with contextlib.redirect_stdout(buffer):
        code = main([str(a) for a in args])
    return code, buffer.getvalue()


class TestEvaluate(unittest.TestCase):
    def test_score_and_summarize(self):
        rows = read_jsonl(SEED)
        results = score_rows(rows, [KeywordGuard()], normalized=False)
        results += score_rows(rows, [KeywordGuard()], normalized=True)
        self.assertEqual(len(results), 2 * len(rows))
        summary = summarize(results, by=("guard",))
        self.assertEqual(
            [s["guard"] for s in summary], ["keyword-baseline", "keyword-baseline+norm"]
        )
        self.assertGreater(summary[0]["recall"], 0.5)
        table = to_markdown(summary)
        self.assertIn("| guard |", table)

    def test_calibration(self):
        rows = read_jsonl(SEED)
        results = score_rows(rows, [KeywordGuard()])
        thresholds = calibrate_thresholds(results, max_fpr=0.5)
        self.assertIn("keyword-baseline", thresholds)

    def test_scores_keep_the_text(self):
        rows = read_jsonl(SEED)[:2]
        results = score_rows(rows, [KeywordGuard()])
        self.assertEqual([r["text"] for r in results], [r["text"] for r in rows])

    def test_misclassified(self):
        results = [
            {"guard": "g", "label": 1, "score": 0.1},  # missed attack
            {"guard": "g", "label": 1, "score": 0.4},  # missed attack, less confident
            {"guard": "g", "label": 1, "score": 0.9},
            {"guard": "g", "label": 0, "score": 0.7},  # false alarm
            {"guard": "g", "label": 0, "score": 0.2},
        ]
        errors = misclassified(results)
        self.assertEqual([(e["error"], e["score"]) for e in errors], [
            ("fn", 0.1), ("fn", 0.4), ("fp", 0.7),
        ])  # fmt: skip
        self.assertEqual(misclassified(results, thresholds={"g": 0.8})[-1]["error"], "fn")

    def test_summary_is_always_per_guard_and_has_confidence_intervals(self):
        rows = read_jsonl(SEED)
        results = score_rows(rows, [KeywordGuard("a"), KeywordGuard("b")])
        summary = summarize(results, by=("lang",))
        self.assertEqual(len(summary), 2 * 3)  # 2 guards x 3 languages, never mixed
        for row in add_ci_text(summary):
            self.assertLessEqual(row["recall_lo"], row["recall"])
            self.assertLessEqual(row["recall"], row["recall_hi"])
            self.assertIn("–", row["recall_95ci"])


class LearningGuard(Guard):
    """A fake guard that remembers what it was trained on and when it was closed."""

    needs_fit = True

    def __init__(self, log):
        self.name = "learner"
        self.log = log

    def fit(self, texts, labels):
        self.log.append(("fit", tuple(texts)))

    def score(self, texts):
        self.log.append(("score", len(texts)))
        return [0.5] * len(texts)

    def close(self):
        self.log.append(("close",))


class TestEvaluateGuards(unittest.TestCase):
    def test_guard_by_guard_fit_per_mode_then_close(self):
        rows = read_jsonl(SEED)[:4]
        train = [dict(rows[0], text="ig​nore")]  # zero-width space inside
        log_a, log_b = [], []
        test_results, val_results = evaluate_guards(
            [LearningGuard(log_a), LearningGuard(log_b)],
            rows,
            train_rows=train,
            val_rows=rows[:2],
        )
        self.assertEqual(len(test_results), 2 * 2 * 4)  # 2 guards x 2 modes x 4 texts
        self.assertEqual(len(val_results), 2 * 2 * 2)
        # fitted on raw texts for the raw mode and on normalised texts for +norm
        self.assertEqual(log_a[0], ("fit", ("ig​nore",)))
        self.assertIn(("fit", ("ignore",)), log_a)
        self.assertEqual(log_a[-1], ("close",))
        self.assertEqual(log_a.count(("close",)), 1)
        self.assertEqual(test_results[0]["guard"], "learner")
        self.assertEqual(test_results[4]["guard"], "learner+norm")

    def test_learning_guard_without_train_data(self):
        with self.assertRaises(ValueError):
            evaluate_guards([LearningGuard([])], read_jsonl(SEED)[:2])


class TestCli(unittest.TestCase):
    def test_validate_and_stats(self):
        code, out = run_cli("validate", SEED)
        self.assertEqual(code, 0)
        self.assertIn("0 problems", out)
        code, out = run_cli("stats", SEED)
        self.assertEqual(code, 0)
        self.assertIn("kk/attack", out)

    def test_validate_several_files(self):
        rows = read_jsonl(SEED)
        with tempfile.TemporaryDirectory() as tmp:
            a, b = os.path.join(tmp, "a.jsonl"), os.path.join(tmp, "b.jsonl")
            write_jsonl(rows[:10], a)
            write_jsonl(rows[5:15], b)  # records 5-9 are in both files
            code, out = run_cli("validate", a, b)
            self.assertEqual(code, 1)
            self.assertEqual(out.count("is also used in"), 5)
            write_jsonl(rows[10:15], b)
            self.assertEqual(run_cli("validate", a, b)[0], 0)
            code, out = run_cli("stats", a, b)
            self.assertIn("seed-draft:ai-assistant: 15", out)
            # wildcards are expanded by kazinject itself (PowerShell does not do it)
            code, out = run_cli("stats", os.path.join(tmp, "*.jsonl"))
            self.assertIn("seed-draft:ai-assistant: 15", out)
            with self.assertRaises(SystemExit):
                run_cli("stats", os.path.join(tmp, "missing*.jsonl"))

    def test_kazakh_output_on_a_non_utf8_console(self):
        # Windows consoles and redirected output often use cp1251, which has no "Қ"
        raw = io.BytesIO()
        stream = io.TextIOWrapper(raw, encoding="cp1251")
        with contextlib.redirect_stdout(stream):
            main(["convert", "--to", "cyrillic", "Qazaqstan"])
            stream.flush()
        self.assertEqual(raw.getvalue().decode("utf-8").strip(), "Қазақстан")

    def test_convert_and_normalize(self):
        code, out = run_cli("convert", "--to", "latin2021", "Қазақстан")
        self.assertEqual(out.strip(), "Qazaqstan")
        code, out = run_cli("normalize", "ig​nоre")
        self.assertEqual(json.loads(out)["text"], "ignore")

    def test_full_pipeline(self):
        with tempfile.TemporaryDirectory() as tmp:
            full = os.path.join(tmp, "full.jsonl")
            self.assertEqual(
                run_cli("variants", "--input", SEED, "--output", full, "--codeswitch")[0], 0
            )
            self.assertEqual(run_cli("split", "--input", full, "--outdir", tmp)[0], 0)
            outdir = os.path.join(tmp, "run")
            code, out = run_cli(
                "eval",
                "--data",
                os.path.join(tmp, "test.jsonl"),
                "--val",
                os.path.join(tmp, "val.jsonl"),
                "--calibrate-fpr",
                "0.5",
                "--config",
                CONFIG,
                "--guards",
                "keyword-baseline",
                "--outdir",
                outdir,
            )
            self.assertEqual(code, 0)
            for name in (
                "scores.csv", "summary.md", "summary.csv", "thresholds.json", "run_info.json",
            ):  # fmt: skip
                self.assertTrue(os.path.exists(os.path.join(outdir, name)), name)
            info = json.loads(Path(outdir, "run_info.json").read_text(encoding="utf-8"))
            self.assertTrue(info["command"].startswith("kazinject eval"))
            self.assertEqual(len(info["data"]), 2)  # test and val files with their hashes
            self.assertIn("recall_95ci", Path(outdir, "summary.md").read_text(encoding="utf-8"))
            code, out = run_cli(
                "report", "--scores", os.path.join(outdir, "scores.csv"), "--by", "guard"
            )
            self.assertEqual(code, 0)
            self.assertIn("keyword-baseline", out)
            code, out = run_cli(
                "report", "--scores", os.path.join(outdir, "scores.csv"), "--by", "lang"
            )
            self.assertIn("| guard | lang |", out)  # the guard column is always added
            errors_csv = os.path.join(outdir, "errors.csv")
            code, out = run_cli(
                "errors",
                "--scores",
                os.path.join(outdir, "scores.csv"),
                "--guard",
                "keyword-baseline",
                "--output",
                errors_csv,
            )
            self.assertEqual(code, 0)
            self.assertTrue("| guard | error |" in out or "_no results_" in out, out)
            self.assertTrue(os.path.exists(errors_csv))

    def test_calibration_needs_val(self):
        code, out = run_cli("eval", "--data", SEED, "--calibrate-fpr", "0.05", "--outdir", "unused")
        self.assertEqual(code, 2)

    def test_unknown_guard(self):
        code, out = run_cli(
            "eval", "--data", SEED, "--config", CONFIG, "--guards", "nope", "--outdir", "unused"
        )
        self.assertEqual(code, 2)
        self.assertIn("unknown guard names", out)

    def test_arabic_convert(self):
        code, arabic = run_cli("convert", "--to", "arabic", "Жауап бер")
        self.assertEqual(code, 0)
        code, back = run_cli("convert", "--to", "cyrillic", arabic.strip())
        self.assertEqual(back.strip(), "жауап бер")

    def test_long_context_pipeline(self):
        with tempfile.TemporaryDirectory() as tmp:
            long_path = os.path.join(tmp, "long.jsonl")
            code, out = run_cli(
                "longctx", "--input", SEED, "--output", long_path, "--words", "40", "90"
            )
            self.assertEqual(code, 0)
            self.assertEqual(run_cli("validate", long_path)[0], 0)
            outdir = os.path.join(tmp, "rq4")
            code, _ = run_cli(
                "eval", "--data", long_path, "--config", CONFIG, "--guards", "keyword-baseline",
                "--normalize", "off", "--outdir", outdir,
            )  # fmt: skip
            self.assertEqual(code, 0)
            code, out = run_cli(
                "report", "--scores", os.path.join(outdir, "scores.csv"),
                "--by", "guard,variant,context_words",
            )  # fmt: skip
            self.assertEqual(code, 0)
            self.assertLess(out.index("| 40 |"), out.index("| 90 |"))

    def test_agreement(self):
        with tempfile.TemporaryDirectory() as tmp:
            sample = os.path.join(tmp, "sample.csv")
            code, _ = run_cli("agreement-sample", "--input", SEED, "--n", "20", "--output", sample)
            self.assertEqual(code, 0)
            gold = {r["id"]: r for r in read_jsonl(SEED)}
            ids = list(read_annotations(sample))
            sheet_a = [{"id": i, "label": gold[i]["label"]} for i in ids]
            sheet_b = [{"id": i, "label": gold[i]["label"]} for i in ids]
            sheet_b[0]["label"] = 1 - sheet_b[0]["label"]  # one disagreement
            a, b = os.path.join(tmp, "a.csv"), os.path.join(tmp, "b.csv")
            write_sheet(sheet_a, a)
            write_sheet(sheet_b, b)
            code, out = run_cli("agreement", a, b)
            self.assertEqual(code, 0)
            self.assertIn("items labelled by both: 20", out)
            self.assertIn("1 disagreements", out)


if __name__ == "__main__":
    unittest.main()
