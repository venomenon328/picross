# Schritt 2: Motivvorlage

**Version 0.8.0 · Dokumentrevision 15 · 08.12.2026 · RASTER-CLEAN-C**

Einstieg: [Arbeitskarte 2](../cards/SCHRITT_2.md). Dieses Dokument ist die
normative Referenz der Phase; es wird an den Auslösern der Karte gelesen.
Zuständige Qualitätsabschnitte: [Qualität](../PUZZLE_QUALITY.md) §2/§3.2 und
H-03/H-04 aus §4. Sicherung, Wiederaufnahme und Bildkorrektur: Kern §§6–7.

Vor dem Motivangebot jede Vorlage zusammen mit der gewählten Revealreferenz und dem vorgeschlagenen Parameterkorridor beurteilen. Motivurteile, Rechte und Dateibindung gehören in denselben Arbeitsrecord. Bei Wiederaufnahme nur offene Urteile oder geänderte Motiv-, Farb- und Parameterbindungen prüfen.

## 2. Motivvorlage nach Revealfreigabe

### 2.1 Konfiguration nach Bildfreigabe

Nach Bildfreigabe bei offener Konfiguration zwei bis drei sinnvolle Möglichkeiten
knapp vergleichen und eine empfehlen. Motivtreue, Darstellbarkeit, Logikrisiko
und Spielgefühl getrennt begründen; Rechtecke gleichberechtigt berücksichtigen.
Dies verlangt nicht mehrere tatsächliche Abstraktionsbilder.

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

4. Danach standardmäßig eine begründete Abstraktion aus den gespeicherten Bytes
   für die empfohlene Konfiguration erstellen. Weitere Varianten nur für konkrete
   offene Darstellungs-/Detailfragen, nicht zur Erfüllung einer Quote. Die
   Vorlage nach [MV-02](../images/MOTIF.md#mv-02-darstellbarkeit) für die
   Mindestbreite des Korridors zeichnen und mit der Rastervorschau
   (`motif-raster`, [#1105](https://github.com/venomenon328/picross/issues/1105))
   in Ziel- und Mindestbreite belegen; sie ist kein Rasterangebot und zertifiziert
   nichts. Reveal, Motivvorlage und Vorschau nebeneinander vorlegen; Verluste und
   Parameterkorridor benennen.
5. Vor Rasterproduktion echte Freigabe der Motivdatei samt Revision/Hash,
   Revealbezug, Invarianten und zulässigen Maß-/Modus-/Cropvarianten abwarten.
   Bildfreigabe ersetzt keine Motivfreigabe; Schweigen ist keine Entscheidung.

Übergabe: motif_review mit Reveal-/Motivvergleich, Verlusten und Parameterkorridor;
vor Rasterarbeit tatsächliche Motiv-/Parameterfreigabe abwarten.

### PW-FIND · Annahme und Motivfreigabe

Für aktuelle Befundentscheidungen gilt der Weg nach
[Kern §6.3](PUZZLE_AUTHORING.md#63-pw-find--phasenübergreifende-befundentscheidungen):
Konkrete zulässige Befunde der gewählten Abstraktion können im selben Auftrag
wie Motiv- und Parameterfreigabe angenommen werden. Revealbezug, Motivbytes,
geschützte Merkmale und eine vollständige zulässige Parameteralternative bleiben
gebunden. Eine Annahme ändert keine festen Maße, Farbzahl oder Motivgrenzen.
Korrigierte Motivbytes benötigen ihre tatsächliche Wahl trotz zulässig
fortgeführter Befundannahmen.
