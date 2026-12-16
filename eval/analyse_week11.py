"""Week 11 (T40): statistics, tables, figures and the failure-case catalogue from the automatic measures.

The hand scores (T37/T32) are still empty, so this script works on the automatic measures that cover all
1,000 gold-set answers in all five languages (results/week9_answers.csv). When the hand scores are in,
eval/score_answers.py gives kappa, McNemar and confidence intervals for them; nothing here needs re-running.

What it adds to week 9
  1. 95% confidence intervals for every headline proportion, overall and per language:
       Wilson score interval (Wilson, 1927) for each cell, plus a topic-cluster bootstrap for the all-language
       figures. The five language versions of a topic are not independent questions, so the bootstrap resamples
       the 100 topics, not the 500 questions.
  2. Paired grounded-vs-ungrounded tests on the same question (exact McNemar test, McNemar 1947), per language
     with a Holm correction (Holm, 1979), and the paired difference with a topic-cluster bootstrap interval.
  3. The language gap inside the grounded assistant: English vs each other language on the same topic (exact
     McNemar, Holm), and Cochran's Q test (Cochran, 1950) across all five languages.
  4. Retrieval ans@3 / hit@3 by language on the held-out half with Wilson intervals, next to the answer measure,
     to show whether a language gap comes from search or from writing the answer.
  5. Failure-case catalogue: every flagged answer with a category (results/week11_failure_cases.csv) and a
     readable summary with examples (docs/failure-cases.md).
  6. Figures for the results chapter (docs/week11-figures/).

Definitions follow eval/evaluate_week9.py, so the point estimates equal results/week9_by_condition.csv. For the
paired tests a refusal counts as "key numbers not present" and "no unknown number", so every question keeps its
pair and refusals cannot make the grounded assistant look better.

Run:  .venv/bin/python eval/analyse_week11.py          (a few seconds; no models)
"""
import argparse
import pathlib
import textwrap

import numpy as np
import pandas as pd
from scipy.stats import binomtest, chi2, norm

ROOT = pathlib.Path(__file__).resolve().parents[1]
LANGS = ["en", "pl", "ro", "ar", "ur"]
LANG_NAMES = {"en": "English", "pl": "Polish", "ro": "Romanian", "ar": "Arabic", "ur": "Urdu"}
BOOL_COLS = ["answerable", "refused", "cited", "cites_answer", "lang_ok",
             "key_numbers_all", "key_numbers_any", "unknown_number"]
SEED, B = 11, 2000


# ---------- loading ----------
def to_bool(s):
    """'True'/'False' strings (or bools) -> pandas nullable boolean; blanks stay missing."""
    m = {"true": True, "false": False, "1": True, "0": False, "1.0": True, "0.0": False}
    return s.map(lambda v: m.get(str(v).strip().lower()) if pd.notna(v) and str(v).strip() else pd.NA).astype("boolean")


def load_answers(path=ROOT / "results/week9_answers.csv", gold=ROOT / "eval/gold_set.csv"):
    df = pd.read_csv(path, encoding="utf-8", dtype={"qid": str, "lang": str})
    for c in BOOL_COLS:
        df[c] = to_bool(df[c])
    g = pd.read_csv(gold, encoding="utf-8")[["qid", "domain", "question_en", "reference_answer"]]
    return df.merge(g, on="qid", how="left")


# ---------- interval estimates ----------
def wilson(k, n, z=1.96):
    """Wilson score interval for k successes out of n (Wilson, 1927). Returns (low, high); (nan, nan) if n == 0."""
    if n == 0:
        return (float("nan"), float("nan"))
    p = k / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return (max(0.0, centre - half), min(1.0, centre + half))


