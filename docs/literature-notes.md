# Literature notes (Week 2)

Every arXiv entry below was checked against the arXiv API (28 Oct and 2 Nov 2026; Cormack et al. via Crossref) (title, first author, year).
Use the published venue version when one exists.

| Topic | Reference | Why it matters here |
|---|---|---|
| RAG | Lewis, P. et al. (2020) *Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks*. arXiv:2005.11401 (NeurIPS 2020) | Original RAG formulation: retrieve passages, condition generation on them. |
| RAG survey | Gao, Y. et al. (2023) *Retrieval-Augmented Generation for Large Language Models: A Survey*. arXiv:2312.10997 | Taxonomy (naive / advanced / modular RAG), chunking, reranking, evaluation. |
| RAG evaluation | Es, S. et al. (2023) *Ragas: Automated Evaluation of Retrieval Augmented Generation*. arXiv:2309.15217 | Faithfulness and answer relevance metrics; candidate automated judge alongside human scoring. |
| Sentence embeddings | Reimers, N. & Gurevych, I. (2019) *Sentence-BERT*. arXiv:1908.10084 | Basis of the sentence-transformers library used for dense retrieval. |
| Multilingual embeddings | Reimers, N. & Gurevych, I. (2020) *Making Monolingual Sentence Embeddings Multilingual using Knowledge Distillation*. arXiv:2004.09813 | Method behind `paraphrase-multilingual-MiniLM-L12-v2` (second model in week 4). |
| Multilingual embeddings | Wang, L. et al. (2024) *Multilingual E5 Text Embeddings: A Technical Report*. arXiv:2402.05672 | `multilingual-e5-base`, the main retriever; explains the `query:` / `passage:` prefixes. |
| Embedding training | Wang, L. et al. (2022) *Text Embeddings by Weakly-Supervised Contrastive Pre-training*. arXiv:2212.03533 | The E5 training approach. |
| Vector search | Johnson, J., Douze, M. & Jégou, H. (2017) *Billion-scale similarity search with GPUs*. arXiv:1702.08734 | FAISS, the vector index. |
| Machine translation | NLLB Team (2022) *No Language Left Behind: Scaling Human-Centered Machine Translation*. arXiv:2207.04672 | NLLB-200, candidate translation layer (licence CC-BY-NC-4.0: research use only). |
| Reranking model | Chen, J. et al. (2024) *M3-Embedding: Multi-Linguality, Multi-Functionality, Multi-Granularity Text Embeddings Through Self-Knowledge Distillation*. arXiv:2402.03216 | BGE-M3 family; basis of the bge-reranker-v2-m3 cross-encoder used in week 5. |
| Rank fusion | Cormack, G.V., Clarke, C.L.A. & Buettcher, S. (2009) *Reciprocal rank fusion outperforms Condorcet and individual rank learning methods*. SIGIR '09. doi:10.1145/1571941.1572114 | RRF (k = 60) used to combine original-language and translated searches. |
| Answer generation | Qwen Team (2026) *Qwen3.5: Towards Native Multimodal Agents*. https://qwen.ai/blog?id=qwen3.5 ; model card https://huggingface.co/Qwen/Qwen3.5-4B (Apache-2.0) | Qwen3.5-4B, the LLM chosen in week 6; the card states support for 201 languages and dialects. |
| Rater agreement | Cohen, J. (1960) 'A coefficient of agreement for nominal scales'. *Educational and Psychological Measurement* 20(1), pp. 37–46 | Cohen's kappa, used for agreement between the two raters of the week 7 scoring sheet. |
| Readability | Kincaid, J.P., Fishburne, R.P., Rogers, R.L. & Chissom, B.S. (1975) *Derivation of New Readability Formulas … for Navy Enlisted Personnel*. Research Branch Report 8-75, Naval Technical Training Command | Flesch–Kincaid grade level; with Flesch Reading Ease, the English readability measure chosen in week 7. |
| Lexical retrieval | Robertson, S. & Zaragoza, H. (2009) *The Probabilistic Relevance Framework: BM25 and Beyond*. Foundations and Trends in Information Retrieval 3(4) | BM25 baseline in week 4. |

Gaps still to read for the literature review chapter (week 11): hallucination surveys, plain-language /
readability research for public information, studies of chatbots in public services, and work on
language barriers to UK health and housing services.
