#!/usr/bin/env python3
"""dl_voices.py – lädt Ellis ElevenLabs-Clips in den Job-Ordner.
Aufruf: python3 autopilot/dl_voices.py jobs/<job>/stimme_urls.json
stimme_urls.json = {"q0": "<thumbnail_url aus creative_get_flow_run_status>", "r0": "...", "outro": "...", ...}
(thumbnail_url = die schlichte URL ohne response-content-disposition)."""
import sys, os, json, subprocess
src = os.path.abspath(sys.argv[1]); out = os.path.join(os.path.dirname(src), "stimme"); os.makedirs(out, exist_ok=True)
fehler = []
for name, url in json.load(open(src)).items():
    p = os.path.join(out, name + ".mp3")
    r = subprocess.run(["curl", "-sfL", "-o", p, url])
    if r.returncode or os.path.getsize(p) < 2000: fehler.append(name)
print("FEHLER:", fehler) if fehler else print("ok", len(os.listdir(out)), "Clips")
