# Schritt 2: Motivvorlage

**Version 0.8.0 · Dokumentrevision 18 · 21.12.2026 · PW-RASTER-B**

Einstieg: [Arbeitskarte 2](../cards/SCHRITT_2.md). Dieses Dokument ist die
normative Referenz der Phase; es wird an den Auslösern der Karte gelesen.
Zuständige Qualitätsabschnitte: [Qualität](../PUZZLE_QUALITY.md) §2/§3.2 und
H-03/H-04 aus §4. Sicherung, Wiederaufnahme und Bildkorrektur: Kern §§6–7.

Vor dem Motivangebot jede Vorlage zusammen mit der gewählten Revealreferenz und dem vorgeschlagenen Parameterkorridor beurteilen. Motivurteile, Rechte und Dateibindung gehören in denselben Arbeitsrecord. Bei Wiederaufnahme nur offene Urteile oder geänderte Motiv-, Farb- und Parameterbindungen prüfen.

## 2. Motivvorlage nach Revealfreigabe

### 2.1 Konfiguration nach Bildfreigabe

Bei [v2](../cards/V2_2.md) bindet der Auftrag feste und offene Felder. Innerhalb dieses Auftrags legt die KI den gemeinsamen Korridor fest. Die nachstehende Freigabe der Vorlage und des Korridors gilt nur für ältere Aufträge.

After reveal approval, compare two or three useful configurations where open
and recommend one. Explain fidelity, representability, logic risk and play feel
separately; consider rectangles equally. Template alternatives under §2.4 share
that recommended configuration and one common corridor.

- Regulär höchstens 50 Zellen je Achse; größere technische Werkzeuggrenzen sind
  keine Produktfreigabe. Klein (längste Achse bis 20), mittel (21–35) und groß
  (36–50) unterscheiden Detailspielraum, nicht logische Schwierigkeit.
- Acht Vordergrundfarben plus Leer sind die technische Obergrenze, kein Ziel.
  Die kleinste motivgerechte Palette empfehlen; Ausgangspunkt Mono oder 2–4 Farben.
  5–8 nur mit benanntem motivischem Nutzen und erklärtem Verlust bei Zusammenlegung.
- Farbzahl zählt tatsächlich verwendete Vordergrund-IDs; EMPTY zählt nicht,
  Weiß kann Vordergrundfarbe sein. Unbenutzte Einträge, ähnliche Schattierungen
  und dekorative Einzelzellen erfüllen keinen Farbwunsch. Vor Versiegelung auf
  nötige Einträge reduzieren und die erforderlichen Neuprüfungen ausführen.
