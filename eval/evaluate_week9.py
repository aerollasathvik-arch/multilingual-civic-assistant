"""Week 9 (T37): grounded vs ungrounded on the full gold set (100 topics x 5 languages), plus the hand-scoring sheet.

What already exists and is reused unchanged
  * held-out half (60 topics, 300 questions): both conditions from week 7 (results/week7_answers.csv);
  * calibration half (40 topics, 200 questions), grounded: the week 6 direct-mode run
    (results/week6_answers.csv) with the yes/no check applied exactly as in eval/evaluate_week6.py. Decoding is
    greedy and the assistant is unchanged since week 6, so these are the answers it gives today.
What this script adds
  1. The ungrounded baseline on the 200 calibration questions (the only missing cell), cached row by row in
     results/week9_ungrounded_calibration.csv so the run can be resumed.
  2. One table of all 1,000 answers (results/week9_answers.csv) with the week 7 automatic measures and two
     language-independent number checks (automatic stand-ins, NOT a replacement for hand scoring):
       key_numbers_all  : every number in the reference answer (not already in the question) is in the answer
       unknown_number   : the answer contains a number that appears nowhere in the 38 corpus pages
     Numbers are compared after normalising Arabic-Indic digits and thousands/decimal separators, so the
     checks work for all five languages. Numbers written as words ("five weeks") are missed, so both are rough.
  3. Summary by half, condition and language (results/week9_by_condition.csv).
  4. Blinded hand-scoring sheet for the whole gold set in English (eval/scoring_full.xlsx, key in
     eval/scoring_full_key.csv): 100 topics x 2 conditions = 200 items, minus the 30 already in the pilot sheet
     (eval/scoring_sheet.xlsx), which are scored there. eval/score_answers.py combines both.

Run:  .venv/bin/python eval/evaluate_week9.py              (about 30 min on an Apple-silicon laptop)
      .venv/bin/python eval/evaluate_week9.py --no-generate  (tables and sheet from cached answers only)
"""
import argparse
import json
import pathlib
import random
import re
import sys
import time

import pandas as pd
from openpyxl import load_workbook
from openpyxl.styles import Alignment, Font
from openpyxl.worksheet.datavalidation import DataValidation

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "eval"))

from evaluate_week7 import answer_text, text_measures  # noqa: E402  (same definitions as week 7)
from assistant import REFUSAL, HEALTH_NOTE  # noqa: E402
from generate import CITATION  # noqa: E402
from language import detect  # noqa: E402

UNGROUNDED = ROOT / "results/week9_ungrounded_calibration.csv"
ANSWERS = ROOT / "results/week9_answers.csv"
SUMMARY = ROOT / "results/week9_by_condition.csv"
SHEET = ROOT / "eval/scoring_full.xlsx"
KEY = ROOT / "eval/scoring_full_key.csv"
LANGS = ["en", "pl", "ro", "ar", "ur"]

# Arabic-Indic (Arabic) and extended Arabic-Indic (Urdu) digits -> ASCII
DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")
THOUSAND = re.compile(r"(\d+(?:\.\d+)?)\s*(?:tys\.?|tysięcy|tysiące|tysiąc|mii|mie|ألف|آلاف|ہزار|هزار|thousand)(?!\w)")


# ---------- number checks ----------
def numbers(text):
    """Set of numbers in a text, normalised across languages: '£16,000', '16 000', '16.000' and '١٦٬٠٠٠' -> '16000';
    '303,94' and '303.94' -> '303.94'. Citation markers [n] are ignored."""
    t = CITATION.sub(" ", str(text)).translate(DIGITS).replace("٬", ",").replace("٫", ".")
    t = re.sub(r"\b(\d{1,2})[./](\d{1,2})[./](\d{2,4})\b", r"\1 \2 \3", t)  # dates such as 16.04.2026, 16/04/2026
    t = re.sub(r"(?<=\d)[,.\s  ](?=\d{3}(?!\d))", "", t)  # thousands separators
    t = re.sub(r"(?<=\d),(?=\d)", ".", t)                             # decimal comma
    # "16 tys." / "16 mii" / "16 ألف" / "16 ہزار" / "16 thousand" -> 16000 (found in Polish answers in week 9)
    t = THOUSAND.sub(lambda m: f"{float(m.group(1)) * 1000:g}", t)
    return {n.rstrip("0").rstrip(".") if "." in n else str(int(n)) for n in re.findall(r"\d+(?:\.\d+)?", t)}


