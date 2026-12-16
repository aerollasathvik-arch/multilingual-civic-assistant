# Multilingual civic assistant

MSc research prototype: a retrieval-augmented assistant that answers health, housing and schooling
questions in Polish, Romanian, Arabic, Urdu and English, using only official GOV.UK and NHS.uk pages,
with citations.

## Run
```bash
uv venv --python 3.12 .venv && uv pip install --python .venv/bin/python -r requirements.txt
.venv/bin/python src/ingest.py              # crawl 38 official pages -> data/processed/pages.jsonl
.venv/bin/python src/chunk.py               # section-aware chunks   -> data/processed/chunks.csv
.venv/bin/python eval/build_queries.py      # 150-query test set     -> eval/queries.csv
.venv/bin/python eval/evaluate_retrieval.py # week 4 experiment      -> results/retrieval_*.csv
.venv/bin/python eval/evaluate_week5.py     # week 5 experiment      -> results/week5_*.csv
.venv/bin/python eval/build_unanswerable.py # 50 unanswerable questions -> eval/unanswerable.csv
.venv/bin/python eval/evaluate_week6.py     # week 6 answers (Qwen3.5-4B, ~2.5 h) -> results/week6_*.csv
.venv/bin/python eval/build_gold_set.py     # 100-topic gold set     -> eval/gold_set.csv, eval/heldout_*.csv
.venv/bin/python eval/evaluate_week7.py     # held-out check + ungrounded baseline (~3 h) -> results/week7_*.csv, eval/scoring_sheet.xlsx
.venv/bin/python docs/build_plan.py         # 12-week plan           -> docs/project-plan.xlsx
.venv/bin/python src/app.py                 # week 8 web app         -> http://127.0.0.1:8000 (models load in ~1.5 min)
.venv/bin/python -m unittest discover -s tests  # server, translations, contrast, drift (no models needed)
.venv/bin/python eval/time_live.py          # week 9 live timing through the web app -> results/week9_live_timing.csv
.venv/bin/python eval/measure_drift.py      # week 9 re-crawl + content drift -> data/recrawl/<date>/, results/week9_drift_*
.venv/bin/python eval/evaluate_week9.py     # full gold set, both conditions (~20 min) -> results/week9_*.csv, eval/scoring_full.xlsx
.venv/bin/python eval/score_answers.py      # hand scores -> accuracy, hallucination, kappa -> results/week9_scores.csv
.venv/bin/python eval/analyse_study.py --check  # user study answer keys still on their pages (T38)
```
Ask a question from Python:
```python
import sys; sys.path.insert(0, "src")
import torch
from assistant import Assistant
print(Assistant().ask("Jak zarejestrować się u lekarza rodzinnego?")["answer"])
```
Notebooks: `notebooks/week04_retrieval.ipynb`, `week05_pipeline.ipynb`, `week06_answers.ipynb`, `week07_evaluation.ipynb`, `week08_frontend.ipynb`, `week09_evaluation.ipynb`;
self-contained Google Colab versions `week04_colab.ipynb` to `week09_colab.ipynb` (upload to Colab and Run all).
Hand scoring: `docs/scoring-rubric.md` with the blinded sheets `eval/scoring_sheet.xlsx` (pilot, two raters) and `eval/scoring_full.xlsx` (rest of the gold set).
User study (after ethics approval): `docs/user-study/`, `eval/study_tasks.csv`, `eval/study_record.xlsx`.
Web app: local only (127.0.0.1, no outside requests, questions not logged); accessibility checks in `docs/accessibility.md`.

## Layout
| Path | Contents |
|---|---|
| `src/` | sources, ingestion, chunking, retrievers, language ID, translation, reranker, search pipeline, answer generation, assistant, web server (`app.py`) |
| `web/` | the web page: HTML, script, styles and interface text in five languages (`i18n.json`) |
| `tests/` | tests for the web server and page (stub assistant, no models) |
| `eval/` | test set builders (answerable and unanswerable) and the weekly experiments |
| `data/raw/` | raw API / HTML snapshots as fetched |
| `data/processed/` | pages, chunks, FAISS index |
| `results/` | experiment outputs |
| `docs/` | 12-week plan workbook, scope, evaluation plan, ethics, literature, architecture, data card, weekly reports |

Content: Crown copyright, Open Government Licence v3.0 (GOV.UK, NHS.uk).
# multilingual-civic-assistant
