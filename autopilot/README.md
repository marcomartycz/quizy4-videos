# Quizy4-Autopilot

Werkzeugkasten, mit dem Claude aus einem einzigen Satz („Erstelle mir für Dienstag einen passenden Short und lade ihn hoch“) ein fertiges, optimiertes und eingeplantes YouTube-Short macht. Der Ablauf steht in **SKILL.md**.

## Aufbau
| Pfad | Inhalt |
|---|---|
| `SKILL.md` | Kompletter Ablauf: vidIQ-Analyse → Thema → Fragen → Stimme → Render → vidIQ-Optimierung → Upload |
| `setup.sh` | Abhängigkeiten pro Sitzung prüfen/installieren |
| `make_short.py` | Job-Datei → Szenen, Thumbnail, Video, optional Quizbuch-Werbung, Vorschau |
| `dl_voices.py` | lädt Ellis ElevenLabs-Clips in den Job-Ordner |
| `engine/` | Renderer (quiz_v4, Flaggen, Thumbnails, Buch-Werbung) |
| `assets/` | Emojis, Werbebild + Werbe-Sprachclip für das Quizbuch |
| `plan/reihen.json` | Serien-Register: Farben, Stil, bereits verwendete Inhalte, Werbung ja/nein |
| `plan/zeiten.json` | beste Uploadzeiten je Wochentag |
| `beispiele/` | fertige quiz-JSONs als Vorlage |

## Job-Datei `jobs/<datum>_<serie>-<teil>/short.json`
```json
{
  "name": "60er-Quiz-Teil2",
  "art": "emoji",
  "szene": {"oben": [205,95,35], "unten": [55,20,8], "thumb": [235,140,60]},
  "render": {"sofort": true, "musik": null, "musik_pegel": 0.35, "tempo": 1.1, "tempo_aufl": 1.1, "denkzeit": 3.0},
  "werbung": true,
  "quiz": {
    "thema": "60er-Quiz Teil 2", "teil": 2, "haken": "Nur 3 % schaffen 5/5!",
    "farben": {"oben": [205,95,35], "unten": [55,20,8], "akzent": [255,214,0]},
    "outro_banner": ["Wie viele hattest du?", "Kommentieren & abonnieren!", "1f514"],
    "fragen": [{"frage": "…?", "antworten": ["A","B","C"], "richtig": 1, "bild": "1f680", "bild_aufl": "1f315", "kurz": "Stichwort", "haken_bei": 0.5}],
    "thumbnail": {"zeile1": "60er-QUIZ", "zeile2": "WISSEN SIE NOCH?", "badge": "5 FRAGEN", "strahlen": [[245,150,50],[120,45,10]], "held": "1f9d3", "explosion": true, "sticker": ["1f3b8","1f680","1f4fb","1f3ac"], "badge_farbe": [0,120,120]}
  }
}
```
Für Flaggen: `"art": "flaggen"`, `"flaggen": ["frankreich","luxemburg","tschad"]`, `"render": {"sofort": false, "musik": "spannung", "musik_pegel": 0.4, "tempo_aufl": 1.2}` und im Quiz zusätzlich `hinweis` und `aufl_banner` (siehe `beispiele/flaggen_reihe7.json`).

Emoji-Codes = Dateinamen der Noto-Emojis (z. B. `1f680` = 🚀). Fehlende holt `make_short.py` automatisch aus dem npm-Paket `@svgmoji/noto`.
