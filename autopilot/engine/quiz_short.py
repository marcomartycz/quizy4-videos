#!/usr/bin/env python3
"""
quiz_short.py – erzeugt einen fertigen YouTube-Quiz-Short (1080x1920, 30 fps) aus einer quiz.json

Ablauf im Video:
  Titel (Stimme) -> 2 s Pause -> Frage 1 -> 3 s Pause -> Antwort 1 (Hand kreist ein + Haken) -> ... -> Outro

Aufruf:
  python3 quiz_short.py quiz.json [ausgabe.mp4] [--vorlage papier_vorlage.jpg]

quiz.json:
{
  "titel": "NATURWISSENSCHAFTS-QUIZ",                 # Überschrift auf dem Blatt
  "titel_sprache": "Naturwissenschaftliches Quiz.",  # optional, was die Stimme sagt
  "fragen": [
    {"frage": "Welches Gas macht den größten Teil der Erdatmosphäre aus?",
     "antworten": ["Sauerstoff", "Stickstoff", "Kohlenstoffdioxid", "Wasserstoff"],
     "richtig": 1,                                   # Index 0-3 (0 = A)
     "frage_sprache": "...",                         # optional (Zahlen/Einheiten ausgeschrieben)
     "antwort_sprache": "..."}                       # optional
  ],
  "outro": "Hat dir das Quiz gefallen? Dann gib dem Video ein Like. Bis zum nächsten Quiz!"
}

Benötigt: ffmpeg, numpy, opencv-python, pillow. Die Stimme (piper-tts + deutsche Männerstimme
"Thorsten") wird beim ersten Lauf automatisch installiert bzw. von GitHub geladen.
Ohne papier_vorlage.jpg wird ein Holztisch mit Blatt prozedural erzeugt.
"""
import sys, os, math, json, subprocess, shutil, tarfile, urllib.request, textwrap
import numpy as np
import cv2
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H, FPS = 1080, 1920, 30
HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.abspath("quiz_work")
os.makedirs(WORK, exist_ok=True)

# ====================================================================================
# 1) Quizblatt
# ====================================================================================
PAPER = (95, 320, 995, 1615)          # Blattgrenzen in der Vorlage (x0, y0, x1, y1)
TEXT_X0, TEXT_X1 = 165, 935

def find_font(names):
    dirs = ["/usr/share/fonts", "/usr/local/share/fonts", HERE]
    for n in names:
        for d in dirs:
            for root, _, files in os.walk(d):
                if n in files:
                    return os.path.join(root, n)
    return None

F_REG = find_font(["LiberationSerif-Regular.ttf", "Times New Roman.ttf", "DejaVuSerif.ttf"])
F_BOLD = find_font(["LiberationSerif-Bold.ttf", "Times New Roman Bold.ttf", "DejaVuSerif-Bold.ttf"])