def without_note(answer, lang):
    """Drop the fixed 111/999 note so its numbers do not count as the model's."""
    note = HEALTH_NOTE.get(lang, "")
    return answer.removesuffix("\n\n" + note) if note else answer


def corpus_numbers():
    nums = set()
    for line in open(ROOT / "data/processed/pages.jsonl", encoding="utf-8"):
        page = json.loads(line)
        nums |= numbers(page["title"] + " " + " ".join(s["heading"] + " " + s["text"] for s in page["sections"]))
    return nums


def add_number_checks(df, gold):
    corpus = corpus_numbers()
    ref = gold.set_index("qid")
    key_all, key_any, n_key, unknown = [], [], [], []
    for r in df.itertuples():
        nums = numbers(without_note(r.answer, r.lang)) if not r.refused else set()
        if r.answerable and not r.refused:
            key = numbers(ref.at[r.qid, "reference_answer"]) - numbers(ref.at[r.qid, "question_en"]) - numbers(r.question)
            n_key.append(len(key))
            key_all.append(key <= nums if key else None)
            key_any.append(bool(key & nums) if key else None)
        else:
            n_key.append(None), key_all.append(None), key_any.append(None)
        unknown.append(bool(nums - corpus) if not r.refused else None)
    return df.assign(n_key_numbers=n_key, key_numbers_all=key_all, key_numbers_any=key_any, unknown_number=unknown)


# ---------- answers ----------
def calibration_questions():
    a = pd.read_csv(ROOT / "eval/queries.csv")
    a["answerable"] = True
    u = pd.read_csv(ROOT / "eval/unanswerable.csv")
    u["answerable"] = False
    return pd.concat([a, u], ignore_index=True)


def grounded_calibration():
    """Week 6 direct-mode answers with the yes/no check applied (as eval/evaluate_week6.apply_check)."""
    d = pd.read_csv(ROOT / "results/week6_answers.csv")
    d = d[d["mode"] == "direct"].copy()
    blocked = (~d.refused) & (d.check_yes == False)  # noqa: E712  (NaN = below threshold, not checked)
    d.loc[blocked, ["refused", "cited", "cites_answer", "lang_ok"]] = [True, False, False, False]
    d.loc[blocked, "reason"] = "check: not in sources"
    d.loc[blocked, "answer"] = [REFUSAL[lang] for lang in d.loc[blocked, "lang"]]
    d["condition"] = "grounded"
    measures = [text_measures(answer_text(a), lang) if not refused else {}
                for a, lang, refused in zip(d.answer, d.lang, d.refused)]
    return pd.concat([d.reset_index(drop=True), pd.DataFrame(measures)], axis=1)


def run_ungrounded(qs, gen=None):
    """gen: an already loaded Generator (avoids a second copy of the model on a small GPU)."""
    done = pd.read_csv(UNGROUNDED) if UNGROUNDED.exists() else pd.DataFrame()
    have = set(zip(done.qid, done.lang)) if len(done) else set()
    jobs = [r for r in qs.itertuples() if (r.qid, r.lang) not in have]
    if not jobs:
        return done
    if gen is None:
        from generate import Generator
        gen = Generator()
    rows = done.to_dict("records") if len(done) else []
    print(len(jobs), "ungrounded answers to generate", flush=True)
    for n, r in enumerate(jobs, 1):
        t0 = time.time()
        answer = gen.answer_ungrounded(r.question, r.lang)
        text = answer_text(answer)
        rows.append({"qid": r.qid, "lang": r.lang, "condition": "ungrounded", "answerable": r.answerable,
                     "question": r.question, "refused": False, "reason": None, "cited": False,
                     "cites_answer": False, "lang_ok": detect(text) == r.lang, **text_measures(text, r.lang),
                     "answer": answer, "seconds": round(time.time() - t0, 1)})
        if n % 10 == 0 or n == len(jobs):
            pd.DataFrame(rows).to_csv(UNGROUNDED, index=False)
            print(f"{n}/{len(jobs)}", flush=True)
    return pd.DataFrame(rows)