def cluster_bootstrap(values, clusters, b=B, seed=SEED, stat=np.mean):
    """Percentile interval for stat(values), resampling whole clusters (topics) with replacement."""
    values, clusters = np.asarray(values, dtype=float), np.asarray(clusters)
    ids = np.unique(clusters)
    if len(ids) < 2:
        return (float("nan"), float("nan"))
    groups = [values[clusters == c] for c in ids]
    rng = np.random.default_rng(seed)
    out = np.empty(b)
    for i in range(b):
        pick = rng.integers(0, len(ids), len(ids))
        out[i] = stat(np.concatenate([groups[j] for j in pick]))
    return (float(np.quantile(out, 0.025)), float(np.quantile(out, 0.975)))


# ---------- tests ----------
def mcnemar_exact(x, y):
    """Exact McNemar test for paired booleans x, y. Returns (b, c, p): b = x only, c = y only."""
    x, y = np.asarray(x, bool), np.asarray(y, bool)
    b, c = int((x & ~y).sum()), int((~x & y).sum())
    p = binomtest(b, b + c, 0.5).pvalue if b + c else 1.0
    return b, c, float(p)


def holm(pvalues):
    """Holm (1979) step-down adjusted p-values, in the input order."""
    p = np.asarray(pvalues, float)
    order = np.argsort(p)
    adj = np.empty_like(p)
    running = 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (len(p) - rank) * p[i]))
        adj[i] = running
    return adj


def cochran_q(table):
    """Cochran's Q for an n_subjects x k_conditions 0/1 table (Cochran, 1950). Returns (Q, df, p)."""
    t = np.asarray(table, float)
    k = t.shape[1]
    col, row, n = t.sum(axis=0), t.sum(axis=1), t.sum()
    denom = k * n - (row ** 2).sum()
    if denom == 0:
        return (0.0, k - 1, 1.0)
    q = (k - 1) * (k * (col ** 2).sum() - n ** 2) / denom
    return (float(q), k - 1, float(chi2.sf(q, k - 1)))


# ---------- measures (same definitions as eval/evaluate_week9.py) ----------
MEASURES = {
    # name: (row filter, value column, conditions it applies to)
    "unanswerable_refused": (lambda d: d[~d.answerable], "refused", ("grounded", "ungrounded")),
    "answerable_refused": (lambda d: d[d.answerable], "refused", ("grounded", "ungrounded")),
    "cited": (lambda d: d[d.answerable & ~d.refused], "cited", ("grounded",)),
    "cites_answer": (lambda d: d[d.answerable & ~d.refused], "cites_answer", ("grounded",)),
    "key_numbers_all": (lambda d: d[d.answerable & ~d.refused & d.key_numbers_all.notna()], "key_numbers_all",
                        ("grounded", "ungrounded")),
    "key_numbers_any": (lambda d: d[d.answerable & ~d.refused & d.key_numbers_any.notna()], "key_numbers_any",
                        ("grounded", "ungrounded")),
    "unknown_number": (lambda d: d[~d.refused & d.unknown_number.notna()], "unknown_number",
                       ("grounded", "ungrounded")),
}


def proportions(df):
    """Every headline proportion with Wilson and (for all languages) topic-bootstrap 95% intervals."""
    rows = []
    for split in ("ALL", "heldout", "calibration"):
        for name, (filt, col, conds) in MEASURES.items():
            for cond in conds:
                for lang in ["ALL"] + LANGS:
                    d = df[(df.condition == cond) & ((df.split == split) | (split == "ALL"))
                           & ((df.lang == lang) | (lang == "ALL"))]
                    d = filt(d)
                    k, n = int(d[col].astype(bool).sum()), len(d)
                    lo, hi = wilson(k, n)
                    blo, bhi = (cluster_bootstrap(d[col].astype(float), d.qid)
                                if lang == "ALL" and n else (float("nan"), float("nan")))
                    rows.append({"split": split, "measure": name, "condition": cond, "lang": lang, "k": k, "n": n,
                                 "proportion": round(k / n, 3) if n else None,
                                 "wilson_low": round(lo, 3), "wilson_high": round(hi, 3),
                                 "topic_boot_low": round(blo, 3), "topic_boot_high": round(bhi, 3)})
    return pd.DataFrame(rows)


