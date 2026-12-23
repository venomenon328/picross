# PLAN-WEB-F · Anmerkungen

Dokument-ID: `plan-web-comments`
Status: `implemented` · Dienst, Pflegebefehle und Oberfläche in [PR #997](https://github.com/venomenon328/picross/pull/997).
Zuständigkeit: Anmerkungen an integrierten Rätseln und offiziellen Motivideen,
ihre öffentliche Bedienung und ihre getrennten Betriebsdaten.
Paket, Akzeptanz und Prüfplan: [#974](https://github.com/venomenon328/picross/issues/974).
Grundvertrag: [PLAN-WEB](PLAN_WEB.md) und [C/E-Schreibvertrag](PLAN_WEB_WRITES.md).

Dieser Vertrag erweitert C/E um F. Bestehende Vormerkungen, Rohideeneingänge,
deren Berechtigungen und alte Antwortformen behalten ihre bisherige Bedeutung.
Der Draft-PR führt die technischen Nachweise. Die Liveumstellung benötigt den gesonderten Betriebsauftrag.

## F-D01 · Fachlicher Umfang und Bedienung

- Mehrere selbstständige Anmerkungen je integriertem Rätsel beziehungsweise
  offizieller Motividee. Lesen, Hinzufügen und Löschen stehen allen Besuchern
  offen, einschließlich des Löschens fremder Anmerkungen. Bearbeitungsmodus,
  Benutzerkonto, Name und Zuordnung zu einem Autor sind nicht erforderlich.
- Eingegangene, noch unkuratierte Vorschläge erhalten keine Anmerkungen. Eine
  Inbox-ID ist niemals eine zulässige Ideen-ID. Erst eine tatsächlich als
  offizielle Idee integrierte ID wird über den aktiven Bericht kommentierbar.
- Eine Anmerkung enthält Klartext und einen serverseitigen Erstellungszeitpunkt.
  Kein Bearbeiten, Antwortbaum, Statusworkflow, Abstimmen oder Benachrichtigen.
  Löschen verlangt eine ausdrückliche Bestätigung für genau den angezeigten Text.
- Kleine Sprechblase mit Anzahl vorhandener Anmerkungen in betroffenen Listen
  und Karten; bei null kein unnötiger Zähler. Der zugängliche Name nennt Objekt
  und Anzahl. Der vollständige Text steht ausschließlich im Detailbereich.
  Dieselbe stabile Objekt-ID zeigt in Bestand, Motivideen und Kapitelansichten
  denselben Anmerkungsbestand. Karten bleiben kompakt.
- Details zeigen aktive Anmerkungen chronologisch aufsteigend; Gleichstand
  nach Kommentar-UUID aufsteigend, jeweils anhand des vollständigen UTC-Zeitpunkts.
  Die Anzeige verwendet das deutsche Datum in der lokalen Browserzeitzone,
  beispielsweise 04.12.2026. Sichtbarer Text und Tooltip enthalten keine Uhrzeit.
  Das maschinenlesbare `datetime` enthält den unveränderten vollständigen Wert.
  Lange Texte
  und Zeilen werden umgebrochen. Formular und Löschbestätigung sind per Tastatur
  erreichbar und geben Fokus sinnvoll zurück.
- **Mit Anmerkungen** filtert die offiziellen Rätsel/Ideen lokal nach mindestens
  einer aktiven Anmerkung und verbindet sich mit den vorhandenen Filtern.
  Die separate Rohvorschlagsliste wird dadurch nicht gefiltert.
- Lade-, Leer-, Fehler- und unbestätigter Schreibzustand sind unterscheidbar.
  Fehlende Betriebsdaten gelten nicht als null Anmerkungen. Der Filter bleibt
  bis zu einer gültigen Projektion gesperrt. Bei Ausfall dürfen letzte gelesene
  Werte nur erkennbar veraltet erscheinen; keine neuen Schreibaktionen darauf.
  Ein Entwurf und seine Operations-ID bleiben bei unklarem Ausgang im Tab
  erhalten. Kein behaupteter Erfolg vor unabhängiger Bestätigung.

Anmerkungen sind ausschließlich Information für die Planung. Sie verändern
keine Produktionsrecords, Rätseldefinitionen, Beurteilungen, Vormerkungen,
Motivnamen oder Kampagnenentscheidungen. Es gibt keine automatische Übernahme
ihres Textes in Produktivdaten. Das Löschen entfernt den Text aus dem aktuellen
Anmerkungsbestand; die vorhandene Git-Historie wird nicht umgeschrieben.

## F-D02 · Text und getrennte Datenform

Einziger neuer Datenpfad ist `plan-web-data:planning/comments.json`, neben
`planning/reservations.json` und `planning/idea-inbox.json`. Kein Kommentartext
in `main`, im statischen Bericht, in Produktionsdaten oder in lokalen
Browserpersistenzschichten. Der flüchtige Formularentwurf ist keine Datenquelle.
Umbenennen und erneuter Berichtsbau erhalten die Bindung an stabile IDs.

Es gelten die geschlossenen JSON-, UUID-, Hash-, UTC- und Ganzzahltypen des
[Grundvertrags](PLAN_WEB_WRITES.md#geschlossenes-datenformat). Unbekannte oder
doppelte Felder, falsche Typen und ungültiges UTF-8 werden abgewiesen. Die
Schutzgrenze bleibt **8 MiB je Datenfile**; kein Abschneiden oder automatisches
Löschen zum Einhalten der Grenze.

`CommentText`: CRLF und CR werden zu LF, anschließend NFC und äußeres
Whitespace-Trimmen. Das Ergebnis enthält 1 bis 1000 Unicode-Skalarwerte;
Zeilenumbrüche und Tabulatoren zählen mit. Ungepaarte Surrogate und andere
Steuerzeichen sind unzulässig. Mehrzeiliger Klartext ist erlaubt. Kein HTML,
Markdown oder Link-Markup wird interpretiert. Servervalidierung und sichtbarer
Zeichenzähler verwenden dieselbe Normalisierung und Zählweise; ein nacktes
HTML-`maxlength=1000` zählt UTF-16 und genügt dafür nicht.

`Subject` hat exakt `kind,id`: `kind="puzzle"` mit `PuzzleID` oder
`kind="idea"` mit offizieller stabiler `idee-…`-ID nach dem bestehenden ID-Typ.
Die syntaktische Form allein autorisiert kein neues Ziel; dessen tatsächliche
Existenz im aktiven manifestvalidierten Bericht (v3 bis v6) wird zusätzlich geprüft.

Top-Level von `comments.json` ist exakt `format,entries,transfers`:

| Feld | Geschlossene Bedeutung |
| --- | --- |
| `format` | Genau `picross-plan-web-comments-v1`. |
| `entries` | Objekt mit kanonischen UUIDv4-Schlüsseln; die UUID ist gleichzeitig die unveränderliche Create-Operations-ID. |
| `transfers` | Objekt mit offiziellen Ideen-IDs als Schlüsseln; ausdrücklich bestätigte, unveränderliche Zuordnungen auf integrierte Rätsel. |

Jeder Kommentarwert hat exakt
`subject,text,created_at,deleted_at,revision,create_payload_sha256,last_operation`.

- `subject` und `created_at` bleiben unverändert. Aktive Einträge haben
  `text=CommentText`, `deleted_at=null` und `revision=1`.
- Gelöschte Einträge bleiben als Tombstone erhalten: `text=null`,
  `deleted_at=UTC`, `revision=2`. Sie werden nicht öffentlich projiziert.
  UUID, ursprüngliches Subject, Erstellungszeit und Create-Hash bleiben erhalten.
- `create_payload_sha256` bindet dauerhaft den normalisierten ursprünglichen
  Create-Request einschließlich Berichtskontext. Kanonisches JSON und SHA-256
  folgen dem Grundvertrag. Der Hash darf nach dem Löschen nicht aus einem
  ersatzweise leeren Text neu erzeugt werden.
- `last_operation` hat exakt `id,payload_sha256`. Aktiv bindet es den Create,
  gelöscht die tatsächlich ausgeführte Löschoperation. Kein allgemeines
  zusätzliches Operationsjournal und keine gespeicherten Autor-/IP-Daten.

Jeder Transferwert hat exakt
`puzzle_id,source_main,target_main,transferred_at,revision,last_operation`:
gültige PuzzleID, zwei vollständige Main-Commit-SHAs, UTC,
`revision=1` und der bestehende Operationsbeleg `id,payload_sha256`.
Die Zuordnung bleibt unveränderlich. Keine Transferketten und kein Rücktransfer;
mehrere ausdrücklich geprüfte Ideen dürfen auf dasselbe Rätsel zeigen.

## F-D03 · Öffentliche HTTP-Schnittstelle und Kompatibilität

Der bestehende enge Pfad `/planung/api/v1/` bleibt erhalten. C/E-Antworten ohne
Projektionsheader und mit `expanded-v1` bleiben byteinhaltlich in ihrer
geschlossenen Feldmenge kompatibel. F benutzt genau einmal
`X-Plan-Web-Projection: expanded-v2`, behält `api_version=1` und
`Vary: X-Plan-Web-Projection`. Unbekannte oder doppelte Headerwerte und
Verwendung auf anderen Routen ergeben `400 invalid_request`.

| Route | F-Anforderung beziehungsweise Antwort |
| --- | --- |
| `GET state` | Die E-State-Felder plus `comments`. Reservierungen, offene Vorschläge und Kommentare stammen aus demselben frisch validierten Datenhead. |
| `PUT reservations/<PuzzleID>` | Die bisherige E-Projektion bleibt auch mit v2 identisch; ein Vormerkungswrite benötigt weiterhin Session und CSRF. |
| `POST ideas` | Die bisherige E-Projektion bleibt auch mit v2 identisch und berichtsunabhängig. Keine Kommentare an den neuen Rohvorschlag. |
| `POST comments` | Exakt `operation_id,report_context,subject,text`; Kommentar-UUID entspricht der Operations-ID. Normalisierte Nutzlast dauerhaft an diese ID binden. |
| `DELETE comments/<UUID>` | Exakt `operation_id,report_context,expected_revision`; für einen neuen Delete ist `expected_revision=1`. Nur den bezeichneten Kommentar löschen. |

Die beiden neuen Kommentarrouten verlangen v2. Ihre erfolgreiche Antwort hat
exakt `api_version,operation_id,comment_id,revision,outcome,data_head,report,observed_at,comments`.
`report` verwendet die bestehende State-Reportform; `observed_at` ist UTC.
`outcome` ist `created`, `deleted`, `replayed` oder `already_deleted`.
Create liefert 201, bestätigtes Replay sowie Delete/No-op 200. Die aktuelle
Revision ist 1 oder 2. Die Quittung bezeichnet die angefragte Operation;
`already_deleted` behauptet keine Ausführung einer neuen Löschmutation.

`comments` ist die vollständige Liste aktiver Kommentare an den im aktiven
Bericht vorhandenen effektiven Zielen. Jeder Eintrag hat exakt
`comment_id,subject,text,created_at,revision`; `subject` ist das effektive Ziel
nach F-D05, `revision` ist 1. Keine Hashes, Transferbelege oder Tombstones in
öffentlichen Listen. Sortierung wie F-D01. Nachgewiesene bestehende Kommentare
an inzwischen fehlenden Zielen bleiben gespeichert, aber außerhalb der
öffentlichen Projektion. Es entsteht keine separate Liste verwaister Objekte.

Neue Create-Requests mit unbekanntem, rohem oder bereits transferiertem
Ideenziel werden abgewiesen; letzteres wird gegen genau den CAS-Snapshot geprüft.
Das Runtime-Reportmodell muss offizielle Kandidaten aus denselben geprüften
v3-Snapshotbytes wie Rätsel/Kapitel lesen. Ein neues statisches Reportformat
ist dafür nicht nötig. Neue Kommentarwrites mit abweichendem Berichtskontext
ergeben den bestehenden `409 report_conflict`; unbekannte UUIDs beim Delete 404. Andere
Validierungs-/Revisionsfehler verwenden den vorhandenen Fehlervertrag.

Eine F-Oberfläche darf nur aus der anfänglichen, syntaktisch gültigen
`GET state`-Anfrage mit v2 und deren `400 invalid_request` auf einen alten
Dienst schließen und für die Sitzung einmalig auf E zurückfallen. Derselbe
allgemeine Fehlercode einer Mutation löst keinen solchen Wechsel aus. Ebenso
erlaubt `503 comments_not_initialized` den E-Fallback, zeigt jedoch konkret
die noch fehlende Datenmigration. Andere Fehler sind kein Kompatibilitätssignal.
Vormerkungen/Vorschläge bleiben dann
bedienbar; Anmerkungen zeigen den passenden Aktualisierungs-/Migrationshinweis. Es werden
keine Kommentarwrites versucht. Kein wiederholtes Capability-Probing pro
Detail/Objekt; ein Neuladen darf die Fähigkeit erneut prüfen. Eine fehlende
oder ungültige `comments`-Projektion darf nie als leere gültige Liste gelten.

Kommentarwrites sind öffentlich: keine Session und kein CSRF-Token. Die
vorhandenen Prüfungen für exakte Origin, JSON-Content-Type,
`X-Plan-Web-Request: 1`, keine fremden CORS-Origins, sichere Klartextausgabe
und begrenzte Fehlermeldungen gelten unverändert. Eigenes persistentes
Kommentar-Schreiblimit einschließlich Retries und Deletes: 20 pro zehn
Minuten/IP und 200 pro Stunde insgesamt. Die bisherigen Limits behalten
ihre bisherigen Zähler. Requestgrenze nur für `POST comments`: **16 KiB**,
damit auch 1000 mehrbyteige oder JSON-escapte Zeichen mit Kontext passen.
Sonstige Routen behalten 4 KiB. Keine Protokollierung von Kommentartexten.

## F-D04 · CAS, Wiederholung und geordnete Anzeige

Der bestehende gebündelte Providerread bindet alle drei Dokumente an denselben
frischen Ref/Commit. Vollständigen erlaubten Baum, reguläre Modi, Eltern,
Git-Blob-SHAs, Bytezahlen und Dokumentformen prüfen. Alte Zweidatei-Historie
bleibt nach F-D06 lesbar. Die Transportobergrenze ist für drei maximal große
Dokumente einschließlich JSON-Escaping zu bemessen; weder der bisherige
Zweidatei-Deckel noch unbeschränktes Lesen ist zulässig. Gezielte SHA-gebundene
Blobnachladung und der begrenzte verifizierte Objektcache bleiben erhalten.

Alle Writes verwenden den vorhandenen `expectedHeadOid`-CAS und unabhängigen
Readback mit Parent-, Diff-, Byte- und Erreichbarkeitsnachweis. Ein Add/Delete
ändert ausschließlich einen `entries`-Wert in `comments.json`, ein Transfer
genau einen `transfers`-Wert. Alle fremden Bytes/Einträge bleiben erhalten.
Kein Refreset, Force, unbedingter Write, PR oder Actions-Lauf je Kommentar.
Die Transaktion darf für den Transfer die benannte Collection variieren;
eine Massenumschreibung aller Kommentare ist nicht erforderlich.

- Identischer Create mit identischem normalisiertem Payload: bestätigtes
  Replay ohne neuen Commit. Gleiche ID mit anderem Payload: Konflikt.
  Nach Löschung liefert das Create-Replay `already_deleted`, niemals einen
  wiederhergestellten Kommentar. Nach Transfer bleibt es am effektiven Ziel.
- Identischer gespeicherter Delete: Replay; gleiche gespeicherte Operations-ID
  mit anderem Payload: Konflikt. Ein weiterer gültiger Delete eines vorhandenen
  Tombstones liefert `already_deleted` ohne Revisionserhöhung/Commit.
- Gespeicherte Operationen vor neuer Kontext-/Zielbewertung erkennen. Ein
  altes Replay darf weder nach Berichtwechsel noch nach Transfer einen neuen
  Write erzeugen. Neu angewandte Operationen benötigen aktuellen Kontext.
- Bei Fremdänderungen höchstens zwei sichere CAS-Wiederholungen wie C/E.
  Danach Konflikt. Kommentar/Transfer im frisch gelesenen Snapshot erneut
  bewerten. Paralleler Transfer und Create darf keine verlorene oder am alten
  Ziel neu versteckte Anmerkung erzeugen; bestehende Einträge folgen der Map.
- Kommentar-Create/-Delete halten Berichtslock und Writerlock in der
  bestehenden Reihenfolge. Vor Mutation den vorhandenen dauerhaften
  pending-v1-Merker mit geschlossenem Kind `comment_create` beziehungsweise
  `comment_delete` und exakt
  `kind,expected_head,operation_id,comment_id,payload_sha256,report,started_at`
  sichern. Recovery und Aktivierungsschutz gelten wie für Vormerkungen.
  Ein negativer Read bei unverändertem Head nach Timeout ist kein Abbruchbeweis.

F hält die E-Ziele im störungsfreien vollständigen Pfad: ein Upstreamread je
gemeinsamem Laden, drei Upstreamaufrufe je bestätigtem Add/Delete samt Anzeige,
ein Read je bestätigtem Replay, null zusätzliche Aufrufe für Filter, Karten,
Details oder lokale Seitenwechsel. Konflikte/Nachladung separat ausweisen;
keine geringere Quotenwirkung allein aus Requestzahlen behaupten.

Keine Polls und keine Abfrage je Objekt. Laden, tatsächlicher erneuter Fokus
und manuelles Aktualisieren verwenden den gemeinsamen State; gleichzeitige
Reads werden geteilt. Kommentarwrites aktualisieren Details, Zähler und Filter
direkt aus ihrer bestätigten Projektion. Kommentare besitzen einen eigenen
geordneten Zustandsstand neben Vormerkungen und Inbox. Reads, die vor oder
während eines Writes begonnen wurden, dürfen dessen bestätigten Stand nicht
überschreiben. Commit-SHAs sind keine Zeitstempel. Ein unbestätigter Write
bleibt sichtbar ungeklärt, auch bei geschlossenem Detailbereich.

## F-D05 · Explizite Zuordnung von Idee zu Rätsel

Anmerkungen folgen einer realisierten Idee nur nach ausdrücklich beauftragter
redaktioneller Zuordnung. Kein Namensvergleich, keine Ähnlichkeitssuche und
kein automatischer Transfer durch Generator, Seitenaufruf oder Produktion.

Administrativer CLI-Weg: `comments-transfer REQUEST.json`, ohne
`--apply` ausschließlich Leseplan. Request exakt
`operation_id,idea_id,puzzle_id,source_main,target_main`. Die vollständigen
SHAs und die konkrete inhaltliche Zuordnung sind Teil der Auftragseingänge.
Der Dienst prüft, dass source_main in target_main enthalten und target_main
in aktuellem Main erreichbar ist, die offizielle Idee an source_main existierte,
am Zielstand entfernt ist und das benannte Rätsel dort tatsächlich registriert
ist. Diese technischen Prüfungen ersetzen nicht den bestätigten Motivabgleich.
Vor `--apply` den vollständigen Plan mit IDs, Belegen, Datenhead und betroffenen
Anzahlen anzeigen; die Ausführung benötigt einen passenden Pflegeauftrag.

Der CAS trägt genau die unveränderliche Mapzeile ein. Bestehende Zielkommentare
bleiben erhalten; Kommentare verschiedener Quellen werden nach UUID vereinigt,
ohne Textdubletten zu entfernen. UUIDs, Ursprung, Zeitpunkte und Tombstones
bleiben unverändert. Neues Hinzufügen an die transferierte Idee ist gesperrt.
Löschen anhand Kommentar-UUID wirkt auch nach dem Transfer am effektiven Ziel.

Ein bestätigtes identisches Transfer-Replay braucht keine neue Mutation oder
erneute fachliche Suche. Andere Ziel- oder Belegbindung ist Konflikt und darf
den gespeicherten Transfer nicht ersetzen. Die Adminpflege bleibt wie die
bisherige Inboxpflege berichtsunabhängig; die CAS-Mapprüfung schützt parallele
öffentliche Writes. Im regulären Ablauf erst nach Main-Integration und mit
einem aktiven Bericht anwenden, der das Zielrätsel enthält. Falls der neue
Bericht zuerst aktiv ist, bleiben die noch nicht zugeordneten Ideenkommentare
unverändert erhalten, bis die explizite Zuordnung erfolgt. Kein automatischer
Verlust bei Entfernen einer Idee ohne Zuordnungsauftrag.

## F-D06 · Kompatible Einführung der dritten Datei

C/E besitzt exakt den Zweidateibaum. F akzeptiert genau zwei definierte Modi:
den unveränderten C/E-Baum und den F-Baum mit zusätzlich `comments.json`.
Andere Pfade, Mischformen oder fehlende Grunddateien sind weiterhin Fehler.
Historische Zweidatei-Commits müssen für Parent-, Recovery- und
Initialisierungsbeweise auch nach der Migration vollständig lesbar bleiben.
Der Altmodus erlaubt die bestehenden C/E-Aktionen; F-State/Kommentarwrites
melden dort konkret `503 comments_not_initialized` und keine leere Liste.

Bestehende Installation: vor einem Datenwrite offenen Merker klären und den
alten Dienst stoppen. Den kompatiblen F-Dienst und zugehörigen Aktivierer
bereitstellen, vorhandene Konfiguration, Sicherheitsdatei und Datenhistorie
erhalten. Zuerst Altoberfläche/C/E im Zweidateimodus prüfen. Der neue
administrative Befehl `comments-upgrade` zeigt standardmäßig nur den aktuellen
Datenhead und die geplante zusätzliche leere Datei. `--apply --expected-head SHA`
bindet genau den zuvor geprüften Plan.

Der Migrations-CAS fügt ausschließlich die validierte leere Form
`format,entries={},transfers={}` hinzu. Beide bisherigen Blobs und alle
Migrationsbindungen bleiben bytegleich. Unabhängiger Readback prüft Parent,
exakten Diff, Bytes und Ref-Erreichbarkeit. Kein neuer Wurzelcommit, kein
Branchreset. Bei Antwortverlust zuerst lesen: vorhandenes gültiges F-Format
nicht überschreiben, unbekannten Ausgang nicht als Fehlschlag behandeln.
Bei fremdem Headfortschritt einen neuen Leseplan erstellen; nicht blind
den alten Plan anwenden. Wiederaufnahme bei bereits migriertem Stand ist
lesender No-op, auch wenn zwischenzeitlich Kommentare hinzugekommen sind.

Neuinstallationen dürfen direkt den Dreidateibaum erzeugen; die bisherige
inhaltliche Vormerkungsmigration und ihre Nachweise bleiben verbindlich.
Providerprobe, Erstinitialisierung, Historienprüfung und Recovery müssen
beide zulässigen Baumformen bewusst unterscheiden.

Nach bestätigter Migration Altoberfläche erneut prüfen, dann F-Snapshot
aktivieren und den realen HTTPS-Weg prüfen. Der alte reine C/E-Dienst ist
**kein** zulässiger Rückfall auf dem Dreidateibaum; bei Störung F-Schreibzugriff
stoppen und mit einer kompatiblen F-Version wiederaufnehmen. Niemals
`comments.json` entfernen, um einen alten Dienst passend zu machen.
Der Betriebsauftrag und die tatsächlichen Belege bleiben getrennt vom Merge.

## F-D07 · Umsetzungsgrenze

Ein zusammenhängendes Umsetzungspaket umfasst Dienst-/Provider-/Adminpfad,
Frontend, kleine gezielte Regressionen und aktualisierte Betriebsanleitung.
Aktive Snapshotdaten von v3 bis v6 liefern die stabilen IDs. Kein neues Spiel- oder
Produktionsdatenformat, keine automatische Berichtserstellung, keine
Berechtigungsänderung bei Vormerkungen und keine Verwaltung roher Vorschläge.
Echte Betriebsdaten, VPS und Liveveröffentlichung werden ausschließlich im
gesondert beauftragten Betriebsschritt verändert.

Die konkrete Modulauswahl, dauerhaften versus einmaligen Prüfungen,
UI-Verifikation und das spätere Betriebsgate stehen im aktuellen F-Paket
in [#974](https://github.com/venomenon328/picross/issues/974). Eine vorbereitete
Dokumentationsänderung bestätigt keine dieser Produktprüfungen.
