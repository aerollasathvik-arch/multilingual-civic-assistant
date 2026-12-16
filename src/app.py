"""Week 8 web front-end (task T34): the week 6 assistant behind a small local web page.

    browser (web/index.html, app.js, style.css, i18n.json)
      -> POST /api/ask {"question": "..."}
      -> Assistant.ask (assistant.py, unchanged pipeline: direct mode, threshold 0.0052, yes/no check)
      -> JSON: answer, answer language, refusal flag, health note, source cards with dates
    optional voice (src/voice.py, added after week 9; off with --no-voice):
      -> POST /api/transcribe (16 kHz WAV) -> Whisper -> {"text", "lang"} for the question box
      -> POST /api/speak {"text", "lang"} -> MMS-TTS -> WAV, when the browser has no voice for the language

Design choices (see docs/week-08-report.md):
  * Python standard library only (http.server): no new dependencies, nothing to deploy.
  * Binds to 127.0.0.1 by default and calls no outside service, so questions never leave the machine
    (docs/ethics-notes.md). Questions are not logged or stored: the request log has method, path and
    status only. Voice recordings are handled in memory and never stored or logged either.
  * The models take a minute or two to load, so the page is served at once and the assistant loads in
    a background thread; /api/status tells the page when it is ready.
  * One question at a time (a lock): the models are not thread-safe, and a laptop has one GPU.

Run:  .venv/bin/python src/app.py            then open http://127.0.0.1:8000
"""
import argparse
import functools
import json
import pathlib
import sys
import threading
import time
import traceback
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = pathlib.Path(__file__).resolve().parents[1]
WEB = ROOT / "web"
MAX_CHARS = 500     # longest question accepted; the longest test question is under 200 characters
MAX_BODY = 8_192    # bytes; 500 Arabic or Urdu characters are about 1 KB of UTF-8
MAX_AUDIO = 1_100_000  # bytes; 31 s of 16 kHz 16-bit mono WAV
MAX_SPEAK_BODY = 16_384  # bytes; an answer read aloud (3,000 characters at most)
TYPES = {".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8",
         ".js": "text/javascript; charset=utf-8", ".json": "application/json; charset=utf-8",
         ".svg": "image/svg+xml", ".wav": "audio/wav"}
SECURITY_HEADERS = {
    # Everything is served from this machine: no fonts, scripts or trackers from elsewhere.
    "Content-Security-Policy": "default-src 'self'; img-src 'self' data:; object-src 'none'; "
                               "media-src 'self' blob:; base-uri 'none'; frame-ancestors 'none'; form-action 'self'",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "Permissions-Policy": "microphone=(self), camera=(), geolocation=()",
}
SOURCE_KEYS = ("n", "title", "heading", "url", "source", "public_updated_at", "fetched_at")


class Backend:
    """Loads the assistant in a background thread and answers one question at a time."""

    def __init__(self, factory, voice_factory=None):
        self.factory = factory
        self.voice_factory = voice_factory  # None: no voice buttons on the page
        self._voice = None
        self.assistant = None
        self.error = None
        self.loaded = threading.Event()
        self.lock = threading.Lock()

    def start(self):
        threading.Thread(target=self._load, name="load-assistant", daemon=True).start()
        return self

    def _load(self):
        t0 = time.time()
        try:
            self.assistant = self.factory()
            print(f"assistant ready in {time.time() - t0:.0f} s", flush=True)
        except Exception as e:  # shown on /api/status so the page can say the assistant is unavailable
            self.error = f"{type(e).__name__}: {e}"
            traceback.print_exc()
        finally:
            self.loaded.set()

    def status(self):
        if not self.loaded.is_set():
            return "loading"
        return "error" if self.error else "ready"

    def ask(self, question):
        with self.lock:
            t0 = time.time()
            result = self.assistant.ask(question)
            return public(result, time.time() - t0)

    # Voice models load on first use, under the same lock: one model call at a time on one GPU.
    def voice(self):
        if self._voice is None:
            self._voice = self.voice_factory()
        return self._voice

    def voice_info(self):
        """What the page may offer: listening, and the languages the server can read aloud."""
        if self.voice_factory is None:
            return None
        import voice
        return {"listen": True, "speak": [lang for lang in voice.LANGS if voice.speaks_numbers(lang)]}

    def transcribe(self, wav):
        with self.lock:
            return self.voice().transcribe(wav)

    def speak(self, text, lang):
        with self.lock:
            return self.voice().speak(text, lang)


