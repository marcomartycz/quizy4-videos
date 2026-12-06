#!/usr/bin/env python3
"""
quiz_v2.py – Quiz-Short „Version 2“ (ab 19.11.2026). quiz_short.py bleibt unverändert und liefert
Hand-mit-Stift-Sprite; run_quiz + voice_clear liefern die klare Thorsten-HQ-Stimme.

  * höchstens ~30 s, 5 Fragen leicht -> schwer, Frage 5 = Bonusfrage
  * Bild 1: großer Haken-Text oben + Frage 1 sofort sichtbar, kräftiger Themen-Hintergrund, kein Intro
  * je Frage: Stimme liest Frage + 3 Antworten, ~1,6 s Countdown-Balken mit Ticken,
    Hand von unten rechts hakt die richtige Antwort ab (+ Ding), Wisch zur nächsten Frage
  * vor Frage 5: Einblendung „BONUSFRAGE – die schafft fast keiner!“, währenddessen Kommentar-Aufruf
  * kein Outro: nach dem Abhaken der Bonusfrage wischt Frage 1 herein -> letztes Bild = erstes Bild (Loop)
  * Hintergrundmusik (synthetisch, unter die Stimme geduckt), Ticken, Ding, Wisch-Geräusche

Aufruf: python3 quiz_v2.py quiz.json Tiere-Quiz.mp4 [--stimme el_ordner --tempo 1.08]
        (--stimme: fertige Aufnahmen q0.mp3 … q4.mp3, z. B. von ElevenLabs; sonst Piper)
quiz.json: {"haken": "...", "farben": {"oben":[r,g,b],"unten":[r,g,b],"akzent":[r,g,b]},
            "deko": [emoji-codes], "fragen": [{"frage","antworten"[3],"richtig","bild","sprache"?}]}
Emoji-Bilder: emoji/<code>.png (Noto Emoji 512 px).
"""
import sys, os, math, json, subprocess, wave
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont, ImageFilter

import run_quiz
try:
    import voice_clear  # nur für Piper-Fallback nötig (ohne --stimme)
    voice_clear.LS, voice_clear.PAUSE = 0.97, 0.1
except Exception:
    voice_clear = None
q = run_quiz.q
W, H, FPS, SR = 1080, 1920, 30, 44100
HERE = os.path.dirname(os.path.abspath(__file__))
EMO = os.path.join(HERE, "..", "assets", "emoji")
THINK, CHECK, HOLD, SLIDE, SPLASH = 1.4, 0.3, 0.1, 0.28, 0.65

def fnt(kind, size):
    c = {"black": ["NotoSansCJK-Black.ttc", "DejaVuSans-Bold.ttf"],
         "bold": ["NotoSansCJK-Bold.ttc", "LiberationSans-Bold.ttf", "DejaVuSans-Bold.ttf"]}[kind]
    return ImageFont.truetype(q.find_font(c), size)

def emoji(code, size, rot=0):
    im = Image.open(os.path.join(EMO, code + ".png")).convert("RGBA").resize((size, size), Image.LANCZOS)
    return im.rotate(rot, expand=True, resample=Image.BICUBIC) if rot else im

def wrap(text, f, maxw):
    lines, cur = [], ""
    for w_ in text.split():
        t = (cur + " " + w_).strip()
        if f.getlength(t) <= maxw or not cur: cur = t
        else: lines.append(cur); cur = w_
    return lines + [cur]

def ease(t): t = min(1, max(0, t)); return t * t * (3 - 2 * t)

def prep(img):
    a = np.asarray(img).astype(np.float32) / 255
    return a[..., :3] * 255 * a[..., 3:4], a[..., 3:4]

def blit(fr, layer, dx=0, alpha=1.0):
    rgb, a = layer
    dx = int(round(dx))
    if abs(dx) >= W: return
    if dx >= 0: d0, d1, s0, s1 = dx, W, 0, W - dx
    else: d0, d1, s0, s1 = 0, W + dx, -dx, W
    A = a[:, s0:s1] * alpha
    fr[:, d0:d1] = fr[:, d0:d1] * (1 - A) + rgb[:, s0:s1] * alpha

