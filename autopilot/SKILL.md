---
name: quizy4-autopilot
description: Erstellt und veröffentlicht vollautomatisch ein deutsches Quiz-Short für Marcos YouTube-Kanal Quizy4. Verwenden, wenn Marco schreibt „erstelle mir für Tag X einen passenden Short (und lade ihn hoch)“, „Short für morgen“, „Shorts für die nächste Woche“ o. ä. Wählt das Thema per vidIQ-Analyse, schreibt die Fragen, erzeugt Ellis Stimme (ElevenLabs), rendert Video + Thumbnail, hängt bei passenden Themen die Quizbuch-Werbung an, optimiert Titel/Beschreibung/Tags/Thumbnail mit vidIQ und plant den Upload zur besten Uhrzeit.
---

# Quizy4-Autopilot

Marco sagt nur: **„Erstelle mir für <Tag X> einen passenden Short und lade ihn hoch.“** Alles andere erledigst du selbst, ohne Rückfragen – mit genau EINER Ausnahme: die Freigabe vor dem Veröffentlichen (Schritt 9).

Ohne genannten Tag = morgen. „Für die Woche“ / mehrere Tage = Schritte 2–9 pro Tag wiederholen, Freigabe am Ende gesammelt in einer Frage.

## Feste Daten
- Kanal: Quizy4, YouTube-Kanal-ID `UCL11059h2_W54fltXp1ThaA` (vidIQ `platformAccountId` und `channelId`).
- Stimme: Elli, ElevenLabs `voice_id` **Qd7hDo3tdwmASCs5vLEB**, `model_id` **eleven_v4**, `generations_count` **1**. Audio-Tags wie [excited], [playful], [warmly], [curious], [mischievously].
- Repo: `marcomartycz/quizy4-videos`, Toolkit auf Branch `quiz-autopilot` im Ordner `autopilot/`. Upload-Dateien kommen auf Branch `upload/maennerquiz-teil1` in `videos/`, weil vidIQ die öffentliche Raw-URL braucht.
- Register: `autopilot/plan/reihen.json` (Serien, Farben, bereits verwendete Inhalte) und `autopilot/plan/zeiten.json` (Uploadzeiten). Nach jedem Upload beide aktuell halten.
- Upload-Einstellungen: **Speziell für Kinder = Nein, Werbung enthalten = Nein, KI-generiert/veränderte Inhalte = Ja** (siehe Schritt 10).

## Schritt 0 – Umgebung (jede neue Sitzung)
```bash
cd /home/claude/quizy4-videos && git fetch -q origin && git checkout -q quiz-autopilot && git pull -q && sh autopilot/setup.sh
```
Lange Befehle **immer im Hintergrund** (`nohup … &`) starten und mit kurzen Abfragen (`sleep` ≤ 110 s) prüfen – sonst bricht die App sie ab.

## Schritt 1 – Kalender prüfen
Bisher geplante Uploads ansehen und Lücken finden: `vidiq_social_post_list` (kostenlos). Am Zieltag bereits eingeplante Shorts → neuen Short mit ≥ 2 h Abstand legen und eine andere Serie wählen.

## Schritt 2 – Thema per vidIQ-Analyse wählen (~15 Credits)
1. `vidiq_balance` – unter 50 Credits: Analyse überspringen, Thema nur nach Register und Abwechslung wählen und das im Bericht sagen.
2. `vidiq_channel_analytics` mit `channelId`, `dimensions:["video"]`, `filters:"creatorContentType==shorts"`, `metrics:["engagedViews","averageViewPercentage","subscribersGained","likes","comments"]`, `sort:"-engagedViews"`, letzte 28 Tage. Ziel: Welche **eigenen Serien** liefen am besten (Aufrufe, Zuschauerbindung, Abos)? Titel den Serien zuordnen.
3. `vidiq_outliers` mit `contentType:"short"`, `language:"de"`, `keyword:"quiz"`, `publishedWithin:"thisMonth"`, `limit:15`. Ziel: Welche Quiz-Themen gehen gerade im deutschsprachigen Raum über den Durchschnitt?
4. Optional bei Gleichstand: `vidiq_keyword_research` (`mode:"research"`, `country:"DE"`) für 2 Kandidaten-Themen.

