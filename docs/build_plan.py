#!/usr/bin/env python3
"""Build the 12-week project plan workbook (docs/project-plan.xlsx).

The workbook is the source of truth for task status. Edit TASKS here (or the
Status column in Excel) as weeks progress.
"""
import datetime as dt
import pathlib

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

OUT = pathlib.Path(__file__).with_name("project-plan.xlsx")
START = dt.date(2026, 10, 5)  # Monday of week 1 (week 4 = 26 Oct - 1 Nov 2026)
CURRENT_WEEK = 8

FONT = "Arial"
H_FILL = PatternFill("solid", fgColor="1F3864")
H_FONT = Font(name=FONT, size=10, bold=True, color="FFFFFF")
TITLE = Font(name=FONT, size=14, bold=True, color="1F3864")
SUB = Font(name=FONT, size=10, italic=True, color="595959")
BODY = Font(name=FONT, size=10)
BOLD = Font(name=FONT, size=10, bold=True)
BAND = PatternFill("solid", fgColor="F2F5FA")
NOW = PatternFill("solid", fgColor="FFF2CC")
THIN = Side(style="thin", color="BFBFBF")
BOX = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
STATUS_FILL = {"Done": "C6EFCE", "In progress": "FFEB9C", "Not started": "FFFFFF", "Blocked": "FFC7CE"}

WEEKS = [
    (1, "Scope and research design",
     "Research question, objectives, scope (England), target languages, metrics, ethics pre-screen, repo"),
    (2, "Literature and architecture",
     "Verified reading list, system architecture, tool and licence choices"),
    (3, "Corpus collection",
     "38 official pages ingested with raw snapshots and a data card"),
    (4, "Chunking, index and retrieval baseline",
     "Section chunks, multilingual FAISS index, 150-query retrieval experiment, failure analysis"),
    (5, "Translation layer and retrieval hardening",
     "Jurisdiction filter, language ID, translate-then-retrieve vs direct comparison, verified translations"),
    (6, "Grounded answer generation",
     "LLM answers only from retrieved sources with numbered citations, plain-language style, refusal rule"),
    (7, "Baseline and evaluation set",
     "Ungrounded LLM baseline, ~100-question gold set incl. unanswerable, scoring rubric, ethics approval"),
    (8, "Accessible front-end",
     "Web prototype with language picker, right-to-left support, citation display; participants recruited"),
    (9, "Evaluation runs and user study",
     "Grounded vs ungrounded scored; small user study run; corpus re-crawled to measure content drift"),
    (10, "Analysis and results write-up",
     "Results and discussion chapters with tables, figures and failure cases"),
    (11, "Full draft",
     "Introduction, literature review, method, ethics and limitations chapters; full draft to supervisor"),
    (12, "Revision and submission",
     "Supervisor feedback applied, demo video, packaged artefact, final submission"),
]

