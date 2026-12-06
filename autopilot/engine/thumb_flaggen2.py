"""thumb_flaggen2.py – Thumbnail Flaggen-Reihe ohne thumb_englisch: 3 wehende Flaggen um ein Staun-Emoji.
Aufruf: python3 thumb_flaggen2.py <Prefix> <Teil> land1 land2 land3"""
import sys, numpy as np
from PIL import Image, ImageDraw, ImageFilter
import thumbnail as T, flaggen as F
def flag(name, w, rot):
    fa, m = F.wave(F.flat(name, w)); im = Image.fromarray(fa.astype(np.uint8)).convert("RGBA"); im.putalpha(Image.fromarray((m * 255).astype(np.uint8)))
    pad = 30; c = Image.new("RGBA", (im.width + 2 * pad, im.height + 2 * pad), (0, 0, 0, 0))
    a = Image.new("L", c.size, 0); a.paste(im.getchannel("A"), (pad, pad)); white = a.filter(ImageFilter.MaxFilter(17))
    sh = Image.new("RGBA", c.size, (0, 0, 0, 0)); sh.putalpha(white.filter(ImageFilter.GaussianBlur(10)).point(lambda v: v * .5))
    c.alpha_composite(sh, (6, 10)); wl = Image.new("RGBA", c.size, (255, 255, 255, 255)); wl.putalpha(white); c.alpha_composite(wl); c.alpha_composite(im, (pad, pad))
    return c.rotate(rot, expand=True, resample=Image.BICUBIC)
def make(prefix, teil, lands, W=1080, H=1920):
    img = T.rays(W, H, 540, 1180, (40, 90, 200), (10, 25, 90), 24)
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0)); ImageDraw.Draw(glow).ellipse([140, 820, 940, 1620], fill=(255, 230, 90, 150)); img.alpha_composite(glow.filter(ImageFilter.GaussianBlur(90)))
    for (x, y, w, r), n in zip([(250, 1000, 440, 12), (840, 1050, 400, -10), (540, 1610, 380, 4)], lands): T.paste_c(img, flag(n, w, r), x, y)
    T.paste_c(img, T.sticker("1f92f", 470, -4, white=16, black=7), 540, 1190)
    for x, y, s, r in [(130, 1300, 170, -12), (960, 1380, 150, 14)]: T.paste_c(img, T.qmark(s, r), x, y)
    T.paste_c(img, T.text_block([("NUR 3 %", 250, (255, 255, 255)), ("ERKENNEN ALLE 3!", 128, (255, 228, 0))], W), 540, 440)
    T.paste_c(img, T.badge(f"FLAGGEN · TEIL {teil}", 640, 128, (230, 40, 50), -5), 540, 790)
    T.paste_c(img, T.badge("Schaffst DU das?", 700, 118, (20, 160, 80), 3), 540, 1810)
    img.convert("RGB").save(prefix + "_Thumbnail_Shorts.jpg", quality=95)
if __name__ == "__main__":
    make(sys.argv[1], sys.argv[2], sys.argv[3:6]); print("Thumbnail:", sys.argv[1] + "_Thumbnail_Shorts.jpg")
