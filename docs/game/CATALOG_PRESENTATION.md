# Katalogdarstellung · Karten, Filter und Fortsetzen

## Geltung und Zuständigkeit

Dieses Dokument besitzt sichtbare Kataloginhalte, Karten-/Seitenlayout,
Sitzungsfilter, Fortsetzen-Panel und lokale Revealglättung. Die Regeln im
aktuellen Git-Stand sind der Fachvertrag; technische Lieferungen, Review und
persönliche Abnahme werden am jeweiligen Head im Issue/PR nachgewiesen.

| Detail | Maßgebliche Quelle |
| --- | --- |
| Sortierung, Präferenz und Hinzugefügt-Metadaten | [CATALOG_SORTING](CATALOG_SORTING.md) |
| Navigation, Capture und Besuchsrückkehr | [BOOK_INTEGRATION](BOOK_INTEGRATION.md) |
| Schrift, kleine Controls und Piktogrammfamilie | [HAND_DRAWN_UI](HAND_DRAWN_UI.md) |
| Registry und exakte Runtimeversionen | [RI-ONE](../production/PUZZLE_INTEGRATION_SINGLE_PATH.md) |
| Kategorien und Zuordnung | [CATEGORIES](CATEGORIES.md) |
| Schwierigkeit und aktuelle Metadatenquelle | [SD_CATALOG](../difficulty/SD_CATALOG.md), [SD2_INTEGRATION](../difficulty/SD2_INTEGRATION.md) |
| Spielzustand, Abschluss, Reset und Fortsetzen-Merker | [PROTOTYPE_P1](PROTOTYPE_P1.md) |
| Geplanter Kampagnenzugang, verdiente Sterne und dauerhafte Freigaben | [CAMPAIGN](CAMPAIGN.md) |
| Produktionsstil und Alpharegeln | [REVEAL_TRANSPARENCY](../production/REVEAL_TRANSPARENCY.md) und dort zugeordnete Bildquellen |

Die folgenden Karten-/Filterregeln beschreiben den bestehenden Katalog. Seine
Umstellung auf den Kampagnenzugang erfolgt im zuständigen Umsetzungspaket;
Registrierung und Sichtbarkeit allein ersetzen dort keine Freischaltung.

## NAV-A · Katalogkopf und Blättern (#549)