# (week, id, task, output / evidence, status)
TASKS = [
    (1, "T01", "Fix research question, aim, objectives and scope (England only; health, housing, schools)", "docs/project-scope.md", "Done"),
    (1, "T02", "Choose target languages from evidence (ONS Census 2021 main languages)", "docs/project-scope.md", "Done"),
    (1, "T03", "Define metrics: retrieval hit@k/MRR, answer accuracy, hallucination rate, citation correctness, comprehension", "docs/evaluation-plan.md", "Done"),
    (1, "T04", "Ethics pre-screen for the user study and draft application", "docs/ethics-notes.md", "In progress"),
    (1, "T05", "Project repo, Python environment, pinned requirements", "requirements.txt", "Done"),
    (2, "T06", "Reading list on RAG, multilingual embeddings, MT and RAG evaluation (all references verified on arXiv)", "docs/literature-notes.md", "Done"),
    (2, "T07", "Architecture: ingest > chunk > embed > index > retrieve > generate > translate > UI", "docs/architecture.md", "Done"),
    (2, "T08", "Tool selection with licences (e5 MIT, MiniLM Apache-2.0, FAISS MIT, NLLB CC-BY-NC-4.0)", "docs/architecture.md", "Done"),
    (2, "T09", "Source licensing check (Open Government Licence v3.0; nhs.uk reuse terms)", "docs/data-card.md", "Done"),
    (3, "T10", "Curate and live-validate source list: 26 GOV.UK + 12 NHS.uk pages", "src/sources.py", "Done"),
    (3, "T11", "Ingestion: GOV.UK Content API + NHS HTML, raw snapshots, fetch timestamp", "src/ingest.py", "Done"),
    (3, "T12", "Handle GOV.UK formats (guide, answer, local_transaction, transaction, detailed_guide) and NHS lead text", "src/ingest.py", "Done"),
    (3, "T13", "Data card: counts per domain, dates, currency caveats (Renters' Rights Act, 1 May 2026)", "docs/data-card.md", "Done"),
    (4, "T14", "Heading-aware chunking (40-200 words, 40-word overlap, title + heading prefix)", "src/chunk.py", "Done"),
    (4, "T15", "Multilingual embeddings (multilingual-e5-base) + FAISS index", "src/retrieval.py", "Done"),
    (4, "T16", "Test set: 30 questions x 5 languages, verbatim answer phrase checked on gold page", "eval/queries.csv", "Done"),
    (4, "T17", "Retrieval experiment: BM25 vs notebook set-up vs e5 sections vs MiniLM sections", "results/retrieval_by_lang.csv", "Done"),
    (4, "T18", "Failure analysis (wrong nation, strict answer phrase, Urdu weakest)", "docs/week-04-report.md", "Done"),
    (4, "T19", "Rebuild week 4 notebook on the project pipeline", "notebooks/week04_retrieval.ipynb", "Done"),
    (4, "T20", "Weekly progress report for supervisor", "docs/week-04-report.md", "Done"),
    (5, "T21", "Tag chunks by UK nation and filter to England by default", "src/chunk.py, src/pipeline.py", "Done"),
    (5, "T22", "Native-speaker check of pl/ro/ar/ur test questions, translation review, unanswerable questions, fixed refusal/health messages, the 300 held-out gold-set questions (week 7) and the web interface text (week 8)", "eval/translation_review.csv, eval/unanswerable.csv, src/assistant.py, eval/heldout_*.csv, web/i18n.json", "Not started"),
    (5, "T23", "Language identification of the user's question (lingua; 150/150 correct)", "src/language.py", "Done"),
    (5, "T24", "NLLB query translation; compare translate-then-retrieve vs direct multilingual retrieval", "src/translate.py, results/week5_by_lang.csv", "Done"),
    (5, "T25", "Rerank top 20 with bge-reranker-v2-m3 (ans@3 0.68 -> 0.87)", "src/rerank.py", "Done"),
    (5, "T25a", "Search pipeline: fusion + England filter + rerank (chosen: ans@3 0.89, hit@3 1.00)", "src/pipeline.py", "Done"),
    (5, "T25b", "Week 5 notebooks (local + Colab) and progress report", "notebooks/week05_*.ipynb, docs/week-05-report.md", "Done"),
    (6, "T26", "Choose LLM: Qwen3.5-4B (Apache-2.0, open weights, runs locally so questions stay on the machine)", "src/generate.py", "Done"),
    (6, "T27", "Grounded prompt: answer only from sources, numbered citations (links from corpus), plain language", "src/generate.py, src/assistant.py", "Done"),
    (6, "T28", "Refusal: reranker threshold 0.0052 + yes/no check + NO_ANSWER (0/150 answerable refused, 43/50 unanswerable refused)", "eval/unanswerable.csv, results/week6_refusal.csv", "Done"),
    (6, "T29", "Answer language: LLM direct vs NLLB back-translation (close: 101 vs 97 of 120 cite the answer; direct chosen, NLLB term errors)", "results/week6_by_mode.csv", "Done"),
    (6, "T29a", "Week 6 notebooks (local + Colab) and progress report", "notebooks/week06_*.ipynb, docs/week-06-report.md", "Done"),
    (7, "T30", "Ungrounded baseline: same LLM, no retrieved sources (answered all 300 held-out questions, 0/50 unanswerable declined)", "src/generate.py, results/week7_answers.csv", "Done"),
    (7, "T31", "Gold set: 100 topics x 5 languages (40 calibration + 60 held-out; 80 answerable, 20 unanswerable), reference answers, evidence phrases checked verbatim", "eval/gold_set.csv, eval/build_gold_set.py", "Done"),
    (7, "T32", "Scoring rubric + blinded 30-item sheet for two raters (Cohen's kappa); readability = Flesch RE / FK grade (English). Hand scoring by student and second rater still to do", "docs/scoring-rubric.md, eval/scoring_sheet.xlsx", "In progress"),
    (7, "T32a", "Held-out check: hit@3 0.980, ans@3 0.956; threshold kept at 0.0052 (2/250 answerable refused, 45/50 unanswerable refused)", "results/week7_retrieval.csv, results/week7_refusal.csv", "Done"),
    (7, "T32b", "Week 7 notebooks (local + Colab) and progress report", "notebooks/week07_*.ipynb, docs/week-07-report.md", "Done"),
    (7, "T33", "Ethics approval confirmed before any participant contact (student to submit and confirm)", "", "Not started"),
    (8, "T34", "Web front-end: language picker, right-to-left layout, citation cards, last-updated dates (local only, no new dependencies; uncited answers still link to the pages used)", "src/app.py, web/, tests/, notebooks/week08_*.ipynb, docs/week-08-report.md", "Done"),
    (8, "T35", "Accessibility pass (WCAG 2.2 AA basics): axe-core 0 violations in 6 states, contrast >= 4.83:1, reflow at 320 px, keyboard. Screen-reader (VoiceOver/NVDA) check by the student still to do", "docs/accessibility.md, tests/test_web.py", "In progress"),
    (8, "T35a", "Live end-to-end timing through the web server on the study laptop: models load in 33 s; 17 questions in 5 languages, median 9.2 s (max 19.8 s), refusals 1.1 s. Fix: 111/999 note added to uncited answers from NHS.uk pages", "eval/time_live.py, results/week9_live_timing.csv", "Done"),
    (8, "T36", "Recruit user study participants", "", "Not started"),
    (9, "T37", "Grounded vs ungrounded on the full gold set (1,000 answers): all key numbers present 0.64 vs 0.11, number not in any of the 38 pages 0.00 vs 0.14, unanswerable refused 0.88 vs 0.00. Blinded 170-item sheet + scoring script ready; hand scores (student) still to do", "eval/evaluate_week9.py, eval/score_answers.py, eval/scoring_full.xlsx, results/week9_*.csv", "In progress"),
    (9, "T38", "User study sessions and comprehension questionnaire. Materials ready (7 tasks on unchanged pages, answer keys checked, protocol, consent form, SUS + trust questionnaire, record sheet, analysis); sessions wait for ethics approval (T33)", "docs/user-study/, eval/study_tasks.csv, eval/study_record.xlsx, eval/analyse_study.py", "Blocked"),
    (9, "T39", "Re-crawl corpus and measure content drift since week 3: 38/38 pages online; 6 changed text, all without a new public date; eviction page rewritten for the Renters' Rights Act (similarity 0.68); 416/435 chunks (95.6%) unchanged; 80/80 gold evidence phrases still live", "eval/measure_drift.py, data/recrawl/2026-11-20/, results/week9_drift_*.csv, tests/test_drift.py", "Done"),
    (9, "T39a", "Week 9 notebooks (local + Colab) and progress report", "notebooks/week09_*.ipynb, docs/week-09-report.md", "Done"),
    (10, "T39b", "Extra (not in the original plan): voice mode in 5 languages (Whisper speech-to-text, device voice or MMS-TTS read-aloud, all local; --no-voice switch) and Windows support (UTF-8 file reading in 10 files)", "src/voice.py, src/app.py, web/, tests/test_voice.py, docs/week-10-report.md", "Done"),
    (10, "T40", "Statistics on the automatic measures (Wilson CIs, topic-cluster bootstrap, paired exact McNemar + Holm, English-vs-other and Cochran's Q language gap, search vs answer), 3 figures, failure-case catalogue (G1: 10 of 12 are prose refusals, 2 Urdu wrong answers). Hand-score kappa/McNemar/CIs run automatically once the sheets are scored", "eval/analyse_week11.py, results/week11_*.csv, docs/week11-figures/, docs/failure-cases.md, eval/score_answers.py, tests/test_week11_stats.py", "In progress"),
    (10, "T41", "Draft results and discussion chapters (hand-score tables left to fill)", "docs/dissertation/05-results.md, docs/dissertation/06-discussion.md", "Done"),
    (11, "T42", "Draft introduction, literature review (17 new references, all verified), method, ethics and limitations chapters", "docs/dissertation/01-04, 07", "Done"),
    (11, "T43", "Full draft assembled (about 11,100 words, 35 references, citation check passes); to be sent to the supervisor by the student", "docs/dissertation/full-draft.md, docs/dissertation/build_draft.py, docs/week-11-report.md", "In progress"),
    (12, "T44", "Apply feedback, record demo video, package artefact, submit", "", "Not started"),
]

