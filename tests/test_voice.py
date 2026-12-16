"""Tests for the optional voice feature (src/voice.py and the /api/transcribe and /api/speak endpoints).

No model is loaded: the endpoints use a stub voice, and the number and text checks are plain Python.
The models themselves were checked by ear and by transcribing MMS speech back with Whisper.
"""
import json
import pathlib
import sys
import threading
import unittest
import urllib.error
import urllib.request

import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))
import app  # noqa: E402
import voice  # noqa: E402
from test_app import StubAssistant  # noqa: E402


class NumberWordsTest(unittest.TestCase):
    def test_english(self):
        cases = {0: "zero", 13: "thirteen", 80: "eighty", 115: "one hundred and fifteen", 1001: "one thousand and one",
                 2026: "two thousand and twenty-six", 16000: "sixteen thousand",
                 125000: "one hundred and twenty-five thousand"}
        for n, words in cases.items():
            self.assertEqual(voice.en_words(n), words, n)
        self.assertEqual([voice.en_ordinal(n) for n in (1, 2, 3, 12, 20, 31)],
                         ["first", "second", "third", "twelfth", "twentieth", "thirty-first"])

    def test_urdu(self):
        cases = {0: "صفر", 16: "سولہ", 80: "اسی", 99: "ننانوے", 100: "ایک سو", 999: "نو سو ننانوے",
                 16000: "سولہ ہزار", 125000: "ایک لاکھ پچیس ہزار", 1000000: "دس لاکھ"}
        for n, words in cases.items():
            self.assertEqual(voice.ur_words(n), words, n)
        self.assertEqual(len(set(voice._UR)), 100)  # 0-99 each have their own word


class SpeakableTest(unittest.TestCase):
    def test_english_answer(self):
        text = "Your savings must be under £16,000 [1]. Call 111 or 999. It is £12.71 an hour; 5% get it by 9:30."
        self.assertEqual(voice.speakable(text, "en"),
                         "Your savings must be under sixteen thousand pounds. Call one one one or nine nine nine. "
                         "It is twelve pounds seventy-one an hour; five per cent get it by nine thirty.")

    def test_urdu_answer_with_eastern_digits(self):
        self.assertEqual(voice.speakable("ہر والدین کو ۸۰ پاؤنڈ جرمانہ [2]۔ حد £١٦٬٠٠٠ ہے۔", "ur"),
                         "ہر والدین کو اسی پاؤنڈ جرمانہ۔ حد سولہ ہزار پاؤنڈ ہے۔")

    def test_markup_removed_and_lines_kept(self):
        text = "**Note**:\n- See https://www.gov.uk/x [2][3]\n1. Apply by 1st June."
        self.assertEqual(voice.speakable(text, "en"), "Note:\nSee\nApply by first June.")
        self.assertEqual(voice.sentences("One. Two?\nThree"), ["One.", "Two?", "Three"])

    def test_no_digits_reach_the_speech_model(self):
        """MMS-TTS misreads digits (80 -> 71 in Urdu), so none may be left for the languages it is used for."""
        samples = ["£16,000 and 1,250 people, 2.5 days, 0300 123, 31st", "١٦٬٠٠٠ و ۲۵ فیصد 12.71"]
        for lang in ("en", "ur"):
            for s in samples:
                self.assertNotRegex(voice.speakable(s, lang), r"\d", (lang, s))

    def test_server_speech_languages(self):
        self.assertTrue(voice.speaks_numbers("en") and voice.speaks_numbers("ur"))
        if voice._num2words is None:  # without num2words, pl/ro/ar are read by the browser's own voice only
            self.assertFalse(any(voice.speaks_numbers(lang) for lang in ("pl", "ro", "ar")))
            self.assertEqual(voice.speakable("Limit 16 000 [1].", "pl"), "Limit 16 000.")


