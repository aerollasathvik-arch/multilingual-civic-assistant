# User study protocol (T38): draft for the ethics application

**Status:** draft. No participant may be contacted until ethics approval (T33) is confirmed in writing. The
supervisor should review this protocol, the information sheet and the questionnaire before submission.

## Aim
Find out whether adults whose first language is Polish, Romanian, Arabic, Urdu or English can use the assistant to
find and understand official information on health, housing and schools in England:
- Do they understand the answers correctly?
- Do they notice and use the links to the official pages?
- Do they trust the answers too much, or too little?

The study is small and exploratory. Results are reported as descriptive statistics and themes, not general claims.

## Participants
- **Who:** adults (18+) living in England whose first language is one of the five languages.
- **How many:** target 2–3 per language (10–15 in total).
- **Excluded:** anyone who works on the project; anyone who would need the assistant for a real problem during the
  session (they are given the official links and local advice services instead).
- **Recruitment:** through the university and community contacts approved in the ethics application. No payment
  unless the ethics application allows it.

## Materials
| Item | File |
|---|---|
| Participant information sheet and consent form | `docs/user-study/participant-information.md` |
| Seven set tasks with comprehension questions and answer keys | `eval/study_tasks.csv` |
| Questionnaire (System Usability Scale + five trust items + two open questions) | `docs/user-study/questionnaire.md` |
| Record workbook (participant codes only) | `eval/study_record.xlsx` |
| Analysis | `eval/analyse_study.py` |

Translations of the information sheet, tasks and questionnaire into Polish, Romanian, Arabic and Urdu must be checked
by a native speaker before use (added to T22).

## Set-up (before each session)
1. On the study laptop, close other heavy programs (in week 8 a virtual machine slowed answers from about 10 s to
   minutes). Start the assistant with `.venv/bin/python src/app.py` and wait for "assistant ready".
2. Run `.venv/bin/python eval/analyse_study.py --check` once before the first session. It confirms every answer
   key is still on its official page.
3. Open `http://127.0.0.1:8000/?lang=<code>` in the participant's language, for example `/?lang=ar`.
4. Clear the browser history of earlier answers by reloading the page.

In the week 9 live timing on this laptop (`results/week9_live_timing.csv`), answers took a median of 9.2 s and
at most 19.8 s, and refusals took 1.1 s. The models loaded in 33 s.

## Session (about 45 minutes)
| Step | Time | What happens |
|---|---|---|
| 1 | 5 min | Welcome. Read the information sheet in the chosen language and answer questions. The participant signs the consent form. They are given a participant code (P01, P02, …). |
| 2 | 3 min | Practice: the participant asks one example question from the page (not scored). |
| 3 | 25 min | Tasks T1–T7, in a rotated order (see below). For each task: read the scenario, use the assistant in any way (several questions allowed), then answer the two comprehension questions on paper or a form without looking back at the screen, and rate confidence from 1 to 5. Up to 5 minutes per task. |
| 4 | 7 min | Questionnaire. |
| 5 | 5 min | Short talk: what was confusing, what would make them trust it more. Debrief: this is a research prototype; for real problems, use the official pages, NHS 111/999, or Citizens Advice. |

**Task order:**
- Rotate the start task by participant number (P01 starts at T1, P02 at T2, and so on), so that learning effects
  spread over tasks.
- T7 (out of scope) stays in its rotated place. Participants are not told that one task cannot be answered.

**Researcher records per task (in `eval/study_record.xlsx`):**
- time on task in seconds;
- completed (yes / partly / no);
- how many questions were typed;
- whether an official link was opened;
- confidence;
- each comprehension answer, scored correct / incorrect / don't know against `eval/study_tasks.csv`.

## Data protection
- **No names in the data.** The consent forms are kept separately from the record workbook.
- **Questions are not recorded.** The text a participant types is not written down, and the server does not log
  it (`src/app.py`). The count of questions is recorded.
- **No outside services.** Everything runs on the laptop, and nothing is sent to an outside service.
- **Withdrawal:** a participant can withdraw during the session, or afterwards up to the date given on the
  information sheet. Their row is then deleted.

## Safety
- **Set scenarios only.** Participants use the set scenarios, not their own situation.
- **If a participant raises a real problem:**
  - stop the task;
  - give them the official page, plus Citizens Advice, Shelter or NHS 111 as fits;
  - do not give advice.
- **Health answers** always show the NHS 111/999 note, also for answers without citation markers (fixed in week 9).

## Known limitations to report
- The sample is small and self-selected, so the results cannot be generalised.
- The tasks are set scenarios: real questions are messier.
- One laptop, so there is no test on phones (a reflow check at 320 px was done in week 8).
- The participants' comprehension depends on the checked translations of the tasks.
