"""Generate the week 9 notebooks:
  week09_evaluation.ipynb - runs on the local project (no models needed): tests, live timing (T35a), content drift
                            (T39), grounded vs ungrounded on the full gold set (T37), hand-scoring status, and
                            user-study readiness (T38)
  week09_colab.ipynb      - self-contained for Google Colab (T4 GPU): writes the project code, collects the pages,
                            runs the tests, times live answers through the web server, and generates the ungrounded
                            baseline on the 200 calibration questions (the only new model output in T37)
"""
import pathlib

import nbformat as nbf

ROOT = pathlib.Path(__file__).resolve().parents[1]
md, code = nbf.v4.new_markdown_cell, nbf.v4.new_code_cell

INTRO = md(
    "## What week 9 does\n\n"
    "| Task | What | Where |\n|---|---|---|\n"
    "| T35a | Live end-to-end timing through the web server on the study laptop | `eval/time_live.py` |\n"
    "| T39 | Re-crawl all 38 pages and measure how much changed since week 3 | `eval/measure_drift.py` |\n"
    "| T37 | Grounded vs ungrounded on the full gold set (100 topics x 5 languages = 500 questions each) "
    "and a blinded hand-scoring sheet | `eval/evaluate_week9.py`, `eval/score_answers.py` |\n"
    "| T38 | User study materials, ready for when ethics approval is confirmed | `eval/study_tasks.csv`, "
    "`eval/analyse_study.py`, `docs/user-study/` |\n\n"
    "The assistant is unchanged since week 6 (direct mode, threshold 0.0052, yes/no check), and the week 3 corpus "
    "stays frozen, so all numbers compare with weeks 5-7.")

TESTS = [
    md("## 1. Tests (no models needed)\n\n"
       "Web server and page (week 8), the uncited-answer health note fix (week 9), and the drift comparison."),
    code("import subprocess\n"
         "r = subprocess.run([sys.executable, '-m', 'unittest', 'discover', '-s', 'tests'], cwd=ROOT,\n"
         "                   capture_output=True, text=True)\n"
         "print(r.stderr.strip().splitlines()[-3:])"),
]

COLOURS = {"grounded": "#2a78d6", "ungrounded": "#eb6834"}  # categorical slots 1 and 2 (validated default palette)

LOCAL_HEAD = [
    md("# Week 9: evaluation on the full gold set, content drift, live timing and study preparation\n\n"
       "Runs on the local project from the cached results; no models are loaded. To regenerate the results: "
       "`eval/time_live.py`, `eval/measure_drift.py`, `eval/evaluate_week9.py`."),
    code("import sys, pathlib, json\nimport pandas as pd\nimport matplotlib.pyplot as plt\n"
         "ROOT = pathlib.Path.cwd().parent if pathlib.Path.cwd().name == 'notebooks' else pathlib.Path.cwd()\n"
         "sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'eval')]\n"
         "pd.set_option('display.max_colwidth', 120); pd.set_option('display.width', 200)\n"
         f"COLOURS = {COLOURS!r}\n"
         "LANGS = ['en', 'pl', 'ro', 'ar', 'ur']"),
    INTRO,
]

