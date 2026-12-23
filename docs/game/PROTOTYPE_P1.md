# P1 · Spiel-, Eingabe- und Speichervertrag

## Kompatibilität der v1-Speicherwege

Der bisherige v1-Kontopfad verwendet picross-account-save/v1 mit format,
definition_id, definition_revision, width, height, baseline, cells, history,
cursor, undo_used, completed und view. Die Baseline enthält genau cells,
undo_used und completed. Beide Raster müssen zur eigenen Definition passen.
Der vollständige Replay einschließlich Redozweig startet bei der Baseline.
Identischer Fortschritt erhält lokale Ansicht und History. Die Übernahme
eines anderen Fortschritts setzt den Cursor auf null und die History auf
eine leere Liste. Der zugehörige alte Gastpfad verwendet das geschlossene Schema 1.
Protokoll und Kontopfade stehen in [SAVE_SYNC](SAVE_SYNC.md).

## Isolierter Fortschrittsraum (KAMP-A)

Die folgenden v2-Formen beschreiben den isolierten A-Datenweg.
Ein ausdrücklich geöffneter Raum speichert unter `p1/accounts/<Serverhash>/<Konto>/spaces/<Raum>`
oder `p1/guest-spaces/<Raum>`. Fortsetzen-Metadaten gehören zum selben Raum. Schreibvorgänge und
Empfangsoperationen binden die Sitzungen eines solchen Raums an genau das geöffnete
Profil und die aktuelle lokale Slotgeneration.
Das lokale Format heißt `picross-account-save/v2` bzw. `picross-save/v2`.
Beide besitzen genau die zwölf Felder des obigen Kontosaves und zusätzlich
`progress_space`, `attempt` und `performance`. Die Empfangsbasis eines neuen
Versuchs enthält das leere Raster. History und Ansicht bleiben lokal.

`attempt` enthält die UUIDv4 `id` und die ganzzahlige `help_count`
von 0 bis 9007199254740991. Wenn ein Abschluss erfasst wurde, belegt das
zusätzliche `completion_help_count` den Hilfenzähler bei diesem Abschluss.
Der Wert bleibt bei Undo erhalten und darf `help_count` nicht überschreiten.
Ältere Fassungen mit beiden Pflichtfeldern liefern Abschlussbelege aus
`completed=true` und `help_count`. `performance` enthält genau
`ever_solved` und `best_stars` (0 bis 3). Gelöst entspricht einer positiven
Bestwertung. Eine gegen die Definition geprüfte Lösung verdient bei null,
einer oder mehr Hilfen drei, zwei bzw. einen Stern.

Ein neuer Versuch bekommt eine neue UUID, einen leeren History-/Redo-Verlauf
und null Hilfen. Verdiente Bestleistungen und bereits verdiente Bilder bleiben
erhalten. Im Kontoprofil bleibt die lokale Wertung eines noch nicht abgeglichenen
Abschlusses dem Versuch zugeordnet. Eine Serverquittung kann dessen Wertung
aufgrund bereits bekannter Hilfen korrigieren. Wiederaufnahme, Backup und
neue Versuche verwenden den abgeglichenen Wert und erhalten gültige
Bestleistungen aus anderen Versuchen.

`consume_help` sichert eine Hilfe und die optionalen Zelländerungen in derselben
Slottransaktion. Erst `locally_confirmed(ticket)` gibt den Inhalt zur Anzeige frei.
Ein Schreibfehler liefert 0. Bei ausstehender Browserbestätigung gehört ein
Retry zum vorhandenen Ticket. Die Netzübertragung folgt den Sammelanlässen.
Der normale Buchstart öffnet `precampaign-v1` mit v3. Die Bestleistung des neuen Raums beginnt beim ersten Öffnen bei null.

## 1. Geltung, Auftrag und Quellen

Dieses Dokument besitzt logische Zellbearbeitung, Undo/Redo, lösungsunabhängige
Hinweiserkennung, Abschluss und lokale Rätselspeicherung. Die Regeln im aktuellen
Git-Stand sind der Fachvertrag. Technische Lieferung, Review und persönliche
Abnahme werden separat am konkreten Head im zuständigen Issue/PR nachgewiesen.

| Fachbereich | Maßgebliche Quelle |
| --- | --- |
| Aktueller Produktumfang | [PRODUCT_DEFINITION](../project/PRODUCT_DEFINITION.md) |
| Geplante Kampagne, Hilfen, Sterne und dauerhafter Fortschritt | [CAMPAIGN](CAMPAIGN.md) |
| Registrierte Inhalte, Runtime und Adapter | [CATEGORIES](CATEGORIES.md), [ZA1_ADAPTER](../production/ZA1_ADAPTER.md) |
| Fenster-/UI-Auswahl | [DISPLAY_SETTINGS](DISPLAY_SETTINGS.md) |
| Vollsichtstrategie / Hinweisgeometrie | [VS1_DECISION](VS1_DECISION.md), [CLUE_TYPOGRAPHY](CLUE_TYPOGRAPHY.md) |
| Hinweisdrag, Overlay und Cursorlinien | [CLUE_INTERACTION](CLUE_INTERACTION.md) |
| Sichtbare Hinweiszustände | [CLUE_STATUS](CLUE_STATUS.md) |
| Zellrandverhalten, Längenzähler und temporäres Lineal | [CELL_DRAG](CELL_DRAG.md) |
| Raster-/Zellzeichnung, Miniatur und Effekte | [UI_DRAWING_STYLE](UI_DRAWING_STYLE.md), [CELL_RENDERING](CELL_RENDERING.md) |
| UI-Schrift und Controls / Sidebar | [HAND_DRAWN_UI](HAND_DRAWN_UI.md), [SL65_IMPLEMENTATION](SIDEBAR.md) |
| Buchnavigation und Informationsbesuche | [BOOK_INTEGRATION](BOOK_INTEGRATION.md) |
| Katalogkarten, Filter / Sortierung | [CATALOG_PRESENTATION](CATALOG_PRESENTATION.md), [CATALOG_SORTING](CATALOG_SORTING.md) |
| Namens-/Kategoriepflege und Revisionswechsel | [PUZZLE_EDITOR](../tools/PUZZLE_EDITOR.md) |
| Bildproduktion und Motivtreue | [PUZZLE_QUALITY](../production/PUZZLE_QUALITY.md), [REVEAL_TRANSPARENCY](../production/REVEAL_TRANSPARENCY.md) |
| Browserpersistenz | [WEB_HOSTING](../operations/WEB_HOSTING.md) |

## 2. Bestätigte Entscheidungen und Referenzumgebung

Die bisherigen D-Kennungen bleiben für vorhandene Verweise erhalten. Ihre
heutige Autorität steht in der folgenden Zuordnung; ersetzte Zwischenstände
werden nicht als zusätzliche Regeln weitergeführt.

| Kennung | Aktiver Fachvertrag |
| --- | --- |
| D-01 | Technikbindung in §7; Webgrenzen im Webvertrag. |
| D-02 | Spielumfang in §3 und Produktdefinition. |
| D-03A, D-03B | Elastische Vorschau und eingefrorener Gestenmodus in §5.1. |
| D-04 | Abschluss ohne Auskreuzpflicht in §5.4. |
| D-05 | Historisch gemeldete Referenzhardware; tatsächliche Prüfmetadaten am Lieferhead erfassen. |
| D-06 | P1-Eingabegrenze in §5.3. |
| D-07, D-21 | Native Fensterwahl ausschließlich in DISPLAY_SETTINGS. |
| D-08, D-24, D-26 | Sichtbare Zelltrennung, Füllfläche und X-Clipping in UI_DRAWING_STYLE/CELL_RENDERING. |
| D-09, D-15 | Zustandsabhängige Setz-/Rücknahmetabelle in §5.1. |
| D-10 | Abschlussdarstellung in §5.4; Motivtreue in den Produktionsquellen. |
| D-11, D-12, D-18 | Unnummerierte vollständige farbige Zahlen in §5.2; Typografie/Overlay in den Hinweisquellen. |
| D-13 | Monotone fitbegrenzte Zoomstufen in §5.2. |
| D-14 | Durch D-18 ersetzt; keine A–D-Option. |
| D-16, D-17, D-19, D-20, D-23 | Hinweisgeometrie/-interaktion in CLUE_TYPOGRAPHY/CLUE_INTERACTION; semantische Fortsetzung in §5.2/§6. |
| D-22 | Historischer F-02-Assetauftrag; kein aktueller Inhaltsbestand oder Produktionsgate. |
| D-25 | Cursorlinien in CLUE_INTERACTION. |
| D-27 | Längenzähler in CELL_DRAG. |
| D-28 | Durch reguläre Vollsicht in §5.2 abgelöst. |
| D-29, D-30, D-31, D-32 | Zeichensprache, statische Vorschau und Zellanimationen in UI_DRAWING_STYLE. |
| D-33 | Historische Chalkboard-/26-/18-Auswahl; heutige Geometrie ausschließlich in CLUE_TYPOGRAPHY. |

Bildschirmauflösung, reale Clientfläche, Betriebssystemskalierung und UI-Skala
sind getrennte Prüfwerte. Fehlende Metadaten werden nicht aus Screenshotmaßen
oder früheren Nutzerangaben abgeleitet.

## 3. Ziel, Umfang und Nichtziele

### 3.1 Enthalten

Der Spieler öffnet registrierte Rätsel, bearbeitet ihre Zellen, kann wirksame
Aktionen rückgängig machen bzw. wiederholen und nach Unterbrechung fortsetzen.
Die Arbeitsansicht enthält direkt zugeordnete Hinweise, eigene Vorschau und
fitbegrenzten Rasterzoom. Ein korrekter vollständiger Treffer schaltet Motivname
und Ergebnisbild frei. Katalog- und Produktumfang haben die Quellen aus §1.

### 3.2 Hilfen und Wertung im freien Katalog

KAMP-B gibt jedem Versuch drei Fehlerprüfungen und drei Feldaufdeckungen.
Ein Abschluss verdient je nach Gesamtverbrauch drei, zwei oder einen Stern.
Die beste Wertung und der verdiente Bildzugang überdauern einen neuen Versuch.
Kapitel und Kampagnenfreischaltungen folgen dem [Kampagnenvertrag](CAMPAIGN.md).