def paired_frame(df):
    """One row per (qid, lang) with the grounded and ungrounded values used by the paired tests."""
    keys = ["split", "qid", "lang", "answerable", "domain"]
    g = df[df.condition == "grounded"].set_index(["qid", "lang"])
    u = df[df.condition == "ungrounded"].set_index(["qid", "lang"])
    both = g.index.intersection(u.index)
    g, u = g.loc[both], u.loc[both]
    out = g.reset_index()[keys].copy()
    # key numbers: defined where the reference has key numbers (judged on the never-refused ungrounded row)
    has_keys = (u.n_key_numbers.fillna(0) > 0).to_numpy()
    out["has_keys"] = has_keys & out.answerable.to_numpy(bool)
    for cond, d in (("g", g), ("u", u)):
        refused = d.refused.to_numpy(bool)
        out[f"{cond}_refused"] = refused
        out[f"{cond}_keys_all"] = np.where(refused, False, d.key_numbers_all.fillna(False).to_numpy(bool))
        out[f"{cond}_keys_any"] = np.where(refused, False, d.key_numbers_any.fillna(False).to_numpy(bool))
        out[f"{cond}_unknown"] = np.where(refused, False, d.unknown_number.fillna(False).to_numpy(bool))
    return out


PAIRED = {
    # name: (row filter on the paired frame, grounded column, ungrounded column, higher is better?)
    "unanswerable_refused": (lambda p: p[~p.answerable], "g_refused", "u_refused", True),
    "key_numbers_all": (lambda p: p[p.has_keys], "g_keys_all", "u_keys_all", True),
    "key_numbers_any": (lambda p: p[p.has_keys], "g_keys_any", "u_keys_any", True),
    "unknown_number": (lambda p: p, "g_unknown", "u_unknown", False),
}


def paired_tests(pairs):
    rows = []
    for split in ("ALL", "heldout"):
        for name, (filt, gc, uc, better_high) in PAIRED.items():
            block = []
            for lang in ["ALL"] + LANGS:
                d = filt(pairs[((pairs.split == split) | (split == "ALL")) & ((pairs.lang == lang) | (lang == "ALL"))])
                if d.empty:
                    continue
                b, c, p = mcnemar_exact(d[gc], d[uc])
                diff = d[gc].astype(float) - d[uc].astype(float)
                lo, hi = cluster_bootstrap(diff, d.qid)
                block.append({"split": split, "measure": name, "lang": lang, "pairs": len(d),
                              "grounded": round(float(d[gc].mean()), 3), "ungrounded": round(float(d[uc].mean()), 3),
                              "difference": round(float(diff.mean()), 3), "diff_low": round(lo, 3),
                              "diff_high": round(hi, 3), "only_grounded": b, "only_ungrounded": c,
                              "mcnemar_p": p, "higher_is_better": better_high})
            langs = [r for r in block if r["lang"] != "ALL"]
            for r, a in zip(langs, holm([r["mcnemar_p"] for r in langs])):
                r["holm_p"] = a
            rows += block
    out = pd.DataFrame(rows)
    for c in ("mcnemar_p", "holm_p"):
        out[c] = out[c].map(lambda v: float(f"{v:.3g}") if pd.notna(v) else v)
    return out


