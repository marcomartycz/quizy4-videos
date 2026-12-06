#!/usr/bin/env python3
"""thumbnail.py – knalliges Thumbnail für Quiz-Shorts (1080x1920 Shorts + 1280x720 Feed).
Aufruf: python3 thumbnail.py quiz.json <Thema>-Quiz   -> <Thema>-Quiz_Thumbnail_Shorts.jpg + _16x9.jpg
Gestaltung kommt aus quiz.json -> "thumbnail" (siehe make()). Emojis: emoji/<code>.png (Noto, 512 px)."""
import math, os, sys
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
FB = "/usr/share/fonts/opentype/noto/NotoSansCJK-Black.ttc"
def font(s): return ImageFont.truetype(FB, s)

def rays(W, H, cx, cy, c1, c2, n=22):
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    ang = np.arctan2(yy - cy, xx - cx)
    m = ((ang + math.pi) / (2 * math.pi) * n) % 1 < 0.5
    img = np.where(m[..., None], np.array(c1, np.float32), np.array(c2, np.float32))
    r = np.hypot((xx - cx) / W, (yy - cy) / H)
    img = img * (1.12 - 0.75 * np.clip(r, 0, 1))[..., None] + 60 * np.exp(-r * r * 18)[..., None]
    return Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).convert("RGBA")

def sticker(code, size, rot=0, white=14, black=6):
    e = Image.open(os.path.join(HERE, "..", "assets", "emoji", code + ".png")).convert("RGBA").resize((size, size), Image.LANCZOS)
    pad = white + black + 30
    c = Image.new("RGBA", (size + 2 * pad, size + 2 * pad), (0, 0, 0, 0)); c.alpha_composite(e, (pad, pad))
    a = np.asarray(c.getchannel("A"))
    k = lambda r: cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1))
    aw = cv2.dilate((a > 40).astype(np.uint8) * 255, k(white)); ab = cv2.dilate(aw, k(black))
    out = Image.new("RGBA", c.size, (0, 0, 0, 0))
    sh = Image.new("RGBA", c.size, (0, 0, 0, 0)); sh.putalpha(Image.fromarray(ab).filter(ImageFilter.GaussianBlur(10)).point(lambda v: v * .5))
    out.alpha_composite(sh, (0, 0))
    out.alpha_composite(Image.merge("RGBA", [Image.new("L", c.size, 20)] * 3 + [Image.fromarray(ab)]))
    out.alpha_composite(Image.merge("RGBA", [Image.new("L", c.size, 255)] * 3 + [Image.fromarray(aw)]))
    out.alpha_composite(c)
    return out.rotate(rot, expand=True, resample=Image.BICUBIC)

