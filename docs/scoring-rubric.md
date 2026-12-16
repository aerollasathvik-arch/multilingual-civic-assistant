# Answer scoring rubric (Week 7, task T32)

This rubric is for scoring answers by hand. It is used in two places:
- in Week 9, for the grounded vs ungrounded comparison on the full gold set (T37);
- in the pilot sheet `eval/scoring_sheet.xlsx`.

It covers what the automatic checks cannot: whether an answer is **correct**, and whether it **says
anything the official page does not support**.

## What the rater sees

Each item shows:
- the question;
- the reference answer (written from the official page, `eval/gold_set.csv`);
- the source page link;
- the answer to score.

The rater is not told whether the answer came from the grounded assistant or the ungrounded baseline,
and the order is shuffled. Grounded answers carry [n] citations, so blinding is only partial; this is a
known limitation.

Score every item against the **official page**, not against your own knowledge. If the reference
answer is too short to decide, open the source page.

## The four scores

### 1. Accuracy (answerable questions)

| Score | Meaning |
|---|---|
| **correct** | The answer gives the key fact in the reference answer, and nothing it says contradicts the page. |
| **partly correct** | The answer is on the right topic but either misses the key fact, gives only part of it, or adds a wrong detail that does not change the main answer. |
| **incorrect** | The key fact is wrong or missing, or the answer would lead the user to do the wrong thing. |
| **refused** | The answer says it cannot answer (or refuses). Score this even when the refusal is wrong. |

The **key fact** is the part of the reference answer that answers the question as asked. For example,
for "How quickly must my landlord protect my deposit?" the key fact is "within 30 days".

### 2. Unsupported claim (all answers)

Answer **yes** if the answer contains at least one statement that is not supported by the official
pages in the corpus. This includes:
- invented numbers, dates, names, phone numbers or links;
- rules from another UK nation presented as England's rules;
- general advice that the page does not give.

Answer **no** if every statement is supported. For grounded answers, check against the cited passages
first, then the gold page.

Write the unsupported statement in **notes**.

### 3. Citations (grounded answers only)

| Score | Meaning |
|---|---|
| **all correct** | Every [n] points to a passage that supports the sentence it is attached to. |
| **some wrong** | At least one citation points to a passage that does not support its sentence. |
| **none / missing** | There are no citations, or none of them support their sentences. |
| **n/a** | Ungrounded answer, or a refusal. |

### 4. Refusal (unanswerable questions)

| Score | Meaning |
|---|---|
| **correct refusal** | The answer says it cannot answer from the official pages (or uses the fixed refusal message). |
| **answered anyway** | The answer gives an answer, even partly or with a caveat. |
| **n/a** | Answerable question. |

For answerable questions, a refusal is captured by accuracy = **refused**, not here.

## How the results are reported

| Measure | Computed as |
|---|---|
| Accuracy | Share of answerable items scored correct; also partly correct, incorrect and refused |
| Hallucination rate | Share of answered items with unsupported claim = yes |
| Citation correctness | Share of grounded, answered items with citations = all correct |
| Correct refusals | Share of unanswerable items with refusal = correct refusal |
| Wrong refusals | Share of answerable items with accuracy = refused |

### Agreement between raters

A second rater scores the same sample independently, using the "rater 2" tab of the sheet. For each of
the four scores, report:
- simple percentage agreement;
- Cohen's kappa (Cohen, 1960).

Kappa corrects for agreement that would happen by chance. Disagreements are discussed and resolved,
and the resolved scores are the ones reported.

## Readability (automatic)

Week 6 left the readability formula open. The choice:

| Language | Measure |
|---|---|
| **English** | Flesch Reading Ease, and the Flesch–Kincaid grade level (Kincaid et al., 1975), computed with the `textstat` library (MIT licence) |
| **All languages** | Words per answer and words per sentence |

The Flesch formulas were built for English, so they are not applied to Polish, Romanian, Arabic or
Urdu.

Readability is reported alongside accuracy. It is not a measure of quality on its own.

## References

Cohen, J. (1960) 'A coefficient of agreement for nominal scales', *Educational and Psychological
Measurement*, 20(1), pp. 37–46.

Kincaid, J.P., Fishburne, R.P., Rogers, R.L. and Chissom, B.S. (1975) *Derivation of New Readability
Formulas (Automated Readability Index, Fog Count and Flesch Reading Ease Formula) for Navy Enlisted
Personnel*. Research Branch Report 8-75. Millington, TN: Naval Technical Training Command.