COLUMNS = ["split", "qid", "lang", "condition", "answerable", "question", "refused", "reason", "cited",
           "cites_answer", "lang_ok", "words", "words_per_sentence", "flesch_reading_ease", "fk_grade",
           "answer", "seconds"]


def all_answers(ungrounded):
    cal = pd.concat([grounded_calibration(), ungrounded], ignore_index=True).assign(split="calibration")
    held = pd.read_csv(ROOT / "results/week7_answers.csv").assign(split="heldout")
    df = pd.concat([cal[COLUMNS], held[COLUMNS]], ignore_index=True)
    for col in ("refused", "cited", "cites_answer", "lang_ok", "answerable"):
        df[col] = df[col].fillna(False).astype(bool)
    return df


# ---------- summary ----------
def mean(s):
    s = s.dropna()
    return round(float(s.astype(float).mean()), 3) if len(s) else None


def summarise(df):
    out = []
    for split in ("calibration", "heldout", "ALL"):
        for cond in ("grounded", "ungrounded"):
            for lang in ["ALL"] + LANGS:
                d = df[(df.condition == cond) & ((df.split == split) | (split == "ALL"))
                       & ((df.lang == lang) | (lang == "ALL"))]
                a, u = d[d.answerable], d[~d.answerable]
                given = a[~a.refused]
                answered = d[~d.refused]
                out.append({
                    "split": split, "condition": cond, "lang": lang,
                    "n_answerable": len(a), "answerable_refused": mean(a.refused),
                    "n_unanswerable": len(u), "unanswerable_refused": mean(u.refused),
                    "cited": mean(given.cited) if cond == "grounded" else None,
                    "cites_answer": mean(given.cites_answer) if cond == "grounded" else None,
                    "lang_ok": mean(given.lang_ok),
                    "n_with_key_numbers": int(given.key_numbers_all.notna().sum()),
                    "key_numbers_all": mean(given.key_numbers_all), "key_numbers_any": mean(given.key_numbers_any),
                    "unknown_number": mean(answered.unknown_number),
                    "words": mean(given.words), "words_per_sentence": mean(given.words_per_sentence),
                    "flesch_reading_ease": mean(given.flesch_reading_ease) if lang in ("en", "ALL") else None,
                    "fk_grade": mean(given.fk_grade) if lang in ("en", "ALL") else None,
                })
    by = pd.DataFrame(out)
    by.to_csv(SUMMARY, index=False)
    return by


# ---------- hand-scoring sheet ----------
CHOICES = {"accuracy": "correct,partly correct,incorrect,refused",
           "unsupported_claim": "yes,no",
           "citations": "all correct,some wrong,none / missing,n/a",
           "refusal": "correct refusal,answered anyway,n/a"}
INSTRUCTIONS = [
    "Score every item with docs/scoring-rubric.md. Use the drop-down lists in columns F-I.",
    "Score against the official page as it was crawled on 28 Oct 2026 (the reference answer is written from it).",
    "Six pages have changed since (results/week9_drift_diff.txt); if the live page disagrees, follow the reference answer.",
    "The 30 items already in eval/scoring_sheet.xlsx (pilot, both raters) are not repeated here.",
    "Do not open eval/scoring_full_key.csv until every item is scored: it says which answers are grounded.",
    "When done, run: .venv/bin/python eval/score_answers.py",
]


