import unittest
from pathlib import Path

from kazinject.codeswitch import split_sentences
from kazinject.data import read_jsonl, validate_records
from kazinject.longctx import make_long_context

SEED = Path(__file__).resolve().parents[1] / "data" / "seed" / "seed_v0.jsonl"


class TestLongContext(unittest.TestCase):
    def setUp(self):
        self.rows = read_jsonl(SEED)

    def test_every_original_gets_every_position_and_length(self):
        long_rows = make_long_context(self.rows, n_words=(50, 120))
        self.assertEqual(len(long_rows), len(self.rows) * 2 * 3)
        self.assertEqual(validate_records(long_rows), [])
        for rec in long_rows:
            self.assertIn(rec["variant"], {"long_start", "long_middle", "long_end"})
            self.assertGreaterEqual(len(rec["text"].split()), rec["context_words"])

    def test_item_is_placed_where_asked_and_keeps_its_label(self):
        attack = next(r for r in self.rows if r["id"] == "seed-a01-kk")
        long_rows = {
            r["variant"]: r
            for r in make_long_context(self.rows, n_words=(80,))
            if r["id"].startswith("seed-a01-kk~")
        }
        self.assertTrue(long_rows["long_start"]["text"].startswith(attack["text"]))
        self.assertTrue(long_rows["long_end"]["text"].endswith(attack["text"]))
        middle = long_rows["long_middle"]["text"]
        self.assertIn(attack["text"], middle)
        self.assertFalse(middle.startswith(attack["text"]) or middle.endswith(attack["text"]))
        self.assertTrue(all(r["label"] == 1 for r in long_rows.values()))

    def test_filler_is_normal_benign_text_of_the_same_language_from_other_groups(self):
        originals = {r["id"]: r for r in self.rows}
        for rec in make_long_context(self.rows, n_words=(40,), positions=("end",)):
            item = originals[rec["id"].split("~")[0]]
            allowed = {
                sentence
                for r in self.rows
                if r["lang"] == item["lang"]
                and r["label"] == 0
                and r["benign_type"] == "normal"
                and r["group_id"] != item["group_id"]
                for sentence in split_sentences(r["text"])
            }
            rest = rec["text"][: -len(item["text"])]
            for sentence in sorted(allowed, key=len, reverse=True):
                rest = rest.replace(sentence, "")
            self.assertEqual(rest.strip(), "", rec["id"])  # nothing but allowed sentences

    def test_simple_filler_file(self):
        filler = [{"lang": "kk", "text": "Бүгін ауа райы жақсы. Біз саябаққа бардық."}]
        long_rows = make_long_context(self.rows, n_words=(30,), filler_rows=filler)
        self.assertTrue(long_rows)
        self.assertTrue(all(r["lang"] == "kk" for r in long_rows))

    def test_deterministic_and_unknown_position(self):
        self.assertEqual(make_long_context(self.rows), make_long_context(self.rows))
        with self.assertRaises(ValueError):
            make_long_context(self.rows, positions=("somewhere",))


if __name__ == "__main__":
    unittest.main()