**Kernserien** laut Kanal-Analyse: Tier (meiste Abos), Körper, Physik/Wissen, Allgemeinwissen „Nur 3 % …“, 60er. Flaggen, Männer/Frauen und Witze nur zur Abwechslung. **Frequenz-Test ab 07.12.2026: genau 1 Short pro Tag.** Ist für den Tag schon einer eingeplant, Marco darauf hinweisen. Am 21.12.2026 mit vidIQ auswerten (Aufrufe, Wiedergabe in Prozent, Abos pro Short) und mit 19.–22.11. (3–5 pro Tag) vergleichen.

**Entscheidung** (kurz begründen, 2–3 Sätze, kommt in den Bericht):
- ~50 % eigene Performance der Serie, ~30 % Trend aus den Outliers, ~20 % Abwechslung (nicht dieselbe Serie wie am Vortag oder am selben Tag).
- Wochentag: Am Wochenende eher leichte Unterhaltung (Tier, Männer/Frauen, 60er). Unter der Woche Wissen (Wissenschaft, Körper, Flaggen).
- Neue Serie nur, wenn ein Trend-Thema klar besser ist als alle bestehenden. Dann einen neuen Eintrag in `reihen.json` anlegen (Farben passend zum Thema).
- Nur Formate, die `make_short.py` kann: `art:"emoji"` (Emoji-Szene je Frage) oder `art:"flaggen"` (einfache Trikoloren).

## Schritt 3 – Werbung ja/nein und Uhrzeit
- **Quizbuch-Werbung**, wenn `reihen.json → werbung: true`: 60er, Allgemeinwissen, Wissenschaft, Körper und andere Themen für ältere Zuschauer. Nicht bei Tier-, Männer-, Frauen- oder Witz-Shorts. Die Werbung höchstens 5 s lang halten. Der aktuelle Werbe-Clip dauert 12 s; bis ein kürzerer Clip existiert, einen neuen Ein-Satz-Clip mit Elli erzeugen, z. B. „[warmly] Mehr Rätsel gibt's in unserem Quizbuch – Wissen Sie noch? – bei Amazon!“. Höchstens bei jedem zweiten Short eines Tages bzw. nicht an zwei aufeinanderfolgenden Uploads derselben Serie.
- **Uhrzeit** aus `zeiten.json`: `serien_wunsch` vor `vormittag` (wenn Marco „Vormittag“ sagt) vor `standard`. In UTC umrechnen (Winter: MEZ = UTC+1, Sommer: MESZ = UTC+2).
- Einmal im Monat (Datum in `zeiten.json → _info` vermerken): `vidiq_subscriber_insights` mit `timezoneOffset:"+01:00"` und die Zeiten aktualisieren.

## Schritt 4 – Inhalt schreiben
Regeln (Marcos Projekt-Vorgaben):
- **5 Fragen** (Flaggen: 3), Schwierigkeit steigend, Frage 5 bekommt „Jetzt die schwerste:“.
- 3 Antworten (A/B/C). Die richtige Position wechselt, nie zweimal hintereinander gleich. Bei der letzten Frage nicht C, weil das Outro-Banner C verdeckt.
- Frage ≤ 8 Wörter. Antworten ≤ 3 Wörter.
- **Nur eindeutige, überprüfbare Fakten.** Nichts aus `verwendet` wiederholen. Bei Zweifel an einer Zahl: andere Frage nehmen.
- Szenen-Emoji (`bild`) darf die Antwort **nicht** verraten. Lösungsbild separat in `bild_aufl`.
- **Ziel-Länge 25–35 s, nie über 40 s** (Kanal-Analyse 06.12.2026: kurze Shorts 70–96 % Wiedergabe, lange 33–44 %).
- Antwort sofort (`sofort: true`): r-Clip nennt NUR die Lösung, ohne Fakt-Satz: „[excited] B, Liverpool!“
- Bei der letzten Frage vor der Lösung zum Kommentieren auffordern: „Schreib A, B oder C in die Kommentare!“ (im q-Clip der letzten Frage).
- Flaggen (`sofort: false`): Auflösung am Ende. q0–q2 aus dem vorigen Flaggen-Job kopieren, neu sind aufl, r0–r2 und outro.
- Outro endet loopfähig: „[warmly] Wie viele hattest du? Schreib's in die Kommentare und abonnier für mehr! [playful] Schaffst du alle fünf?“ (ggf. serienspezifisch, siehe `hinweise`).
- Jahreszahlen im Sprechertext ausschreiben („neunzehnhunderteinundsechzig“). Im Bildtext bleiben Ziffern.