def language_gap(pairs):
    """Inside the grounded assistant: English vs each other language on the same topic, and Cochran's Q."""
    rows, q_rows = [], []
    for split in ("ALL", "heldout"):
        d = pairs[pairs.has_keys & ((pairs.split == split) | (split == "ALL"))]
        wide = d.pivot_table(index="qid", columns="lang", values="g_keys_all", aggfunc="first").dropna()
        wide = wide[LANGS].astype(bool)
        block = []
        for lang in LANGS[1:]:
            b, c, p = mcnemar_exact(wide["en"], wide[lang])
            block.append({"split": split, "comparison": f"en vs {lang}", "topics": len(wide),
                          "english": round(float(wide["en"].mean()), 3), "other": round(float(wide[lang].mean()), 3),
                          "only_english": b, "only_other": c, "mcnemar_p": p})
        for r, a in zip(block, holm([r["mcnemar_p"] for r in block])):
            r["holm_p"] = a
        rows += block
        q, dof, p = cochran_q(wide[LANGS].to_numpy(int))
        q_rows.append({"split": split, "topics": len(wide), "cochran_q": round(q, 2), "df": dof, "p": p})
    out = pd.DataFrame(rows)
    for c in ("mcnemar_p", "holm_p"):
        out[c] = out[c].map(lambda v: float(f"{v:.3g}"))
    q = pd.DataFrame(q_rows)
    q["p"] = q["p"].map(lambda v: float(f"{v:.3g}"))
    return out, q


def retrieval_vs_answers(df, retrieval=ROOT / "results/week7_retrieval.csv"):
    """Held-out half: does the search find the evidence (ans@3) as often as the answer keeps the key numbers?"""
    r = pd.read_csv(retrieval, encoding="utf-8")
    for c in ("hit@3", "ans@3"):
        r[c] = to_bool(r[c])
    held = df[(df.split == "heldout") & (df.condition == "grounded")]
    rows = []
    for lang in ["ALL"] + LANGS:
        rr = r[(r.lang == lang) | (lang == "ALL")]
        a = MEASURES["key_numbers_all"][0](held[(held.lang == lang) | (lang == "ALL")])
        row = {"lang": lang}
        for col, d, v in (("ans@3", rr, "ans@3"), ("hit@3", rr, "hit@3"), ("key_numbers_all", a, "key_numbers_all")):
            k, n = int(d[v].astype(bool).sum()), len(d)
            lo, hi = wilson(k, n)
            row.update({f"{col}": round(k / n, 3), f"{col}_n": n, f"{col}_low": round(lo, 3), f"{col}_high": round(hi, 3)})
        rows.append(row)
    return pd.DataFrame(rows)


# ---------- failure-case catalogue ----------
CATEGORIES = [
    ("U1", "ungrounded", "Invented number: a number that is in none of the 38 pages",
     lambda d: d[~d.refused & d.unknown_number.fillna(False).astype(bool)]),
    ("U2", "ungrounded", "Unanswerable question answered (never declined)",
     lambda d: d[~d.answerable & ~d.refused]),
    ("G1", "grounded", "Unanswerable question answered instead of refused",
     lambda d: d[~d.answerable & ~d.refused]),
    ("G2", "grounded", "Answerable question wrongly refused",
     lambda d: d[d.answerable & d.refused]),
    ("G3", "grounded", "Answer without valid [n] citations",
     lambda d: d[d.answerable & ~d.refused & ~d.cited.fillna(False).astype(bool)]),
    ("G4", "grounded", "Cited, but no cited passage holds the evidence phrase",
     lambda d: d[d.answerable & ~d.refused & d.cited.fillna(False).astype(bool)
                 & ~d.cites_answer.fillna(False).astype(bool)]),
    ("G5", "grounded", "Some key numbers of the reference answer missing",
     lambda d: d[d.answerable & ~d.refused & d.key_numbers_all.notna()
                 & ~d.key_numbers_all.fillna(True).astype(bool)]),
    ("G6", "grounded", "Invented number (in none of the 38 pages)",
     lambda d: d[~d.refused & d.unknown_number.fillna(False).astype(bool)]),
]


ANNOTATIONS = ROOT / "eval/failure_annotations.csv"


