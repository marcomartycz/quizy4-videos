#!/usr/bin/env python3
"""
quiz_v4.py – Quizy4-Short „Version 3 / TEST“: echte Fotos + Auflösung am Ende (1080x1920, ~18–22 s).
  * Frame 1: formatfüllendes Foto zu Frage 1 mit langsamem Zoom, Frage groß, A/B/C ploppen nacheinander auf,
    kleines Band „Nur 3 % schaffen 3/3!“ oben. Stimme startet sofort.
  * je Frage: Frage gesprochen -> ca. 2 s Ticken (Balken), KEINE Auflösung
  * Frage 3: Einblender „DIE SCHWERSTE!“
  * „AUFLÖSUNG!“: die 3 Fotos klein untereinander, Hand hakt nacheinander die richtigen Antworten ab (Ding)
  * Outro „Wie viele hattest du? 👇“, danach wischt Frage 1 herein (Loop)
Aufruf: python3 quiz_v4.py quiz.json Ausgabe.mp4 --stimme <ordner> --fotos <ordner> [--tempo 1.1 --tempo-aufl 1.3]
  Stimme: q0..q2.mp3, aufl.mp3, r0..r2.mp3, outro.mp3
  Fotos:  q1.jpg q2.jpg q3.jpg (Hochformat), optional t1..t3.png = ganzes Motiv für die Auflösung (z. B. Flagge).
          Fehlt ein Foto, wird ein klar markierter PLATZHALTER gezeichnet.
  --ohne-outro  = Video endet direkt nach der Auflösung (kein Outro, kein Loop-Wisch).
  quiz.json "hinweis": kleiner Text unten bei Frage 1, z. B. "Auflösung am Ende!"
  --musik-pegel 0.4 = Musik lauter (Standard 0.24), Absenkung unter der Stimme dann nur 45 %.
  --musik spannung = spannende Moll-Quizmusik statt Standard-Pop.
  quiz.json je Frage: "pop":[tA,tB,tC] (s ab Stimmeinsatz, Antworten ploppen beim Vorlesen), "haken_bei": s ab Clip r<i>.
  quiz.json "aufl_banner": [Zeile1, Zeile2, Emoji] wird vor der Auflösung eingeblendet.
  --sofort = Antwort direkt nach der Denkpause jeder Frage (grüne Pille + Haken + Stimme r<i>), keine Sammel-Auflösung.
  quiz.json "outro_banner": [Zeile1, Zeile2, Emoji] für das Outro.
  Videos: fotos/q1.mp4..q3.mp4 werden statt Fotos formatfüllend abgespielt; je Frage "video_zoom": [zoom, cx, cy].
  --denkzeit 3.0 = Ticken/Denkpause je Frage in Sekunden (Standard 1.6).
quiz.json: {"haken","fragen":[{"frage","antworten"[3],"richtig","bild"(Emoji für Platzhalter),"kurz"(Kurztext Auflösung)}],
            "farben":{"oben","unten","akzent"}}
"""
import sys, os, math, json, subprocess, wave
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFilter
import quiz_v2 as v2
import musik
MUSIK = "standard"; MPEGEL = 0.24; DUCK = 0.6
q = v2.q
fnt, emoji, wrap, ease, prep, blit = v2.fnt, v2.emoji, v2.wrap, v2.ease, v2.prep, v2.blit
W, H, FPS, SR = 1080, 1920, 30, 44100
THINK, XF = 1.6, 0.18
GREEN, ORANGE, RED, DARK, YEL = (34, 197, 94), (255, 138, 0), (230, 40, 50), (28, 32, 40), (255, 214, 0)