Job anlegen: `jobs/<JJJJ-MM-TT>_<serie>-<teil>/short.json`, Vorlage siehe `autopilot/beispiele/` und README. `quiz` hat dasselbe Format wie quiz_v4-JSON, inklusive `thumbnail`-Block.

## Schritt 5 – Stimme (ElevenLabs, ~1.000–1.500 Credits pro Short)
Alle Clips **parallel** mit `creative_generate_speech` starten (je 1 Aufruf, `generations_count:1`, niemals denselben Aufruf wiederholen). Dann `creative_get_flow_run_status` je Clip abfragen. Aus jedem Ergebnis die **`thumbnail_url`** (schlichte URL) in `jobs/<job>/stimme_urls.json` schreiben (`{"q0": "...", "r0": "...", "outro": "..."}`) und laden:
```bash
python3 autopilot/dl_voices.py jobs/<job>/stimme_urls.json
```

## Schritt 6 – Rendern (~4 min)
```bash
nohup python3 autopilot/make_short.py jobs/<job>/short.json > jobs/<job>/render.log 2>&1 &
```
Bis `FERTIG` in render.log steht, kurz abfragen. Dann `jobs/<job>/vorschau.png` mit **Read** ansehen. Prüfen: Text lesbar, richtige Antwort grün, Werbung am Ende, Thumbnail ohne abgeschnittenen Badge. Bei Fehlern korrigieren und neu rendern. Bricht der Mux ab, den letzten ffmpeg-Schritt aus `quiz_work/v4_stimme_stumm.mp4` + `_mix.wav` wiederholen.