class WavTest(unittest.TestCase):
    def test_round_trip(self):
        audio = np.sin(np.linspace(0, 200, voice.RATE)).astype(np.float32) * 0.5
        back = voice.read_wav(voice.wav_bytes(audio, voice.RATE))
        self.assertEqual(len(back), voice.RATE)
        self.assertLess(float(np.abs(back - audio).max()), 1e-3)
        self.assertTrue(voice.has_speech(back))

    def test_rejected(self):
        for data in (b"not a wav", voice.wav_bytes(np.zeros(100, np.float32), 44100)):
            with self.assertRaises(voice.VoiceError) as ctx:
                voice.read_wav(data)
            self.assertEqual(ctx.exception.code, "bad_audio")
        with self.assertRaises(voice.VoiceError) as ctx:
            voice.read_wav(voice.wav_bytes(np.zeros(32 * voice.RATE, np.float32), voice.RATE))
        self.assertEqual(ctx.exception.code, "too_long")
        self.assertFalse(voice.has_speech(np.zeros(voice.RATE, np.float32)))       # silence
        self.assertFalse(voice.has_speech(np.full(1000, 0.5, np.float32)))         # under 0.3 s


class StubVoice:
    def transcribe(self, wav):
        audio = voice.read_wav(wav)
        if not voice.has_speech(audio):
            raise voice.VoiceError("no_speech")
        return {"text": "Jak zarejestrować się u lekarza?", "lang": "pl"}

    def speak(self, text, lang):
        if not voice.speaks_numbers(lang):
            raise LookupError(lang)
        return voice.wav_bytes(np.zeros(1600, np.float32), voice.RATE)


class VoiceServerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.backend = app.Backend(StubAssistant, StubVoice).start()
        cls.backend.loaded.wait(5)
        cls.server = app.make_server(cls.backend, port=0)
        cls.base = f"http://127.0.0.1:{cls.server.server_address[1]}"
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def post(self, path, data, ctype):
        req = urllib.request.Request(self.base + path, data=data, headers={"Content-Type": ctype})
        try:
            with urllib.request.urlopen(req, timeout=5) as r:
                return r.status, dict(r.headers), r.read()
        except urllib.error.HTTPError as e:
            return e.code, dict(e.headers), e.read()

    def test_status_lists_voice(self):
        with urllib.request.urlopen(self.base + "/api/status", timeout=5) as r:
            info = json.loads(r.read())["voice"]
        self.assertTrue(info["listen"])
        self.assertIn("en", info["speak"])
        self.assertIn("ur", info["speak"])

    def test_transcribe(self):
        speech = voice.wav_bytes(np.sin(np.linspace(0, 300, voice.RATE)).astype(np.float32) * 0.3, voice.RATE)
        status, _, body = self.post("/api/transcribe", speech, "audio/wav")
        self.assertEqual((status, json.loads(body)["lang"]), (200, "pl"))
        cases = [(voice.wav_bytes(np.zeros(voice.RATE, np.float32), voice.RATE), "no_speech"),
                 (b"RIFF nonsense", "bad_audio"), (b"x" * (app.MAX_AUDIO + 1), "too_long")]
        for data, code in cases:
            status, _, body = self.post("/api/transcribe", data, "audio/wav")
            self.assertEqual((status, json.loads(body)["error"]), (400, code), code)

    def test_speak(self):
        status, headers, body = self.post("/api/speak", json.dumps({"text": "Call 111.", "lang": "en"}).encode(),
                                          "application/json")
        self.assertEqual((status, headers["Content-Type"]), (200, "audio/wav"))
        self.assertEqual(body[:4], b"RIFF")
        for bad in ({"text": "hi", "lang": "fr"}, {"text": "", "lang": "en"}, {"lang": "en"},
                    {"text": "x" * (voice.MAX_SPEAK_CHARS + 1), "lang": "en"}):
            status, _, body = self.post("/api/speak", json.dumps(bad).encode(), "application/json")
            self.assertEqual((status, json.loads(body)["error"]), (400, "bad_request"), bad)

    def test_page_may_use_microphone_and_play_audio(self):
        with urllib.request.urlopen(self.base + "/", timeout=5) as r:
            headers = dict(r.headers)
        self.assertIn("microphone=(self)", headers["Permissions-Policy"])
        self.assertIn("media-src 'self' blob:", headers["Content-Security-Policy"])
        with urllib.request.urlopen(self.base + "/static/recorder.js", timeout=5) as r:
            self.assertIn("javascript", r.headers["Content-Type"])


if __name__ == "__main__":
    unittest.main()
