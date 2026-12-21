# Arbeitskarte Schritt 3 · Rasterangebote

Lesen: [gemeinsame Regeln](GEMEINSAM.md), diese Karte und die Bildnorm [RASTER](../images/RASTER.md). Referenz: [Schritt 3](../authoring/PUZZLE_AUTHORING_STEP_3.md).

## Ziel

Zertifizierte Raster aus der freigegebenen Motivvorlage zur Wahl im PW veröffentlichen ([#1105](https://github.com/venomenon328/picross/issues/1105)). Nach der Wahl erhält genau das gewählte Raster die vollständigen Urteile, dann `select`. Endzustand mit Angeboten `raster_review` (zur Wahl) bzw. `raster_ready` (gewähltes Raster vollständig beurteilt), ohne Angebot `raster_review` mit Blocker im Record.

**Harte Regel:** Angeboten wird nur ein Raster mit vollständigem, unabhängig geprüftem Deduktionsproof (`certified`). Gestaute, abgebrochene oder unsichere Raster werden nie angeboten, auch nicht als Alternative.

## Aktivierter Ablauf 6+2

Nur mit `raster_flow`.

1. Sweep `count` 6 plus `direct`: zwei Zellmatrizen nur aus Reveal, Korridor, Farben, Schutzmerkmalen.
2. Vor jedem Angebot alle Raster per `screening-sheet` grob mit dem Reveal vergleichen, je Revision `screening` `Geeignet`, `Korrekturbedarf` oder `Verwerfen`.
3. Wahl nur bei aktuellem `Geeignet`. Budget, Runden: [PW_REMOTE](../../tools/PW_REMOTE.md#step-3-on-the-published-candidate).

## Ablauf

0. **Freigabe binden:** Fehlt die Motiv- und Korridorfreigabe im Record, zuerst `step3.input.choice`.
1. **Sweep statt Einzelimporte** (genau ein freigegebener v2-Korridor): alle zulässigen Importgrößen, farbig `majority`, bei `cell_edits: true` auch bereinigte Varianten, Zuschnitt, Filter, Lösen, Rang nach Motivtreue, volle Zertifizierung; Unzertifiziertes verwirft das Werkzeug.
   - **ChatGPT:** `step3.input.sweep` mit `motif_sha256`, `template` (`source_id, origin, rights, briefing, working_mode, background, alpha_below, palette`; Mono nur `ink`; `background` = Grund der Motivvorlage), `profile` `line`, `count` 6 (1–8), `prefix` `sw1` (nächster Lauf `sw2`). Mit `pw-remote-v2` per `delivery` nur `sweep-sheet` für `sw1-1` mitbestellen. Details: [PW_REMOTE · Step 3](../../tools/PW_REMOTE.md#step-3-on-the-published-candidate).
   - **Codex:** `python -m tools.puzzle_production.current_tools sweep … --count 6` erzeugt Kandidatenordner, `sweep.json` und den Kontaktbogen `sweep.png`. Übernahme per Builder-Request ([Tool-Anleitung](../../../tools/puzzle_production/README.md#raster-sweep-1054)).
   - **Farbig:** Palette aus den Farbrollen der Motivvorlage.
   - **Nur v1-Korridor:** Einzelimport `design`, je Versuch ein Kandidat; Ablauf sonst gleich.
2. **Kontaktbogen sichten** (Motiv und alle Raster mit Gitter): offensichtlich unbrauchbare Kandidaten aussortieren, Labels per `label` setzen (`B × H · Monochrom|Farbig · sichtbare Merkmale`, ohne Farbnamen/RGB). Vor der Wahl sind keine Einzelurteile nötig.
3. **Wahl im PW:** Das PW zeigt die veröffentlichten Angebote, zertifizierte mit „Urteile folgen nach der Wahl“. Im Chat nur IDs und kurze Empfehlung.
4. **Nach der Wahl, nur für das gewählte Raster:** `preview` und `cells-clues` öffnen, Q-R01–Q-H03 per `assessment` veröffentlichen (`ready: true`), dann `select` mit eventuellen Befundannahmen. Ist ein Urteil `nicht erfüllt`, den Befund melden statt zu wählen. Codex: Zell-/Hinweisansicht per Remote-`inspect` `cells-clues`; fehlt sie, Q-H01/Q-H02 `nicht geprüft`.
5. **Ohne zertifizierten Kandidaten:** `stalled` bei tragfähigem, bestätigtem Linienfixpunkt: `profile_check` mit `paired`; belegtes `multiple`: direkt nach §4.4; danach gezielt `diagnosis`, `fixed` oder `repair`. Vorher [Schritt 3 §4.4](../authoring/PUZZLE_AUTHORING_STEP_3.md#44-reparaturen-und-änderungen) und [FIXED_RASTER](../FIXED_RASTER.md) bzw. [RP-5](../../../tools/puzzle_production/README.md#rp-5-motif-protected-repair) lesen, bei Paarlogik [PAIRED_LINES](../PAIRED_LINES.md). Erfolglos: Nichtfund, Ursache und nächsten Schritt melden; Entwürfe höchstens als Diagnose nach [Qualität §5](../PUZZLE_QUALITY.md#5-diagnostische-sichtung), nie als Angebot.
6. **Weitere Runden:** Ein weiterer Sweep braucht ein benanntes unerfülltes Kriterium und eine neue Hypothese, z. B. eine andere Palette. Ein anderer Größenbereich braucht eine neue Freigabe (`parameters`); mehr Budget braucht `budget`. Höchstens acht aufgenommene Kandidaten je Runde; `raster_candidates` zählt kumulativ (neu: 20).

**Palette ändern:** Registrierte ID über PE. Sonst [PW-B](../../tools/PW_B_CONTRACT.md#palette-corrections) lesen. [Lokal](../../../tools/puzzle_production/README.md#pw-palette-correction) oder [remote](../../tools/PW_REMOTE.md#step-3-on-the-published-candidate) mit `palette` erst Vorschau zeigen, nur beauftragt übernehmen. Nach Wahl vom gewählten Raster zu Schritt 3 zurück. Nachfolger neu sichten und wählen.

## Harte Kriterien (Werkzeug prüft, Akteur bestätigt)

- Maße höchstens 50, gültige Werte. Mono genau 1, Farbig 2–8 tatsächlich verwendete Farben, passend zum Korridor: feste Achsen exakt, sonst höchstens das Maximum.
- Hinweise aus genau dieser Matrix. Vollständige Deduktion vom leeren Start mit unabhängig geprüftem Proof (H-02). `stalled`, `unique` oder Exitcode zertifizieren nicht.
- Gebundene Schwierigkeit 0.4 (H-06); aktuelle Motiv- und Korridorbindung (H-03/H-04).
- Randregel (H-01): mindestens eine belegte Zelle links oder rechts und eine oben oder unten. Auf beschnittenen Achsen immer erfüllt. Auf festen Achsen deckt nur eine ausdrücklich erteilte `exception` `frame` einen Verstoß.
- Farbtrennung: Ein negatives Farbpaar (Oklab-Regel) ist ein Befund. Nur eine ausdrückliche `exception` `palette:a:b` deckt ihn; dann [Qualität §8.4–8.5](../PUZZLE_QUALITY.md#84-verbindliche-berechnung-und-randwerte) lesen.

## Urteile für das gewählte Raster

| ID | Prüfen |
| --- | --- |
| Q-R01 | Motivtreue und Erkennbarkeit (Farbraster auch ohne Reveal) |
| Q-R02 | Hauptformen, Proportionen, Öffnungen, Negativräume; Einzelzellen nur mit Motivfunktion; Artefakte markieren |
| Q-R03 | Belegung unter 15 % / über 85 %, isolierte Zellen, leere Innenlinien: motivisch bewerten, nicht automatisch ablehnen |
| Q-R04 | Alle tatsächlich verwendeten Farben paarweise deutlich unterscheidbar, auch seltene Paare |
| Q-H01 | Zell- und Farblesbarkeit auf Papier, auch klein; Leergrund, Nachbarzellen, Fünferlinien |
| Q-H02 | Hinweise beider Achsen in normalem, abgeschwächtem und ausgekreuztem Zustand; nur rätselspezifische Palette-/Folgeprobleme zählen |
| Q-H03 | Hinweis- und Spielstruktur aus dem Proof: Farbabhängigkeiten, Engstellen, Umfang; keine Abwertung nur wegen Größe |

## Übergabe

Vor der Wahl `raster_review` mit veröffentlichten Angeboten, danach Urteile, `select`, `raster_ready`. Vor dem Angebot den Record frisch mit dem Reader prüfen (Remote-Ergebnis ist so gebaut, Codex per Builder). Schritt 4 beginnt erst mit der tatsächlichen Rasterwahl.
