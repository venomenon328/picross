# PLAN-WEB-C · Vormerkungen und rohe Motivideen

Zuständigkeit: freigegebener fachlicher Vertrag für die beiden Schreibaktionen
der [Planungswebsite](PLAN_WEB.md), deren Betriebsdaten und den KI-Pflegeweg.
**Status: als Folgepaket spezifiziert; noch nicht implementiert oder aktiviert.**
Maßgeblich ist [#974](https://github.com/venomenon328/picross/issues/974).
PLAN-WEB-B wird zuerst umgesetzt. Die unten benannte Zugriffsentscheidung
wird vor dem Umsetzungsstart von C geklärt und blockiert B nicht.

## Öffentlicher Zugriff und Schreibberechtigung

Die Planungswebsite ist gemäß B ohne vorgeschaltete Passwortabfrage und ohne
verpflichtende Website-Anmeldung öffentlich lesbar.

**Noch offene Produktentscheidung für C:** Dürfen alle Besucher ohne Anmeldung
Vormerkungen ändern und Motivnamen einreichen, oder ist ein berechtigter
Schreiberkreis gewünscht? Eine bestimmte Anmeldung oder Autorisierungstechnik
ist nicht festgelegt. Weder ein neuer Passwortzwang noch anonyme
Schreibberechtigung folgen automatisch aus der öffentlichen Website.

Davon unabhängig bleibt die technische GitHub-Berechtigung des Dienstes:
Zugangsdaten ausschließlich auf dem Server, niemals in Browsercode, Snapshot,
Formular oder öffentlichen Protokollen. Nach der Zugriffsentscheidung müssen
die tatsächlich gewählte Authentisierung, gegebenenfalls CSRF-Schutz,
zulässige Origins und angemessene Eingabe-/Anfrageratenbegrenzung zusammen
passen. Originprüfung allein ist keine Benutzerberechtigung.
Keine automatische Kopplung an den separaten Spielstand-/Kontodienst.

## Datenautorität und Umstellung

| Daten | Einzige zuständige Quelle nach Einführung von C |
| --- | --- |
| Integrierte Rätsel, Definitionen und Bilder | Bestehende autoritative Quellen in `main`. |
| Kuratierte Motivideen, Kapitel, fachliche Eignungen und Produziert-Verknüpfungen | Bestehende redaktionelle Quellen in `main`; Änderung über den Entwicklungsworkflow. |
| Aktuelle Kapitelvormerkungen | `planning/reservations.json` im Branch `plan-web-data`. |
| Rohe Ideeneingänge und Bearbeitungsstand | `planning/idea-inbox.json` im Branch `plan-web-data`. |

`plan-web-data` ist ein eigener Betriebsdatenbranch mit kleinem Datenbaum,
kein Entwicklungsbranch zur späteren Integration nach `main`. Kein PR je
Formularaktion, keine regelmäßige Übernahme des Main-Codebaums und keine
Kandidaten-/Rätselproduktion auf diesem Branch. Repository und beide
Schreibpfade sind serverseitig festgelegt. Ein eigener Rohideenserverbestand
wird nicht als zweite Autorität gepflegt.

Bei Einführung vorhandene `preferred`-Werte einmalig vollständig prüfen und
kontrolliert übernehmen. Dazu Rätsel- **und** Ideenbeurteilungen lesen; etwaige
vorhandene Ideen-Vormerkungen nicht beiläufig verwerfen. Die neue Bedienung
betrifft integrierte Rätsel. Auf der geprüften Vorbereitungsbasis
`559aba90030f9c64f5ad9801f7bd117a17265528` sind beide Bestände ohne gesetzte
`preferred`-Werte; bei tatsächlicher Einführung erneut prüfen.

Nach erfolgreicher Umstellung sind alte `assessment.preferred`-Werte keine
pflegbare zweite Vormerkungsquelle. Ein Neuaufbau des Berichts importiert sie
niemals erneut; ein Dienstausfall zeigt sie nicht als aktuellen Ersatzstand.
Den technischen Umgang mit dem alten Feld im C-Formatvertrag eindeutig
festlegen. Erstinitialisierung und Migration sind wiederaufnehmbar und dürfen
vorhandene neue Betriebsdaten nicht überschreiben.

## Vormerken eines Rätsels

In der Detailansicht eines integrierten Rätsels kann der Benutzer eine
Vormerkung setzen, auf ein anderes Kapitel ändern oder aufheben. Zulässig sind
die aktuell als `passend` oder `denkbar` beurteilten Kapitel dieses Rätsels.
Mehrere Eignungen bleiben möglich; pro Rätsel gibt es höchstens eine aktive
Vormerkung. Eine Vormerkung ersetzt keine Eignungsbegründung und erzeugt keine
endgültige Spielbelegung.

Ein für ein anderes Kapitel vorgemerktes Rätsel bleibt in den passenden und
denkbaren Listen des betrachteten Kapitels sichtbar. Ein lesbarer Hinweis,
beispielsweise **„Bereits für Nordafrika und Arabien vorgemerkt“**, nennt das
andere Kapitel. Farbe oder Tooltip allein genügen nicht. Als vorgemerkt zählt
das Rätsel nur im tatsächlich gewählten Kapitel; globale Rätselsummen bleiben
eindeutig. Eine Änderung zeigt bisheriges und neues Kapitel, bevor sie bewusst
gespeichert wird.

Gespeichert wird erst nach bestätigter dauerhafter Datenbranchänderung
angezeigt. Betroffene Details, Listen und Zähler aktualisieren sich unmittelbar,
ohne Berichtsbau. Fehler, ausstehende Speicherung, fehlende Berechtigung und
Konflikte sind unterscheidbar; eine erfolglose Aktion erhält keine Erfolgsmeldung.

## Eintragen einer Motividee

Das Formular verlangt ausschließlich die Motivbezeichnung. Eine nichtleere
Bezeichnung wird als Text behandelt; HTML oder Skriptcode wird nicht ausgeführt.
Leere Eingaben und die im C-Formatvertrag festgelegte Maximallänge werden
serverseitig geprüft. Stabile Eingangs-ID, Eingangszeit und offener Status
entstehen automatisch. Die konkrete Anzeigebezeichnung bleibt deutsch.

Der Eingang ist eine rohe Anregung, kein offizieller Kandidat. Keine
Pflichtfelder für Maße, Beschreibung, Typ, Kategorie, Kapitel oder Schwierigkeit
und kein Modellaufruf beim Absenden. Rohe Einträge erhöhen weder den offiziellen
Ideenbestand noch Kapitelpotenzial oder Fertigstellung. Einreichung und
Übernahmestatus bleiben nachvollziehbar. Gleichlautende Eingaben können bei der
Kuration als Doppelung erkannt werden; Antwortwiederholungen derselben Aktion
dürfen dagegen schon technisch keinen zweiten Eingang erzeugen.

## Berichtskontext, Konkurrenz und Wiederholung

Der statische Bericht bleibt manuell erzeugt und unveränderlich. Er bindet
Bestand, Bilder, Kapitel und KI-Beurteilungen. Der Dienst liest die beiden
Betriebsdaten separat und liefert ihre aktuelle Revision. Berichtstand und
Vormerkungsstand dürfen nicht als ein gemeinsamer Aktualitätszeitpunkt erscheinen.

Für zulässige Kapitel verwendet der Dienst den **aktuell veröffentlichten,
manifestgeprüften Bericht**. Er wechselt nicht heimlich auf neuere,
unveröffentlichte Main-Beurteilungen. Jede Mutation bindet den verwendeten
Berichtskontext und die erwartete Revision des betroffenen Eintrags.
Ist ein alter offener Tab fachlich überholt, folgt ein konkreter Konflikt mit
Aktualisierungsmöglichkeit; keine automatische Umdeutung seiner Auswahl.

Nach Aktivierung eines neuen Berichts werden vorhandene Vormerkungen erneut
gegen IDs und aktuelle Eignungen eingeordnet. Ungültig gewordene Einträge bleiben
als prüfbedürftig erhalten und zählen nicht als gültige Kapitelvormerkung.
Kein stilles Löschen oder Wechseln bei entferntem Rätsel/Kapitel oder
überholter Beurteilung. Die Aufhebung bleibt ausdrücklich möglich.

Eine Datenbranchmutation benötigt eine atomare Bindung an dessen erwarteten
Head, beispielsweise GitHubs
[`createCommitOnBranch` mit `expectedHeadOid`](https://docs.github.com/en/graphql/reference/input-objects#createcommitonbranchinput).
Ein vorheriger GET plus ungebundener Refupdate genügt nicht.
Zusätzlich schützt eine erwartete Eintragsrevision gegen gleichzeitige
Änderungen desselben Rätsels. Bei Änderung nur anderer Einträge darf der Dienst
frisch lesen und begrenzt wiederholen; bei demselben Eintrag entscheidet der
Benutzer anhand des neuen Zustands.

Die vor dem Absenden erzeugte stabile Request-ID dient bei Rohideen zugleich
als Eingangs-ID: gleiche ID und gleiche Eingabe ergeben denselben Eingang;
gleiche ID und anderer Inhalt sind ein Konflikt. Vormerkungen behalten eine
Revision und die letzte Operations-ID. Aufheben erhält einen Datensatz mit
leerem Kapitel und erhöhter Revision, damit verspätete Wiederholungen nicht
einen nie vorhandenen Zustand vortäuschen. Eine ältere wiederholte Aktion darf
einen inzwischen neueren Zustand nicht zurücksetzen.

Nach verlorener oder unklarer GitHub-Antwort zuerst Zustand zurücklesen.
Keine blinde Wiederholung und keine unbelegte Erfolgsmeldung. Daten bleiben bei
Dienstneustart im Datenbranch erhalten. Kann der Dienst nicht zuverlässig lesen,
zeigt die Website den Vormerkungsstand als nicht verfügbar; sie zeigt nicht
ersatzweise einen möglicherweise alten Snapshotwert als aktuell.

## KI-Pflege und Abschluss

1. Im ausdrücklich beauftragten ChatGPT-/Codex-Pflegeschritt den aktuellen
   Head von `plan-web-data` ermitteln und
   `planning/idea-inbox.json` genau von diesem Branch lesen. Ein
   Main-Checkout oder eine allgemeine Codesuche genügt nicht. Bei fehlendem
   Zugriff den Eingangsabgleich als offen benennen, keine Vollständigkeit
   behaupten.
2. Offene Eingänge gegen `docs/production/MOTIF_IDEAS.md` und den integrierten
   Bestand prüfen. Geeignete Ideen ausdrücklich mit Kategorie, Motivhinweis,
   vorgeschlagenen Maßen und Typ ausarbeiten und nach
   [PLAN-WEB](PLAN_WEB.md#redaktionelle-pflege) fachlich beurteilen.
3. Die offizielle Idee und ihre Beurteilungen über den normalen
   Entwicklungsworkflow in `main` integrieren. Ein Texteingang erteilt
   keinen Produktions-, Commit- oder Mergeauftrag.
4. Erst nach tatsächlichem Main-Readback den Eingang im Datenbranch als
   übernommen kennzeichnen und offizielle Ideen-ID sowie Integrationscommit
   binden. Bei Wiederaufnahme zuerst prüfen, ob dieser Schritt nach bereits
   erfolgreicher Integration nur noch nachzutragen ist.
5. Doppelungen oder abgelehnte Eingänge mit nachvollziehbarem Grund und,
   soweit vorhanden, stabiler Referenz abschließen; nicht still verschwinden
   lassen. Auch diese Statuspflege verwendet die atomare Head-/Eintragsbindung.

Der spätere KI-Pflegeauftrag deckt Eingangslesen, Ausarbeitung und
Statusnachführung ausdrücklich ab; die normalen Grenzen für Main-Integration
bleiben bestehen. Keine automatische KI und kein automatischer Berichtsbau
aus einer Websiteaktion oder einer Datenbranchänderung.

## Technische Vorbereitung und Prüfbedarf

C liefert einen kleinen VPS-Dienst neben der statischen Website. Der Dienst
führt ausschließlich die festgelegten Operationen an den beiden Datenpfaden
aus; Browserparameter dürfen weder Repository/Branch/Pfad noch beliebigen
Commitinhalt bestimmen. Serverberechtigung, Datenbranch und Geheimnisse sind
Betriebseinrichtung, kein Bestandteil des ausgelieferten Snapshots.
Ein Branchname allein beschränkt einen GitHub-Token nicht auf diesen Branch.

Dieses Dokument legt den semantischen Vertrag fest, **noch kein geschlossenes
JSON- oder HTTP-Format**. Vor dem C-Umsetzungsstart sind die Zugriffsentscheidung,
exakten Feldmengen/Typen/Nullwerte/Grenzen, Versionen, Statusübergänge,
HTTP-Antworten und der konkrete geprüfte GitHub-Schreibweg im selben Fachvertrag
festzuhalten. Die Hauptentscheidungen zu Bedienung, Datenbranch und KI-Weg sind
freigegeben. Kein neuer Datenbankdienst ist dafür erforderlich.

Der C-Prüfplan muss einen tatsächlichen HTTP-Speicherdurchstich, konkurrierende
Tabs, Antwortverlust/Wiederholung, Dienstneustart, GitHub-Fehler, alte
Berichtskontexte, prüfbedürftige Vormerkungen und den KI-Abschluss nach Main-Merge
abdecken. Synthetische Daten und isolierte Betriebsdaten verwenden, keine echten
Vormerkungen als Testmaterial. Kleine nötige Regressionen bewusst benennen,
einmalige Betriebsproben nicht als neue allgemeine CI-Pflicht verewigen.

Modulauswahl und Windowsbau folgen dem tatsächlichen C-Diff und
[CI v2](../ci/CI_WORKFLOW_V2.md). Das Modul `sync.server` prüft den separaten
Spielstanddienst und ist nicht allein wegen eines neuen Planungsdienstes passend.
Kein automatischer Chromiumlauf. Tatsächliche Datenbranchinitialisierung,
VPS-Zugang, Zugangsdaten und Liveaktivierung gehören zum späteren
ausdrücklich beauftragten Betrieb; dieser Spezifikationsstand richtet sie nicht ein.
