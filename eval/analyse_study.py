"""Week 9 (T38): user-study record sheet and analysis. Descriptive only: the study is small.

Nothing here contacts anyone. Sessions may start only after ethics approval (T33); see docs/user-study/.

  --check      every comprehension answer key is still supported word for word by its official page, both in the
               week 3 corpus (what the assistant uses) and in the latest re-crawl (what a participant would see
               if they open the link). Run before the first session.
  --template   write the empty record workbook eval/study_record.xlsx (never overwrites one that exists).
  (default)    analyse eval/study_record.xlsx -> results/week9_study_*.csv

Record workbook (no names: participant codes only; questions typed by participants are not recorded)
  participants : participant, language, interface_language, device, session_date, notes
  tasks        : participant, task, seconds, completed, questions_asked, opened_official_link, confidence (1-5),
                 a_score, b_score (correct / incorrect / don't know), notes
  questionnaire: participant, sus1..sus10 (1-5), trust1..trust5 (1-5), open_confusing, open_trust
Measures
  comprehension accuracy (items scored correct), task completion, time on task, confidence, official link opened,
  "confident but wrong" (confidence 4-5 and an item incorrect), System Usability Scale score (Brooke 1996),
  trust items; overall, by language and by task. T7 (out of scope) shows whether the refusal was understood.
"""
import argparse
import json
import pathlib
import sys

import pandas as pd
from openpyxl import load_workbook
from openpyxl.styles import Font
from openpyxl.worksheet.datavalidation import DataValidation

ROOT = pathlib.Path(__file__).resolve().parents[1]
TASKS = ROOT / "eval/study_tasks.csv"
RECORD = ROOT / "eval/study_record.xlsx"
RECRAWLS = ROOT / "data/recrawl"
LANGS = ["en", "pl", "ro", "ar", "ur"]
N_PARTICIPANTS = 15  # rows prepared in the template; unused rows stay blank and are ignored
SCORES = {"correct", "incorrect", "don't know"}


def norm(s):
    return " ".join(str(s).replace("’", "'").lower().split())


def page_texts(path):
    return {r["url"]: norm(" ".join(s["text"] for s in r["sections"])) for r in map(json.loads, open(path, encoding="utf-8"))}


def check():
    tasks = pd.read_csv(TASKS)
    sources = {"week 3 corpus": ROOT / "data/processed/pages.jsonl"}
    crawls = sorted(RECRAWLS.glob("*/pages.jsonl"))
    if crawls:
        sources[f"re-crawl {crawls[-1].parent.name}"] = crawls[-1]
    ok = True
    for name, path in sources.items():
        pages = page_texts(path)
        rows = tasks[tasks.evidence.notna()]
        missing = [(r.task, r.item) for r in rows.itertuples() if norm(r.evidence) not in pages.get(r.url, "")]
        print(f"{name}: {len(rows) - len(missing)}/{len(rows)} answer keys found on their page"
              + (f"; MISSING {missing}" if missing else ""))
        ok &= not missing
    return ok


def template():
    if RECORD.exists():
        sys.exit(f"{RECORD.relative_to(ROOT)} exists: not overwritten")
    tasks = sorted(pd.read_csv(TASKS).task.unique())
    codes = [f"P{n:02d}" for n in range(1, N_PARTICIPANTS + 1)]
    sheets = {
        "participants": pd.DataFrame({"participant": codes, "language": "", "interface_language": "",
                                      "device": "", "session_date": "", "notes": ""}),
        "tasks": pd.DataFrame([{"participant": p, "task": t, "seconds": "", "completed": "", "questions_asked": "",
                                "opened_official_link": "", "confidence": "", "a_score": "", "b_score": "",
                                "notes": ""} for p in codes for t in tasks]),
        "questionnaire": pd.DataFrame([{"participant": p, **{f"sus{i}": "" for i in range(1, 11)},
                                        **{f"trust{i}": "" for i in range(1, 6)},
                                        "open_confusing": "", "open_trust": ""} for p in codes]),
    }
    with pd.ExcelWriter(RECORD) as xw:
        for name, df in sheets.items():
            df.to_excel(xw, sheet_name=name, index=False)
    wb = load_workbook(RECORD)
    lists = {"participants": {"B": LANGS, "C": LANGS, "D": ["laptop", "phone", "tablet"]},
             "tasks": {"D": ["yes", "partly", "no"], "F": ["yes", "no"], "G": list("12345"),
                       "H": sorted(SCORES), "I": sorted(SCORES)},
             "questionnaire": {c: list("12345") for c in "BCDEFGHIJKLMNOP"}}
    for name, cols in lists.items():
        ws = wb[name]
        for cell in ws[1]:
            cell.font = Font(bold=True)
        for col, values in cols.items():
            dv = DataValidation(type="list", formula1='"' + ",".join(values) + '"', allow_blank=True)
            ws.add_data_validation(dv)
            dv.add(f"{col}2:{col}{ws.max_row}")
    wb.save(RECORD)
    print(f"wrote {RECORD.relative_to(ROOT)}: {len(codes)} participant codes x {len(tasks)} tasks")