@functools.cache
def health_notes():
    texts = json.loads((WEB / "i18n.json").read_text(encoding="utf-8"))
    return {lang: texts[lang]["help"] for lang in texts["order"]}


def public(result, seconds=None):
    """What the page needs from an Assistant result. Raw model output, passages and the refusal reason
    stay on the server: the page only shows the answer and the official pages behind it."""
    note = result.get("health_note")
    answer = result["answer"]
    if note:
        answer = answer.removesuffix("\n\n" + note)
    sources, cited = result.get("sources", []), True
    if not result["refused"] and not sources:
        # About 4% of answers carry no [n] markers (6/150 in week 6, 10/248 in week 7). Every answer must still link to the official
        # pages it was written from (docs/ethics-notes.md), so show the passages given to the model.
        sources, cited = [{**p, "n": None} for p in result.get("passages", [])], False
        if not note and any(s.get("source") == "NHS.uk" for s in sources):
            # The assistant adds the 111/999 note only when an NHS.uk page is cited; an uncited answer from
            # NHS.uk pages needs it too (found in the week 9 live run: M01 in English). The page's "help" text is
            # the same note (tests/test_web.py checks it equals assistant.HEALTH_NOTE) and needs no torch import.
            note = health_notes().get(result["lang"])
    return {"lang": result["lang"], "refused": bool(result["refused"]), "answer": answer, "health_note": note,
            "cited": cited, "sources": [{k: s.get(k) for k in SOURCE_KEYS} for s in sources],
            "seconds": None if seconds is None else round(seconds, 1)}


def validate(body):
    """Return (question, None) or (None, error code). Codes match the page's i18n keys."""
    try:
        data = json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return None, "bad_request"
    question = data.get("question") if isinstance(data, dict) else None
    if not isinstance(question, str):
        return None, "bad_request"
    question = " ".join(question.split())  # collapse newlines and repeated spaces
    if not question:
        return None, "empty"
    if len(question) > MAX_CHARS:
        return None, "too_long"
    return question, None


