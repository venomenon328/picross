# Kampagne: Kapitel, Hilfen, Sterne und Fortschritt

## 1. Geltung und Zuständigkeit

- **Dokument-ID:** `CAMPAIGN`.
- **Status:** beschlossene Produktausrichtung; Zahlen in der Startkonfiguration sind eine zu erprobende Planungs- und Balancingbasis.
- **Zuständig für:** Kapitelstruktur, Hilfen und Wertung, Freischaltungen, dauerhaften Fortschritt und den einmaligen Übergang aus dem freien Entwicklungskatalog.
- **Produktkern und Grenzen:** [Produktdefinition](../project/PRODUCT_DEFINITION.md).
- **Gestalterische Richtung:** [Gestaltungskonzept](../project/DESIGN_CONCEPT.md).
- **Aktuelle Spiel-/Speicherverträge:** [P1](PROTOTYPE_P1.md) und [Kontosynchronisierung](SAVE_SYNC.md). Ihre bestehenden Formate sind kein Nachweis, dass die hier beschriebenen Erweiterungen bereits implementiert sind.
- **Paketfolge, konkrete Schnittstellen und Lieferstand:** [KAMP #935](https://github.com/venomenon328/picross/issues/935) und seine PRs. Dieses Dokument ist kein Implementierungs-, Test- oder Abnahmenachweis.

Diese Datei ist die einzige fachliche Quelle für die Kampagnenregeln. Sie ersetzt
die frühere fehlerbasierte Wertung mit Undo-Ausschluss, getrennte unterstützte
Spielmodi und die Pflichtbelohnung für perfekte Lösungen aller regulären Rätsel
einer Sammlung. Allgemeine Spiel- und Produktionsregeln werden hier nicht kopiert.

## 2. CAMPAIGN-01 · Kapitel und Inhaltsstruktur

Die Kampagne ist eine Weltreise durch geografisch beziehungsweise kulturell
zusammenhängende Kapitel. Innerhalb einer Region sorgen unterschiedliche Motive
und Kategorien für Abwechslung, etwa Natur, Tiere, Essen, Architektur oder
Alltagsgegenstände. Kapitel sind keine einzelnen Motivkategorien.

Die Planungsbasis umfasst **15 geografische Kapitel und zwei Bonuskapitel** mit
jeweils ungefähr 30 Rätseln, insgesamt **510 Rätsel**. Süd- und Osteuropa werden
getrennt geführt. Das bisherige Orientierungsziel von 400–500 Rätseln wird bei
unveränderter Kapitelgröße geringfügig überschritten; die endgültige Gesamtmenge
bleibt Teil der Erprobung. Der Korridor von 12–15 geografischen Kapiteln und ein
bis zwei Bonuskapiteln bleibt erhalten. Fantasy und Science Fiction beziehungsweise Alienwelten bilden
die beiden vorgesehenen Bonusthemen. Konkrete Regionen, ihre Reihenfolge,
Motivlisten und die endgültige Verteilung werden redaktionell ausgearbeitet.

Für jedes Kapitel sind dauerhaft stabile Kapitelkennung, Art und Reihenfolge
sowie die zugeordneten stabilen Rätsel-IDs eindeutig zu führen. Die Zuordnung
zu einem Kapitel und seiner Freischaltgruppe ist eine eigene Kampagnendefinition;
sie ersetzt weder die [Kategorie](CATEGORIES.md) noch die Schwierigkeitsbewertung
eines Rätsels. Ein Kampagnenrätsel gehört genau einem Kapitel und genau einer
Freischaltgruppe an. Mehrfachplatzierung darf keine mehrfachen Sterne erzeugen.

Jedes Kapitel enthält reguläre Rätsel und eine kleine Meisterauswahl. Innerhalb
der bereits offenen Auswahl entscheidet der Spieler selbst über die Reihenfolge.
Es gibt keine zusätzliche Pflichtreihenfolge einzelner Rätsel. Mono- und
Farbrätsel gehören über die Kampagne verteilt zum regulären Angebot.

## 3. CAMPAIGN-02 · Sterne und dauerhafte Bestleistung

Jeder gültige Rätselabschluss erhält **einen bis drei Sterne**. Die einzige
Wertungsgröße ist die Anzahl tatsächlich ausgeführter lösungsverratender Hilfen
im gesamten abgeschlossenen Versuch:

| Verwendungen beider Hilfsarten zusammen | Sterne für den Abschluss |
| --- | --- |
| 0 | 3 |
| 1 | 2 |
| 2 oder mehr | 1 |

Jeder Versuch beginnt mit drei Fehlerprüfungen und drei Feldaufdeckungen.
Ab der zweiten Verwendung sinkt die Wertung bei weiteren verfügbaren Hilfen nicht mehr. Ein erfolgreich gelöstes Rätsel erhält immer mindestens einen Stern.
Falsche Einträge, manuelle Korrekturen, Radieren, Undo/Redo, Pause und Lösungszeit
verändern die Wertung nicht. Lösungsunabhängige Bedienhilfen wie Zoom,
Hinweisnavigation oder Strichzähler verbrauchen keine Sterne. Die bestehenden
Abschlussbedingungen des Spielvertrags gelten weiterhin.

Es zählt dauerhaft **die beste abgeschlossene Wertung je Rätsel**, nicht die
Summe aller Durchgänge. Eine Verbesserung von einem auf drei Sterne erhöht den
Sternbestand um zwei. Eine gleich gute oder schlechtere Wiederholung verändert
ihn nicht. Ein noch nicht abgeschlossener Versuch liefert keine Sterne.

Ein neuer Versuch beginnt mit leerem Arbeitsraster und null Hilfeverwendungen.
Er erhält die frühere Bestleistung, das bereits verdiente Abschlussbild und
erlangte Freischaltungen. Wiederholen ist damit eine Möglichkeit zur Verbesserung,
kein Weg zum beliebigen Ansammeln zusätzlicher Sterne für dasselbe Rätsel.

Der Hilfenzähler gehört zum Versuch. Undo/Redo, Zurücknehmen einer vorgegebenen
Zelle, Speichern, regulärer Neustart der Anwendung und Fortsetzen auf einem
anderen Gerät setzen ihn nicht zurück. Ein neues leeres Raster und die Wiederaufnahme
eines bestehenden Versuchs müssen unterscheidbar sein. Aktueller Versuch,
Bestleistung und erlangte Zugänge dürfen nicht als derselbe Speicherzustand
behandelt werden.

Sterne werden **nicht ausgegeben**. Sie sind eine dauerhaft erreichte Leistung,
gegen die Freischaltschwellen geprüft werden. Kapitelsterne sind die Summe der
Beststerne der Rätsel dieses Kapitels; globale Sterne summieren die Beststerne
aller Kampagnenrätsel, einschließlich bereits zugänglicher Bonuskapitel.

## 4. CAMPAIGN-03 · Zwei gleich bepreiste Hilfen

Beide Hilfen kosten jeweils eine Verwendung im gemeinsamen Hilfenzähler. Ihre
unterschiedliche Informationsmenge führt nicht zu verschiedenen Sternkosten.
Die vierte Werkzeugreihe zeigt beide Restvorräte getrennt. Die Tooltips
beschreiben ausschließlich kurz die jeweilige Funktion, auch bei deaktiviertem
Button; sie nennen weder Vorrat noch Sterne, Wertung oder Kosten. Ein zusätzlicher
Bestätigungsdialog bei jedem Aufruf ist keine Voraussetzung.

### 4.1 Aktuellen Stand auf Fehler prüfen

Eine ausgeführte Prüfung vergleicht **alle aktuell bestätigten Zellangaben**
mit der Lösung und markiert die dabei falschen Einträge. Dazu gehören falsche
Füllungen, falsche Farben und fälschlich gesetzte Leermarkierungen. Unbekannte
Zellen und noch unbestätigte Eingabevorschauen gelten nicht als Fehler.
Die Prüfung korrigiert keine Zelle automatisch.

Auch eine Prüfung ohne gefundenen Fehler zählt als eine Hilfe: Die Bestätigung
des bisherigen Stands liefert ebenfalls Lösungswissen. Ein Aufruf ohne prüfbare
Einträge, ein Abbruch vor der Ausführung oder ein technischer Fehlschlag zählt
nicht. Erneutes Anzeigen desselben bereits ermittelten Ergebnisses ist keine
zweite Prüfung; eine ausdrücklich neu ausgeführte Prüfung zählt erneut.

Das Ergebnis ist eine Momentaufnahme. Es aktualisiert sich nach weiteren
Einträgen nicht automatisch und bildet keinen dauerhaften Live-Fehlermodus.
Das Entfernen oder Verändern einer Markierung nach einer Eingabe darf nicht
verraten, ob die Korrektur richtig war. Eine erneute Richtig-/Falsch-Auskunft
erfordert eine neue ausdrückliche Prüfung.

<a id="42-ein-ausgewähltes-feld-vorgeben"></a>

### 4.2 Reveal a random filled cell

Clicking **Feld aufdecken** immediately requests one reveal; there is no second
cell-selection click or persistent reveal tool mode. Eligible cells are exactly
those that are unknown in the confirmed player grid (`-1`) and filled in the
solution (`> 0`). Choose uniformly over these cells, without weighting by line
or color, and enter the solution's exact color. Existing fills and X marks,
including incorrect ones, are not eligible. The help never reveals an empty cell.

With no eligible cell the button is disabled and no use is consumed, even if
the puzzle is still unsolved. The existing allowance, pending-save and input
guards also apply. The compact tooltip is defined in
[HAND_DRAWN_UI](HAND_DRAWN_UI.md).

Select the target once for each new action and bind it to the existing durable
help transaction. Only the matching successful local confirmation releases the
cell, exactly one help use and the feedback below. A failed operation reveals
nothing and consumes nothing; retry continues the same target and operation.
The help use precedes any resulting completion evaluation. Undo removes the cell
entry without refunding the use; redo restores the same entry without another
use. A separately requested new help after undo consumes another use.

After confirmation, briefly highlight the revealed cell's grid row and column,
independently of pointer position and normal hover/gesture orientation. Reuse
the restrained transparent band style in [HN-D03](CLUE_INTERACTION.md#hn-d03-hervorhebung-aus-der-gültigen-kontextquelle),
without obscuring marks or doubling the intersection. Keep the bands for
**2 seconds in total**, fading gently during the final **0.5 seconds**.
This feedback does not own input: normal play, ruler, color pickup, zoom and
undo/redo remain available once the durable transaction has finished.
A later successful reveal replaces the previous feedback and restarts its time.

The effect is transient and belongs only to its confirmed session and attempt.
Leaving the work page, replacing the puzzle/profile/attempt, restoring state,
losing focus or entering completion clears it; reopening never replays it.
Completion starts immediately and does not wait for the effect. Geometry changes
keep any remaining feedback aligned with its cell. The cell-animation preference
does not disable this orientation feedback, and no new setting is introduced.
Fading updates only the transient feedback layer, without full cell/fit/clue
analysis; expiry leaves no redraw work caused by this effect.

The reveal supplies a correct entry, not an explanation of the logical solution.
No intelligent hint solver is required. Existing storage/sync formats, history,
allowances and star rules remain unchanged. As for error checking, disclosed
information and counted use must stay together across saving and synchronization;
there is no separate assisted play mode.

The approved follow-up [KAMP-REVEAL-A](https://github.com/venomenon328/picross/issues/1134#kamp-reveal-a)
records delivery and acceptance separately from this target contract.

## 5. CAMPAIGN-04 · Freischaltungen

### 5.1 Auswahl innerhalb eines Kapitels

Die folgende **Startkonfiguration** gilt gleichermaßen als Planungsbasis für
geografische und Bonuskapitel. Eine Schwelle öffnet ihre ganze Gruppe; die Werte
sind keine Kosten und werden nicht voneinander abgezogen.

| Gruppe | Anzahl | Voraussetzung im bereits geöffneten Kapitel |
| --- | --- | --- |
| Reguläre Startauswahl | 12 | Sofort verfügbar |
| Weitere reguläre Auswahl | 8 | Mindestens 8 Kapitelsterne |
| Anspruchsvollere reguläre Auswahl | 6 | Mindestens 24 Kapitelsterne |
| Erste Meisterauswahl | 2 | Mindestens 55 Kapitelsterne |
| Zweite Meisterauswahl | 2 | Mindestens 70 Kapitelsterne |

Damit hat ein Kapitel 26 reguläre und vier Meisterrätsel. Auch Meistersterne
zählen zum Kapitel- und Gesamtbestand. Die Meisterfreigaben müssen trotzdem
ohne vorherige Meisterabschlüsse erreichbar sein; in der Startkonfiguration
liefern die regulären Rätsel höchstens 78 Sterne.

Ausschließlich Ein-Stern-Abschlüsse öffnen in dieser Konfiguration 20 reguläre
Rätsel. Die übrigen sechs regulären Rätsel und die Meisterauswahl dürfen höhere
Leistungen verlangen. Es gibt keine Zusage, mit ausschließlich einem Stern alle
regulären Rätsel oder den vollständigen Katalog öffnen zu können.

### 5.2 Weiterreise zwischen geografischen Kapiteln

Das erste geografische Kapitel ist zu Beginn offen. Das jeweils nächste Kapitel
öffnet nach **15 unterschiedlichen abgeschlossenen regulären Rätseln im
unmittelbar vorherigen Kapitel**. Ihre Sternezahl ist dafür unerheblich.
Meisterrätsel und Wiederholungen desselben Rätsels ersetzen keinen dieser
regulären Abschlüsse. Globale oder lokale Sternschwellen kommen für diesen
Kapitelübergang nicht zusätzlich hinzu.

Die gleiche Bedingung im letzten geografischen Kapitel markiert die Weltreise
als abgeschlossen. Dafür müssen weder alle Kapitel vollständig ausgeräumt noch
Meisterrätsel gelöst werden. Bereits besuchte Kapitel bleiben zum Ergänzen und
Verbessern zugänglich.

Die Weiterreise muss mit ausschließlich Ein-Stern-Abschlüssen möglich bleiben.
Die Startkonfiguration erfüllt das, weil vor der höheren regulären Schwelle
bereits 20 reguläre Rätsel erreichbar sind.

### 5.3 Bonuskapitel

Bonuskapitel setzen die abgeschlossene Weltreise voraus. Hinzu kommen globale
Sterne nach folgender Startkonfiguration:

| Globale Sterne nach abgeschlossenem Reiseweg | Freigabe |
| --- | --- |
| Mindestens 360 | Erstes Bonuskapitel nach Wahl: Fantasy oder Science Fiction |
| Mindestens 450 | Das verbleibende Bonuskapitel |

Erfüllt der Spieler bereits beide Schwellen, sind beide Bonuskapitel zugänglich.
Andernfalls entscheidet er selbst, welches zuerst öffnet. Sterne aus diesem
Kapitel zählen zur zweiten Schwelle mit. Die gewählte erste Freigabe bleibt
gespeichert; das andere Bonuskapitel benötigt weiterhin die zweite Schwelle.
Es gibt keine feste Pflichtreihenfolge Fantasy vor Science Fiction oder umgekehrt.

Die Bonuskapitel sind zusätzliche Ziele für bessere Bestleistungen und mehr
gelöste Rätsel. Die perfekte Lösung sämtlicher regulärer Rätsel eines Kapitels
ist keine Voraussetzung für ein zusätzliches verpflichtendes Bonusrätsel.
Ein Achievement-Katalog oder weitere Abschlussbelohnungen sind damit nicht
spezifiziert.

### 5.4 Anpassbarkeit und Erreichbarkeit

Kapitelmengen, Gruppengrößen und numerische Schwellen sind bewusst erprobbare
Balancingwerte. Eine Änderung wird in dieser Quelle und den betroffenen
Kampagnendaten nachvollziehbar nachgeführt. Sie muss die erreichbare Weiterreise,
die optionalen höheren Anforderungen und das Fehlen zirkulärer Sperren erhalten.
Unbestätigte Wunschzahlen dürfen nicht als gemessene optimale Balance erscheinen.

Zur rechnerischen Einordnung der Startkonfiguration: 15 × 15 Ein-Stern-Abschlüsse
reichen für die Weltreise und ergeben 225 Sterne. Alle jeweils 20 so erreichbaren
Rätsel ergeben 300 Sterne und öffnen noch kein Bonuskapitel. 15 × 15
Zwei-Stern-Abschlüsse ergeben 450 Sterne und öffnen beide Bonuskapitel;
bei jeweils drei Sternen sind es 675. Die Schwellen 360 und 450 bleiben die
bisherigen erprobbaren Werte. Diese Rechnungen ersetzen
keine Erprobung von Tempo, Abwechslung und tatsächlichem Schwierigkeitsverlauf.

## 6. CAMPAIGN-05 · Schwierigkeit und Kuratierung

Innerhalb eines Kapitels und über den Verlauf der Weltreise soll der
Schwierigkeitsgrad in der Tendenz steigen. Die anfängliche Auswahl bietet
einen Einstieg und Wahlmöglichkeiten; spätere reguläre Gruppen werden im
Mittel anspruchsvoller. Meisterrätsel bilden die komplexe Spitze des Kapitels.

Die Bereiche benachbarter Kapitel überlappen sich ausdrücklich: Ein Meisterrätsel
aus Kapitel 1 darf schwieriger sein als ein Einstiegsrätsel aus Kapitel 2.
Es gibt weder eine Pflicht, jedes einzelne Rätsel global aufsteigend anzuordnen,
noch die Gleichsetzung Kapitelnummer = Schwierigkeitsstufe.

Die fachliche Bewertung bleibt bei [SD2](../difficulty/PUZZLE_DIFFICULTY_V2.md)
und der [aktiven Methodenbindung](../difficulty/SD2_INTEGRATION.md). Die
Kampagnenredaktion nutzt vorhandene Bewertungen und die fachlichen Profile,
ändert aber keine Noten passend zu einer gewünschten Verteilung. Denkanspruch,
Suchaufwand und Bearbeitungsumfang bleiben unterscheidbar; größer oder farbiger
bedeutet nicht automatisch schwieriger. Früh zugängliche größere Rätsel sind
mit einer ansteigenden logischen Schwierigkeit vereinbar.

Die redaktionelle Kapitelplanung führt Region, Motivmix, Mono/Farbe, Größen,
Anspruchsbereich und Freischaltgruppe zusammen. Konkrete Motiv- und
Produktionsentscheidungen folgen weiterhin dem
[Authoringvertrag](../production/authoring/PUZZLE_AUTHORING.md). Dieser Vertrag
bestellt keine neuen Rätsel und macht den Produktionskatalog nicht zum CI-Testkorpus.

## 7. CAMPAIGN-06 · Album, Katalog und Rückmeldung

Das Reisealbum führt durch Kapitel und ihre offenen beziehungsweise gesperrten
Auswahlen. Ein ergänzender globaler Katalog bündelt die bereits freigeschalteten
Rätsel unabhängig von ihrer Kapitelposition. Kategorien und Filter geben keinen
Zugang zu noch gesperrten Rätseln. Auch Fortsetzen und andere Öffnungswege müssen
denselben Zugang beachten.

Eine Sperre erklärt ihre konkrete Voraussetzung und den bisherigen Fortschritt
dorthin. Kapitelweiterreise zeigt reguläre Abschlüsse, eine interne Sternsperre
zeigt Kapitelsterne, ein Bonuskapitel Reiseabschluss und globale Sterne.
Bereits erlangte Zugänge bleiben bei Wiederholungen und schlechteren Ergebnissen
erhalten.

Jeder gültige Abschluss liefert das vollständige Bild unabhängig von seiner
Sternezahl. Die bestehenden Spoilergrenzen aus
[Katalogdarstellung](CATALOG_PRESENTATION.md) und Produktdefinition gelten bis
zum verdienten Abschluss. Neue Versuche entziehen kein bereits verdientes Bild.
Schwierigkeitsanzeige und Leistungssterne müssen unterscheidbar bleiben.

Die Oberfläche unterscheidet **Weltreise abgeschlossen**, **alle Rätsel gelöst**
und **alle Sterne erreicht**. Ein Reiseabschluss behauptet keine vollständige
Sammlung. Exakte Layouts, visuelle Zeichen und Formulierungen werden in den
betroffenen UI-Verträgen konkretisiert; diese Datei schreibt keine zweite
Buch- oder Kartenlayoutnorm.

## 8. CAMPAIGN-07 · Einmaliger frischer Kampagnenfortschritt

Bei der tatsächlichen Einführung des Kampagnenmodus beginnt ein **neuer
Kampagnenfortschritt**. Fortschritt aus vorherigen Versionen mit frei zugänglichem
Rätselkatalog wird nicht übernommen: keine Arbeitsraster oder Versuche, keine
Abschlüsse oder Sterne, keine Bild-/Namensfreigaben, Kapitelzugänge oder
Fortsetzen-Verweise. Es gibt weder pauschale Drei-Sterne-Gutschriften noch eine
spätere Anerkennung alter Lösungen nach deren Freischaltung.

Das gilt auch für Hilfen und Sterne, die gegebenenfalls schon vor Einführung der
Kampagne in vorbereitenden Versionen angeboten werden. Diese Abschlüsse gehören
noch zum Prä-Kampagnenbestand. Das Bereitstellen einer solchen Vorstufe aktiviert
den Kampagnenneustart nicht vorzeitig.

Alte Spielstände bleiben passiv und getrennt erhalten oder werden gesichert.
Eine Löschung echter Nutzerdaten gehört nicht zum Kampagnenstart. Kontozugang,
Einstellungen und Anzeigepräferenzen bleiben erhalten. Eine spielbare
Legacy-Galerie oder allgemeine Profilverwaltung ist dafür nicht gefordert.
Vor der Aktivierung muss der einmalige Neuanfang verständlich angekündigt werden.

Die Trennung benötigt eine **stabile Kennung des Kampagnenfortschritts**, die
lokal und serverseitig dieselbe Datengrenze beschreibt. Ein neuer lokaler Ordner
allein genügt nicht. Alte Clients, Offlinebestände und bereits vorbereitete
Uploads bleiben im bisherigen Datenraum oder werden vor einem Zugriff auf den
neuen Bestand zurückgewiesen. Sie dürfen weder neue Kampagnenleistungen
überschreiben noch alte Abschlüsse in die neue Kampagne eintragen.

Diese Kennung ist weder die Rasterrevision eines Rätsels noch die bestehende
Server-Restoregeneration. Beide behalten ihre eigenen Bedeutungen und
Sicherheitsregeln. Exakte Save-/Protokollformen, Kompatibilitätsprüfung und
Einführungsreihenfolge werden in P1, SAVE_SYNC und dem Umsetzungspaket definiert.

Der Wechsel erfolgt einmalig. Gewöhnliche Softwareupdates, Schwellenanpassungen
und neue Rätsel oder Kapitel lösen keinen erneuten Kampagnenneustart aus und
entziehen keinen bereits verdienten Fortschritt oder Zugang. Die Kampagnenkennung
bleibt bei solchen Änderungen stabil. Die tatsächliche Aktivierung und ihre
geprüften Übergangsfälle werden im zuständigen Lieferpaket nachgewiesen;
diese Spezifikation führt keinen Reset aus.
