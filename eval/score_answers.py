"""Week 9 (T37/T32): turn the hand-scored sheets into the rubric results (docs/scoring-rubric.md).

Inputs (filled in by hand; blank cells mean "not scored yet")
  eval/scoring_sheet.xlsx  pilot, 30 held-out English items, tabs "rater 1" and "rater 2"   key: eval/scoring_key.csv
  eval/scoring_full.xlsx   the rest of the gold set in English, 170 items, tab "rater 1"     key: eval/scoring_full_key.csv
Outputs
  1. Agreement between the two raters on the pilot items: percentage agreement and Cohen's kappa per score.
  2. Rubric measures per condition (rater 1, all 200 items), overall and per half of the gold set:
     accuracy (correct / partly / incorrect / refused), hallucination rate, citation correctness,
     correct refusals, wrong refusals.
  3. Paired comparison on answerable topics scored in both conditions: exact McNemar test on "correct".
  Week 11 (T40): each rubric rate also gets a 95% Wilson interval (column *_ci95).
  Written to results/week9_scores.csv and results/week9_agreement.csv.

Run: .venv/bin/python eval/score_answers.py   (any time; it reports how many items are scored so far)
"""
import argparse
import pathlib

import pandas as pd
from scipy.stats import binomtest
from sklearn.metrics import cohen_kappa_score

ROOT = pathlib.Path(__file__).resolve().parents[1]
FIELDS = ["accuracy", "unsupported_claim", "citations", "refusal"]
ALLOWED = {"accuracy": {"correct", "partly correct", "incorrect", "refused"},
           "unsupported_claim": {"yes", "no"},
           "citations": {"all correct", "some wrong", "none / missing", "n/a"},
           "refusal": {"correct refusal", "answered anyway", "n/a"}}


def clean(df):
    df = df.copy()
    for f in FIELDS:
        df[f] = df[f].astype("string").str.strip().str.lower().replace({"": pd.NA, "na": "n/a", "none": "none / missing"})
        bad = df[f].notna() & ~df[f].isin(ALLOWED[f])
        if bad.any():
            raise SystemExit(f"{f}: unknown value(s) {sorted(df.loc[bad, f].unique())} in items "
                             f"{df.loc[bad, 'item'].tolist()}; allowed: {sorted(ALLOWED[f])}")
    return df


def load(sheet, key, tab, source):
    s = clean(pd.read_excel(sheet, sheet_name=tab))
    k = pd.read_csv(key)
    if "split" not in k:
        k["split"] = "heldout"  # the pilot sample was drawn from the held-out half
    return s.merge(k, on="item").assign(sheet=source)


def agreement(r1, r2):
    rows = []
    both = r1.merge(r2[["item"] + FIELDS], on="item", suffixes=("_1", "_2"))
    for f in FIELDS:
        d = both[both[f + "_1"].notna() & both[f + "_2"].notna()]
        if f == "citations":
            d = d[(d[f + "_1"] != "n/a") | (d[f + "_2"] != "n/a")]
        a, b = d[f + "_1"].astype(str), d[f + "_2"].astype(str)
        kappa = cohen_kappa_score(a, b) if len(d) > 1 and len(set(a) | set(b)) > 1 else None
        rows.append({"score": f, "items_both_rated": len(d), "agreement": round((a == b).mean(), 3) if len(d) else None,
                     "cohen_kappa": None if kappa is None else round(kappa, 3)})
    return pd.DataFrame(rows)


def share(s, value):
    s = s.dropna()
    return (round((s == value).mean(), 3), len(s)) if len(s) else (None, 0)


def wilson_ci(rate, n, z=1.96):
    """95% Wilson score interval as 'low-high' (week 11, T40); blank when nothing is scored."""
    if rate is None or not n:
        return None
    centre = (rate + z * z / (2 * n)) / (1 + z * z / n)
    half = z * ((rate * (1 - rate) / n + z * z / (4 * n * n)) ** 0.5) / (1 + z * z / n)
    return f"{max(0.0, centre - half):.3f}-{min(1.0, centre + half):.3f}"