def procedural_background():
    rng = np.random.default_rng(3)
    y = np.arange(H)[:, None].astype(np.float32); x = np.arange(W)[None, :].astype(np.float32)
    n = cv2.resize(rng.normal(0, 1, (H // 40, 6)).astype(np.float32), (W, H), interpolation=cv2.INTER_CUBIC)
    grain = np.sin(y / 9 + 4 * n + 0.8 * np.sin(x / 200)) * 0.5 + 0.5
    fine = cv2.GaussianBlur(rng.normal(0, 1, (H, W)).astype(np.float32), (0, 0), sigmaX=8, sigmaY=0.8)
    base = np.array([196, 160, 120], np.float32)  # RGB Holz
    wood = base[None, None, :] * (0.92 + 0.08 * grain[..., None]) + 4 * fine[..., None]
    img = Image.fromarray(np.clip(wood, 0, 255).astype(np.uint8))
    sh = Image.new("L", (W, H), 0); ImageDraw.Draw(sh).rectangle([PAPER[0] + 6, PAPER[1] + 10, PAPER[2] + 6, PAPER[3] + 10], fill=110)
    sh = sh.filter(ImageFilter.GaussianBlur(14))
    img = Image.composite(Image.new("RGB", (W, H), (80, 60, 40)), img, sh)
    paper = np.full((H, W, 3), 246, np.float32)
    paper += cv2.GaussianBlur(rng.normal(0, 1, (H, W)).astype(np.float32), (0, 0), 1)[..., None] * 1.5
    paper -= (np.arange(H)[:, None, None] - PAPER[1]) / (PAPER[3] - PAPER[1]) * 6
    pimg = Image.fromarray(np.clip(paper, 0, 255).astype(np.uint8))
    m = Image.new("L", (W, H), 0); ImageDraw.Draw(m).rectangle(PAPER, fill=255)
    return Image.composite(pimg, img, m)

def render_sheet(quiz, vorlage):
    if vorlage and os.path.exists(vorlage):
        bg = Image.open(vorlage).convert("RGB").resize((W, H), Image.LANCZOS)
    else:
        bg = procedural_background()
    titel = quiz["titel"].upper()
    fr = quiz["fragen"]
    # Schriftgröße so wählen, dass alles aufs Blatt passt
    for fs in range(44, 22, -1):
        f = ImageFont.truetype(F_REG, fs)
        lh = int(fs * 1.13)
        tw = TEXT_X1 - TEXT_X0
        layout = []; y = 0
        for i, q in enumerate(fr):
            pre = f"{i + 1}. "
            ind = f.getlength(pre)
            words = q["frage"].split(); lines = []; cur = ""
            for w_ in words:
                t = (cur + " " + w_).strip()
                if f.getlength(t) <= tw - ind: cur = t
                else: lines.append(cur); cur = w_
            lines.append(cur)
            qlines = [(pre + lines[0], 0)] + [(l, ind) for l in lines[1:]]
            opts = [f"{'ABCD'[k]}) {a}" for k, a in enumerate(q["antworten"])]
            if max(f.getlength(o) for o in opts) + ind > tw: break
            layout.append((qlines, opts, ind, y))
            y += lh * (len(qlines) + len(opts)) + int(lh * 0.95)
        else:
            if y - int(lh * 0.95) <= 1540 - 590: break
    ft = 60
    while ImageFont.truetype(F_BOLD, ft).getlength(titel) > 790 and ft > 24: ft -= 1
    d = ImageDraw.Draw(bg)
    fT = ImageFont.truetype(F_BOLD, ft)
    d.text(((PAPER[0] + PAPER[2]) / 2, 460), titel, font=fT, fill=(18, 18, 18), anchor="mm")
    fN = ImageFont.truetype(F_REG, 36)
    d.text((200, 522), "Name: ___________________  Datum: ______", font=fN, fill=(25, 25, 25), anchor="lm")
    total = y - int(lh * 0.95)
    y0 = 600 + max(0, (1540 - 600 - total) // 3)
    answers = []
    for qi, (qlines, opts, ind, yy) in enumerate(layout):
        yy += y0
        for txt, dx in qlines:
            d.text((TEXT_X0 + dx, yy + lh / 2), txt, font=f, fill=(22, 22, 22), anchor="lm"); yy += lh
        for k, o in enumerate(opts):
            x = TEXT_X0 + ind
            d.text((x, yy + lh / 2), o, font=f, fill=(22, 22, 22), anchor="lm")
            if k == fr[qi]["richtig"]:
                answers.append((x - 3, x + f.getlength(o) + 3, yy + lh / 2 + fs * 0.04, fs))
            yy += lh
    # leichte Druck-Unschärfe für Foto-Look
    arr = np.array(bg)
    return arr.astype(np.float32), answers

# ====================================================================================
# 2) Hand mit Stift
# ====================================================================================
# ---------- hand + pen sprite ----------
SS = 2  # supersample
A = math.radians(48)
u = np.array([math.cos(A), math.sin(A)])        # along pen, toward bottom-right
n = np.array([math.sin(A), -math.cos(A)])       # perpendicular, toward upper-right
SPR = 1500
TIP = np.array([120.0, 120.0])

def pt(t, o):
    p = TIP + u * t + n * o
    return (p[0] * SS, p[1] * SS)

def capsule(draw, a, b, r):
    (x1, y1), (x2, y2) = a, b
    r *= SS
    draw.ellipse([x1 - r, y1 - r, x1 + r, y1 + r], fill=255)
    draw.ellipse([x2 - r, y2 - r, x2 + r, y2 + r], fill=255)
    d = np.array([x2 - x1, y2 - y1]); L = np.linalg.norm(d) + 1e-6
    pn = np.array([-d[1], d[0]]) / L * r
    draw.polygon([(x1 + pn[0], y1 + pn[1]), (x2 + pn[0], y2 + pn[1]),
                  (x2 - pn[0], y2 - pn[1]), (x1 - pn[0], y1 - pn[1])], fill=255)

def mask():
    m = Image.new("L", (SPR * SS, SPR * SS), 0)
    return m, ImageDraw.Draw(m)

skin = np.array([226, 178, 146], np.float32)

def shade(m, base, dark=0.62, blur=26, light_dir=(-1, -1)):
    """turn a mask into a shaded RGBA layer (rounded, lit from upper-left)."""
    a = np.array(m).astype(np.float32) / 255
    b = np.array(m.filter(ImageFilter.GaussianBlur(blur * SS))).astype(np.float32) / 255
    sh = np.array(m.transform(m.size, Image.AFFINE, (1, 0, light_dir[0] * 10 * SS, 0, 1, light_dir[1] * 10 * SS))
                  .filter(ImageFilter.GaussianBlur(8 * SS))).astype(np.float32) / 255
    k = dark + (1 - dark) * np.clip(b * 1.25, 0, 1)
    k = k * (0.88 + 0.16 * sh)
    rgb = base[None, None, :] * k[..., None]
    return np.dstack([np.clip(rgb, 0, 255), a * 255])

def over(dst, src):
    a = src[..., 3:4] / 255
    dst[..., :3] = src[..., :3] * a + dst[..., :3] * (1 - a)
    dst[..., 3:4] = np.maximum(dst[..., 3:4], src[..., 3:4])

layer = np.zeros((SPR * SS, SPR * SS, 4), np.float32)
allmask, alld = mask()

def oval(d, tc, oc, ra, rb, extra=None):
    poly=[pt(tc+ra*math.cos(k/40*2*math.pi), oc+rb*math.sin(k/40*2*math.pi)) for k in range(40)]
    d.polygon(poly, fill=255)
    if extra is not None: extra.polygon(poly, fill=255)

# forearm
m, d = mask()
capsule(d, pt(320, 70), pt(1500, 150), 108); capsule(alld, pt(320, 70), pt(1500, 150), 108)
over(layer, shade(m, skin * 0.96, blur=40))
# back of hand
m, d = mask(); oval(d, 250, 72, 118, 100, alld)
over(layer, shade(m, skin, blur=42))
# curled middle / ring / little finger knuckles along leading edge
for (a_, b_, r) in [((120, 52), (185, 78), 27), ((150, 100), (210, 118), 26), ((178, 142), (228, 152), 23)]:
    m, d = mask(); capsule(d, pt(*a_), pt(*b_), r); capsule(alld, pt(*a_), pt(*b_), r)
    over(layer, shade(m, skin * 0.97, blur=13))
# pen (lies over the web of the thumb)
m, d = mask(); capsule(d, pt(40, 0), pt(420, 0), 12)
penl = shade(m, np.array([30, 40, 70], np.float32), dark=0.45, blur=9)
hl, hd = mask(); capsule(hd, pt(60, 5), pt(405, 5), 3)
hla = np.array(hl.filter(ImageFilter.GaussianBlur(3 * SS))).astype(np.float32)[..., None] / 255
penl[..., :3] = penl[..., :3] * (1 - 0.55 * hla) + 210 * 0.55 * hla
over(layer, penl)
m = Image.new("L", (SPR * SS, SPR * SS), 0); d = ImageDraw.Draw(m)
d.polygon([pt(0, 0), pt(42, 10), pt(42, -10)], fill=255)
over(layer, shade(m, np.array([175, 175, 180], np.float32), dark=0.5, blur=5))
capsule(alld, pt(40, 0), pt(420, 0), 12); alld.polygon([pt(0, 0), pt(42, 10), pt(42, -10)], fill=255)
# thumb
m, d = mask(); capsule(d, pt(80, -20), pt(150, -30), 23); capsule(d, pt(150, -30), pt(250, -22), 30)
capsule(alld, pt(80, -20), pt(150, -30), 23); capsule(alld, pt(150, -30), pt(250, -22), 30)
over(layer, shade(m, skin, blur=16))
nm = Image.new("L", m.size, 0); nd = ImageDraw.Draw(nm); capsule(nd, pt(72, -22), pt(100, -25), 13)
over(layer, shade(nm, np.array([238, 205, 190], np.float32), dark=0.8, blur=5))
# index finger on top of pen
m, d = mask(); capsule(d, pt(74, 13), pt(140, 24), 22); capsule(d, pt(140, 24), pt(205, 58), 26)
capsule(alld, pt(74, 13), pt(140, 24), 22); capsule(alld, pt(140, 24), pt(205, 58), 26)
over(layer, shade(m, skin * 1.02, blur=15))
nm = Image.new("L", m.size, 0); nd = ImageDraw.Draw(nm); capsule(nd, pt(68, 16), pt(96, 18), 12)
over(layer, shade(nm, np.array([240, 208, 194], np.float32), dark=0.8, blur=5))
cr = Image.new("L", m.size, 0); cd = ImageDraw.Draw(cr)
for t, o in [(140, 24)]:
    x, y = pt(t, o); cd.arc([x - 14 * SS, y - 8 * SS, x + 14 * SS, y + 8 * SS], 200, 340, fill=120, width=2 * SS)
cra = np.array(cr.filter(ImageFilter.GaussianBlur(1.5 * SS))).astype(np.float32)[..., None] / 255
layer[..., :3] = layer[..., :3] * (1 - 0.3 * cra)
# subtle skin texture
noise = cv2.GaussianBlur(np.random.default_rng(1).normal(0, 1, layer.shape[:2]).astype(np.float32), (0, 0), 3)
layer[..., :3] *= (1 + 0.03 * noise[..., None])

# downsample sprite
spr = Image.fromarray(layer.astype(np.uint8), "RGBA").resize((SPR, SPR), Image.LANCZOS)
spr = np.array(spr).astype(np.float32)
sh = allmask.resize((SPR, SPR), Image.LANCZOS).filter(ImageFilter.GaussianBlur(14))
sh = np.array(sh).astype(np.float32) / 255 * 0.38

def place(frame, img_rgba, tipx, tipy, dx=0, dy=0):
    ox, oy = int(round(tipx - TIP[0] + dx)), int(round(tipy - TIP[1] + dy))
    x0, y0 = max(ox, 0), max(oy, 0)
    x1, y1 = min(ox + SPR, W), min(oy + SPR, H)
    if x1 <= x0 or y1 <= y0: return
    s = img_rgba[y0 - oy:y1 - oy, x0 - ox:x1 - ox]
    if s.ndim == 2:  # shadow
        frame[y0:y1, x0:x1] *= (1 - s[..., None])
    else:
        a = s[..., 3:4] / 255
        frame[y0:y1, x0:x1] = s[..., :3] * a + frame[y0:y1, x0:x1] * (1 - a)


# ---------- Tinte ----------
rng = np.random.default_rng(7)
def circle_path(a):
    xl, xr, yc, fs = a
    cx0 = (xl + xr) / 2
    rx = (xr - xl) / 2 + fs * 0.6; ry = fs * 0.68
    a0 = math.radians(205); turns = 1.12; N = 120; pts = []; ph = rng.uniform(0, 6)
    for i in range(N + 1):
        t = i / N; ang = a0 + t * turns * 2 * math.pi
        wob = 1 + 0.04 * math.sin(3 * ang + ph) + 0.05 * t
        pts.append((cx0 + rx * wob * math.cos(ang), yc + ry * wob * math.sin(ang) - 0.05 * rx * math.cos(ang) - 4 * t))
    return pts

def check_path(a):
    xl, xr, yc, fs = a
    k = fs / 40
    x = min(xr + fs * 0.6 + 26 * k, PAPER[2] - 70 * k); y = yc
    A_, B_, C_ = (x, y + 2 * k), (x + 16 * k, y + 20 * k), (x + 52 * k, y - 30 * k)
    pts = [A_]
    for i in range(1, 9): t = i / 8; pts.append((A_[0] + (B_[0] - A_[0]) * t, A_[1] + (B_[1] - A_[1]) * t))
    for i in range(1, 15):
        t = i / 14; pts.append((B_[0] + (C_[0] - B_[0]) * t, B_[1] + (C_[1] - B_[1]) * t - 6 * k * math.sin(math.pi * t)))
    return pts

def ease(t): return t * t * (3 - 2 * t)
ENTRY = (W + 120, H + 260); EXIT = ENTRY
HAND = 0.9 + 1.1 + 0.18 + 0.4 + 0.3 + 0.9

def build_segs(answers, starts, total):
    segs = []; tcur = 0.0
    for qi, ts in starts:
        segs.append(("hold", ts - tcur, None))
        c = circle_path(answers[qi]); k = check_path(answers[qi])
        segs += [("move", 0.9, (ENTRY, c[0])), ("draw", 1.1, c), ("move", 0.18, (c[-1], k[0])),
                 ("draw", 0.4, k), ("hold", 0.3, None), ("move", 0.9, (k[-1], EXIT))]
        tcur = ts + HAND
    segs.append(("hold", total - tcur, None))
    return segs

def state(segs, t):
    done = []; tt = 0; pos = ENTRY
    for kind, dur, data in segs:
        if t < tt + dur:
            f = (t - tt) / dur
            if kind == "hold": return pos, done, None, 0
            if kind == "move":
                a, b = data; e = ease(f); arc = math.sin(math.pi * f) * 22
                return (a[0] + (b[0] - a[0]) * e, a[1] + (b[1] - a[1]) * e - arc), done, None, arc
            e = f if len(data) < 40 else ease(f) * 0.15 + f * 0.85
            part = data[:max(2, int(e * (len(data) - 1)) + 1)]
            return part[-1], done, part, 0
        tt += dur
        if kind == "move": pos = data[1]
        if kind == "draw": done.append(data); pos = data[-1]
    return pos, done, None, 0

INK = np.array([25, 30, 70], np.float32)
def render(bg, segs, t):
    pos, done, part, lift = state(segs, t)
    fr = bg.copy()
    ink = np.zeros((H * 2, W * 2), np.uint8)
    for s in done + ([part] if part else []):
        arr = (np.array(s) * 2 * 16).astype(np.int32).reshape(-1, 1, 2)
        cv2.polylines(ink, [arr], False, 255, 9, cv2.LINE_AA, shift=4)
    ink = cv2.resize(ink, (W, H), interpolation=cv2.INTER_AREA).astype(np.float32)[..., None] / 255 * 0.92
    fr = fr * (1 - ink) + INK * ink
    tx, ty = pos
    place(fr, sh, tx, ty, 16 + lift * 0.8, 22 + lift * 0.8)
    place(fr, spr, tx, ty)
    return np.clip(fr, 0, 255).astype(np.uint8)

# ====================================================================================
# 3) Stimme
# ====================================================================================
VOICE_URL = "https://github.com/rhasspy/piper/releases/download/v0.0.2/voice-de-thorsten-low.tar.gz"
VOICE_DIR = os.path.join(os.path.expanduser("~"), ".quiz_voice")
VOICE = os.path.join(VOICE_DIR, "de-thorsten-low.onnx")
AF = ("aresample=44100,asetrate=44100*0.93,aresample=44100,atempo=1.075,highpass=f=90,lowpass=f=7500,"
      "aecho=0.8:0.6:6|11:0.35|0.25,chorus=0.7:0.9:20:0.3:0.25:2,"
      "acompressor=threshold=-20dB:ratio=4:attack=5:release=60,"
      "silenceremove=start_periods=1:start_threshold=-45dB,areverse,"
      "silenceremove=start_periods=1:start_threshold=-45dB,areverse,loudnorm=I=-15:TP=-1.5")

def ensure_voice():
    try:
        import piper  # noqa
    except ImportError:
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "--break-system-packages", "piper-tts"], check=True)
    if not os.path.exists(VOICE):
        os.makedirs(VOICE_DIR, exist_ok=True)
        tgz = os.path.join(VOICE_DIR, "v.tar.gz")
        subprocess.run(["curl", "-sSL", "-o", tgz, VOICE_URL], check=True)
        with tarfile.open(tgz) as t:
            try: t.extractall(VOICE_DIR, filter="data")
            except TypeError: t.extractall(VOICE_DIR)

def dur(p):
    return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", p],
                                capture_output=True, text=True).stdout)