def text_block(lines, W, rot=-4):
    """lines: [(text, size, fill)] -> RGBA mit dicker Kontur + Schatten"""
    hs = [int(s * 1.08) for _, s, _ in lines]; Ht = sum(hs) + 80
    L = Image.new("RGBA", (W + 200, Ht), (0, 0, 0, 0)); d = ImageDraw.Draw(L); y = 40
    for (t, s, f), h in zip(lines, hs):
        f_ = font(s)
        while f_.getlength(t) > W - 40: s -= 4; f_ = font(s)
        d.text((L.width / 2, y + h / 2), t, font=f_, fill=f, anchor="mm", stroke_width=max(10, s // 9), stroke_fill=(15, 15, 15))
        y += h
    sh = Image.new("RGBA", L.size, (0, 0, 0, 0)); sh.putalpha(L.getchannel("A").filter(ImageFilter.GaussianBlur(4)))
    o = Image.new("RGBA", (L.width + 20, L.height + 24), (0, 0, 0, 0)); o.alpha_composite(sh, (14, 18)); o.alpha_composite(L, (0, 0))
    return o.rotate(rot, expand=True, resample=Image.BICUBIC)

def badge(text, w, h, fill=(230, 30, 40), rot=6, fs=None):
    L = Image.new("RGBA", (w + 40, h + 40), (0, 0, 0, 0)); d = ImageDraw.Draw(L)
    d.rounded_rectangle([20, 26, w + 20, h + 26], h // 3, fill=(0, 0, 0, 140))
    d.rounded_rectangle([14, 14, w + 14, h + 14], h // 3, fill=fill, outline=(15, 15, 15), width=7)
    d.text((14 + w / 2, 14 + h / 2), text, font=font(fs or int(h * .58)), fill="white", anchor="mm", stroke_width=4, stroke_fill=(15, 15, 15))
    return L.rotate(rot, expand=True, resample=Image.BICUBIC)

def qmark(size, rot):
    L = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    ImageDraw.Draw(L).text((size / 2, size / 2), "?", font=font(int(size * .9)), fill=(255, 255, 255), anchor="mm", stroke_width=size // 14, stroke_fill=(15, 15, 15))
    return L.rotate(rot, expand=True, resample=Image.BICUBIC)

def paste_c(img, im, cx, cy): img.alpha_composite(im, (int(cx - im.width / 2), int(cy - im.height / 2)))

def make(cfg, prefix):
    """cfg = quiz["thumbnail"]:
       zeile1/zeile2 (Haken-Text), badge (z. B. "KÖRPER-QUIZ"), strahlen [[r,g,b],[r,g,b]],
       held (Emoji-Code groß in der Mitte), explosion (true/false, 💥 hinter dem Helden),
       sticker [4 Emoji-Codes rundherum], aufruf (unten, Standard "Schaffst DU das?")"""
    c1, c2 = cfg.get("strahlen", [[255, 214, 0], [255, 160, 0]])
    z1, z2 = cfg.get("zeile1", "NUR 3 %"), cfg.get("zeile2", "SCHAFFEN 5/5!")
    st = (cfg.get("sticker", []) + ["1f43e"] * 4)[:4]
    held, boom = cfg["held"], cfg.get("explosion", True)
    badge_fill = tuple(cfg.get("badge_farbe", [25, 25, 35]))
    # ---------------- Hochformat 1080x1920 (Shorts)
    W, H = 1080, 1920
    img = rays(W, H, 540, 1180, c1, c2, 24)
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0)); ImageDraw.Draw(glow).ellipse([140, 780, 940, 1580], fill=(255, 230, 90, 150))
    img.alpha_composite(glow.filter(ImageFilter.GaussianBlur(90)))
    if boom: paste_c(img, plain("1f4a5", 900, 8), 540, 1190)
    for (x, y, s_, r), code in zip([(190, 1000, 230, -14), (890, 1010, 230, 20), (165, 1480, 210, -10), (905, 1490, 210, 12)], st):
        paste_c(img, sticker(code, s_, r), x, y)
    paste_c(img, sticker(held, 560, -4, white=16, black=7), 540, 1230)
    paste_c(img, text_block([(z1, 250, (255, 255, 255)), (z2, 128, (255, 228, 0))], W), 540, 470)
    paste_c(img, badge(cfg["badge"], 620, 130, badge_fill, -5), 540, 830)
    paste_c(img, badge(cfg.get("aufruf", "Schaffst DU das?"), 720, 128, (20, 160, 80), 4), 540, 1730)
    img.convert("RGB").save(prefix + "_Thumbnail_Shorts.jpg", quality=95)
    # ---------------- Querformat 1280x720 (nur für lange Videos / Feed)
    W, H = 1280, 720
    img = rays(W, H, 920, 400, c1, c2, 28)
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0)); ImageDraw.Draw(glow).ellipse([680, 140, 1180, 660], fill=(255, 230, 90, 150))
    img.alpha_composite(glow.filter(ImageFilter.GaussianBlur(70)))
    if boom: paste_c(img, plain("1f4a5", 560, 8), 930, 400)
    paste_c(img, sticker(held, 360, -4), 930, 410)
    for (x, y, s_, r), code in zip([(700, 130, 160, -14), (1170, 600, 170, 20), (1180, 140, 150, 12)], st):
        paste_c(img, sticker(code, s_, r), x, y)
    paste_c(img, text_block([(z1, 190, (255, 255, 255)), (z2, 92, (255, 228, 0))], 680, -5), 350, 290)
    paste_c(img, badge(cfg["badge"], 440, 96, badge_fill, -4), 340, 590)
    img.convert("RGB").save(prefix + "_Thumbnail_16x9.jpg", quality=95)

def plain(code, size, rot=0, alpha=1.0):
    e = Image.open(os.path.join(HERE, "..", "assets", "emoji", code + ".png")).convert("RGBA").resize((size, size), Image.LANCZOS)
    if alpha < 1: a = np.asarray(e).copy(); a[..., 3] = (a[..., 3] * alpha).astype(np.uint8); e = Image.fromarray(a)
    return e.rotate(rot, expand=True, resample=Image.BICUBIC)

if __name__ == "__main__":
    import json
    quiz = json.load(open(sys.argv[1], encoding="utf-8"))
    make(quiz["thumbnail"], sys.argv[2])
    print("Thumbnails:", sys.argv[2] + "_Thumbnail_Shorts.jpg", sys.argv[2] + "_Thumbnail_16x9.jpg")
