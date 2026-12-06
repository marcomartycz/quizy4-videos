"""voice_clear.py – deutlichere Aussprache für quiz_short.py (Skript bleibt unverändert).

Wird nach run_quiz importiert und ersetzt q.speak:
  * etwas langsameres Sprechtempo (length_scale 1.18 statt 1.05)
  * Text wird an Satzzeichen und Doppelpunkten in Abschnitte geteilt, dazwischen kurze Pausen
    („Die richtige Antwort ist C.“ – Pause – „Dänemark.“)
  * Bindestrich-Komposita und Anführungszeichen werden für die Stimme geglättet
  * Qualitätskontrolle: Piper klingt bei jedem Durchlauf etwas anders. Pro Abschnitt werden bis zu
    6 Varianten erzeugt, eine Spracherkennung (Whisper-small, offline) hört sie ab und die
    verständlichste Variante wird genommen.
Benötigt: pip install sherpa-onnx + Whisper-small unter ~/asr (wird bei Bedarf von GitHub geladen).
"""
import os, re, io, wave, subprocess, tarfile
import numpy as np
import run_quiz
from piper import PiperVoice
from piper.config import SynthesisConfig

q = run_quiz.q
LS, PAUSE, TRIES = 1.18, 0.32, 6
ASR_DIR = os.path.expanduser("~/asr/sherpa-onnx-whisper-small")
_V, _R = None, None

def _setup():
    global _V, _R
    if _V: return
    q.ensure_voice()
    _V = PiperVoice.load(q.VOICE)
    try:
        import sherpa_onnx
    except ImportError:
        subprocess.run(["pip", "install", "-q", "--break-system-packages", "sherpa-onnx"], check=True)
        import sherpa_onnx
    if not os.path.exists(ASR_DIR):
        os.makedirs(os.path.dirname(ASR_DIR), exist_ok=True)
        t = os.path.join(os.path.dirname(ASR_DIR), "b.tar.bz2")
        subprocess.run(["curl", "-sSL", "-o", t, "https://github.com/k2-fsa/sherpa-onnx/releases/download/"
                        "asr-models/sherpa-onnx-whisper-small.tar.bz2"], check=True)
        with tarfile.open(t) as f: f.extractall(os.path.dirname(ASR_DIR))
    p = ASR_DIR + "/small-"
    _R = sherpa_onnx.OfflineRecognizer.from_whisper(encoder=p + "encoder.int8.onnx", decoder=p + "decoder.int8.onnx",
                                                    tokens=p + "tokens.txt", language="de", task="transcribe", num_threads=2)

# Aussprache-Wörterbuch: Wort -> Lautschrift (IPA wie von Piper/espeak verwendet). Bei Bedarf ergänzen.
AUSSPRACHE = {
    "Dänemark": "dˈɛːnəmaɾk",
    "Kondo": "kˈɔndo",
}

def to_voice(t):
    for w, ipa in AUSSPRACHE.items():
        t = re.sub(rf"\b{w}\b", f"[[ {ipa} ]]", t)
    return t

def clean(t):
    t = re.sub(r"[„“”\"»«]", "", t)
    t = re.sub(r"(\w)-(\w)", lambda m: m.group(1) + m.group(2).lower(), t)     # Wohlfühl-Konzept -> Wohlfühlkonzept
    return t

def pieces(t):
    parts = [p.strip() for p in re.split(r"(?<=[.!?:])\s+", clean(t)) if p.strip()]
    return [p[:-1] + "." if p.endswith(":") else p for p in parts]

def _norm(t):
    m = {"1": "eins", "2": "zwei", "3": "drei", "4": "vier", "5": "fünf"}
    t = re.sub(r"[^a-zäöüß0-9]", "", t.lower().replace("ß", "ss"))
    return "".join(m.get(c, c) for c in t)

def cer(ref, hyp):
    r, h = _norm(ref), _norm(hyp); d = np.arange(len(h) + 1)
    for i in range(1, len(r) + 1):
        p, d[0] = d.copy(), i
        for j in range(1, len(h) + 1): d[j] = min(p[j] + 1, d[j - 1] + 1, p[j - 1] + (r[i - 1] != h[j - 1]))
    return d[len(h)] / max(1, len(r))

def synth(text):
    b = io.BytesIO(); w = wave.open(b, "wb")
    _V.synthesize_wav(to_voice(text), w, SynthesisConfig(length_scale=LS)); w.close()
    b.seek(0); r = wave.open(b); sr = r.getframerate()
    return np.frombuffer(r.readframes(r.getnframes()), np.int16).astype(np.float32) / 32768, sr

def hear(x, sr):
    y = np.interp(np.arange(0, len(x), sr / 16000), np.arange(len(x)), x).astype(np.float32)
    y = np.concatenate([np.zeros(1600, np.float32), y, np.zeros(3200, np.float32)])
    s = _R.create_stream(); s.accept_waveform(16000, y); _R.decode_stream(s); return s.result.text

def best(text):
    top = None
    for k in range(TRIES):
        x, sr = synth(text); h = hear(x, sr); e = cer(text, h)
        if top is None or e < top[0]: top = (e, x, sr, h)
        if e == 0: break
    return top

LOG = []
def speak(key, text):
    _setup()
    out, sr = [], 22050
    for i, p in enumerate(pieces(text)):
        e, x, sr, h = best(p)
        LOG.append((key, p, h, e))
        if i: out.append(np.zeros(int(PAUSE * sr), np.float32))
        out.append(x)
    x = np.concatenate(out)
    raw = os.path.join(q.WORK, f"raw_{key}.wav"); dst = os.path.join(q.WORK, f"v_{key}.wav")
    with wave.open(raw, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype(np.int16).tobytes())
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", raw, "-af", q.AF, "-ar", "44100", "-ac", "2", dst],
                   check=True, stdin=subprocess.DEVNULL)
    return dst, q.dur(dst)

q.speak = speak