def sus_score(row):
    """System Usability Scale: odd items score-1, even items 5-score, sum x 2.5 (0-100)."""
    items = [row[f"sus{i}"] for i in range(1, 11)]
    if any(pd.isna(v) for v in items):
        return None
    return 2.5 * sum((v - 1) if i % 2 else (5 - v) for i, v in enumerate(items, 1))


def describe(tasks, by):
    g = tasks.groupby(by)
    return pd.DataFrame({
        "participants": g.participant.nunique(),
        "tasks_done": g.size(),
        "comprehension_correct": g.correct_items.sum() / g.scored_items.sum().where(lambda s: s > 0),
        "completed_yes": g.completed.apply(lambda s: (s == "yes").mean()),
        "median_seconds": g.seconds.median(),
        "median_confidence": g.confidence.median(),
        "opened_official_link": g.opened_official_link.apply(lambda s: (s == "yes").mean()),
        "confident_but_wrong": g.confident_wrong.mean(),
    }).round(3)


def analyse():
    if not RECORD.exists():
        sys.exit(f"no {RECORD.relative_to(ROOT)} yet: run with --template first")
    xl = pd.read_excel(RECORD, sheet_name=None)
    people = xl["participants"].dropna(subset=["language"])
    tasks = xl["tasks"].merge(people[["participant", "language"]], on="participant")
    tasks = tasks.dropna(subset=["completed"]).copy()
    if tasks.empty:
        print(f"no sessions recorded yet ({len(people)} participants with a language)")
        return
    for col in ("a_score", "b_score"):
        tasks[col] = tasks[col].astype("string").str.strip().str.lower()
        bad = tasks[col].notna() & ~tasks[col].isin(SCORES)
        if bad.any():
            sys.exit(f"{col}: unknown values {sorted(tasks.loc[bad, col].unique())}; use {sorted(SCORES)}")
    tasks["scored_items"] = tasks[["a_score", "b_score"]].notna().sum(axis=1)
    tasks["correct_items"] = (tasks[["a_score", "b_score"]] == "correct").sum(axis=1)
    tasks["confident_wrong"] = (tasks.confidence >= 4) & (tasks[["a_score", "b_score"]] == "incorrect").any(axis=1)

    overall = describe(tasks.assign(all="ALL"), "all")
    by_lang = describe(tasks, "language")
    by_task = describe(tasks, "task")
    q = xl["questionnaire"].merge(people[["participant", "language"]], on="participant")
    q["sus"] = q.apply(sus_score, axis=1)
    trust = [f"trust{i}" for i in range(1, 6)]
    quest = q.groupby("language")[["sus"] + trust].median().round(1)
    quest.loc["ALL"] = q[["sus"] + trust].median().round(1)

    out = ROOT / "results"
    pd.concat([overall, by_lang, by_task]).to_csv(out / "week9_study_tasks.csv")
    quest.to_csv(out / "week9_study_questionnaire.csv")
    print(f"{people.participant.nunique()} participants, {len(tasks)} tasks recorded")
    print("\noverall:\n" + overall.to_string())
    print("\nby language:\n" + by_lang.to_string())
    print("\nby task:\n" + by_task.to_string())
    print("\nquestionnaire (medians; SUS 0-100):\n" + quest.to_string())


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--template", action="store_true")
    args = ap.parse_args()
    if args.check:
        sys.exit(0 if check() else 1)
    if args.template:
        return template()
    analyse()


if __name__ == "__main__":
    main()
