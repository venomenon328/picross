# Abschlussbilder

Dokument-ID: `image-reveal`
Status: `active`
Stand: 14.12.2026 · Kriterien: `Q-B01`, `Q-B02`, `Q-B03`

Normwörter und Geltung: [Bildverträge](README.md). Prüfzeitpunkt, Methode und
Einzelurteile: [Qualität §3.1](../PUZZLE_QUALITY.md#31-abschlussbildphase).
Auswahl und Revision: [Schritt 1](../authoring/PUZZLE_AUTHORING_STEP_1.md).

## RV-01 Motividentität

- MUSS: Hauptgegenstand, charakteristische Silhouette, motivgerechte Anatomie, stimmige Perspektive, Proportionen und notwendige Negativräume erhalten.
- MUSS: ausdrückliches Briefing, bindende Referenz und geschützte Merkmale erfüllen. Eine freie Interpretation muss als solche beauftragt sein.
- DARF NICHT: ungewollte anatomische Artefakte oder eine vom freigegebenen Motiv abweichende Ansicht als bloße Verfeinerung ausgeben.

## RV-02 Illustration

For [PW-REVEAL-STYLE](https://github.com/venomenon328/picross/issues/1152#issuecomment-7713861866), the implementer verified both order routes and inspected three samples at both sizes. Independent review is required before merge.

- MUSS: a warm, clear, finished hand-drawn 2D illustration. The drawing hand must remain visible at normal small display size, for example through controlled lively strokes, variable line weight, organic shapes or drawn/painted colour application.
- MUSS: remain coloured and developed for mono rasters; coherent colour areas, internal forms, characteristic surface details and restrained shading provide motif-specific detail beyond the raster.
- MUSS: share a coherent shape, contour and surface treatment across the series; avoid decorative tiny fragments.
- DARF: ink, marker or another motif-suitable drawing technique, with more colours/details than [motif](MOTIF.md) and [raster](RASTER.md). No fixed black outline, palette, beige ground, stains or scribbles is required.
- DARF NICHT: photorealism, 3D/glossy rendering, a mechanically smooth vector/clipart appearance, enlarged cell graphics or a merely coloured silhouette. Texture over otherwise mechanically smooth forms does not establish a hand-drawn style.
- DARF NICHT: double/frayed edges, weak tonal separation, overloaded scenery, unwanted lettering or watermarks. Deliberate hand-drawn variation must still satisfy RV-03.
- DARF NICHT: adapt the reveal retroactively to a divergent motif/raster or simplify it mechanically to justify technical failures.

## RV-03 Transparenz und Kanten

- MUSS: echte Transparenz außerhalb des Motivs und in wirklichen Aussparungen. Ein Alphakanal bei weiterhin deckender Außenfläche genügt nicht.
- MUSS: weiße und helle Motivteile, Glanzlichter, Farben, feine Details und Konturen erhalten. Helligkeit allein ist kein Freistellkriterium.
- MUSS: saubere Alphakanten in großer und kleiner Darstellung; keine hellen Matten, störenden hellen/dunklen Säume, ausgeschnittenen Motivdetails oder ausgefransten Konturen.
- DARF: teiltransparente Randpixel.
- DARF NICHT: weiß oder cremefarben übermalte Außenflächen als Transparenz ausgeben.

## RV-04 Szenen

- MUSS: notwendige Szenenumgebung, prägende räumliche Beziehungen, Perspektive, Proportionen, Ausschnitt und Komposition erhalten.
- MUSS: eine motivgerechte transparente Außengestaltung oder Vignette konkret ausarbeiten und an der tatsächlichen Bildfassung beurteilen.
- DARF NICHT: Himmel, Meer, Boden oder anderes inhaltlich relevantes Umfeld pauschal entfernen.
- DARF NICHT: einen beliebigen opaken Bildkasten allein mit der Begründung „Szene“ zulassen.
- Weitergehende Motiv-/Kompositionsänderungen vor Bearbeitung entscheiden lassen; die Freigabefolgen regelt [Authoring](../authoring/PUZZLE_AUTHORING.md#gemeinsame-bildkorrektur).

## RV-05 Fertige Auswahlfassung

- MUSS: neue Bilder bereits transparent zur Auswahl vorlegen und in diesem Stand freigeben lassen.
- Nachträgliche Freistellung einer bereits freigegebenen Datei ist eine neue Bildrevision; sie darf nicht stillschweigend die freigegebenen Bytes ersetzen.
- Die technische Alphakette und der Austausch integrierter Dateien folgen [Revealtechnik](../REVEAL_TRANSPARENCY.md); diese Bildnorm definiert keine zusätzlichen Importformate oder Runtimeoperationen.
