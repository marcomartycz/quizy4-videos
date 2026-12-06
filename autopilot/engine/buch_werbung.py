#!/usr/bin/env python3
"""buch_werbung.py – hängt an ein fertiges Short (mit Loop-Wisch am Ende) einen Werbe-Abschluss für das Quizbuch an.
Aufruf: python3 buch_werbung.py <short.mp4> <werbebild.png> <stimme.mp3> <ausgabe.mp4>
  Schneidet den Loop-Wisch (letzte 0,3 s) ab, blendet in das Werbebild über (leichter Zoom, Link-Hinweis),
  Stimme + leise Musik, und wischt am Ende zurück zum ersten Bild des Shorts (Loop bleibt erhalten)."""
import sys, os, subprocess, wave
import numpy as np, cv2
from PIL import Image, ImageDraw
import quiz_v2 as v2, quiz_v4 as v4
q = v2.q; W, H, FPS, SR = 1080, 1920, 30, 44100
src, bild, stimme, out = sys.argv[1:5]
work = q.WORK
dur = q.dur(src); cut = dur - 0.3
first = os.path.join(work, "bw_first.png"); last = os.path.join(work, "bw_last.png")
subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", src, "-frames:v", "1", first], check=True)
subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{cut - 0.05:.3f}", "-i", src, "-frames:v", "1", last], check=True)
VC = v4.prep_clip(stimme, os.path.join(work, "bw_voice.wav"), 1.05)
F0 = np.asarray(Image.open(first).convert("RGB")).astype(np.float32); FL = np.asarray(Image.open(last).convert("RGB")).astype(np.float32)
AD = np.asarray(Image.open(bild).convert("RGB").resize((W, H))).astype(np.float32)
L = Image.new("RGBA", (W, 120), (0, 0, 0, 0)); d = ImageDraw.Draw(L); t = "Link in Beschreibung & Kommentar"; f = v2.fnt("black", 50); w = f.getlength(t)
d.rounded_rectangle([W / 2 - w / 2 - 110, 10, W / 2 + w / 2 + 50, 110], 50, fill=(20, 110, 110, 245))
L.alpha_composite(v2.emoji("1f517", 64), (int(W / 2 - w / 2 - 90), 28)); d.text((W / 2 - 30, 60), t, font=f, fill="white", anchor="mm"); PILL = np.asarray(L)
XF, VS = 0.35, 0.3
seg = VS + VC[1] + 0.7; total = seg + 0.3
def frame(tt):
    z = 1 + 0.04 * min(1, tt / seg); M = cv2.getRotationMatrix2D((W / 2, H / 2), 0, z); fr = cv2.warpAffine(AD, M, (W, H), borderMode=cv2.BORDER_REFLECT)
    if tt < XF: fr = fr * (tt / XF) + FL * (1 - tt / XF)
    if tt > 0.6: v4.over(fr, PILL, 0, 1795, min(1, (tt - 0.6) / 0.15), 1 + 0.2 * max(0, 1 - (tt - 0.6) / 0.15))
    if tt >= seg:
        p = v2.ease((tt - seg) / 0.3); dx = int(W * p); o = fr.copy()
        if dx > 0: o[:, :W - dx] = fr[:, dx:]; o[:, W - dx:] = F0[:, :dx]
        return o
    return fr
seg_mp4 = os.path.join(work, "bw_seg.mp4"); nfr = int(round(total * FPS))
p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                      "-c:v", "libx264", "-crf", "18", "-preset", "veryfast", "-pix_fmt", "yuv420p", seg_mp4], stdin=subprocess.PIPE)
for k in range(nfr): p.stdin.write(np.clip(frame(k / FPS), 0, 255).astype(np.uint8).tobytes())
p.stdin.close(); p.wait(); total = nfr / FPS
N = int(total * SR); a = np.zeros(N + SR); v2.add(a, v2.read_wav(VC[0]), VS)
wh = v2.whoosh(); v2.add(a, wh * 0.6, 0.0); v2.add(a, wh, seg - 0.02)
v2.add(a, v2.tone(1318.5, 1.0, 4.5, .25, ((1, 1), (2, .45), (3, .15))), 0.6)
a = a[:N] + v2.music(total)[:N] * 0.14
a = np.clip(a / max(1, np.abs(a).max() / 0.95), -1, 1); aw = os.path.join(work, "bw_seg.wav")
with wave.open(aw, "wb") as w_:
    w_.setnchannels(2); w_.setsampwidth(2); w_.setframerate(SR); w_.writeframes(np.repeat((a * 32767).astype(np.int16)[:, None], 2, axis=1).tobytes())
seg_av = os.path.join(work, "bw_seg_av.mp4")
subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", seg_mp4, "-i", aw, "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-af", "loudnorm=I=-14:TP=-1.5",
                "-ar", "44100", "-c:a", "aac", "-b:a", "192k", "-shortest", seg_av], check=True)
head = os.path.join(work, "bw_head.mp4")
subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", src, "-t", f"{cut:.3f}", "-c:v", "libx264", "-crf", "18", "-preset", "veryfast", "-r", str(FPS),
                "-c:a", "aac", "-b:a", "192k", "-ar", "44100", head], check=True)
lst = os.path.join(work, "bw_list.txt"); open(lst, "w").write(f"file '{head}'\nfile '{seg_av}'\n")
subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", "-movflags", "+faststart", out], check=True)
for nm, tt in (("werbung", seg * 0.6),): Image.fromarray(np.clip(frame(tt), 0, 255).astype(np.uint8)).save(os.path.splitext(out)[0] + f"_{nm}.png")
print(f"Fertig: {out} ({q.dur(out):.2f} s)")
