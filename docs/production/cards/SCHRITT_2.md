# Arbeitskarte Schritt 2 · Motivvorlage und Korridor

Lesen: [gemeinsame Regeln](GEMEINSAM.md), diese Karte und die Bildnorm [MOTIF](../images/MOTIF.md). Referenz: [Schritt 2](../authoring/PUZZLE_AUTHORING_STEP_2.md).

## Ziel

Eine Motivvorlage aus genau dem gewählten Abschlussbild und ein Parameterkorridor `picross-raster-parameters-v2` zur gemeinsamen Freigabe. Endzustand `motif_review`; nach der Freigabe `motif_approved`.

## Konfiguration

- Offene Konfiguration: zwei bis drei Möglichkeiten knapp vergleichen (Motivtreue, Darstellbarkeit, Logikrisiko, Spielgefühl; Rechtecke gleichberechtigt), eine empfehlen.
- Größe: höchstens 50 Zellen je Achse; klein bis 20, mittel 21–35, groß 36–50 (Detailspielraum, nicht Schwierigkeit).
- Palette: kleinste motivgerechte Wahl, Ausgangspunkt Mono oder 2–4 Farben; 5–8 nur mit benanntem Nutzen. Gezählt werden tatsächlich verwendete Vordergrundfarben, jede mit Motivrolle (MV-03). Offene Farbzahl: Empfehlung plus reduzierte Alternative. Eine Farbe bei offenem Modus ergibt Mono.
- Feste Auftragsvorgaben bleiben fest; Widersprüche (z. B. „farbig mit genau einer Farbe“) vorher klären.

## Korridor v2

```json
{"format": "picross-raster-parameters-v2",
 "constraints": {"width": {"kind": "approximate", "target": 20, "minimum": 17, "maximum": 23},
                 "height": {"kind": "open", "target": null, "minimum": 12, "maximum": 30},
                 "foreground_colors": {"kind": "exact", "target": 1, "minimum": null, "maximum": null}},
 "mode": "mono", "methods": ["area"], "source_crop": null,
 "derivation": {"cell_edits": true, "protected_features": ["Henkelöffnung", "Ausgießer"]}}
```

- `target`: früher Wunsch, sonst Empfehlung. `minimum`/`maximum` begrenzen die **Importgröße**; der Sweep probiert alle Größen dazwischen. Leere Außenlinien nicht fester Achsen entfernt er automatisch, auch unter das Minimum; `exact` bleibt exakt.
- `methods` normalerweise `["area"]` (deckt farbig `majority`). `cell_edits: true` erlaubt bereinigte Sweep-Varianten. `source_crop` nur für einen bewusst gewählten Ausschnitt, sonst `null`. `protected_features`: Merkmale, die Korrekturen nicht ändern dürfen.
- Genau **eine** v2-Option vorschlagen; der Sweep verweigert mehrere. Ein v1-Korridor bleibt gültig, ohne Autozuschnitt und Sweep.

## Motivvorlage

- Eine Vorlage für die empfohlene Konfiguration; weitere nur für konkrete offene Darstellungsfragen.
- Freier Grund transparent oder einheitlich in der späteren Hintergrundfarbe des Rasterdesigns (Toleranz 16), sonst scheitert der Autozuschnitt.
- Nach [MV-02](../images/MOTIF.md#mv-02-darstellbarkeit) für das Raster zeichnen: einheitliche Flächen, harte Kanten, jedes Merkmal bei der Mindestbreite mindestens eine Zelle breit.
- **Rastervorschau** ([#1105](https://github.com/venomenon328/picross/issues/1105)) nach der Veröffentlichung, vor der Übergabe: ChatGPT `inspect` mit Rolle `motif-raster` und Motiv-ID ([PW_REMOTE](../../tools/PW_REMOTE.md)), Codex `current_tools motif-preview`. Sie zeigt Ziel- und Mindestbreite mit Einzelzellen und Anteil unter einer Zelle. Fehlt ein geschütztes Merkmal oder liegt der Anteil bei der Mindestbreite über etwa 5 %: Vorlage vereinfachen oder Korridor vergrößern. Kein Rasterangebot.
- Abschlussbild, Vorlage und Vorschau vergleichen; Zusammenfassungen, Auslassungen und Verluste in den Urteilen benennen.

| ID | Prüfen |
| --- | --- |
| Q-M01 | Gemeinsame Identität bei kontrollierter Abstraktion; jede Zusammenfassung und ihre Wirkung auf geschützte Merkmale |
| Q-M02 | Darstellbarkeit in vorgeschlagener Rastergröße und kleiner Ansicht, belegt mit der Rastervorschau; bei Mangel Vereinfachung, Größe, Ausschnitt oder Modus als Alternative |
| Q-M03 | Farbzahl und Farbrollen, Wirkung einer Zusammenlegung |

Harte Voraussetzungen: Ableitung aus den gewählten Revealbytes, Nutzungsgrundlage (H-03), Revealfreigabe (H-04).

## Übergabe

`motif_review` mit Reveal/Motiv-Vergleich, Rastervorschau, Verlusten und Korridor. Die Freigabe bindet Motivdatei, Hash, Revealbezug und den vollständigen Korridor. Sie gelangt nur über den Auftrag in den Record (ChatGPT: `step3.input.choice` mit `candidate, motif_sha256, approved, declaration`), nie aus dem Dateieingang. Vor der Rasterarbeit die tatsächliche Freigabe abwarten.
