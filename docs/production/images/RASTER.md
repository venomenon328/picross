# Lösungsraster

Dokument-ID: `image-raster`
Status: `active`
Stand: 21.12.2026 · Kriterien: `Q-R01`, `Q-R02`, `Q-R03`, `Q-R04`

Normwörter und Geltung: [Bildverträge](README.md). Prüfzeitpunkt, Methode und
Einzelurteile: [Qualität §3.3](../PUZZLE_QUALITY.md#33-tatsächliches-raster).
Import, harte Logik-/Formatregeln und Korrekturbudgets: [Schritt 3](../authoring/PUZZLE_AUTHORING_STEP_3.md).

## RS-01 Diskrete Abstraktion

- MUSS: Bei [v2](../cards/V2_2.md) die jeweilige Direkt- oder Vorlagenquelle verwenden, sonst die freigegebene Motivvorlage. Hauptform, Perspektive und Identität erhalten.
- DARF: [aktiviert](../cards/SCHRITT_3.md#aktivierter-ablauf-62) zwei Direktentwürfe aus dem Abschlussbild ableiten.
- MUSS: ausschließlich exakte diskrete Zellwerte verwenden. Textur, Glättung und Zwischenfarben einer Vorschau sind keine weiteren Zellzustände.
- MUSS: ein Farbraster auch ohne Reveal als Bild erkennbar gestalten.
- DARF: bei Mono stärker abstrahieren; die farbige Enthüllung darf zusätzliche Klarheit schaffen.
- Für nachträgliche Änderungen des Abschlussbilds gilt [RV-02](REVEAL.md#rv-02-illustration).

## RS-02 Formen und Details

- MUSS: zusammenhängende Hauptformen, prägende Proportionen und notwendige Öffnungen/Negativräume erhalten.
- DARF: motivisch begründete Einzelzellen, beispielsweise ein Auge.
- DARF NICHT: eine wichtige Öffnung für leichteren Solvererfolg schließen oder zufällige Zusatzpixel, Randpixel, Rahmen oder eine neue Farbe als Logikanker hinzufügen.
- DARF NICHT: freie Zellen dekorativ auffüllen oder störendes Kleinstflächenrauschen als Detailreichtum ausgeben.
- DARF NICHT: Kanten durch Einzelzellen einer dritten Farbe oder Treppenmuster aus Zwischenfarben glätten (Dithering). Klare einheitliche Farbflächen mit harten Kanten sind das Ziel.
- EMPFEHLUNG: bei gleichwertiger Motivtreue die bereinigte Variante (weniger Einzelzellen) empfehlen.

## RS-03 Flächennutzung

- Belegung unter 15 % oder über 85 %, isolierte Einzelzellen und vollständig leere Innenzeilen/-spalten sind Prüfanlässe, keine automatischen Ablehnungsgrenzen.
- MUSS: bei diesen Prüfanlässen den konkreten motivischen Nutzen beziehungsweise die störende Wirkung beurteilen.
- DARF NICHT: Formen für eine Kennzahl verschlechtern, leere Innenstreifen mechanisch entfernen oder das Motiv zur Flächenfüllung strecken.
- Die technische Außenrandregel und ihr zulässiger Ausnahmeweg stehen ausschließlich in [Schritt 3 §4.2](../authoring/PUZZLE_AUTHORING_STEP_3.md#42-harte-kriterien).

## RS-04 Palette und sichtbare Zuordnung

- MUSS: sämtliche tatsächlich verwendeten Vordergrundfarben paarweise deutlich unterscheiden; auch seltene und unbenachbarte Paare zählen.
- MUSS: Motivfunktion jeder Farbe erhalten; ähnliche Schattierungen und unbenutzte Einträge offen benennen.
- Die verbindliche numerische Farbregel steht in [Qualität §8.4–8.5](../PUZZLE_QUALITY.md#84-verbindliche-berechnung-und-randwerte); ein positives Messergebnis ersetzt kein Sichturteil.
- Zell-/Hinweislesbarkeit ist ein eigener Prüfgegenstand nach Q-H01/Q-H02 im Qualitätsvertrag. Große isolierte Farbfelder sind dafür kein Ersatz.
