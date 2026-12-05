# Arbeitskarte Schritt 3 · Rasterangebote

Lesen: [gemeinsame Regeln](GEMEINSAM.md), diese Karte und die Bildnorm [RASTER](../images/RASTER.md). Referenz: [Schritt 3](../authoring/PUZZLE_AUTHORING_STEP_3.md).

## Ziel

Mindestens ein vollständig qualifiziertes Raster aus der freigegebenen Motivvorlage zur Rasterwahl; vorhandene sinnvoll unterschiedliche qualifizierte Alternativen dürfen mit kurzer Empfehlung dazu. Endzustand `raster_ready` (oder `raster_review`/`blocked` mit Grund).

## Ablauf

1. **Sweep statt Einzelimporte.** Mit einem freigegebenen v2-Korridor erzeugt ein Sweep die Kandidaten deterministisch: alle zulässigen Importgrößen, Inhaltszuschnitt, Randbeschnitt, billige Filter, Lösen, Rang nach Motivtreue, volle Zertifizierung der besten.
   - ChatGPT: `step3.input.sweep` = `motif_sha256`, `template` (`source_id, origin, rights, briefing, working_mode, background, alpha_below, palette`; Mono nur `ink`), `profile` `line`, `count` 3, `prefix` `sw1` (nächster Lauf `sw2`). Mit `pw-remote-v2` die Ansichten per `delivery` gleich mitbestellen: je `sw1-1..3` die Rollen `preview` und `cells-clues`. Details: [PW_REMOTE · Step 3](../../tools/PW_REMOTE.md#step-3-on-the-published-candidate).
   - Codex: `python -m tools.puzzle_production.current_tools sweep …` (Kandidatenordner, `sweep.json`, Kontaktbogen `sweep.png`), Übernahme per Builder-Request ([Tool-Anleitung](../../../tools/puzzle_production/README.md#raster-sweep-1054)).
   - Farbig: Palette aus den Farbrollen der Motivvorlage; Farbzahl im Korridor.
   - Nur bei v1-Korridor: Einzelimport `design`, je Versuch ein Kandidat.
2. **Sichten** je aufgenommenem Kandidaten: Raster klein, ohne Glättung vergrößert und mit Gitter neben Motivvorlage und Abschlussbild; Zell-/Hinweisansicht (`cells-clues`) für Q-H01/Q-H02.
3. **Urteilen** per `assessment` (`review`, `observations`, `ready`) und das automatische Label durch `label` ersetzen: `B × H · Monochrom|Farbig · sichtbare Merkmale`, ohne Farbnamen/RGB.
4. **Kein qualifizierter Kandidat:** zuerst die Ursache trennen.
   - `stalled`: `profile_check` mit `paired`.
   - Danach gezielt `diagnosis`, `fixed` oder `repair`.
   - Vor diesen Operationen [Schritt 3 §4.4](../authoring/PUZZLE_AUTHORING_STEP_3.md#44-reparaturen-und-änderungen) lesen, für die Paarlogik zusätzlich [PAIRED_LINES](../PAIRED_LINES.md).
   - Ein weiterer Sweep oder Import braucht ein benanntes unerfülltes Kriterium und eine neue Hypothese, etwa eine andere Palette. Für einen anderen Größenbereich ist eine neue Korridorfreigabe nötig.
5. **Angebot:** qualifizierte Kandidaten mit kurzer Empfehlung. Ohne qualifizierten Kandidaten zwei bis drei beste Entwürfe als `Sichtungsentwurf – nicht integrationsbereit` zeigen; dafür vorher [Qualität §5](../PUZZLE_QUALITY.md#5-diagnostische-sichtung) lesen. Die Wahl erfolgt per `select`, zusammen mit eventuellen Befundannahmen.

## Harte Kriterien (Werkzeug prüft, Akteur bestätigt)

- Maße höchstens 50, gültige Werte, Mono genau 1 / Farbig 2–8 tatsächlich verwendete Farben, passend zum Korridor (feste Achsen exakt, sonst höchstens Maximum).
- Hinweise aus genau dieser Matrix; vollständige Deduktion vom leeren Start mit unabhängig geprüftem Proof (H-02). `stalled`, `unique` oder Exitcode zertifizieren nicht.
- Gebundene Schwierigkeit 0.4 (H-06), aktuelle Motiv- und Korridorbindung (H-03/H-04).
- Randregel (H-01): je Achse mindestens eine belegte Außenzeile/-spalte. Auf beschnittenen Achsen immer erfüllt. Auf festen Achsen deckt nur die ausdrücklich erteilte `frame`-Ausnahme einen Verstoß.
- Farbtrennung: negative Farbpaare (Oklab-Regel) sind ein Befund. Nur eine ausdrückliche `palette:a:b`-Ausnahme deckt ihn; dann [Qualität §8.4–8.5](../PUZZLE_QUALITY.md#84-verbindliche-berechnung-und-randwerte) lesen.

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

`raster_ready` mit Angebots-IDs, Maßen, Modus, Istfarbzahl, Schwierigkeit und echten Rasteransichten. Schritt 4 beginnt erst mit der tatsächlichen Rasterwahl.