# ------------------------------------------------------------------ Fotos
def load_photo(path, qd, cfg):
    if path and os.path.exists(path):
        im = Image.open(path).convert("RGB")
        s = max(W * 1.12 / im.width, H * 1.12 / im.height)
        im = im.resize((int(im.width * s), int(im.height * s)), Image.LANCZOS)
        x0, y0 = (im.width - int(W * 1.12)) // 2, (im.height - int(H * 1.12)) // 2
        return np.asarray(im.crop((x0, y0, x0 + int(W * 1.12), y0 + int(H * 1.12)))).astype(np.float32), True
    # Platzhalter (deutlich markiert – NICHT veröffentlichen)
    w, h = int(W * 1.12), int(H * 1.12)
    top, bot = np.array(cfg["oben"], np.float32), np.array(cfg["unten"], np.float32)
    y = np.linspace(0, 1, h)[:, None, None]
    img = Image.fromarray(np.clip(top * (1 - y) + bot * y + np.zeros((1, w, 1)), 0, 255).astype(np.uint8)).convert("RGBA")
    e = emoji(qd["bild"], 760); img.alpha_composite(e, (w // 2 - 380, h // 2 - 300))
    d = ImageDraw.Draw(img); d.rounded_rectangle([w // 2 - 330, h - 330, w // 2 + 330, h - 250], 30, fill=(0, 0, 0, 160))
    d.text((w // 2, h - 290), "FOTO-PLATZHALTER", font=fnt("black", 52), fill="white", anchor="mm")
    return np.asarray(img.convert("RGB")).astype(np.float32), False

def kenburns(P, p):
    s = 1.0 + 0.10 * p                      # 1.00 -> 1.10
    cw, ch = W * 1.12 / s, H * 1.12 / s
    cx, cy = P.shape[1] / 2, P.shape[0] / 2 - 20 * p
    M = np.float32([[W / cw, 0, -(cx - cw / 2) * W / cw], [0, H / ch, -(cy - ch / 2) * H / ch]])
    return cv2.warpAffine(P, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)

# ------------------------------------------------------------------ Ebenen
SHADE = None
PILL_A = 245; SHADE_K = 1.0      # quiz.json "transparent": true -> Antworten halb durchsichtig, weniger Abdunkelung

def load_video(path, zoom=1.0, cx=0.5, cy=0.5):
    """Clip (z. B. aus Google Flow) formatfüllend laden: cover-fit auf 1080x1920, optional Zoom auf das Tier."""
    cap = cv2.VideoCapture(path); fps = cap.get(cv2.CAP_PROP_FPS) or 24; frames = []
    while True:
        ok, f = cap.read()
        if not ok: break
        f = cv2.cvtColor(f, cv2.COLOR_BGR2RGB); h, w = f.shape[:2]; s = max(W / w, H / h) * zoom
        cw, ch = W / s, H / s; x0 = min(max(cx * w - cw / 2, 0), w - cw); y0 = min(max(cy * h - ch / 2, 0), h - ch)
        frames.append(cv2.resize(f[int(y0):int(y0 + ch), int(x0):int(x0 + cw)], (W, H), interpolation=cv2.INTER_CUBIC))
    return frames, fps
HINWEIS = None
def shade_layer():
    a = np.zeros((H, W, 1), np.float32); y = np.linspace(0, 1, H)[:, None, None]
    a += 0.72 * np.clip(1 - (y - 0.0) / 0.42, 0, 1) ** 1.3          # oben dunkel für Frage
    a += 0.70 * np.clip((y - 0.52) / 0.48, 0, 1) ** 1.1             # unten dunkel für Antworten
    return np.zeros((H, W, 3), np.float32), np.clip(a * SHADE_K, 0, 0.85)

def question_layer(i, qd, hook, acc, n):
    L = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(L)
    if i == 0:
        f = fnt("black", 46); t = hook; w = f.getlength(t) + 60
        d.rounded_rectangle([W / 2 - w / 2, 70, W / 2 + w / 2, 140], 35, fill=(0, 0, 0, 170))
        d.text((W / 2, 105), t, font=f, fill=YEL, anchor="mm")
    if i == 0 and HINWEIS:
        fh = fnt("black", 50); wh_ = fh.getlength(HINWEIS) + 70
        d.rounded_rectangle([W / 2 - wh_ / 2, 1822, W / 2 + wh_ / 2, 1892], 35, fill=(0, 0, 0, 175))
        d.text((W / 2, 1857), HINWEIS, font=fh, fill=YEL, anchor="mm")
    chip = TXT["schwerste"] if i == n - 1 else f"{CHIP} {i + 1}/{n}"
    fc = fnt("black", 46); cw = fc.getlength(chip) + 70
    d.rounded_rectangle([W / 2 - cw / 2, 175, W / 2 + cw / 2, 245], 35, fill=RED if i == n - 1 else (255, 255, 255, 235))
    d.text((W / 2, 210), chip, font=fc, fill="white" if i == n - 1 else DARK, anchor="mm")
    for fs in (96, 88, 80, 72):
        f = fnt("black", fs); lines = wrap(qd["frage"], f, W - 120)
        if len(lines) <= 3: break
    y = 300 + fs * 0.6
    for ln in lines:
        d.text((W / 2, y), ln, font=f, fill="white", anchor="mm", stroke_width=max(8, fs // 10), stroke_fill=(10, 10, 10)); y += fs * 1.15
    return L

PX0, PX1, PY0, PH, PG = 70, 1010, 1240, 150, 34
def pill_img(k, ans, col=None):
    L = Image.new("RGBA", (PX1 - PX0 + 40, PH + 40), (0, 0, 0, 0)); d = ImageDraw.Draw(L)
    d.rounded_rectangle([20, 28, PX1 - PX0 + 20, PH + 28], PH // 2, fill=(0, 0, 0, 120))
    d.rounded_rectangle([20, 20, PX1 - PX0 + 20, PH + 20], PH // 2, fill=(col + (min(255, PILL_A + 30),)) if col else (255, 255, 255, PILL_A))
    r = PH / 2 - 14; cx, cy = 20 + 14 + r, 20 + PH / 2
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=ORANGE); d.text((cx, cy + 3), "ABC"[k], font=fnt("black", 70), fill="white", anchor="mm")
    fa = 80
    while fnt("black", fa).getlength(ans) > PX1 - PX0 - 2 * r - 90 - (120 if col else 0) and fa > 40: fa -= 2
    d.text((cx + r + 32, cy + 2), ans, font=fnt("black", fa), fill="white" if col else DARK, anchor="lm", stroke_width=3 if col else 0, stroke_fill=(20, 90, 45))
    return np.asarray(L)

def over(fr, rgba, x, y, alpha=1.0, scale=1.0):
    if scale != 1.0:
        rgba = cv2.resize(rgba, None, fx=scale, fy=scale, interpolation=cv2.INTER_LINEAR)
        x += int((1 - scale) * rgba.shape[1] / scale / 2); y += int((1 - scale) * rgba.shape[0] / scale / 2)
    h, w = rgba.shape[:2]; x0, y0, x1, y1 = max(x, 0), max(y, 0), min(x + w, W), min(y + h, H)
    if x1 <= x0 or y1 <= y0: return
    s = rgba[y0 - y:y1 - y, x0 - x:x1 - x].astype(np.float32); a = s[..., 3:4] / 255 * alpha
    fr[y0:y1, x0:x1] = fr[y0:y1, x0:x1] * (1 - a) + s[..., :3] * a

def bar(fr, p):
    x0, y0, x1, y1 = 70, 1770, 1010, 1806; w = int((x1 - x0 - 8) * (1 - p))
    fr[y0:y1, x0:x1] = fr[y0:y1, x0:x1] * 0.5
    if w < 8: return
    col = np.array([34, 197, 94]) if p < 0.4 else np.array([255, 190, 0]) if p < 0.75 else np.array([235, 50, 50])
    fr[y0 + 4:y1 - 4, x0 + 4:x0 + 4 + w] = col

def splash():
    L = Image.new("RGBA", (W, 420), (0, 0, 0, 0)); d = ImageDraw.Draw(L)
    d.polygon([(-50, 70), (W + 50, 10), (W + 50, 350), (-50, 410)], fill=RED + (240,))
    d.text((W / 2, 205), TXT["schwerste"], font=fnt("black", 120), fill=YEL, anchor="mm", stroke_width=10, stroke_fill=(30, 10, 10))
    return np.asarray(L.rotate(3, resample=Image.BICUBIC))

ROWS = [(300, 650), (700, 1050), (1100, 1450)]
CHIP = "FRAGE"
TXT = {"schwerste": "DIE SCHWERSTE!", "aufl": "AUFLÖSUNG!"}   # quiz.json "texte" überschreibt (z. B. Englisch)
def set_rows(n):          # Auflösungs-Zeilen für n Fragen (3 = Standardlayout)
    global ROWS
    if n == 3: return
    top, bot, gap = 290, 1545, 18; h = (bot - top - gap * (n - 1)) / n
    ROWS = [(int(top + k * (h + gap)), int(top + k * (h + gap) + h)) for k in range(n)]
def pill_box(y0, y1):     # (Text-y, Pillen-Oberkante, Pillen-Unterkante) je nach Zeilenhöhe
    h = y1 - y0
    return (y0 + 70, y1 - 140, y1 - 30) if h >= 300 else (y0 + 42, y1 - 118, y1 - 16)
def reveal_layers(qs, photos, thumbs=None):
    base = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(base)
    d.text((W / 2, 175), TXT["aufl"], font=fnt("black", 130), fill=YEL, anchor="mm", stroke_width=12, stroke_fill=(15, 15, 15))
    rows_q, rows_a = [], []
    for k, (qd, P) in enumerate(zip(qs, photos)):
        y0, y1 = ROWS[k]
        if thumbs and thumbs[k] is not None:   # ganze Flagge/Grafik einpassen statt Ausschnitt
            th = Image.new("RGB", (280, y1 - y0), (30, 38, 56)); fl = thumbs[k].copy(); fl.thumbnail((240, y1 - y0 - 60), Image.LANCZOS)
            sh_ = Image.new("RGBA", th.size, (0, 0, 0, 0)); ImageDraw.Draw(sh_).rectangle([(280 - fl.width) // 2 + 6, (th.height - fl.height) // 2 + 8, (280 + fl.width) // 2 + 6, (th.height + fl.height) // 2 + 8], fill=(0, 0, 0, 140))
            th = th.convert("RGBA"); th.alpha_composite(sh_.filter(ImageFilter.GaussianBlur(6))); th = th.convert("RGB"); th.paste(fl, ((280 - fl.width) // 2, (th.height - fl.height) // 2))
        else:
            th = Image.fromarray(np.clip(P, 0, 255).astype(np.uint8)); s = (y1 - y0) / th.height * 1.0
            th = th.resize((int(th.width * s), y1 - y0), Image.LANCZOS); cx = th.width // 2
            th = th.crop((cx - 140, 0, cx + 140, y1 - y0))
        m = Image.new("L", th.size, 0); ImageDraw.Draw(m).rounded_rectangle([0, 0, th.width, th.height], 36, fill=255)
        sh = Image.new("RGBA", (W, H), (0, 0, 0, 0)); ImageDraw.Draw(sh).rounded_rectangle([60, y0 + 10, 1020, y1 + 10], 40, fill=(0, 0, 0, 120))
        base.alpha_composite(sh.filter(ImageFilter.GaussianBlur(12)))
        d.rounded_rectangle([60, y0, 1020, y1], 40, fill=(255, 255, 255, 240))
        base.paste(th, (60, y0), m)
        tx = 380; f = fnt("black", 46); lines = wrap(qd.get("kurz", qd["frage"]), f, 600)
        yy, _, _ = pill_box(y0, y1)
        for ln in lines[:3 if y1 - y0 >= 300 else 1]: d.text((tx, yy), ln, font=f, fill=DARK, anchor="lm"); yy += 56
        for state in (0, 1):
            L = Image.new("RGBA", (W, H), (0, 0, 0, 0)); dl = ImageDraw.Draw(L)
            _, py0, py1 = pill_box(y0, y1); px0, px1 = tx, 1000
            k_ = qd["richtig"]; ans = qd["antworten"][k_]
            dl.rounded_rectangle([px0, py0, px1, py1], 55, fill=(GREEN if state else (230, 230, 230)) + (255,))
            r = min(41, (py1 - py0) // 2 - 12); cx_, cy_ = px0 + 14 + r, (py0 + py1) / 2
            dl.ellipse([cx_ - r, cy_ - r, cx_ + r, cy_ + r], fill=(255, 255, 255) if state else ORANGE)
            dl.text((cx_, cy_ + 2), "ABC"[k_] if state else "?", font=fnt("black", 56), fill=GREEN if state else "white", anchor="mm")
            fa = 60
            while fnt("black", fa).getlength(ans) > 860 - (cx_ + r + 22) and fa > 34: fa -= 2
            dl.text((cx_ + r + 22, cy_ + 2), ans if state else "…", font=fnt("black", fa), fill="white" if state else (120, 120, 120), anchor="lm")
            (rows_a if state else rows_q).append(prep(L))
    return prep(base), rows_q, rows_a

def check_pts(k):
    y0, y1 = ROWS[k]; _, py0, py1 = pill_box(y0, y1); cx, cy = 925, (py0 + py1) / 2
    A_, B_, C_ = (cx - 38, cy - 2), (cx - 10, cy + 28), (cx + 40, cy - 38)
    pts = [(A_[0] + (B_[0] - A_[0]) * t, A_[1] + (B_[1] - A_[1]) * t) for t in np.linspace(0, 1, 9)]
    return pts + [(B_[0] + (C_[0] - B_[0]) * t, B_[1] + (C_[1] - B_[1]) * t - 6 * math.sin(math.pi * t)) for t in np.linspace(0, 1, 15)[1:]]

def draw_check(fr, pts):
    if len(pts) < 2: return
    xs = [p[0] for p in pts]; ys = [p[1] for p in pts]; x0, y0, x1, y1 = int(min(xs)) - 30, int(min(ys)) - 30, int(max(xs)) + 30, int(max(ys)) + 30
    m = np.zeros((y1 - y0, x1 - x0), np.uint8); m2 = m.copy(); arr = ((np.array(pts) - [x0, y0]) * 16).astype(np.int32).reshape(-1, 1, 2)
    cv2.polylines(m, [arr], False, 255, 30, cv2.LINE_AA, shift=4); cv2.polylines(m2, [arr], False, 255, 18, cv2.LINE_AA, shift=4)
    a = m[..., None] / 255.; b = m2[..., None] / 255.; roi = fr[y0:y1, x0:x1]
    roi[:] = roi * (1 - a) + np.array([16, 90, 45]) * a; roi[:] = roi * (1 - b) + 255 * b

def outro_banner(t="Wie viele hattest du?", t2="Schreib's in die Kommentare", emo="1f447"):
    L = Image.new("RGBA", (W, 330), (0, 0, 0, 0)); d = ImageDraw.Draw(L)
    d.rounded_rectangle([40, 20, W - 40, 310], 50, fill=(0, 0, 0, 150)); d.rounded_rectangle([40, 0, W - 40, 290], 50, fill=YEL + (255,))
    fs1 = 84
    while fnt("black", fs1).getlength(t) > W - 140 and fs1 > 50: fs1 -= 2
    f = fnt("black", fs1); d.text((W / 2, 95), t, font=f, fill=DARK, anchor="mm")
    fs2 = 54
    while fnt("black", fs2).getlength(t2) > W - 260 and fs2 > 34: fs2 -= 2
    f2 = fnt("black", fs2); w2 = f2.getlength(t2)
    d.text((W / 2 - 40, 205), t2, font=f2, fill=DARK, anchor="mm"); L.alpha_composite(emoji(emo, 70), (int(W / 2 - 40 + w2 / 2 + 12), 168))
    return np.asarray(L)

def prep_clip(src, dst, tempo):
    af = ("silenceremove=start_periods=1:start_threshold=-42dB,areverse,silenceremove=start_periods=1:start_threshold=-42dB,areverse,"
          f"atempo={tempo},highpass=f=70,loudnorm=I=-15:TP=-1.5")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", src, "-af", af, "-ar", str(SR), "-ac", "1", dst], check=True)
    return dst, q.dur(dst)

# ------------------------------------------------------------------ Hauptprogramm
def main():
    a = sys.argv[1:]; tempo = 1.0; fotos = None; tempo_a = None
    global THINK
    k = a.index("--stimme"); stimme = a[k + 1]; del a[k:k + 2]
    if "--fotos" in a: k = a.index("--fotos"); fotos = a[k + 1]; del a[k:k + 2]
    global MUSIK, MPEGEL, DUCK
    if "--musik-pegel" in a: k = a.index("--musik-pegel"); MPEGEL = float(a[k + 1]); DUCK = 0.45; del a[k:k + 2]
    if "--musik" in a: k = a.index("--musik"); MUSIK = a[k + 1]; del a[k:k + 2]
    sofort = "--sofort" in a
    if sofort: a.remove("--sofort")
    ohne_outro = "--ohne-outro" in a
    if ohne_outro: a.remove("--ohne-outro")
    if "--denkzeit" in a: k = a.index("--denkzeit"); THINK = float(a[k + 1]); del a[k:k + 2]
    if "--tempo-aufl" in a: k = a.index("--tempo-aufl"); tempo_a = float(a[k + 1]); del a[k:k + 2]
    if "--tempo" in a: k = a.index("--tempo"); tempo = float(a[k + 1]); del a[k:k + 2]
    tempo_a = tempo_a or tempo
    global HINWEIS, CHIP
    quiz = json.load(open(a[0], encoding="utf-8")); HINWEIS = quiz.get("hinweis"); globals().update(PILL_A=175, SHADE_K=0.55) if quiz.get("transparent") else None; CHIP = quiz.get("chip", "FRAGE"); TXT.update(quiz.get("texte", {})); set_rows(len(quiz["fragen"])); out = a[1]; qs = quiz["fragen"]; n = len(qs); cfg = quiz["farben"]
    tag = os.path.basename(os.path.normpath(stimme)); P = lambda nm: os.path.join(q.WORK, f"v4_{tag}_{nm}.wav")
    qd_pop = [qd.get("pop") for qd in qs]
    QC = [prep_clip(os.path.join(stimme, f"q{i}.mp3"), P(f"q{i}"), tempo) for i in range(n)]
    AU = None if sofort else prep_clip(os.path.join(stimme, "aufl.mp3"), P("aufl"), tempo_a)
    RC = [prep_clip(os.path.join(stimme, f"r{i}.mp3"), P(f"r{i}"), tempo_a) for i in range(n)]
    OC = None if ohne_outro else prep_clip(os.path.join(stimme, "outro.mp3"), P("outro"), tempo_a)
    PH_ = [load_photo(os.path.join(fotos, f"q{i + 1}.jpg") if fotos else None, qs[i], cfg) for i in range(n)]
    VIDS = []
    for i in range(n):
        vp = os.path.join(fotos, f"q{i + 1}.mp4") if fotos else None
        VIDS.append(load_video(vp, *qs[i].get("video_zoom", [1.0, 0.5, 0.5])) if vp and os.path.exists(vp) else None)
        if VIDS[-1]:   # Standbild aus dem Clip als "Foto" (für Thumbnails/Auflösung)
            fr0 = Image.fromarray(VIDS[-1][0][len(VIDS[-1][0]) // 3]); PH_[i] = (np.asarray(fr0.resize((int(W * 1.12), int(H * 1.12)))).astype(np.float32), True)
    photos = [p for p, _ in PH_]; real = all(r for _, r in PH_)

    segs, t = [], 0.0
    for i in range(n):
        s = {"i": i, "t0": t, "vs": t + (0.0 if i == 0 else 0.08)}
        s["bar0"] = s["vs"] + QC[i][1] + 0.05; s["end"] = s["think_end"] = s["bar0"] + THINK
        if sofort: s["vr"] = s["think_end"] + 0.1; s["end"] = s["vr"] + RC[i][1] + 0.45   # Antwort direkt nach der Denkpause
        t = s["end"]; segs.append(s)
    if sofort:
        R = {"t0": t, "va": t}; R["vr"] = [x["vr"] for x in segs]; tt = t + 0.05
    else:
        R = {"t0": t, "va": t + 0.1}; tt = R["va"] + AU[1]; R["vr"] = []
        for i in range(n): R["vr"].append(tt); tt += RC[i][1] + 0.04
    RT = [R["vr"][i] + qs[i].get("haken_bei", 0.12) for i in range(n)]
    if ohne_outro: R["vo"] = 1e9; R["end"] = RT[-1] + 0.3 + 0.75; total = R["end"]   # endet direkt nach Auflösung
    else: R["vo"] = tt; R["end"] = R["vo"] + OC[1] + 0.05; total = R["end"] + 0.3

    SH = shade_layer(); QL = [prep(question_layer(i, qd, quiz["haken"], cfg["akzent"], n)) for i, qd in enumerate(qs)]
    PILLS = [[pill_img(k_, ans) for k_, ans in enumerate(qd["antworten"])] for qd in qs]
    SPL = splash()
    TH = [Image.open(os.path.join(fotos, f"t{i + 1}.png")).convert("RGB") if fotos and os.path.exists(os.path.join(fotos, f"t{i + 1}.png")) else None for i in range(n)]
    RB, RQ, RA = reveal_layers(qs, photos, TH); CH = [check_pts(i) for i in range(n)]; OB = outro_banner(*quiz["outro_banner"]) if quiz.get("outro_banner") else outro_banner()
    PILLS_OK = [pill_img(qd["richtig"], qd["antworten"][qd["richtig"]], GREEN) for qd in qs]
    AB = outro_banner(*quiz["aufl_banner"]) if quiz.get("aufl_banner") else None
    bgR = cv2.GaussianBlur(kenburns(photos[0], 0.5), (0, 0), 25) * 0.35
    ENTRY = (W + 140, H + 300)

    def q_frame(i, tt):
        s = segs[i]; e = max(0.0, tt - s["t0"]); dur = s["end"] - s["t0"]
        if VIDS[i]:     # Video formatfüllend, bei Bedarf leicht verlangsamt, damit es den ganzen Abschnitt füllt
            fl, fps_ = VIDS[i]; cd = len(fl) / fps_; sp = min(1.0, cd / (dur + 0.2))
            fr = fl[min(len(fl) - 1, int(e * sp * fps_))].astype(np.float32)
        else: fr = kenburns(photos[i], min(1, e / (dur + 0.6)))
        blit(fr, SH); blit(fr, QL[i])
        for k_ in range(3):
            pt = (tt - s["vs"] - qd_pop[i][k_]) if qd_pop[i] else (e - (0.35 + 0.22 * k_) if i else e - (0.15 + 0.2 * k_))
            if pt > 0:
                sc = 0.6 + 0.4 * ease(pt / 0.14) + 0.06 * math.sin(min(pt, 0.3) / 0.3 * math.pi)
                rk = sofort and tt >= RT[i]; ok = k_ == qs[i]["richtig"]
                if rk and ok: over(fr, PILLS_OK[i], PX0 - 20, PY0 + k_ * (PH + PG) - 20, 1, 1 + 0.06 * math.sin(min(1, (tt - RT[i]) / 0.25) * math.pi))
                else: over(fr, PILLS[i][k_], PX0 - 20, PY0 + k_ * (PH + PG) - 20, min(1, pt / 0.08) * (0.4 if rk else 1), sc)
        if sofort and tt >= RT[i] - 0.45: sofort_check(fr, i, tt)
        if s["bar0"] <= tt < s["think_end"]: bar(fr, (tt - s["bar0"]) / THINK)
        if i == n - 1 and e < 0.75:
            al = min(1, e / 0.08) * min(1, (0.75 - e) / 0.15); sc = 1 + 0.3 * max(0, 1 - e / 0.12)
            over(fr, SPL, 0, 700, al, sc)
        return fr

    def pill_check_pts(i):
        k_ = qs[i]["richtig"]; cy = PY0 + k_ * (PH + PG) + PH / 2; cx = PX1 - 80
        A_, B_, C_ = (cx - 38, cy - 2), (cx - 10, cy + 28), (cx + 40, cy - 38)
        pts = [(A_[0] + (B_[0] - A_[0]) * t_, A_[1] + (B_[1] - A_[1]) * t_) for t_ in np.linspace(0, 1, 9)]
        return pts + [(B_[0] + (C_[0] - B_[0]) * t_, B_[1] + (C_[1] - B_[1]) * t_ - 6 * math.sin(math.pi * t_)) for t_ in np.linspace(0, 1, 15)[1:]]
    PCH = [pill_check_pts(i) for i in range(n)] if sofort else None

    def sofort_check(fr, i, tt):
        tk = RT[i]; pts = PCH[i]
        if tt >= tk: draw_check(fr, pts[:max(2, int(min(1, (tt - tk) / 0.3) * (len(pts) - 1)) + 1)])
        if tt < tk: f = ease((tt - (tk - 0.45)) / 0.45); pos = (ENTRY[0] + (pts[0][0] - ENTRY[0]) * f, ENTRY[1] + (pts[0][1] - ENTRY[1]) * f)
        elif tt < tk + 0.3: pos = pts[min(len(pts) - 1, int((tt - tk) / 0.3 * (len(pts) - 1)))]
        else: f = ease((tt - tk - 0.3) / 0.5); pos = (pts[-1][0] + (ENTRY[0] - pts[-1][0]) * f, pts[-1][1] + (ENTRY[1] - pts[-1][1]) * f)
        q.place(fr, q.sh, pos[0], pos[1], 16, 22); q.place(fr, q.spr, pos[0], pos[1])

    def frame(tt):
        if tt < R["t0"]:
            s = next(x for x in segs if x["t0"] <= tt < x["end"]); i = s["i"]; fr = q_frame(i, tt)
            if i > 0 and tt - s["t0"] < XF: fr = fr * ((tt - s["t0"]) / XF) + q_frame(i - 1, segs[i - 1]["end"] - 0.001) * (1 - (tt - s["t0"]) / XF)
            return fr
        e = tt - R["t0"]; fr = bgR.copy()
        if sofort: fr = q_frame(n - 1, R["t0"] - 0.001)
        elif e < 0.25: fr = fr * (e / 0.25) + q_frame(n - 1, R["t0"] - 0.001) * (1 - e / 0.25)
        if not sofort: blit(fr, RB)
        for k_ in (range(0) if sofort else range(n)):
            tk = RT[k_]
            blit(fr, RA[k_] if tt >= tk else RQ[k_])
            if tt >= tk: draw_check(fr, CH[k_][:max(2, int(min(1, (tt - tk) / 0.3) * (len(CH[k_]) - 1)) + 1)])
        # Hand: fährt von Haken zu Haken
        hs, he = RT[0] - 0.45, RT[-1] + 0.3 + 0.55
        if hs <= tt < he and not sofort:
            k_ = max([j for j in range(n) if tt >= RT[j] - 0.45] or [0]); tk = RT[k_]; pts = CH[k_]
            prev = CH[k_ - 1][-1] if k_ > 0 else ENTRY
            if tt < tk: f = ease((tt - (tk - 0.45)) / 0.45); pos = (prev[0] + (pts[0][0] - prev[0]) * f, prev[1] + (pts[0][1] - prev[1]) * f - math.sin(math.pi * f) * 20)
            elif tt < tk + 0.3: pos = pts[min(len(pts) - 1, int((tt - tk) / 0.3 * (len(pts) - 1)))]
            elif k_ == n - 1: f = ease((tt - tk - 0.3) / 0.55); pos = (pts[-1][0] + (ENTRY[0] - pts[-1][0]) * f, pts[-1][1] + (ENTRY[1] - pts[-1][1]) * f)
            else: pos = pts[-1]
            q.place(fr, q.sh, pos[0], pos[1], 16, 22); q.place(fr, q.spr, pos[0], pos[1])
        if AB is not None and R["va"] - 0.1 <= tt < RT[0] - 0.5:
            p = ease((tt - R["va"] + 0.1) / 0.25) * min(1, (RT[0] - 0.5 - tt) / 0.25); over(fr, AB, 0, int(H - 20 - 330 * p + (1 - p) * 60), p)
        if tt >= R["vo"] - 0.1:
            p = ease((tt - R["vo"] + 0.1) / 0.25); over(fr, OB, 0, int(H - 20 - 330 * p + (1 - p) * 60), p)
        if tt >= R["end"]:
            p = ease((tt - R["end"]) / 0.3); g = q_frame(0, 0.0); dx = int(W * p)
            out_ = fr.copy()
            if dx > 0: out_[:, :W - dx] = fr[:, dx:]; out_[:, W - dx:] = g[:, :dx]
            return out_
        return fr

    pre = os.path.splitext(out)[0]; silent = os.path.join(q.WORK, f"v4_{tag}_stumm.mp4"); nfr = int(round(total * FPS))
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                          "-c:v", "libx264", "-crf", "18", "-preset", "veryfast", "-pix_fmt", "yuv420p", silent], stdin=subprocess.PIPE)
    for k_ in range(nfr): p.stdin.write(np.clip(frame(k_ / FPS), 0, 255).astype(np.uint8).tobytes())
    p.stdin.close(); p.wait(); total = nfr / FPS

    N = int(total * SR); voice = np.zeros(N + SR)
    for s in segs: v2.add(voice, v2.read_wav(QC[s["i"]][0]), s["vs"])
    if AU: v2.add(voice, v2.read_wav(AU[0]), R["va"])
    for i in range(n): v2.add(voice, v2.read_wav(RC[i][0]), R["vr"][i])
    if OC: v2.add(voice, v2.read_wav(OC[0]), R["vo"])
    voice = voice[:N]
    sf = np.zeros(N + SR); wh = v2.whoosh()
    for s in segs:
        for k_, tt in enumerate(np.arange(s["bar0"], s["think_end"] - 0.05, 0.38)): v2.add(sf, v2.tone(1700 if k_ % 2 == 0 else 1250, .06, 70, .28), tt)
        if s["i"] > 0: v2.add(sf, wh * 0.8, s["t0"] - 0.05)
        if s["i"] == n - 1:
            t_ = np.arange(int(.7 * SR)) / SR; v2.add(sf, np.sin(2 * np.pi * (40 + 60 * np.exp(-t_ * 9)) * t_) * v2.env(len(t_), .002, 5) * .6, s["t0"])
        for k_ in range(3): v2.add(sf, v2.tone(900 + 200 * k_, .08, 40, .15), (s["vs"] + qd_pop[s["i"]][k_]) if qd_pop[s["i"]] else s["t0"] + (0.15 + 0.2 * k_ if s["i"] == 0 else 0.35 + 0.22 * k_))   # Plopp
    if not sofort: v2.add(sf, wh, R["t0"] - 0.05)
    for i in range(n): v2.add(sf, v2.tone(1318.5, 1.0, 4.5, .3, ((1, 1), (2, .45), (3, .15))) + v2.tone(1975.5, 1.0, 6, .16), RT[i] + 0.24)
    if OC: v2.add(sf, wh, R["end"] - 0.02)
    ev = cv2.GaussianBlur(np.abs(voice).astype(np.float32).reshape(1, -1), (0, 0), sigmaX=SR * 0.06, sigmaY=0.01).ravel()
    duck = 1 - DUCK * np.clip(ev / (ev.max() + 1e-9) * 3, 0, 1)
    mix = voice * 0.9 + (musik.spannung(total) if MUSIK == "spannung" else v2.music(total))[:N] * MPEGEL * duck + sf[:N] * 0.8
    k_ = int(0.02 * SR); mix[-k_:] *= np.linspace(1, 0, k_)
    mix = np.clip(mix / max(1, np.abs(mix).max() / 0.95), -1, 1)
    aw = os.path.join(q.WORK, f"v4_{tag}_mix.wav")
    with wave.open(aw, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(np.repeat((mix * 32767).astype(np.int16)[:, None], 2, axis=1).tobytes())
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", silent, "-i", aw, "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-af", "loudnorm=I=-14:TP=-1.5",
                    "-ar", "44100", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", out], check=True)
    with open(pre + "_zeiten.txt", "w", encoding="utf-8") as f:
        for s in segs: f.write(f"{s['t0']:05.2f}–{s['end']:05.2f} s  Foto {s['i'] + 1} + Frage {s['i'] + 1} (Stimme {s['vs']:.2f}–{s['vs'] + QC[s['i']][1]:.2f}, Ticken ab {s['bar0']:.2f})\n")
        if not sofort: f.write(f"{R['t0']:05.2f} s  AUFLÖSUNG! (Stimme {R['va']:.2f})\n")
        for i in range(n): f.write(f"{R['vr'][i]:05.2f} s  Antwort {i + 1} + Haken/Ding\n")
        f.write(f"{total:05.2f} s  Ende direkt nach Auflösung\n" if ohne_outro else f"{R['vo']:05.2f}–{R['end']:05.2f} s  Outro\n{total:05.2f} s  Ende -> Frage 1 (Loop)\n")
    for nm, tt in (("erstes_bild", 0.4), ("frage3", segs[-1]["bar0"]), ("aufloesung", min(R["vo"], total) - 0.2)) + (() if ohne_outro else (("outro", R["vo"] + 1.0),)):
        Image.fromarray(np.clip(frame(tt), 0, 255).astype(np.uint8)).save(f"{pre}_{nm}.png")
    print(f"Fertig: {out} ({total:.2f} s){'' if real else '  !! mit FOTO-PLATZHALTERN – nicht veröffentlichen'}")

if __name__ == "__main__":
    main()