### 3.3 Gestaltung und Spoilergrenze

Vor dem ersten gültigen Abschluss dieses Blatts erscheinen weder Motivname noch fertiges Motivbild oder
verräterischer Platzhalter. Eigene Miniaturen zeigen unverfälschte Füllungen
inklusive möglicher Fehler nach UI_DRAWING_STYLE. Gestaltung und Buchkomposition
folgen ihren Fachquellen. Mocks sind Stilreferenzen, keine gültigen Rätseldaten
oder vorweggenommenen Produktabnahmen.

## 4. Testdaten und Datenvertrag

Der reguläre Katalog und Export enthalten registrierte Workflow-Rätsel.
Historische F-01–F-09-Piloten sind kein aktiver Katalogbestand. Allgemeine
Regressionen verwenden isolierte synthetische Definitionen; ausgewählte aktuelle
Fälle und Größenlimits stehen in den Produktions-/CI-Verträgen.

Definition und Spielerstand bleiben getrennt; P1-intern JSON, keine Datenbank.
Die Definition bindet stabile ID/Revision, Dimensionen, Palette mit stabilen
Farbkennungen, Lösungsmatrix, vollständige Zeilen-/Spaltenhinweise sowie erst
nach Abschluss sichtbare Motivdaten. Interne Indizes sind nullbasiert von
oben/links; sichtbare Koordinaten einsbasiert.

Zellen sind `unbekannt`, `leer` oder `gefüllt(Farbkennung)`. Farbindizes sind
unabhängig von Darstellungsfarben. Hinweise sind aus der Lösung reproduzierbar:
gleiche Farben benötigen Abstand, verschiedene dürfen direkt angrenzen.
Gespeicherte Hinweise werden gegen ihre Ableitung geprüft. Dimensionen,
Matrixform, Wertebereiche, Versionen und Farbverweise werden validiert;
Leerlinien werden eindeutig dargestellt. Exakte Runtimeformate, Versionsleser
und Registrierung gehören zu CATEGORIES/ZA1_ADAPTER.

Abschlussressourcen dürfen eine andere Auflösung als das Raster haben.
Format/Version, gültige lokale Bilddaten und Definitionsbindung werden geprüft;
Motivtreue folgt dem Produktionsvertrag. Fehlende oder defekte Ressourcen
werden nicht durch ein fremdes Bild ersetzt. Schema, Loader, Validator,
Export und zugehörige Dokumentation müssen bei Vertragsänderungen konsistent bleiben.

## 5. Interaktionsvertrag

### 5.1 Werkzeuge, direkte Umwandlung und Strichgrenzen

Beim normalen Werkzeug bestimmt die Maustaste zusammen mit dem **bestätigten Startzellzustand** einmalig den Aktionsmodus:

Bewertung immer aus dem ursprünglichen Zellsnapshot; gefüllt ist eine Kategorie unabhängig von der Farb-ID.

| Start / Taste | Unbekannte Zelle | X | Füllung |
| --- | --- | --- | --- |
| Unbekannt / links | Aktive Farbe | Geschützt | Geschützt |
| Unbekannt / rechts | X | Geschützt | Geschützt |
| X / links | Aktive Farbe | Aktive Farbe | Geschützt |
| X / rechts | Unverändert | Unbekannt | Geschützt |
| Gefüllt / links | Unverändert | Geschützt | Unbekannt, auch andere Farben |
| Gefüllt / rechts | X | Geschützt | X, auch andere Farben |

Einzelklicks sind Gesten der Länge eins; bewusste X↔Füllung-Umwandlung bleibt
möglich. Vorhandene Füllungen werden links nicht direkt umgefärbt. Startzustand,
Taste, Modus und aktive Farbe bleiben auch bei Rückzug und G1-Achsenneuwahl fest.

Der explizite Radierer bleibt als Universalwerkzeug: links setzt alle vorhandenen Markierungen auf unbekannt. Rechts folgt weiterhin der Leer-/Leerrücknahme-Regel. Das Hand-Werkzeug entfällt mit VS2. Werkzeug, Aktionsmodus und Setzfarbe bleiben bis zum Ende der Geste eingefroren; keine Neuerkennung pro überfahrener Zelle und kein wiederholtes Umschalten beim Rückwärtsziehen.

Die erste eindeutige Bewegung in eine andere Zelle verriegelt horizontal oder vertikal. Bei diagonalem Gleichstand bleibt nur die Startzelle in der Vorschau, bis eine Richtung dominiert. Trifft die aktive Zellgeste die tatsächliche Startzelle wieder, verkürzt sich die Vorschau auf diese Zelle und die Achse wird ohne Loslassen freigegeben. Die nächste eindeutige Bewegung wählt sie erneut; dies kann innerhalb derselben Geste mehrfach geschehen. Sonst bleibt die Achse fest und der Strich gerade. Eingabesprünge erfassen alle Zwischenzellen des aktuellen Abschnitts, schalten die Achse aber ohne gelieferten Startzelltreffer nicht frei. Ein nur auf die Achse projizierter Endpunkt am Start genügt ebenfalls nicht.

Die elastische Vorschau wird aus dem bestätigten Zustand am Gestenbeginn und dem aktuellen geraden Abschnitt berechnet. Zurückziehen verkürzt auch Rücknahmestriche; außerhalb des Abschnitts erscheint der unveränderte Ausgangszustand wieder. Eine Startüberquerung ohne tatsächlichen Treffer bleibt auf derselben Achse; nach einem Treffer ist eine neue Achsenwahl möglich. Ursprung, Modus, Werkzeug und Setzfarbe bleiben dabei eingefroren. Loslassen übernimmt nur wirksame Änderungen atomar. Beispiel 5→12→9 bearbeitet nur 5–9 nach dem eingefrorenen Modus. Keine Abschlussprüfung aus der Vorschau.

Statische Zielvorschau, zellweiser Vorrang und Effekte nach dem Commit folgen
[ZS-D06–D09](UI_DRAWING_STYLE.md). Modell, History, Abschlussprüfung und Save
werden sofort aktualisiert und warten nicht auf die Darstellung.

Längenzähler, unbegrenzte relative Pointerposition, Begrenzung an der Rasterkante,
Außen-Up und Abbruch folgen [CELL_DRAG](CELL_DRAG.md). Ein regulärer Wechsel
verwirft die Vorschau vor späterem Speichern. Während einer Zellgeste gibt es
kein Zoom, Pan, Scrollen oder Hinweisdrag; Werkzeug-/Farbwechsel gelten frühestens
für die nächste Geste.

