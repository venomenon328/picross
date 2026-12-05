# Arbeitskarte Schritt 2 · Motivvorlage und Korridor

Lesen: [gemeinsame Regeln](GEMEINSAM.md), diese Karte und die Bildnorm [MOTIF](../images/MOTIF.md). Referenz: [Schritt 2](../authoring/PUZZLE_AUTHORING_STEP_2.md).

## Ziel

Eine Motivvorlage aus genau dem gewählten Abschlussbild und ein Parameterkorridor `picross-raster-parameters-v2` zur gemeinsamen Freigabe. Endzustand `motif_review`; nach der Freigabe `motif_approved`.

## Konfiguration

- Bei offener Konfiguration zwei bis drei sinnvolle Möglichkeiten knapp vergleichen und eine empfehlen: Motivtreue, Darstellbarkeit, Logikrisiko und Spielgefühl getrennt begründen; Rechtecke gleichberechtigt.
- Größe: höchstens 50 Zellen je Achse; klein bis 20, mittel 21–35, groß 36–50 (Detailspielraum, nicht Schwierigkeit).
- Palette: kleinste motivgerechte Wahl, Ausgangspunkt Mono oder 2–4 Farben; 5–8 nur mit benanntem Nutzen. Gezählt werden tatsächlich verwendete Vordergrundfarben; jede Farbe hat eine Motivrolle (MV-03). Bei offener Farbzahl die empfohlene Palette und eine reduzierte Alternative erläutern. Exakt eine Farbe bei offenem Modus ergibt Mono.
- Feste Vorgaben des Auftrags bleiben fest. Widersprüche (z. B. „farbig mit genau einer Farbe“) vor der Produktion klären.

## Korridor v2

```json
{"format": "picross-raster-parameters-v2",
 "constraints": {"width": {"kind": "approximate", "target": 20, "minimum": 17, "maximum": 23},
                 "height": {"kind": "open", "target": null, "minimum": 12, "maximum": 30},
                 "foreground_colors": {"kind": "exact", "target": 1, "minimum": null, "maximum": null}},
 "mode": "mono", "methods": ["area"], "source_crop": null,
 "derivation": {"cell_edits": true, "protected_features": ["Henkelöffnung", "Ausgießer"]}}
```

- `target` ist der frühe Wunsch, sonst die Empfehlung. `minimum`/`maximum` begrenzen die **Importgröße**; der Sweep probiert alle Größen dazwischen.
- Leere Außenzeilen und -spalten werden auf nicht festen Achsen automatisch entfernt, auch unter das Minimum. Dafür ist kein Spielraum einzuplanen. Feste Achsen (`exact`) bleiben exakt und werden nie beschnitten.
- `methods` normalerweise `["area"]`. `source_crop` nur für einen bewusst gewählten Motivausschnitt (Pixelrechteck), sonst `null`.
- `protected_features` nennt Merkmale, die Korrekturen nicht verändern dürfen.
- Genau **eine** v2-Option zur Freigabe vorschlagen; der Sweep verweigert mehrere Optionen. Ein älterer v1-Korridor bleibt gültig, nutzt aber weder Autozuschnitt noch Sweep.

## Motivvorlage

- Standardmäßig eine Vorlage für die empfohlene Konfiguration; weitere nur für konkrete offene Darstellungsfragen.
- Freier Grund transparent oder einheitlich in genau der späteren Hintergrundfarbe des Rasterdesigns (Toleranz 16), sonst findet der automatische Zuschnitt den Inhalt nicht.
- Abschlussbild und Vorlage nebeneinander vorlegen, Zusammenfassungen, Auslassungen und Verluste benennen.

| ID | Prüfen |
| --- | --- |
| Q-M01 | Gemeinsame Identität bei kontrollierter Abstraktion; jede Zusammenfassung und ihre Wirkung auf geschützte Merkmale |
| Q-M02 | Darstellbarkeit in vorgeschlagener Rastergröße und kleiner Ansicht; bei Mangel Größe, Ausschnitt oder Modus als Alternative |
| Q-M03 | Farbzahl und Farbrollen, Wirkung einer Zusammenlegung |

Harte Voraussetzungen: Ableitung aus den gewählten Revealbytes, Nutzungsgrundlage (H-03), Revealfreigabe (H-04).

## Übergabe

`motif_review` mit Reveal/Motiv-Vergleich, Verlusten und Korridor. Die Freigabe bindet Motivdatei, Hash, Revealbezug und den vollständigen Korridor. Sie gelangt nur über den Auftrag in den Record (ChatGPT: `step3.input.choice` mit `candidate, motif_sha256, approved, declaration`), nie aus dem Dateieingang. Vor der Rasterarbeit die tatsächliche Freigabe abwarten.