LOCAL_BODY = [
    md("## 2. Live timing through the web server (T35a)\n\n"
       "`eval/time_live.py` starts `src/app.py`, waits for the models, and sends 17 questions to `POST /api/ask` "
       "as the page does: M01, H02 and S06 in all five languages, plus two questions the sources do not cover. "
       "In week 8 a virtual machine was using about 9 of the 15 cores and the first question timed out after "
       "10 minutes. With the laptop otherwise idle, the result is:"),
    code("live = pd.read_csv(ROOT / 'results/week9_live_timing.csv')\n"
         "ans = live[~live.refused]\n"
         "print(f\"models loaded in {live.model_load_seconds.iloc[0]} s; answered {len(ans)}/{len(live)}; \"\n"
         "      f\"median {ans.round_trip_seconds.median()} s, max {ans.round_trip_seconds.max()} s; \"\n"
         "      f\"refusals median {live[live.refused].round_trip_seconds.median()} s; \"\n"
         "      f\"language detected {int((live.detected == live.lang).sum())}/{len(live)}\")\n"
         "live.pivot(index='qid', columns='lang', values='round_trip_seconds').reindex(columns=LANGS)"),
    code("live[['qid', 'lang', 'refused', 'cited', 'sources', 'health_note', 'round_trip_seconds']]"),
    md("**Finding:** M01 in English came back without `[n]` markers, so the page listed the pages searched "
       "(week 8 fallback). The 111/999 note is only added when an NHS.uk page is *cited*, so this answer had none. "
       "`app.public()` now adds the note to uncited answers written from NHS.uk pages (web layer only; "
       "the evaluated assistant is unchanged), with a test in `tests/test_app.py`."),

    md("## 3. Content drift since the week 3 crawl (T39)\n\n"
       "All 38 pages re-fetched on 20 Nov 2026 with the week 3 crawler into `data/recrawl/2026-11-20/` "
       "(the week 3 corpus is not changed)."),
    code("pages = pd.read_csv(ROOT / 'results/week9_drift_pages.csv')\n"
         "print(pages.status.value_counts().to_string())\n"
         "pages[pages.status == 'text changed'][['domain', 'title', 'similarity', 'words_removed', 'words_added',\n"
         "                                       'old_public_updated_at', 'new_public_updated_at']]"),
    code("import measure_drift as m\n"
         "chunks = m.chunk_survival(m.load(ROOT / 'data/recrawl/2026-11-20/pages.jsonl'))\n"
         "print(f'chunks still word for word on the live page: {chunks.survives.sum()}/{len(chunks)}')\n"
         "print(chunks[~chunks.survives].groupby('title').size().to_string())\n"
         "q = pd.read_csv(ROOT / 'results/week9_drift_questions.csv')\n"
         "print(f'gold evidence phrases still live: {q.evidence_still_live.sum()}/{len(q)}')"),
    md("**Findings:** no changed page has a new public *last updated* date. The eviction page was largely "
       "rewritten for the Renters' Rights Act but still shows 2015-10-23. 13 of the 19 stale chunks are on that page. "
       "All 80 gold evidence phrases are still live, so the week 5-7 reference answers hold. "
       "Word-level changes: `results/week9_drift_diff.txt`."),

    md("## 4. Grounded vs ungrounded on the full gold set (T37)\n\n"
       "* held-out half (60 topics): both conditions from week 7;\n"
       "* calibration half (40 topics): grounded from week 6 (yes/no check applied), **ungrounded generated this "
       "week**.\n\n"
       "Two automatic number checks work in all five languages. They are rough stand-ins, not a replacement for "
       "hand scoring:\n"
       "* **key numbers all present**: every number in the reference answer (not already in the question) "
       "appears in the answer;\n"
       "* **unknown number**: the answer contains a number that appears nowhere in the 38 pages.\n\n"
       "Numbers are compared after normalising Arabic-Indic digits and thousands/decimal separators; numbers written "
       "as words are missed."),
    code("answers = pd.read_csv(ROOT / 'results/week9_answers.csv')\n"
         "by = pd.read_csv(ROOT / 'results/week9_by_condition.csv')\n"
         "print(answers.groupby(['split', 'condition']).size().to_string())\n"
         "cols = ['split', 'condition', 'answerable_refused', 'unanswerable_refused', 'cited', 'cites_answer',\n"
         "        'lang_ok', 'n_with_key_numbers', 'key_numbers_all', 'unknown_number', 'words',\n"
         "        'flesch_reading_ease', 'fk_grade']\n"
         "by[by.lang == 'ALL'][cols]"),
    code("full = by[(by.split == 'ALL') & (by.lang != 'ALL')].set_index(['condition', 'lang'])\n"
         "fig, axes = plt.subplots(1, 2, figsize=(11, 3.6), sharey=False)\n"
         "for ax, col, title in [(axes[0], 'key_numbers_all', 'Key numbers all present (answered, answerable)'),\n"
         "                       (axes[1], 'unknown_number', 'Answer has a number not in the 38 pages')]:\n"
         "    w = 0.38\n"
         "    for i, cond in enumerate(['grounded', 'ungrounded']):\n"
         "        vals = [full.loc[(cond, l), col] for l in LANGS]\n"
         "        xs = [x + (i - 0.5) * w for x in range(len(LANGS))]\n"
         "        ax.bar(xs, vals, width=w - 0.02, color=COLOURS[cond], label=cond)\n"
         "        for x, v in zip(xs, vals):\n"
         "            ax.text(x, v + 0.01, f'{v:.0%}', ha='center', va='bottom', fontsize=8, color='#333')\n"
         "    ax.set_xticks(range(len(LANGS)), LANGS); ax.set_ylim(0, 1.08); ax.set_title(title, fontsize=10)\n"
         "    ax.yaxis.set_major_formatter(lambda v, _: f'{v:.0%}')\n"
         "    ax.spines[['top', 'right']].set_visible(False); ax.grid(axis='y', color='#e5e5e5'); ax.set_axisbelow(True)\n"
         "axes[0].legend(frameon=False, loc='upper right')\n"
         "plt.tight_layout(); plt.show()"),
    code("full[['key_numbers_all', 'unknown_number', 'lang_ok', 'answerable_refused', 'unanswerable_refused']]"
         ".unstack('condition').round(3)"),
    md("Examples where the ungrounded answer gives a number that is not in any of the 38 pages (English):"),
    code("ex = answers[(answers.condition == 'ungrounded') & (answers.lang == 'en') & (answers.unknown_number == True)]\n"
         "gold = pd.read_csv(ROOT / 'eval/gold_set.csv').set_index('qid')\n"
         "for r in ex.head(4).itertuples():\n"
         "    print(f'{r.qid}  {r.question}\\n  reference: {gold.at[r.qid, \"reference_answer\"]}\\n'\n"
         "          f'  ungrounded: {r.answer[:300]}\\n')"),

    md("## 5. Hand scoring (T37, T32)\n\n"
       "* `eval/scoring_full.xlsx`: 170 blinded English items (100 topics x 2 conditions, minus the 30 pilot items), "
       "with drop-down lists;\n"
       "* `eval/scoring_sheet.xlsx`: the 30 pilot items, for two raters (agreement).\n\n"
       "`eval/score_answers.py` gives accuracy, hallucination rate, citation correctness and refusals per condition, "
       "Cohen's kappa between raters, and an exact McNemar test on paired topics. It can be run at any time:"),
    code("r = subprocess.run([sys.executable, str(ROOT / 'eval/score_answers.py')], capture_output=True, text=True)\n"
         "print(r.stdout[:1500] or r.stderr[-1500:])"),

    md("## 6. User study readiness (T38)\n\n"
       "No participant has been contacted: sessions wait for ethics approval (T33). Prepared:\n"
       "* 7 set tasks with 2 comprehension questions each (`eval/study_tasks.csv`), two per domain plus one the "
       "assistant cannot answer, all on pages that did **not** change in the re-crawl;\n"
       "* protocol, information sheet and consent form, questionnaire (`docs/user-study/`);\n"
       "* record workbook `eval/study_record.xlsx` (participant codes only) and `eval/analyse_study.py`.\n\n"
       "Every answer key is checked word for word against the week 3 corpus and the re-crawl:"),
    code("r = subprocess.run([sys.executable, str(ROOT / 'eval/analyse_study.py'), '--check'], capture_output=True, text=True)\n"
         "print(r.stdout)\n"
         "pd.read_csv(ROOT / 'eval/study_tasks.csv')[['task', 'item', 'domain', 'comprehension_question', 'answer_key']]"),
]

