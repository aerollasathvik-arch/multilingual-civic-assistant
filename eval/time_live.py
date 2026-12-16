"""Week 9 (T35a): live end-to-end timing through the real web server, as a study participant would use it.

Starts src/app.py on a free local port, waits until the models are loaded, then sends each question to
POST /api/ask and times the full round trip (search + yes/no check + answer + JSON).
Questions: the three example topics on the page (M01 GP registration, H02 rent increases, S06 free school
meals) in all five languages, plus two questions the sources cannot answer (same set as the week 8 Colab
notebook). Nothing typed by a participant is involved.

Run:    .venv/bin/python eval/time_live.py
        .venv/bin/python eval/time_live.py --url http://127.0.0.1:8000   (time a server that is already running)
Output: results/week9_live_timing.csv
"""
import argparse
import json
import pathlib
import socket
import subprocess
import sys
import time
import urllib.request

import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = ROOT / "results/week9_live_timing.csv"
TOPICS = ["M01", "H02", "S06"]
UNANSWERABLE = [("X1", "en", "How do I renew my UK passport?"),
                ("X2", "ur", "میں برطانوی پاسپورٹ کی تجدید کیسے کروں؟")]


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def call(url, body=None, timeout=600):
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def wait_until_ready(base, server=None):
    t0 = time.time()
    while True:
        try:
            status = call(base + "/api/status")["status"]
        except OSError:
            status = "starting"
        if status == "ready":
            return time.time() - t0
        if status == "error" or (server is not None and server.poll() is not None):
            sys.exit("server failed to load the assistant")
        if time.time() - t0 > 900:
            sys.exit("models not loaded after 15 minutes")
        time.sleep(2)


def ask_all(base, jobs, load):
    rows = []
    for qid, lang, question in jobs:
        t1 = time.time()
        res = call(base + "/api/ask", {"question": question})
        rows.append({"qid": qid, "lang": lang, "detected": res["lang"], "refused": res["refused"],
                     "cited": res["cited"], "sources": len(res["sources"]),
                     "health_note": bool(res["health_note"]), "server_seconds": res["seconds"],
                     "round_trip_seconds": round(time.time() - t1, 1),
                     "model_load_seconds": None if load is None else round(load), "answer": res["answer"]})
        print(f"{qid} {lang}  {rows[-1]['round_trip_seconds']:6.1f} s  {'refused' if res['refused'] else ''}",
              flush=True)
    return rows


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--url", help="time a server that is already running (models already loaded) instead of "
                                  "starting src/app.py")
    args = ap.parse_args(argv)
    q = pd.read_csv(ROOT / "eval/queries.csv")
    jobs = [(r.qid, r.lang, r.question) for r in q[q.qid.isin(TOPICS)].itertuples()] + UNANSWERABLE
    if args.url:
        wait_until_ready(args.url.rstrip("/"))
        rows = ask_all(args.url.rstrip("/"), jobs, None)
    else:
        port = free_port()
        base = f"http://127.0.0.1:{port}"
        server = subprocess.Popen([sys.executable, str(ROOT / "src/app.py"), "--port", str(port)],
                                  stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        try:
            load = wait_until_ready(base, server)
            print(f"page served, models loaded in {load:.0f} s", flush=True)
            rows = ask_all(base, jobs, load)
        finally:
            server.terminate()
            server.wait(timeout=30)
    df = pd.DataFrame(rows)
    df.to_csv(OUT, index=False)
    answered = df[~df.refused]
    print(f"\nanswered {len(answered)}/{len(df)}; round trip median {answered.round_trip_seconds.median():.1f} s, "
          f"max {answered.round_trip_seconds.max():.1f} s; refused median "
          f"{df[df.refused].round_trip_seconds.median():.1f} s")
    print("by language (median s, answered):", answered.groupby("lang").round_trip_seconds.median().to_dict())
    print("language detected correctly:", int((df.detected == df.lang).sum()), "/", len(df))


if __name__ == "__main__":
    main()