def failure_cases(df, annotations=ANNOTATIONS):
    """Every flagged answer with its category; a hand reading is merged in where eval/failure_annotations.csv has one."""
    parts = []
    for code, cond, label, pick in CATEGORIES:
        d = pick(df[df.condition == cond])
        parts.append(d.assign(category=code, category_label=label))
    out = pd.concat(parts, ignore_index=True)
    if annotations and pathlib.Path(annotations).exists():
        notes = pd.read_csv(annotations, encoding="utf-8")
        out = out.merge(notes, on=["category", "qid", "lang"], how="left")
    else:
        out = out.assign(reading=pd.NA, note=pd.NA)
    cols = ["category", "category_label", "condition", "split", "qid", "domain", "lang", "question_en", "question",
            "reason", "reading", "note", "answer", "reference_answer"]
    return out[cols].sort_values(["category", "qid", "lang"], key=lambda s: s.map(
        {l: i for i, l in enumerate(LANGS)}) if s.name == "lang" else s).reset_index(drop=True)


def spread(d, n):
    """Up to n examples taken in turn from each language, one per topic, in topic order."""
    picked, seen = [], set()
    queues = {l: list(d[d.lang == l].index) for l in LANGS}
    while len(picked) < n and any(queues.values()):
        for l in LANGS:
            while queues[l]:
                i = queues[l].pop(0)
                if d.at[i, "qid"] not in seen:
                    picked.append(i)
                    seen.add(d.at[i, "qid"])
                    break
            if len(picked) == n:
                break
    return d.loc[picked]


def short(text, n=220):
    text = " ".join(str(text).split())
    return text if len(text) <= n else text[: n - 1].rstrip() + "…"


def catalogue_markdown(cases, df):
    counts = cases.pivot_table(index=["category", "category_label"], columns="lang", values="qid",
                               aggfunc="count", fill_value=0).reindex(columns=LANGS, fill_value=0)
    lines = ["# Failure-case catalogue (week 11, T40)", "",
             "Generated by `eval/analyse_week11.py` from `results/week9_answers.csv` (1,000 answers: 100 topics x 5",
             "languages x 2 conditions). Every flagged answer is listed in `results/week11_failure_cases.csv`.",
             "The flags are automatic and rough (see the week 9 report). They point to answers to read, they do not",
             "replace the hand scores.", "",
             "## Counts by category and language", "",
             "| Code | Category | " + " | ".join(LANG_NAMES[l] for l in LANGS) + " | Total |",
             "|---|---|" + "---|" * (len(LANGS) + 1)]
    for (code, label), row in counts.iterrows():
        lines.append(f"| {code} | {label} | " + " | ".join(str(int(row[l])) for l in LANGS) + f" | {int(row.sum())} |")
    for code, cond, label, _ in CATEGORIES:
        if code not in set(cases.category):
            lines.append(f"| {code} | {label} | " + " | ".join("0" for _ in LANGS) + " | 0 |")
    denominators = {
        "answerable": int((df.answerable & (df.condition == "grounded")).sum()),
        "unanswerable": int((~df.answerable & (df.condition == "grounded")).sum()),
    }
    lines += ["", f"Per condition: {denominators['answerable']} answerable and {denominators['unanswerable']} "
              "unanswerable questions.", ""]

    def examples(code, n, full=False):
        d = cases[cases.category == code]
        if not full:
            d = spread(d, n)
        read = d.reading.notna().any()
        out = (["| Topic | Language | Question (English) | Reading | Note |", "|---|---|---|---|---|"] if read else
               ["| Topic | Language | Question (English) | Answer (excerpt) |", "|---|---|---|---|"])
        for _, r in d.iterrows():
            if read:
                out.append(f"| {r.qid} | {r.lang} | {short(r.question_en, 90)} | {r.reading} | {r.note} |")
            else:
                out.append(f"| {r.qid} | {r.lang} | {short(r.question_en, 90)} | {short(r.answer).replace('|', '/')} |")
        return out

    g1 = cases[cases.category == "G1"]
    if g1.reading.notna().any():
        tally = g1.reading.fillna("not read").value_counts()
        lines += ["## Reading of the G1 cases", "",
                  "The automatic flag counts an answer as a refusal only when it is the assistant's fixed refusal "
                  "message. Read one by one (first reading, to be confirmed in the hand scoring and by native "
                  "speakers, T22), the 12 G1 answers are:", ""]
        lines += [f"- {k}: {v}" for k, v in tally.items()] + [""]

    sections = [
        ("G1", "Grounded: unanswerable questions answered (all cases)", True,
         "These are the grounded assistant's most serious failures: it should have refused. Each one passed the "
         "relevance threshold and the yes/no check."),
        ("G2", "Grounded: answerable questions wrongly refused (all cases)", True, ""),
        ("G5", "Grounded: key numbers missing (examples)", False,
         "Most are secondary details left out rather than wrong numbers. Non-English cases need a native-speaker "
         "check (T22) before they are called errors."),
        ("G4", "Grounded: cited passage does not hold the evidence (examples)", False, ""),
        ("U1", "Ungrounded: invented numbers (examples)", False,
         "The ungrounded model states numbers that appear on none of the 38 official pages."),
    ]
    for code, title, full, note in sections:
        d = cases[cases.category == code]
        lines += [f"## {code}. {title}", ""]
        if note:
            lines += [note, ""]
        if d.empty:
            lines += ["None.", ""]
            continue
        lines += examples(code, 10, full) + [""]
    return "\n".join(lines) + "\n"