SRC = ["src/sources.py", "src/ingest.py", "src/chunk.py", "src/retrieval.py", "src/language.py", "src/translate.py",
       "src/rerank.py", "src/pipeline.py", "src/generate.py", "src/assistant.py", "src/app.py",
       "eval/build_queries.py", "eval/build_unanswerable.py", "eval/build_gold_set.py", "eval/evaluate_week7.py",
       "eval/evaluate_week9.py", "eval/time_live.py", "eval/study_tasks.csv", "eval/analyse_study.py",
       "web/index.html", "web/app.js", "web/style.css", "web/i18n.json",
       "tests/test_app.py", "tests/test_web.py"]

COLAB = [
    md("# Week 9: live timing and the ungrounded baseline (Colab version)\n\n"
       "Self-contained: choose **Runtime > Change runtime type > T4 GPU**, then **Runtime > Run all**. It writes the "
       "project code, collects the 38 official pages live, builds the question sets, runs the tests, then:\n"
       "1. times live answers through the real web server (T35a);\n"
       "2. generates the ungrounded baseline on the 200 calibration questions (T37) and applies the number checks.\n\n"
       "The drift measurement (T39) and the merge with the week 6/7 answers need the frozen week 3 files, so they "
       "run in the local notebook (`week09_evaluation.ipynb`). Pages are fetched live here, so answers can differ "
       "slightly from the local run.\n\n"
       "**Ethics note:** questions are processed on a Google virtual machine. Use this for development and timing "
       "only, never with study participants unless they have been told (`docs/ethics-notes.md`)."),
    code("%pip install -q -U transformers sentence-transformers faiss-cpu rank-bm25 lingua-language-detector "
         "sentencepiece textstat openpyxl"),
    code("import os, sys\nfor d in ['src', 'eval', 'web', 'tests', 'data/raw', 'data/processed', 'results']:\n"
         "    os.makedirs(d, exist_ok=True)"),
    *[code(f"%%writefile {f}\n" + (ROOT / f).read_text(encoding="utf-8")) for f in SRC],
    code("!{sys.executable} src/ingest.py"),
    code("!{sys.executable} src/chunk.py"),
    code("!{sys.executable} eval/build_queries.py && {sys.executable} eval/build_unanswerable.py "
         "&& {sys.executable} eval/build_gold_set.py"),
    code("import json, pathlib, subprocess\nimport pandas as pd\nimport torch\nROOT = pathlib.Path.cwd()\n"
         "sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'eval')]\npd.set_option('display.max_colwidth', 120)\n"
         "print('GPU:', torch.cuda.is_available())"),
    INTRO,
    TESTS[0],
    code("r = subprocess.run([sys.executable, '-m', 'unittest', 'discover', '-s', 'tests'], cwd=ROOT,\n"
         "                   capture_output=True, text=True)\nprint(r.stderr.strip().splitlines()[-3:])"),
    md("## 2. Live timing through the web server (T35a)\n\n"
       "Same 17 questions as the local run (laptop, 24 Nov 2026: median 9.2 s per answer, refusals 1.1 s)."),
    code("!{sys.executable} eval/time_live.py"),
    code("pd.read_csv('results/week9_live_timing.csv')[['qid', 'lang', 'refused', 'cited', 'health_note', "
         "'round_trip_seconds']]"),
    md("## 3. Ungrounded baseline on the calibration questions (T37)\n\n"
       "Same model, same style rules, no passages (`generate.BASELINE`). 40 topics x 5 languages. "
       "Download `results/week9_ungrounded_calibration.csv` and put it in the local `results/` folder to merge "
       "it with the week 6/7 answers there (`eval/evaluate_week9.py --no-generate`)."),
    code("import evaluate_week9 as w9\n"
         "ung = w9.run_ungrounded(w9.calibration_questions())\n"
         "gold = pd.read_csv('eval/gold_set.csv')\n"
         "ung['split'] = 'calibration'\n"
         "ung = w9.add_number_checks(ung, gold)\n"
         "a = ung[ung.answerable]\n"
         "print('answers:', len(ung), '| answer in question language:', round(ung.lang_ok.mean(), 3))\n"
         "print('key numbers all present (answerable, with key numbers):', round(a.key_numbers_all.dropna().astype(float).mean(), 3))\n"
         "print('number not in the 38 pages:', round(ung.unknown_number.astype(float).mean(), 3))\n"
         "ung.groupby('lang')[['lang_ok', 'words']].mean().round(2)"),
    code("from google.colab import files\nfiles.download('results/week9_ungrounded_calibration.csv')"),
]

meta = {"kernelspec": {"name": "python3", "display_name": "Python 3", "language": "python"}}
LOCAL = LOCAL_HEAD + TESTS + LOCAL_BODY
for name, cells, extra in [("week09_evaluation.ipynb", LOCAL, {}),
                           ("week09_colab.ipynb", COLAB, {"colab": {"provenance": []}, "accelerator": "GPU"})]:
    out = [(md if c.cell_type == "markdown" else code)(c.source) for c in cells]
    nbf.write(nbf.v4.new_notebook(cells=out, metadata={**meta, **extra}), pathlib.Path(__file__).with_name(name))
    print("wrote", name, len(out), "cells")
