"""Startet quiz_short.py unverändert, aber mit klarer Stimme:
- Thorsten "high" (22 kHz) statt "low" (16 kHz)
- sauberer Klang statt Tonhöhen-/Echo-/Chorus-Effekt (der machte die Stimme schwer verständlich)
Aufruf wie quiz_short.py: python3 run_quiz.py quiz.json out.mp4 --vorlage papier_vorlage.jpg
"""
import os, quiz_short as q

q.VOICE = os.path.expanduser("~/.quiz_voice_hq/vits-piper-de_DE-thorsten-high/de_DE-thorsten-high.onnx")
q.AF = ("aresample=44100,highpass=f=70,"
        "equalizer=f=250:t=q:w=1:g=-2,equalizer=f=3200:t=q:w=1.2:g=2.5,"
        "acompressor=threshold=-22dB:ratio=3:attack=8:release=120,"
        "silenceremove=start_periods=1:start_threshold=-45dB,areverse,"
        "silenceremove=start_periods=1:start_threshold=-45dB,areverse,loudnorm=I=-15:TP=-1.5")
_orig_ensure = q.ensure_voice
def ensure_hq():
    q.VOICE, hq = os.path.expanduser("~/.quiz_voice/de-thorsten-low.onnx"), q.VOICE
    _orig_ensure()                      # installiert piper-tts falls nötig
    q.VOICE = hq
    if not os.path.exists(hq):
        import subprocess, tarfile
        d = os.path.expanduser("~/.quiz_voice_hq"); os.makedirs(d, exist_ok=True)
        tgz = os.path.join(d, "v.tar.bz2")
        subprocess.run(["curl", "-sSL", "-o", tgz, "https://github.com/k2-fsa/sherpa-onnx/releases/download/"
                        "tts-models/vits-piper-de_DE-thorsten-high.tar.bz2"], check=True)
        with tarfile.open(tgz) as t: t.extractall(d)
q.ensure_voice = ensure_hq

if __name__ == "__main__":
    q.main()
