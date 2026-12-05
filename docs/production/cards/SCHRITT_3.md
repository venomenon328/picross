# Arbeitskarte Schritt 3 · Rasterangebote

Lesen: [gemeinsame Regeln](GEMEINSAM.md), diese Karte und die Bildnorm [RASTER](../images/RASTER.md). Referenz: [Schritt 3](../authoring/PUZZLE_AUTHORING_STEP_3.md).

## Ziel

Mindestens ein vollständig qualifiziertes Raster aus der freigegebenen Motivvorlage zur Rasterwahl; vorhandene unterschiedliche qualifizierte Alternativen dürfen dazu. Endzustand `raster_ready`, sonst `raster_review` mit Blocker im Record.

## Ablauf

0. **Freigabe binden:** Fehlt die Motiv- und Korridorfreigabe im Record, zuerst `step3.input.choice`.
1. **Sweep statt Einzelimporte.** Mit genau einem freigegebenen v2-Korridor erzeugt ein Sweep die Kandidaten deterministisch:
   - alle zulässigen Importgrößen (höchstens 240, gleichmäßig ausgedünnt);
   - Inhaltszuschnitt und Randbeschnitt;
   - billige Filter, Lösen, Rang nach Motivtreue;
   - volle Zertifizierung der besten.

   Aufrufe:
   - **ChatGPT:** `step3.input.sweep` mit
     - `motif_sha256`;
     - `template` (`source_id, origin, rights, briefing, working_mode, background, alpha_below, palette`; Mono nur `ink`; `background` = Grund der Motivvorlage);
     - `profile` `line`, `count` 3, `prefix` `sw1` (nächster Lauf `sw2`).

     Mit `pw-remote-v2` die Ansichten per `delivery` mitbestellen: je `sw1-1..3` `preview` und `cells-clues`. Motiv und Reveal per `inspect`. Details: [PW_REMOTE · Step 3](../../tools/PW_REMOTE.md#step-3-on-the-published-candidate).
   - **Codex:** `python -m tools.puzzle_production.current_tools sweep …` erzeugt Kandidatenordner, `sweep.json` und den Kontaktbogen `sweep.png`. Übernahme per Builder-Request ([Tool-Anleitung](../../../tools/puzzle_production/README.md#raster-sweep-1054)). Die Zell-/Hinweisansicht per Remote-`inspect` mit Rolle `cells-clues`; fehlt sie, Q-H01/Q-H02 `nicht geprüft`.
   - **Farbig:** Palette aus den Farbrollen der Motivvorlage.
   - **Nur v1-Korridor:** Einzelimport `design`, je Versuch ein Kandidat.
2. **Sichten** je aufgenommenem Kandidaten:
   - das Raster klein, ohne Glättung vergrößert und mit Gitter, neben Motivvorlage und Abschlussbild;
   - die Zell-/Hinweisansicht für Q-H01/Q-H02.
3. **Urteilen** per `assessment` (`review`, `observations`, `ready`). Das automatische Label per `label` ersetzen: `B × H · Monochrom|Farbig · sichtbare Merkmale`, ohne Farbnamen/RGB.
4. **Verbessern:**
   - Kleine Kontur- oder Flächenmängel und störende Linien auch an gelösten Kandidaten vor der Vorlage beheben. Gute Kandidaten nicht unnötig ändern.
   - Ohne qualifizierten Kandidaten zuerst die Ursache trennen:
     - `stalled` bei visuell tragfähigem, bestätigtem Linienfixpunkt: `profile_check` mit `paired`;
     - belegtes `multiple`: direkt nach §4.4;
     - danach gezielt `diagnosis`, `fixed` oder `repair`.
   - Vor diesen Operationen [Schritt 3 §4.4](../authoring/PUZZLE_AUTHORING_STEP_3.md#44-reparaturen-und-änderungen) und [FIXED_RASTER](../FIXED_RASTER.md) bzw. den [RP-5-Abschnitt](../../../tools/puzzle_production/README.md#rp-5-motif-protected-repair) lesen, bei Paarlogik [PAIRED_LINES](../PAIRED_LINES.md).
   - Ein weiterer Sweep oder Import braucht ein benanntes unerfülltes Kriterium und eine neue Hypothese, z. B. eine andere Palette. Ein anderer Größenbereich braucht eine neue Freigabe (`parameters`); mehr Budget braucht `budget`.
   - Höchstens sechs aufgenommene Kandidaten je Runde, kumulativ.
5. **Angebot:**
   - Qualifizierte Kandidaten mit kurzer Empfehlung vorlegen.
   - Einen sonst überzeugenden Kandidaten mit offenem Randbefund daneben als Sichtungsentwurf zeigen.
   - Ohne qualifizierten Kandidaten zwei bis drei beste Entwürfe als `Sichtungsentwurf – nicht integrationsbereit` zeigen. Für beides vorher [Qualität §5](../PUZZLE_QUALITY.md#5-diagnostische-sichtung) lesen.
   - Die Wahl erfolgt per `select`, zusammen mit eventuellen Befundannahmen.

## Harte Kriterien (Werkzeug prüft, Akteur bestätigt)

- Maße höchstens 50, gültige Werte. Mono genau 1, Farbig 2–8 tatsächlich verwendete Farben, passend zum Korridor: feste Achsen exakt, sonst höchstens das Maximum.
- Hinweise aus genau dieser Matrix. Vollständige Deduktion vom leeren Start mit unabhängig geprüftem Proof (H-02). `stalled`, `unique` oder Exitcode zertifizieren nicht.
- Gebundene Schwierigkeit 0.4 (H-06); aktuelle Motiv- und Korridorbindung (H-03/H-04).
- Randregel (H-01): mindestens eine belegte Zelle links oder rechts und eine oben oder unten. Auf beschnittenen Achsen immer erfüllt. Auf festen Achsen deckt nur eine ausdrücklich erteilte `exception` `frame` einen Verstoß.
- Farbtrennung: Ein negatives Farbpaar (Oklab-Regel) ist ein Befund. Nur eine ausdrückliche `exception` `palette:a:b` deckt ihn; dann [Qualität §8.4–8.5](../PUZZLE_QUALITY.md#84-verbindliche-berechnung-und-randwerte) lesen.

## Urteile je Kandidat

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

`raster_ready` mit Angebots-IDs, Maßen, Modus, Istfarbzahl, Schwierigkeit und echten Rasteransichten. Vor dem Angebot den aktuellen Record frisch mit dem Reader prüfen; das Remote-Ergebnis ist bereits so gebaut, Codex baut per Builder. Schritt 4 beginnt erst mit der tatsächlichen Rasterwahl.