# ------------------------------------------------------------------ Grafik
def background(cfg):
    top, bot = np.array(cfg["oben"], np.float32), np.array(cfg["unten"], np.float32)
    y = np.linspace(0, 1, H)[:, None, None]
    g = top * (1 - y) + bot * y
    xg = np.linspace(-1, 1, W)[None, :]; yy = np.linspace(0, 1, H)[:, None]
    g = g + 38 * np.exp(-(xg ** 2 * 1.3 + (yy - 0.45) ** 2 * 3.5))[..., None]
    g = g * (1 - 0.25 * (xg ** 2 * 0.6 + (yy - 0.5) ** 2))[..., None]
    img = Image.fromarray(np.clip(g, 0, 255).astype(np.uint8)).convert("RGBA")
    deco = cfg.get("deko", [])
    spots = [(-40, 330, 220, -18), (880, 300, 230, 16), (-70, 1000, 240, 12), (900, 900, 220, -14),
             (-30, 1640, 260, -10), (850, 1600, 270, 18), (400, -60, 200, 8), (430, 1760, 220, -6)]
    for k, (x, y_, s, r) in enumerate(spots):
        if not deco: break
        e = emoji(deco[k % len(deco)], s, r)
        a = np.asarray(e).copy(); a[..., 3] = (a[..., 3] * 0.16).astype(np.uint8)
        img.alpha_composite(Image.fromarray(a), (x, y_))
    return img

def header(img, text, acc):
    d = ImageDraw.Draw(img)
    f = fnt("black", 104)
    lines = wrap(text, f, 960)
    if len(lines) > 2: f = fnt("black", 84); lines = wrap(text, f, 960)
    L = Image.new("RGBA", (W, 420), (0, 0, 0, 0)); dl = ImageDraw.Draw(L)
    y = 200 - (len(lines) - 1) * 62
    for ln in lines:
        dl.text((W / 2, y), ln, font=f, fill=tuple(acc), anchor="mm", stroke_width=11, stroke_fill=(20, 20, 20))
        y += 124
    sh = Image.new("RGBA", L.size, (0, 0, 0, 0)); sh.putalpha(L.getchannel("A").filter(ImageFilter.GaussianBlur(10)).point(lambda v: v * 0.55))
    L = L.rotate(-2.5, resample=Image.BICUBIC, center=(W / 2, 200)); sh = sh.rotate(-2.5, resample=Image.BICUBIC, center=(W / 2, 200))
    img.alpha_composite(sh, (6, 12)); img.alpha_composite(L, (0, 0))
    return img

CARD = (60, 470, 1020, 900)
PILL_X0, PILL_X1, PILL_Y0, PILL_H, PILL_GAP = 60, 940, 945, 132, 32
BAR = (60, 1418, 940, 1452)
GREEN, ORANGE, RED, DARK = (34, 197, 94), (255, 138, 0), (230, 40, 50), (28, 32, 40)

def pill_box(k):
    y0 = PILL_Y0 + k * (PILL_H + PILL_GAP)
    return PILL_X0, y0, PILL_X1, y0 + PILL_H

