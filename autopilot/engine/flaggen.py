"""flaggen.py – zeichnet Nationalflaggen (offizielle Farben/Proportionen) als 'Foto' für quiz_v4.py:
q<i>.jpg = 1210x2150 Hintergrund mit wehender Flagge (Mitte), t<i>.png = flache Flagge für die Auflösung."""
import sys, numpy as np, cv2
from PIL import Image, ImageDraw, ImageFilter
FLAGS = {  # (Verhältnis Höhe:Breite, 'v'/'h', Farben)
 "irland":   (1/2,   "v", [(22,155,98),(255,255,255),(255,136,62)]),
 "belgien":  (13/15, "v", [(0,0,0),(253,218,36),(239,51,64)]),
 "frankreich": (2/3, "v", [(0,0,145),(255,255,255),(225,0,15)]),
 "ungarn": (1/2, "h", [(205,42,62),(255,255,255),(67,111,77)]),
 "litauen": (3/5, "h", [(253,185,19),(0,106,68),(193,39,45)]),
 "mali": (2/3, "v", [(20,181,58),(252,209,22),(206,17,38)]),
 "bulgarien": (3/5, "h", [(255,255,255),(0,150,110),(214,38,18)]),
 "rumaenien": (2/3, "v", [(0,43,127),(252,209,22),(206,17,38)]),
 "guinea": (2/3, "v", [(206,17,38),(252,209,22),(0,148,96)]),
 "oesterreich": (2/3, "h", [(200,16,46),(255,255,255),(200,16,46)]),
 "peru": (2/3, "v", [(217,16,35),(255,255,255),(217,16,35)]),
 "gabun": (3/4, "h", [(0,158,96),(252,209,22),(58,117,196)]),
 "estland":  (7/11,  "h", [(0,114,206),(0,0,0),(255,255,255)]),
 "italien": (2/3, "v", [(0,146,70),(255,255,255),(206,43,55)]),
 "armenien": (1/2, "h", [(217,0,18),(0,51,160),(242,168,0)]),
 "sierra_leone": (2/3, "h", [(30,181,58),(255,255,255),(0,114,198)]),
 "deutschland": (3/5, "h", [(0,0,0),(221,0,0),(255,206,0)]),
 "russland": (2/3, "h", [(255,255,255),(0,57,166),(213,43,30)]),
 "luxemburg": (3/5, "h", [(237,41,57),(255,255,255),(0,161,222)]),
 "tschad": (2/3, "v", [(0,38,100),(254,203,0),(198,12,48)]),
 "jemen": (2/3, "h", [(206,17,38),(255,255,255),(0,0,0)]),
}
def flat(name, w):
    r, o, cols = FLAGS[name]; h = int(round(w * r)); im = Image.new("RGB", (w, h)); d = ImageDraw.Draw(im)
    for k, c in enumerate(cols):
        if o == "v": d.rectangle([k * w // 3, 0, (k + 1) * w // 3, h], fill=c)
        else: d.rectangle([0, k * h // 3, w, (k + 1) * h // 3], fill=c)
    return im
def wave(im):
    a = np.asarray(im).astype(np.float32); h, w = a.shape[:2]
    xs = np.arange(w)[None, :].repeat(h, 0).astype(np.float32); ys = np.arange(h)[:, None].repeat(w, 1).astype(np.float32)
    amp = 18 * (xs / w); ph = xs / w * 2 * np.pi * 1.6
    mx = xs; my = ys - amp * np.sin(ph)
    out = cv2.remap(a, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0))
    mask = cv2.remap(np.ones((h, w), np.float32), mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
    shade = 1 + 0.16 * np.cos(ph)[..., None] * (0.4 + 0.6 * xs[..., None] / w)
    return np.clip(out * shade, 0, 255), mask
def scene(name, path, tpath, bg=((34, 44, 64), (10, 14, 24))):
    W, H = 1210, 2150; y = np.linspace(0, 1, H)[:, None, None]; x = np.linspace(-1, 1, W)[None, :, None]
    img = np.array(bg[0], np.float32) * (1 - y) + np.array(bg[1], np.float32) * y
    img = img + 55 * np.exp(-((x) ** 2 * 1.4 + (y - 0.47) ** 2 * 9))
    r_ = FLAGS[name][0]; f = flat(name, int(min(880, 470 / r_))); fa, m = wave(f); fh, fw = fa.shape[:2]; x0, y0 = (W - fw) // 2, 1015 - fh // 2
    sh = np.zeros((H, W), np.float32); sh[y0 + 26:y0 + 26 + fh, x0 + 18:x0 + 18 + fw] = m; sh = cv2.GaussianBlur(sh, (0, 0), 22)
    img = img * (1 - 0.55 * sh[..., None])
    roi = img[y0:y0 + fh, x0:x0 + fw]; img[y0:y0 + fh, x0:x0 + fw] = roi * (1 - m[..., None]) + fa * m[..., None]
    Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).save(path, quality=95)
    flat(name, 600).save(tpath)
if __name__ == "__main__":
    for i, n in enumerate(sys.argv[2:]): scene(n, f"{sys.argv[1]}/q{i + 1}.jpg", f"{sys.argv[1]}/t{i + 1}.png")
