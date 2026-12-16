# Architecture (Week 2, updated Week 8)

```
            offline (weeks 3-4)                                   online, per question (weeks 5-8)
 GOV.UK Content API ─┐                                 user question (pl / ro / ar / ur / en)
 NHS.uk HTML ────────┼─> ingest.py ─> pages.jsonl              │
                     │   (raw snapshot + dates)                ├─> language ID            (wk 5)
                     │                                         ├─> [optional] translate to English (wk 5, NLLB)
                     └─> chunk.py ─> chunks.csv                ├─> embed query ─> FAISS top-k ─> England filter (wk 5)
                         (section-aware)                       ├─> fuse + rerank (bge-reranker-v2-m3) -> top 3 (wk 5)
                              │                                ├─> refusal 1: top reranker score < 0.0052 (wk 6)
                              └─> embed (e5-base) ─> FAISS ────┤─> refusal 2: yes/no "do the passages answer it?" (wk 6)
                                                               ├─> LLM answers in the user's language, cites [n] (wk 6)
                                                               ├─> refusal 3: LLM writes NO_ANSWER (wk 6)
                                                               ├─> source cards from the corpus + NHS 111/999 note (wk 6)
                                                               └─> web page: picker, RTL, citations -> cards (wk 8)
```

| Component | Choice | Licence | Status |
|---|---|---|---|
| Ingestion | `requests` + `beautifulsoup4`; GOV.UK Content API (`/api/content/<path>`) | - | done |
| Chunking | Own code: one chunk per h2/h3 section, 40-200 words, 40-word overlap | - | done |
| Embeddings | `intfloat/multilingual-e5-base` (main), `paraphrase-multilingual-MiniLM-L12-v2` (comparison) | MIT / Apache-2.0 | done |
| Vector index | FAISS `IndexFlatIP` on normalised vectors (exact cosine search; corpus is small) | MIT | done |
| Lexical baseline | `rank_bm25` BM25Okapi | Apache-2.0 | done |
| Language ID | `lingua-language-detector`, restricted to en/pl/ro/ar/ur | Apache-2.0 | done (week 5) |
| Translation | `facebook/nllb-200-distilled-600M`, sentence by sentence | CC-BY-NC-4.0 | done (week 5) |
| Nation filter | Heading-based nation tag per chunk; England / UK-wide only | - | done (week 5) |
| Fusion | Reciprocal rank fusion of original-language and translated searches (k = 60) | - | done (week 5) |
| Reranker | `BAAI/bge-reranker-v2-m3` cross-encoder on top 20 | Apache-2.0 | done (week 5) |
| Generation | `Qwen/Qwen3.5-4B`, run locally (thinking off, greedy decoding); answers written directly in the user's language | Apache-2.0 | done (week 6) |
| Refusal | Reranker-score threshold + separate yes/no answerability call + NO_ANSWER | - | done (week 6) |
| Front-end | `src/app.py` (Python `http.server`, local only) + plain HTML/CSS/JS in `web/`; no framework, no web fonts, CSP `default-src 'self'` | - | done (week 8) |

FAISS is a vector index library rather than a database server. At 435 chunks an exact flat index is fast
enough; a vector database (e.g. Chroma, Qdrant) would only be needed for a much larger or frequently
updated corpus. This is a deliberate choice to explain in the method chapter.
