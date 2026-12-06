"""tierbild.py – Hintergrund-'Fotos' aus Emojis (Natur-Look) für quiz_v4.py: q<i>.jpg + t<i>.png (Auflösung)."""
import sys, numpy as np
from PIL import Image, ImageFilter
import quiz_v2 as v2
def scene(codes, path, size=None, bg=((40, 120, 70), (8, 40, 24))):
    W, H = 1210, 2150; y = np.linspace(0, 1, H)[:, None, None]; x = np.linspace(-1, 1, W)[None, :, None]
    img = np.array(bg[0], np.float32) * (1 - y) + np.array(bg[1], np.float32) * y
    img = img + 60 * np.exp(-(x ** 2 * 1.2 + (y - 0.47) ** 2 * 8)); im = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).convert("RGBA")
    n = len(codes); s = size or (520 if n == 1 else 330); gap = 30; tw = n * s + (n - 1) * gap; x0 = (W - tw) // 2; yc = 1015
    for k, c in enumerate(codes):
        e = v2.emoji(c, s); sh = Image.new("RGBA", im.size, (0, 0, 0, 0)); a = e.split()[3].point(lambda v: v * 0.45)
        blk = Image.new("RGBA", e.size, (0, 0, 0, 255)); blk.putalpha(a); sh.alpha_composite(blk, (x0 + k * (s + gap) + 12, yc - s // 2 + 22))
        im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(14))); im.alpha_composite(e, (x0 + k * (s + gap), yc - s // 2))
    im.convert("RGB").save(path, quality=95)
def thumb(code, path, bg=(60, 150, 90)):
    im = Image.new("RGBA", (400, 300), tuple(bg) + (255,)); e = v2.emoji(code, 260); im.alpha_composite(e, (70, 20)); im.convert("RGB").save(path)