Position, Reihenfolge, Rückwege und Seitenpfeile sind ausschließlich in
[BOOK_INTEGRATION · NAV-A](BOOK_INTEGRATION.md#nav-a--kopf-und-katalogfuß)
festgelegt. Exakte Symbolhilfen stehen in HZ/NAV-A. Karten-, Filter-, Fehler-
und Fortsetzen-Budgets unten halten diese Navigation kollisionsfrei.

## K-B: zuletzt bearbeitetes Rätsel

[Paketentscheidung #485](https://github.com/venomenon328/picross/issues/485#issuecomment-6705799391).
Die rechte Buchkopfzone oberhalb von Sortierung und Filter enthält ein reduziertes,
als Ganzes anklickbares Panel: links „Zuletzt bearbeitetes Rätsel fortsetzen“ und
neutrale Blattkennung/Dimensionen, rechts eine 56 × UI große eigene Fortschrittsminiatur.
Die Textzeilen sind gemeinsam vertikal zentriert, links um 12 × UI eingerückt.
Der Kasten sitzt mit 8 × UI Abstand unmittelbar über Sortierung/Filter;
Zusammenfassung und der feste scrollbare Meldungsbereich stehen darüber.
Sie ist kleiner als die reguläre Kartenvorschau und verrät weder Lösung noch Motivname.
Ohne gültigen begonnenen, unvollständigen Stand bleibt das Panel verborgen. Abschluss
oder Reset entfernt das Angebot sofort; es gibt keinen Rückfall auf ältere Rätsel.
Die feste Kopfzone hält Zusammenfassung, Panel und scrollbare Fehlermeldungen getrennt;
Kartenmaße, Filter und Sortiercontrols werden durch Fehler nicht verschoben.
Die ID-gebundene Fortsetzungsroute und Rückkehr folgen
[BOOK_INTEGRATION](BOOK_INTEGRATION.md). Merkerformat und zulässige
Schreibanlässe stehen in [P1](PROTOTYPE_P1.md). Ein Merkerfehler hat einen eigenen
nichtmodalen Retry im Meldungsbereich; er sperrt andere Rätsel oder das Beenden nicht.
Der feste Meldungsclip reserviert 48 × UI Höhe für vollständige 44/55-px-Retryziele
einschließlich Kontur. Die zusätzliche Kopfreserve gilt auch ohne Fehlermeldung;
lange Meldungen und beide Retrywege scrollen darin, ohne Panel oder Controls zu versetzen.

**RF-A / #541:** Die eigene Miniatur zeigt den bestätigten Zellstand;
Rückkehr, erneute Anzeige, Zielwechsel und Aktualisierung im offenen Katalog
benötigen keinen Hover. Die synchrone Bindung vor dem Buchcapture folgt BOOK_INTEGRATION. Eine gültige Redo-History ohne Füllungen bleibt als leere
Miniatur sichtbar. X und unbekannt bleiben neutral.
Der Kasten ist genau halb oder ganz so breit wie die tatsächlich nutzbare rechte
Kopfzone nach Papierprojektion und Innenrändern. Die Halbbreite wird nur gewählt,
wenn die mit aktueller Pangolin-Rolle gemessenen, gegebenenfalls umgebrochenen
Texte samt Innenabständen und vollständiger 56×UI-Miniatur in die feste Höhe
passen; sonst unmittelbar volle Breite. Bei 2560×1440/UI100 gilt Halbbreite.
Linker Rand, y-Position und 8×UI-Abstand zu Sortierung/Filter bleiben erhalten.
Resize und UI100→125→100 messen neu.

## K-A · Kombinierbare Sitzungsfilter (#485)

Der Katalog führt einen gemeinsamen
angewendeten Sitzungszustand: Kategorie, Status (Alle/Noch offen/Neu/Begonnen/Gelöst/Sterne verbessern),
Modus (Alle/Monochrom/Farbe), optionale inklusive Schwierigkeit von/bis L1–L5 und
optionale maximale Breite/Höhe von je 1–99 Zellen. Alle Achsen gelten gemeinsam mit UND für den
vollständigen sichtbaren validierten Bestand. Danach folgen das unveränderte
Sortierpaar, 24er-Seiten und die unveränderte 12/12-Zuordnung mit KL-Raster.

**Sterne verbessern** (#1169, KAT-STERNE-A) belegt nur die Statusachse.
Für einen gültigen Entwurf und die angewendete Auswahl ermittelt dieselbe
lesende Funktion alle Treffer im übergebenen Bestand des aktiven Profils und
Fortschrittsraums. Sie erzeugt keine Karten und lädt keine Bilder. Maßgeblich
sind ausschließlich gültige Beststerne von genau 1 oder 2, auch nach
Wiederherstellung. Ein Altabschluss ohne Wertung und drei Beststerne trotz
schwächerer Wiederholung bleiben außen vor. Bei Rückkehr bleibt ein Blatt
nach 1 → 2 enthalten, nach 2 → 3 entfällt es samt etwaiger Auswahl-ID.
Trefferzahl und Seite folgen dem neuen Bestand.

Status verwendet dieselbe geprüfte Session und Ableitung wie KE-D04.
Ungültige Saves zählen zu keinem spezifischen Status, auch nicht Noch offen.
Alle erhält ihre Diagnose-/Resetwege bei passenden Metadaten; gültige rekonstruierte
Stände behalten ihren Status und ihre Recoveryaktion. Ein Savefehler bleibt auch
außerhalb der Treffer sichtbar. Modus bezeichnet das Rätsel. Schwierigkeit verwendet
nur vorhandene validierte Werte: ohne Grenzen einschließlich fehlender Stufe,
mit mindestens einer Grenze ausschließlich eingestufte passende Rätsel. Breite und Höhe
werden separat einschließlich ihrer Grenzen geprüft, ohne die Orientierung zu
vertauschen. Leere Felder sind jeweils unbeschränkt; beide Maßgrenzen gelten
bei gemeinsamer Auswahl mit UND.

Der Button **Filter** steht rechts neben Sortierauswahl und Richtungspfeil,
mit 16×UI horizontalem Textinnenraum je Seite auch unter Fokus/Druck. Er
öffnet ein handgezeichnetes Papierpanel mit den zusätzlichen
Achsen. Die Schwierigkeitsfelder **Von/Bis** stehen nebeneinander und zeigen nur
die Bezeichnungen Sehr leicht bis Sehr schwer ohne L-Präfix. Die Dropdowns begrenzen einander auf auswählbare Stufen
mit Minimum ≤ Maximum. Bei Bedarf folgt die Gegengrenze der zuletzt geänderten;
gleiche Stufen und je ein unbeschränktes Ende bleiben möglich. Eine widersprüchliche
Spanne kann nicht ausgewählt werden und erzeugt keine Fehlermeldung.
Die Größenzeile enthält **Breite** und **Höhe** mit schmalen, auf zwei Stellen
begrenzten Eingabefeldern nebeneinander. Labels und Auswahlen sind in gemeinsamen
Spalten ausgerichtet. Jedes Maßfeld schließt rechtsbündig unter seinem
Schwierigkeitsdropdown ab und behält seine schmale Breite. Die Filtergrenze 99 erweitert nicht die Rätselgrenze 50×50.
**Übernehmen** wendet den gesamten gültigen Entwurf an. Andere als leere oder
positive ganzzahlige Breiten/Höhen bis 99 erhalten eine sichtbare Fehlermeldung;
die letzte gültige Auswahl und Trefferliste bleiben bestehen. Schließen verwirft den Entwurf. Bei knapper Höhe
scrollt der Panelinhalt. Die Höhe folgt dem tatsächlichen Inhalt statt einer
festen Leerfläche; nur nötiger Platzbedarf vergrößert sie. Übernehmen /
Zurücksetzen / Schließen bilden eine Zeile mit drei gleich großen Buttons. Kartenminimum,
Bildhöhe, Schriftrollen, Kopf/Fuß und Falzabstände bleiben erhalten.

Echte Filteränderungen setzen Seite und beide Scrollstände auf null; dieselbe
Auswahl ist ein No-op. Rückkehr aus Arbeits-/End-/Informationsansicht erhält den
angewendeten Zustand, Sortierung, Seite, beide Offsets und passende Auswahl-ID.
Abschluss/Reset aktualisieren die Treffer vor Seiten-/Offsetbegrenzung; entfällt
die letzte Seite, beginnt die begrenzte Seite oben. **Zurücksetzen**
neutralisiert Kategorie und alle zusätzlichen Achsen, erhält das Sortierpaar.
Diese Aktion steht ausschließlich im Filterpanel. Katalog-/Speicher- und
Sortierfehlermeldungen stehen im festen freien Kopfbereich der rechten Buchseite
über Sortieren/Filter. Bei Überlänge scrollt nur diese Meldungsfläche; Ein-/Ausblenden
verschiebt weder Kacheln noch Katalogcontrols. Entwurfsfehler stehen oben
im Filterpanel.
Trefferzahl, leerer Trefferbestand, gültiger leerer Katalog und Ladefehler sind
unterscheidbar. Ein neuer Prozess startet ohne Filter, bei Alle/Seite 1/oben.
Es gibt keine Filterpersistenz oder zusätzliche Einstellungsoption.

### KAT-VORSCHAU-A · Filter preview (#1170)

Opening the panel copies the applied selection, including the external category.
Show the draft total above the fixed action row. Update it on every edit after
adjusting the opposite difficulty limit. Use the same validation and matching
IDs as Apply, once per accessible session before sorting and pagination.
An invalid slot still counts under All when its metadata matches. Never consult
unavailable sheets, load pictures, build cards or write data for this preview.

For a valid zero in a nonempty catalogue, try clearing each active criterion
independently. Category, status, mode, both difficulty endpoints together,
width and height each have their own action. Offer only positive alternatives
with the resulting total. Choosing one edits just that criterion, removes stale
offers and shows “Alle Kategorien” in the panel if the category was cleared.
Keep offers and validation messages in the scrolling area and the three equal
actions and count in view. Localize counts, actions and accessible names together.

Invalid input replaces the count and offers with a correction message and
blocks Apply. Empty stock has its own message. A load failure disables filtering.
Apply accepts a valid zero and commits all fields together. Closing, cancelling
or replacing the supplied sessions discards the draft. Preview, cancellation
and identical application preserve cards, selection, page, both scroll positions
and sort order. The catalogue button counts applied filters only. Reset still
clears all criteria immediately.

## KL-D01 · Responsives Katalograster (#523)

Maßgeblich ist die *tatsächlich
nutzbare Breite pro Buchhälfte* nach Papierprojektion, Falz- und sicheren
Innenrändern, vorhandenen Kopf-/Fußaktionen, Scrollbereich und UI-Skalierung;
eine feste 1440p-Auflösungsabfrage ist unzulässig.

Pro physischer Buchseite bleiben **höchstens zwölf Karten**, mit globaler
Filterung/Sortierung vor der unveränderten 24er-Paginierung und Zuordnung
zuerst links, danach rechts. Beide Hälften haben dieselbe aus **gemessenen**
Kartenmindestbreiten und jeweiligen Innenbreiten sicher bestimmte Spaltenzahl:
**höchstens drei**, bei genügend Platz drei, sonst zwei oder im engen Grenzfall
eine. Normalerweise entspricht dies bei drei Spalten **4×3** und bei zwei
Spalten **6×2** Kartenpositionen je Buchhälfte. Diese Reihen sind logisch
angeordnet; die vorhandene unabhängige vertikale Scrollmöglichkeit bleibt bei
geringer sichtbarer Höhe bestehen. Es werden weder Karten hinzugefügt noch
Seitenmitgliedschaften oder IDs durch den Umbruch geändert.

**Jede belegte Zeile wird innerhalb ihrer Buchhälfte eigenständig horizontal
zentriert**, auch eine letzte Zeile mit weniger Karten als Spalten. Ein nur
insgesamt zentriertes Grid mit linksbündiger Teilzeile erfüllt dies nicht;
leere unsichtbare Karten-/Hitbox-Platzhalter sind ebenfalls kein Ersatz.
Gleich große Karten, ruhige symmetrische Abstände und stabile Konturen bleiben.
Vorhandener Freiraum darf durch **behutsame Verringerung des Überschusses**
zwischen Mindestkartenbreite und Wunschkartenbreite sowie maßvolle äußere
Karten-/Zwischenabstände besser genutzt werden; es gibt kein pauschales
Schrumpfen unter die Mindestbreite.

Die vollständigen Inhalts-, Text-, Bild-, Reset- und Fehlerbudgets aus KE-D01
sowie HZ-D02/D03/D07 bleiben erhalten. Ein engerer Umbruch verkleinert keine
Pflichttexte, Trefferflächen oder Vorschauen und ersetzt Volltext nicht durch
Metadatentooltips.

**Angestrebte sichtbare Geometrie:** Im regulären nativen 3D-Buch soll
2560×1440/UI100 mit zwölf Karten **drei Spalten und vier Zeilen** je Hälfte
erreichen. Bei 1920×1080/UI100 sind normalerweise **zwei Spalten/sechs Zeilen**
sinnvoll. UI125, 1920×1200 und enge Größen dürfen entsprechend gemessener
Grenzen zurückfallen. Eine unlesbare Dreispaltenansicht ist kein Erfolg;
1440p/UI125 ist keine pauschale Drei-Spalten-Garantie. 720p ist ein
Fallbackfall. Verifikation muss tatsächliche Buchprojektion, Scroll-/Clip-
und Kartenmaße nachweisen; Setup/Quellinspektion allein genügt nicht.

Bestehende ID-gebundene Öffnung, Reset und Backup-/Recovery, beide
Scrollpositionen, ausgewählte Karte, Filter/Sortierung, Fokus, Scroll-Restore
und Capture/Seitenanimation bleiben beim Umbruch, Resize und UI100→125→100
erhalten. Der Inhalt bleibt spoilerfrei: neue Karten zeigen das Fragezeichen,
begonnene nur eigene Füllungen und abgeschlossene ihr verdientes Reveal.
Weder Rätsel-/Save-/Registry-/Präferenzdaten noch Buchkörper, Falz, Fonts,
Bildassets oder bestehende Animationszeiten werden geändert.
[BOOK_INTEGRATION](BOOK_INTEGRATION.md) bindet die doppelseitige Präsentation;
das konkrete Paket, seine Akzeptanz A01–A07 und die maßvolle Modulprüfung
stehen in [#523](https://github.com/venomenon328/picross/issues/523).
[Zusätzliche Katalogfilter und Wiedereinstieg](https://github.com/venomenon328/picross/issues/485)
bleiben ausdrücklich unabhängig.

**KL-A-Ausführung:** `ui/catalog_grid.gd` ordnet die vorhandenen Kartenwrapper
direkt an; eine Teilzeile reserviert nur ihre tatsächlichen Karten. Beide
Scrollflächen reservieren die jeweilige reale Balkenbreite plus 2×UI, auch bei
verborgenem Balken. Kapazität und gemeinsame Kartenbreite folgen der schmaleren
Fläche; jede Zeile zentriert sich in ihrer eigenen sicheren Kartenfläche.
Die Wunschbreite beträgt gemessenes Minimum plus höchstens 8×UI statt zuvor
16×UI; Innenränder, Schrift, Titel/Reset, Metadaten und Bildhöhe bleiben gleich.

## KE-D01 · Feste Kartenaufteilung

Alle Karten und Grid-Zellen
haben innerhalb derselben Konfiguration identische Maße:

1. Links liegt ein fester proportionaler Bildraum mit 112×UI Höhe und im
   seitlichen Layout 112×UI Breite: Fragezeichen, eigene Füllminiatur,
   verdientes Reveal oder scrollbare Diagnose mit separater Reparaturaktion.
2. The right side contains the title, category block of up to two reserved
   lines, and written status with its existing symbol. Neu/Begonnen without
   an earned best use the neutral Bakso title **Blatt NN**. A valid completion
   or earned best replaces that placeholder with the motif title, including in
   a new or begun replay. The status keeps the actual attempt state.
   Titles use at most two fixed lines and prefer whole words. A word that
   cannot fit alone may break at an evidenced German hyphenation point with a
   visible hyphen; overflow uses the three Bakso dots. The full permitted
   original title remains accessible. The [local word list](CATALOG_HYPHENATION.md)
   supplies breaks only for exact matching word forms. The upper-right reset
   area stays reserved even when reset is hidden.
3. Die Kategorie bleibt auch bei Kategorienfilter sichtbar, an einer festen
   oberen Grundlinie innerhalb ihrer zwei reservierten Zeilen.
4. Unten läuft genau ein passiver Papierstreifen über die innere Kartenbreite,
   mit genau einer vollständigen gemeinsamen Metadatenzeile.

Die gemeinsame Spaltenzahl folgt KL-D01. Für die
seitliche Anordnung werden alle Kategorien und neutralen Blattkennungen des
Katalogs mit den aktuellen Fontrollen gemessen, einschließlich Statussymbol,
Titel-/Resetreserve, Innenrändern und Abständen. Reicht die jeweilige Zellenbreite
nicht, wechseln **beide Hälften synchron** zur gestapelten Anordnung: derselbe
Textblock, darunter der vollbreite proportionale Bildraum, zuletzt der Streifen.
Die gemeinsame Breite darf für den gemessenen seitlichen Fit über die bisherige
Wunschbreite Minimum+8×UI hinaus wachsen. Titel, Motivformat, Status, Diagnose
und Reset ändern die gemeinsame Geometrie nicht. Keine Bildschirmauflösung
entscheidet den Wechsel. NAV-A-Kopf, Fortsetzen, Filter/Sortierung und
Blätteraktionen bleiben außerhalb der Karten.

Schriftrollen und Größen, 10×UI Innenrand, 8×UI Inhaltsabstände,
12×UI Zeilen-/Spaltengap und 44/55-px-Trefferrechtecke bleiben erhalten.
Einmalige K2-Messungen zählen vollständig sichtbare Reihen in derselben echten
nativen Buchprojektion bei 1080p/1440p und gleicher UI100/Seite/Scrollposition.
Ziel sind 12 bzw. 24 sichtbare Karten; der tatsächliche Vorher-Fit und
Abweichungen werden mit Karten-/Clipmaßen im Produkt-PR dokumentiert.

| Papierstreifen | Inhalt |
| --- | --- |
| Links | Breite × Höhe, etwa `20 × 15` |
| Mitte | Gefüllter Schwierigkeitskreis und vollständige Bezeichnung |
| Rechts | Gezeichnetes Mono-/Farbpiktogramm |

Die drei Angaben stehen vertikal ausgewogen in derselben Zeile mit klaren
Abständen; keine drei Einzelkästchen und keine zweite Metadatenzeile.
Der Status steht im festen Textblock neben beziehungsweise über dem Bild. Größe und Modus werden nicht
zusätzlich sichtbar an anderer Stelle derselben Karte wiederholt. Das Etikett bleibt
passiv: Klick öffnet dieselbe Karte; Reset und Recoveryaktionen behalten ihre
eigenen vorhandenen Aktionen. Filter und Sortierung stehen in ihren eigenen Verträgen;
sie verändern diese Kartenregel nicht.

Entwurfswerte von 260–280 logischen Pixeln Kartenbreite, 28–32 für Modus-
piktogramme und 12–14 für Schwierigkeitskreise sind keine starren Grenzwerte
oder gemessene Fit-Zusage.
Die gemeinsame Mindestbreite wird aus tatsächlichen Volltextmaßen, Symbolhüllen,
Innenrändern und Abständen bestimmt. „Nicht eingestuft“, „Sehr leicht“ und
„Sehr schwer“ müssen mit Größe und Modus bei UI 100/125 % vollständig und
einzeilig lesbar bleiben. Keine kleinere Metadatenschrift, Abkürzung oder
Auslassung als Ersatz für ausreichende Breite; bei Bedarf sinkt die Spaltenzahl.

Bei gleichem Viewport und UI-Faktor bleiben alle Karten gleich groß, unabhängig
von Text, Modus und Status. Der feste proportionale Bildraum behält ausreichend
Platz; die bisherige Bildhöhe von 112 × UI darf nicht zur Unterbringung der
Metadaten verkleinert werden. Eine gemeinsam angepasste Kartenhöhe ist erlaubt.
Kategorie, mehrzeiliger Titel, Status, Reset und Fehlertexte funktionieren ohne
Überlappung und ohne zustandsabhängige Layoutsprünge. Der bestehende
Titelauslassungsvertrag bleibt von den vollständigen Metadaten getrennt.

Aktive Schriftrollen, optische Grundlinien und stabile ID-gebundene
Kartenkonturen stehen in [HZ-D01–D03/D07](HAND_DRAWN_UI.md). Gemessene
Text- und Konturhüllen einschließlich Antialiasing passen in dieselben sicheren
Karten-/Trefferbudgets; Sortierung oder Neuaufbau ändern bei gleicher ID und
Größe nicht die gezeichnete Grundform.

## KE-D02 · Papieretikett und Moduspiktogramm

Der gemeinsame Streifen wirkt wie ein ruhiges Papieretikett des Rätselbuchs:
warmes Papier, leicht dunkler als die Kartenfläche, dünne subtil unregelmäßige
Kontur, höchstens ein sehr zurückhaltender Schatten. Keine drei gerahmten
Einzelfelder und kein schwerer Schmuckrahmen. Aktive Schriftrollen, gemessene Textmaße und lokale Fallbacks stehen in
[HAND_DRAWN_UI](HAND_DRAWN_UI.md). Charakter entsteht gemeinsam durch Schrift, Kontur, Zeichnungen und Abstände. Streifen,
Kreise und Stifte bleiben statisch.

| Rätselmodus | Zeichnung | Erklärung im gezielten Tooltip |
| --- | --- | --- |
| Monochrom | Ein einzelner dunkler Stift ohne Farbprobe | Monochromes Rätsel |
| Farbe | Drei aufgefächerte Stifte in gedecktem Rot, Blau und Gelb | Farbiges Rätsel |

Die Silhouette beziehungsweise Anzahl der Stifte unterscheidet die Modi auch ohne
Farbwahrnehmung. Alle Farbrätsel verwenden dasselbe Symbol; keine tatsächliche
Palette und keine Motivinformation. Der Modus beschreibt das Rätsel, nicht das
Abschlussbild: Auch ein monochromes Rätsel erhält sein farbiges Reveal.
Der Monostift steht im eigenen Symbolraum zentriert. Beide Modussymbole
werden nach ihren tatsächlichen sichtbaren Hüllen mit der Kartenzeile ausgerichtet;
Entwurfsgrößen stehen in KE-D01.

## KE-D03 · Schwierigkeit ohne neue Bewertung

| Vorhandene Stufe | Sichtbare Bezeichnung | Gefüllter Kreis |
| --- | --- | --- |
| L1 | Sehr leicht | Gedecktes Grün, `#52734e` |
| L2 | Leicht | Oliv, `#74713e` |
| L3 | Mittel | Ocker, `#997337` |
| L4 | Schwer | Rost, `#a36342` |
| L5 | Sehr schwer | Gedecktes Rot, `#9b514b` |
| Keine Einstufung | Nicht eingestuft | Neutralgrau, ohne Stufenzuordnung |

Die Schwierigkeit erscheint als gefüllter Kreis in der bestehenden Stufenfarbe.
Der vollständige Name steht unmittelbar
dahinter in dunkler UI-Schrift gemäß HZ-D01 und trägt die Bedeutung auch ohne
Farbwahrnehmung. In der Schwierigkeitsanzeige erscheinen kein Zahlenwert, keine
Sterne und keine Schätzkennzeichnung `≈`. Alle Kreise haben dieselbe Größe; eine dezent gezeichnete
Kontur darf die klar gefüllte Kreisform nicht auflösen. Lesbarkeit und gemeinsame Zeilengeometrie bestimmen das Endmaß;
Entwurfsgrößen stehen in KE-D01.

Verdiente Abschlusssterne nach [CAMPAIGN](CAMPAIGN.md) sind eine eigene
Fortschrittsanzeige. Sie ändern weder die Schwierigkeitsskala noch deren Quelle.

„Nicht eingestuft“ bleibt neutral, erhält weder Null noch eine der fünf
Stufenfarben und wird nicht als sehr leicht behandelt. Die genaue neutrale
Graunuance folgt dem vorhandenen Papier-/Textkontrast. Redaktionelle und
instrumentierte Werte verwenden dieselbe unveränderte Fünferskala.
Über Kreis und Schwierigkeitstext erscheint kein Tooltip, einschließlich nativer
Ersatztooltips. Die bisherigen Methoden-/Unsicherheitstexte werden dort nicht
mehr angezeigt. Das entfernt nur die Erklärung aus der Katalogoberfläche;
Bewertungsquelle, Metadaten und Aussagegrenzen bleiben unverändert.
Keine neue Solveranalyse, menschliche Kalibrierung oder Ableitung aus Format,
Farbzahl oder Spielstand; fehlende Informationen werden nicht erfunden.

## SD · Aktuelle Quelle der Schwierigkeit

Die aktive Bewertung im Rätselrecord, die Rolle historischer Schätzungen,
Methodenversionen und Aussagegrenzen stehen in [SD-Catalog](../difficulty/SD_CATALOG.md)
und [SD2-Integration](../difficulty/SD2_INTEGRATION.md). Die exakte Projektion
steht in RI-ONE. Fehlende zulässige Werte sind von ungültigen
vorhandenen Metadaten zu unterscheiden. Die Oberfläche liest validierte Stufen;
sie berechnet keine Schwierigkeit aus Größe, Farbe oder Spielstand und startet
keinen Solver. Ein Methodenwechsel oder neues Rätsel bewertet Altwerte nicht
stillschweigend neu. Die Darstellung steht in KE-D03.

## KE-N1 · Lokale Bildglättung

Verdiente Reveals werden in Katalog und Abschluss mit Lanczos auf das tatsächliche
Anzeigemaß verkleinert und dann linear gezeichnet. Dies glättet starke Verkleinerungen auch
gegenüber der bisher schon linearen Abschlussanzeige. Vollständiger Bildausschnitt,
Proportion, Zentrierung und bestehender Bildraum bleiben gleich. Die Anzeige
verändert die PNG-/SVG-Quelldatei nicht; abgeleitete Texturen entstehen erst nach
der Spoilerfreigabe und werden mit dem jeweiligen Reveal freigegeben; je Anzeige bleibt nur die
zuletzt benötigte Zieltextur erhalten. Keine globale Glättung, kein
zusätzlicher persistenter Bildcache; eigene Füllminiaturen bleiben unverändert.

**KAT-2: Ressourcenlebensdauer.** Eine 24er-Katalogseite hält höchstens 24 aktive
Karten und deren Revealreferenzen. Seitenneuaufbau gibt die bisherigen Controls
und Bildreferenzen synchron frei. Beim Öffnen eines Rätsels werden die Reveals
des verborgenen Katalogs freigegeben; die Abschlussansicht gibt ihre eigenen
Referenzen vor der Katalogrückkehr frei. Es gibt keine zweite globale
Auswahlvorschau. Bilder stammen ausschließlich aus dem freigegebenen
`Session.reveal()`-Pfad.

Lokale Polygonkantenglättung gilt auch für Holzspitze, Modusstifte und den
Begonnen-Stift. Sie verändert keine Zell-/Hinweisrenderer oder EA-Zeitfolge.

Beim regulären Blättern wandert der vorbereitete Zielbestand aus dem Capture
direkt in den Katalog. Seite, Filter, Reihenfolge, Kartengeneration und
Geometrie binden die Übernahme. Dadurch behalten höchstens 24 Karten ihre
lokalen Revealreferenzen. Der Kartenhover wird auch unter einem ruhenden
Zeiger wiederhergestellt.

## Kartenzustände · KAT-HOVER-C

Die ID-gebundene handgezeichnete Vollkontur bleibt bei Hover und Druck in
Form und Position stabil. Bei Hover wird sie entlang aller vier Seiten und
Ecken kräftiger, bei Druck nochmals stärker. Die Fläche bleibt in jedem
Zustand warmes Kartenpapier (#fff8e8). Deaktivierte Fehlerkarten verwenden
gedämpfte Konturstriche, behalten ihre Diagnose und zeigen keinen aktiven
Hover oder Druck. Reset und Recovery behalten ihre eigenen Trefferflächen.

Die Karte zeichnet für Auswahl und Fokus weder Zusatzstriche noch eine
Auswahl- oder Fokusinnenkontur. Auswahl-ID, nativer Fokus und Öffnen per
Tastatur bleiben bedienbar. Der etwas dunklere Metadatenstreifen und der
neutrale Untergrund der eigenen Füllminiatur bleiben erhalten.

Die Dimensionsstudie für [#735](https://github.com/venomenon328/picross/issues/735)
ergab seitlich 112 × 112 bzw. 140 × 140 Pixel. Gestapelt begrenzen die
Wunschkartenbreite und beide Innenränder den Bildraum im vermessenen Bestand
auf 264 × 112 bzw. 329 × 140 Pixel (UI100/125). Die Textur passt proportional
in diesen Raum. Die Profile für die Folgeintegration stehen im
[Bildvertrag](../production/REVEAL_TRANSPARENCY.md).

## AT · Transparente verdiente Bilder

Die Katalogkarte verwendet dasselbe freigegebene farbige Reveal wie die
Abschlussansicht. Alphadurchsicht zeigt das bestehende Kartenpapier; kein
zusätzliches weißes Rechteck oder dynamischer Weißfilter. Vollständiger
Ausschnitt, Proportion, Zentrierung und lokale Glättung folgen KE-D01/KE-N1.
Bildproduktion, Alphaqualität und revisionsgebundene Freigabe stehen ausschließlich
in [REVEAL_TRANSPARENCY](../production/REVEAL_TRANSPARENCY.md) und dessen Bildquellen.
Fragezeichen, eigene Füllminiatur, Fehlerdarstellung und Spoilergrenze behalten
KE-D04/D05.

## KE-D04 · Status und Vorschau

| Valid progress | Display | Image area |
| --- | --- | --- |
| New, before the first valid completion | Open circle, neutral, "Neu" | Shared drawn question mark |
| Begun, before the first valid completion | Pencil, muted ochre, "Begonnen" | Own filled cells only |
| Completed | Drawn check mark, muted green, "Gelöst" | Earned color reveal |

A replay retains the earned motif title and reveal under
[Attempts and best performance](#versuche-und-bestleistung); its current
Neu/Begonnen symbol and text remain accurate. Symbol and text are left-aligned
in the fixed text block beside or above the image. The sheet number appears
only as the neutral title while the motif is still hidden. Color never carries
meaning alone. "Gelöst" is display text; internal
status values are unchanged. A valid current completion has priority; otherwise
history including redo or any non-unknown cells means Begonnen, then Neu.

The question mark is a dedicated drawing in warm graphite, with a slightly
irregular contour and subtle pencil hatching, not a font character. It sits
directly on the warm card paper with generous surrounding space, at about half
the image height. It is static and identical for all eligible new puzzles,
without glow, pulsing, motif shadows or other solution clues.

Before the first valid completion, begun previews show even incorrect own
fills unchanged; X and unknown cells stay neutral. A begun attempt without
fills (only X, or undo with remaining history/redo) shows an empty filled-cell
preview, never the question mark. The motif title and reveal stay hidden until
earned; the placeholder does not preload the reveal.

## KE-D05 · Fehler, Bedienung und Tooltips

Ein ungültiger Speicherstand darf nicht als Neu dargestellt werden. Vorhandene
Fehlerkennzeichnung, Diagnose, Backup-/Recoveryaktionen und Reset bleiben
erreichbar; Diagnose/Recovery nutzt weiterhin den festen Bildraum und wird nicht
vom Fragezeichen verdeckt. Die Reparaturbeschriftung darf innerhalb ihres
eigenen nativen Buttons umbrechen; dessen vollständiger 44/55-px-Treffer bleibt
nach innerem Scrollen erreichbar, ohne die Karte zu verbreitern. Kein neuer Statusautomat. Reset bleibt bei gültigem,
fehlerfreiem Neu verborgen und in den bisher vorgesehenen Bearbeitungs-/Fehler-
und Recoveryzuständen verfügbar; vorhandene Bestätigung und Ursprungsbindung bleiben.

**KK: Eingabebesitz der Diagnosefläche.** Innere Diagnoseflächen besitzen
Mausrad, Scrollbar und Textdrag. Diese Aktionen scrollen weder den äußeren
Katalog noch öffnen sie die Karte. Nur ein neutraler Linksklick ohne Zieh- oder
Scrollaktion darf den vorhandenen Registry-ID-Öffnungsweg auslösen; Reparatur
bleibt eine eigene Aktion. Auch Zurückscrollen zur ursprünglichen Position bei
noch gehaltener Linkstaste reaktiviert die verworfene Kartenöffnung nicht.

**B-B: Erfolgreicher Speicher-Retry.** Nach erfolgreichem erneuten Speichern
verschwinden die zugehörige Fehlermeldung in der Zusammenfassung und die
Kartendiagnose sofort, auch wenn das Zielrätsel außerhalb des aktuellen Filters
liegt. Angewendeter Filter, Seite und beide Scrollpositionen bleiben erhalten.
Dies ist vom eigenen Retry für den Fortsetzen-Merker aus K-B getrennt.

**KATALOG-DIAGNOSE: Sprung zur betroffenen Karte (#1432).** Meldet der Kopf einen
ungültigen Slot oder ein fehlgeschlagenes Speichern, steht daneben „Betroffenes Blatt
zeigen“. Bei einem Problem springt die Aktion direkt, bei mehreren öffnet sie eine
Auswahl in Registryreihenfolge mit Blattnummer und Problem, nie mit Motivnamen. Die
Auswahl folgt dem Stand beim Öffnen, der gewählte Eintrag wird beim Klick erneut
geprüft. Ist er behoben, aktualisiert sich nur der Kopf.

- **Ziel** ist die Rätsel-ID. Doppelseite und Buchhälfte folgen ihr nach
  `ensure_in_scroll`. Der Fokus geht auf die Reparatur, sonst auf Zurücksetzen.
- **Ergänzte Karte:** Eine ausgefilterte Karte steht vorübergehend an ihrer Stelle in
  der aktuellen Sortierung. Filter und Sortierung bleiben. Treffer, Gelöst und
  Filtervorschau zählen sie nicht, die Seitenzahl schon. „Keine Rätsel passen“ ist
  währenddessen verborgen. Gezeigte Karten bleiben auch mit neuem Zustand bis zum Ende
  des Besuchs sichtbar.
- **Rückkehr:** „Zurück zur vorherigen Ansicht“ stellt Seite, Auswahl und beide
  Scrollstände von vor dem ersten Sprung wieder her, begrenzt auf den gültigen Bestand.
- **Ende:** Eine echte Änderung von Filter, Kategorie oder Sortierung beginnt wie sonst
  auf Seite 1 und beendet den Besuch, ebenso ein Profilwechsel. Nichts wird gespeichert.
- **Nur lesen:** Sprung und Rückkehr schreiben nichts und wechseln keine Session.
  Reparatur und Reset laufen nur über die Kartenaktionen. Bei Seitenwechsel, Dialog oder
  Kontosperre reagieren beide Aktionen nicht.
- **Platz:** Eine einzelne Meldung und ihre Aktion passen ohne Scrollen in den
  Meldungsclip aus K-B. Fehlt für die Rückkehr der Platz daneben, steht sie darunter.

Kein Tooltip über der ganzen Karte und kein Tooltip über der Schwierigkeit,
auch nicht als nativer Ersatz für abgeschnittene Metadaten. Der gezielte
Modustooltip und der vorhandene Resettooltip bleiben. Bestehende zugängliche
Beschriftungen führen Größe, Modus, Schwierigkeit und Status spoilerfrei mit. Kein umfangreicher
Accessibility-Umbau, keine Änderung der bestehenden Fokus-/Öffnungsbedienung.

## KE-D06 · Minimaler Metadatenvertrag

Writer, Loader und Validator folgen dem Einzelrecord- und Runtimevertrag aus
[RI-ONE](../production/PUZZLE_INTEGRATION_SINGLE_PATH.md). Die Runtime
enthält nur die dort zugelassenen typisierten Katalogmetadaten. Produktions-
objekte, Freitexte, Motiverklärungen, Quellen, Proofs oder Pakete gelangen nicht
in den Spieler. Das Feld `added` im Einzelrecord und die Sortierung beschreibt
[CATALOG_SORTING](CATALOG_SORTING.md).

Ältere Runtimeformate behalten ausschließlich die reine
[Spieler-Lesekompatibilität](../production/PUZZLE_INTEGRATION_SINGLE_PATH.md#22-player-read-compatibility).
Registrierung, Update und Recovery verwenden die aktuelle geschlossene Projektion.
Fehlende zulässige Werte und ungültige vorhandene Metadaten bleiben unterscheidbar;
Darstellungsfolgen stehen in KE-D03. Projektion und kanonische Byteprüfung bleiben
deterministisch. Metadatenpflege erhält die zuständigen Definitions-/Revisions-/Savegrenzen;
sie verlangt keine erneute Produktion oder Wiederherstellung gelöschter Produktionsdaten.

## Prüfzuordnung und Herkunft

Aktuelle risikobasierte Auswahl steht in [CI_C_NATIVE_GROUPS](../ci/CI_C_NATIVE_GROUPS.md)
und dem [Paketvertrag](../ci/CI_WORKFLOW_V2.md). Synthetische Fälle decken im gewählten
Scope Stufen/fehlende Werte, Modi, Status-/Fehlerzustände, vollständige Metadaten,
Filter/Seiten, ID-Bindung, Reset/Recovery und Spoilergrenzen ab. Keine pro realem
Produktionsrätsel wiederholten Replays und keine automatisch wiedereröffnete
historische Darstellungs-Vollmatrix. Native Buchbedienung und persönliche
Sichtabnahme bleiben von Komponentenprüfungen getrennt.

## Herkunft und Nachweise

Fachentscheidungen und tatsächliche Review-/Abnahmeergebnisse: [#233](https://github.com/venomenon328/picross/issues/233), [#244](https://github.com/venomenon328/picross/issues/244), [#485](https://github.com/venomenon328/picross/issues/485), [#523](https://github.com/venomenon328/picross/issues/523), [#541](https://github.com/venomenon328/picross/issues/541) und [#547](https://github.com/venomenon328/picross/issues/547).
Der [historische Dokumentstand](https://github.com/venomenon328/picross/blob/6fe91a08a4d073547df43c6aebbe8ead4c45ae0f/docs/CATALOG_PRESENTATION.md)
erhält frühere Lieferchronologie und ersetzte Regeln. Er ist keine zusätzliche
Normquelle oder dauerhafte Prüfpflicht. Aktuelle Prüfungen folgen dem
[Paketvertrag](../ci/CI_WORKFLOW_V2.md) und dem jeweils betroffenen Modul.

## Katalogprofile für Abschlussbilder

Runtime v9 misst den eingepassten Bildraum aus der natürlichen Quellgröße. Nach der Sessionfreigabe lädt die Karte das kleinste Profil, dessen tatsächliche Pixel beide aufgerundeten Renderachsen abdecken. Bei größerem Bedarf verwendet sie das größte Profil. Beim Profilwechsel gibt sie die vorherige Textur und die letzte lokale Restskalierung frei. PNG-Alpha, Zentrierung und die Übernahme vorbereiteter Zielkarten gelten auch bei UI125.

## Kontostatus im Buchkatalog

Der filterunabhängige Gast-/Kontostatus steht rechts über der Treffer-/
Gelöstzeile. Beide verwenden dieselbe Schrift und Größe. Der Status bleibt
auch bei leerem oder fehlerhaftem Katalog sichtbar. Position und Höhenbudget
folgen [BOOK_INTEGRATION](BOOK_INTEGRATION.md).

## I18N-KAT-A · Kartenstatus und Filter

Die geprüfte Session und der Slot liefern Versuch, Freigabe, Beststerne,
Sperre und Reparatur unabhängig vom gewählten Filter. Ein Abschluss hat
Vorrang vor Eingaben. Auch ein einzelnes X oder nur noch Redo zählt als
begonnen. Ein gültiger Abschluss ohne Sternnachweis gibt das Motiv frei,
aber keine Sterne. Der Zähler zählt jede freigegebene Treffer-ID einmal.

„Alle“ enthält jede Zeile, sofern die übrigen Filter passen. Die letzte
Spalte nennt die weiteren Filter. Ein Sternchen kennzeichnet die Bedingung
von genau einem oder zwei Beststernen. Die Wortlaute sind deutsche
Anzeigevorgaben.

| Versuch oder Slot | Karte | Öffnungsaktion | Weitere Filter |
| --- | --- | --- | --- |
| Erstversuch ohne Eingabe | Neu | Spielen | Noch offen, Neu |
| Erstversuch mit Eingabe oder Redo | Begonnen | Fortsetzen | Noch offen, Begonnen |
| Abgeschlossen | Gelöst | Ansehen | Gelöst, Sterne verbessern\* |
| Frische Wiederholung | Neu | Spielen | Gelöst, Sterne verbessern\* |
| Bearbeitete Wiederholung | Begonnen | Fortsetzen | Begonnen, Gelöst, Sterne verbessern\* |
| Ungültig, auch mit scheinbarer Bestleistung | Ungültig | Öffnen gesperrt | keine |

Eine Diagnose belegt die Bildfläche zuerst. Übernahme eines rekonstruierten
Stands, Erneuerung eines defekten Backups und Speicherfehler lassen den
gültigen Versuch und seine Freigabe bestehen. Sie erlauben wie eine Sperre
den Reset auch bei einem leeren Versuch. Eine Bestleistung allein tut das
nicht. Bei Sperre bleiben Name, Bild und Sterne auch zugänglich verborgen.

Statuszeichen, Filterwerte und Aktionen verwenden stabile Kennungen.
Die sechste Option `improve` folgt auf „Gelöst“ und heißt auf Englisch
„Improve stars“. Sie hat kein eigenes Kartenzeichen. Ein Sprachwechsel
erhält Entwurf und Auswahl. Filtern und Öffnen erhalten den Versuch mit
Verlauf und Hilfen. Erst der bestätigte Neustart beginnt eine Wiederholung.
[Die Katalogtexte](../../game/ui/catalog_text.gd) liefern Beschriftungen,
zugängliche Aktionsangaben und Messwerte mit deutschem Rückfall. Die kurze
Blattangabe verwendet dieselbe mindestens zweistellige Registry-Nummer wie
der neutrale Langtitel. Weder Titeltext noch Sortierung oder Seite bestimmen
die Identität.

## Live catalog language

The [player](../../game/ui/main.gd) applies the [active language](PROTOTYPE_P1.md#player-language-preference)
before building the catalog and once per actual change, including an unsaved
choice. Reselection and storage confirmation leave the controls alone. Windows
and web use the [bundled English resources](../tools/I18N_MODEL.md#bundled-text)
on first use and whenever the active choice is English.

Load catalog messages, category names and [motif names](../tools/I18N_MODEL.md#offline-previews)
independently. Replace all three maps on every change. An invalid UTF-8/JSON envelope,
duplicate key, wrong format or foreign locale discards that source. A missing,
blank, mistyped or malformed entry falls back individually to German. Require
each named variable once per form. Select `one` for 1, `other` otherwise in
German and English. Treat substituted text and category names as literals.

Catalog-owned navigation, counts, filters, validation, sorting, page labels,
empty states, card metadata, status, ratings, recovery, tooltips and accessible
names use the same local vocabulary. Resolve details before building accessible
names. Keep diagnostic causes internally. Show localized load, save, locked slot,
backup and preference messages without raw paths or external error text.
Resolve motif names only for earned, unlocked cards, including replays.
On creation and refresh, reflow the current full title and update its
accessible labels together. Keep the caption free of tooltips, even when
shortened. Never use names for searching, ordering or resume.

Illustrated headings, account, recent panel, cross-view dialogs and
other views have separate owners. Use the active language on both pages for the shared
save retry button. [PlayText](../../game/ui/play_text.gd) also supplies the resume
caption, accessible description, marker feedback and separate marker retry.
Recompute the neutral heading from the registry number (at least two digits)
and grid dimensions, even when ID and cells are unchanged. Keep only the
player's own marks in the preview.

Update both open and closed choices, including popup tooltips at unchanged size.
Measure both card layouts with the effective names, sheet labels, status and
difficulty text. Keep the draft, raw inputs, focus, validation state, applied
filters, hit membership, selection ID and sort pair. After
[category reordering](CATALOG_SORTING.md#ku-b-d02--reihenfolge-seiten-und-identität),
follow the focused card or its action, then the selected ID if previously on
this spread. Otherwise keep the page. Clamp both offsets independently and
reveal the focused control. Invalidate older deferred restores and prepared
spreads. Refresh hidden destinations before capture, including returns from
settings. Never retarget an outstanding confirmation or write a sort preference
on language change.

## Versuche und Bestleistung

A completed attempt opens the completion view; a replay opens the current grid.
The Gelöst filter includes the lasting best performance; Begonnen includes the
edited current attempt. A begun replay appears in both filters. Its earned
motif name, reveal and best performance remain visible.

Approved display target:
[STERN-A / #1136](https://github.com/venomenon328/picross/issues/1136).
Show a positive, validated best rating as small
[HZ-D05-S stars](HAND_DRAWN_UI.md#hz-d05-s--performance-stars) directly to the
right of "Gelöst", or to the right of "Neu" or "Begonnen" for a replay. Use
the existing status-line space previously occupied by the sheet number.
The category keeps its own two-line block. Preserve the sheet identity and
the best value in accessible text.

Read normalized performance from the existing model. Never-solved entries,
missing rating evidence and invalid/error progress do not acquire a rating
display, including a row of three empty stars. Valid older saves use their
validated values; no new scoring, inference or migration belongs here.

Stars fit inside the existing fixed text block in both card arrangements.
At the same viewport and UI scale, adding them must not change outer card or
wrapper width/height, column capacity, the side/stacked fit boundary, image area
or hit targets. No extra block height, clipped category/status, smaller
existing text/image or increased minimum card width is allowed to make space.
Check all three rating values and replay statuses at UI100/UI125 and on both
sides of the narrow layout boundary.
