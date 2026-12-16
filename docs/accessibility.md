# Accessibility pass (Week 8, task T35)

Target: WCAG 2.2 level AA basics for the web prototype (`web/`, served by `src/app.py`).
Checked on 19 Nov 2026 in Chrome (headless) at 1280 px and 390 px wide, in all five interface languages.

## How it was checked
| Check | Tool | Result |
|---|---|---|
| Automated WCAG 2.0/2.1/2.2 A and AA rules + best practice | axe-core 4.10.2, run in the page in 6 states: start, empty-question error, cited answer (en), answer (ar, phone), answer (ur, phone), refusal (pl, phone) | **0 violations** in every state (43-47 rules passed). axe marks colour contrast "needs review" because of the spinner and focus halo; contrast is checked by the test below instead. |
| Colour contrast of every colour pair in `web/style.css` | `tests/test_web.py` (WCAG relative-luminance formula) | Text: lowest 6.54:1 (error red), required 4.5:1. Borders and focus: lowest 4.83:1 (example button border), required 3:1. |
| Reflow at 320 CSS px (= 1280 px screen at 400% zoom) | Chrome, en and ur with an answer showing | No horizontal scrolling (page width 320 = window width). |
| Keyboard order | Tab from the top of the page | Skip link > language > question > Ask > three example questions. After an answer, focus moves to the "Answer" heading; a citation link moves focus to its source card. |
| Form errors | Empty question submitted | Message shown above the box, box marked `aria-invalid`, message linked with `aria-describedby`, focus returned to the box. |
| Language of page and of parts | DOM after switching language | `<html lang dir>` follows the picker; the answer block has the answer's own `lang`/`dir` (an Arabic answer is right-to-left in an English interface); English page titles and URLs inside an Arabic or Urdu page are marked `lang="en" dir="ltr"`. |
| Translations complete | `tests/test_web.py` | Every interface string exists in all five languages with the same placeholders. |

## WCAG 2.2 AA success criteria covered
| Criterion | How the page meets it |
|---|---|
| 1.3.1 Info and relationships | Real headings (one `h1`), `header`/`main`/`footer`, labels tied to the box and the picker, sources as an ordered list, dates as a description list. |
| 1.4.3 / 1.4.11 Contrast | See the contrast test above. |
| 1.4.4 / 1.4.10 Resize and reflow | Sizes in rem; one-column layout under 30 rem; zoom not blocked in the viewport tag. |
| 1.4.12 Text spacing | No fixed heights on text; Urdu gets line height 2.1 for Nastaliq. |
| 2.1.1 Keyboard | Everything is a native link, button, select or textarea. Ctrl/Cmd+Enter also sends the question. |
| 2.4.1 Bypass blocks | Skip link to the question box. |
| 2.4.2 Page titled | Title is translated and changes to "Answer - ..." when an answer is shown. |
| 2.4.3 Focus order / 2.4.7 Focus visible / 2.4.11 Focus not obscured | Black ring plus yellow halo on every control, visible on white, grey and dark blue; nothing sticky covers focused items. |
| 2.5.8 Target size (minimum) | Buttons, examples and the picker are at least 44 px tall (minimum 24 px). Citation links `[1]` are inline in text (exception). |
| 3.1.1 / 3.1.2 Language of page and parts | See above. |
| 3.2.6 Consistent help | NHS 111 / 999 line in the footer in the same place in every language. |
| 3.3.1 / 3.3.2 Error identification, labels | Visible label and hint, error message in words. |
| 4.1.3 Status messages | "Searching..." and "starting" messages in a `role="status"` live region; nothing is announced by moving focus except the finished answer. |

Also: animation stops under `prefers-reduced-motion`; borders stay visible in Windows high-contrast mode
(`forced-colors`); links that open a new tab say so to screen readers in the interface language.

## Not yet checked (needs a person)
- **Screen readers.** VoiceOver (macOS / iOS) and NVDA (Windows), especially reading Arabic and Urdu answers and the
  `[n]` citation links. Automated tools cannot judge whether the reading order sounds right.
- **Real phones.** The 390 px checks were in an emulated browser.
- **Plain-language interface text.** The interface strings in `web/i18n.json` are author-written and are added to the
  native-speaker check (T22), together with the refusal and health messages.
- **Urdu fonts.** Nastaliq is used when the computer has it (macOS, recent Windows); otherwise the page falls back to
  Naskh. No web font is downloaded, so that nothing is fetched from outside the machine.

## Re-running the checks
```bash
.venv/bin/python -m unittest discover -s tests   # contrast, translations, labels, server behaviour
```
The axe-core run drives Chrome through the DevTools protocol; it is a development check and is not part of the
repository's requirements.
