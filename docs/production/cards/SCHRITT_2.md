# Arbeitskarte Schritt 2 · Motivvorlage und Korridor

Lesen: [gemeinsame Regeln](GEMEINSAM.md), diese Karte und die Bildnorm [MOTIF](../images/MOTIF.md). Referenz: [Schritt 2](../authoring/PUZZLE_AUTHORING_STEP_2.md).

## Ziel

Choose one of 1–3 initial motif templates from the selected reveal and approve
one common `picross-raster-parameters-v2` corridor. End state `motif_review`;
after actual choice, `motif_approved`.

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

Apply [step 2 §2.4](../authoring/PUZZLE_AUTHORING_STEP_2.md#24-abstraktionsfreigabe).
The implementer checked [PW-MOTIF-OPTIONS](https://github.com/venomenon328/picross/issues/1152#pw-motif-options).
Independent review (PMO-A01) is required before merge.

- Offer 1–3 initial templates, normally 2–3 distinct abstractions; one only on
  explicit request or with a brief reason. Explain detail strategies.
  Corrections may temporarily exceed this initial cap beside their source.
- Same selected reveal, identity/proportions/perspective, protected features,
  recommended configuration and common v2 corridor.
- Free ground: transparent or uniform raster background colour (tolerance 16).
  [MV-02](../images/MOTIF.md#mv-02-darstellbarkeit): flat colours, hard edges,
  preserved features at least one cell at minimum width.
- After publication inspect **each** motif-raster preview: ChatGPT `inspect`,
  role `motif-raster`, motif ID ([PW_REMOTE](../../tools/PW_REMOTE.md));
  Codex `current_tools motif-preview`. Check target/minimum width, individual
  cells and sub-cell share. Missing protected features or about >5% sub-cell
  share at minimum width require simplification or a larger common corridor.
  This is no raster offer.
- Compare each original/preview with the reveal; record individual omissions,
  simplifications and losses.

| ID | Check per candidate |
| --- | --- |
| Q-M01 | Identity under abstraction; simplifications and effects on protected features |
| Q-M02 | Representability at proposed size and small view, supported by its preview; suggest simplification, size, crop or mode if needed |
| Q-M03 | Colour count, roles and effect of merging colours |

Hard prerequisites: chosen reveal bytes, rights (H-03), reveal approval (H-04).

## Übergabe

`motif_review`: all individual comparisons/previews/losses and one corridor.
Actual choice binds the selected motif file/hash, reveal and complete corridor;
only that template proceeds to step 3. Record approval only from the order
(ChatGPT `step3.input.choice`: `candidate, motif_sha256, approved, declaration`),
never from file arrival. Wait for actual motif/parameter approval.

Bei `info` den deutschen Entwurf am gewählten Reveal prüfen, nötigenfalls präzisieren und Belege erneuern. Mit `current.notes.suggest` binden, Handarbeit zum Vergleich erhalten. [Redaktionsregeln](../../tools/MOTIF_INFO.md) anwenden.
