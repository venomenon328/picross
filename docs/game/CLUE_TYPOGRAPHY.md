# HC · Hinweis-Typografie und Fitgeometrie

## Geltung und Zuständigkeit

Dieser Vertrag besitzt aktive Zahl-/Markerressourcen, Messhüllen, Schriftgrad-
und Slotwahl, Fit, C1-Farbkontur und Vollhinweis-Typografie. Die Regeln im
aktuellen Git-Stand sind der Fachvertrag; Liefer- und Abnahmebelege stehen am
konkreten Head im Issue/PR.

| Detail | Maßgebliche Quelle |
| --- | --- |
| Ableitung von OPEN/FILLED/CLOSED und semantische Speicherung | [P1](PROTOTYPE_P1.md) |
| Deckkräfte, X-Zeichnung und stabile Statusidentität | [CLUE_STATUS](CLUE_STATUS.md) |
| Hinweisdrag, Drop, Overlayinteraktion und Cursorlinien | [CLUE_INTERACTION](CLUE_INTERACTION.md) |
| Normale UI-/Überschriftrollen | [HAND_DRAWN_UI](HAND_DRAWN_UI.md) |
| Zählergröße und Cursoranker | [CELL_DRAG](CELL_DRAG.md) |
| Arbeitsflächen-Translation nach Fit | [UI_DRAWING_STYLE · VS2-N02](UI_DRAWING_STYLE.md) |

Historische Chalkboard-/24-/18-Slots sind keine parallelen aktiven Maße.

## Schrift und Rechtequelle

