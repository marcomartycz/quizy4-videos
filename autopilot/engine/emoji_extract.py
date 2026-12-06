"""emoji_extract.py – holt fehlende Noto-Emojis als 512px-PNG nach assets/emoji/.
Aufruf: python3 emoji_extract.py 1f3b8 1f9f1 ...  (benötigt npm-Paket @svgmoji/noto, siehe setup.sh)"""
import re, sys, subprocess, os
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
SPRITE = os.path.join(ROOT, "node_modules", "@svgmoji", "noto", "sprites", "all.svg")
OUT = os.path.join(ROOT, "assets", "emoji")
def extract(codes):
    s = open(SPRITE, encoding="utf-8").read(); missing = []
    for code in codes:
        if os.path.exists(os.path.join(OUT, code.lower() + ".png")): continue
        m = re.search(r"<svg(?=[^>]*id=\"%s\")[^>]*viewBox=\"([^\"]+)\"[^>]*>" % code.upper(), s) or re.search(r"<svg[^>]*id=\"%s\"[^>]*>" % code.upper(), s)
        if not m: missing.append(code); continue
        end = s.index("</svg>", m.end())
        svg = f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="{m.group(1)}">{s[m.end():end]}</svg>'
        tmp = f"/tmp/e_{code}.svg"; open(tmp, "w").write(svg)
        subprocess.run(["rsvg-convert", "-w", "512", "-h", "512", "-o", os.path.join(OUT, code.lower() + ".png"), tmp], check=True)
    return missing
if __name__ == "__main__":
    miss = extract(sys.argv[1:]); print("fehlt:", miss) if miss else print("ok")
