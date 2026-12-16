"""Generate the week 9 notebooks:
  week09_evaluation.ipynb - runs on the local project (no models needed): tests, live timing (T35a), content drift
                            (T39), grounded vs ungrounded on the full gold set (T37), hand-scoring status, and
                            user-study readiness (T38)
  week09_colab.ipynb      - week 9 on Google Colab (T4 GPU): clones the repo (weeks 3-8 code and the frozen week 3
                            pages), writes the week 9 files into cells and runs them: tests, live timing, content
                            drift, grounded vs ungrounded (live comparison, sample, full results) and study tasks
  full_project_colab.ipynb - the whole project on Google Colab (T4 GPU): each week's code is written into a cell and
                            then run, with its output (pages, passages, questions, search, answers, web page, tests),
                            followed by the week 9 work: live timing, content drift, grounded vs ungrounded (live
                            comparison, a sample with number checks, full 1,000-answer results) and the study tasks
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

REPO = "https://github.com/aerollasathvik-arch/multilingual-civic-assistant.git"
SAMPLE = ["S05", "M10", "M02", "H02", "S08", "H05", "U02", "U04"]  # 6 answerable + 2 unanswerable, calibration half
FULL = (ROOT / "results/week9_by_condition.csv").read_text(encoding="utf-8").strip()


def wf(path):
    """A cell that writes one project file onto the Colab machine (the code stays readable in the notebook)."""
    return code(f"%%writefile {path}\n" + (ROOT / path).read_text(encoding="utf-8"))


BARS = ("    ax.spines[['top', 'right']].set_visible(False); ax.grid(axis='y', color='#e5e5e5'); "
        "ax.set_axisbelow(True)\n")


FULL_PROJECT = [
    md("# Multilingual civic assistant: the whole project up to week 9\n\n"
       "Runtime > Change runtime type > **T4 GPU**, then Runtime > **Run all** (about 45 minutes; section 7.4 "
       "takes about 20 of them and can be skipped).\n\n"
       "| Section | Week | What it shows |\n|---|---|---|\n"
       "| 1 | 3 | Collect the 38 official pages and cut them into passages |\n"
       "| 2 | 4-5 | Test questions in five languages and the gold set |\n"
       "| 3 | 4-5 | Multilingual search |\n"
       "| 4 | 6-7 | Answers with citations, and refusals |\n"
       "| 5 | 8 | Accessible web page and tests |\n"
       "| 6 | 9 | Live timing (T35a) and content drift (T39) |\n"
       "| 7 | 9 | Grounded vs ungrounded on the full gold set (T37) |\n"
       "| 8 | 9 | User study materials (T38) |\n\n"
       "**Ethics note:** questions are processed on a Google virtual machine. Use this for development and "
       "demonstration only, never with study participants (`docs/ethics-notes.md`)."),
    code("%pip install -q -U transformers sentence-transformers faiss-cpu rank-bm25 lingua-language-detector "
         "sentencepiece textstat openpyxl"),
    code("import os, warnings\n"
         "os.environ.update(TRANSFORMERS_VERBOSITY='error', HF_HUB_DISABLE_PROGRESS_BARS='1', TOKENIZERS_PARALLELISM='false')\n"
         "warnings.filterwarnings('ignore')\n"
         "import transformers\ntransformers.utils.logging.disable_progress_bar()\n"
         "import os, sys, io, json, time, pathlib, subprocess\nimport pandas as pd\nimport matplotlib.pyplot as plt\n"
         "import torch\n\n"
         "for d in ['src', 'eval', 'web', 'tests', 'data/raw', 'data/processed', 'results']:\n"
         "    os.makedirs(d, exist_ok=True)\n"
         "ROOT = pathlib.Path.cwd()\nsys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'eval')]\n"
         "pd.set_option('display.max_colwidth', 120)\n"
         f"COLOURS = {COLOURS!r}\nLANGS = ['en', 'pl', 'ro', 'ar', 'ur']\n"
         "print('device:', 'cuda' if torch.cuda.is_available() else 'mps' if torch.backends.mps.is_available() else 'cpu')"),

    md("## 1. Collect the official pages (week 3)"),
    wf("src/sources.py"),
    wf("src/ingest.py"),
    code("!{sys.executable} src/ingest.py"),
    code("pages = pd.DataFrame([json.loads(line) for line in open('data/processed/pages.jsonl')])\n"
         "pages['words'] = [sum(len(s['text'].split()) for s in secs) for secs in pages.sections]\n"
         "print(pages.groupby(['domain', 'source']).size().to_string(), '\\n')\n"
         "pages[['domain', 'source', 'title', 'words', 'public_updated_at']]"),
    wf("src/chunk.py"),
    code("!{sys.executable} src/chunk.py"),
    code("chunks = pd.read_csv('data/processed/chunks.csv')\n"
         "fig, axes = plt.subplots(1, 2, figsize=(11, 3.4))\n"
         "counts = chunks.domain.value_counts().reindex(['health', 'housing', 'schools'])\n"
         "axes[0].bar(counts.index, counts.values, color='#2a78d6', width=0.6)\n"
         "for x, v in enumerate(counts.values):\n"
         "    axes[0].text(x, v + 3, str(v), ha='center', fontsize=9)\n"
         "axes[0].set_title('Passages per domain', fontsize=10)\n"
         "axes[1].hist(chunks.words, bins=30, color='#2a78d6')\n"
         "axes[1].set_title('Words per passage', fontsize=10)\n"
         "for ax in axes:\n" + BARS.replace("    ax.", "    ax.", 1) +
         "plt.tight_layout(); plt.show()\n"
         "chunks[['domain', 'title', 'heading', 'words']].head()"),

    md("## 2. Test questions in five languages and the gold set (weeks 4-5)"),
    wf("eval/build_queries.py"),
    wf("eval/build_unanswerable.py"),
    wf("eval/build_gold_set.py"),
    code("!{sys.executable} eval/build_queries.py && {sys.executable} eval/build_unanswerable.py "
         "&& {sys.executable} eval/build_gold_set.py"),
    code("queries = pd.read_csv('eval/queries.csv')\n"
         "queries[queries.qid == 'S05'][['qid', 'lang', 'question']]"),
    code("gold = pd.read_csv('eval/gold_set.csv')\n"
         "print(gold.groupby(['split', 'answerable']).size().to_string(), '\\n')\n"
         "gold[['qid', 'domain', 'question_en', 'reference_answer']].head(6)"),

    md("## 3. Multilingual search (weeks 4-5)"),
    wf("src/retrieval.py"),
    wf("src/language.py"),
    wf("src/translate.py"),
    wf("src/rerank.py"),
    wf("src/pipeline.py"),
    code("from pipeline import SearchPipeline\n"
         "t0 = time.time()\npipe = SearchPipeline()\n"
         "print(f'search models loaded in {time.time() - t0:.0f} s')"),
    code("def show_search(question):\n"
         "    s = pipe.search(question, k=3)\n"
         "    print('question:', question)\n"
         "    print('detected language:', s['lang'], '| English query:', s['english_query'])\n"
         "    return pd.DataFrame(s['results'])[['score', 'source', 'title', 'heading', 'text']]\n\n"
         "show_search('Czy mogę dostać karę za zabranie dziecka na wakacje w czasie roku szkolnego?')"),
    code("show_search('میں جی پی کے ساتھ رجسٹر کیسے کروں؟')"),

    md("## 4. Answers with citations, and refusals (weeks 6-7)"),
    wf("src/generate.py"),
    wf("src/assistant.py"),
    code("from assistant import Assistant\n"
         "t0 = time.time()\nbot = Assistant(pipeline=pipe)\n"
         "print(f'answer model loaded in {time.time() - t0:.0f} s')\n\n"
         "def show_answer(question):\n"
         "    t0 = time.time()\n"
         "    r = bot.ask(question)\n"
         "    print(f\"question ({r['lang']}): {question}\\n\")\n"
         "    print(r['answer'])\n"
         "    for s in r['sources']:\n"
         "        print(f\"  [{s['n']}] {s['title']} - {s['heading']} - {s['url']}\")\n"
         "    print(f\"\\nrefused: {r['refused']} ({r['reason']}) | {time.time() - t0:.1f} s\")"),
    code("show_answer('How do I register with a GP surgery?')"),
    code("show_answer('Ile wynosi kaucja za wynajem mieszkania?')"),
    code("show_answer('هل يمكن تغريمي إذا أخذت طفلي في عطلة أثناء الفصل الدراسي؟')"),
    code("show_answer('How do I renew my UK passport?')"),

    md("## 5. Accessible web page and tests (week 8, voice added after week 9)"),
    wf("src/app.py"),
    wf("src/voice.py"),
    wf("web/index.html"),
    wf("web/app.js"),
    wf("web/recorder.js"),
    wf("web/style.css"),
    wf("web/i18n.json"),
    wf("tests/test_app.py"),
    wf("tests/test_web.py"),
    wf("tests/test_voice.py"),
    code("r = subprocess.run([sys.executable, '-m', 'unittest', 'discover', '-s', 'tests'], capture_output=True, text=True)\n"
         "print('\\n'.join(r.stderr.strip().splitlines()[-3:]))"),
    code('import threading, app, voice\n'
         'from google.colab import output\n'
         '\n'
         "if 'server' not in globals():     # start the web server only once\n"
         '    # the page uses the assistant loaded above; the voice models (Whisper, MMS-TTS) load on first use\n'
         '    backend = app.Backend(lambda: bot, voice.Voice).start()\n'
         "    server = app.make_server(backend, '127.0.0.1', 8000)\n"
         '    threading.Thread(target=server.serve_forever, daemon=True).start()\n'
         '\n'
         'output.serve_kernel_port_as_window(8000)  # click the link: the page opens in a new tab\n'
         '# (not inside the notebook: the page forbids being framed by another site, for safety)'),

    md("## 6. Live timing (T35a) and content drift (T39) (week 9)"),
    wf("eval/time_live.py"),
    code("!{sys.executable} eval/time_live.py --url http://127.0.0.1:8000"),
    code("live = pd.read_csv('results/week9_live_timing.csv')\n"
         "t = live.pivot(index='qid', columns='lang', values='round_trip_seconds').reindex(columns=LANGS)\n"
         "fig, ax = plt.subplots(figsize=(8, 3.2))\n"
         "answered = live[~live.refused].groupby('lang').round_trip_seconds.median().reindex(LANGS)\n"
         "ax.bar(LANGS, answered.values, color='#2a78d6', width=0.6)\n"
         "for x, v in enumerate(answered.values):\n"
         "    ax.text(x, v + 0.2, f'{v:.1f} s', ha='center', fontsize=9)\n"
         "ax.set_title('Median seconds per answer, by language (through the web server)', fontsize=10)\n"
         + BARS.replace("    ", "", 1) +
         "plt.tight_layout(); plt.show()\n"
         "live[['qid', 'lang', 'detected', 'refused', 'cited', 'health_note', 'round_trip_seconds']]"),
    wf("eval/measure_drift.py"),
    wf("tests/test_drift.py"),
    code("r = subprocess.run([sys.executable, '-m', 'unittest', 'tests.test_drift'], capture_output=True, text=True)\n"
         "print('\\n'.join(r.stderr.strip().splitlines()[-3:]))"),
    code("# The week 3 copy of the 38 pages is frozen in the GitHub repository; re-crawl today and compare with it.\n"
         f"!git clone -q --depth 1 {REPO} week3_copy\n"
         "!cd week3_copy && {sys.executable} eval/measure_drift.py"),
    code("drift = pd.read_csv('week3_copy/results/week9_drift_pages.csv')\n"
         "drift[drift.status == 'text changed'][['title', 'similarity', 'words_removed', 'words_added',\n"
         "                                       'old_public_updated_at', 'new_public_updated_at']]"),
    code("print(open('week3_copy/results/week9_drift_diff.txt').read()[:2500])"),

    md("## 7. Grounded vs ungrounded on the full gold set (T37) (week 9)"),
    wf("eval/evaluate_week7.py"),
    wf("eval/evaluate_week9.py"),
    md("### 7.1 The same question with and without the official pages"),
    code("from evaluate_week7 import answer_text\n\n"
         "def compare(question):\n"
         "    g = bot.ask(question)\n"
         "    print('QUESTION:', question)\n"
         "    print('\\nGROUNDED (official pages):\\n' + g['answer'])\n"
         "    for s in g['sources']:\n"
         "        print(f\"  [{s['n']}] {s['title']} - {s['url']}\")\n"
         "    print('\\nUNGROUNDED (model only):\\n' + answer_text(bot.generator.answer_ungrounded(question, g['lang'])))\n\n"
         "compare('Can I be fined for taking my child on holiday during term time?')"),
    code("compare('How much is the immigration health surcharge for students?')"),
    code("compare('What is the minimum wage for someone aged 21?')"),
    md("### 7.2 Number checks on a sample: 8 topics x 5 languages, both conditions"),
    code("import evaluate_week9 as w9\n\n"
         "sample = w9.calibration_questions()\n"
         f"sample = sample[sample.qid.isin({SAMPLE!r})]\n"
         "rows, t0 = [], time.time()\n"
         "for r in sample.itertuples():\n"
         "    g = bot.ask(r.question, lang=r.lang)\n"
         "    u = bot.generator.answer_ungrounded(r.question, r.lang)\n"
         "    common = {'qid': r.qid, 'lang': r.lang, 'answerable': r.answerable, 'question': r.question}\n"
         "    rows += [{**common, 'condition': 'grounded', 'refused': g['refused'], 'answer': g['answer']},\n"
         "             {**common, 'condition': 'ungrounded', 'refused': False, 'answer': u}]\n"
         "s = w9.add_number_checks(pd.DataFrame(rows), gold)\n"
         "print(len(s), 'answers in', round((time.time() - t0) / 60, 1), 'min\\n')\n"
         "pd.DataFrame({c: {\n"
         "    'unanswerable questions refused': s[(s.condition == c) & ~s.answerable].refused.mean(),\n"
         "    'answerable questions refused': s[(s.condition == c) & s.answerable].refused.mean(),\n"
         "    'all key numbers present': s[s.condition == c].key_numbers_all.dropna().astype(float).mean(),\n"
         "    'number not in the 38 pages': s[s.condition == c].unknown_number.dropna().astype(float).mean(),\n"
         "} for c in ['grounded', 'ungrounded']}).round(2)"),
    code("s[s.unknown_number == True][['qid', 'lang', 'condition', 'answer']].head(8)"),
    md("### 7.3 Full results: all 1,000 answers (100 topics x 5 languages x 2 conditions, laptop run)"),
    code(f'by = pd.read_csv(io.StringIO("""\\\n{FULL}\n"""))\n'
         "full = by[(by.split == 'ALL') & (by.lang == 'ALL')].set_index('condition')\n"
         "full[['n_answerable', 'answerable_refused', 'n_unanswerable', 'unanswerable_refused', 'cited', 'cites_answer',\n"
         "      'lang_ok', 'key_numbers_all', 'key_numbers_any', 'unknown_number', 'words', 'flesch_reading_ease']].T"),
    code("per_lang = by[(by.split == 'ALL') & (by.lang != 'ALL')].set_index(['condition', 'lang'])\n"
         "fig, axes = plt.subplots(1, 2, figsize=(11, 3.6))\n"
         "for ax, col, title in [(axes[0], 'key_numbers_all', 'Key numbers all present'),\n"
         "                       (axes[1], 'unknown_number', 'Answer has a number not in the 38 pages')]:\n"
         "    w = 0.38\n"
         "    for i, cond in enumerate(['grounded', 'ungrounded']):\n"
         "        vals = [per_lang.loc[(cond, l), col] for l in LANGS]\n"
         "        xs = [x + (i - 0.5) * w for x in range(len(LANGS))]\n"
         "        ax.bar(xs, vals, width=w - 0.02, color=COLOURS[cond], label=cond)\n"
         "        for x, v in zip(xs, vals):\n"
         "            ax.text(x, v + 0.01, f'{v:.0%}', ha='center', va='bottom', fontsize=8, color='#333')\n"
         "    ax.set_xticks(range(len(LANGS)), LANGS); ax.set_ylim(0, 1.08); ax.set_title(title, fontsize=10)\n"
         "    ax.yaxis.set_major_formatter(lambda v, _: f'{v:.0%}')\n"
         + BARS +
         "axes[0].legend(frameon=False, loc='upper right')\n"
         "plt.tight_layout(); plt.show()"),
    code("pd.read_excel('week3_copy/eval/scoring_full.xlsx', sheet_name='rater 1').head()"),
    md("### 7.4 Ungrounded baseline on all 200 calibration questions (about 20 minutes)"),
    code("ung = w9.run_ungrounded(w9.calibration_questions(), gen=bot.generator)\n"
         "ung = w9.add_number_checks(ung, gold)\n"
         "a = ung[ung.answerable]\n"
         "print('answers:', len(ung), '| answer in question language:', round(ung.lang_ok.mean(), 3))\n"
         "print('key numbers all present:', round(a.key_numbers_all.dropna().astype(float).mean(), 3))\n"
         "print('number not in the 38 pages:', round(ung.unknown_number.astype(float).mean(), 3))\n"
         "ung.groupby('lang')[['lang_ok', 'words']].mean().round(2)"),
    code("from google.colab import files\nfiles.download('results/week9_ungrounded_calibration.csv')"),

    md("## 8. User study materials (T38) (week 9)"),
    wf("eval/study_tasks.csv"),
    wf("eval/analyse_study.py"),
    code("!cd week3_copy && {sys.executable} eval/analyse_study.py --check"),
    code("pd.read_csv('eval/study_tasks.csv')[['task', 'domain', 'scenario', 'comprehension_question', 'answer_key']]"),
]

WEEK9 = [
    md("# Week 9: live timing, content drift, grounded vs ungrounded, user study materials\n\n"
       "Runtime > Change runtime type > **T4 GPU**, then Runtime > **Run all** (about 35 minutes; the last cell of section 4 "
       "takes about 20 of them and can be skipped).\n\n"
       "| Section | Task |\n|---|---|\n"
       "| 1 | Tests (34, including the week 9 ones) |\n"
       "| 2 | T35a live timing through the web server |\n"
       "| 3 | T39 content drift since the week 3 crawl |\n"
       "| 4 | T37 grounded vs ungrounded on the full gold set |\n"
       "| 5 | T38 user study materials |\n\n"
       "Weeks 3-8 (pages, search, answers, web page) are in `full_project_colab.ipynb`."),
    code("%pip install -q -U transformers sentence-transformers faiss-cpu rank-bm25 lingua-language-detector "
         "sentencepiece textstat openpyxl"),
    code("# Weeks 3-8: project code and the frozen week 3 copy of the 38 pages\n"
         f"!git clone -q --depth 1 {REPO}\n"
         "%cd multilingual-civic-assistant"),
    code("import os, warnings\n"
         "os.environ.update(TRANSFORMERS_VERBOSITY='error', HF_HUB_DISABLE_PROGRESS_BARS='1', TOKENIZERS_PARALLELISM='false')\n"
         "warnings.filterwarnings('ignore')\n"
         "import transformers\ntransformers.utils.logging.disable_progress_bar()\n"
         "import sys, io, time, pathlib, subprocess\nimport pandas as pd\nimport matplotlib.pyplot as plt\nimport torch\n\n"
         "ROOT = pathlib.Path.cwd()\nsys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'eval')]\n"
         "pd.set_option('display.max_colwidth', 120)\n"
         f"COLOURS = {COLOURS!r}\nLANGS = ['en', 'pl', 'ro', 'ar', 'ur']\n"
         "print('device:', 'cuda' if torch.cuda.is_available() else 'mps' if torch.backends.mps.is_available() else 'cpu')"),

    md("## 1. Tests"),
    code("r = subprocess.run([sys.executable, '-m', 'unittest', 'discover', '-s', 'tests'], capture_output=True, text=True)\n"
         "print('\\n'.join(r.stderr.strip().splitlines()[-3:]))"),

    md("## 2. Live timing through the web server (T35a)"),
    wf("eval/time_live.py"),
    code('import threading, app\n'
         'from assistant import Assistant\n'
         'from google.colab import output\n'
         '\n'
         "if 'bot' not in globals():        # load the models only once\n"
         '    t0 = time.time()\n'
         '    bot = Assistant()\n'
         "    print(f'models loaded in {time.time() - t0:.0f} s')\n"
         '\n'
         "if 'server' not in globals():     # start the web server only once\n"
         '    backend = app.Backend(lambda: bot).start()\n'
         "    server = app.make_server(backend, '127.0.0.1', 8000)\n"
         '    threading.Thread(target=server.serve_forever, daemon=True).start()\n'
         '\n'
         'output.serve_kernel_port_as_window(8000)  # click the link: the page opens in a new tab\n'
         '# (not inside the notebook: the page forbids being framed by another site, for safety)'),
    code("!{sys.executable} eval/time_live.py --url http://127.0.0.1:8000"),
    code("live = pd.read_csv('results/week9_live_timing.csv')\n"
         "answered = live[~live.refused].groupby('lang').round_trip_seconds.median().reindex(LANGS)\n"
         "fig, ax = plt.subplots(figsize=(8, 3.2))\n"
         "ax.bar(LANGS, answered.values, color='#2a78d6', width=0.6)\n"
         "for x, v in enumerate(answered.values):\n"
         "    ax.text(x, v + 0.2, f'{v:.1f} s', ha='center', fontsize=9)\n"
         "ax.set_title('Median seconds per answer, by language (through the web server)', fontsize=10)\n"
         + BARS.replace("    ", "", 1) +
         "plt.tight_layout(); plt.show()\n"
         "live[['qid', 'lang', 'detected', 'refused', 'cited', 'health_note', 'round_trip_seconds']]"),

    md("## 3. Content drift since the week 3 crawl (T39)"),
    wf("eval/measure_drift.py"),
    wf("tests/test_drift.py"),
    code("!{sys.executable} eval/measure_drift.py"),
    code("drift = pd.read_csv('results/week9_drift_pages.csv')\n"
         "drift[drift.status == 'text changed'][['title', 'similarity', 'words_removed', 'words_added',\n"
         "                                       'old_public_updated_at', 'new_public_updated_at']]"),
    code("print(open('results/week9_drift_diff.txt').read()[:2500])"),

    md("## 4. Grounded vs ungrounded on the full gold set (T37)"),
    wf("eval/evaluate_week9.py"),
    code("from evaluate_week7 import answer_text\n\n"
         "def compare(question):\n"
         "    g = bot.ask(question)\n"
         "    print('QUESTION:', question)\n"
         "    print('\\nGROUNDED (official pages):\\n' + g['answer'])\n"
         "    for s in g['sources']:\n"
         "        print(f\"  [{s['n']}] {s['title']} - {s['url']}\")\n"
         "    print('\\nUNGROUNDED (model only):\\n' + answer_text(bot.generator.answer_ungrounded(question, g['lang'])))\n"
         "    print('\\n' + '-' * 100 + '\\n')\n\n"
         "compare('Can I be fined for taking my child on holiday during term time?')\n"
         "compare('How much is the immigration health surcharge for students?')\n"
         "compare('What is the minimum wage for someone aged 21?')"),
    code("import evaluate_week9 as w9\n\n"
         "gold = pd.read_csv('eval/gold_set.csv')\n"
         "sample = w9.calibration_questions()\n"
         f"sample = sample[sample.qid.isin({SAMPLE!r})]\n"
         "rows, t0 = [], time.time()\n"
         "for r in sample.itertuples():\n"
         "    g = bot.ask(r.question, lang=r.lang)\n"
         "    u = bot.generator.answer_ungrounded(r.question, r.lang)\n"
         "    common = {'qid': r.qid, 'lang': r.lang, 'answerable': r.answerable, 'question': r.question}\n"
         "    rows += [{**common, 'condition': 'grounded', 'refused': g['refused'], 'answer': g['answer']},\n"
         "             {**common, 'condition': 'ungrounded', 'refused': False, 'answer': u}]\n"
         "s = w9.add_number_checks(pd.DataFrame(rows), gold)\n"
         "print(len(s), 'answers (8 topics x 5 languages x 2 conditions) in', round((time.time() - t0) / 60, 1), 'min\\n')\n"
         "pd.DataFrame({c: {\n"
         "    'unanswerable questions refused': s[(s.condition == c) & ~s.answerable].refused.mean(),\n"
         "    'answerable questions refused': s[(s.condition == c) & s.answerable].refused.mean(),\n"
         "    'all key numbers present': s[s.condition == c].key_numbers_all.dropna().astype(float).mean(),\n"
         "    'number not in the 38 pages': s[s.condition == c].unknown_number.dropna().astype(float).mean(),\n"
         "} for c in ['grounded', 'ungrounded']}).round(2)"),
    code("s[s.unknown_number == True][['qid', 'lang', 'condition', 'answer']].head(8)"),
    code(f'# Full gold set: 1,000 answers (100 topics x 5 languages x 2 conditions), laptop run\n'
         f'by = pd.read_csv(io.StringIO("""\\\n{FULL}\n"""))\n'
         "full = by[(by.split == 'ALL') & (by.lang == 'ALL')].set_index('condition')\n"
         "full[['n_answerable', 'answerable_refused', 'n_unanswerable', 'unanswerable_refused', 'cited', 'cites_answer',\n"
         "      'lang_ok', 'key_numbers_all', 'key_numbers_any', 'unknown_number', 'words', 'flesch_reading_ease']].T"),
    code("per_lang = by[(by.split == 'ALL') & (by.lang != 'ALL')].set_index(['condition', 'lang'])\n"
         "fig, axes = plt.subplots(1, 2, figsize=(11, 3.6))\n"
         "for ax, col, title in [(axes[0], 'key_numbers_all', 'Key numbers all present'),\n"
         "                       (axes[1], 'unknown_number', 'Answer has a number not in the 38 pages')]:\n"
         "    w = 0.38\n"
         "    for i, cond in enumerate(['grounded', 'ungrounded']):\n"
         "        vals = [per_lang.loc[(cond, l), col] for l in LANGS]\n"
         "        xs = [x + (i - 0.5) * w for x in range(len(LANGS))]\n"
         "        ax.bar(xs, vals, width=w - 0.02, color=COLOURS[cond], label=cond)\n"
         "        for x, v in zip(xs, vals):\n"
         "            ax.text(x, v + 0.01, f'{v:.0%}', ha='center', va='bottom', fontsize=8, color='#333')\n"
         "    ax.set_xticks(range(len(LANGS)), LANGS); ax.set_ylim(0, 1.08); ax.set_title(title, fontsize=10)\n"
         "    ax.yaxis.set_major_formatter(lambda v, _: f'{v:.0%}')\n"
         + BARS +
         "axes[0].legend(frameon=False, loc='upper right')\n"
         "plt.tight_layout(); plt.show()"),
    code("# Blinded hand-scoring sheet: 170 English items, condition hidden\n"
         "pd.read_excel('eval/scoring_full.xlsx', sheet_name='rater 1').head()"),
    code("# Ungrounded baseline on all 200 calibration questions (about 20 minutes)\n"
         "ung = w9.add_number_checks(w9.run_ungrounded(w9.calibration_questions(), gen=bot.generator), gold)\n"
         "a = ung[ung.answerable]\n"
         "print('answers:', len(ung), '| answer in question language:', round(ung.lang_ok.mean(), 3))\n"
         "print('key numbers all present:', round(a.key_numbers_all.dropna().astype(float).mean(), 3))\n"
         "print('number not in the 38 pages:', round(ung.unknown_number.astype(float).mean(), 3))\n"
         "ung.groupby('lang')[['lang_ok', 'words']].mean().round(2)"),

    md("## 5. User study materials (T38)"),
    wf("eval/study_tasks.csv"),
    wf("eval/analyse_study.py"),
    code("!{sys.executable} eval/analyse_study.py --check"),
    code("pd.read_csv('eval/study_tasks.csv')[['task', 'domain', 'scenario', 'comprehension_question', 'answer_key']]"),
]

meta = {"kernelspec": {"name": "python3", "display_name": "Python 3", "language": "python"}}
LOCAL = LOCAL_HEAD + TESTS + LOCAL_BODY
COLAB_META = {"colab": {"provenance": []}, "accelerator": "GPU"}
for name, cells, extra in [("week09_evaluation.ipynb", LOCAL, {}),
                           ("week09_colab.ipynb", WEEK9, COLAB_META),
                           ("full_project_colab.ipynb", FULL_PROJECT, COLAB_META)]:
    out = [(md if c.cell_type == "markdown" else code)(c.source) for c in cells]
    nbf.write(nbf.v4.new_notebook(cells=out, metadata={**meta, **extra}), pathlib.Path(__file__).with_name(name))
    print("wrote", name, len(out), "cells")