- Genaue Farbzahl ist fest; Konflikte vor Abweichung klären. Ungefähr ist ein
  begründbar abweichendes Ziel innerhalb des vorgeschlagenen und danach
  freigegebenen Korridors. Eine frühe exakte Vorgabe von einer Vordergrundfarbe
  ergibt bei der Parameterfestlegung Mono, wenn der Modus offen war. Explizit
  farbig mit genau einer Farbe ist ein zu meldender Widerspruch. Bei offener Farbzahl
  die empfohlene Palette und eine sinnvoll reduzierte Alternative erläutern,
  Farbrollen nach [MV-03](../images/MOTIF.md#mv-03-farbrollen) benennen.
  Keine zusätzliche Vollmatrix verlangen.
- Maße, Seitenverhältnis und Palette zum Motiv wählen. Vor Nachweis keine
  Lösbarkeit versprechen. Für jede ungefähre Achse den frühen Wunsch als
  **bevorzugten Zielwert** führen.
- Neue Produktionen schlagen einen Korridor `picross-raster-parameters-v2`
  vor ([Form](../../../tools/puzzle_production/README.md#raster-corridor-v2-automatic-crop-and-trim)):
  Zielwert, Unter- und Obergrenze je Achse, Modus, Farbzahl, Methoden,
  optionaler Motivausschnitt und geschützte Merkmale. Unter- und Obergrenze
  begrenzen die **Importgröße**; jede Größe dazwischen gilt mit der Freigabe als
  zugelassen. Der Import schneidet automatisch auf den Motivinhalt zu und
  entfernt leere Außenlinien auf nicht festen Achsen, auch unter die
  Untergrenze. Dafür ist kein zusätzlicher Spielraum und keine Beschnittseite
  freizugeben. Exakte Achsen bleiben exakt und werden nie beschnitten.
- Beispiel für die Breite „ungefähr 20“: Ziel 20, Importgrenzen 17 bis 23. Ein
  Import mit 18 Spalten und zwei leeren Außenspalten ergibt ohne weitere
  Freigabe ein 16 Spalten breites Raster. Andere Motive und Größen erfordern
  eine eigene Begründung; es gilt keine pauschale Prozenttoleranz.
  Verbindlich wird der Korridor erst durch die tatsächliche Freigabe nach §2.4.
  Materielle Abweichungen vor weiterer Produktion entscheiden lassen. Ein
  bestehender v1-Korridor mit expliziten Importen bleibt gültig.

### 2.4 Abstraktionsfreigabe

The implementer verified [PW-MOTIF-OPTIONS](https://github.com/venomenon328/picross/issues/1152#pw-motif-options)
with two templates and their previews, and tested selection and sweep binding.
Independent review (PMO-A01) is required before merge. Existing orders stay bound.

4. Offer 1–3 initial templates from the exact selected reveal bytes, normally
   2–3 meaningfully different abstractions. One requires an explicit request
   or a brief reason why no useful second strategy exists; avoid near-duplicates.
   All candidates share the recommended configuration and exactly one v2 corridor.
   Preserve identity, perspective/pose, proportions and protected features under
   [MV-01–MV-03](../images/MOTIF.md). Vary silhouette/negative-space emphasis,
   internal structure or characteristic detail/flat-colour weighting; explain trade-offs.
   Judge Q-M01–Q-M03 separately per candidate. Compare reveal, template and its
   `motif-raster` preview at target/minimum width
   ([#1105](https://github.com/venomenon328/picross/issues/1105)); disclose losses.
   The preview is no raster offer or certification. Recheck affected candidates
   after a common corridor change. Correction successors may temporarily remain
   beside their source beyond the initial cap; existing correction budgets apply.
5. Await actual selection/approval binding the chosen motif file/revision/hash,
   reveal, invariants and complete common corridor, including permitted
   size/mode/crop variants. Only that template enters step 3; do not run sweeps
   per offered template. Reveal approval or silence is not motif/parameter approval.

Handover: `motif_review`; actual choice is required before raster work. In an [activated order](../cards/SCHRITT_3.md#aktivierter-ablauf-62) the chosen reveal and the approved corridor also feed the two direct drafts of step 3; the template approval still binds their context.

### PW-FIND · Annahme und Motivfreigabe

Für aktuelle Befundentscheidungen gilt der Weg nach
[Kern §6.3](PUZZLE_AUTHORING.md#63-pw-find--phasenübergreifende-befundentscheidungen):
Konkrete zulässige Befunde der gewählten Abstraktion können im selben Auftrag
wie Motiv- und Parameterfreigabe angenommen werden. Revealbezug, Motivbytes,
geschützte Merkmale und eine vollständige zulässige Parameteralternative bleiben
gebunden. Eine Annahme ändert keine festen Maße, Farbzahl oder Motivgrenzen.
Korrigierte Motivbytes benötigen ihre tatsächliche Wahl trotz zulässig
fortgeführter Befundannahmen.

Check the full German draft against the chosen original, recheck sources and revise as needed under the [editorial checklist](../../tools/MOTIF_INFO.md#editorial-checklist). Bind that reveal even when wording is unchanged. Keep a differing suggestion alongside manual edits until the owner resolves it.