def make_handler(backend):
    class Handler(BaseHTTPRequestHandler):
        server_version = "civic-assistant"
        sys_version = ""

        def log_message(self, fmt, *args):
            pass  # replaced by log_request below, which never includes the question

        def log_request(self, code="-", size="-"):
            code = getattr(code, "value", code)
            print(f"{time.strftime('%H:%M:%S')} {self.command} {self.path.split('?')[0]} {code}", flush=True)

        def send(self, status, body, ctype, cache="no-store"):
            self.send_response(status)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", cache)
            for k, v in SECURITY_HEADERS.items():
                self.send_header(k, v)
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)

        def send_json(self, status, obj):
            self.send(status, json.dumps(obj, ensure_ascii=False).encode("utf-8"), TYPES[".json"])

        def do_HEAD(self):
            self.do_GET()

        def do_GET(self):
            path = self.path.split("?")[0]
            if path == "/api/status":
                return self.send_json(HTTPStatus.OK, {"status": backend.status(), "max_chars": MAX_CHARS,
                                                      "voice": backend.voice_info()})
            name = "index.html" if path in ("/", "/index.html") else path.removeprefix("/static/")
            if name == path:  # neither the page nor /static/...
                return self.send_json(HTTPStatus.NOT_FOUND, {"error": "not_found"})
            file = (WEB / name).resolve()
            if file.parent != WEB.resolve() or file.suffix not in TYPES or not file.is_file():
                return self.send_json(HTTPStatus.NOT_FOUND, {"error": "not_found"})
            self.send(HTTPStatus.OK, file.read_bytes(), TYPES[file.suffix], cache="no-cache")

        def read_body(self, limit):
            """The request body, or None after sending an error (the body is never logged)."""
            try:
                length = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                length = -1
            if not 0 < length <= limit:
                if limit < length <= 4 * limit:
                    self.rfile.read(length)  # read and drop it, so the browser gets the error, not a broken pipe
                self.close_connection = True  # an unread oversized body must not be parsed as a request
                self.send_json(HTTPStatus.BAD_REQUEST, {"error": "too_long" if length > limit else "bad_request"})
                return None
            return self.rfile.read(length)

        def do_POST(self):
            path = self.path.split("?")[0]
            if path in ("/api/transcribe", "/api/speak"):
                return self.voice_request(path)
            if path != "/api/ask":
                return self.send_json(HTTPStatus.NOT_FOUND, {"error": "not_found"})
            body = self.read_body(MAX_BODY)
            if body is None:
                return
            question, error = validate(body)
            if error:
                return self.send_json(HTTPStatus.BAD_REQUEST, {"error": error})
            status = backend.status()
            if status != "ready":
                return self.send_json(HTTPStatus.SERVICE_UNAVAILABLE, {"error": status})
            try:
                return self.send_json(HTTPStatus.OK, backend.ask(question))
            except Exception:
                traceback.print_exc()  # the traceback has no question text in it
                return self.send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": "server"})

        def voice_request(self, path):
            if backend.voice_factory is None:
                return self.send_json(HTTPStatus.NOT_FOUND, {"error": "not_found"})
            import voice
            body = self.read_body(MAX_AUDIO if path == "/api/transcribe" else MAX_SPEAK_BODY)
            if body is None:
                return
            try:
                if path == "/api/transcribe":
                    return self.send_json(HTTPStatus.OK, backend.transcribe(body))
                try:
                    data = json.loads(body.decode("utf-8"))
                    text, lang = data["text"], data["lang"]
                    assert isinstance(text, str) and lang in voice.LANGS and 0 < len(text) <= voice.MAX_SPEAK_CHARS
                except (UnicodeDecodeError, ValueError, KeyError, TypeError, AssertionError):
                    return self.send_json(HTTPStatus.BAD_REQUEST, {"error": "bad_request"})
                return self.send(HTTPStatus.OK, backend.speak(text, lang), TYPES[".wav"])
            except voice.VoiceError as e:
                return self.send_json(HTTPStatus.BAD_REQUEST, {"error": e.code})
            except LookupError:  # no number words for this language on the server: the page uses the browser voice
                return self.send_json(HTTPStatus.NOT_FOUND, {"error": "no_voice"})
            except Exception:
                traceback.print_exc()  # no audio or text in the traceback
                return self.send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": "server"})

    return Handler


def make_server(backend, host="127.0.0.1", port=8000):
    return ThreadingHTTPServer((host, port), make_handler(backend))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--host", default="127.0.0.1", help="default 127.0.0.1: only this computer can connect")
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--mode", choices=("direct", "translate"), default="direct",
                    help="answer language: direct (chosen in week 6) or NLLB back-translation")
    ap.add_argument("--no-voice", action="store_true",
                    help="no speaking or listening (the voice models need about 2 GB more memory)")
    args = ap.parse_args(argv)
    if args.host not in ("127.0.0.1", "localhost", "::1"):
        print(f"warning: listening on {args.host}; questions travel over the network unencrypted", file=sys.stderr)

    def load():
        sys.path.insert(0, str(ROOT / "src"))
        import torch  # heavy imports (torch, models) only once the page is up
        from assistant import Assistant
        from pipeline import SearchPipeline
        # NLLB on the Apple GPU when there is one: about 0.3 s per question instead of minutes on a busy CPU.
        device = None if torch.cuda.is_available() else "mps" if torch.backends.mps.is_available() else None
        return Assistant(pipeline=SearchPipeline(translator_device=device), mode=args.mode)

    def load_voice():
        import voice
        return voice.Voice()

    backend = Backend(load, None if args.no_voice else load_voice).start()
    server = make_server(backend, args.host, args.port)
    print(f"serving on http://{args.host}:{args.port}  (models loading in the background)", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