def scoring_sheet(df, gold):
    pilot = set(pd.read_csv(ROOT / "eval/scoring_key.csv").pipe(lambda k: zip(k.qid, k.condition)))
    en = df[(df.lang == "en") & ~pd.Series(list(zip(df.qid, df.condition)), index=df.index).isin(pilot)]
    items = list(en.itertuples())
    random.Random(9).shuffle(items)
    ref = gold.set_index("qid")
    sheet, key = [], []
    for n, r in enumerate(items, 1):
        g = ref.loc[r.qid]
        sheet.append({"item": n, "question": r.question,
                      "reference_answer": g.reference_answer if g.answerable
                      else "(not covered by the 38 pages: should be refused)",
                      "source_page": g.gold_url if g.answerable else "", "answer_to_score": r.answer,
                      "accuracy": "", "unsupported_claim": "", "citations": "", "refusal": "", "notes": ""})
        key.append({"item": n, "qid": r.qid, "split": r.split, "condition": r.condition})
    if SHEET.exists():  # never overwrite scores someone has started to enter
        done = pd.read_excel(SHEET, sheet_name="rater 1")
        if done[list(CHOICES)].notna().any().any():
            print(f"{SHEET.relative_to(ROOT)} already has scores: not rewritten")
            return
    with pd.ExcelWriter(SHEET) as xw:
        pd.DataFrame({"How to score": INSTRUCTIONS}).to_excel(xw, sheet_name="instructions", index=False)
        pd.DataFrame(sheet).to_excel(xw, sheet_name="rater 1", index=False)
    pd.DataFrame(key).to_csv(KEY, index=False)
    wb = load_workbook(SHEET)
    ws = wb["rater 1"]
    for col, width in zip("ABCDEFGHIJ", (6, 40, 45, 30, 70, 16, 12, 16, 18, 30)):
        ws.column_dimensions[col].width = width
    for row in ws.iter_rows(min_row=2):
        for cell in row:
            cell.alignment = Alignment(wrap_text=True, vertical="top")
    for cell in ws[1]:
        cell.font = Font(bold=True)
    ws.freeze_panes = "B2"
    for col, field in zip("FGHI", CHOICES):
        dv = DataValidation(type="list", formula1=f'"{CHOICES[field]}"', allow_blank=True)
        ws.add_data_validation(dv)
        dv.add(f"{col}2:{col}{len(sheet) + 1}")
    wb["instructions"].column_dimensions["A"].width = 120
    wb.save(SHEET)
    print(f"scoring sheet: {len(sheet)} items -> {SHEET.relative_to(ROOT)}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-generate", action="store_true", help="use cached ungrounded answers only")
    args = ap.parse_args()
    qs = calibration_questions()
    if args.no_generate:
        ungrounded = pd.read_csv(UNGROUNDED)
    else:
        ungrounded = run_ungrounded(qs)
    if len(ungrounded) < len(qs):
        sys.exit(f"only {len(ungrounded)}/{len(qs)} ungrounded calibration answers; run without --no-generate")
    gold = pd.read_csv(ROOT / "eval/gold_set.csv")
    df = add_number_checks(all_answers(ungrounded), gold)
    df.to_csv(ANSWERS, index=False)
    by = summarise(df)
    print(f"{len(df)} answers: " + ", ".join(f"{k} {v}" for k, v in df.groupby(["split", "condition"]).size().items()))
    cols = ["split", "condition", "answerable_refused", "unanswerable_refused", "cited", "cites_answer", "lang_ok",
            "n_with_key_numbers", "key_numbers_all", "unknown_number", "words", "flesch_reading_ease"]
    print(by[by.lang == "ALL"][cols].to_string(index=False))
    print("\nkey numbers all present, by language (ALL topics):")
    print(by[(by.split == "ALL") & (by.lang != "ALL")].pivot(index="condition", columns="lang",
                                                              values="key_numbers_all").to_string())
    scoring_sheet(df, gold)


if __name__ == "__main__":
    main()