RISKS = [
    ("Answer is correct for the wrong UK nation (Scotland/Wales/NI sections)", "Low", "4 wrong-nation top results in week 4; 0 after the week 5 filter", "Nation tags + England filter (T21, done); show jurisdiction in UI"),
    ("Machine translation changes the meaning of questions or answers", "High", "11 of 120 NLLB question translations changed meaning (week 5)", "Fusion with original-language search + rerank on original question; answers written directly by the LLM, not back-translated (week 6)"),
    ("Model answers questions the sources do not cover instead of refusing", "Medium", "Week 6: 7 of 50 unanswerable answered (prose 'not in the sources'). Week 7 held-out: 5 of 50, 2 with invented content (U12, U19 Urdu)", "Threshold + yes/no check (T28); Urdu refusal reviewed in week 9 scoring"),
    ("Refusal threshold too tight on new questions", "Low", "2 of 250 held-out answerable refused with the answer passage retrieved (scores 0.0037, 0.0046 < 0.0052)", "Kept unchanged for a fair test; review with week 9 results"),
    ("Author-written held-out questions easier than real ones", "Medium", "Held-out ans@3 0.956 vs 0.893 on calibration", "Report as limitation; user study questions are written by participants (T38)"),
    ("Official page changes after crawl (e.g. Renters' Rights Act from 1 May 2026)", "High", "public_updated_at did not reflect the 2026 changes; week 9 re-crawl: eviction page rewritten (13 of 435 chunks stale) with public date still 2015", "Store fetch date, show it with every citation, re-crawl and measure drift (T39)"),
    ("Author-written translations bias the multilingual test set", "Medium", "All non-English queries unverified", "Native-speaker check before reporting final numbers (T22)"),
    ("Right page retrieved but not the answering section", "Low", "ans@3 0.67 (week 4) -> 0.89 with rerank (week 5)", "Reranker (T25, done); graded relevance judgments (T32)"),
    ("Ethics approval delays the user study", "Medium", "Study planned for week 9", "Submit early; fall back to expert review if not approved"),
    ("NLLB licence is non-commercial", "Low", "CC-BY-NC-4.0", "Acceptable for research; note in deployment recommendations"),
    ("Answers too slow for user-study sessions", "Medium", "Week 8 live run timed out with another VM using most CPU cores; week 9 with the laptop idle: median 9.2 s per answer", "NLLB on Apple GPU in the web app; stop other workloads or use a lab CUDA GPU; time a full question before each session (T35a)"),
    ("Council-specific rules (admissions dates, housing) live on 300+ council sites", "Medium", "GOV.UK local_transaction pages only redirect", "Assistant points users to their council; optional single-council case study"),
]


