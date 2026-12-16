"""Week 9 (T39): re-crawl every source page and measure how much it changed since the week 3 crawl.

The week 3 corpus (data/processed/pages.jsonl, crawled 28 Oct 2026) stays frozen: every evaluation number
uses it. The new crawl is written to data/recrawl/<date>/ and is only compared, never indexed.

What is measured
  page level    : still online; moved or withdrawn; publisher dates changed; text identical or changed;
                  words added and removed; section headings added or removed; "silent" changes
                  (text changed but the public "last updated" date did not)
  chunk level   : share of the indexed chunks whose text still appears word for word on the live page
  question level: share of gold-set questions whose evidence phrase is still on the gold page
                  (if not, the reference answer, and any answer built from the old copy, may be out of date)
Outputs
  data/recrawl/<date>/raw/, data/recrawl/<date>/pages.jsonl   the new crawl
  results/week9_drift_pages.csv       one row per page
  results/week9_drift_questions.csv   one row per answerable gold question
  results/week9_drift_diff.txt        word-level changes on every changed page, for reading by hand

Run:  .venv/bin/python eval/measure_drift.py                      crawl now, then compare
      .venv/bin/python eval/measure_drift.py --snapshot data/recrawl/2026-11-20   compare an earlier crawl
"""
import argparse
import difflib
import json
import pathlib
import sys
import time
from datetime import datetime, timezone

import pandas as pd
from bs4 import BeautifulSoup

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from ingest import fetch_govuk, fetch_nhs, page_id  # noqa: E402
from sources import GOVUK, NHS  # noqa: E402

OLD = ROOT / "data/processed/pages.jsonl"
CHUNKS = ROOT / "data/processed/chunks.csv"
GOLD = ROOT / "eval/gold_set.csv"
RESULTS = ROOT / "results"


# ---------- crawl ----------
def crawl(out):
    """Fetch every page in sources.py into out/raw and out/pages.jsonl (same code as the week 3 crawl)."""
    raw = out / "raw"
    raw.mkdir(parents=True, exist_ok=True)
    fetched_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    jobs = [(fetch_govuk, p, d, "https://www.gov.uk/" + p) for d, ps in GOVUK.items() for p in ps]
    jobs += [(fetch_nhs, u, d, u) for d, us in NHS.items() for u in us]
    records, failed = [], []
    for fn, target, domain, url in jobs:
        try:
            rec = fn(target, domain, raw=raw)
            rec.update(fetched_at=fetched_at, words=sum(len(s["text"].split()) for s in rec["sections"]))
            records.append(rec)
            print(f"ok   {rec['words']:5}w  {rec['title']}")
        except Exception as e:  # a page that is gone is a result, not a crash
            failed.append({"url": url, "error": f"{type(e).__name__}: {e}"})
            print(f"FAIL {url}: {e}")
        time.sleep(0.5)  # same politeness delay as the week 3 crawl
    with (out / "pages.jsonl").open("w", encoding="utf-8") as f:
        for rec in records:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    (out / "failed.json").write_text(json.dumps(failed, indent=1))
    print(f"{len(records)} pages fetched, {len(failed)} failed -> {out.relative_to(ROOT)}")


def load(path):
    return {r["url"]: r for r in map(json.loads, open(path, encoding="utf-8"))}


def page_text(rec):
    """Same text the gold-set build and the evidence checks use."""
    return " ".join(s["text"] for s in rec["sections"])


def moved_or_withdrawn(rec, raw):
    """GOV.UK: withdrawn notice or a different base path in the Content API. NHS.uk: a different canonical URL."""
    file = raw / f"{rec['id']}.json"
    if file.exists():
        data = json.loads(file.read_text(encoding="utf-8"))
        withdrawn = bool(data.get("withdrawn_notice"))
        moved = data.get("base_path") not in (None, "/" + rec["url"].removeprefix("https://www.gov.uk/"))
        return moved, withdrawn
    file = raw / f"{rec['id']}.html"
    if file.exists():
        link = BeautifulSoup(file.read_text(encoding="utf-8"), "html.parser").find("link", rel="canonical")
        href = (link.get("href") or "").rstrip("/") if link else ""
        return bool(href) and href != rec["url"].rstrip("/"), False
    return False, False


# ---------- compare ----------
def word_diff(a, b):
    """Opcodes between two word lists, without difflib's junk heuristic (it would hide changes on long pages)."""
    sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
    return sm, [op for op in sm.get_opcodes() if op[0] != "equal"]


def describe(ops, a, b, context=8, limit=400):
    lines = []
    for tag, i1, i2, j1, j2 in ops:
        before = " ".join(a[max(0, i1 - context):i1])
        lines.append(f"  … {before}")
        if i2 > i1:
            lines.append("  - " + " ".join(a[i1:i2])[:limit])
        if j2 > j1:
            lines.append("  + " + " ".join(b[j1:j2])[:limit])
    return lines