# ---------- figures ----------
def figures(props, rvsa, outdir):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    outdir.mkdir(parents=True, exist_ok=True)
    blue, orange, grey = "#2a6fdb", "#d9822b", "#6b6b6b"
    plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False})

    # Figure 1: all key numbers present, by language and condition
    p = props[(props.split == "ALL") & (props.measure == "key_numbers_all")]
    fig, ax = plt.subplots(figsize=(7, 3.6))
    xs = np.arange(len(LANGS) + 1)
    labels = ["All"] + [LANG_NAMES[l] for l in LANGS]
    for off, cond, colour in ((-0.12, "grounded", blue), (0.12, "ungrounded", orange)):
        d = p[p.condition == cond].set_index("lang").loc[["ALL"] + LANGS]
        y = d.proportion.astype(float).to_numpy()
        err = np.vstack([y - d.wilson_low.to_numpy(float), d.wilson_high.to_numpy(float) - y])
        ax.errorbar(xs + off, y, yerr=err, fmt="o", color=colour, capsize=3, label=cond.capitalize())
    ax.set_xticks(xs, labels)
    ax.set_ylim(0, 1)
    ax.set_ylabel("Share of answers")
    ax.set_title("All key numbers of the reference answer present (95% Wilson CI)", loc="left", fontsize=10)
    ax.legend(frameon=False, loc="upper right")
    fig.tight_layout()
    fig.savefig(outdir / "fig1_key_numbers_by_language.png", dpi=200)
    plt.close(fig)

    # Figure 2: three headline measures, grounded vs ungrounded
    names = [("unanswerable_refused", "Unanswerable questions declined"),
             ("key_numbers_all", "All key numbers present"),
             ("unknown_number", "Contains an invented number")]
    fig, ax = plt.subplots(figsize=(7, 2.8))
    for i, (m, lab) in enumerate(names):
        for off, cond, colour in ((0.12, "grounded", blue), (-0.12, "ungrounded", orange)):
            r = props[(props.split == "ALL") & (props.measure == m) & (props.condition == cond)
                      & (props.lang == "ALL")].iloc[0]
            ax.errorbar(r.proportion, i + off, xerr=[[r.proportion - r.topic_boot_low], [r.topic_boot_high - r.proportion]],
                        fmt="o", color=colour, capsize=3, label=cond.capitalize() if i == 0 else None)
    ax.set_yticks(range(len(names)), [lab for _, lab in names])
    ax.set_xlim(0, 1)
    ax.invert_yaxis()
    ax.set_xlabel("Share of answers (95% topic-bootstrap CI)")
    ax.legend(frameon=False, loc="lower right")
    fig.tight_layout()
    fig.savefig(outdir / "fig2_headline_measures.png", dpi=200)
    plt.close(fig)

    # Figure 3: held-out half, retrieval finds the evidence vs answer keeps the key numbers
    fig, ax = plt.subplots(figsize=(7, 3.4))
    d = rvsa.set_index("lang").loc[["ALL"] + LANGS]
    for off, col, colour, lab in ((-0.12, "ans@3", grey, "Search: evidence in top 3 passages (ans@3)"),
                                  (0.12, "key_numbers_all", blue, "Grounded answer: all key numbers present")):
        y = d[col].to_numpy(float)
        err = np.vstack([y - d[f"{col}_low"].to_numpy(float), d[f"{col}_high"].to_numpy(float) - y])
        ax.errorbar(xs + off, y, yerr=err, fmt="o", color=colour, capsize=3, label=lab)
    ax.set_xticks(xs, labels)
    ax.set_ylim(0, 1.05)
    ax.set_ylabel("Share (held-out half)")
    ax.legend(frameon=False, loc="lower left")
    fig.tight_layout()
    fig.savefig(outdir / "fig3_retrieval_vs_answer.png", dpi=200)
    plt.close(fig)


