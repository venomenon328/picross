# Buchdarstellung · Navigation, Materialien und Capture

## Geltung und Zuständigkeit

[VIS-A / #728](https://github.com/venomenon328/picross/issues/728) ergänzt den
freigegebenen Sollvertrag für gelöste Öffnungsziele, persistente Hintergründe
und vollständige Seitenschatten. Lieferstand und unabhängige Sichtung werden im Paket geführt.

Dieses Dokument besitzt den regulären Buchroot, Material-/Papiergeometrie,
Navigation, Übergänge, Eingabebarrieren und Informationsbesuche. Es enthält
außerdem die Struktur und Typografie der Spielerhilfe. Regeln im aktuellen
Git-Stand sind der Fachvertrag; technische Lieferung, Review und persönliche
Abnahme stehen getrennt am jeweiligen Head im Issue/PR.

| Detail | Maßgebliche Quelle |
| --- | --- |
| Spiel, Save/Recovery und Abschluss | [P1](PROTOTYPE_P1.md) |
| Karten, Seitenmitgliedschaft, Filter und Fortsetzen-Panel | [Katalogdarstellung](CATALOG_PRESENTATION.md) |
| Sortierung und Sortierpräferenz | [Katalogsortierung](CATALOG_SORTING.md) |
| Schrift, kleine Controls und exakte Symbolhilfen | [HZ](HAND_DRAWN_UI.md) |
| Sidebar und Arbeitsflächenverteilung | [Sidebar](SIDEBAR.md), [Zeichensprache](UI_DRAWING_STYLE.md) |
| Native Anzeigeoptionen und Einstellungscontrols | [DISPLAY_SETTINGS](DISPLAY_SETTINGS.md) |
| Bildhaupttitel | [VIEW_TITLE_ART](VIEW_TITLE_ART.md) |
| Rätselgebundene Hintergründe und Besuchspublikation | [PUZZLE_BACKGROUNDS](../production/PUZZLE_BACKGROUNDS.md) |
| Browserpersistenz | [WEB_HOSTING](../operations/WEB_HOSTING.md) |

## Einstieg und gemeinsame Quellen

`game/main.tscn` startet ohne Zusatzargument den regulären 3D-Buchroot
`game/book/main.gd`. Windows und Web verwenden dieselbe Szene. `book/content.gd`
ergänzt die Darstellung von `ui/main.gd`; Registry, Definitionen, Session,
SaveStore, Sortierpräferenz, Recovery und Webstorage bleiben gemeinsam.
`game/data/registry.json` ist die v9-Projektion der führenden Rätselrecords
und der gemeinsamen Kategorien nach [RI-ONE](../production/PUZZLE_INTEGRATION_SINGLE_PATH.md).
Der Spieler enthält keine festen Studienrätsel.

**Katalogaufbau (KATALOG-AUFBAU / #1432):** Jede Szene erzeugt über
`create_catalog()` genau eine Katalogvariante, `ui/main.gd` den einseitigen
Basiskatalog und `book/content.gd` die Doppelseite. `_create_controls()` legt
gemeinsame Controls und Signale einmal an, `_place_controls()` ordnet sie direkt
in die Container der Variante ein. Beide sprechen Controls nur über benannte
Referenzen an, nie über die Kindposition. Trefferzahl, Meldungsbereich und
Kopfnavigation gehören zur Buchseite. `place_header()` fügt sie dort einmal ein.

`game/book/` enthält Buchkörper, Seiten, Informationsnavigation und die
Materialbilder Papier/Leder/Tisch samt Import-/Herkunftsdaten. Die Belege liegen
auch unter `licenses/Book-{paper,leather,table}.json` im Export. Das A-Original
bleibt bytegleich als Referenz und geerbte Ressourcenabhängigkeit nach
[Z2](Z2_SELECTION.md). Fonts, Hinweis-/Zellgrafik und Sidebarrahmen behalten
ihre eigenen Quellen-/Rechtebindungen.

Der tatsächliche PCK-Entrypoint und benötigte gemeinsame Ressourcen werden
geprüft. Studieninputs, Prüfprogramme und technische Berichte gehören nicht in
reguläre Pakete. `--p1-smoke` bestätigt Ressourcen, Fenster und Katalog; es
spielt keine echten Katalogrätsel nach.

## Material, Wölbung und sichere Papierflächen

| Material | Original und Importbindung | Aktive Darstellung |
| --- | --- | --- |
| Leder | [leather.json](../../game/book/leather.json) und zugehörige Original-PNG | Homogenes Material ohne eingebrannte Buchsilhouette, Fremdfläche oder fertige Schlagschatten; verlustlos, Mipmaps und wiederholbare Weltkoordinaten. |
| Umgebung | [table.json](../../game/book/table.json) und zugehörige Original-PNG | Holz mit Leinen am linken Außenrand; feste 48×32-Weltfläche ohne Kachelung oder Seitenverhältnisverzerrung. Kamera bewegt Buch/Umgebung gemeinsam; Kontaktschatten entstehen aus Deckelgeometrie. Verlustloser sRGB-Import, Mipmaps, lineare Mipmapfilterung, Repeat aus. |
| Papier | [paper.json](../../game/book/paper.json) und zugehörige Original-PNG | Verlustlos, Mipmaps, lineare Filterung, kein Repeat; Mischung mit 55 % hellem Elfenbein. Katalogseite, Seitenhälfte und Arbeits-ID bestimmen stabile Ausschnitte; Vorder-/Rückseite haben eigene Zuordnungen. Keine Spiegelung oder Zufallsvariation je Frame. |

Die Buchfalz besitzt zwei stetig anschließende reale Schultern. Innenkanten
liegen je 0,004 Welteinheiten neben der Mitte; bei Abstand 0,28 erreichen die
Schultern Höhe 0,22. Das mittige Tal liegt auf ebener Papierhöhe, ab Abstand
0,75 ist die Fläche eben. 16 von 64 Querspannen bilden diesen Bereich ab.
UVs bleiben an tatsächliche Papierkoordinaten gebunden; Lichtnormalen folgen
Deformation, Drehung und Curl. Bewegte Inhalte folgen Blattvertices, nicht
einem nachträglich über die ganze UI gelegten Verzerrungseffekt.

Ein zusammenhängender Lederdeckel enthält Rücken, Gelenkvertiefungen und
Deckelflächen. Oberseite aus passenden Streifen; Seitenblock-Unterkante mit
positivem Gelenkabstand, innere Lagen an freien Enden enger zusammengeführt.
Kein zusätzlich aufgelegtes Band oder dekorative durchstoßende Kopf-/Fußmeshes.
Der Rücken verbindet die Deckel auch unten. Beleuchtung, Abrieb und Kontakt-
schatten folgen der Geometrie. Sechs gefilterte sichtbare Lagen und breite,
flache Unregelmäßigkeiten vermeiden unaufgelöste Linien/Subpixelwellen.
Blattkrümmung bleibt am inneren Tal gebunden und landet über dem ruhenden Block.

Kopf, Kartenclip und Fußbereiche werden ausschließlich aus der projizierten
Papierfläche abgeleitet; ein geerbter Materialversatz wird nicht nochmals
addiert. Tatsächliche Glyphen-/Konturhüllen samt Antialiasing liegen mindestens
acht physische Pixel innerhalb des flachen Papierbereichs. Raster-/Hinweisfläche
bleibt eben. Dieser Sicherheitsrand verkleinert keine funktionalen Budgets.

## Navigation und Darstellung

### NAV-A · Kopf und Katalogfuß

Use the [catalogue](../../game/ui/catalog_text.gd) open actions throughout the book.
[Settings](../../game/ui/settings_text.gd) supplies whole current-view and return
messages. Update tooltips and accessible names together at creation, language
change and layout. The return destination follows the visit origin, including
the puzzle after completion. Preserve section, focus and both scroll positions
within the new bounds. On return from help, focus the fixed settings icon
if focusing the scale selector would scroll the reader back up. Illustrated titles and their fallback labels stay separate.
The German wording below remains binding.

Auf der sicheren sichtbaren Papierseite steht eine ortsfeste Kopfgruppe:

| Ansicht | Gruppe und Lage |
| --- | --- |
| Katalog | Zahnrad, Hilfe, Beenden-X am oberen rechten Rand der rechten Seite. |
| Rätsel und stabiler Abschluss | Katalog-Rückpfeil, Zahnrad, Hilfe im rechten Arbeitskopf. |
| Hilfe | Rückpfeil, Zahnrad, Hilfe am oberen rechten Rand der rechten Seite. |
| Einstellungen | Rückpfeil, Zahnrad, Hilfe am oberen rechten Rand der linken Seite. |

Die offene Informationsansicht trägt als einzige Aktion einen Doppelrahmen.
Erneute Wahl erhält Abschnitt, Lesestelle und Bewegung. Rückweg und zugänglicher Name beziehen sich
auf den tatsächlichen Besuchsursprung. Exakte Symboltooltips stehen in HZ/NAV-A.
Hilfe, Einstellungen und Beenden bleiben auch ohne Session erreichbar.

Der Katalogfuß enthält links nur den Rückpfeil, daneben „Seite n von m“, rechts
nur den Vorwärtspfeil. Pfeile blättern vollständige Doppelseiten; unmögliche
Richtungen sind inaktiv sichtbar, bei einer Seite beide. Die gemeinsame
Control-/Trefferfamilie folgt HZ. Die Symbolgruppe und der Kontostatus beginnen auf derselben Höhe. Unmittelbar
unter dem Status steht die Treffer-/Gelöstzeile. Beide verwenden Pangolin Regular
mit gerundeten 18 × UI-Skalierung (18 bzw. 23 px). Seitlicher Textbedarf wird gemessen
und bei Bedarf umbrochen. Fehlerclip, Fortsetzen-Panel, Sortierung/Filter,
Titel und Controls bleiben kollisionsfrei.

### Seiten und Bewegungen

Katalogmitgliedschaft, unabhängige Scrollflächen, responsive Spalten und
Karteninhalt folgen CATALOG_PRESENTATION; Filter-/Sortierreihenfolge folgt
CATALOG_SORTING. Nur echte Seitenwechsel animieren. Unveränderte Ziele oder
Randbefehle bewegen nichts.

Bind the duration to the accepted route before the first capture await. The
[local choice](DISPLAY_SETTINGS.md#book-transitions) applies to the next
accepted request, including resume and a queued page when it actually starts.
Advance the same curves by elapsed motion time divided by the bound duration.
Preparation, capture, input release and the independent completion reveal keep
their own timing.

| Route | Normal | Short | Gebundene Darstellung |
| --- | ---: | ---: | --- |
| Katalogseite wechseln | 0,85 s | 0,40 s | Vorwärts rechts→links, rückwärts umgekehrt. Ziel beginnt mit beiden Offsets null; Abbruch erhält beide Quellwerte. |
| Neues, begonnenes oder gelöstes Rätsel öffnen | 3,0 s | 1,20 s | Drei getrennte Blätter nach links; Kamera fährt im zweiten Teil nah auf die rechte Rätselseite. Zusätzliche Blätter bleiben neutral. Ungelöste Ziele zeigen die Arbeit, gelöste den stabilen Abschluss in Bildansicht. |
| Arbeit/stabiler Abschluss → Katalog | 1,8 s | 0,75 s | Herauszoomen mit drei Blättern links→rechts; Quellsnapshot enthält aktuelle Bearbeitung. |
| Katalog/Arbeit → Information oder zurück | 0,85 s | 0,85 s | Ein Blatt; nah links für Einstellungen, nah rechts für Hilfe, weit mittig für Katalog. |
| Einstellungen ↔ Hilfe | 0,65 s | 0,65 s | Reiner Kamerapan zwischen den beiden nahen Seiten. |

Smoothstep verbindet gebundene Endlagen ohne Overshoot. Schrift wird nie
gespiegelt. Die Arbeitskamera zeigt obere Buchkante, Deckel und Seitenblock;
untere Kante bleibt außerhalb des Arbeitsausschnitts, der Katalog zeigt das
ganze Buch. Raster-, Hinweis-, Schrift-, Sidebar- und Trefferbudgets bleiben.
Kleine Rätsel werden nicht künstlich vergrößert.

Gelöste Blätter verwenden beim Öffnen aus dem Katalog dieselbe Buchanimation
und dieselben Vorbereitungs-, Capture-, Eingabe- und Abbruchregeln wie neue
oder begonnene Blätter. Ihr Ziel ist der stabile Abschluss nach P1 §5.4;
die eigenständige 2,15-s-Abschlusspräsentation wird nicht erneut abgespielt.
Bestätigter Reset dort öffnet dasselbe leere Blatt ohne Buchanimation. Die
aktive Abschlusspräsentation nimmt noch keinen Rückkehrbefehl an.
`show_album()` bleibt für Start, Reset, Information und interne Stabilisierung
unmittelbar. Idle-Escape führt nicht zum Katalog.

### Sprung zur betroffenen Karte (KATALOG-DIAGNOSE / #1432)

Sprung und Rückkehr nach [KE-D05](CATALOG_PRESENTATION.md#ke-d05--fehler-bedienung-und-tooltips)
zeigen die Zielseite ohne Blätteranimation und ohne Capture. Sie richten den Ausschnitt
erst aus, wenn Container und wiederhergestellte Scrollstände derselben Kartengeneration
feststehen. Blättern, ein geöffnetes Blatt, Hilfe, Einstellungen, Sprachwechsel und
Größenänderung beenden den Besuch nicht. Auf beiden Rückwegen steht die ergänzte Karte
schon vor dem Zielcapture. Der gemerkte Ausgangspunkt bleibt von beiden
Rückkehrkontexten getrennt und folgt bei Sortierung nach Kategorie wie sie einem
Sprachwechsel.

### Informationsbesuch

Vor dem ersten Await wird genau ein Ursprung gebunden: Katalog oder tatsächlich
geöffnete Arbeit/stabiler Abschluss samt ID. Ein Sessionobjekt im Katalog zählt
nicht als Arbeitsansicht. Der Informationsursprung bleibt getrennt vom
Arbeit→Katalog-Rückkehrkontext. Filter, Sortierpaar, Seite, Auswahl und beide
Katalogoffsets bleiben erhalten.

Rückkehr lädt keinen alten Arbeits-/Optionssnapshot. Zellen, History/Redo,
Werkzeug/Farbe, Zoomwunsch und Hinweisanker bleiben; bewusst geänderte Optionen
gelten weiter. Jede Informationsseite behält im Besuch ihren eigenen Scrollstand
und begrenzt ihn bei Reflow. Ein neuer Besuch beginnt oben. Die ungewählte
Informationsseite ist im Ruhezustand unsichtbar und unfokussierbar.

Vor Eintritt aus Arbeit und vor Rückkehr dorthin gilt der Pflichtflush.
Katalogbesuche erzeugen keine zusätzliche Rätselsavepflicht. Informationen
verwenden dieselben regulären Controls und Optionssignale in eigenen Scroll-/
Clipflächen. Bildhaupttitel und Kopfgruppe liegen außerhalb der Scrollflächen.
Kein persistentes Informationsgedächtnis und kein Verlaufstexturcache.

## K-B: direkte Fortsetzung

Das Fortsetzen-Panel verwendet dieselbe kanonische ID-Route wie eine Karte.
Beim Klick wird das Ziel neu aufgelöst; fallibler Flush, PREPARING-/Capture-/
Releasebarriere und Generationen bleiben verbindlich. Kategorie, Filter, Seite
und beide Scrollstände bleiben im Rückkehrkontext. Es wird nicht zur eventuell
ausgefilterten Zielkarte gescrollt. Ein gültiger rekonstruierter begonnener
Stand kann angeboten werden, behält aber seine Repair-/Recoverygrenzen.
Panelgeometrie und Sichtbarkeit stehen in CATALOG_PRESENTATION; Merkerformat
und Schreibanlass in P1.

Die eigene Fortschrittsminiatur muss schon vor dem gesperrten Katalog-Zielcapture
synchron zum bestätigten Stand gebunden sein. Der offene Katalog aktualisiert sie
auch nach Zelländerungen ohne Hover. Diese Captureanforderung verändert keine
Karten-/Kopfgeometrie.

## Hintergrundbilder und passive Dekoration

Aktive Bildprofile, Hintergrundzustände, Quellenbindung, Besuchstoken,
Publikationspunkt und begrenzte Bildreferenzen folgen ausschließlich
PUZZLE_BACKGROUNDS. Die Darstellung ist Teil der tatsächlichen Seiten-/
Capturehierarchie; Layout, Trefferflächen und Übergangsdauer bleiben unverändert.
Der Hintergrund gehört auch während der Abschlusspräsentation und im stabilen
Bild-/Rasterabschluss zu dieser Seite. Seine Besuchsbindung und begrenzte
Bereitschaft vor dem ersten Zielcapture folgen PUZZLE_BACKGROUNDS §13;
die Sichtbarkeit eines Arbeits-Controls darf ihn nicht aus dem Capture entfernen.
Legacy-/Hilfepilot und deren Platzierungsgrenzen stehen in UI_DRAWING_STYLE/ZS-D04.
Die Ebene ignoriert Pointer, Fokus und Scrollen.

## Capture, Eingabebesitz und Unterbrechungen

Ruhende Ansichten verwenden echte Controls. Während Vorbereitung/Bewegung liegt
dieselbe UI in einem transparenten SubViewport mit tatsächlicher Fensterauflösung.
Quelle wird einmal aufgenommen, Zielpräsentation verwendet denselben angenommenen
Zustand. Beim Katalogblättern trägt die Rückseite die andere Zielhälfte; beim
Rätselöffnen bleibt sie neutral. Premultiplizierte Alpha-Komposition erhält
Text-/Rasterkanten. Auf keiner Fläche werden unverdiente Namen/Reveals sichtbar.

Der dynamische Schlagschatten umblätternder Seiten wirkt auf die vollständig
zusammengesetzte empfangende Seite: Papiertextur, Hintergrundzeichnung,
Abschlussbild, Raster, Schrift und übrige aufgenommene Seitenelemente.
Er bleibt auf dieselbe Papierfläche ausgerichtet und berücksichtigt auch
teiltransparente Bild- und Glyphenränder. Opake Bildbereiche sparen den Schatten
nicht aus. Bereits vormultiplizierte Inhaltsfarben werden nicht nochmals mit
ihrem Alpha multipliziert. Ohne dynamischen Schlagschatten bleibt die bisherige
neutrale Farbwiedergabe einschließlich der Textur-/Direktübergabegrenzen erhalten;
keine pauschale Abdunklung der Bild- oder Schriftfarben außerhalb des Schattens.

Maximal drei bewegte Blätter, ein wiederverwendeter Capture-Viewport und drei
Informationssnapshots (Quelle plus höchstens zwei Zielseiten) sind gleichzeitig
aktiv. Beide Informationsseiten werden getrennt in ihrem Nahmaßstab aufgenommen;
beim Pan sind beide mit eigenem Inhalt sichtbar. Ende/Abbruch gibt alle transienten
Texturen und Capture frei. Die neun Textur-/Direktübergaben behalten höchstens
vier Kanalstufen Abweichung und mittlere Abweichung ≤0,1; Einpixel-/Alpha-
Gegenproben gehören zum betroffenen Nachweis.

Quelle, Ziel, IDs, Sessionbindung und Generation werden vor dem ersten Await
fixiert. Vorbereitung, Bewegungszeit und Frameabstände sind getrennte Größen.
Gesten, Popups und Tooltips werden vor Beginn geschlossen. Nur beim regulären
Katalogblättern gilt die unten beschriebene Ausnahme für Seitenpfeile. Sonstige
Eingaben werden während des Übergangs verworfen. Gehaltene Tasten müssen
losgelassen werden, danach ist ein frisches Down nötig. Radereignisse sind
keine gehaltenen Tasten. Fokuswiederkehr gleicht außerhalb erfolgte Releases
mit der tatsächlichen Tastenmaske ab.

Beim Katalogblättern wird der feststehende Zielpfeil bedienbar, sobald die
projizierte Blattkante seine gesamte Trefferfläche freigibt. Die andere Hälfte
zeigt bis zur Direktübergabe die Quelle bzw. die bewegte Rückseite. Ein frisches
Down zeigt Druck, ein Up im selben gültigen Pfeil bindet genau eine Folgeseite.
Beide Zielpfeile sperren bei belegtem Platz. Die Folgebewegung beginnt erst
nach Stabilisierung und Loslassen aller gehaltenen Maustasten. Ein vor dem
Bewegungsende begonnener Druck bleibt bis zum Up im Besitz des Buchroots.

Der normale Übergang übernimmt die im Capture vorbereiteten Zielkarten samt
beiden Scrollcontainern. Aktive Pfeile und Karten erhalten ihren Hover aus der
aktuellen Pointerposition. Eine Unterbrechung verwirft Press und Vormerkung
auch nach der Direktübergabe. Die bereits erreichte Seite bleibt dann stehen.
Geänderter Bestand und Verlassen entwerten die Bindung.

| Unterbrechung | Stabile Wirkung |
| --- | --- |
| Resize, UI-Wechsel, Fokusverlust | Gebundenes Ziel stabilisieren und neu vermessen. |
| Escape/Abbruch beim Blättern oder Rätselöffnen | Erhaltenen Quellkatalog samt beiden Offsets zeigen. |
| Escape/Abbruch bei Arbeit→Katalog | Gebundenen Zielkatalog samt vollständigem Kontext zeigen. |
| Escape beim Informationseintritt | Ursprüngliche Quelle zeigen. |
| Escape beim Informationspan | Vorherige Informationsseite mit demselben Besuchsursprung zeigen. |
| Escape bei Informationsrückkehr | Ursprüngliches Ziel sofort zeigen. |
| Normales Ende | Gebundenes Ziel; Releasebarriere bleibt bis zum Loslassen bestehen. |
| Beenden | Generation entwerten und Ressourcen lösen, anschließend Pflichtflush/Schließvertrag ausführen. |

**Attempt time.** A pending or running motion pauses a bound attempt clock with
`TRANSITION`. The worksheet becomes playable only after the motion has settled on
it and its release barrier has ended. Catalog, information sections, focus and
quit map as in [P1 attempt time events](PROTOTYPE_P1.md#attempt-time-events).
Each motion boundary updates the clock immediately.

**Attempt time saving.** For an isolated v6 profile the page owns one writer and
polls it on every frame, also without input. Catalog, information, sheet,
profile, card reset and both quit paths first stop the clock, end gestures and
flush. They start their motion only after a confirmed or untouched state; a
pending or failed save refuses the motion without waiting, and the clock counts
again once the sheet is usable. A refusal for the publication the boundary
made itself keeps the stop until the next sheet input; see the P1 navigation
order. A motion's presentation never writes. Order,
retry and loss window: [P1 book save coordination](PROTOTYPE_P1.md#book-save-coordination).

Erzwungene Zielstabilisierung wartet nicht auf einen noch ungeladenen Hintergrund.
Bereits publizierte Hintergründe bleiben erhalten; für noch nicht publizierte
Besuche gilt die Bereitschafts-/Auslassentscheidung bei Stabilisierung aus
PUZZLE_BACKGROUNDS §13.3. Keine neue Wartefrist und kein späteres Nachspringen.

Jede Stabilisierung entwertet alte Awaits. Fokusmeldungen während Reparenting
werden außerhalb des reentranten Baumumbaus generationsgebunden behandelt;
Gesten werden unmittelbar storniert. Alte Fortsetzungen dürfen weder neue
Navigation noch verlorene Eingaben erzeugen.

Das Board wertet die Loslassposition genau einmal aus und lässt das Up danach
durch die normale GUI-Zustellung laufen, damit der ursprüngliche Mausempfänger
freigegeben wird. Das gilt auch für Hinweise und Gegentastenbarriere. Außen-Up
aktiviert keinen anderen Button. Die Übergangssperre konsumiert nur eigene
Ereignisse; kein globaler Input-Reset oder hängender Down-Merker.

Leere bzw. nur aus Whitespace bestehende Tooltips erzeugen kein Panel. Geöffnete
benutzerdefinierte Tooltips werden per `queue_free()` verzögert abgebaut; kein
synchrones `hide()` am Godot-eigenen Popup während der Ereigniszustellung.
Dies gilt auch für passive `CatalogTip`-Beschriftungen. Sinnvolle verzögerte
Hilfen behalten ihre Darstellung nach dem HZ-Vertrag.

Die linke Einstellungsseite enthält [Spielerkonto](SAVE_SYNC.md) mit direkt
wählbaren, sitzungsabhängigen Aktionen. Formular- und Sitzungswechsel
aktualisieren diese Seite im aktuellen Besuch. Beim Wechsel des lokalen Profils
bindet der Rückweg den aktiven Katalog. Ein neu ausgegebener
Wiederherstellungscode bleibt bis zum Schließen auf der Seite und hält
währenddessen die Navigation gesperrt. Der Fokus kehrt danach auf eine sichtbare
Kontoaktion zurück.

## Bildhaupttitel · BTI-C / #533

Ressourcen, optische Zentrierung, Titelvorrang und Fallbacks stehen ausschließlich
in [VIEW_TITLE_ART](VIEW_TITLE_ART.md). Navigation folgt NAV-A oben; historische
untere Informationsbuttons werden nicht zusätzlich gezeichnet.
Beim Start und beim Sprachwechsel erhalten auch verdeckte Seiten ihren
aktuellen Schriftzug samt Hülle, Namen und Ersatzlabel vor der nächsten
Buchaufnahme. Der Wechsel erhält Controls, Lesestelle, Kapitel und Rückweg.
Der Blatttitel der Partie bleibt Text.

## Spielerhilfe · HIL-1 / #500

Der gemeinsame `help_panel` enthält vier direkt anwählbare Kapitel, kurze
Absätze und passive Lehrdiagramme aus `ui/help_panel.gd`, `help_text.gd`, `help_examples.gd`
und `help_example.gd`. Die rechte eigene Scroll-/Clipfläche, Papier-/Falzränder,
obere Rücknavigation und der Meldungsraum aus `information.gd` bleiben Grundlage.
Ein neuer Informationsbesuch setzt Hilfe auf Spielprinzip zurück. Die Kapitelwahl
zeigt dessen Anfang; ein Pan zu Einstellungen und zurück erhält Kapitel und
Scrollstand. Das ist transienter Besuchskontext, kein Saveformat oder neue Option.

**Localised help.** [HelpText](../../game/ui/help_text.gd) owns German copy and
the ordered teaching blocks. [Bundled resources](../tools/I18N_MODEL.md#bundled-text)
supply the English text. The language preference alone controls availability.
Refresh the existing tabs, accessible names, tooltips and labels in all chapters
on a language change. Recompute font advances, wrapping, tab and underline widths
and scroll limits even at the same viewport and scale. Preserve the active
chapter, its independently focused tab and the top visible block with the
relative offset within it, clamped to the available range. Leave focus on
settings until the return pan. Restore the reading position after container
layout and before capturing help. A new selection or visit cancels pending
restoration. The illustrated title, outer navigation and active puzzle hints
are separate from the four chapters.

**HIL-REG-A / #548:** Die vier Kapitelzugänge stehen außerhalb des Artikelclips
in einem festen, linksbündigen Register. Bei ausreichend gemessener Papierbreite
liegt es links vom Artikel; andernfalls bilden dieselben Controls eine kompakte,
bei Bedarf mehrzeilige Leiste darüber. Schriftmetrik, UI-Skala, vollständige
44/55-px-Trefferflächen, Diagramme und Scrollbarreserve bestimmen den Wechsel.
Der aktive Eintrag erhält eine stabile leicht unregelmäßige Unterstreichung;
Hover und Tastaturfokus auf einem anderen Kapitel erhalten denselben
Unterstrich mit geringerer Deckkraft statt Fläche, Umrandung oder seitlichen
Fokusstrichen. Nur der Artikel scrollt.
Die erste vorhandene Abschnittsüberschrift beginnt den Artikel. Pangolin-Absätze
verwenden 20/25 px bei UI100/125 und sind bei hinreichender Breite auf 75
mittlere Zeichenbreiten begrenzt (mit Wortumbruch Richtwert 60–75 Zeichen); Lehrbilder dürfen den weiteren Artikelraum nutzen.
Kapitelwechsel beginnt oben, Einstellungenpan und Reflow erhalten die Lesestelle
innerhalb des Besuchs. Register, Text und Diagramme bleiben in derselben
Capturehierarchie. Bildhaupttitel, äußere obere Navigation, Papier/Falz und
Status-/Retryraum haben Vorrang. Inhalte, Regeln und Besuchsursprung bleiben.
Alle verschachtelten Labels tragen `base_font` und werden rekursiv skaliert;
Überschriften erhalten ausdrücklich die in [HZ](HAND_DRAWN_UI.md)
zugeordnete Sonderrolle. Auch Kapitelbuttons
tragen transparente Papierdarstellung und skalierte HZ-Trefferflächen. Die
Diagramme besitzen keine Session, Eingabe- oder Effektsteuerung. Zellmasken
liegen auf einer eigenen Shader-Ebene, Zahlen und Raster außerhalb davon.
Die aktiven Zahlen-/X- und Rasterzeichenhelfer werden gemeinsam verwendet.
Captures nehmen die vollständige Controls-Hierarchie mit; kein eigenes Overlay
oder stehenbleibendes Lehrbild während eines Übergangs.

## Einstellungsseite · ANZ-A-N03 / #527

Anordnung, Gruppen, Felder und Erklärungen folgen DISPLAY_SETTINGS. Die
Schriftrollen stehen in HZ. Diese Seite ist Teil des Informationsbesuchs und
setzt keine Hinweisanker zurück; kein zusätzliches Beenden-Widget oder manueller
Hinweisreset. Rückweg, Scroll-/Fokuskontext und Flush-/Recoveryguard folgen oben.

„Spielerkonto“ liegt im vorhandenen Einstellungs-Scrollbereich. Kontoaktionen
und ihre Ergebnisse bleiben neben aktivem Profil und Synczustand sichtbar. Ein
Profilwechsel erneuert Store, Session und Rückziel. Die Einstellungen bleiben
geöffnet, der Rückpfeil führt zum Katalog des aktiven Profils. Eine erneute
Anmeldung im selben Profil erhält das bisherige Rückziel. Eine laufende
Kontoaktion lässt sich abwarten. Ein ausgegebener Wiederherstellungscode bleibt
bis zum bewussten Schließen erreichbar.

Refresh [account messages](SAVE_SYNC.md#account-messages) in place on language changes. Invalidate both the status and profile choice caches, retaining unchanged buttons and their bindings. Update accessible names, form labels, copy result, open confirmation, catalogue header, save retry and exit feedback. Preserve focus, selection, masked input, issued code visibility and modal locks. Loading or switching [bundled text](../tools/I18N_MODEL.md#bundled-text) must never submit a form or trigger a sync.

## Live play text

Use [PlayText](../../game/ui/play_text.gd) for the neutral worksheet heading,
tools, feedback and confirmations. Resolve visible and hidden pages at startup
and on language changes. Discard stale page captures. Refresh open dialogs
without confirming or retargeting them. After the slot and completion check, use the [current motif name](../tools/I18N_MODEL.md#offline-previews) for the completion caption and its accessible name. Refresh on both views, language changes behind settings, layout and reopening. Insert the same literal in confirmations only when earned for the dialog's own ID. Keep the worksheet and resume text neutral. Distinguish
a guest reset from a new account attempt that preserves the best result.
Adopting a backup replaces the damaged primary. Renewing a backup copies the
valid primary. Keep diagnostic detail internal and marker, slot and sync retries
separate. A language change alone leaves play, history and saves untouched.

## Speicher- und Fehlergrenzen

Vor einer Zielanimation werden gültige Ziel-ID und nötiger Flush geprüft.
Fehler erhalten Quelle, ausstehenden Zustand und erreichbaren Retry-/Recoveryweg.
Die Präsentation eines angenommenen Ziels aktiviert oder sichert es nicht erneut:
Capture, Endpose und Reparenting erzeugen keine Saveaktion.

Saveformate, Slot-Recovery und Revisionswechsel stehen in P1 bzw. den dort
zugeordneten Quellen. Ein ungültiger Slot sperrt nur sein Blatt. Gültiger
Leerbestand und Ladefehler sind unterscheidbar. Einstellungen/Hilfe/Beenden
benötigen keine Session.

Katalog-Beenden und native Fensterschließung invalidieren zuerst Übergänge und
nutzen danach den vorhandenen Flush. Fehler lassen die App offen. Die eigene
Web-Beendenaktion wartet auf bestätigten Save- und Präferenzsync; Fehler bleiben
mit Retry erreichbar. Browsergesteuerter Tab-/Prozessabbruch hat die Grenzen aus
WEB_HOSTING.

## Prüfzuordnung

Aktuelle Auswahl und bewusst nicht automatisch abgedeckte Lifecyclefälle stehen
im [nativen Modulvertrag](../ci/CI_C_NATIVE_GROUPS.md). `tools/book_lifecycle.py`
verwendet bei ausdrücklichem Diagnoseauftrag den regulären Produktroot und einen
synthetischen Katalog; historische Studien-/Vollmatrizen sind keine Dauerpflicht.
Logik der Hilfe-Beispielschlüsse, Komponentenlayout, echte Buchbedienung und
persönliche Sichtabnahme sind unterschiedliche Nachweise.

## Herkunft und Nachweise

Fachentscheidungen und tatsächliche Review-/Abnahmeergebnisse: [#493](https://github.com/venomenon328/picross/issues/493), [#496](https://github.com/venomenon328/picross/issues/496), [#498](https://github.com/venomenon328/picross/issues/498), [#500](https://github.com/venomenon328/picross/issues/500), [#548](https://github.com/venomenon328/picross/issues/548) und [#549](https://github.com/venomenon328/picross/issues/549).
Der [historische Dokumentstand](https://github.com/venomenon328/picross/blob/6fe91a08a4d073547df43c6aebbe8ead4c45ae0f/docs/BOOK_INTEGRATION.md)
erhält frühere Lieferchronologie und ersetzte Regeln. Er ist keine zusätzliche
Normquelle oder dauerhafte Prüfpflicht. Aktuelle Prüfungen folgen dem
[Paketvertrag](../ci/CI_WORKFLOW_V2.md) und dem jeweils betroffenen Modul.

## Hilfen im geöffneten Arbeitsblatt

Die vierte Reihe der rechten Toolbox zeigt Fehlerprüfung und Feldaufdeckung samt
Restvorrat. Eine abgeschlossene Prüfung kennzeichnet die momentanen Fehler. Die
nächste bestätigte Bearbeitung entfernt die Kennzeichnung.

**Sperre und Freigabe** ([HILFE-STATUS, #1432](https://github.com/venomenon328/picross/issues/1432#hilfe-status)):

- Anzeige und Klick nutzen je Hilfe dieselbe nebenwirkungsfreie Entscheidung. Der
  Grund steht in der zugänglichen Beschreibung, der Tooltip bleibt Funktionstext.
- Beide Hilfen verlangen den Slotzustand `fresh` oder `loaded`. Ein Wechsel, auch
  durch verzögertes Speichern, erscheint sofort am Button.
- Beide bleiben gesperrt, solange die lokale Bestätigung fehlt oder der
  v6-Zeitschreiber noch Arbeit hat. Danach werden sie ohne Eingabe wieder frei.
- Ein Klick, der erst sichern muss, wird nicht nachgeholt. Nur bei sofortiger
  Bestätigung wirkt er direkt. Vor dem Auftrag wird am dann gültigen Stand neu
  entschieden; ein Wechsel von Blatt, Versuch oder Profil beendet den Klick.
- Strich, Lineal, Verschieben und Farbaufnahme sperren beide Hilfen. Seitenwechsel,
  Dialog, offenes Menü und fehlenden Fokus prüft nur der Klick.
- Keiner dieser Fälle verbraucht eine Hilfe.

## Completion ratings

Approved target: [STERN-A / #1136](https://github.com/venomenon328/picross/issues/1136).
The completion view shows the current attempt and lasting best rating as
separate rows of [HZ-D05-S stars](HAND_DRAWN_UI.md#hz-d05-s--performance-stars).
Localize both role labels (German defaults “Dieser Versuch” and “Bestleistung”)
and their accessible ratings. Keep the current attempt's stars larger than the
best-rating row. Update both drawn view labels and the selected view description
in place without replaying the reveal or recording a new result.

Use the existing validated attempt/completion basis and best-performance values
from [P1](PROTOTYPE_P1.md); a worse attempt may show one earned star while the
best row still shows three. Without a valid completion rating basis, keep the
rating presentation hidden. Do not infer a rating from completion alone or
discard valid normalized values solely because a save is older.

Integrate both rows in the normal book capture hierarchy without covering the
motif title, Bild/Raster switch, reset or proportional image/raster area. Both
stable views, reopening a solved sheet, refresh, resize and UI100/UI125 preserve
the same rating and hierarchy. Drawing and view changes neither recompute
performance nor change session/save state or restart the reveal.