def header(ws, row, cols):
    for i, (name, width) in enumerate(cols, start=1):
        c = ws.cell(row=row, column=i, value=name)
        c.font, c.fill, c.border = H_FONT, H_FILL, BOX
        c.alignment = Alignment(vertical="center", wrap_text=True)
        ws.column_dimensions[get_column_letter(i)].width = width
    ws.row_dimensions[row].height = 24


def body(ws, r, ncols, fill=None):
    for i in range(1, ncols + 1):
        c = ws.cell(row=r, column=i)
        c.font = c.font if c.font and c.font.bold else BODY
        c.alignment = Alignment(vertical="top", wrap_text=True)
        c.border = BOX
        if fill:
            c.fill = fill


def week_dates(w):
    s = START + dt.timedelta(weeks=w - 1)
    return s, s + dt.timedelta(days=6)


def main():
    wb = Workbook()

    ws = wb.active
    ws.title = "Overview"
    ws["A1"] = "A Multilingual AI Assistant for Accessing Health, Housing, and Schooling Information"
    ws["A1"].font = TITLE
    ws["A2"] = (f"12-week plan. Week 1 starts Mon {START:%d %b %Y}; current week is {CURRENT_WEEK} "
                "(highlighted). Task status lives on the Tasks sheet.")
    ws["A2"].font = SUB
    cols = [("Week", 7), ("Start", 12), ("End", 12), ("Theme", 34), ("Deliverable", 70), ("Done", 9), ("Tasks", 8)]
    header(ws, 4, cols)
    for i, (w, theme, deliv) in enumerate(WEEKS):
        r = 5 + i
        s, e = week_dates(w)
        ws.append([w, s, e, theme, deliv, None, None])
        ws.cell(row=r, column=6, value=f'=COUNTIFS(Tasks!$A:$A,A{r},Tasks!$E:$E,"Done")')
        ws.cell(row=r, column=7, value=f"=COUNTIF(Tasks!$A:$A,A{r})")
        for col in (2, 3):
            ws.cell(row=r, column=col).number_format = "ddd dd mmm yyyy"
        fill = NOW if w == CURRENT_WEEK else (BAND if i % 2 else None)
        body(ws, r, len(cols), fill)
    last = 5 + len(WEEKS)
    ws.cell(row=last, column=5, value="Total").font = BOLD
    ws.cell(row=last, column=6, value=f"=SUM(F5:F{last - 1})").font = BOLD
    ws.cell(row=last, column=7, value=f"=SUM(G5:G{last - 1})").font = BOLD
    ws.freeze_panes = "A5"

    ws = wb.create_sheet("Tasks")
    cols = [("Week", 7), ("ID", 7), ("Task", 78), ("Output / evidence", 34), ("Status", 13)]
    header(ws, 1, cols)
    dv = DataValidation(type="list", formula1='"Not started,In progress,Blocked,Done"', allow_blank=False)
    ws.add_data_validation(dv)
    for i, t in enumerate(TASKS):
        r = 2 + i
        ws.append(list(t))
        body(ws, r, len(cols), BAND if t[0] % 2 == 0 else None)
        st = ws.cell(row=r, column=5)
        st.fill = PatternFill("solid", fgColor=STATUS_FILL[t[4]])
        dv.add(st)
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:E{1 + len(TASKS)}"

    ws = wb.create_sheet("Week 4 results")
    ws["A1"] = "Retrieval experiment, 150 queries (30 questions x en/pl/ro/ar/ur)"
    ws["A1"].font = TITLE
    ws["A2"] = "Source: results/retrieval_by_lang.csv. ans@3 = a top-3 chunk contains the verbatim answer phrase (strict lower bound)."
    ws["A2"].font = SUB
    import pandas as pd  # local import: only this sheet needs it
    res = pd.read_csv(pathlib.Path(__file__).parents[1] / "results/retrieval_by_lang.csv")
    cols = [("System", 20), ("Language", 10), ("hit@1", 9), ("hit@3", 9), ("MRR@10", 9), ("ans@3", 9)]
    header(ws, 4, cols)
    for i, row in enumerate(res.itertuples(index=False)):
        ws.append(list(row))
        body(ws, 5 + i, len(cols), NOW if row.lang == "ALL" else None)
        for c in range(3, 7):
            ws.cell(row=5 + i, column=c).number_format = "0.000"

    ws = wb.create_sheet("Week 5 results")
    ws["A1"] = "Week 5: language ID, translation, England filter, reranking (same 150 queries)"
    ws["A1"].font = TITLE
    ws["A2"] = "Source: results/week5_by_lang.csv. Chosen set-up: F fusion+filter+rerank."
    ws["A2"].font = SUB
    res5 = pd.read_csv(pathlib.Path(__file__).parents[1] / "results/week5_by_lang.csv")
    header(ws, 4, [("System", 26), ("Language", 10), ("hit@1", 9), ("hit@3", 9), ("MRR@10", 9), ("ans@3", 9)])
    for i, row in enumerate(res5.itertuples(index=False)):
        ws.append(list(row))
        body(ws, 5 + i, 6, NOW if row.lang == "ALL" else None)
        for c in range(3, 7):
            ws.cell(row=5 + i, column=c).number_format = "0.000"

    ws = wb.create_sheet("Week 6 results")
    ws["A1"] = "Week 6: grounded answers, Qwen3.5-4B (150 answerable + 50 unanswerable questions)"
    ws["A1"].font = TITLE
    ws["A2"] = ("Source: results/week6_by_mode.csv. v1 = threshold + NO_ANSWER; final = v1 + yes/no answerability check. "
                "Automatic checks only; accuracy is scored by hand in week 7. Chosen: direct, final.")
    ws["A2"].font = SUB
    res6 = pd.read_csv(pathlib.Path(__file__).parents[1] / "results/week6_by_mode.csv")
    res6 = res6[["version"] + [c for c in res6.columns if c != "version"]]
    cols6 = [("Version", 9), ("Mode", 10), ("Language", 10), ("Answerable n", 12), ("Answered", 10), ("Cited", 9),
             ("Cites answer", 12), ("Language OK", 12), ("Unanswerable n", 14), ("Refused unanswerable", 19), ("Sec / answer", 12)]
    header(ws, 4, cols6)
    for i, row in enumerate(res6.itertuples(index=False)):
        ws.append(list(row))
        body(ws, 5 + i, len(cols6), NOW if row.lang == "ALL" else None)
        for c in (5, 6, 7, 8, 10):
            ws.cell(row=5 + i, column=c).number_format = "0.000"

    ws = wb.create_sheet("Week 7 results")
    ws["A1"] = "Week 7: held-out gold set (250 answerable + 50 unanswerable), grounded vs ungrounded Qwen3.5-4B"
    ws["A1"].font = TITLE
    ws["A2"] = ("Source: results/week7_by_condition.csv. Threshold not re-tuned. Automatic measures only; "
                "accuracy and hallucination come from the hand-scored sheet (eval/scoring_sheet.xlsx). Flesch scores English only.")
    ws["A2"].font = SUB
    res7 = pd.read_csv(pathlib.Path(__file__).parents[1] / "results/week7_by_condition.csv")
    cols7 = [("Condition", 11), ("Language", 10), ("Answerable n", 12), ("Answerable refused", 17), ("Cited", 9),
             ("Cites answer", 12), ("Language OK", 12), ("Words", 8), ("Words / sentence", 15), ("Flesch RE", 10),
             ("FK grade", 9), ("Unanswerable n", 14), ("Unanswerable refused", 19), ("Sec / answer", 12)]
    header(ws, 4, cols7)
    for i, row in enumerate(res7.itertuples(index=False)):
        ws.append([None if pd.isna(v) else v for v in row])
        body(ws, 5 + i, len(cols7), NOW if row.lang == "ALL" else None)
        for c in (4, 5, 6, 7, 13):
            ws.cell(row=5 + i, column=c).number_format = "0.000"

    ws = wb.create_sheet("Risks")
    cols = [("Risk", 52), ("Severity", 10), ("Evidence", 40), ("Mitigation", 60)]
    header(ws, 1, cols)
    for i, r in enumerate(RISKS):
        ws.append(list(r))
        body(ws, 2 + i, len(cols))

    wb.save(OUT)
    print("wrote", OUT)


if __name__ == "__main__":
    main()