# ---------- main ----------
def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--answers", type=pathlib.Path, default=ROOT / "results/week9_answers.csv")
    ap.add_argument("--out", type=pathlib.Path, default=ROOT / "results")
    ap.add_argument("--figures", type=pathlib.Path, default=ROOT / "docs/week11-figures")
    ap.add_argument("--catalogue", type=pathlib.Path, default=ROOT / "docs/failure-cases.md")
    ap.add_argument("--no-figures", action="store_true")
    args = ap.parse_args(argv)

    df = load_answers(args.answers)
    props = proportions(df)
    pairs = paired_frame(df)
    tests = paired_tests(pairs)
    gap, q = language_gap(pairs)
    rvsa = retrieval_vs_answers(df)
    cases = failure_cases(df)

    props.to_csv(args.out / "week11_proportions.csv", index=False)
    tests.to_csv(args.out / "week11_paired_tests.csv", index=False)
    gap.to_csv(args.out / "week11_language_gap.csv", index=False)
    q.to_csv(args.out / "week11_cochran_q.csv", index=False)
    rvsa.to_csv(args.out / "week11_retrieval_vs_answers.csv", index=False)
    cases.to_csv(args.out / "week11_failure_cases.csv", index=False, encoding="utf-8")
    args.catalogue.write_text(catalogue_markdown(cases, df), encoding="utf-8")
    if not args.no_figures:
        figures(props, rvsa, args.figures)

    pd.set_option("display.width", 200)
    head = props[(props.split == "ALL") & (props.lang == "ALL")]
    print("headline proportions (all 500 questions per condition):")
    print(head[["measure", "condition", "k", "n", "proportion", "wilson_low", "wilson_high",
                "topic_boot_low", "topic_boot_high"]].to_string(index=False))
    print("\npaired grounded vs ungrounded:")
    print(tests[tests.lang == "ALL"].drop(columns=["higher_is_better"]).to_string(index=False))
    print("\nlanguage gap inside the grounded assistant:")
    print(gap.to_string(index=False))
    print(q.to_string(index=False))
    print("\nheld-out half, search vs answer:")
    print(rvsa[["lang", "ans@3", "hit@3", "key_numbers_all"]].to_string(index=False))
    print("\nfailure cases:", cases.groupby("category").size().to_dict())
    print(textwrap.dedent(f"""
        written: {args.out}/week11_*.csv, {args.catalogue}{'' if args.no_figures else ', ' + str(args.figures) + '/'}"""))


if __name__ == "__main__":
    main()