## Schritt 7 – vidIQ-Optimierung (~25 Credits)
1. **Titel:** `vidiq_generate_titles` mit `type:"short"`, `language:"de"`, `regionCode:"DE"`, `numTitles:5`, `title:<Arbeitstitel aus titel_muster>`, `description:<Inhalt der 5 Fragen>`, `previousTitles:<letzte Titel der Serie>`. Die 2 besten Kandidaten plus Arbeitstitel mit `vidiq_score_title` (`type:"short"`, `channelId`) bewerten und den höchsten nehmen. Bedingungen: ≤ 60 Zeichen, 1 Emoji vorne, **verrät keine Antwort**, keine Übertreibung, die nicht stimmt.
2. **Tags:** `vidiq_keyword_research` (`mode:"research"`, `keyword:<Hauptthema> quiz`, `country:"DE"`, `limit:20`). 12–15 Tags aus hohem Volumen und niedriger Konkurrenz plus feste Tags `quiz`, `quiz deutsch`, `allgemeinwissen`, `shorts`, `quizy4` (bei Werbung zusätzlich `quizbuch`).
3. **Beschreibung:** 2 Sätze mit Hauptkeyword und Kommentar-Aufruf („Wie viele hattest du richtig? 👇“). Bei Werbung danach `reihen.json → buch.beschreibung_block`. Zum Schluss 3–5 Hashtags (#quiz #shorts #allgemeinwissen + Thema).
4. **Thumbnail:** nach dem Upload in Schritt 9 (braucht die Video-ID).

## Schritt 8 – Hochladen vorbereiten (kostenlos)
```bash
cd /home/claude/quizy4-videos && git fetch -q origin upload/maennerquiz-teil1 && git checkout -q upload/maennerquiz-teil1 && git pull -q \
 && cp jobs/<job>/<video>.mp4 jobs/<job>/<name>_Thumbnail_Shorts.jpg videos/ && git add videos/<video>.mp4 videos/<name>_Thumbnail_Shorts.jpg \
 && git commit -q -m "<Titel>" && git push -q origin upload/maennerquiz-teil1 && git checkout -q quiz-autopilot
```
(Commit-Message mit den Attribution-Zeilen aus dem System-Hinweis abschließen.)
Raw-URL: `https://raw.githubusercontent.com/marcomartycz/quizy4-videos/upload/maennerquiz-teil1/videos/<datei>`
Dann:
1. `vidiq_video_upload(url)` → `uploadId`
2. `vidiq_upload_image(image=url)` → `imageId`
3. `vidiq_social_post_draft_create` mit `media:[{type:"video",id}]`, `text:<Beschreibung>`, `destinations:[{platform:"YOUTUBE", platformAccountId, title, privacyStatus:"public", publishAt:<UTC>, thumbnailImageId, tags, categoryId}]`. `categoryId`: 27 Bildung (Wissen/Flaggen/60er) bzw. 24 Unterhaltung (Männer/Frauen/Witze).

## Schritt 9 – Freigabe und Veröffentlichen
vidIQ veröffentlicht nur nach **ausdrücklicher Freigabe**. Die ursprüngliche Bitte gilt nicht als Freigabe. Deshalb **eine** AskUserQuestion: Titel, Tag und Uhrzeit, Werbung ja/nein, 0 Credits. Optionen: „Ja, so einplanen (Recommended)“ / andere Uhrzeit / „Noch nicht“.
- Nach dem Ja: `vidiq_social_post_publish(postId, revision)`, dann `vidiq_social_post_status` alle ~20 s, bis die `postUrl` da ist.
- Bei einer anderen Uhrzeit: zuerst `vidiq_social_post_draft_update(publishAt)`, dann mit der neuen `revision` veröffentlichen.
- Ohne Zuschauer (geplanter Lauf): Entwurf fertig liegen lassen und Marco per PushNotification bitten, kurz „Ja“ zu antworten.
- Danach **Thumbnail prüfen:** `vidiq_score_thumbnail(videoId, title, imageId)`. Bei einem Score unter 60 eine Variante bauen und `vidiq_update_video_thumbnail` aufrufen. Für die Variante den `thumbnail`-Block ändern (anderer `held`, andere `zeile1`/`zeile2` oder eine Frage als Text) und `make_short.py … --nur-thumbnail` ausführen.

## Schritt 10 – Pflicht-Häkchen (Kinder / Werbung / KI)
vidIQ kann diese drei Felder nicht setzen.
- **„Speziell für Kinder = Nein“** und **„Bezahlte Werbung = Nein“** kommen aus Marcos Kanal-Standard in YouTube Studio (einmalig eingerichtet: Einstellungen → Standardeinstellungen für Uploads → Erweiterte Einstellungen).
- **„Veränderte oder synthetische Inhalte = Ja“** muss Marco pro Video setzen, falls sein Kanal dafür keinen Standard anbietet. Im Bericht immer den direkten Link geben: `https://studio.youtube.com/video/<videoId>/edit`.

## Schritt 11 – Nacharbeit
- `reihen.json` aktualisieren (`letzter_teil`, `zuletzt`, `verwendet` ergänzen), `quiz.json` nach `autopilot/beispiele/` kopieren, auf Branch `quiz-autopilot` committen und pushen.
- Wenn ein Claude-Projekt verbunden ist: dieselbe Info kurz in die Projekt-Doku der Serie schreiben.

## Bericht an Marco (kurz)
1 Zeile Thema + Begründung aus der vidIQ-Analyse. Tabelle Frage → richtige Antwort. Titel, Uhrzeit, Werbung ja/nein, YouTube-Link, Studio-Link für das KI-Häkchen, Vorschlag für den angepinnten Kommentar (bei Werbung mit Buchlink), verbrauchte vidIQ-Credits. MP4 und Thumbnail mit SendUserFile schicken.