def scene(i, qd, n, revealed, acc):
    L = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(L)
    bonus = i == n - 1 and n >= 5
    # Chip
    chip = "BONUSFRAGE  5/5" if bonus else f"FRAGE {i + 1}/{n}"
    fc = fnt("black", 44); cw = fc.getlength(chip) + 70
    d.rounded_rectangle([W / 2 - cw / 2, 368, W / 2 + cw / 2, 438], 35, fill=RED if bonus else DARK)
    d.text((W / 2, 401), chip, font=fc, fill="white", anchor="mm")
    # Karte mit Schatten
    sh = Image.new("RGBA", (W, H), (0, 0, 0, 0)); ImageDraw.Draw(sh).rounded_rectangle([c + o for c, o in zip(CARD, (0, 14, 0, 14))], 50, fill=(0, 0, 0, 110))
    L.alpha_composite(sh.filter(ImageFilter.GaussianBlur(16)))
    d.rounded_rectangle(CARD, 50, fill=(255, 255, 255, 255))
    e = emoji(qd["bild"], 150); L.alpha_composite(e, (W // 2 - 75, CARD[1] + 22))
    for fs in (68, 62, 56, 50):
        f = fnt("black", fs); lines = wrap(qd["frage"], f, CARD[2] - CARD[0] - 90)
        if len(lines) <= 3: break
    lh = fs * 1.22; yc = (CARD[1] + 175 + CARD[3]) / 2; y = yc - (len(lines) - 1) * lh / 2
    for ln in lines:
        d.text((W / 2, y), ln, font=f, fill=DARK, anchor="mm"); y += lh
    # Antworten
    for k, ans in enumerate(qd["antworten"]):
        x0, y0, x1, y1 = pill_box(k); ok = k == qd["richtig"]
        sh = Image.new("RGBA", (W, H), (0, 0, 0, 0)); ImageDraw.Draw(sh).rounded_rectangle([x0, y0 + 9, x1, y1 + 9], PILL_H // 2, fill=(0, 0, 0, 90))
        L.alpha_composite(sh.filter(ImageFilter.GaussianBlur(8)))
        if revealed and ok: fill, tc, cc, lc = GREEN + (255,), "white", (255, 255, 255), GREEN
        elif revealed: fill, tc, cc, lc = (255, 255, 255, 120), (110, 110, 110), (170, 170, 170), (255, 255, 255)
        else: fill, tc, cc, lc = (255, 255, 255, 255), DARK, ORANGE, (255, 255, 255)
        d.rounded_rectangle([x0, y0, x1, y1], PILL_H // 2, fill=fill)
        r = PILL_H / 2 - 14; cx, cy = x0 + 14 + r, (y0 + y1) / 2
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=cc)
        d.text((cx, cy + 2), "ABC"[k], font=fnt("black", 60), fill=lc, anchor="mm")
        fa = 66
        while fnt("bold", fa).getlength(ans) > x1 - (cx + r + 30) - 110 and fa > 40: fa -= 2
        d.text((cx + r + 30, cy + 2), ans, font=fnt("bold", fa), fill=tc, anchor="lm")
    # Balken-Spur
    d.rounded_rectangle(BAR, 17, fill=(0, 0, 0, 90))
    if bonus:   # Kommentar-Aufruf
        bx0, by0, bx1, by1 = 60, 1488, 940, 1632
        d.rounded_rectangle([bx0, by0 + 8, bx1, by1 + 8], 34, fill=(0, 0, 0, 90))
        d.rounded_rectangle([bx0, by0, bx1, by1], 34, fill=tuple(acc) + (255,))
        f1, f2 = fnt("black", 50), fnt("bold", 42)
        t1 = "Wie viele hattest du?"
        cxm = (bx0 + bx1) / 2; w1 = f1.getlength(t1); x_s = cxm - (w1 + 14 + 60) / 2
        d.text((x_s, by0 + 44), t1, font=f1, fill=DARK, anchor="lm")
        L.alpha_composite(emoji("1f447", 60), (int(x_s + w1 + 14), by0 + 12))
        d.text((cxm, by0 + 104), "Schreib's in die Kommentare", font=f2, fill=DARK, anchor="mm")
    return L

def splash_layer(acc):
    L = Image.new("RGBA", (W, 560), (0, 0, 0, 0)); d = ImageDraw.Draw(L)
    d.polygon([(-50, 90), (W + 50, 20), (W + 50, 470), (-50, 540)], fill=RED + (245,))
    d.text((W / 2, 225), "BONUSFRAGE", font=fnt("black", 136), fill=tuple(acc), anchor="mm", stroke_width=10, stroke_fill=(30, 10, 10))
    d.text((W / 2, 375), "die schafft fast keiner!", font=fnt("black", 66), fill="white", anchor="mm", stroke_width=5, stroke_fill=(60, 10, 10))
    return L.rotate(3, resample=Image.BICUBIC)

def check_path(k):
    x0, y0, x1, y1 = pill_box(k); cx, cy = x1 - 92, (y0 + y1) / 2
    A_, B_, C_ = (cx - 40, cy - 2), (cx - 10, cy + 30), (cx + 44, cy - 42)
    pts = [(A_[0] + (B_[0] - A_[0]) * t, A_[1] + (B_[1] - A_[1]) * t) for t in np.linspace(0, 1, 9)]
    pts += [(B_[0] + (C_[0] - B_[0]) * t, B_[1] + (C_[1] - B_[1]) * t - 6 * math.sin(math.pi * t)) for t in np.linspace(0, 1, 15)[1:]]
    return pts

def draw_check(fr, pts, dx):
    if len(pts) < 2: return
    m = np.zeros((H, W), np.uint8); m2 = np.zeros((H, W), np.uint8)
    arr = (np.array(pts) + [dx, 0]) * 16
    arr = arr.astype(np.int32).reshape(-1, 1, 2)
    cv2.polylines(m, [arr], False, 255, 30, cv2.LINE_AA, shift=4)
    cv2.polylines(m2, [arr], False, 255, 18, cv2.LINE_AA, shift=4)
    a = m.astype(np.float32)[..., None] / 255; b = m2.astype(np.float32)[..., None] / 255
    fr[:] = fr * (1 - a) + np.array([16, 90, 45], np.float32) * a
    fr[:] = fr * (1 - b) + 255 * b

def bar_fill(fr, p):
    x0, y0, x1, y1 = BAR; w = int((x1 - x0 - 8) * (1 - p))
    if w < 8: return
    col = np.array([34, 197, 94]) if p < 0.5 else np.array([255, 190, 0]) if p < 0.8 else np.array([235, 50, 50])
    m = Image.new("L", (W, 60), 0); ImageDraw.Draw(m).rounded_rectangle([x0 + 4, 4, x0 + 4 + w, 30], 13, fill=255)
    a = np.asarray(m).astype(np.float32)[..., None] / 255
    fr[y0:y0 + 60] = fr[y0:y0 + 60] * (1 - a) + col * a

# ------------------------------------------------------------------ Audio
def env(n, a=0.005, dec=8.0):
    t = np.arange(n) / SR; return np.minimum(1, t / a) * np.exp(-t * dec)

def add(buf, sig, t0):
    i = int(t0 * SR)
    if i < 0: sig = sig[-i:]; i = 0
    if i >= len(buf): return
    n = min(len(sig), len(buf) - i); buf[i:i + n] += sig[:n]

def tone(f, L, dec, amp, parts=((1, 1),)):
    t = np.arange(int(L * SR)) / SR
    return sum(a * np.sin(2 * np.pi * f * m * t) for m, a in parts) * env(len(t), 0.003, dec) * amp

def music(total):
    n = int(total * SR) + SR; out = np.zeros(n); r = np.random.default_rng(3)
    bpm = 118; beat = 60 / bpm
    hz = lambda m: 440 * 2 ** ((m - 69) / 12)
    prog = [(57, [57, 60, 64]), (53, [53, 57, 60]), (48, [55, 60, 64]), (55, [55, 59, 62])]   # Am F C G
    bar, t0 = 0, 0.0
    while t0 < total + 0.5:
        root, ch = prog[bar % 4]
        for b in range(4):
            tb = t0 + b * beat
            add(out, np.sin(2 * np.pi * (48 + 90 * np.exp(-np.arange(int(.25 * SR)) / SR * 28)) * np.arange(int(.25 * SR)) / SR)
                * env(int(.25 * SR), .002, 16) * .42, tb)                                       # Kick
            if b in (1, 3):
                nz = r.normal(0, 1, int(.2 * SR)); nz = nz - np.convolve(nz, np.ones(8) / 8, "same")
                add(out, nz * env(len(nz), .001, 22) * .16, tb)                                   # Clap
            for h in (0.5,):
                nz = np.diff(r.normal(0, 1, int(.05 * SR) + 1)); add(out, nz * env(len(nz), .001, 70) * .05, tb + h * beat)
            add(out, tone(hz(root - 12), beat * .9, 6, .30, ((1, 1), (2, .25))), tb)             # Bass
            add(out, tone(hz(root - 12), beat * .4, 9, .18, ((1, 1), (2, .25))), tb + beat / 2)
            for s in range(4):                                                                    # Pluck-Arpeggio
                m_ = ch[(b * 4 + s) % 3] + (12 if s % 2 else 0)
                add(out, tone(hz(m_), .3, 14, .07, ((1, 1), (2, .4), (3, .15))), tb + s * beat / 4)
        bar += 1; t0 += 4 * beat
    out = out[:int(total * SR)]
    return out / (np.abs(out).max() + 1e-9) * 0.6

def whoosh(L=0.32):
    r = np.random.default_rng(9); x = r.normal(0, 1, int(L * SR)); t = np.arange(len(x)) / SR
    y = np.zeros_like(x); a = 0
    for i in range(len(x)):
        k = 0.03 + 0.5 * (i / len(x)); a += k * (x[i] - a); y[i] = a
    return y * np.sin(np.pi * t / L) ** 2 * 0.5

def sfx(total, segs):
    out = np.zeros(int(total * SR) + SR); wh = whoosh()
    for s in segs:
        for k, tt in enumerate(np.arange(s["bar0"], s["rev"] - 0.05, 0.4)):
            add(out, tone(1700 if k % 2 == 0 else 1250, .06, 70, .28), tt)                          # Tick-Tack
        add(out, tone(1318.5, 1.2, 4.5, .32, ((1, 1), (2, .45), (3, .15))) + tone(1975.5, 1.2, 6, .18), s["rev"] + CHECK - 0.06)  # Ding
        add(out, wh, s["out0"] - 0.02)
        if s.get("splash") is not None:
            t = np.arange(int(.7 * SR)) / SR
            add(out, np.sin(2 * np.pi * (40 + 60 * np.exp(-t * 9)) * t) * env(len(t), .002, 5) * .7, s["splash"])   # Boom
            add(out, tone(880, .5, 5, .2, ((1, 1), (1.5, .6), (2, .3))), s["splash"] + 0.02)
    return out[:int(total * SR)]

def read_wav(p):
    with wave.open(p) as w:
        x = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768
        return x.reshape(-1, w.getnchannels()).mean(axis=1)

# ------------------------------------------------------------------ Hauptprogramm
STIMME, TEMPO = None, 1.0

def main():
    global STIMME, TEMPO
    args = sys.argv[1:]
    if "--stimme" in args: k = args.index("--stimme"); STIMME = args[k + 1]; del args[k:k + 2]
    if "--tempo" in args: k = args.index("--tempo"); TEMPO = float(args[k + 1]); del args[k:k + 2]
    quiz_path, out = args[0], args[1]
    quiz = json.load(open(quiz_path, encoding="utf-8"))
    fr_q = quiz["fragen"]; n = len(fr_q); cfg = quiz["farben"]; acc = cfg["akzent"]
    cfg = dict(cfg, deko=quiz.get("deko", []))

    # Stimme: entweder fertige Aufnahmen (z. B. ElevenLabs) aus --stimme <ordner>/q0.mp3 … q4.mp3 oder Piper
    texts = [qd.get("sprache") or f"{qd['frage']} {', '.join(qd['antworten'][:-1])} oder {qd['antworten'][-1]}?" for qd in fr_q]
    if STIMME:
        clips = []
        for i in range(n):
            src = os.path.join(STIMME, f"q{i}.mp3"); dst = os.path.join(q.WORK, f"v2ext_{i}.wav")
            af = ("silenceremove=start_periods=1:start_threshold=-42dB,silenceremove=stop_periods=-1:stop_duration=0.15:stop_threshold=-40dB:stop_silence=0.15,areverse,"
                  "silenceremove=start_periods=1:start_threshold=-42dB,silenceremove=stop_periods=-1:stop_duration=0.15:stop_threshold=-40dB:stop_silence=0.15,areverse,"
                  f"atempo={TEMPO},highpass=f=70,loudnorm=I=-15:TP=-1.5")
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", src, "-af", af, "-ar", "44100", "-ac", "2", dst], check=True)
            clips.append((dst, q.dur(dst)))
    else:
        clips = [voice_clear.speak(f"v2_{i}", t) for i, t in enumerate(texts)]

    # Zeitplan
    segs, t = [], 0.0
    for i in range(n):
        s = {"i": i, "t0": t, "splash": None}
        if i == n - 1 and n >= 5: s["splash"] = t; t += SPLASH
        s["vs"] = t + (0.06 if i == 0 else 0.1)
        s["bar0"] = s["vs"] + clips[i][1] - 0.15; s["rev"] = s["bar0"] + THINK
        s["out0"] = s["rev"] + CHECK + HOLD; s["out1"] = s["out0"] + SLIDE
        t = s["out1"]; segs.append(s)
    total = t

    # Ebenen
    bgimg = header(background(cfg), quiz["haken"], acc)
    BASE = np.asarray(bgimg.convert("RGB")).astype(np.float32)
    SC = [(prep(scene(i, qd, n, False, acc)), prep(scene(i, qd, n, True, acc))) for i, qd in enumerate(fr_q)]
    SPL = splash_layer(acc)
    CHK = [check_path(qd["richtig"]) for qd in fr_q]
    ENTRY = (W + 140, H + 300)
    base_pre = os.path.splitext(out)[0]

    def frame(tt):
        fr = BASE.copy()
        s = next((x for x in segs if x["t0"] <= tt < x["out1"]), segs[-1]); i = s["i"]
        dx = 0.0
        if tt >= s["out0"]: dx = -W * ease((tt - s["out0"]) / SLIDE)
        rv = (tt - s["rev"] - 0.04) / 0.14
        if rv <= 0: blit(fr, SC[i][0], dx)
        elif rv >= 1: blit(fr, SC[i][1], dx)
        else: blit(fr, SC[i][0], dx); blit(fr, SC[i][1], dx, rv)
        if s["bar0"] <= tt < s["rev"]: bar_fill(fr, (tt - s["bar0"]) / THINK)
        pts = CHK[i]
        if tt >= s["rev"]:
            p = min(1, (tt - s["rev"]) / CHECK); draw_check(fr, pts[:max(2, int(p * (len(pts) - 1)) + 1)], dx)
        if tt >= s["out0"]:
            blit(fr, SC[(i + 1) % n][0], dx + W)
        if s["splash"] is not None and s["splash"] <= tt < s["splash"] + SPLASH:
            e = tt - s["splash"]; a = min(1, e / 0.1) * min(1, (SPLASH - e) / 0.15)
            sc = 1.0 + 0.35 * max(0, 1 - e / 0.14)
            sp = SPL.resize((int(SPL.width * sc), int(SPL.height * sc)), Image.BILINEAR)
            fr *= 1 - 0.45 * a
            L = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            L.paste(sp, ((W - sp.width) // 2, 700 - (sp.height - 560) // 2), sp)
            blit(fr, prep(L), 0, a)
        # Hand
        hs, he = s["rev"] - 0.45, s["rev"] + CHECK + 0.55
        if hs <= tt < he:
            if tt < s["rev"]:
                f = ease((tt - hs) / 0.45); a_, b_ = ENTRY, pts[0]; lift = math.sin(math.pi * f) * 20
                pos = (a_[0] + (b_[0] - a_[0]) * f, a_[1] + (b_[1] - a_[1]) * f - lift)
            elif tt < s["rev"] + CHECK:
                p = (tt - s["rev"]) / CHECK; pos = pts[min(len(pts) - 1, int(p * (len(pts) - 1)))]; lift = 0
            else:
                f = ease((tt - s["rev"] - CHECK) / 0.55); a_, b_ = pts[-1], ENTRY; lift = math.sin(math.pi * f) * 20
                pos = (a_[0] + (b_[0] - a_[0]) * f, a_[1] + (b_[1] - a_[1]) * f - lift)
            q.place(fr, q.sh, pos[0], pos[1], 16 + lift * 0.8, 22 + lift * 0.8)
            q.place(fr, q.spr, pos[0], pos[1])
        return np.clip(fr, 0, 255).astype(np.uint8)

    Image.fromarray(frame(0.0)).save(base_pre + "_erstes_bild.png")
    silent = os.path.join(q.WORK, "v2_stumm.mp4")
    nfr = int(round(total * FPS))
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                          "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-crf", "18", "-preset", "veryfast",
                          "-pix_fmt", "yuv420p", silent], stdin=subprocess.PIPE)
    for k in range(nfr): p.stdin.write(frame(k / FPS).tobytes())
    p.stdin.close()
    if p.wait() != 0: sys.exit("Rendering fehlgeschlagen")
    total = nfr / FPS

    # Audio-Mix
    N = int(total * SR); voice = np.zeros(N + SR)
    for s, (path, _) in zip(segs, clips): add(voice, read_wav(path), s["vs"])
    voice = voice[:N]
    ev = cv2.GaussianBlur(np.abs(voice).astype(np.float32).reshape(1, -1), (0, 0), sigmaX=SR * 0.06, sigmaY=0.01).ravel()
    duck = 1 - 0.6 * np.clip(ev / (ev.max() + 1e-9) * 3, 0, 1)
    mix = voice * 0.9 + music(total)[:N] * 0.30 * duck + sfx(total, segs)[:N] * 0.8
    fade = np.ones(N); k = int(0.03 * SR); fade[:k] = np.linspace(0, 1, k); fade[-k:] = np.linspace(1, 0, k)
    mix = np.clip(mix * fade / max(1, np.abs(mix).max() / 0.95), -1, 1)
    aw = os.path.join(q.WORK, "v2_mix.wav")
    with wave.open(aw, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes(np.repeat((mix * 32767).astype(np.int16)[:, None], 2, axis=1).tobytes())
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", silent, "-i", aw, "-map", "0:v", "-map", "1:a", "-c:v", "copy",
                    "-af", "loudnorm=I=-14:TP=-1.5", "-ar", "44100", "-c:a", "aac", "-b:a", "192k", "-shortest",
                    "-movflags", "+faststart", out], check=True)

    # Sprechertext mit Zeitmarken
    with open(base_pre + "_sprechertext.txt", "w", encoding="utf-8") as f:
        for s, txt, (path, d) in zip(segs, texts, clips):
            if s["splash"] is not None: f.write(f"{s['splash']:05.2f} s  [Einblendung BONUSFRAGE – die schafft fast keiner!]\n")
            f.write(f"{s['vs']:05.2f}–{s['vs'] + d:05.2f} s  {txt}\n")
            f.write(f"{s['bar0']:05.2f}–{s['rev']:05.2f} s  [Countdown-Balken]   {s['rev']:05.2f} s  [Haken + Ding]\n")
        f.write(f"{total:05.2f} s  Ende -> nahtloser Loop zu Frage 1\n")
    for s in segs:
        Image.fromarray(frame(s["rev"] + CHECK + 0.1)).save(f"{base_pre}_check{s['i'] + 1}.png")
    print(f"Fertig: {out}  ({total:.2f} s)")
    for e in voice_clear.LOG: print("ASR:", e[0], "| CER %.2f |" % e[3], e[2])

if __name__ == "__main__":
    main()
