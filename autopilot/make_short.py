#!/usr/bin/env python3
"""make_short.py – baut aus EINER Job-Datei ein fertiges Quizy4-Short (Video + Thumbnail + Vorschau).

Aufruf (immer im Hintergrund, die App bricht lange Vordergrund-Befehle ab):
    nohup python3 autopilot/make_short.py jobs/2026-12-08_60er-2/short.json > jobs/2026-12-08_60er-2/render.log 2>&1 &

Job-Ordner:
    short.json        – Spezifikation (siehe beispiele/ und README.md)
    stimme/*.mp3      – Ellis Clips: q0..q<n-1>, r0..r<n-1>, outro (+ aufl, wenn "sofort": false)
Ergebnis im Job-Ordner:
    <name>.mp4 bzw. <name>-Buch.mp4 (mit Quizbuch-Werbung), <name>_Thumbnail_Shorts.jpg, vorschau.png, ergebnis.json

Optionen:
    --nur-thumbnail   nur das Thumbnail neu bauen (z. B. andere Variante nach vidIQ-Score)
"""
import sys, os, json, subprocess, glob
HERE = os.path.dirname(os.path.abspath(__file__)); ENGINE = os.path.join(HERE, "engine"); ASSETS = os.path.join(HERE, "assets")
sys.path.insert(0, ENGINE)

def run(cmd, cwd):
    print("+", " ".join(cmd), flush=True)
    env = dict(os.environ, PYTHONPATH=ENGINE + os.pathsep + os.environ.get("PYTHONPATH", ""))
    subprocess.run(cmd, cwd=cwd, env=env, check=True)

def dauer(p):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nk=1:nw=1", p], capture_output=True, text=True).stdout
    return round(float(out.strip() or 0), 2)

def main():
    args = sys.argv[1:]; nur_thumb = "--nur-thumbnail" in args; args = [a for a in args if not a.startswith("--")]
    spec_path = os.path.abspath(args[0]); job = os.path.dirname(spec_path); spec = json.load(open(spec_path, encoding="utf-8"))
    name, art, quiz = spec["name"], spec.get("art", "emoji"), spec["quiz"]; r = spec.get("render", {})
    sofort = r.get("sofort", True); n = len(quiz["fragen"])
    quiz_path = os.path.join(job, "quiz.json"); json.dump(quiz, open(quiz_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    # 1) Stimme vollständig?
    st = os.path.join(job, "stimme"); need = [f"q{i}" for i in range(n)] + [f"r{i}" for i in range(n)] + ["outro"] + ([] if sofort else ["aufl"])
    fehlt = [x for x in need if not os.path.exists(os.path.join(st, x + ".mp3"))]
    if fehlt and not nur_thumb: sys.exit(f"FEHLER: Stimme fehlt: {fehlt}")

    # 2) Emojis besorgen
    import emoji_extract
    codes = {f["bild"] for f in quiz["fragen"] if art == "emoji"} | {f.get("bild_aufl") for f in quiz["fragen"] if f.get("bild_aufl")}
    th = quiz.get("thumbnail", {}); codes |= set(th.get("sticker", [])) | ({th["held"]} if th.get("held") else set())
    codes |= {"2753", "1f514"}; codes.discard(None)
    if os.path.exists(emoji_extract.SPRITE):
        miss = emoji_extract.extract(sorted(codes))
        if miss: sys.exit(f"FEHLER: Emoji nicht gefunden: {miss}")

    # 3) Szenenbilder
    fotos = os.path.join(job, "fotos"); os.makedirs(fotos, exist_ok=True); sz = spec.get("szene", {})
    oben, unten = tuple(sz.get("oben", quiz["farben"]["oben"])), tuple(sz.get("unten", quiz["farben"]["unten"]))
    if art == "flaggen":
        run(["python3", os.path.join(ENGINE, "flaggen.py"), fotos] + spec["flaggen"], job)
    else:
        import tierbild
        tbg = tuple(sz.get("thumb", [min(255, int(c * 1.15) + 20) for c in oben]))
        for i, f in enumerate(quiz["fragen"], 1):
            tierbild.scene([f["bild"]], os.path.join(fotos, f"q{i}.jpg"), bg=(oben, unten))
            tierbild.thumb(f.get("bild_aufl", f["bild"]), os.path.join(fotos, f"t{i}.png"), bg=tbg)

    # 4) Thumbnail
    if art == "flaggen":
        run(["python3", os.path.join(ENGINE, "thumb_flaggen2.py"), name, str(quiz.get("teil", 1))] + spec["flaggen"], job)
    else:
        run(["python3", os.path.join(ENGINE, "thumbnail.py"), quiz_path, name], job)
    thumb = os.path.join(job, f"{name}_Thumbnail_Shorts.jpg")
    if nur_thumb: print("Thumbnail:", thumb); return

    # 5) Video rendern
    cmd = ["python3", os.path.join(ENGINE, "quiz_v4.py"), quiz_path, f"{name}.mp4", "--stimme", st, "--fotos", fotos,
           "--tempo", str(r.get("tempo", 1.1)), "--tempo-aufl", str(r.get("tempo_aufl", 1.1 if sofort else 1.2)),
           "--denkzeit", str(r.get("denkzeit", 3.0)), "--musik-pegel", str(r.get("musik_pegel", 0.35))]
    if r.get("musik"): cmd += ["--musik", r["musik"]]
    if sofort: cmd += ["--sofort"]
    run(cmd, job); video = os.path.join(job, f"{name}.mp4")

    # 6) Quizbuch-Werbung anhängen
    if spec.get("werbung"):
        wb = os.path.join(st, "werbung.mp3")  # eigener kurzer Werbe-Clip (≤ 5 s), sonst Standard
        if not os.path.exists(wb): wb = os.path.join(ASSETS, "buch_werbung.mp3")
        run(["python3", os.path.join(ENGINE, "buch_werbung.py"), video, os.path.join(ASSETS, "buch_werbebild.png"),
             wb, f"{name}-Buch.mp4"], job)
        video = os.path.join(job, f"{name}-Buch.mp4")

    # 7) Vorschau-Kontaktbogen (zum Prüfen mit Read)
    from PIL import Image
    bilder = [p for p in [os.path.join(job, f"{name}_erstes_bild.png"), os.path.join(job, f"{name}_aufloesung.png"),
              os.path.join(job, f"{name}_outro.png"), os.path.join(job, f"{name}-Buch_werbung.png"), thumb] if os.path.exists(p)]
    sheet = Image.new("RGB", (300 * len(bilder), 533), "black")
    for k, p in enumerate(bilder): sheet.paste(Image.open(p).convert("RGB").resize((300, 533)), (300 * k, 0))
    sheet.save(os.path.join(job, "vorschau.png"))

    erg = {"video": video, "thumbnail": thumb, "dauer_s": dauer(video), "vorschau": os.path.join(job, "vorschau.png")}
    json.dump(erg, open(os.path.join(job, "ergebnis.json"), "w"), indent=1); print("FERTIG", json.dumps(erg))

if __name__ == "__main__":
    main()
