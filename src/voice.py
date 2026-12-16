"""Voice for the web page (optional): ask by speaking, and hear the answer read aloud.

    microphone -> page records 16 kHz WAV -> POST /api/transcribe -> Whisper -> text in the question box
    answer -> browser's own voice for that language, or POST /api/speak -> MMS-TTS -> WAV

Models (free, downloaded once from Hugging Face, run on this machine like the rest of the assistant):
  * openai/whisper-large-v3-turbo (MIT): speech to text. Language detection is limited to the five languages,
    so spoken Urdu is not written out as Hindi. whisper-small invented text on Romanian in the feasibility test.
  * facebook/mms-tts-* (CC-BY-NC-4.0, non-commercial like NLLB): text to speech, used only when the browser has no
    voice of its own for the answer language (Urdu on a Mac, for example).

MMS-TTS cannot read digits: in the feasibility test it said 71 for "80" in Urdu and "over £1,000" for "16,000" in
English. Numbers are therefore written out as words first. English and Urdu are built in. Polish, Romanian and
Arabic use the num2words package when it is installed; without it, server speech is offered only for en and ur.

Privacy: audio is handled in memory only. It is never written to disk or logged, and the page turns the
microphone off as soon as recording stops. The evaluated assistant is unchanged: voice only fills the question
box and reads out the answer text.
"""
import io
import re
import threading
import wave

import numpy as np

WHISPER = "openai/whisper-large-v3-turbo"
TTS = {"en": "facebook/mms-tts-eng", "pl": "facebook/mms-tts-pol", "ro": "facebook/mms-tts-ron",
       "ar": "facebook/mms-tts-ara", "ur": "facebook/mms-tts-urd-script_arabic"}
LANGS = tuple(TTS)
RATE = 16_000                 # Whisper's sampling rate; the page records at this rate
MAX_SECONDS = 30              # one Whisper window
MAX_SPEAK_CHARS = 3_000       # longest text read aloud (answers are about 60 words)

try:  # optional: number words for Polish, Romanian and Arabic
    from num2words import num2words as _num2words
except ImportError:
    _num2words = None


class VoiceError(ValueError):
    """code is one of the page's error keys: bad_audio, no_speech, too_long."""

    def __init__(self, code):
        super().__init__(code)
        self.code = code


# ---------- WAV in and out (standard library, so no ffmpeg is needed on any system) ----------
def read_wav(data):
    """16-bit mono WAV at 16 kHz (what the page sends) -> float32 samples in [-1, 1]."""
    try:
        with wave.open(io.BytesIO(data)) as w:
            if (w.getnchannels(), w.getsampwidth(), w.getframerate()) != (1, 2, RATE):
                raise VoiceError("bad_audio")
            frames = w.readframes(w.getnframes())
    except (wave.Error, EOFError):
        raise VoiceError("bad_audio") from None
    audio = np.frombuffer(frames, "<i2").astype(np.float32) / 32768
    if len(audio) > (MAX_SECONDS + 1) * RATE:
        raise VoiceError("too_long")
    return audio


def wav_bytes(audio, rate):
    pcm = (np.clip(audio, -1, 1) * 32767).astype("<i2")
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(pcm.tobytes())
    return buf.getvalue()


def has_speech(audio):
    """Whisper writes "Thank you." and similar for silence, so very short or near-silent clips are refused."""
    return len(audio) >= 0.3 * RATE and float(np.abs(audio).max(initial=0)) >= 0.02


# ---------- numbers to words ----------
_EN_ONES = ("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen "
            "sixteen seventeen eighteen nineteen").split()
_EN_TENS = "_ _ twenty thirty forty fifty sixty seventy eighty ninety".split()
_EN_ORD = {"one": "first", "two": "second", "three": "third", "five": "fifth", "eight": "eighth", "nine": "ninth",
           "twelve": "twelfth"}