Das freigegebene temporäre Lineal ist eine von Zellstrichen getrennte,
rein geometrische Messgeste gemäß [LI](CELL_DRAG.md#li--temporäres-lineal-im-rätselraster)
mit eigenem Eingabebesitz. Kein Commit, Undo, Save oder Werkzeugwechsel.
Liefer-/Abnahmestand: [#929 / LI-A](https://github.com/venomenon328/picross/issues/929#li-a).

Während einer linken/rechten Zellgeste bricht das Down der jeweils anderen Taste
die gesamte Vorschau samt Zähler ab, auch außerhalb des Boards innerhalb des
Fensters. Beide zugehörigen Ups werden ohne Commit verbraucht. Erst nach Loslassen
beider Tasten darf ein frisches Down eine neue Geste starten. Down/Bewegung bei
noch gehaltener Taste bleiben gesperrt. Escape/Fokusverlust dürfen weder
Phantom-Commit noch hängende Sperre erzeugen. Ein falsches Up ohne vorheriges
Gegentasten-Down beendet die Geste nicht.

Ein wirksamer Strich ist ein Undo-Schritt; Redo stellt exakt wieder her. Neue wirksame Änderung nach Undo verwirft den Redo-Zweig; No-ops nicht. Navigation ist keine Zellaktion. Direktes Neutralisieren wird als normale Bearbeitungsaktion rückgängig machbar, ruft nicht heimlich Undo auf und löscht kein bestehendes Undo-verwendet-Merkmal. Keine Wertungsentscheidung daraus ableiten.

### 5.2 Fenster, Zoom, Hinweise und Miniatur

Der Start zeigt den Katalog. Fenster-/Bildschirmmodus, Clientpresets und
UI100/125 folgen DISPLAY_SETTINGS. Fenstergröße, UI-Skala und gewünschter
Rasterzoom sind getrennte Größen.

Rasteransicht G ist der Sitzungsdefault; Gesamtansicht V zeigt alle Hinweise.
Die benannte Wahl steht ausschließlich in den Einstellungen und wird nicht als
Rätselsavewert eingeführt. Die gemeinsame Font-/Slot-/Fitberechnung und
G-Mindestgarantie stehen in CLUE_TYPOGRAPHY.

Jeder angebotene Zoom hält das vollständige Raster samt Außenrahmen sichtbar.
Mausrad und Plus/Minus sind monoton und stoppen am aktuellen Fit. Der gültige
gespeicherte Zoomwunsch verwendet
`12/14/16/18/20/22/24/26/28/30/32/34/36/40/44/48/54/60/66/72`.
Die tatsächliche Zellgröße ist `min(Wunsch, Fit)`; berechneter Fit darf zwischen
oder unter diesen Stufen liegen. Eine größere freie Fläche vergrößert die Zellen
nicht über den gespeicherten Wunsch. Es gibt keine reguläre Einpassen-/Arbeitsgrößen-
Aktion, Handsteuerung oder Raster-/Miniaturpan. Bei nicht bedienbarer Geometrie
bleiben Optionen und Rückweg erreichbar; keine Zell-/Historymutation durch Layout.

Hinweise gehören zu ganzen Zeilen/Spalten und werden nicht zusätzlich laufend
nummeriert. Sie zeigen vollständige einzeilige Zahlen in der Rätselfarbe;
mehrstellige Zahlen bleiben horizontal. Keine A–D-Suffixe, gestapelten Ziffern,
Kompaktkästchen oder Umschaltoption. Interne Farb-IDs bleiben erhalten.
Darstellung, Marker, unabhängiger Drag, geometrischer Snap, Vollhinweis-Overlay
und Cursorlinien folgen CLUE_TYPOGRAPHY/CLUE_INTERACTION.

Jede konkrete Zeile und Spalte besitzt eine eigene bestätigte semantische
Leseposition. Temporärer Drag wird erst beim gültigen Drop bestätigt; Abbruch
behält den vorherigen Anker. Vollanzeige erhält Rand-/Mittelanker auch beim
Speichern und Neustart; erneutes Verengen rekonstruiert sie. Zoom, Resize und
UI-Skala bewahren den gelesenen Bereich soweit möglich und begrenzen danach
für die gültige Geometrie. Zielblattwechsel stellt dessen eigene Anker wieder
her; bestätigter Reset initialisiert nur dieses Blatt neu. Ein Informationsbesuch
oder wirkungsloser Raster-/Miniaturpanversuch setzt keinen Hinweisanker zurück.
Hinweisnavigation ändert weder Zellen, History, Undo-Merkmal noch Abschluss.

**H1 / [Issue #19](https://github.com/venomenon328/picross/issues/19):** Die optionale,
standardmäßig aktive Erfüllungsmarkierung analysiert ausschließlich vollständige
Linienwerte und deren geordnete Längen-/Farbhinweise. Unbekannt bleibt offen, X ist
leer, eine Füllung legt die Farbe fest. Gleichfarbige Nachbarblöcke benötigen Abstand,
verschiedenfarbige dürfen angrenzen. Ein Hinweis ist genau dann erfüllt, wenn es
mindestens eine kompatible vollständige Linienbelegung gibt, sein Block in allen
solchen Belegungen dasselbe Intervall hat und dieses bereits vollständig in der
richtigen Farbe gesetzt ist. Eindeutig erzwungene, aber noch unbekannte Zellen genügen
nicht. Die Zustände sind OPEN (offen), FILLED (eindeutig vollständig gesetzt) und
CLOSED (zusätzlich beidseitig abgegrenzt). Ihre Darstellung gehört zu
[CLUE_STATUS](CLUE_STATUS.md).
Ein mehrdeutiger Mittelblock bei `3 3` bleibt auch
mit Rand-X normal. Existiert keine kompatible Belegung, bleiben alle Hinweise
dieser Linie unmarkiert. Andere Linien werden unabhängig bewertet.

Keine Verwendung von Lösung, Reveal, Abschluss, Fehlerstatistik, Proof oder kreuzenden
Hinweisen; auch ein gegenüber der Lösung falsch platzierter, linienintern eindeutiger
Block wird markiert. Keine automatischen Zellen oder zusätzliche Widerspruchsanzeige.
Die Markierung folgt `visible_cells()` einschließlich elastischer Vorschau und wird
nach Rückzug, Abbruch, Commit, Undo/Redo, Blattwechsel, Reset, Restore und Recovery
frisch abgeleitet. Die nebenwirkungsfreie Analyse verwendet begrenzte dynamische
Programmierung statt vollständiger Enumeration. Ein Cache hält nur den letzten
Eingang jeder Linie; reine Geometrie-/Hover-/Panänderungen starten keine neue Suche.

Für das Auskreuzen muss jedes Ende unmittelbar an X, den tatsächlichen
Linienrand oder eine vorhandene Füllung mit anderer Farb-ID grenzen. Gemischte
Abgrenzungen sind erlaubt; der andere Farbblock muss nicht selbst vollständig sein.
Unbekannte Nachbarn, entfernte X und Ausschnittränder aus Zoom/Pan zählen nicht.
Die exakte widerspruchsfreie eindeutige Zuordnung bleibt für beide positiven
Zustände erforderlich; keine neue Farb-/Abstandsregel und keine Auskreuzpflicht
für den Rätselabschluss.

Der Schalter „Erfüllte Hinweise markieren“ gilt sitzungsweit für alle Blätter, bleibt
bei Album-/Blattwechsel und Reset erhalten und startet nach App-Neustart wieder an.
Aus zeigt alle Zahlen ohne Abschwächung/X, erneutes Einschalten den aktuellen Stand. Schalter und
Analyse erzeugen weder Rasteraktion noch History, `undo_used`, Save/Autosave oder
Abschluss und verändern keine semantische Leseposition. Flags und Option gehören
nicht zum Puzzle-Saveformat; Pflicht-Flush und Recovery bleiben unverändert.

Die passive Miniatur folgt ZS-D05 in UI_DRAWING_STYLE. Die Mauspalette zeigt
unbeschriftete Originalfarbfelder mit stabilen IDs; äußere Eckmarkierungen
kennzeichnen die Auswahl. Tooltip und zugänglicher Name nennen den angenäherten Farbnamen und die Ziffertaste. Farbwahl
aktiviert Füllen, auch nach Radierer. Auswahl, Fokus oder Leerzustand dürfen
keine zusätzliche Rätselfarbe vortäuschen; keine beliebigen Nutzerpaletten.

### 5.3 Alternative Eingaben außerhalb P1

D-06 bindet die reguläre Zellbearbeitung an die Maus. [SK-A](https://github.com/venomenon328/picross/issues/487#sk-a)
ergänzt auf der ungelösten Arbeitsseite die Farbwahl (vorhandene IDs 1–8), Füllen (F),
Radieren (R), Undo (Strg+Z) und Redo (Strg+Y oder Strg+Umschalt+Z). Jeder frische
Tastendruck wirkt einmal. Laufende Gesten, Hilfentransaktionen, Dialoge, Texteingaben,
Menüs und Buchübergänge behalten den Eingabebesitz. Strg+Linksklick übernimmt die
Farbe einer sichtbaren Hinweiszahl oder bestätigten eigenen Füllung und aktiviert Füllen;
auf einer Hinweiszahl genügt ein Rechts- oder Mittelklick ohne Zusatztaste. Tastatur-/Controllerbedienung
und das historische M-05 sind kein P1-Gate; spätere alternative Produkteingaben
bleiben davon unberührt. Escape bleibt der vereinbarte Abbruch einer Mausgeste.

### 5.4 Abschluss und detaillierteres Ergebnisbild

Die Ergänzungen zu Hintergrund, gelöster Buchöffnung und Dancing-Script-Motivname
aus [VIS-A / #728](https://github.com/venomenon328/picross/issues/728) sind
Bestandteil der regulären Buchpräsentation. Den Abnahmestand führt das Paket.

Nach einer übernommenen Aktion ist das Rätsel genau dann gelöst, wenn jede
Motivzelle in der richtigen Farbe gefüllt ist und jeder Lösungshintergrund
unbekannt oder leer markiert ist. Zusatzfüllung, fehlende/falsche Füllung oder
eine leer markierte Motivzelle verhindern den Abschluss. Vorher gibt es keine
Fehlermeldung, Prozent-richtig-Anzeige oder korrigierte Miniatur.

Die EA-Präsentation dauert insgesamt 2,15 s:

| Phase | Dauer | Darstellung |
| --- | ---: | --- |
| Arbeitsdarstellung ausblenden | 250 ms | Bestätigter Zustand bleibt logisch wirksam. |
| Füllungen zentrieren | 650 ms | Eigene bestätigte Füllungen unverzerrt und lückenlos darstellen. |
| Halten | 400 ms | Zentrierter Rasterstand. |
| Überblenden | 650 ms | Bestehendes freigegebenes farbiges Motivbild. |
| Name und Reset einblenden | 200 ms | Verdienter Motivname und bestätigbarer Reset. |

Der neutrale Titel „Blatt NN · W × H“ bleibt an derselben Stelle und nutzt die
HZ-Schriftrolle. Bild und Raster behalten unabhängig ihr Seitenverhältnis;
Name, Reset und Abschlussumschalter sind von Anfang an reserviert. Der Motivname
verwendet die eigene vergrößerte Dancing-Script-Rolle nach HZ.

Gelöste Blätter öffnen über die reguläre Buchanimation nach BOOK_INTEGRATION
in den stabilen Endzustand in Bildansicht, ohne Replay der Abschlusspräsentation.
Die zugelassene Hintergrundzeichnung bleibt während der Präsentation und in
beiden stabilen Ansichten gemäß PUZZLE_BACKGROUNDS sichtbar. Commit, History und
lokale Sicherung bleiben sofortig; Präsentation wird nicht gespeichert.
Fokusverlust, Resize und UI-Skalierung zeigen das stabile Ende. Navigation
beendet die Präsentation ohne verspätete Rückkehr. Keine Vergleichsüberschriften,
doppelten Motivnamen oder Prototyptexte. Motivtreue und Bildgestaltung stehen
in den Produktionsquellen; lokale Revealglättung in CATALOG_PRESENTATION.

Reset bindet beim Öffnen des Dialogs stabile ID und Ursprung. Aus der Endansicht
öffnet er nach Erfolg dasselbe leere Blatt; aus dem Katalog bleibt er im Katalog.
Fehler-/Recoverywege bleiben erreichbar.

AR-A ergänzt im stabilen Abschluss ein einzelnes rechteckiges **Bild | Raster**-
Control mit hellem Schieber; dunkle Bereiche sind schraffiert und Konturen
handgezeichnet. Es ist erst nach der Enthüllung bedienbar. Jeder neue Besuch
beginnt bei Bild. Refresh, Resize, UI-Skala, Fokusverlust und Resetabbruch
behalten die Auswahl innerhalb desselben Besuchs.

Raster zeigt ausschließlich bestätigte Spielerfüllungen in Originalpalette mit
statischem Atlasstift, normalen/Fünferlinien und Außenrand. X/unbekannter
Hintergrund bleiben leer; Hinweise, Werkzeuge und neue Zoom-/Panbedienung
entfallen. Beide Ansichten passen proportional und zentriert in denselben
Papierbereich. Umschalten ändert weder Spielzustand, History, Abschluss,
gespeicherte Ansicht noch Savebytes und startet keine Sicherung/Enthüllung.
Katalog-/Informationsnavigation und bestätigter Reset verwerfen diese transiente
Auswahl samt zusätzlichen Darstellungsdaten.

### Local solution replay (ZEITRAFFER-A)

[SolutionReplay](../../game/model/solution_replay.gd) provides the model for
optional playback. Call `capture(session, profile)` on the confirmed
solved attempt with its current owning AccountProfile. It returns a Snapshot
or null when the completion flag, solution, context or local prefix is invalid
or the cursor is zero. It reads only confirmed cells and the applied history
prefix. The received baseline, if present, must match the reconstructed prefix.

All Snapshot methods take the current session and profile. `metadata()` returns
the profile, space, puzzle, revision, attempt, width, height, position,
move_count and partial flag. `cells()` returns a fresh row-major integer array
(-1 unknown, 0 X, positive palette ID). Both return empty values when the
binding differs. `seek(target)`, `forward()` and `backward()` return bool.
Positions 0 through move_count represent the local basis through the confirmed
end. Invalid requests preserve the position. Each atomic move holds only its
changed indices and before/after values. The partial flag marks a received
basis with existing marks or an undo indication. Earlier device actions,
discarded branches and time intervals are outside the local history.

The snapshot owns all data and binds the active profile, session, attempt and
slot generation. Discard it when leaving the completion view or changing the
context. Capture and navigation have no session, scoring, time or storage
effects.

#### Playing the solution (ZEITRAFFER-B)

Offer replay beside Picture and Grid only on a stable solved page with a valid
local prefix, including a reopened page. Check availability on entry and
capture again on start. Show “From local progress” at entry and throughout
a partial replay. Render only snapshot cells with the final pencil frames,
including wrong fills and corrections. Use fills-only capture. Validate the
original history, map X to blank in the basis and both sides of each change,
and skip moves with no remaining changes. Hide replay if none remain.
The counter and timing refer to these visible moves. Use the caption
and star area for playback, restoring both on exit.

Start silently at 0. Budget 0.15 seconds per move, clamped to 2–15 seconds
including a 0.30 second lead and a 0.65 second final hold. Advance whole moves
per frame. Pause on focus or tab loss and on seeking. The slider and single
steps include both ends. A manual jump to the last move stays paused.
Refit on resize. Stop, Escape and automatic finish restore the selected view.
Drop replay before navigation captures and on context changes. Existing leave,
flush and retry routes retain ownership of saving.

## 6. Speicherung und Wiederaufnahme

Der Buchspieler öffnet `precampaign-v1` mit v3-Slots und Journal v5. Der Gast
speichert unter `user://p1/guest-spaces/v3/precampaign-v1/`, das Konto unter
`user://p1/accounts/<Serverhash>/<Konto>/spaces/v3/precampaign-v1/`.
Jeder Raum führt seine eigenen Slots in `saves/`, sein Journal und seinen
Fortsetzen-Merker. Der [Syncvertrag](SAVE_SYNC.md) beschreibt die übertragenen
Raster-, Versuchs- und Leistungsdaten. History, Cursor, Werkzeug, Farbe und
Ansicht bleiben lokal. Jeder geladene Stand wird gegen die Definition geprüft.

Beim Wiederöffnen erscheinen Karten und Fortsetzen erst nach Bestätigung
des aktiven Raums. Bis dahin gibt es weder Ersatzpartie noch Reset.
Die einmalige Bindung lädt dann auch History, Cursor und Bestleistung.
Ein nicht lesbares Journal sperrt den Bestand. Einzelne defekte Slots
durchlaufen erst nach der Freigabe die normale Schadens- und Backupprüfung.

WEB-1 ergänzt für den Browser die bestätigte IDBFS-Synchronisation, Einzeltab-
Schreibsperre und eigene Beenden-Aktion gemäß [Webvertrag](../operations/WEB_HOSTING.md).
Schema/Validierung/Recovery bleiben gleich. Browsergesteuertes Schließen kann
anders als die eigene Beenden-Aktion nicht universell blockiert werden; laufende
Sicherung, Fehleranzeige und das dokumentierte Verlustfenster gelten zusätzlich.
Der native Pflicht-Flush-/Close-Vertrag bleibt unverändert.

Der passive Gast-Altpfad `user://p1/saves/` enthält die aus gültigen registrierten Inhalts-IDs gebildeten Slots. Schema 1 speichert je Blatt Definitions-ID und -Revision, Dimensionen, bestätigte flache Zellmatrix, vollständige wirksame History samt Redo-Zweig/Cursor und bleibendem `undo_used`, Abschlussstatus, Rasterfokus in Zellkoordinaten, gewünschte gültige Arbeitszoomstufe und Einpassen-Flag (overview), aktive Farbe/Werkzeug sowie individuelle semantische `row_clue_reads` und `column_clue_reads`. Nicht gespeichert werden laufende Gesten, Lösung/Reveal, Wertung, Fehlerstatistik, UI-Skalierung, Fenstergeometrie, Miniaturrahmen oder konkrete Hinweis-Slot-Offsets.

Slotpfade entstehen nur für registrierte Schlüssel. Die Mitgliedschaft prüft eine Abfrage im schreibgeschützten Schlüssel-/ID-Index der geladenen Registry, ohne Listen- oder Zeilenkopie. Die geladene Registry ist versiegelt. Ein Austausch erfolgt nur durch Zuweisung, und die nächste Abfrage baut den Index einmal neu. Nach einem Ladefehler gilt der leere Stand. Definitions-ID und sichtbare Katalog-IDs ersetzen den Schlüssel nicht. Leere, fremde und pfadartige Schlüssel sowie unzulässige Suffixe erhalten keinen Pfad (#1192).

Vor Anwendung werden Schema, exakte Definition/Revision, Matrix/Palette, jede nichtleere atomare History-Aktion mit eindeutigen Indizes und gültigen Vor-/Nachwerten, das widerspruchsfreie Replay ab unbekanntem Raster einschließlich Redo, Cursor-Matrix-Gleichheit, `undo_used`, Abschluss und View vollständig geprüft. Unbekannte oder unpassende Daten werden weder teilweise geladen noch still migriert. Der Rasterfokus wird bei Resize gültig begrenzt; Hinweis-Offsets werden aus Rasterende, äußerem Anfang oder mittlerem Tokenfenster für die aktuelle Geometrie neu abgeleitet.

Erst nach vollständiger Format-, Zell-/History-/Cursor-, Abschluss- und
Viewvalidierung normalisiert die reguläre Anzeige `overview=false`, `hand→fill`
und Mittelpunkt statt Pan. `overview` muss vor dieser Normalisierung als gültiges
boolesches Feld vorhanden sein. Gültiger `requested_cell` bleibt erhalten;
Istmaß ist `min(Wunsch, Fit)`. Neue Saves schreiben
`overview=false`. Zellen, History/Redo, `undo_used`, Abschluss, Farbe, Radierer
und semantische Hinweisanker bleiben erhalten; Recovery erhält keine zusätzliche
Schreibfreigabe.

Der sichere automatische Neustart eindeutig zuordenbarer älterer Revisionen
ist ausschließlich in [PE §9.3](../tools/PUZZLE_EDITOR.md#93-sicherer-automatischer-save-neustart)
spezifiziert. Er gilt nur für die dort validierten eigenen alten Bytes und
Marker. Fehler, fremde/neue Revisionen, laufende Recovery und allgemeine
Präferenzen werden dadurch nicht still migriert oder gelöscht.

Jede wirksame bestätigte Zellaktion und Undo/Redo werden sofort gesichert; Werkzeug/Farbe ebenfalls. Reine Ansicht darf kurz gebündelt werden, wird aber vor Album, Blattwechsel, Beenden und regulärer Window-Close-Anforderung geflusht. Vorschau wird zuerst verworfen. Fehler erscheinen sichtbar und dürfen keinen gesicherten Stand vortäuschen.

Schreiben erfolgt als vollständige Tempfassung im selben Speicherroot mit Flush, Schließen und Rücklesevalidierung. Unter Windows bindet der vollständige SHA-256 der Rücklesung die geschriebenen Bytes an die vorab geparste und vollständig validierte Fassung. Dazu öffnet der Helfer den Lesehandle vor dem Schreiben und prüft beim Lesen die Dateiidentität für Temp und Primary, jeweils nach dem Schließen des Schreibhandles. Nur ein gültiges bisheriges Primary wird als genau eine gültige Backupfassung rotiert; erst danach ersetzt der Kandidat das Primary. Ein Abbruch lässt wenigstens die vorherige gültige Fassung ladbar. Ein verwaistes Tempfile wird nicht geladen. Gültiges Primary hat Vorrang; bei fehlendem/defektem Primary wird ein gültiges Backup sichtbar geladen. Defekte oder inkompatible Fassungen werden nicht still überschrieben; das bewusste Übernehmen eines gültigen Backups erlaubt wieder Speichern. Bei gültigem Primary und defektem Backup wird der Primärstand geladen; eine bestätigte Backup-Erneuerung erlaubt wieder Speichern. Ohne gültige Fassung erscheint ein Fehlerzustand. Im v3-Raum veröffentlicht der bestätigte neue Versuch einen frischen Snapshot mit erhaltener Bestleistung. Bei einem zulässigen Fehler-Slot sichert das Journal die betroffenen Bytes vor dem Neustart. Im Schema-1-Altpfad löscht ein bestätigter Reset die drei Slotdateien.

Prüfungen verwenden isolierte temporäre User-Daten; die aktuelle Prozessprüfung
steht im [nativen CI-Vertrag](../ci/CI_C_NATIVE_GROUPS.md). Ein fehlgeschlagener Pflicht-Flush blockiert Album, Blattwechsel, Beenden und Window-Close bis zu einem erfolgreichen Retry. Ein aus gültigem Backup geladener Stand bleibt auch bei fehlendem Primary bis zur bewussten Übernahme schreibgesperrt. Temporäre Hintdrag-Subslots, Hoverbänder und Strichzähler gehören nicht zum Save.
Im Album zeigt jedes ungelöste Blatt ausschließlich seine eigene gespeicherte
Spielerminiatur unter neutralem Blattnamen; ein bereits verdienter Bildzugang bleibt im v3-Raum auch bei Wiederholung erhalten.


## Player language preference

The running [player](../../game/ui/main.gd) owns one typed
[language](../../game/model/language_preference.gd) across view rebuilds,
navigation and guest/account switches. It loads before building the UI, after
[storage attachment on web](../operations/WEB_HOSTING.md#language-persistence).
It is independent of puzzle slots, progress spaces, sync and other settings.

- `available()` returns a copy of the explicitly released IDs. Require `de`
  and accept additional exact [target IDs](../tools/I18N_MODEL.md#wire-contract).
  Ignore invalid IDs. Without the required base, use German only. The released IDs are
  `de`, `en-GB`, `en-US` and `es-ES` plus [registered additions](../tools/I18N_MODEL.md#bundled-text). Drafts, labels, list order and system locale have no effect.
- Honor an explicit v1 choice, including German from an older installation.
  Read legacy `en` as `en-GB` when available. Without a valid choice, start in `en-GB` (German if unavailable).
  An earlier implicit default creates no preference. Never migrate or write on load. German remains the fallback
  for individual resources. The [selector](DISPLAY_SETTINGS.md#anz-d03--einstellungsseite-vorschau-persistenz) uses this same preference.
- `choose(locale)` returns acceptance. Reject unavailable IDs without side effects.
  Even choosing the implicit default explicitly records the choice.
  `active` changes immediately and emits `language_changed(locale)` once per
  actual change, including on write failure. Reselection and `retry()` never
  repeat the notification.
- `confirmed` holds the last confirmed ID, `pending` the latest unsaved ID and
  `error` the storage message. Empty strings mean none. Retry targets the latest
  choice. A failed native write is retried on exit and blocks exit if still pending.

`user://p1/language-preference.txt` contains exactly two ASCII lines with
final LF, `picross-language-v1` then the locale ID, at most 64 bytes total.
Loading ignores missing, malformed, oversized, unknown-version and unavailable
choices without writing. Flush, close and verify the sibling `.tmp` before
replacement. Rotate a valid record to `.bak` first and restore it if replacement
fails. Only a missing primary permits reading the backup after interruption.
Never load the temporary file.

## K-B: unabhängiger Fortsetzen-Merker

[Paketentscheidung #485](https://github.com/venomenon328/picross/issues/485#issuecomment-6705799391).
`recent-puzzle.json` im aktiven Raum (im alten Gastprofil `user://p1/recent-puzzle.json`) enthält höchstens 1024 UTF-8-Bytes mit genau
`format: picross-recent-puzzle-v1`, kanonischer `id` und positiver ganzzahliger
`revision` der Sessiondefinition. Keine Zeit-/Verlaufsliste und keine Savemigration.
Fehlende, doppelte, unbekannte, übergroße oder beschädigte Daten werden ohne
Ladeschreibvorgang ignoriert. Sichtbare Registry-ID, Definitionsrevision und normal
validierter begonnener, nicht abgeschlossener Slot müssen zusammenpassen; Redo-only
zählt als begonnen. Der Start bleibt immer der Katalog.

Nur wirksame abgeschlossene Zellaktion oder echte Undo-/Redo-Änderung setzt nach
validiertem erfolgreichem Save den Merker. Der Bearbeitungsanlass bleibt bei Savefehler
für den ausdrücklichen Retry erhalten. Navigation, Werkzeuge, Vorschau, Abbruch,
No-op und reine Ansichtssicherung markieren nicht. Abschluss/Reset eines anderen
Rätsels überschreibt den Merker nicht. Eine fehlgeschlagene Abschluss-Sicherung
behauptet keinen dauerhaften Abschluss; beim Neustart gilt der validierte Diskstand.
Metadatenfehler erhalten alte gültige Bytes und einen separaten nichtmodalen Retry.

Ein vollständiger Geschwister-Temp wird geflusht, geschlossen und strikt zurückgelesen.
Der [Windows-Publisher](../../game/model/windows_publisher.gd) startet beim Spielstart
und bedient auch den Fortsetzen-Merker über seine private Pipe. Der Austausch
verwendet MoveFileExW mit REPLACE_EXISTING und WRITE_THROUGH im selben Verzeichnis.
Der Helfer prüft den offenen Auftragskanal unter dem gemeinsamen Windows-Mutex.
Das Löschen vergleicht die Merkerbytes unter derselben Sperre.
Die Pfadprüfung liest die Windows-Dateiattribute für Ziel und Vorfahren bei jedem
Zugriff erneut. POSIX/Web verwenden Rename. Ein identischer gültiger Merker
überspringt den Austausch. Fehler beim Merker zeigt der Katalog separat an.
Verzeichnisse, Links, ungültige Pfade und fremde Dateinamen werden zurückgewiesen.

Fehlendes, gesperrtes oder ausgefallenes PowerShell blockiert die normale
Windows-Gastsicherung nicht. Der SaveStore validiert in diesem Fall den
geschlossenen Temp über Godot und rotiert danach einmal. Ist die Rotation
bereits abgeschlossen, vergleicht der SaveStore bei ausgefallener Antwort die
Primarybytes mit der vollständig validierten Fassung. Ein fehlgeschlagener
Vergleich bleibt ein Savefehler. Der Merker meldet seinen Fehler separat und
behält seinen Retry.

## Campaign foundation (KAMP-C)

Package: [#935](https://github.com/venomenon328/picross/issues/935#issuecomment-7996090047).
Rules: [CAMPAIGN](CAMPAIGN.md). The foundation stays dormant without the test mode. The regular player
loads no campaign data, offers no campaign and creates no choice file.

| Part | Responsibility |
| --- | --- |
| [`campaign.json`](../../game/data/campaign.json) | Only source, currently without chapters |
| [`campaign_data.gd`](../../game/model/campaign_data.gd) | Closed reader. Rejects an invalid file as a whole and names chapter, puzzle and rule |
| [`campaign_access.gd`](../../game/model/campaign_access.gd) | Pure access model without file or network access |
| [`campaign_choices.gd`](../../game/model/campaign_choices.gd) | Local record of the first arm per junction and the first bonus chapter |
| [`campaign_data.py`](../../tools/campaign_data.py) | Same form and rules, plus planning IDs, derived miles of drafts and released chapters |

The [campaign test mode](CAMPAIGN_MAP.md#isolated-test-mode) (KAMP-D) is the
only caller. It runs in its own guest profile:

| Part | Responsibility |
| --- | --- |
| [`campaign_test_mode.gd`](../../game/model/campaign_test_mode.gd) | Launch parameter, refusal and profile root |
| [`campaign.gd`](../../game/book/campaign.gd) | Current chapter, access, newly opened nodes and choices for the open book |
| [`campaign_map.gd`](../../game/ui/campaign_map.gd), [`campaign_node.gd`](../../game/ui/campaign_node.gd), [`campaign_tip.gd`](../../game/ui/campaign_tip.gd) | Map page, node and tooltip |
| [`campaign-example.json`](../../game/data/campaign-example.json) | Two example routes while the source has no chapters |

Before changing the file, run
`python tools/campaign_data.py check --base <commit>`. The base is the state
players already have. Without `--base` the promise for released chapters is not
checked. Deviations from the start configuration are printed as notes.

`AccountProfile.open_campaign_choices` is the only entry to the record. Until a
campaign caller binds it, the profile neither reads nor writes choices. Then
`campaign-choices.json` lies beside the recent marker of the active space:

- A choice follows only from a locally confirmed version. If several entries of
  a junction are solved and none is recorded, the choice stays unknown.
- The write uses the marker's publication path under the profile lock and its
  own confirmation ticket, on the web its own IDBFS transaction.
- A failure keeps the choice in memory. It is tried again with the next
  confirmed version or the next binding and never blocks saving or playing.
- An unreadable file counts as absent. Its first copy stays as
  `campaign-choices.invalid`. A file that cannot be inspected is not replaced.

The record never enters slots, journal, marker or synchronization.

## 7. Technikbindung und Prüfweg

### 7.1 P1-Technik

Projektpfad ist `game/`; Godot Standard mit typisiertem GDScript und passenden
Standard-Exportvorlagen. Konkrete Version, offizielle Archive und Hashprüfungen
stehen in [P1_PREFLIGHT](../ci/TOOLCHAIN.md). Kein ungeprüftes `latest`, keine globale
Installation oder eingecheckte Enginearchive.

Raster-/Aktionsmodell, Ansichtskoordinaten und Speicherung bleiben getrennt
testbar. The Windows and web players use the same [language preference](#player-language-preference)
and [bundled translations](../tools/I18N_MODEL.md#bundled-text).

### 7.2 Ausführbarer Befehlsvertrag

`godot` bezeichnet den gebundenen Standard-Editor, unter Windows dessen
Konsolenprogramm. Isolierte Umgebung und Bedienung stehen in
[game/README](../../game/README.md). Der Paketplan wählt die benötigten Module.

```sh
godot --version
godot --headless --path game --import
godot --headless --path game --script res://tests/run_tests.gd
godot --headless --path game --script res://tests/run_tests.gd -- --suite=time
godot --path game
godot --headless --path game --export-debug "P1 Windows x86_64" build/windows/picross-p1.exe
```

Der Testrunner führt vereinbarte Logikprüfungen aus, gibt Anzahl/Ergebnis aus und endet bei Fehler mit Fehlerstatus. Import-, Start- und Exportfehler sind Fehlschläge. Begrenzte Laufzeiten; isolierter Speicher bei Tests/Smoke. Technischen Start-Smoke und reale GUI-Erprobung trennen.

Für einen vollständigen Spieler die Bauwerkzeuge verwenden. Die obigen Godot-Befehle setzen ein isoliertes Projekt mit bereits vorbereiteten [Motivtexten](../tools/I18N_MODEL.md#building-and-checking-earned-info) und Hintergrunddaten voraus. Der native Bau prüft beide Sprachdateien im exportierten PCK.

Exportpreset exakt `P1 Windows x86_64`; vorher passende Templates und `game/build/windows/` anlegen. Exportpfad relativ zum Godot-Projekt. ZIP mit allen Startdateien, Anleitung und Commitkennung; keine Godot-Installation beim Nutzer voraussetzen. Keine Signaturzertifikate, Releases oder Änderung von Windows-Schutzfunktionen beauftragt.

`tools/p1_product.py` bietet die [nativen Gruppen](../ci/CI_C_NATIVE_GROUPS.md) für Import,
Godot-Tests, Negativpfad, Save-Roundtrip, Start und Export. Lokal mit `--groups`
gezielt wählen; ohne Auswahl bleibt der vollständige Umfang aktiv. Package CI
startet nur die im Paketplan gewählten Module. Ihr obligatorischer Windowsbau ist
keine automatische Auswahl aller nativen Export-/Funktionsprüfungen. Die alte
[p1-product.yml](../../.github/workflows/p1-product.yml) ist nur manuell/wiederverwendbar.
`preflight` nach tatsächlichem Toolchain-/Harnessbedarf auswählen.
Aktuelle Ergebnisse werden am konkreten Head/Basisstand im PR gebunden.

## 8. Akzeptanz und Abnahme

### 8.1 Automatisiert durch Implementierer / CI

Die A-Kennungen bleiben als fachliche Zuordnung erhalten. Der
[Paketvertrag](../ci/CI_WORKFLOW_V2.md) und [native Modulvertrag](../ci/CI_C_NATIVE_GROUPS.md)
bestimmen tatsächliche Auswahl, kurze Historyroute und aktuelle Erfolgsgates.
Historische Vollmatrizen oder 500-Aktionen-Läufe sind keine Dauerpflicht.

| ID | Fachliche Prüfeigenschaft |
| --- | --- |
| A-01 | Strikte Definitions-/Hinweis-/Ressourcenvalidierung nach §4 und Produktionsverträgen. |
| A-02 | Setzen, Neutralisieren, Radieren, Achsenwahl, Rückzug, Grenzen, Abbruch und No-op nach §5.1. |
| A-03 | Atomarer Strich, exaktes Undo/Redo und korrekte Verzweigung nach §5.1. |
| A-04 | Gemeinsame Zeichen-/Hit-Geometrie, Vollsicht und individuelle Hinweisanker nach §5.2. |
| A-05 | Vollständige Saveprüfung, Wiederaufnahme und Recovery nach §6. |
| A-06 | Eigene unkorrigierte Miniatur, Spoilergrenze und exakter Abschluss nach §3.3/§5.4. |
| A-07 | Gebundener Import, Start/Exit und Export nach §7. |

### 8.2 Manuelle Prüfungen am gelieferten Commit/Artefakt

Reale Bedienung, Lesbarkeit und Windows-Grafikverhalten benötigen tatsächliche
Beobachtung. Headless- oder Dokumenttests ersetzen diese nicht. Protokolle nennen
Commit/Artefakt, Betriebssystem, Eingaben, Client-/Bildschirmmaße, reale Skalierung,
Szenario und Ergebnis. Keine erfundenen Metadaten oder allgemeine FPS-Zusage.

### 8.3 Gate-Zeitpunkte und historische Mausproben

M-01–M-07 und frühere Paketgates beschreiben ihre ursprünglichen Lieferungen.
Deren Nachweise und Änderungen stehen in den jeweiligen Issues/PRs; sie werden
nicht durch einen Dokumentationscommit neu erfüllt oder als offen behauptet.
Aktuelle Arbeit folgt dem gegenwärtigen Auftrag und Paketplan.

## Herkunft und Nachweise

Fachentscheidungen und tatsächliche Review-/Abnahmeergebnisse: [#5](https://github.com/venomenon328/picross/issues/5), [#8](https://github.com/venomenon328/picross/issues/8), [#12](https://github.com/venomenon328/picross/issues/12), [#19](https://github.com/venomenon328/picross/issues/19), [#48](https://github.com/venomenon328/picross/issues/48), [#170](https://github.com/venomenon328/picross/issues/170), [#485](https://github.com/venomenon328/picross/issues/485) und [#486](https://github.com/venomenon328/picross/issues/486).
Der [historische Dokumentstand](https://github.com/venomenon328/picross/blob/6fe91a08a4d073547df43c6aebbe8ead4c45ae0f/docs/PROTOTYPE_P1.md)
erhält frühere Lieferchronologie und ersetzte Regeln. Er ist keine zusätzliche
Normquelle oder dauerhafte Prüfpflicht. Aktuelle Prüfungen folgen dem
[Paketvertrag](../ci/CI_WORKFLOW_V2.md) und dem jeweils betroffenen Modul.

## Katalogprofile für Abschlussbilder

Runtime v9 prüft beim Start die deklarierten Maße, Profilpfade und Ressourcenexistenz ohne Texturdekodierung. Eine gelöste Katalogkarte lädt nach der Sessionfreigabe ein Profil. Abschluss und erneutes Öffnen eines gelösten Blatts laden das Original. Fehlende oder inkonsistente Bindungen ergeben einen Katalogfehler. Saveformat und frühere Runtime-Lesepfade bleiben erhalten.

## Vorkampagnenversuche

Der normale Buchstart öffnet den Raum `precampaign-v1`. Gast und Konto besitzen
je einen eigenen Ordner unter `guest-spaces/v3/<Raum>` bzw. `spaces/v3/<Raum>`.
Bestehende Einstellungen und die Kontoidentität gelten weiter. Ein neuer Versuch
erhält eine neue UUID, ein leeres Raster und drei Einsätze je Hilfetyp.
Ein bestätigter Abschluss bewahrt Bild, Motivname und beste Sternwertung.

`picross-save/v3` und `picross-account-save/v3` verwenden den bisherigen
Raster-, History-, Ansichts- und Basisvertrag. Der typisierte Versuch und das
Journal v5 folgen dem [Syncvertrag](SAVE_SYNC.md). Ein Hilfeergebnis wird erst
nach der zum lokalen Slot gehörenden Speicherquittung freigegeben.

## Active attempt time in memory

[ZEIT-MODELL-A](https://github.com/venomenon328/picross/issues/1178#issuecomment-7817291799)
is opt-in. After creating or loading the game state, call `Session.bind_time(profile,
origin, clock, state)` once per attempt UUID. Use `AccountProfile.time_profile()`
for a bound session. A successful UUID change closes and detaches the old timer.
The session retains its results across attempts.

- `FRESH` waits for a deliberate action. `LEGACY_STARTED` measures only the remaining
  work with unknown start. `LEGACY_SOLVED` stays closed without a time or new record.
  Only `RESUME` takes a checkpoint. All begin paused.
- The page sets `timing.set_playable(true)` only on a fully usable sheet, toggles
  independent reasons with `set_blocked` and sends deliberate actions to `activity`
  ([attempt time events](#attempt-time-events)). Confirmed edits also signal activity. A first reveal starts the
  attempt on successful local confirmation even if focus has since moved away.
  Active time accrues only while the sheet is playable and all blockers are clear.
  Viewing, pointer motion and evaluation alone never start timing. The default clock uses
  monotonic milliseconds for duration and Unix seconds for calendar dates.
- `checkpoint()` copies an open attempt's binding (profile, space, puzzle, revision,
  attempt), `started` and `incomplete` flags, nonnegative integer `active_ms` and
  nullable integer `start_unix`. Only measured starts have a date. Unstarted time
  is zero. `restore` validates before replacement and requires renewed playability.
  After start or import only an identical state is accepted.
- `time_records()` copies the first completion per measured attempt. Each keeps
  binding, duration, coverage, start, `end_unix`, `first_solution` from the prior
  best, and `stars`, `checks`, `reveals` from the effective frozen help set.
  Account corrections can revise that result in place. Time never awards stars.

### Local time archive

[ZEIT-ARCHIV-A](https://github.com/venomenon328/picross/issues/1178#issuecomment-7818905508)
adds a separate, opt-in byte round trip. Load and validate the game first.
Call `Session.import_time(profile, bytes, clock)` with the independently known
profile and the matching generation. Pass `null` for absence (`ERR_FILE_NOT_FOUND`).
The caller must establish the origin before calling `bind_time`. For an isolated
v5 profile use the [read-only preview](#previewing-a-v5-attempt). Empty or malformed bytes, incompatible versions, foreign identities
and inconsistent results return `ERR_INVALID_DATA`. Never silently replace a bad
archive with a fresh clock. `export_time()` returns a new `PackedByteArray` or
empty bytes on failure, including when no timer is bound.

The closed JSON object has exactly `format` (`picross-time-archive/v1`),
`binding`, `status`, `checkpoint` and `records`. Use the exact compact UTF-8
encoding from Godot `JSON.stringify` with sorted keys, no BOM or trailing newline.
Integers use decimal digits only, from 0 through 9007199254740991. Check the
original spelling after normalization to catch duplicate keys and rounded numbers.
All bindings have exactly the following fields.

| Field | Rule |
| --- | --- |
| `profile` | Caller identity, 1–256 ASCII letters, digits or `_.:/-`, starting with a letter, digit or underscore |
| `space` | Loaded progress space, initial lowercase ASCII letter followed by up to 47 lowercase letters, digits or hyphens |
| `puzzle`, `revision` | Loaded ID (1–128 ASCII letters, digits, underscores or hyphens) and positive integer grid revision |
| `attempt` | Canonical lowercase UUIDv4, current in the outer binding and checkpoint, unique per record |

| `status` | `checkpoint` | Record for current UUID |
| --- | --- | --- |
| `open` | Full checkpoint as above, including both boolean flags | None. An unstarted clock requires no confirmed work. |
| `measured` | null | Exactly one. Both help counts must match the frozen completion set. |
| `unknown` | null | None. A prior unmeasured completion has no duration. |

`records` is an array of all measured completions for this profile, space and
puzzle, up to the archive's own revision. A record of an earlier raster keeps
its own smaller `revision` and never names the archive's attempt. Each object contains exactly `binding`, boolean
`first_solution` and `incomplete`, integer `active_ms`, `start_unix` (integer,
null exactly when incomplete), integer `end_unix`, `checks`, `reveals` and
`stars`. The two counts have a safe sum and determine stars via
`Protocol.stars_for`. Preserve zero durations and the original first-solution
flag regardless of order, current best or a backwards calendar jump.

Frozen completion survives undo. A prior best alone leaves a replay open.
Import validates the entire document before attaching the clock and records
together. An identical retry is a no-op. A divergent live replacement or
conflicting retained history returns `ERR_ALREADY_IN_USE`. Open clocks resume
only after renewed playability. Closed clocks stay closed, with result
corrections still possible for the current measured UUID. A new attempt
retains records and needs a new binding.

### Previewing a v5 attempt

On an idle isolated guest or synthetic account, call
`AccountProfile.preview_legacy_time(definition, clock)` with one registered current
sheet. See [source checks and statuses](SAVE_SYNC.md#read-only-v5-time-preview).
Only `ready` carries a result. To replay it independently, construct a new
`Session(definition)`, apply `SaveStore.apply(result.data, session)`, then call
`session.import_time(profile.time_profile(), result.archive, clock)`. The preview
already checks this round trip. It grants no profile write binding.

`origin` uses the session's own completion and work checks in order.

- `LEGACY_SOLVED` preserves an unknown time, even after undo or a completion
  with zero helps. No checkpoint or record is invented on replay.
- `LEGACY_STARTED` includes cells, undo, redo-only history or charged help.
  The paused checkpoint starts with zero **measured remainder**, unknown start
  and permanent `incomplete`. Counting resumes only when playable and unblocked.
- `FRESH` waits for deliberate activity. Prior best stars, view settings, the
  recent marker and file dates prove no work. Unsaved interactions are unknowable.

### Migrating an isolated guest

Use [TimeMigration](../../game/model/time_migration.gd) only in a
disposable native test environment. Override `AccountProfile._profile_base()`
with `user://migration-test-<name>` (lowercase ASCII letters, digits and hyphens).
Open the idle guest with `open_guest("precampaign-v1")`, then call
`TimeMigration.new().migrate(profile)`. No player root is eligible.
Opening a profile never invokes this operation. Damaged, changed and removed
sheets migrate too, see the [stock table](SAVE_SYNC.md#zeit-bestand-b--raster-changes-and-real-stocks).

Only `migrated` confirms the whole profile. Discard the old instance and open a
new one with `open_guest("precampaign-v1", false, null, true)` in the same root.
Use the normal timed load and save APIs. Each file independently follows the
[preview origins](#previewing-a-v5-attempt). A previous best never starts a fresh
attempt or supplies a time for an old solution. See the [failure and retry
rules](SAVE_SYNC.md#isolated-guest-migration) before retrying.

### Prepared local time files

[ZEIT-SPEICHER-A](https://github.com/venomenon328/picross/issues/1178#issuecomment-7819655670)
adds an opt-in [file store](../../game/model/time_archive_store.gd) for
`precampaign-v1`. Construct it with `new(root, profile)` using the open
guest or account profile and its exact space root. Supply a session owned
by that profile, the independently assigned positive local generation and
the complete v3 Primary bytes, including the final LF used by
`AccountProfile._change_slot`. The store validates the bytes with
`AccountSaveStore`, checks the session snapshot including local view and
frozen help, and uses `AccountProfile.time_profile()` for identity.

- `prepare(session, generation, primary)` returns `{error}` on failure.
  Success returns `{error: OK, reference}`. The only reference fields are
  `format` (`picross-time-ref/v1`), `binding` (the exact archive binding above),
  `generation` (integer 1 through 9007199254740991), `primary_sha256` and
  `archive_sha256` (64 lowercase hex digits each, over the complete respective
  byte arrays). The journal must reject duplicate keys when decoding JSON.
- Under `time-archives/`, the filename is the lowercase SHA-256 of compact,
  sorted UTF-8 JSON of the reference with integer generation and revision,
  followed by `.json`. Files contain unmodified v1 archive bytes. Flush,
  close and verify the unique temporary file, publish without replacement,
  then verify the target. An existing target must match byte for byte.
- `restore(session, generation, primary, reference, clock)` checks the
  reference, reads only that target and verifies its hash before calling
  `Session.import_time`. The clock is optional. A null reference returns
  `ERR_DOES_NOT_EXIST`, a missing target `ERR_FILE_NOT_FOUND`, empty or
  hash-mismatched bytes `ERR_FILE_CORRUPT`, and invalid context, reference
  or archive `ERR_INVALID_DATA`. A live conflict returns `ERR_ALREADY_IN_USE`.
  Path and I/O errors also fail without installing any state. No fallback,
  legacy classification or selection by age occurs.

Preparation never commits a generation. In [isolated v6 sessions](SAVE_SYNC.md#transaction-and-recovery),
successful saves and cleanup from a fresh start leave one time file for
Primary and one for Backup when present, per sheet. Each archive still
contains every measured completion through its generation. Its byte size
can grow. Interruptions and failed cleanup can leave additional files.
Reopening preserves them. Orphan handling and storage limits remain open
before activation.

`AccountProfile.last_time_cleanup_failure()` returns an empty dictionary
until a cleanup fails, then a copy of the latest failure on this instance
(`id` for the sheet, `local` for the confirmed generation and `error` for
the Godot error code). This diagnostic calls for no save or ticket retry.

### Saving and resuming timed test sessions

[Journal v6](SAVE_SYNC.md#local-time-journal-v6) is opt-in. Use an isolated
user directory and the ordinary guest or account space paths. On a fresh
sheet call `new_session(definition)`, then bind a fresh clock with
`bind_time(profile.time_profile(), Timing.Origin.FRESH, clock)`. For an
existing slot, `new_session(definition, {}, clock)` restores the clock with
the game. The clock parameter defaults to the system clock. In this mode
the profile always reads under lock, even if passed a cached projection.
The page load is the one exception: `load_slot(definition)` reads and validates
each slot file once, and `bound_session(definition, result, clock)` takes the
session of exactly that result in the same step without a second read. The
statuses, the `backup_invalid` finding and all checks are the same on both ways.

- `save(session, view)` takes the final view for the v3 snapshot and archive
  check. It requires the owning profile instance, current sheet generation,
  same attempt and bound clock. A positive result is a generation. Wait for
  `locally_confirmed(generation)` before using it. Retry a failed confirmation
  with `retry_local()`. A zero result signals a failed save.
- Call `new_attempt(session)` only after explicit confirmation. Finish the
  gesture, save any changes (including the current view, a solution or undo)
  and wait for local confirmation first. The live game and completion records
  must match the confirmed Primary. Extra thinking time on an open attempt
  can be discarded. A missing clock, foreign owner, stale generation,
  recovered Backup or outstanding confirmation blocks the switch.
- A zero result leaves the caller's session intact. Resolve any storage
  block before trying again. For a positive generation, suspend interaction
  until `locally_confirmed(generation)`. On failure use `retry_local()` for
  that publication. Only the matching success replaces the attempt in the
  same session. The new UUID starts with an empty grid and history, full
  help stocks and a paused, unstarted clock at zero using the same clock
  source. Keep the best and all measured completions, including those
  followed by undo. An abandoned open attempt adds no record.
- Use `request_help(session, kind, index, confirmed)` on the current bound
  session outside gestures. A check needs an entry. For a reveal pass the
  chosen unknown filled cell, even on a fresh sheet without a Primary.
  The [campaign rules](CAMPAIGN.md#4-campaign-03--zwei-gleich-bepreiste-hilfen)
  govern eligibility, stock and scoring. Unsaved play goes into the same
  snapshot. A check adds no move. Undo reverses the revealed cell and keeps
  the charge and any frozen completion, including after another help.
- A positive return reserves a generation. Suspend input and keep forwarding
  playability and independent blockers. The first successful reservation
  confirmation dates the action, including a possible first start and finish.
  Waiting adds no duration. A first action that solves takes zero milliseconds.
  Only the [final confirmation](SAVE_SYNC.md#timed-help-confirmation) releases
  the live session and calls `confirmed(generation)` once if supplied. This can
  happen before return. Read check results or show feedback only then.
- Zero means rejection or synchronous abort. On `local_failed()` retry the
  outstanding confirmation with `retry_local()`. A safe asynchronous write
  abort returns to `flush_confirmed()` without the help callback or a confirmed
  generation. Discard that reservation before requesting another action.
  A blocked profile requires recovery. Never change the session while waiting.
- `load_slot` uses normal slot selection. The [open](SAVE_SYNC.md#settling-sheets-at-the-open)
  has already started a sheet of a changed raster anew. Its first load returns
  `fresh` with `revision_reset` and the bound session.
  A valid Primary wins. A missing or invalid Primary can yield a read-only
  `recovered` Backup. Each uses its own exact bytes, reference and generation.
  A higher profile best survives even when the Backup predates the completion.
  Open clocks start paused. Completed attempts retain their frozen result.
- A missing or damaged **selected archive** gives `status = time_error` and
  `time_error` with the store's error code. A mismatched game and journal
  also prevents a usable session. `new_session` returns null on failure.
  Never expose a partially restored session, start a replacement clock or
  choose an older game because of an archive error.
- A zero result from an interrupted save, help publication or attempt switch
  blocks the instance. Discard it and reopen the profile. Reopening cancels an
  unchanged pre-state, finishes an installed target and
  [resumes an interrupted rotation](SAVE_SYNC.md#transaction-and-recovery)
  only from fully proven files. The finished generation then needs its own
  local confirmation like any regularly installed target. Otherwise opening
  fails and leaves every file unchanged.

### Coordinating timed saves

Use [TimeSaving](../../game/model/time_saving.gd) only for the isolated v6
sessions above. Keep one writer alive per profile. After fresh clock binding
or confirmed Primary load, call `bind(profile, session)`. A recovered Backup
is read-only. Keep the final view in `session.view_state`.

1. Set playability, blockers and activity on `session.timing`. Call `poll()`
   regularly, including during uninterrupted thinking. `due()` is an optional
   in-memory check for work ready to publish. Viewing alone creates no slot.
2. Finish or cancel gestures first. Call `save()` for each committed change,
   including undo, and immediately on first completion. Use this instead of
   direct profile saves while bound. Polling also detects a frozen completion.
3. Call `interrupt(reason)` to block the clock before flushing. Use `flush()`
   to repeat the check while paused. Wait for `CONFIRMED` or an untouched
   `IDLE` before leaving. Clear each blocker independently and restore
   playability only when fully usable. Resuming needs no save.
4. Keep polling pending work. `status()` only observes. `CONFIRMED` covers
   the required publication, even while a new partial interval accumulates.
   `PENDING` includes unresolved gestures, tickets and queued work. On
   `FAILED` use explicit `retry()`. A storage block returns `BLOCKED`.
   `STALE` means the binding cannot be used.
5. Use the profile help and attempt APIs above between writes. Respect
   their input suspension and confirmation rules. Poll after help to
   reconcile a pending pause. After a confirmed attempt change, call
   `detach()` and bind again. For sheet or profile changes first interrupt,
   wait and detach the old writer.

The [confirmation boundary](SAVE_SYNC.md#periodic-local-publication)
determines the possible loss window. The page uses this coordinator as
described in [book save coordination](#book-save-coordination). The player
still opens v5. Account migration, other slot mutations, real browser
confirmation, transport and final account attribution remain separate work.

### Attempt time events

[ZEIT-EREIGNIS-A](https://github.com/venomenon328/picross/issues/1178#issuecomment-7828036523)
maps the real page onto the bound clock of the active session through
[AttemptTimeEvents](../../game/ui/attempt_time_events.gd). It owns no time,
counter, pause button or display. A session without a clock (the v5 player)
receives no call, and no slot, journal or marker byte changes.

| Page event | Clock |
| --- | --- |
| Cell edit, including undo and redo | `activity(CELL)` in the model, as before |
| Colour choice (palette, number key, colour pick) | `activity(COLOR)` |
| Player zoom step (wheel, minus, plus) that changes the step | `activity(ZOOM)` |
| Ruler press accepted on the grid | `activity(RULER)` |
| Press that takes a scrollable clue line for navigation | `activity(CLUE)` |
| Help used in the puzzle | The existing help path (`confirmed_help`) |
| Worksheet shown and settled after the book motion and its release barrier | `set_playable(true)`; otherwise `false` |
| Catalog visible | `CATALOG` |
| Information page, help or settings section | `PLAYER_HELP` or `SETTINGS` |
| Book motion pending or running | `TRANSITION` |
| Application focus lost | `FOCUS` |
| Native window minimized | `MINIMIZED` |
| Browser tab hidden (lifecycle callback; cleared once `document.hidden` is false) | `HIDDEN` |
| Quit attempt in progress (`quit_after_flush`, `leave_app`) | `CLOSED`, cleared if the quit is refused or fails |
| Another sheet becomes active | `SHEET` and not playable on the previous session |
| `rebind_profile` | `PROFILE` and not playable on the previous session |

- The page derives these reasons from its visible state on every event and on
  every frame. Only changes are sent, so model reasons such as `HELP_PENDING`
  stay untouched. Reasons are raised before others are released. Several
  reasons therefore resume only together.
- A new session receives only the page reasons that still hold. A replaced
  clock of the same session, such as a new attempt, receives the full current
  state. Returning to an earlier session replaces all of its reasons.
- Opening, the book motion, viewing, hover and pointer motion, restoring the
  view on load and layout or scale zoom send no activity. An action before
  playability or under any reason starts nothing. A long input pause on the
  active sheet does not pause.
- Opening player help is a pause, not a help use. Tool changes (fill, erase),
  scrolling and the miniature are not starting actions.
- Completion stops the clock in the model. The ending, viewing and reopening a
  solved sheet do not count. Undo and redo never change elapsed time.
- Limits: the native frame hook detects minimizing within one frame; the
  headless display server never reports it. The browser mapping is fixed here
  and in code only; its proof belongs to the web confirmation. Starting v6 in
  the player is separate work.
- Ownership (ZEIT-BUCHSICHERUNG-A, review note ZE-O1): this mapping alone sets
  and clears the page reasons, including `CLOSED`, `SHEET` and `PROFILE`. The
  page never calls `TimeSaving.interrupt()`, so a refused quit clears exactly
  its own `CLOSED`. `HELP_PENDING` stays with the help model.

### Book save coordination

[ZEIT-BUCHSICHERUNG-A](https://github.com/venomenon328/picross/issues/1178#issuecomment-7838540864)
connects [TimeSaving](../../game/model/time_saving.gd) to the real book. It
applies only to an explicitly bound isolated v6 guest or synthetic v6 account
in `precampaign-v1`. The player still starts v5; a v5 profile gets no writer
and keeps its save, journal and marker behaviour.

- **Clocks.** When the page loads the profile it gives each fresh sheet one
  `FRESH` clock from its clock source (`time_clock`, the system clock unless a
  test injects one). Loaded sheets keep the clock restored with their slot.
  Binding and viewing write nothing.
- **One writer.** The page holds one writer for the active profile, bound to
  the current session and its attempt. A recovered Backup, an error slot, a
  foreign session or a sheet without a clock gets none. A previous binding is
  given up only after `detach()` succeeds, that is after its own publication
  is confirmed. After a confirmed attempt change the stale writer is replaced
  by a fresh binding; no due time carries over to another UUID, sheet or
  profile.
- **Polling.** Every frame and every page event map the page state first and
  then poll: `poll()` while the clock counts, `flush()` while it is paused. A
  due publication first takes the final view and drops a deferred view save it
  covers. Without due work this is in-memory only. Gestures are never saved;
  the writer waits until they end.
- **Saves.** Committed edits, undo, redo, tool and deferred view saves and the
  first completion call `save()` on the same writer, never the profile
  directly. A completion, also by help or after undo, freezes the record and is
  published at once. Only a real edit moves the resume marker, once, after the
  writer reports `CONFIRMED`. Time alone leaves rating, catalog status, the
  account queue and prepared requests unchanged.
- **Navigation order.** Catalog, information sections, sheet switch, card
  reset or new attempt, profile switch and both quit paths: (1) the page
  reasons stop the clock (`CLOSED` for quit, otherwise a `TRANSITION` held
  while flushing), (2) gestures end or are discarded as before, (3) a pending
  view save or the writer's `flush()` runs. The navigation proceeds only on
  `CONFIRMED` or an untouched `IDLE`. `PENDING` and `FAILED` refuse it without
  waiting and without queueing a later transition. The page then releases its
  own stop; every other reason stays, and the clock counts again only on a
  usable sheet. Exception: if the boundary itself published the time and is
  refused with `PENDING` (on the web the outstanding IDBFS callback), the page
  keeps its stop. It also keeps it when a repetition during that hold is
  refused with `PENDING` again. The stop ends with the next gesture, edit or
  player action on the sheet, a failure, or a changed binding, not with the
  confirmation. A repeated attempt then finds no change and passes once
  confirmed. Releasing the stop at once would let every repetition publish
  again and wait again. A refusal for older pending work releases the stop as
  above. In the book, this stop applies in addition to the motion's own
  `TRANSITION`. Further reasons and repeated flushes without change add no
  generation. A first start is saved even at 0 ms. `BLOCKED` and `STALE`
  publish and confirm nothing; such a profile needs reopening as above, so the
  page does not trap the player on it.
- **Focus, minimizing, hidden tab.** The reason applies at once and the paused
  state is flushed in the same event or frame. Pending work is served while
  the clock is paused. Background confirmation lets thinking time continue.
  The web lifecycle flush is no navigation: it releases its own stop even
  when its publication is `PENDING`, so the clock counts again without input
  once the tab is visible.
- **Failures.** A rejected write shows the existing save error; the existing
  retry action or the next navigation attempt calls `retry()`. A negative
  ticket is retried with `retry_local()` on the same generation. There is no
  retry per frame. Late, duplicate or foreign replies are ignored by the
  ticket check and never trigger a navigation or touch a new attempt.
- **Help and attempts.** A help request needs a writer without queued work and
  uses its own tickets; the confirmed help becomes the new basis. A new
  attempt first flushes the current sheet. For another sheet's catalog card
  the one writer moves to that sheet for the switch and returns to the active
  sheet once the switch is confirmed.
- **Profile switch.** The account switch refuses while a save is pending.
  When `rebind_profile` is called anyway, the old sessions pause with
  `PROFILE`, the old writer flushes and, if it cannot detach yet, keeps
  serving only its outstanding ticket before it is released. The new profile
  binds its own writer.

The loss window of [periodic local publication](SAVE_SYNC.md#periodic-local-publication)
applies unchanged. Productive v6 activation, account migration, repair,
orphans and storage limits stay separate work.

### Synchronizing timed test sessions

[ZEIT-SYNC-B](SAVE_SYNC.md#zeit-sync-b--attempt-time-over-v4) syncs v6
accounts over v4 in the explicit time test mode only (native launch argument
`--picross-time-test=<name>`, web URL parameter `picross-time-test=<name>`).
It opens an isolated profile root, accepts only synthetic `timetest` accounts
and leaves the player on v5.

- Every confirmed save of an account session queues the absolute time of its
  generation with the progress. A device adds only the time it measured
  itself, on top of the time it adopted.
- `accept_record(session, record, clock)` adopts another device's progress,
  time and booked completions into a new local generation. It requires the
  current bound session outside gestures, no pending work for that sheet and
  no outstanding confirmation. A positive start returns true; the session
  changes only after the generation's local confirmation. The writer becomes
  stale and the page binds a new one. The adopted clock stays paused until
  the page makes it playable again (Z2). A completion booked by the service
  replaces the local result for that attempt.
- `confirm_equal(session, record)` drops a pending upload only for equal
  progress and equal time.
- After a migration, a time repair or device recovery the device's own time
  does not start from the service's state. `held_times()` lists the entries
  that wait for it and `settle_time(id, record, session)` settles one sheet
  with the service's v4 record, in the open session too. Rules:
  [time basis before the first upload](SAVE_SYNC.md#time-basis-before-the-first-upload).
- Conflicts show the affected version as before; each version carries its
  own time. An older service without v4 keeps the work locally pending.
- [ZEIT-HÄRTUNG-B](SAVE_SYNC.md#zeit-härtung-b--hardening-the-time-test-profile)
  migrates v5 guests and accounts of the test root before the v6 open, removes
  proven orphans only at confirmed opens, and makes repairs and device recovery
  work for v6. Release exports ignore the test switches.
- [ZEIT-BESTAND-B](SAVE_SYNC.md#zeit-bestand-b--raster-changes-and-real-stocks)
  handles changed rasters and removed puzzles on v6 and migrates every stock
  that v5 opens.