def compare_pages(old, new, raw):
    rows, diff_lines = [], []
    for url, o in old.items():
        n = new.get(url)
        row = {"url": url, "page_id": o["id"], "domain": o["domain"], "source": o["source"], "title": o["title"],
               "old_words": o["words"], "old_public_updated_at": o["public_updated_at"],
               "old_updated_at": o["updated_at"]}
        if n is None:
            rows.append({**row, "status": "unreachable"})
            continue
        a, b = page_text(o).split(), page_text(n).split()
        sm, ops = word_diff(a, b)
        moved, withdrawn = moved_or_withdrawn(n, raw)
        old_heads = {s["heading"] for s in o["sections"]}
        new_heads = {s["heading"] for s in n["sections"]}
        text_changed = a != b
        date_changed = o["public_updated_at"] != n["public_updated_at"]
        status = ("withdrawn" if withdrawn else "moved" if moved
                  else "text changed" if text_changed
                  else "date only" if date_changed or o["updated_at"] != n["updated_at"] else "unchanged")
        rows.append({
            **row, "status": status, "new_words": n["words"],
            "new_public_updated_at": n["public_updated_at"], "new_updated_at": n["updated_at"],
            "public_date_changed": date_changed, "text_changed": text_changed,
            "silent_change": text_changed and not date_changed,
            "similarity": round(sm.ratio(), 4),
            "words_removed": sum(i2 - i1 for _, i1, i2, _, _ in ops),
            "words_added": sum(j2 - j1 for _, _, _, j1, j2 in ops),
            "change_blocks": len(ops),
            "headings_removed": " | ".join(sorted(old_heads - new_heads)),
            "headings_added": " | ".join(sorted(new_heads - old_heads)),
        })
        if text_changed:
            diff_lines += [f"=== {o['title']} ({url})",
                           f"    public date {o['public_updated_at']} -> {n['public_updated_at']}; "
                           f"similarity {sm.ratio():.3f}; {len(ops)} change block(s)",
                           *describe(ops, a, b), ""]
    return pd.DataFrame(rows), diff_lines


def chunk_survival(new):
    """Does each indexed chunk's text still appear word for word on the live page?"""
    chunks = pd.read_csv(CHUNKS)
    live = {url: " ".join(page_text(r).split()) for url, r in new.items()}
    chunks["survives"] = [" ".join(str(body).split()) in live.get(url, "")
                          for url, body in zip(chunks.url, chunks.body)]
    return chunks


def question_drift(old, new):
    gold = pd.read_csv(GOLD)
    gold = gold[gold.answerable].copy()
    was = {u: page_text(r).lower() for u, r in old.items()}
    now = {u: page_text(r).lower() for u, r in new.items()}
    gold["evidence_in_week3"] = [ev.lower() in was.get(u, "") for u, ev in zip(gold.gold_url, gold.evidence)]
    gold["evidence_still_live"] = [ev.lower() in now.get(u, "") for u, ev in zip(gold.gold_url, gold.evidence)]
    return gold[["split", "qid", "domain", "question_en", "gold_url", "evidence",
                 "evidence_in_week3", "evidence_still_live"]]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--snapshot", type=pathlib.Path,
                    help="compare an existing crawl folder instead of crawling now")
    args = ap.parse_args(argv)
    if args.snapshot:
        snap = args.snapshot if args.snapshot.is_absolute() else ROOT / args.snapshot
    else:
        snap = ROOT / "data/recrawl" / datetime.now(timezone.utc).strftime("%Y-%m-%d")
        crawl(snap)

    old, new = load(OLD), load(snap / "pages.jsonl")
    pages, diff_lines = compare_pages(old, new, snap / "raw")
    chunks = chunk_survival(new)
    questions = question_drift(old, new)

    RESULTS.mkdir(exist_ok=True)
    pages.to_csv(RESULTS / "week9_drift_pages.csv", index=False)
    questions.to_csv(RESULTS / "week9_drift_questions.csv", index=False)
    first = next(iter(old.values()))["fetched_at"][:10]
    second = next(iter(new.values()))["fetched_at"][:10]
    header = [f"Content drift: week 3 crawl ({first}) vs re-crawl ({second})", ""]
    (RESULTS / "week9_drift_diff.txt").write_text("\n".join(header + (diff_lines or ["No text changes."])) + "\n")

    # ---------- summary ----------
    print(f"\nweek 3 crawl {first}  ->  re-crawl {second}  ({len(old)} pages)")
    print("\npages by status:", pages.status.value_counts().to_dict())
    changed = pages[pages.status == "text changed"]
    if len(changed):
        print(changed[["domain", "title", "similarity", "words_removed", "words_added",
                       "public_date_changed"]].to_string(index=False))
    print("silent changes (text changed, public date did not):", int(pages.get("silent_change", pd.Series()).sum()))
    by_domain = chunks.groupby("domain").survives.agg(["sum", "count"])
    print(f"\nchunks still word-for-word on the live page: {chunks.survives.sum()}/{len(chunks)} "
          f"({chunks.survives.mean():.1%})")
    print(by_domain.to_string())
    print(f"\nanswerable gold questions: evidence on week 3 page {questions.evidence_in_week3.sum()}/{len(questions)}, "
          f"still on live page {questions.evidence_still_live.sum()}/{len(questions)}")
    lost = questions[questions.evidence_in_week3 & ~questions.evidence_still_live]
    if len(lost):
        print("evidence no longer on the live page:")
        print(lost[["qid", "domain", "evidence", "gold_url"]].to_string(index=False))


if __name__ == "__main__":
    main()