[HZ-Wahl-A / #940](https://github.com/venomenon328/picross/issues/940) legt die wählbare Hinweisrolle fest. Standard ist Delight Coffee Regular; alternativ stehen Balsamiq Sans Regular und Patrick Hand Regular zur Wahl. Die Auswahl gilt für sämtliche Zahlentokens, auch in monochromen Rätseln, der Vorschau und im Hilfebeispiel. Der Cursorzähler übernimmt die gewählte Schrift mit seinen eigenen ZR-Maßen. Bindung und tatsächliche Lieferung werden im Paket nachgewiesen.

Die beiden unveränderten Regular-TTF werden offline mit Original-OFL 1.1 in
Windows und Web ausgeliefert. Herkunft ist Google Fonts am Commit
`3be84ecb1cb6f259e6766badc72d86fcb28f5232`.

| Original | Version und Copyright | Bytes und SHA-256 |
| --- | --- | --- |
| [Balsamiq Sans](https://github.com/google/fonts/tree/3be84ecb1cb6f259e6766badc72d86fcb28f5232/ofl/balsamiqsans) | 1.020, The Balsamiq Sans Project Authors (2011), [Original-OFL](../../game/art/drawing/balsamiq-sans/OFL.txt) | 407528, `fcc9c00a9ad6e78673fa84653745569097241d99b5d1387a23f395858ed46b7e` |
| [Patrick Hand](https://github.com/google/fonts/tree/3be84ecb1cb6f259e6766badc72d86fcb28f5232/ofl/patrickhand) | 1.003, Patrick Wagesreiter (2010–2012 laut [Original-OFL](../../game/art/drawing/patrick-hand/OFL.txt)) | 214772, `0f173b3e6cb6d1af25babf7f0057c5ac4ee11f9992b0469bb817e967ef4ad0fc` |

`game/art/drawing/DelightCoffee-Regular.ttf`: unveränderte Delight Coffee Regular,
Version 1.000, Syafrizal a.k.a. Khurasan (2023), 32268 Bytes, SHA-256
`4031afdb556558ffdecd48488fd1ae7eee857e804f4622ac5154cc7bb0c4cb23`.
Das [Originalarchiv](../font-inputs/delight_coffee.zip) ist bytegleich zum
DaFont-Download. Originalhinweise, Quellenprüfung und Eigentümerentscheidung
HC-E01 stehen in der [NOTICE](../../game/art/drawing/DelightCoffee-NOTICES.md).
`fsType=4` und die allgemeine App-/Game-Lizenzseite sind offengelegt; keine OFL
oder zusätzliche Autorenfreigabe wird behauptet.

Offline geladen; Ziffern haben keine Fallbacks, Systemfontsuche ist aus. Nur `…`
und `–` wählen ausdrücklich gebündeltes Plex. TTF und Originalhinweise werden
ins PCK exportiert; der Spieler-Lizenzordner enthält zusätzlich die NOTICE.

## C1 · Farbkontur

Der freigegebene Folgevertrag [HZ-Wahl-A](https://github.com/venomenon328/picross/issues/940)
verwendet denselben Zeichenpfad für Zeile, Spalte, Drag, Overlay, Hilfebeispiel
und Einstellungsvorschau. Alle farbigen Zahlen erhalten eine opake helle,
glyphennahe Unterlegung. Auf der gemeinsamen Grundlinie folgen je nach Kontrast
die dunkle Kontur und zuletzt die Originalglyphe in der Rätselfarbe.

Für den jeweiligen Zustand wird die effektive Füllung so berechnet, wie sie
direkt auf dem hellen Saum ohne dunkle Kontur erscheint. Ab **4,5:1**
ungerundetem relativen Leuchtdichtekontrast gegen den Saum genügt die helle
Unterlegung. Unter der Schwelle wird zusätzlich die dunkle Kontur gezeichnet.
In diesem Zweig muss die wirksame Kontur selbst mindestens 4,5:1 zum Saum
erreichen. Beide Vergleiche berücksichtigen Alpha und wirksame Elternmodulation.
Maßgeblich sind [Statusdarstellung](CLUE_STATUS.md) und die sRGB-Leuchtdichte
nach [G18](https://www.w3.org/WAI/WCAG22/Techniques/general/G18).
Die Schwelle beschreibt das wirksame Schutzpaar; die Erkennbarkeit der
geglätteten Ziffern und ihres Farbtons wird am gerenderten Bild beurteilt.

Die Wahl hängt allein von wirksamer Farbe und Zustand ab, ohne Abtasten der
Hintergrundzeichnung oder Bindung an einen Palettenplatz. Der Farbwert
bleibt original. Mono-Zahlen und Plex-Marker erhalten keine farbige Schutzbehandlung.
Auf beiden Zweigen bleiben Zwischenräume und Innenräume der gewählten Schrift
lesbar. Die Erledigtmarkierung folgt weiterhin HS-D02.

[HZ-Kontur-B](https://github.com/venomenon328/picross/issues/940#hz-kontur-b) ergänzt
die von der Schrift unabhängige Wahl der Schutzgeometrie. „Klassische Kontur“ ist Standard
und Fallback und behält die integrierten HZ-Wahl-A-Silhouetten einschließlich der
bisherigen Innenraumkorrektur. Beim automatischen C1-Kontrast gilt dieselbe
Farbrechnung für alle drei Geometrien.

| Kontur | Heller/dunkler Radius bei normalem Schriftgrad |
| --- | --- |
| Klassische Kontur | 1,05 / 0,70 logische Pixel, wie im integrierten HZ-Wahl-A |
| Rundum (fein) | 1,00 / 0,75 logische Pixel |
| Rundum (kräftig) | 1,25 / 1,00 logische Pixel |

Beide Rundumvarianten verwenden den nativen, zentrierten Godot-Konturstrich am
selben geformten Token und derselben Grundlinie wie die Originalfüllung.
Seine Viertelpixelstufen ergeben die Rundung der nominellen Radien. Bei kleinen
Graden wird die dunkle Stärke begrenzt; der helle Radius bleibt bei beiden
Rundumvarianten ein Viertelpixel größer. Wo der native Innenbogen den
lichteren Kern eines kleinen Zifferninnenraums zu stark einengt, wird auf
Basis der Innenkontur der tatsächlichen Schrift der helle Mittelpunkt
vor der Originalfüllung gezeichnet. Der Kontrast bleibt vom Palettenplatz
unabhängig. Vordergrundfarbe, Statusalpha und X-Geometrie folgen weiterhin HS.

## Zusammenhängende Geometrie

Kurze Folgen und das Leerlinienzeichen `–` stehen rasterseitig rechts bzw.
unten. Überlauf zeigt einen maximal sinnvollen zusammenhängenden Ausschnitt
vollständiger Tokens in Originalreihenfolge unter den monotonen Drag-/Snapregeln
von HN. `…` belegt einen festen Randplatz ausschließlich auf einer tatsächlich
verborgenen Seite. Keine zusätzlichen sichtbaren Hinweisgitterlinien.

`ui/clue_typography.gd` misst native TextServer-Glyphenoffsets, Rastergrenzen und
Vorschübe der tatsächlich vorkommenden Zahlen. Die Basislinie zentriert die
gemeinsamen vertikalen Grenzen von 0–9 und beiden Plex-Markern. Zahlen bleiben
proportional, vollständig und ungeteilt.

Für jede reale Zelle wählt `full_view_board.gd` den größten passenden ganzen
Schriftgrad. Die Suchschranke wächst mit der Zelle (4× Zelle, oberhalb der nativen
Glyphengrößen der auswählbaren Schriften); es gibt keine feste Fontobergrenze.
Die gemeinsamen Hüllen schließen beide X-Züge mit größter Stärke, Variation,
C1 einschließlich heller Unterlegung und AA ein. Die Zugmittellinien beginnen innerhalb der nativen Ziffernform. Bei schmalen
farbigen Ziffern bleibt genügend Abstand der Diagonalen, und die Hülle nimmt
ihre volle Stift-, Schutz- und AA-Ausdehnung auf. Polyline-AA reserviert
mindestens 1 Pixel, Glyphen-AA mindestens 0,5 Pixel. Gezeichnete und unabhängig geprüfte Hülle
verwenden dieselben wirksamen Schutzmaße. Das nutzt den kompakten Zahlenraum
ohne unnötige Kreuzreserven.
Zusätzlich bleiben 2× UI-Skalierung Pixel
Abstand. Zeilenhöhe und Spaltenbreite müssen in die reale Zelle passen;
mehrstellige Spaltenhinweise können den gemeinsamen Schriftgrad begrenzen.

Alle Zeilen teilen einen ganzzahligen horizontalen Slotabstand aus der größten
symmetrischen Zahlen-/Markerhülle plus Abstand; alle Spalten analog einen
vertikalen Abstand. Farbe, Status und Folgelänge ändern diese Maße nicht.
Kleine Zellen erhalten kompakte Slots, größere Zellen größere Schrift und Slots.
UI 125 % vergrößert den Abstand, vervielfacht jedoch nicht das reale Zellmaß.

Ein begrenzter Fit-Suchlauf durch absteigende gemessene Schriftgradintervalle
prüft Kandidatenzelle, Schriftgrad, Slots und Mindestreserven gemeinsam. Er setzt
keine monotone Änderung von Hinting oder Reserveanzahl voraus; das erste
passende Intervall liefert das größte Zellmaß auf Hundertstelpixel. Das Budget ist Rasterdimension
× Zelle + Reserve × Slot + 14 Pixel pro Achse. G beweist an allen Glyph-/Marker-/
Clip-Übergängen mindestens min(5,n) vollständige zusammenhängende Hinweise im
kontinuierlichen Drag. V reserviert alle Hinweise. Erst nach Fit bietet freie
Breite beziehungsweise Höhe weitere ganze Zeilen- beziehungsweise Spaltenslots,
je Achse maximal sicher passend und durch den tatsächlichen Bedarf begrenzt, ohne
Raster-, Schrift- oder Slotverkleinerung (HF / #149). Die anschließende
gemeinsame Translation balanciert die tatsächliche Hülle ohne Leerplätze.

Drag, Marker, Snap, Tooltipzuordnung und semantische Anker verwenden dieselben
aktuellen Slotmaße. Bestätigte semantische Anker, Zoomwunsch und Speicherung folgen P1;
Hinweisdrag/Drop und Außenanschlag folgen CLUE_INTERACTION.
Größen-/UI-/Modus-/Definitionswechsel messen neu.
Typografie-, Reserve- und Glyphcaches sind transient und begrenzt; ihre Schlüssel
enthalten die aktive Schriftressource, relevante Tokens, Achse, Schriftgrad, Slotmaße, UI-Skalierung und
geometriewirksame Schutzparameter. Ein Parameterwechsel darf keine alte Hülle
weiterverwenden; Farbe und Status bleiben ohne Einfluss auf die reservierten Maße.
Beim Schriftwechsel werden Innenraum-, Baseline-, Overlay- und Fitmaße der
gewählten Ressource verwendet. Beim Konturwechsel messen Fit und Overlay die
native Hülle der gewählten Variante einschließlich AA und unveränderter X-Reserve.
Pro Schrift und Variante reserviert sie das Maximum über beide C1-Zweige.
Zoomwunsch, bestätigte semantische Hinweisanker, History, Farbwahl und
Rätselfortschritt bleiben beim Wechsel erhalten.

## Einstellungsvorschau (#1432)

Zwei Zeilen zeigen je eine dunkle einstellige und eine sehr helle zweistellige
Zahl in den drei Zuständen offen, erfüllt und abgeschlossen. Zahl und Farbe
bleiben je Dreiergruppe gleich. Gezeichnet wird ausschließlich über den
gemeinsamen Zeichenpfad mit gewählter Schrift, C1-Kontur, Abschwächung und X.
Die Beispiele sind unabhängig vom Schalter für erfüllte Hinweise und enthalten
keine Rätseldaten.

Die erste Zeile behält Grad 12 × UI. Die zweite übernimmt beim Einstieg aus
einem gültigen Rätsel den Schriftgrad seiner aktuellen Zellgröße, wenn die
vollständige Reihe in die Breite und in den Platz der Beispielgröße 22 × UI
samt ihrem unteren Abstand von 5 × UI passt. Sonst und beim Einstieg aus dem
Katalog gilt die Beispielgröße. Ihr Platz bleibt immer reserviert, damit kein
Schriftgrad die folgenden Einstellungen verschiebt.

Schrift, Kontur und UI-Skalierung wirken sofort. Gemessen wird nur bei einer
solchen Änderung, beim Öffnen und bei neuer Breite. Das verdeckte Brett wird
dafür nicht neu eingepasst. Ändert eine andere UI-Skalierung bei der Rückkehr
auch die Zellgröße, zeigt erst das nächste Öffnen den neuen Grad.

## HF · vollständiges Hinweis-Overlay (#149)

Die nichtmodale Ergänzung zeigt ausschließlich bei echtem Überlauf die ganze Folge.
Die Überschriftrolle von „Vollständiger Hinweis“ steht in [HZ-D01](HAND_DRAWN_UI.md).
Glyphenmaße, Umbruch und sichere Box bleiben
getrennt von den Zahlentoken gemessen;
Zahlen der aktiven Hinweisschrift behalten ihre vom Rasterzoom unabhängige Overlaylesegröße.
Dieselbe baselinebezogene Zahlen-/X-Hülle einschließlich C1/AA bestimmt Innenränder,
Zeilenhöhen, Tokenumbruch und den sichtbaren Abstand zur kleineren Überschrift.
Die inhaltsabhängige Box bleibt im geschützten Board-/Papierbereich. Das ruhige
Papier ist ein Ausschnitt des vorhandenen A-Arbeitsassets; der unveränderte
SL-65-Vorschaurahmen wird mit festen Ecken und gekachelten Kanten wiederverwendet.
Die gebundene HF-Ausarbeitung verwendet den 128×128-px-Papierausschnitt ab
`(700,400)`, Rahmenzeichnung mit dem Faktor `0,5×UI` und `28×UI` Textinset.
Diese Wiederverwendung ändert weder die Originalassets noch ihre Herkunft.
Die sichere Innenfläche des Rahmens bleibt frei. Quellenzuordnung, Eingabebesitz,
Boxklicks und Lebenszyklus bei Geometrie-/Blattwechseln stehen in
[CLUE_INTERACTION](CLUE_INTERACTION.md). Vollständige Folgen öffnen keine Box.

## WEB-1: temporäre Glyphenatlanten

Der Webexport behält bei der vollständigen Schriftgradsuche höchstens acht
zuletzt gemessene Rastergrößen je Font-RID einschließlich der zugehörigen
Rundumkonturatlanten. Weitere Größenatlanten werden über TextServer freigegeben
und bei Bedarf identisch neu erzeugt. Glyphenpositionen und Innenraummaße
haben eigene begrenzte numerische Caches. Die numerischen
Messwerte, Schriftwahl, Suchmenge und Fitgrenze bleiben unverändert; es gibt
keine neue Schriftgradkappung. Dies verhindert Heaperschöpfung bei kleinen
Rastern im begrenzten WebAssembly-Speicher. Der native Pfad bleibt unverändert.

Eine Vorablehnung anhand der früheren Querstrich-Vorschubbreite ist unzulässig:
Das X folgt der tatsächlichen Glyphenhülle; jene Breite ist keine sichere Untergrenze. Web und nativ messen jeden Kandidaten vollständig
mit derselben Hülle, ohne neue Monotonieannahme oder Schriftgradkappung.


## Aktueller Prüfweg und Abnahme

Schriftwahl, tatsächliche Glyphen-/Konturhülle und maximaler Fit werden gemeinsam
geprüft; ein Fontdateihash allein belegt keine lesbare Darstellung. Aktuelle
Auswahl und verbleibende Stichprobe stehen im [Paketvertrag](../ci/CI_WORKFLOW_V2.md)
und [nativen Modulvertrag](../ci/CI_C_NATIVE_GROUPS.md). Frühere HC-Einführungs-
matrizen, Vorher-/Nachherbilder und Windowsbelege bleiben historische Nachweise.
Der Kontrastnachweis verbindet unabhängige Farbrechnung mit tatsächlichen
Layer-/Rasterproben im gemeinsamen Zeichenpfad. Eine leere Stichprobe oder nur
passende Farbkonstanten belegen keinen wirksamen Schutz. Kleine gültige
Darstellungen müssen die Ziffernform, Farbzugehörigkeit und Innenräume erhalten.
Technische Bilder ersetzen keine persönliche Sichtabnahme. Die einmaligen
HK-A-Sicht- und Bedienproben sowie deren befristete Originalzustellung stehen
in [#925](https://github.com/venomenon328/picross/issues/925).

## Herkunft und Nachweise

Freigegebener HK-A-Sollzustand und späterer Liefer-/Abnahmestand:
[#925](https://github.com/venomenon328/picross/issues/925).
Frühere Fachentscheidungen und tatsächliche Review-/Abnahmeergebnisse: [#92](https://github.com/venomenon328/picross/issues/92), [#149](https://github.com/venomenon328/picross/issues/149) und [#186 / PR #187](https://github.com/venomenon328/picross/pull/187).
Der [historische Dokumentstand](https://github.com/venomenon328/picross/blob/6fe91a08a4d073547df43c6aebbe8ead4c45ae0f/docs/CLUE_TYPOGRAPHY.md)
erhält frühere Lieferchronologie und ersetzte Regeln. Er ist keine zusätzliche
Normquelle oder dauerhafte Prüfpflicht. Aktuelle Prüfungen folgen dem
[Paketvertrag](../ci/CI_WORKFLOW_V2.md) und dem jeweils betroffenen Modul.
