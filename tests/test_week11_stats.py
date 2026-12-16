"""Tests for the week 11 statistics (eval/analyse_week11.py) on small made-up data; no models.

Run:  .venv/bin/python -m unittest discover -s tests -v
"""
import pathlib
import sys
import unittest

import numpy as np
import pandas as pd

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "eval"))
import analyse_week11 as a  # noqa: E402
import score_answers  # noqa: E402


class IntervalTest(unittest.TestCase):
    def test_wilson_known_values(self):
        lo, hi = a.wilson(5, 10)
        self.assertAlmostEqual(lo, 0.2366, places=4)
        self.assertAlmostEqual(hi, 0.7634, places=4)
        lo, hi = a.wilson(0, 10)
        self.assertEqual(lo, 0.0)
        self.assertAlmostEqual(hi, 0.2775, places=4)
        self.assertTrue(np.isnan(a.wilson(0, 0)[0]))

    def test_score_answers_uses_the_same_interval(self):
        self.assertEqual(score_answers.wilson_ci(0.5, 10), "0.237-0.763")
        self.assertIsNone(score_answers.wilson_ci(None, 0))

    def test_cluster_bootstrap_resamples_topics(self):
        # two topics, all values equal inside a topic: every resample mean is 0, 0.5 or 1
        lo, hi = a.cluster_bootstrap([1, 1, 1, 0, 0, 0], ["A", "A", "A", "B", "B", "B"], b=500)
        self.assertEqual((lo, hi), (0.0, 1.0))
        lo, hi = a.cluster_bootstrap([1, 1, 1, 1], ["A", "A", "B", "B"], b=200)
        self.assertEqual((lo, hi), (1.0, 1.0))


class TestsTest(unittest.TestCase):
    def test_mcnemar_exact(self):
        x = [True] * 8 + [False] * 2 + [True] * 5
        y = [False] * 8 + [True] * 2 + [True] * 5
        b, c, p = a.mcnemar_exact(x, y)
        self.assertEqual((b, c), (8, 2))
        self.assertAlmostEqual(p, 0.109375, places=6)  # two-sided binomial, 10 discordant pairs
        self.assertEqual(a.mcnemar_exact([True], [True])[2], 1.0)

    def test_holm(self):
        adj = a.holm([0.01, 0.04, 0.03, 0.2])
        np.testing.assert_allclose(adj, [0.04, 0.09, 0.09, 0.2])

    def test_cochran_q(self):
        # textbook example: 3 conditions, 4 subjects
        t = [[1, 1, 0], [1, 0, 0], [1, 1, 1], [1, 0, 0]]
        q, dof, p = a.cochran_q(t)
        self.assertEqual(dof, 2)
        self.assertAlmostEqual(q, 4.6667, places=3)
        self.assertAlmostEqual(p, 0.09697, places=4)
        self.assertEqual(a.cochran_q([[1, 1], [0, 0]]), (0.0, 1, 1.0))


def answers():
    """Two topics x two languages x two conditions, with one refusal and one invented number."""
    rows = []
    for qid, answerable in (("H01", True), ("U01", False)):
        for lang in ("en", "ur"):
            for cond in ("grounded", "ungrounded"):
                refused = cond == "grounded" and (not answerable or lang == "ur")
                rows.append({"split": "heldout", "qid": qid, "lang": lang, "condition": cond,
                             "answerable": answerable, "refused": refused,
                             "cited": cond == "grounded" and not refused, "cites_answer": cond == "grounded",
                             "lang_ok": True, "n_key_numbers": 1.0 if answerable else 0.0,
                             "key_numbers_all": (None if refused or not answerable else cond == "grounded"),
                             "key_numbers_any": (None if refused or not answerable else cond == "grounded"),
                             "unknown_number": None if refused else (cond == "ungrounded" and lang == "en"),
                             "reason": "", "answer": "x", "question": "q", "domain": "housing",
                             "question_en": "q", "reference_answer": "r"})
    df = pd.DataFrame(rows)
    for c in a.BOOL_COLS:
        df[c] = a.to_bool(df[c])
    return df


class PairedTest(unittest.TestCase):
    def test_refusal_counts_as_missing_key_numbers(self):
        p = a.paired_frame(answers())
        ur = p[(p.qid == "H01") & (p.lang == "ur")].iloc[0]
        self.assertTrue(ur.g_refused)
        self.assertFalse(ur.g_keys_all)   # refused -> not present, the pair is kept
        self.assertFalse(ur.u_keys_all)
        self.assertTrue(ur.has_keys)
        en = p[(p.qid == "H01") & (p.lang == "en")].iloc[0]
        self.assertTrue(en.g_keys_all)

    def test_paired_and_proportions_agree(self):
        df = answers()
        tests = a.paired_tests(a.paired_frame(df))
        row = tests[(tests.split == "ALL") & (tests.measure == "unanswerable_refused") & (tests.lang == "ALL")].iloc[0]
        self.assertEqual((row.pairs, row.only_grounded, row.only_ungrounded), (2, 2, 0))
        props = a.proportions(df)
        r = props[(props.split == "ALL") & (props.measure == "unknown_number") & (props.condition == "ungrounded")
                  & (props.lang == "ALL")].iloc[0]
        self.assertEqual((r.k, r.n), (2, 4))

    def test_failure_categories(self):
        cases = a.failure_cases(answers(), annotations=None)
        counts = cases.groupby("category").size().to_dict()
        self.assertEqual(counts.get("G2"), 1)   # answerable Urdu question refused
        self.assertEqual(counts.get("U1"), 2)   # English ungrounded answers with an invented number
        self.assertEqual(counts.get("U2"), 2)   # unanswerable questions the ungrounded model answered
        self.assertNotIn("G1", counts)          # grounded refused both unanswerable questions
        md = a.catalogue_markdown(cases, answers())
        self.assertIn("| G1 | Unanswerable question answered instead of refused | 0 | 0 | 0 | 0 | 0 | 0 |", md)


if __name__ == "__main__":
    unittest.main()