def en_words(n):
    if n < 20:
        return _EN_ONES[n]
    if n < 100:
        return _EN_TENS[n // 10] + ("" if n % 10 == 0 else "-" + _EN_ONES[n % 10])
    if n < 1000:
        rest = n % 100
        return _EN_ONES[n // 100] + " hundred" + ("" if rest == 0 else " and " + en_words(rest))
    for size, name in ((10**9, "billion"), (10**6, "million"), (1000, "thousand")):
        if n >= size:
            rest = n % size
            tail = "" if rest == 0 else (" and " if rest < 100 else " ") + en_words(rest)
            return en_words(n // size) + " " + name + tail
    raise AssertionError(n)


def en_ordinal(n):
    words = en_words(n)
    head, sep, last = words.rpartition("-" if "-" in words.split()[-1] else " ")
    if last in _EN_ORD:
        last = _EN_ORD[last]
    elif last.endswith("y"):
        last = last[:-1] + "ieth"
    else:
        last += "th"
    return head + sep + last


# Urdu 0-99 are separate words. Part of the native-speaker check (T22), like the rest of the interface text.
_UR = ("صفر ایک دو تین چار پانچ چھ سات آٹھ نو دس گیارہ بارہ تیرہ چودہ پندرہ سولہ سترہ اٹھارہ انیس بیس اکیس "
       "بائیس تئیس چوبیس پچیس چھبیس ستائیس اٹھائیس انتیس تیس اکتیس بتیس تینتیس چونتیس پینتیس چھتیس سینتیس اڑتیس "
       "انتالیس چالیس اکتالیس بیالیس تینتالیس چوالیس پینتالیس چھیالیس سینتالیس اڑتالیس انچاس پچاس اکیاون باون "
       "ترپن چوون پچپن چھپن ستاون اٹھاون انسٹھ ساٹھ اکسٹھ باسٹھ تریسٹھ چونسٹھ پینسٹھ چھیاسٹھ سڑسٹھ اڑسٹھ انہتر "
       "ستر اکہتر بہتر تہتر چوہتر پچھتر چھہتر ستتر اٹھہتر اناسی اسی اکیاسی بیاسی تراسی چوراسی پچاسی چھیاسی "
       "ستاسی اٹھاسی نواسی نوے اکانوے بانوے ترانوے چورانوے پچانوے چھیانوے ستانوے اٹھانوے ننانوے").split()
assert len(_UR) == 100


def ur_words(n):
    """Urdu counts in hundreds, thousands, lakhs (100,000) and crores (10,000,000)."""
    if n < 100:
        return _UR[n]
    parts = []
    for size, name in ((10**9, "ارب"), (10**7, "کروڑ"), (10**5, "لاکھ"), (1000, "ہزار"), (100, "سو")):
        if n >= size:
            parts.append(ur_words(n // size) + " " + name)
            n %= size
    if n:
        parts.append(_UR[n])
    return " ".join(parts)


def int_words(n, lang):
    if lang == "en":
        return en_words(n)
    if lang == "ur":
        return ur_words(n)
    if _num2words is None:
        raise LookupError(lang)
    return _num2words(n, lang=lang)


def speaks_numbers(lang):
    """True when numbers in this language can be written out as words (needed before MMS-TTS)."""
    return lang in ("en", "ur") or (_num2words is not None and lang in LANGS)


POINT = {"en": "point", "pl": "przecinek", "ro": "virgulă", "ar": "فاصلة", "ur": "اعشاریہ"}
PERCENT = {"en": "per cent", "pl": "procent", "ro": "la sută", "ar": "في المئة", "ur": "فیصد"}
PENCE = {"en": "", "ur": " پینس"}
PHONE = {"111", "999", "112", "119", "101", "105"}   # read digit by digit, as people say them
_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")


def pounds(n, lang):
    if lang == "en":
        return "pound" if n == 1 else "pounds"
    if lang == "pl":
        if n == 1:
            return "funt"
        return "funty" if n % 10 in (2, 3, 4) and n % 100 not in (12, 13, 14) else "funtów"
    if lang == "ro":
        return "liră sterlină" if n == 1 else "lire sterline" if 0 < n % 100 < 20 else "de lire sterline"
    return {"ar": "جنيه إسترليني", "ur": "پاؤنڈ"}[lang]


def _number_re(group_seps):
    """16,000  ١٦٬٠٠٠  12.71  2,5 ; Polish and Romanian also group thousands with a space (16 000)."""
    return re.compile(r"(?P<cur>£\s?)?(?P<num>\d{1,3}(?:(?P<sep>[" + group_seps + r"])\d{3})+(?!\d)"
                      r"(?:[.,٫]\d+)?|\d+(?:[.,٫]\d+)?)"
                      r"(?P<ord>st|nd|rd|th)?(?P<pct>\s?%)?(?P<pence>p\b)?")


_NUMBER = _number_re(",.٬")
_NUMBER_SPACED = _number_re(",.٬   ")


def _number(m, lang):
    raw, sep = m["num"], m["sep"]
    whole, frac = raw, ""
    if sep:  # thousands groups; anything after a further separator is a decimal part
        groups = re.split(r"[,.٬   ]", raw)
        if len(groups[-1]) != 3 and len(groups) > 2:
            frac = groups.pop()
        whole = "".join(groups)
    else:
        parts = re.split(r"[.,٫]", raw)
        whole, frac = parts[0], (parts[1] if len(parts) > 1 else "")
    if whole.startswith("0") and len(whole) > 1 or (whole in PHONE and not m["cur"] and not frac):
        return " ".join(int_words(int(d), lang) for d in raw if d.isdigit())
    n = int(whole)
    if m["ord"] and lang == "en":
        words = en_ordinal(n)
    else:
        words = int_words(n, lang)
    if m["cur"] and len(frac) == 2 and lang in PENCE:  # £12.71: "twelve pounds seventy-one"
        return f"{words} {pounds(n, lang)} {int_words(int(frac), lang)}" + PENCE[lang]
    if frac:
        words += f" {POINT[lang]} " + " ".join(int_words(int(d), lang) for d in frac)
    if m["pct"]:
        words += " " + PERCENT[lang]
    if m["cur"]:
        words += " " + (pounds(2, lang) if frac else pounds(n, lang))
    elif m["pence"] and lang == "en":
        words += " pence"
    elif m["pence"]:
        words += "p"
    return words


_CITE = re.compile(r"\s*\[\d+(?:\s*,\s*\d+)*\]")
_URL = re.compile(r"https?://\S+|www\.\S+")
_TIME = re.compile(r"\b(\d{1,2}):(\d{2})\b")


def speakable(text, lang):
    """Answer text as it should be spoken: no [n] markers, links or markdown, numbers as words."""
    text = text.translate(_DIGITS)
    text = _CITE.sub("", text)
    text = _URL.sub("", text)
    text = re.sub(r"\*\*|__|`", "", text)
    text = re.sub(r"(?m)^\s*(?:[-*•]|\d+[.)])\s+", "", text)  # list markers
    text = _TIME.sub(lambda m: m[1] if m[2] == "00" else f"{m[1]} {m[2]}", text)
    if speaks_numbers(lang):
        pattern = _NUMBER_SPACED if lang in ("pl", "ro") else _NUMBER
        text = pattern.sub(lambda m: _number(m, lang), text)
        text = text.replace("£", " " + pounds(2, lang) + " ")
    return "\n".join(" ".join(line.split()) for line in text.splitlines() if line.strip())  # lines become pauses


def sentences(text):
    """Pieces to synthesise one at a time, with pauses between them (MMS ignores punctuation)."""
    parts = re.split(r"(?<=[.!?؟۔:;؛])\s+|\n+", text)
    return [p.strip() for p in parts if re.search(r"\w", p)]


# ---------- the models ----------
class Voice:
    """Loads each model the first time it is needed; the caller serialises calls (app.Backend holds a lock)."""

    def __init__(self, device=None):
        import torch
        self.torch = torch
        self.device = device or ("cuda" if torch.cuda.is_available()
                                 else "mps" if torch.backends.mps.is_available() else "cpu")
        self._whisper = None
        self._tts = {}
        self._load = threading.Lock()

    def whisper(self):
        with self._load:
            if self._whisper is None:
                from transformers import AutoProcessor, WhisperForConditionalGeneration
                dtype = self.torch.float32 if self.device == "cpu" else self.torch.float16
                proc = AutoProcessor.from_pretrained(WHISPER)
                model = WhisperForConditionalGeneration.from_pretrained(WHISPER, dtype=dtype)
                self._whisper = proc, model.to(self.device).eval()
            return self._whisper

    def tts(self, lang):
        with self._load:
            if lang not in self._tts:
                from transformers import VitsModel, VitsTokenizer
                self._tts[lang] = (VitsTokenizer.from_pretrained(TTS[lang]), VitsModel.from_pretrained(TTS[lang]).eval())
            return self._tts[lang]

    def transcribe(self, wav):
        """WAV bytes -> {"text", "lang"}; the language is chosen among the five only."""
        audio = read_wav(wav)
        if not has_speech(audio):
            raise VoiceError("no_speech")
        proc, model = self.whisper()
        torch = self.torch
        feats = proc(audio, sampling_rate=RATE, return_tensors="pt").input_features.to(self.device, model.dtype)
        tok = proc.tokenizer
        start = torch.tensor([[tok.convert_tokens_to_ids("<|startoftranscript|>")]], device=self.device)
        lang_ids = [tok.convert_tokens_to_ids(f"<|{lang}|>") for lang in LANGS]
        with torch.no_grad():
            logits = model(input_features=feats, decoder_input_ids=start).logits[0, -1]
            lang = LANGS[int(logits[lang_ids].argmax())]
            ids = model.generate(feats, language=lang, task="transcribe", max_new_tokens=200)
        text = " ".join(proc.batch_decode(ids, skip_special_tokens=True)[0].split())
        if not re.search(r"\w", text):
            raise VoiceError("no_speech")
        return {"text": text, "lang": lang}

    def speak(self, text, lang):
        """Text -> WAV bytes. Raises LookupError for a language whose numbers cannot be written as words."""
        if lang not in LANGS or not speaks_numbers(lang):
            raise LookupError(lang)
        tok, model = self.tts(lang)
        rate = model.config.sampling_rate
        gap = np.zeros(int(0.35 * rate), np.float32)
        pieces = []
        self.torch.manual_seed(0)  # MMS adds random variation; fixed so the same answer sounds the same
        for part in sentences(speakable(text, lang)):
            inputs = tok(part, return_tensors="pt")
            if inputs.input_ids.shape[1] < 2:  # nothing the model can pronounce
                continue
            with self.torch.no_grad():
                pieces += [model(**inputs).waveform[0].numpy(), gap]
        if not pieces:
            raise VoiceError("no_speech")
        return wav_bytes(np.concatenate(pieces), rate)
