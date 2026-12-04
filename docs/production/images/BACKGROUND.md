# Kontextzeichnungen

Dokument-ID: `image-background`
Status: `active`
Stand: 04.12.2026 · [#955](https://github.com/venomenon328/picross/issues/955), [#1033](https://github.com/venomenon328/picross/issues/1033) · Kriterien: `Q-HG01`–`Q-HG04`, `H-07`

Normwörter und Geltung: [Bildverträge](README.md). Prüfzeitpunkt, Methode und
Einzelurteile: [Qualität §9.1](../PUZZLE_QUALITY.md#91-isolierte-visuelle-beurteilung).
Kandidaten, Korrekturbudget und Auswahl: [Schritt 4](../authoring/PUZZLE_AUTHORING_STEP_4.md).
Profile und Runtimegeometrie: [Hintergrundtechnik](../PUZZLE_BACKGROUNDS.md#hg31--zwei-geschlossene-bildprofile).

## HG-01 Kontext

- MUSS: das Umfeld des Motivs zeigen.
- DARF NICHT: den konkret zu erratenden Gegenstand, seine Lösungssilhouette, eine Rasterkopie, den Motivnamen oder vom Spielerfortschritt abgeleitete Inhalte zeigen.
- DARF: indirekte Kontexthinweise. Universelle Spoilerfreiheit ist keine zugesicherte Eigenschaft.
- DARF NICHT: eingebrannte Buchoberfläche/UI, Schrift oder Wasserzeichen enthalten.

## HG-02 Beiläufige Handskizze

- MUSS: wie eine beiläufig entstandene Bleistiftskizze einer zeichnerisch begabten Person wirken; spontane Kritzelei auf einer Seite, erkennbare Kompetenz, lockere Ausführung.
- MUSS: helles neutralgraues Graphit, sichtbare einzelne Bleistiftstriche, natürlich variierende Strichführung/-stärke und lebendige teilweise offene oder nachgezogene Konturen zeigen. Formen bleiben lesbar, dürfen stellenweise nur angedeutet sein.
- MUSS: deutlich als Handzeichnung erkennbar sein; die Hand bleibt sichtbar in unregelmäßiger Strichführung, ungleichmäßigem Druck sowie nachgesetzten oder doppelten Konturen.
- PRIORITÄT: glaubwürdige Handskizze vor Detailperfektion. Komplexität und Ausarbeitungsgrad getrennt beurteilen.
- DARF: einzelne Objekte, Objektgruppen oder komplexe zusammenhängende Szenen. Keine maximale Objektanzahl und keine Pflicht zur Simplizität. Szenenbezug: HG-07.
- EMPFEHLUNG: Imperfektionen wie kleinere Ungenauigkeiten, Suchlinien, korrigierte/überzeichnete Konturen, leichte Asymmetrien und vereinzelte Radierspuren sind erwünscht. Dosiert und nicht in jedem Bild gleich; sie gehören zur Zeichnung und liegen nicht als Dekor darüber.
- DARF NICHT: Imperfektionen als Pflichtmerkmal, wiederkehrendes Schema oder flächiges Effektmuster einsetzen, etwa dieselbe Radierspur in jedem Kandidaten.
- DARF NICHT: eine hochprofessionelle fertig ausgerenderte Atelier-/Ausstellungszeichnung liefern; ausgeschlossen sind makellos durchmodellierte Tonwerte, hyperrealistische Oberflächendetails, steril präzise Kanten, homogen perfekte Schattierungen und durchgehend finalisierte Konturen. Ein Graphitfilter auf einer polierten Illustration genügt nicht.
- DARF NICHT: absichtlich chaotische, unlesbare oder karikaturhaft schlechte Zeichnung als Ersatz für Skizzenhaftigkeit verwenden.

## HG-03 Schraffur und Helligkeit

- MUSS: motivgerecht dosierte, sichtbar von Hand geführte Schraffur/Kreuzschraffur verwenden; Richtung und Dichte folgen grob der Form.
- MUSS: wie eine pragmatische Bleistiftschraffur wirken: zügig gesetzt, in Richtung und Abstand unregelmäßig, mit überstehenden oder zu kurzen Strichenden und stellenweise unsauber gefüllten Flächen. Saubere, gleichmäßige Parallelschraffur ist die Ausnahme, nicht der Regelfall.
- DARF: dicht schraffierte Objektflächen, auch große oder zusammenhängende Partien, sofern deren Tonwerte sichtbar aus glaubwürdiger Hand-/Kreuzschraffur entstehen. Flächengröße allein ist kein Überarbeitungsgrund. Die Schraffur liegt direkt auf dem durchscheinenden Spielpapier, nicht auf einer hellen Grundfüllung.
- DARF NICHT: glatte digitale Deckflächen, gleichmäßige Farbaufträge ohne erkennbare Graphitstriche oder perfekt weichgerenderte Schattierungen verwenden.
- MUSS: gegenüber der älteren Hintergrundserie insgesamt geringfügig heller und zurückhaltender wirken; Raster, Hinweise und UI nicht unnötig überlagern. Helligkeit durch Strichgewicht, Schraffurdichte und Transparenz der Graphitspuren erzeugen, nicht durch weiße oder helle flächige Aufhellung.
- DARF NICHT: so blass, ausgewaschen oder detailarm werden, dass Konturen und feine Striche verschwinden. Kein numerischer Helligkeits-/Alphagrenzwert; die Runtime-Deckkraft wird dadurch nicht verändert.
- MUSS: Luftigkeit durch Gewichtung erzeugen: tragende Hauptformen, zurückgenommene Nebeninformationen und bewusst offene Bereiche. Dichtere schraffierte Objektpartien bleiben erlaubt.

## HG-04 Transparenz

- MUSS: echte PNG-Transparenz in allen nicht mit Graphit gezeichneten Bereichen besitzen: freie Außen- und Zwischenräume, freie Innenflächen auch innerhalb geschlossener Objektkonturen, Lücken zwischen Strichen und Schraffuren sowie ausgesparte Glanzlichter. Das tatsächliche Spielpapier bildet den sichtbaren Bildgrund; ein Alphakanal allein genügt nicht.
- MUSS: wie direkt auf die Buchseite gesetzte Graphitspuren wirken. Auch Schraffuren besitzen keine weiße oder helle Unterlegung; unbemalte Stellen und natürliche Lücken lassen das Papier unverfälscht sichtbar.
- DARF: dichte gezeichnete Objektpartien und antialiasierte Graphitstriche; tatsächlich gezeichnete Stellen müssen nicht punktweise transparent sein. Keine numerische Helligkeits- oder Alphapixelquote.
- DARF NICHT: weiße, cremefarbene oder sonstige helle deckende bzw. flächig aufhellende Grundfüllungen innerhalb von Objekten, auch nicht unter sichtbarer Schraffur, weiße ausgeschnittene Objektkörper oder Weißpigment als Glanzlicht verwenden. Eine frei gestellte Außenkontur allein genügt nicht.
- DARF NICHT: störende Säume, verlorene feine Striche, unerwünscht deckende freie Flächen, weiße Bildkästen, gemaltes Schachbrett, Papierimitation oder geometrische Ersatzzeichnung enthalten.
- Bei der Erzeugung und gezielten Bildkorrektur diese innere Transparenz ausdrücklich vorgeben. Kein pauschales Entfernen aller hellen Pixel als Ersatz für die zeichnerische Korrektur; feine Graphitspuren und natürliche Schraffuren erhalten.

## HG-05 Ganze Leinwand

- MUSS: neue Kandidaten und beauftragte neue Bildrevisionen als vollständige zusammenhängende transparente Einzelbilder exakt 3:1 herstellen; tatsächliche PNG-Breite = 3 × Höhe. Native Maße sind variabel, beispielsweise 2172×724.
- MUSS: die gesamte Leinwand einschließlich bewusstem Freiraum komponieren; geplante seitliche Positionen und sichere Falz-/Randabstände erhalten. Gemeinsamer Fit und Anker folgen dem technischen Profil.
- MUSS: Szene, seitliche Schwerpunkte und Höhenverteilung nach HG-07 bereits für die vollständige Leinwand planen.
- DARF NICHT: Alpha-Bounds-Crop, Nachzentrieren nur des sichtbaren Motivs, Seitenpadding, Zusammensetzen generierter Hälften, Stretch, Beschnitt oder Motivverschiebung zur Formatheilung einsetzen.
- Keine Randpixel-, Prozentbelegungs-, Objektzahl- oder Zwei-Eckenpflicht. Die Beispielbreite ist keine technische Mindestbreite.

## HG-06 Randabschluss

- MUSS: jedes Objekt und jeden zusammenhängenden Szenenteil vollständig innerhalb der Leinwand zeigen oder an jeder erreichten Bildkante zeichnerisch weich in echte Transparenz auslaufen lassen.
- MUSS: an allen vier Rändern Konturen, Schraffur und sichtbare Tonwerte berücksichtigen. Baumkronen, Stämme, Dächer, Gebäude und weiterführende Szenenformen dürfen nicht plötzlich abgeschnitten erscheinen.
- DARF NICHT: harte Schnittlinien, unvermittelt endende Stämme oder scharf abgeschnittene Silhouetten als offenen Bildaufbau zulassen.
- DARF NICHT: Crop, Padding, technische Randkaschierung oder deckende Fade-Balken als Ersatz für eine stimmige Zeichnung verwenden.
- DARF: weich auslaufende Motive bis zum Rand sowie asymmetrische, hohe oder zusammenhängende Kompositionen. Keine Pflicht zu leeren Rändern oder festen Alpha-/Pixelwerten.
- Klassifikation: unabdingbare Voraussetzung H-07; keine redaktionelle Abweichungsannahme für harte Anschnitte.

## HG-07 Szene und Raumnutzung

- BEZUG: Die horizontale Mitte ist der breite zentrale Bereich der vollständigen 3:1-Leinwand, nicht nur die senkrechte Mittellinie oder die Mitte der sichtbaren Alpha-Bounds. Maßstab ist die gesamte verfügbare Zeichenhöhe.
- ZWECK: Die Mitte bleibt ruhiger als die Seiten, weil dort das Raster liegt; Profilgröße und Anker begrenzen Überschneidungen bereits. Die seitlichen Bereiche tragen die Hintergrunddetails.
- EMPFEHLUNG: das Umfeld als zusammenhängende Szene über die Leinwandbreite anlegen. Objekte stehen in einem räumlichen Zusammenhang, etwa auf gemeinsamem Grund, an einem Ort oder in einer Handlung. Eine lose Reihung einzelner freigestellter Gegenstände soll nicht der Regelfall sein, ist aber kein Mangel.
- EMPFEHLUNG: beide Seiten in die Komposition einbeziehen. Ein Schwerpunkt auf nur einer Seite bleibt zulässig.
- MUSS: die tragenden Hauptformen und höheren Motivteile seitlich gewichten und die Mitte niedriger als die tragenden Seiten halten.
- DARF: die Mitte mit Szenenteilen in mittlerer Höhe nutzen. Eine fast leere oder nur bodennahe Mitte ist kein eigenes Ziel; vollständig freie Mitte sowie flache Bodendetails oder niedrige Verbindungen bleiben zulässig.
- EMPFEHLUNG: die Raumnutzung nach der Form des gewählten Rasters richten:
  - deutlich hochformatiges Raster: Seiten großzügig nutzen, Mitte eher niedrig halten;
  - kleines, annähernd quadratisches Raster: Seiten und Mitte ausgiebig nutzen;
  - deutlich querformatiges Raster: Mitte darf etwas höher werden, die linke Seite sparsamer nutzen, weil dort die Zeilenhinweise liegen.
  Das sind Richtwerte, keine Quoten oder Ablehnungsgründe.
- DARF NICHT: die Zeichnung als zentrale Motivinsel mit weitgehend leeren Seiten anlegen. Kleine seitliche Nebendetails gleichen einen weiterhin zentralen Hauptkörper nicht aus.
- DARF NICHT: in der Mittelzone einen Großteil der Zeichenhöhe durch hohe Einzelobjekte, übereinandergestellte Objektgruppen, aufragende Diagonalen oder hoch durchlaufende Querformen belegen. Eine seitliche Objektbasis genügt nicht, wenn die hohe Form weit in die Mitte hineinragt.
- MUSS: die sichtbaren Gesamtformen und ihren Höhenverlauf beurteilen. Transparente Innenräume, offene Umrisse oder Zwischenlöcher innerhalb hoher Mittelobjekte ersetzen keine niedrigere Mitte; geringe Strichdichte oder helles Graphit beheben eine falsche Platzierung nicht.
- Keine feste Pixel-/Prozentquote, keine Symmetrie- und keine Zwei-Eckenpflicht; auch die Seiten müssen nicht die volle Höhe nutzen. Randabschluss weiterhin nach HG-06.

## HG-08 Stilbezogene Korrektur

- Bei erkennbar professioneller Ausarbeitung nach HG-02 den Ausarbeitungsgrad, die Konturperfektion und Renderglätte reduzieren und den Handcharakter nach HG-02/HG-03 stärken.
- DARF NICHT: zur Stilkorrektur pauschal Objekte entfernen oder Imperfektionen schematisch über das Bild legen.
- Diese Beurteilung gehört zu Q-HG02; keine zusätzliche Kriterien-ID, numerische Quote, Pflichtspur oder persönliche Bild-/Buchabnahme.

## HG-09 Vielfalt der Angebote

- MUSS: Die Kandidaten eines Angebots unterscheiden sich nicht nur im Inhalt, sondern auch in der Raumnutzung, etwa in Seitengewichtung, Höhe der Mitte oder Dichte. So bleibt die Wahl, welche Nutzung zur Rastergröße passt, bei der Entscheidung.
- Jeder Kandidat erfüllt HG-07 für sich. Reine Spiegelungen oder Verschiebungen derselben Zeichnung zählen nicht als eigene Raumnutzung.