def speak(key, text):
    raw = os.path.join(WORK, f"raw_{key}.wav"); out = os.path.join(WORK, f"v_{key}.wav")
    subprocess.run([sys.executable, "-m", "piper", "-m", VOICE, "--length-scale", "1.05", "-f", raw],
                   input=text.encode(), check=True, stderr=subprocess.DEVNULL)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", raw, "-af", AF, "-ar", "44100", "-ac", "2", out],
                   check=True, stdin=subprocess.DEVNULL)
    return out, dur(out)

ZAHL = ["eins", "zwei", "drei", "vier", "fünf", "sechs", "sieben", "acht", "neun", "zehn"]

# ====================================================================================
# 4) Hauptprogramm
# ====================================================================================
def main():
    args = sys.argv[1:]
    vorlage = os.path.join(HERE, "papier_vorlage.jpg")
    if "--vorlage" in args:
        i = args.index("--vorlage"); vorlage = args[i + 1]; del args[i:i + 2]
    quiz = json.load(open(args[0], encoding="utf-8"))
    out = args[1] if len(args) > 1 else "quiz_short.mp4"

    bg, answers = render_sheet(quiz, vorlage)
    Image.fromarray(bg.astype(np.uint8)).save(os.path.splitext(out)[0] + "_blatt.png")

    ensure_voice()
    lines = [("titel", quiz.get("titel_sprache") or quiz["titel"].title() + ".")]
    for i, q in enumerate(quiz["fragen"]):
        lines.append((f"q{i}", q.get("frage_sprache") or f"Frage {ZAHL[i]}: {q['frage']}"))
        r = q["richtig"]
        lines.append((f"a{i}", q.get("antwort_sprache") or f"Die richtige Antwort ist {'ABCD'[r]}: {q['antworten'][r]}."))
    lines.append(("outro", quiz.get("outro") or "Hat dir das Quiz gefallen? Dann gib dem Video ein Like. Bis zum nächsten Quiz!"))
    clips = {k: speak(k, t) for k, t in lines}

    t = 0.4; audio = [("titel", t)]; t += clips["titel"][1] + 2.0
    starts = []
    for i in range(len(quiz["fragen"])):
        audio.append((f"q{i}", t)); t += clips[f"q{i}"][1] + 3.0
        audio.append((f"a{i}", t)); starts.append((i, t)); t += max(HAND, clips[f"a{i}"][1]) + 0.5
    audio.append(("outro", t)); t += clips["outro"][1] + 1.2
    total = t
    segs = build_segs(answers, starts, total)

    silent = os.path.join(WORK, "video_stumm.mp4")
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                          "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-crf", "18", "-preset", "veryfast",
                          "-pix_fmt", "yuv420p", silent], stdin=subprocess.PIPE)
    for i in range(int(round(total * FPS))):
        p.stdin.write(render(bg, segs, i / FPS).tobytes())
    p.stdin.close()
    if p.wait() != 0: sys.exit("Video-Rendering fehlgeschlagen")

    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", silent]; fl = []
    for j, (k, ts) in enumerate(audio):
        cmd += ["-i", clips[k][0]]; ms = int(ts * 1000)
        fl.append(f"[{j + 1}:a]adelay={ms}|{ms}[a{j}]")
    fl.append("".join(f"[a{j}]" for j in range(len(audio))) + f"amix=inputs={len(audio)}:normalize=0,apad[aout]")
    tmp = os.path.splitext(out)[0] + ".tmp.mp4"
    cmd += ["-filter_complex", ";".join(fl), "-map", "0:v", "-map", "[aout]", "-c:v", "copy", "-c:a", "aac",
            "-b:a", "192k", "-shortest", "-movflags", "+faststart", tmp]
    subprocess.run(cmd, check=True)
    os.replace(tmp, out)
    print(f"Fertig: {out}  ({total:.1f} s)")

if __name__ == "__main__":
    main()
