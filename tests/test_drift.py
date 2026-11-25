"""Tests for the week 9 drift comparison (eval/measure_drift.py) on small made-up pages; no network.

Run:  .venv/bin/python -m unittest discover -s tests -v
"""
import pathlib
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "eval"))
import measure_drift as m  # noqa: E402


def page(url, text, date="2020-01-01", heading="Intro", updated="2026-10-01"):
    return {"id": "x" + str(abs(hash(url)) % 1000), "url": url, "domain": "housing", "source": "GOV.UK",
            "title": "T", "public_updated_at": date, "updated_at": updated,
            "words": len(text.split()), "sections": [{"heading": heading, "text": text}]}


class CompareTest(unittest.TestCase):
    def run_compare(self, old, new):
        with tempfile.TemporaryDirectory() as raw:
            df, diff = m.compare_pages({p["url"]: p for p in old}, {p["url"]: p for p in new}, pathlib.Path(raw))
        return df.set_index("url"), diff

    def test_statuses(self):
        old = [page("a", "same text"), page("b", "old words here"), page("c", "x"), page("d", "y")]
        new = [page("a", "same text"), page("b", "new words here"), page("c", "x", updated="2026-11-20")]
        df, diff = self.run_compare(old, new)
        self.assertEqual(df.loc["a", "status"], "unchanged")
        self.assertEqual(df.loc["b", "status"], "text changed")
        self.assertEqual(df.loc["c", "status"], "date only")
        self.assertEqual(df.loc["d", "status"], "unreachable")
        self.assertTrue(df.loc["b", "silent_change"])  # public date unchanged
        self.assertEqual((df.loc["b", "words_removed"], df.loc["b", "words_added"]), (1, 1))
        self.assertTrue(any("- old" in line for line in diff) and any("+ new" in line for line in diff))

    def test_dated_change_is_not_silent(self):
        df, _ = self.run_compare([page("a", "one two")], [page("a", "one three", date="2026-11-01")])
        self.assertFalse(df.loc["a", "silent_change"])

    def test_headings(self):
        df, _ = self.run_compare([page("a", "t", heading="Old")], [page("a", "t", heading="New")])
        self.assertEqual((df.loc["a", "headings_removed"], df.loc["a", "headings_added"]), ("Old", "New"))


if __name__ == "__main__":
    unittest.main()