def measures(d):
    gold = pd.read_csv(ROOT / "eval/gold_set.csv")[["qid", "answerable"]]
    d = d.merge(gold, on="qid")
    a, u = d[d.answerable], d[~d.answerable]
    answered = d[d.unsupported_claim.notna() & d.accuracy.fillna("").ne("refused")
                 & d.refusal.fillna("").ne("correct refusal")]
    out = {"items_scored": int(d[FIELDS].notna().any(axis=1).sum())}
    for v in ("correct", "partly correct", "incorrect", "refused"):
        out[f"accuracy_{v.replace(' ', '_')}"], out["n_answerable"] = share(a.accuracy, v)
    out["hallucination_rate"], out["n_answered"] = share(answered.unsupported_claim, "yes")
    cit = d[d.condition.eq("grounded") & d.citations.fillna("").ne("n/a")].citations
    out["citations_all_correct"], out["n_cited"] = share(cit, "all correct")
    out["correct_refusals"], out["n_unanswerable"] = share(u.refusal, "correct refusal")
    out["wrong_refusals"] = out["accuracy_refused"]
    for rate, n in (("accuracy_correct", "n_answerable"), ("hallucination_rate", "n_answered"),
                    ("citations_all_correct", "n_cited"), ("correct_refusals", "n_unanswerable")):
        out[f"{rate}_ci95"] = wilson_ci(out[rate], out[n])
    return out


def mcnemar(r1):
    """Paired exact McNemar test on 'correct' for answerable topics scored in both conditions."""
    gold = pd.read_csv(ROOT / "eval/gold_set.csv")
    answerable = set(gold[gold.answerable].qid)
    d = r1[r1.qid.isin(answerable) & r1.accuracy.notna()]
    wide = d.pivot_table(index="qid", columns="condition", values="accuracy", aggfunc="first").dropna()
    if not {"grounded", "ungrounded"} <= set(wide.columns) or wide.empty:
        return None
    g, u = wide.grounded.eq("correct"), wide.ungrounded.eq("correct")
    only_g, only_u = int((g & ~u).sum()), int((~g & u).sum())
    p = binomtest(only_g, only_g + only_u, 0.5).pvalue if only_g + only_u else 1.0
    return {"pairs": len(wide), "both_correct": int((g & u).sum()), "only_grounded_correct": only_g,
            "only_ungrounded_correct": only_u, "neither": int((~g & ~u).sum()), "mcnemar_exact_p": round(float(p), 4)}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--pilot", type=pathlib.Path, default=ROOT / "eval/scoring_sheet.xlsx")
    ap.add_argument("--pilot-key", type=pathlib.Path, default=ROOT / "eval/scoring_key.csv")
    ap.add_argument("--full", type=pathlib.Path, default=ROOT / "eval/scoring_full.xlsx")
    ap.add_argument("--full-key", type=pathlib.Path, default=ROOT / "eval/scoring_full_key.csv")
    ap.add_argument("--out", type=pathlib.Path, default=ROOT / "results")
    args = ap.parse_args(argv)

    p1 = load(args.pilot, args.pilot_key, "rater 1", "pilot")
    p2 = load(args.pilot, args.pilot_key, "rater 2", "pilot")
    full = load(args.full, args.full_key, "rater 1", "full") if args.full.exists() else p1.iloc[0:0]
    r1 = pd.concat([p1, full], ignore_index=True)

    n_scored = int(r1[FIELDS].notna().any(axis=1).sum())
    print(f"rater 1: {n_scored}/{len(r1)} items scored; rater 2 (pilot): "
          f"{int(p2[FIELDS].notna().any(axis=1).sum())}/{len(p2)}")

    agree = agreement(p1, p2)
    agree.to_csv(args.out / "week9_agreement.csv", index=False)
    print("\nagreement between raters (pilot items):")
    print(agree.to_string(index=False))

    rows = []
    for split in ("ALL", "calibration", "heldout"):
        for cond in ("grounded", "ungrounded"):
            d = r1[(r1.condition == cond) & ((r1.split == split) | (split == "ALL"))]
            rows.append({"split": split, "condition": cond, **measures(d)})
    scores = pd.DataFrame(rows)
    scores.to_csv(args.out / "week9_scores.csv", index=False)
    print("\nrubric measures (rater 1):")
    print(scores.to_string(index=False))

    test = mcnemar(r1)
    print("\npaired comparison of 'correct' (answerable topics scored in both conditions):")
    print(test or "not enough paired scores yet")


if __name__ == "__main__":
    main()
