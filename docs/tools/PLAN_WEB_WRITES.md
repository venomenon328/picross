# PLAN-WEB-C · Vormerkungen und rohe Motivideen

Zuständigkeit: Schreibaktionen, getrennte Betriebsdaten, Freischaltcode und
KI-Pflegeweg der [Planungswebsite](PLAN_WEB.md).
**C mit [PR #983](https://github.com/venomenon328/picross/pull/983), CAS-Fix mit
[#989](https://github.com/venomenon328/picross/pull/989) und E mit
[#992](https://github.com/venomenon328/picross/pull/992) integriert.**
[Einrichtung und Wiederaufnahme](../../server/plan_web/README.md) gehören zum gesonderten Betriebsauftrag. Auftrag und Paketstand stehen in
[#974](https://github.com/venomenon328/picross/issues/974).
Die [fachliche C-Freigabe](https://github.com/venomenon328/picross/issues/974#issuecomment-7359065189)
und [Zugriffsentscheidung D01](https://github.com/venomenon328/picross/issues/974#issuecomment-7361506758)
sind entschieden. Die bestehende C/E-Schnittstelle wird hier beschrieben.
Der [F-Anmerkungsvertrag](PLAN_WEB_COMMENTS.md) spezifiziert die öffentliche Kommentierung, dritte Datendatei und v2-Projektion.
Für F gelten die dort explizit definierten Erweiterungen; bestehende
C/E-Antworten und Vormerkungsrechte bleiben kompatibel. Bei Umsetzung und
Betrieb den aktuellen Paketstand prüfen.

C bleibt ein zusammenhängendes Paket aus Oberfläche, kleinem VPS-Dienst,
geschlossenem Datenvertrag, gezielten Prüfungen und Betriebsanleitung.
Keine Spielkonten, Datenbankplattform, automatische KI oder Berichtserstellung,
keine Kapitelneugliederung und keine Änderung von Spiel-/Produktionsdaten.
Prüfstand und Betriebsfreigaben sind im zuständigen PR und Issue dokumentiert.

## Öffentlicher Zugriff und Schreibberechtigung

Lesen der Website einschließlich aktueller Vormerkungen und Einreichen eines
rohen Motivnamens sind öffentlich. Nur Setzen, Ändern und Aufheben einer
Vormerkung erfordern eine gültige Bearbeitungsfreigabe. Kein Benutzerkonto,
Benutzername oder erneuter Passwortschutz für den gesamten Planungsbereich.
Die zusätzlich freigegebenen [F-Anmerkungen](PLAN_WEB_COMMENTS.md#f-d01--fachlicher-umfang-und-bedienung)
werden öffentlich gelesen, hinzugefügt und gelöscht; ihr Schreibpfad
benötigt ebenfalls keinen Bearbeitungsmodus.

Die Oberfläche bietet dezent **Bearbeiten freischalten**, ein Codefeld und
**Auf diesem Gerät merken** (standardmäßig aus). Aktive Freigabe und
**Bearbeitungsmodus verlassen** sind erkennbar. Ein fehlender oder abgelaufener
Zugang löscht weder die Auswahl noch bereits gespeicherte Vormerkungen.
Die tatsächliche Autorisierung erfolgt bei jeder Mutation im Dienst.

### Freigabe- und Sessionvertrag

- Ein gemeinsamer zufälliger Code mit mindestens 128 Bit Entropie und ein
  unabhängiger Signaturschlüssel mit mindestens 256 Bit bleiben ausschließlich
  serverseitig außerhalb Repository und Webroot. Codevergleich in konstanter
  Zeit; das Formular überträgt ihn nur im HTTPS-Body. Kein Code in URL,
  Protokoll, Snapshot, HTML nach der Eingabe oder Browserpersistenz.
- Cookie `__Secure-plan_web_edit`, `Secure; HttpOnly; SameSite=Strict`,
  ohne `Domain`, `Path=/planung/api/`. Ein anderer konfigurierter Basis-
  pfad ändert den Cookiepfad entsprechend. Kein `__Host-`-Präfix mit diesem
  engen Pfad. Nur ein ausdrücklich isolierter Loopbacktest darf einen
  abweichenden Testcookienamen ohne Secure verwenden.
- Cookieinhalt: Base64url ohne Padding des kanonischen JSON-Objekts
  `v,sid,auth_epoch,iat,exp`, Punkt, Base64url-HMAC-SHA256 über dessen
  codierten ersten Teil. `v=1`; `sid` ist ein zufälliger 256-Bit-Wert,
  `auth_epoch` eine zufällige 128-Bit-Generationskennung, beide Base64url
  ohne Padding. `iat,exp` sind ganzzahlige UTC-Unixsekunden.
  Feste Feldmenge, Signatur, Generation, `iat <= jetzt < exp`,
  exakt zwölf Stunden oder 90 Tage zwischen iat und exp sowie Widerruf
  prüfen. `remembered` folgt dieser gebundenen Dauer.
- Ohne Merken: Browser-Sessioncookie ohne Max-Age/Expires und höchstens
  zwölf Stunden absolute Gültigkeit. Mit Merken: 90 Tage absolute Gültigkeit,
  entsprechendes Max-Age und Expires. Keine gleitende Erneuerung.
  Die Browserwiederherstellung kann Sessioncookies erhalten; serverseitiger
  Ablauf bleibt deshalb maßgeblich.
- Ein Codewechsel rotiert Code, `auth_epoch` und Schlüssel als eine
  kontrollierte Konfigurationsaktion. Alle früheren Freigaben werden ungültig.
  Der Dienst akzeptiert danach ausschließlich die neue Generation.
- Logout widerruft die aktuelle SID serverseitig bis zu deren Ablauf und
  löscht erst nach dauerhaftem Widerruf das Cookie mit demselben Pfad.
  Ein zuvor kopiertes Cookie darf anschließend keine Mutation autorisieren.
  Wiederholter Logout bleibt erfolgreich; bereits vor Logout dauerhaft
  ausgeführte Schreibaktionen werden nicht rückgängig gemacht.
- Eine kleine persistente Sicherheitsdatei außerhalb Repository/Webroot
  hält Widerrufe und noch wirksame Rate-Limit-Zähler. Sie ist keine zweite
  Vormerkungs-/Ideenquelle und benötigt keinen Datenbankdienst. Ein separates
  stabiles Lockfile schützt Read-modify-write; atomarer Ersatz mit fsync
  bestätigt den Schreibabschluss. Abgelaufene Einträge werden entfernt.
  Ein normaler Neustart erhält Freigaben und Widerrufe. Fehlende/beschädigte
  Sicherheitsdaten sperren Freischalten und Mutationen; keine automatische
  Initialisierung als leere Widerrufsliste. Wiederherstellung erfolgt
  bewusst mit neuer Generation und Schlüssel. Öffentliche statische Inhalte
  bleiben verfügbar.

### CSRF, Herkunft und Begrenzung

Alle HTTP-Mutationen verlangen die exakt konfigurierte öffentliche Origin,
`Content-Type: application/json` (optional UTF-8-Charset) und
`X-Plan-Web-Request: 1`. Fehlende/fremde Origin sowie `Origin: null`
werden abgewiesen. Keine fremden CORS-Origins und keine method override-
Parameter. Das gilt auch für Freischalten und öffentliche Rohideen.
Vormerkung und Logout verlangen zusätzlich `X-CSRF-Token`, gebunden an SID
und aktuelle Authgeneration. Der Token wird über die gleiche Origin aus
`GET session` bezogen und nur im Arbeitsspeicher gehalten. Er ist ein
43 Zeichen langer Base64url-String ohne Padding, HMAC-SHA256 über
`"plan-web-csrf-v1|" + sid + "|" + auth_epoch` mit dem Signaturschlüssel.
Ursprungskontrolle ersetzt niemals die Bearbeitungsfreigabe.

Der Dienst startet mit folgenden konfigurierbaren positiven Standardgrenzen;
Änderungen werden in der Betriebsanleitung begründet:

| Anfragegruppe | Grenze |
| --- | --- |
| Freischalten, erfolgreiche und erfolglose Versuche | 10 pro 15 Minuten und Client-IP; 100 pro 15 Minuten insgesamt. |
| Öffentliche Rohideen-POSTs, einschließlich Wiederholungen | 20 pro zehn Minuten und Client-IP; 200 pro Stunde insgesamt. |
| Vormerkungsmutationen | 60 pro Minute und Session; 300 pro Minute insgesamt. |
| Öffentliche API-Leseanfragen | 120 pro Minute und Client-IP. |

Zeitfenster sind UTC-ausgerichtete feste Intervalle; jede Anfrage verbraucht
alle einschlägigen Kontingente. Bei Überschreitung `429` mit Sekundenwert in
`Retry-After`, ohne GitHub-Schreiben. Ein vom Dienst kontrollierter,
begrenzter Wiederholungsversuch ist keine neue Browseranfrage.
Client-IP nur vom verbundenen bekannten Reverseproxy übernehmen; beliebige
Forwarded-/X-Forwarded-For-Header nicht vertrauen. IP-Zähler dürfen als
serverseitig abgeleitete Schlüssel mit begrenzter Lebensdauer geführt werden.
Keine Requestbodies, Codes, Cookies, CSRF-/GitHub-Tokens in Logs.

## Datenautorität und Umstellung

| Daten | Einzige zuständige Quelle nach Einführung |
| --- | --- |
| Integrierte Rätsel, Definitionen und Bilder | Bestehende autoritative Quellen in `main`. |
| Offizielle Ideen, Kapitel und fachliche Eignungen | Redaktionelle Quellen in `main`, normaler Entwicklungsworkflow. |
| Aktuelle Kapitelvormerkungen | `plan-web-data:planning/reservations.json`. |
| Rohe Ideeneingänge und Bearbeitungsstand | `plan-web-data:planning/idea-inbox.json`. |

C/E verwendet einen kleinen eigenständigen Datenbaum mit genau den beiden
regulären JSON-Dateien. Die freigegebene [F-Einführung](PLAN_WEB_COMMENTS.md#f-d06--kompatible-einführung-der-dritten-datei)
ergänzt ausschließlich `planning/comments.json` und erhält die Lesbarkeit der
alten Zweidatei-Historie. Kein Main-Codebaum, keine Workflows, kein Merge
nach `main` und kein PR pro Klick. Repository, Branch und Schreibpfade sind
serverseitig festgelegt. Browserparameter können sie nicht verändern.
Ein Branchname allein beschränkt einen GitHub-Token nicht auf diesen Branch.

### Kontrollierte Migration

Vor Einführung Rätsel- und Ideenbeurteilungen von einem ausdrücklich
gebundenen Main-Commit vollständig lesen. Auf der Vorbereitungsbasis gibt es
96 Rätsel- und 81 Ideenbeurteilungen, jeweils ohne gesetztes `preferred`;
17 Kapitel. Diese Zahlen sind kein festes Testorakel.

Der Initialisierer arbeitet standardmäßig lesend und meldet Quellenhashes,
gesetzte Werte und einen vollständigen Übernahmeplan. Ein gesonderter
Betriebsauftrag autorisiert erst dessen Anwendung:

1. Vorhandene Rätselvormerkungen gegen den aktivierten C-Bericht prüfen,
   einschließlich ungültiger Altwerte. Geprüfte gültige Werte einmalig
   übernehmen; ungeklärte Werte blockieren die Initialisierung bis zur
   dokumentierten Entscheidung. Keine stille Löschung oder Umdeutung.
2. Gesetzte Ideen-`preferred` blockieren die automatische Umstellung
   ebenfalls mit ID/Liste. C bietet keine Kandidatenvormerkung; der Betreiber
   entscheidet über ihre Erhaltung/Zuordnung gesondert. Ein leerer geprüfter
   Bestand benötigt keine weitere Entscheidung.
3. Den Datenbranch nur bei Abwesenheit mit beiden validierten Dokumenten und
   Migrationsbindung anlegen. Bei Wiederaufnahme vorhandenen Stand lesen:
   identische Quellen-/Inhaltsbindung bestätigen und gespeicherte
   Migrationszeit/Import-IDs wiederverwenden. Vorhandene spätere Daten
   erhalten; fremde/abweichende Initialisierung konkret melden.
   Neue Uhrzeit oder UUIDs eines Wiederholungsversuchs sind kein
   Abweichungsgrund. Niemals überschreiben.
4. Nach bestätigter Übernahme ist ausschließlich der Datenbranch aktuell.
   Der Berichtsbau und der normale Dienststart führen keine Migration aus.

C führte `picross-plan-web-report-v3` ein. Neue Berichte verwenden
`picross-plan-web-report-v6`. Die fachlichen
Quellbeurteilungen behalten ihr bisheriges `preferred`-Feld ausschließlich
zur expliziten Altübernahme; neue redaktionelle Pflege setzt es nicht mehr.
Der Generator übernimmt es seit v3 **nicht** in die ausgegebenen Beurteilungen und
liest keinen Datenbranch. Seine Ausgabe-Beurteilung hat bis v5 exakt
`status,note,matches` mit den bisherigen Bedeutungen, für Rätsel und Ideen,
ab v6 zusätzlich `familiarity`.
Er validiert die pensionierte bevorzugte Kapitelreferenz nicht mehr als
aktive fachliche Bedingung; die getrennte Migration meldet auch ungültige
Altwerte vollständig. Andere Beurteilungsfehler bleiben Berichtsbaufehler.
Die Browseraggregation verwendet einen eigenen Betriebsdatenzustand statt
mutierter Beurteilungen. v4 ergänzt gegenüber v3 ausschließlich die
[Hintergrundressource pro Rätsel](PLAN_WEB.md#rätseldetail-und-hintergrund-plan-web-h-b).
v5 ergänzt die manifestgebundenen Kapitelbilder gemäß
[Kapitelvertrag](PLAN_WEB_CHAPTERS.md#chapter-06--asset-and-rollout-boundary).
v6 ergänzt [Planungsziele, Meilenregel und Bekanntheit](PLAN_WEB.md#planungsziele-meilen-und-bekanntheit-kamp-p).
Vormerkungen, Anmerkungen, Rohideen und ihre API-Antworten bleiben unverändert.
Die API-Basis wird ohne neues Feld aus dem vorhandenen `snapshot.baseUrl`
und `api/v1/` abgeleitet. Ist baseUrl null oder ihre Origin nicht die der
angezeigten Seite, bleibt die Vorschau statisch und sendet keine API-Anfrage.
Ein vollständiger isolierter Diensttest stellt einen passenden aktiven
Testbericht am gebundenen Produkt-Head bereit, ohne ihn live zu publizieren.
Manifestprüfung und Aktivierer unterstützen v1 bis v6. v1 und v2 bleiben
statische Altsnapshots. Der Dienst akzeptiert ausschließlich einen
manifestvalidierten aktiven Bericht von v3 bis v6 als Schreibkontext.
Ein Dienst oder Aktivierer von vor KAMP-P lehnt v6 ab.
Beim Wechsel von oder zu einem dieser schreibfähigen Formate muss der
gemeinsame Pending-Marker vorhanden, gültig und leer sein. Snapshotkennung
und Manifesthash binden den Kontext weiterhin. Neue Writes mit altem Kontext
bleiben Konflikte, gebundene Wiederholungen folgen ihrem bestehenden Vertrag.
Bei beschädigtem oder fehlendem aktiven Bericht liefert der Dienst den
bestehenden Ausfallstatus.

## Vormerken eines Rätsels

Integrierte sichtbare Rätsel können auf jedes ihrer als `passend` oder
`denkbar` beurteilten Kapitel vorgemerkt werden, solange das Kapitel im
aktiven Bericht vorhanden ist. Bei `assessed` ist die Vormerkung gültig.
Bei `stale` bleiben die gespeicherten Empfehlungen ausdrücklich als
prüfbedürftig auswählbar und speicherbar; die bestätigte Vormerkung hat
`validity=needs_review` und `reason=assessment_stale`. Sie zählt erst nach
aktueller bestätigter Beurteilung derselben Beziehung als gültig. Andere
Kapitel, `unreviewed`, `unresolved`, `no_fit`, ausgeblendete oder entfernte
Rätsel erlauben keine neue Kapitelvormerkung. Die Oberfläche zeigt beide
Eignungsstärken und den Prüfstatus in der Auswahl. Höchstens eine Vormerkung
je Rätsel, unabhängig von mehreren Eignungen. Änderung zeigt bisheriges und
neues Kapitel, bevor bewusst gespeichert wird.

In other suitable chapters, the puzzle remains in the normal suitability pool
with explicit text **Bereits für … vorgemerkt**; color or a tooltip alone is
insufficient. Count a valid reservation only in its selected chapter. Suitability,
the unique inventory and official ideas remain distinct from reservations;
a reservation is not a final campaign assignment. The
[chapter presentation contract](PLAN_WEB_CHAPTERS.md) owns the reservation basis
for cards and distributions. Its [unreserved puzzle filter](PLAN_WEB_CHAPTERS.md#chapter-03--unreserved-puzzle-filter)
uses the current compatible read state for the shared selection in Kampagne
and Bestand. The service keeps the same state, validity and mutation semantics.

Speichererfolg erst nach bestätigter dauerhafter Datenbranchänderung.
Antwortverlust ist kein Erfolg. Details, Kapitel-/Bestandslisten und Zähler
werden danach gemeinsam aus dem neuen Betriebsdatenzustand aktualisiert,
einschließlich wieder geöffneter beziehungsweise über die Dialoghistorie
zurückgeholter Ansichten. Kein neuer Berichtsbau.

Prüfbedürftige Einträge bleiben sichtbar und aufhebbar, auch wenn Rätsel
oder Kapitel aus dem aktiven Bericht entfernt wurden. Eine kompakte Liste
solcher Vormerkungen führt deshalb zu einer Aufhebung mit ihrer tatsächlichen
ID und Revision. Keine neue reguläre Vormerkung auf ein entferntes Rätsel.
Eine Aufhebung erhält einen Datensatz mit `chapter_id: null`.

Beim Laden, erneuten Fokussieren und auf ausdrückliches Aktualisieren den
Betriebsstand frisch lesen. Ein alter Tab überschreibt keine fremde Änderung.
Bei Konflikt aktuellen Zustand und Aktualisierungsweg zeigen; keine
automatische erneute Benutzerentscheidung. Für einen neuen bewussten Versuch
eine neue Operations-ID und die frisch gelesene Eintragsrevision verwenden.

Die Oberfläche ermittelt ihren eigenen ReportContext aus der Publikations-
kennung und den Bytes ihres Snapshotmanifests. Weicht eine State-/Mutations-
antwort davon ab, werden keine neuen Zählungen mit dem alten Kapitelbestand
vermischt: Bericht als veraltet kennzeichnen, Vormerkungsbearbeitung stoppen
und den aktuellen Einstieg anbieten. Rohideen bleiben unabhängig verfügbar.
Lese- und Schreibantworten über eine geordnete Zustandsfolge anwenden;
vor einer Mutation begonnene verspätete Reads dürfen deren Ergebnis nicht
überschreiben. Keine Eintragsrevision rückwärts anwenden und SHA-Werte nicht
als chronologisch sortierbare Zahlen behandeln. Ein frischer Read löst
widersprüchliche Antworten auf.

## Eintragen einer Motividee

Das Formular hat als einzigen fachlichen Eingang den Motivnamen. Stabile
Eingangs-ID wird vor dem ersten Absenden technisch erzeugt, Zeit und Status
setzt der Dienst. Nach NFC-Normalisierung und äußerem Whitespace-Trim sind
1–160 Unicode-Skalarwerte zulässig; keine Steuerzeichen, Zeilenumbrüche oder
isolierten Surrogate. Innere Leerzeichen und Groß-/Kleinschreibung bleiben
erhalten. Texte werden ausschließlich als Text ausgegeben.

Rohe Eingänge sind keine offiziellen Kandidaten und erhöhen weder Ideen-
noch Kapitelpotenzial oder Fertigstellung. Keine Maße, Beschreibung,
Kategorie, Typ, Schwierigkeit oder KI-Ausarbeitung beim Absenden.
Gleichlautende Eingänge mit unterschiedlichen IDs bleiben getrennt bis zur
beauftragten Kuration.

Gleiche Eingangs-ID und gleicher normalisierter Name liefern denselben
Eingang, auch nach dessen späterem Abschluss. Gleiche ID mit anderem Namen
ist ein Konflikt. Die Oberfläche erhält den noch unbestätigten Namen und
die ID für eine Wiederholung (höchstens in der tabbezogenen sessionStorage,
niemals zusammen mit Geheimnissen); nach Erfolg bietet sie eine Quittung
mit Eingangs-ID und abfragbarem Status. Keine allgemeine öffentliche
Rohideenverwaltung erforderlich.

## Geschlossenes Datenformat

Alle nachfolgenden Objekte haben exakt die aufgeführten Felder; keine
unbekannten oder doppelten Schlüssel. JSON ist UTF-8 ohne BOM, ohne nichtendliche
Zahlen. Gespeicherte Dateien haben LF und eine Abschlusszeile.
Booleans sind keine Ganzzahlen. Revisionen und Zähler sind sicher
darstellbare Ganzzahlen bis `9007199254740991`; Überlauf ist ein Fehler.
Fehlend und `null` sind nicht austauschbar.

| Kurztyp | Definition |
| --- | --- |
| `SHA` / `Hash` | 40 / 64 kleine Hexzeichen. |
| `UUID` | Kanonische kleingeschriebene UUIDv4; kryptografisch zufällig erzeugt. |
| `UTC` | Tatsächlich gültiges `YYYY-MM-DDTHH:MM:SSZ`, serverseitige Zeit. |
| `PuzzleID` | `pz-[a-z0-9][a-z0-9-]{0,59}`. |
| `ID` | Stabile vorhandene Kapitel-/Ideenkennung nach `[a-z][a-z0-9]*(?:-[a-z0-9]+)*`, höchstens 128 Zeichen. |
| `Revision` | Positive Ganzzahl; nur erwartete Revision darf für nie angelegte Einträge 0 sein. |
| `ReportContext` | Exakt `snapshot_id,manifest_sha256`; Kennung `<positive Laufnummer>-<positiver Versuch>-<SHA>`, Hash über die tatsächlichen Manifestbytes. |

Kanonisches JSON für Operationshashes: UTF-8, Schlüssel lexikografisch sortiert,
`ensure_ascii=false`, keine unnötigen Leerzeichen, Separatoren `,` und `:`,
keine Abschlusszeile und keine Zahlen außerhalb obiger Grenzen. Keine weitere
Textnormalisierung nach der definierten Normalisierung des Motivnamens.

### planning/reservations.json

Top-Level exakt `format,migration,entries`:

- `format = "picross-plan-web-reservations-v1"`.
- `migration` exakt `source_main,puzzles_sha256,candidates_sha256,completed_at,imported_puzzles`.
  SHA des geprüften Mainstands, Hashes beider ursprünglicher Beurteilungsdateien,
  UTC-Abschlusszeit und nichtnegative Anzahl importierter Rätselvormerkungen.
  Gesetzte Ideenwerte müssen vor Abschluss ausdrücklich geklärt sein.
  Migration ist danach unveränderlich.
- `entries`: Objekt nach PuzzleID. Kein Eintrag bedeutet Revision 0 und
  keine Vormerkung; das ist verschieden von einer gespeicherten Aufhebung.

Jeder Eintrag hat exakt:

| Feld | Inhalt |
| --- | --- |
| `chapter_id` | ID oder `null`. |
| `revision` | Revision, beginnt mit 1, steigt bei jeder neuen bestätigten Aktion um 1. |
| `updated_at` | UTC. |
| `report_context` | ReportContext der ausgeführten Aktion. |
| `last_operation` | Exakt `id,payload_sha256`: UUID und Hash des kanonischen fachlichen Requests. |

Für die Hashbildung einer Vormerkung sind die Felder exakt
`kind,puzzle_id,chapter_id,expected_revision,report`,
mit `kind="reservation"` und dem unveränderten ursprünglichen Requestinhalt.
Die Operations-ID wird getrennt gebunden. Importierte Einträge verwenden
eine initiale UUID, Revision 1 und denselben Requesttyp mit erwarteter Revision
0 am aktiven C-Bericht. Die einmalige Migrationsbindung unterscheidet den
Import von einem Webklick.

Gültigkeit wird beim Lesen aus dem aktiven Bericht abgeleitet, nicht als
zweite veränderliche Wahrheit gespeichert. Öffentliche `ReservationView`
hat exakt `puzzle_id,chapter_id,chapter_name,revision,updated_at,validity,reason`.
`chapter_name` ist der aktuelle Name oder `null`.
`validity` ist `valid`, `cleared` oder `needs_review`.
Bei `chapter_id=null` immer zuerst `cleared` mit
`chapter_name=null,reason=null` ableiten, auch bei entferntem Rätsel.
Bei `valid` ist `reason=null`; andernfalls erster zutreffender
Grund in dieser Reihenfolge: `puzzle_missing`, `puzzle_hidden`,
`chapter_missing`, `assessment_unreviewed`, `assessment_stale`,
`chapter_ineligible`. Ein vorhandenes Kapitel ohne aktuelle passende/
denkbare Beziehung fällt bei aktueller Beurteilung unter den letzten Grund.
Die Schreibzulässigkeit ist davon getrennt: eine frühere Empfehlung bei
`assessment_stale` darf vorläufig gespeichert werden, aber kein Kapitel ohne
solche Beziehung und kein fehlendes oder ausgeblendetes Objekt.

### planning/idea-inbox.json

Top-Level exakt `format,entries`, mit
`format="picross-plan-web-idea-inbox-v1"`.
`entries` ist ein Objekt nach UUID, der öffentlichen Eingangs-/Request-ID.
Jeder Eintrag hat exakt `name,created_at,updated_at,revision,status,resolution,last_operation`.

- `name` ist der normalisierte Motivname und bleibt unveränderlich.
  `created_at` bleibt erhalten; `updated_at` folgt der letzten Statusänderung.
- Initial `revision=1,status="open",resolution=null,last_operation=null`.
  Jede erfolgreiche neue Statusaktion erhöht die Revision einmal.
- `status` ist genau `open,accepted,duplicate,rejected`.
  Nur `open` geht regulär in einen der drei abgeschlossenen Zustände über.
  Keine öffentliche Statusänderung, Löschung oder Namensänderung.
- `accepted`: `resolution` exakt `candidate_id,integration_commit`.
  Offizielle Ideen-ID und verifizierter Main-Integrationscommit; keine URL
  oder bloße PR-Nummer als Ersatz.
- `duplicate`: `resolution` exakt `kind,id,reason`;
  `kind=candidate|puzzle|inbox`, ID passend zu dieser Art, nachvollziehbarer
  nichtleerer Klartextgrund mit höchstens 500 Skalarwerten. Kein Selbstverweis
  und keine zyklische Inboxverweisung; die referenzierte ID existiert am
  geprüften Quellstand. Diese Existenzprüfung gilt beim Abschluss.
  Spätere Dateireads prüfen die gespeicherte Form, nicht erneut die Existenz
  gegen aktuelles Main; eine spätere fachliche Entfernung entwertet den
  historischen Doppelungsabschluss nicht.
- `rejected`: `resolution` exakt `reason`, gleiche Textgrenze.
- Nach Abschluss `last_operation` exakt `id,payload_sha256`.
  Hash über `kind,entry_id,expected_revision,status,resolution` mit
  `kind="idea-resolution"`. Gleiche letzte Aktion ist idempotent;
  anderer Abschluss eines bereits geschlossenen Eingangs ist ein Konflikt.

`IdeaView` hat exakt `entry_id,name,created_at,updated_at,revision,status,resolution`;
keine privaten Betriebs-/Operationsdaten. Beide Betriebsdateien werden vor
Verwendung vollständig validiert. Schutzgrenze je Datei 8 MiB; Überschreiten
sperrt weitere Schreibaktionen konkret, ohne Kürzung oder Löschung.
Eine spätere Aufbewahrungs-/Archiventscheidung ist ein eigener Auftrag.

## Berichtskontext, Konkurrenz und Wiederholung

### Aktiver Bericht und Veröffentlichung

Der Dienst liest den tatsächlichen Einstieg über die strenge bestehende
`active_identifier`-Prüfung und validiert das zugehörige unveränderliche
Snapshotverzeichnis samt Manifest. Keine vom Browser gelieferte Datei/URL
öffnen und keine unveröffentlichten Main-Beurteilungen nachladen.
Quellcommit allein reicht als Kontext nicht: erneute Veröffentlichungen
desselben Commits haben eigene Kennungen und Manifestbytes.

Für `GET state`, Vormerkungen und Migration hält der Dienst das vorhandene
`.plan-web.lock` geteilt vom Lesen des aktiven Kontexts bis zum gebundenen
Read beziehungsweise GitHub-Schreibabschluss. Der Aktivierer hält dasselbe
Lock exklusiv. Session-, Rohideen- und reine Inbox-Pflegeoperationen benötigen
keinen Bericht und nehmen dieses Lock nicht. Begrenzte Netzwerk-/Lockwartezeit
verhindert unbegrenztes Hängen; ein Timeout beweist jedoch keinen Abbruch
einer bereits bei GitHub angenommenen Mutation.

Deshalb erhält jede abgesendete Vormerkungsmutation zuvor einen dauerhaft
gesicherten technischen Schreibmerker außerhalb des Webroots. Ein eigener
stabiler Writerlock serialisiert die lokalen Vormerkungswrites. Die Merkerdatei
hat exakt `format,operation`, mit `format="picross-plan-web-pending-v1"`.
`operation=null` bedeutet keine offene Aktion; sonst gilt eine geschlossene Form:

- Vormerkung: exakt `kind,expected_head,operation_id,puzzle_id,payload_sha256,report,started_at`,
  mit `kind="reservation"`, SHA, UUID, PuzzleID, Hash, ReportContext und UTC.
- Erstinitialisierung: exakt `kind,target_commit,source_main,report,started_at`,
  mit `kind="initialization"`, SHA des bereits vollständig geprüften
  Datencommits, SHA der Migrationsquelle, ReportContext und UTC.
  Vor bedingter Branchneuanlage dauerhaft setzen. Keine Webmutation zulassen,
  solange die Initialisierung offen ist.

Der Merker enthält keine zweite Vormerkungsdatei. Aktivierer und Dienst
verwenden denselben konfigurierten Merkerpfad; fehlender/beschädigter Zustand
blockiert C-Aktivierungen und Vormerkungen, statt Freigabe vorzutäuschen.

Vor einem Berichtswechsel prüft der Aktivierer unter seinem exklusiven
Berichtslock den Merker und lehnt bei offener Aktion kontrolliert ab.
Nach normalem Readback wird der Merker atomar dauerhaft geleert. Bei Timeout
oder Prozessabbruch bleibt er trotz Freigabe der Prozesslocks erhalten.
Wiederaufnahme klärt ihn vor einer weiteren Vormerkungsaktion:
eigene gespeicherte Operation nachweisen, oder einen vom erwarteten Head
fortgeschrittenen gültigen Datenstand nachweisen. Eine noch ausstehende
Mutation mit dem alten expectedHeadOid kann dann nicht mehr angewendet
werden. Ohne eigene Operation und bei unverändertem Head bleibt das Ergebnis
ungewiss; ein negativer GET allein leert den Merker nicht. Eine begrenzte
Wiederholung derselben ursprünglichen Operation am selben erwarteten Head
kann den Ausgang eindeutig machen. Fehlt dafür der ursprüngliche Payload,
nur lesend klären oder den konkreten Zustand an den Betreiber übergeben.
Keine neue Auswahl oder Aktivierung um diese Sperre herum ausführen.
Headfortschritt allein bestätigt dabei keinen Speichererfolg; ohne
nachgewiesene eigene Operation bleibt deren Ergebnis Konflikt/unbestätigt.

Beim Initialisierungsmerker die exakte Zielref zurücklesen und den
vorgeprüften Zielcommit beziehungsweise dessen gültige Nachfolge samt
Migrationsbindung nachweisen. Eine abwesende Ref nach Timeout ist kein
Nachweis endgültiger Nichtausführung. Nur dieselbe bedingte Neuanlage mit
demselben Zielcommit wiederholen; vorhandene fremde Bindung nicht ersetzen.
Unklarer Abschluss erhält auch hier den Merker und sperrt Aktivierung.

Lockreihenfolge für Vormerkungen und Initialisierung: geteilter Berichtslock,
dann Writerlock. Das gilt ebenfalls für Startup-Recovery, Retry, Neubindung
und Leeren; vor Leeren muss noch exakt der untersuchte Merker vorliegen.
Aktivierung: exklusiver Berichtslock, dann Merkerprüfung. Sicherheitsdatei
und deren Lock sind davon getrennt. Bei Wiederholung zuerst prüfen, ob der
Request bereits gespeichert ist, bevor eine neue Aktion bewertet wird.

Ein neuer Bericht macht eine weiterhin gültige gespeicherte Vormerkung nicht
pauschal ungültig. Eine **neue** Mutation mit altem Kontext wird jedoch
zurückgewiesen, auch wenn die gewählte ID noch existiert.
Ungültig gewordene Einträge bleiben prüfbedürftig erhalten und werden nicht
als gültige Kapitelvormerkung gezählt. Aufheben ist mit aktuellem Kontext und
korrekter Eintragsrevision auch für verwaiste Einträge möglich.

### Atomarer GitHub-Weg

Der Dienst benutzt serverseitig
[`createCommitOnBranch`](https://docs.github.com/en/graphql/reference/commits#createcommitonbranchinput)
mit `expectedHeadOid`, festem Repository und `refName="plan-web-data"`.
Ein vorheriger GET plus normaler REST-Refupdate oder ein lediglich so benanntes
Connector-`expected_sha` ohne belegte atomare Semantik genügt nicht.

1. Datenbranch-Head H frisch lesen und beide Dateien exakt an H laden.
   Vollständigen erlaubten Baum, reguläre Dateimodi und Datenformen prüfen.
   Inhaltlich unveränderte Blobs dürfen anhand ihrer SHA wiederverwendet
   werden, niemals ein ungeprüfter alter Head als aktueller Ausfallersatz.
2. Rechte, ursprünglichen Operationsinhalt und Eintragsrevision prüfen,
   bei Vormerkungen zusätzlich den Berichtskontext. Nur die für die konkrete Operation zuständige Datei verändern;
   alle fremden Einträge unverändert erhalten. Neuer Commit hat Parent H.
3. Genau diese Dateibytes über `fileChanges.additions` und
   `expectedHeadOid=H` übertragen, keine Deletions. Keine beliebigen Pfade,
   Committexte, Main-Schreiboperationen oder Action-Dispatches aus Eingaben.
4. Erzeugten Commit unabhängig nachlesen: alleiniger Parent H, genauer
   erlaubter Diff und Dateibytes, Operations-ID, Revision und Datenbranch-
   Erreichbarkeit. Ein inzwischen weitergerückter Head muss den bestätigten
   Commit enthalten. Erst dann Erfolg zurückgeben.
5. Bei Headkonflikt frisch lesen. Höchstens zwei Wiederholungen nach dem
   ersten Versuch, nur bei unverändertem betroffenem Eintrag und
   gegebenenfalls gültigem Berichtskontext. Bei Vormerkungen den Merker
   vor jedem Versuch an den tatsächlich erwarteten Head binden.
   Änderung desselben Eintrags ist ein sichtbarer Konflikt.
   Andere Einträge und die jeweils andere Datei dürfen dabei erhalten bleiben.

Die letzte identische Vormerkungsoperation liefert ein bestätigtes Replay
ohne neue Revision. Gleiche letzte ID mit anderem Payload ist Konflikt.
Eine ältere Operation nach einer Folgeänderung erhält Revisionskonflikt,
niemals eine Rücksetzung. Es gibt keine Garantie, jede beliebig alte Aktion
als historischen Erfolg erneut auszugeben; dafür wird kein zusätzliches
Operationsjournal eingeführt. Die Eingangs-ID einer Rohidee bleibt dagegen
dauerhaft an ihren ursprünglichen Namen gebunden.

Bei verlorener/unklarer Upstreamantwort zuerst gebunden zurücklesen.
Keine blinde Wiederholung. Wird die eigene Operation gefunden, das gespeicherte
Ergebnis bestätigen; andernfalls nur mit ursprünglicher ID/Revision und
nachgewiesen unverändertem Eintrag begrenzt neu versuchen. Wenn bereits eine
Folgeänderung den Ursprung nicht mehr eindeutig erkennen lässt, Konflikt
statt behauptetem Erfolg. Ist kein verlässlicher Readback möglich, bleibt
das Ergebnis unbestätigt und der Nutzer erhält einen Wiederholungsweg.

Dienstneustart verliert keine bestätigten Betriebsdaten. GitHub-Ausfall
kennzeichnet den Vormerkungsstand als nicht verfügbar. Bereits gezeigte Daten
dürfen sichtbar als zuletzt gelesen erhalten bleiben, aber nicht als aktuell
gezählt oder zum unbestätigten Schreiben verwendet werden. Keine Rückkehr
zu `assessment.preferred`.

## HTTP-Vertrag

Gleiche Origin wie die Website; Basis standardmäßig `/planung/api/v1/`,
unabhängig vom versionierten Snapshotpfad. Die konfigurierbare Basis wird
beim Berichtsbau gebunden und enthält keine Zugangsdaten. Alle API-Antworten,
einschließlich Fehler, tragen `Cache-Control: no-store`,
`Content-Type: application/json; charset=utf-8` und
`X-Content-Type-Options: nosniff`. Keine HTML-Fehlerseiten als API-Erfolg.

Anfragen haben höchstens 4 KiB Body. JSON-Parser prüft Feldmengen und Grenzen
vor jeder Mutation. Keine fachlichen Queryparameter; unbekannte Pfade,
Methoden oder Parameter sind Fehler. Kein öffentlicher allgemeiner GitHub-Proxy.
Alle unten aufgeführten Antwortobjekte sind geschlossen.

| Methode und relativer Pfad | Zugang, Anfrage und Erfolg |
| --- | --- |
| `GET state` | Öffentlich. Antwort `api_version,report,data_head,observed_at,reservations`; `api_version=1`, ReportContext, SHA, UTC, Array aller ReservationViews einschließlich aufgehobener/prüfbedürftiger Einträge. Frischer gebundener Datenbranchread. Erweiterte Projektion siehe unten. |
| `GET session` | Öffentlich erreichbar, gleiche Origin. Antwort `api_version,editing,expires_at,remembered,csrf_token`; boolesche Freigabe, UTC oder null, boolesches Merken, Token oder null. Ohne gültige Freigabe false/null/false/null. |
| `POST unlock` | Öffentlich, Herkunftsschutz. Exakt `code,remember`; Code als String mit höchstens 128 Zeichen, boolesches Merken. Erfolg 200 mit Sessionantwort und Cookie. Code niemals zurückgeben. |
| `POST logout` | Leeres Objekt; Herkunftsschutz und bei gültiger Session CSRF. Dauerhafter Widerruf, Cookieablauf; 200 mit inaktiver Sessionantwort. Ohne gültige Session ebenfalls idempotent inaktiv, niemals neue Freigabe. |
| `PUT reservations/<PuzzleID>` | Bearbeitungsfreigabe und CSRF. Exakt `operation_id,expected_revision,report,chapter_id`; UUID, nichtnegative Revision, ReportContext, ID oder null. Erfolg 200. |
| `POST ideas` | Öffentlich, Herkunftsschutz. Exakt `request_id,name`; UUID und Motivname. Neuer bestätigter Eingang 201, identischer vorhandener Eingang 200. Keine weiteren fachlichen Formularfelder. |
| `GET ideas/<UUID>` | Öffentliche Quittungsabfrage für die konkrete Eingangs-ID; 200 mit IdeaView in unten genanntem Antwortformat. Die Einzelquittung bleibt berichtsunabhängig. |

### PLAN-WEB-E · Projektionen

Ohne Projektionsheader gelten die bestehenden geschlossenen Antworten. Genau
ein Requestheader `X-Plan-Web-Projection: expanded-v1` erweitert ausschließlich
die folgenden Erfolge. Sie behalten `api_version=1` und setzen
`Vary: X-Plan-Web-Projection`. Für die F-Erweiterung ist
[`expanded-v2`](PLAN_WEB_COMMENTS.md#f-d03--öffentliche-http-schnittstelle-und-kompatibilität)
gesondert definiert. Andere Verwendungen und doppelte Werte ergeben
`400 invalid_request`.

| Route | Zusätzliche Felder zur bisherigen Form |
| --- | --- |
| GET state | `open_ideas` |
| PUT reservations/&lt;PuzzleID&gt; | `observed_at,reservations,open_ideas` |
| POST ideas | `observed_at,open_ideas` |

Öffentliches `GET ideas` ohne Projektionsheader liefert exakt
`api_version,data_head,observed_at,open_ideas`, mit dem öffentlichen Leselimit,
ohne Berichtssperre. Jede offene Liste umfasst alle offenen Eingänge, jeweils
exakt `entry_id,name`, neueste Erstellungszeit zuerst, bei Gleichstand nach
aufsteigender ID. Quittung und Listen einer Antwort stammen vom selben frisch
validierten Head. Ein bereits abgeschlossener Eingang erscheint nur in seiner
Quittung. Bei einem Berichtfehler kann der Client die Liste getrennt lesen.
Ein erfolgreicher State mit abweichendem Bericht enthält sie bereits.
Daten-/GitHub-Fehler führen zu einem sichtbaren Ausfall.

Laden, erneuter Fensterfokus und manuelles Aktualisieren verwenden normalerweise
den gemeinsamen State. Gleichzeitige Aktualisierungen teilen die laufende Anfrage.
Der Client ordnet Vormerkungs- und Inboxantworten getrennt ihren Datenheads zu.
Nach einer bestätigten oder unbestätigt gebliebenen Ideeneinreichung
verwirft der Client Inboxantworten aus Reads, die vor Abschluss des POST
gestartet wurden. Bei ausstehender Bestätigung kennzeichnet er die zuletzt
gelesene Liste auch bei geschlossenem Formular. Nach einer unbestätigten
Vormerkung mit blockiertem Readback zeigt er keine aktuellen Vormerkungszahlen
und sperrt die Bearbeitung bis zum frischen Read. Bestätigte erweiterte
Writes aktualisieren die zugehörigen Ansichten direkt. Bei einem älteren
Dienst bleibt die Speicherquittung gültig und ein Hinweis auf die
Dienstaktualisierung sichtbar.

### Gebündelter Providerread

Eine GraphQL-Abfrage folgt der festen Branchref zu Commit, Eltern, Rootbaum,
Unterbaum und beiden Blobs. Modus, Pfade, Objektbindung, rekonstruierte
Git-Baum- und Blob-SHAs, Bytezahlen und Dokumentformen werden geprüft.
Trunkierter oder fehlender Blobtext wird ausschließlich nach der gebundenen
Blob-SHA nachgeladen. Die Dateigrenze beträgt weiterhin 8 MiB je Datei.
Ein threadsicherer Cache hält höchstens 16 MiB und 256 bereits verifizierte
Bytefolgen. Jeder Request erhält eigene geparste Dokumente.

Im Normalfall genügen ein frischer Read für beide Listen, ein Read für Replay
und drei Aufrufe für eine Speicherung einschließlich Bestätigung. Nach
`expectedHeadOid`-Mutation folgt ein unabhängiger Refread. Bei weitergerücktem
Head wird der eigene Commit separat geprüft und nötigenfalls seine
Erreichbarkeit verglichen. Der Merker verwendet den bereits bewiesenen
Parentpfad unter den bestehenden Locks. Providerlimits verzögern weitere
Upstreamaufrufe gemäß Retry-After bzw. Reset. Die isolierte Betreiberprobe
liefert Aufrufzahlen, gemeldete Read-Kosten und vorhandene Restkontingente.
REST-Aufrufe und GraphQL-Punkte werden getrennt ausgewertet.

Der authentifizierte REST-Refendpunkt unterstützt bedingtes Lesen. Ein
HTTP-304 setzt einen bereits am selben REST-Endpunkt erhaltenen Validator
und einen vollständig dazu gebundenen Snapshot voraus. Der gebündelte
GraphQL-Read liefert diesen Validator nicht. Der Dienst spart den zusätzlichen
REST-Zugriff zum Aufbau dieser Bindung und liest den Ref direkt mit den
Objekten. Es gibt keinen zeitbasierten Ersatz für den Frischenachweis.

### Einzelquittungen ohne Projektionsheader

Vormerkungserfolg hat exakt
`api_version,operation_id,replayed,applied_revision,data_head,report,entry`;
UUID, boolesches Replay, tatsächlich durch die Operation erzeugte Revision,
Datenhead, aktiver ReportContext und ReservationView. Nach Bestätigung des
eigenen Commits den aktuellen Datenhead lesen und die Antwort vollständig
daraus bilden; `entry` und `data_head` gehören exakt zusammen.
Eine inzwischen höhere Eintragsrevision wird als fremde Folgeänderung
sichtbar statt durch den eigenen alten Speicherstand ersetzt. SHA und
Eintragsrevision der bestätigten eigenen Aktion bleiben unterscheidbar. Ideen-POST/GET liefern exakt
`api_version,replayed,data_head,entry`; GET setzt `replayed=false`,
`entry` ist IdeaView und stammt exakt aus dem angegebenen Datenhead.
Gleiche offene Idee kann nach Kuration denselben Eingang mit seinem aktuellen
Abschlussstatus zurückgeben.

Bei `GET state` werden Bericht und Daten gemeinsam unter der Berichtssperre
klassifiziert. Berichtstand und `observed_at` bleiben sichtbare getrennte
Zeitangaben. Fehlt ein gültiger aktiver Bericht, antwortet dieser Endpunkt
mit konkretem Fehler; Session-/Rohideenendpunkte benötigen keine Eignungsdaten
und dürfen bei intakter eigener Voraussetzung weiter funktionieren.

### Fehler

Fehlerobjekt exakt `api_version,error`; `error` exakt
`code,message,retryable,report,current_revision,retry_after_seconds`.
`message` ist knapper Klartext ohne Geheimnisse. Nicht zutreffende letzte
drei Felder sind null; sonst ReportContext, nichtnegative Revision und
positive ganzzahlige Sekunden. Die Oberfläche unterscheidet Speichern,
fehlende Freigabe, Eingabefehler, Konflikt und unbestätigten technischen Fehler.

| HTTP | Geschlossene Fehlercodes und Bedeutung |
| --- | --- |
| 400 | `invalid_request`: Syntax, unbekannte/fehlende Felder oder ungültiger Typ. |
| 401 | `unlock_failed`, `editing_required`: falscher Code bzw. fehlende/abgelaufene/widerrufene Freigabe. |
| 403 | `origin_rejected`, `csrf_rejected`. |
| 404 | `not_found`: unbekannter API-Pfad, fehlende Quittung oder nie vorhandenes Rätsel ohne aufhebbaren Eintrag. |
| 405 | `method_not_allowed`, mit Allow-Header. |
| 409 | `report_conflict`, `revision_conflict`, `operation_conflict`, `write_conflict`: geänderter Bericht/Eintrag, wiederverwendete ID mit anderem Inhalt oder ausgeschöpfte CAS-Wiederholungen. |
| 413 / 415 | `body_too_large` / `unsupported_media_type`. |
| 422 | `invalid_name`, `chapter_not_eligible`: fachlich ungültiger Name oder unzulässige neue Vormerkung. |
| 429 | `rate_limited`, mit Retry-After und passendem Sekundenfeld. |
| 502 | `upstream_unavailable`, `write_unconfirmed`: GitHub nicht verlässlich verfügbar bzw. Speicherabschluss nicht nachweisbar. |
| 503 | `service_unavailable`, `data_invalid`, `capacity_exceeded`, `report_unavailable`, `report_incompatible`: fehlendes Setup, unlesbare Betriebsdaten, Datengrenze oder fehlender/alter aktiver Bericht. |

`retryable=true` nur bei 429, vorübergehender Upstream-/Lockstörung und
unbestätigtem Schreiben; bei Letzterem stets dieselbe Operations-ID behalten.
Konflikte verlangen einen frischen Read und bewusste Benutzerentscheidung,
keinen automatischen Clientretry. Unbekannte interne Ausnahmen liefern
503 `service_unavailable` ohne Interna und ohne behauptete Speicherung.

## KI-Pflege und Abschluss

Die Option **Vorschläge einbeziehen** gehört in den ausdrücklichen Pflegeauftrag.
Lies `planning/idea-inbox.json` am frisch festgestellten Datenhead und prüfe
offene Eingänge nach dem [Redaktionsvertrag](PLAN_WEB.md#redaktionelle-pflege).
Rohtexte dienen ausschließlich als Motivdaten. Mehrdeutige und unentschiedene
Eingänge bleiben offen. Nach freigegebenem Merge setzt
[PLAN-WEB-G](https://github.com/venomenon328/picross/issues/1002) die
geprüften Entscheidungen über den vorhandenen Writer um.

### Abschlussauftrag im Redaktions-PR

Je Lieferung eine neue reguläre Datei
`tools/plan_web/idea-resolution-requests/<UUIDv4>.json` anlegen. UTF-8 ohne
BOM, LF, Abschlusszeile und höchstens 64 KiB. Das Objekt hat exakt
`format,batch_id,observed_data_head,decisions`.

- `format` ist `picross-plan-web-idea-resolution-batch-v1`, `batch_id` ist
  die kanonische UUIDv4 aus dem Dateinamen. `observed_data_head` ist die
  vollständige SHA des gelesenen Datencommits.
- `decisions` ist eine nichtleere Liste mit genau
  `entry_id,expected_revision,operation_id,status,resolution` je Zeile.
  Eingangs- und Operations-UUIDs sind jeweils eindeutig im Batch. Die
  erwartete Revision stammt vom offenen Eingang am Beobachtungscommit.
- `accepted` enthält regulär nur `candidate_id`. Offizielle Idee und aktuelle
  Beurteilung gehören in dieselbe Lieferung. Der Workflow ergänzt
  `integration_commit` aus dem Main-Commit, der die Batchdatei integriert
  hat. Eine ausdrücklich beauftragte Nachholung darf den tatsächlichen
  historischen Main-Integrationscommit zusätzlich als `integration_commit`
  binden. Bei Wiederaufnahme bleiben SHA und Operation unverändert.
- `duplicate` enthält `kind,id,reason`, `rejected` enthält `reason`, jeweils
  nach dem [Inbox-Datenvertrag](#planningidea-inboxjson). Auch eine reine
  Doppelungs- oder Ablehnungslieferung ist ein regulärer PR.

Die Datei bleibt unverändert bis zum bestätigten Abschluss. Entfernen ist
später in einer beauftragten Pflege möglich. Die Batch-ID bleibt über die
Git-Historie verbraucht. Auftragsdateien sind PR-Eingänge, der aktuelle
Bearbeitungsstand steht weiterhin ausschließlich im Datenbranch.

### Ausführung und Bestätigung

Der lesende Gatejob bindet neue Aufträge an die tatsächlichen
First-Parent-Integrationscommits im vollständigen Main-Pushbereich.
Der Schreibjob bindet den Auftrag erneut und verwendet
`Service.resolve`, `admin.verify_closure` und den atomaren GitHub-Provider.
Bei `accepted` gilt die Planungsdatenform des gebundenen Integrationscommits:
vor KAMP-P `picross-plan-web-v1` ohne `familiarity`, danach die aktuelle Form.
Der historische Datenbeleg muss in der aktuellen Datenlinie liegen. Jeder
Einzelabschluss validiert den frischen Betriebsbaum mit Inbox, Vormerkungen
und gegebenenfalls Anmerkungen. Der CAS verändert ausschließlich den
bezeichneten offenen Inboxeintrag. Die Bestätigung bindet Commit, Parent,
Dateibytes, Operation und Datenref. Unabhängige Einträge können trotz eines
Einzelkonflikts bestätigt werden. Ein solcher Gesamtlauf meldet einen Fehler.

Lies nach dem Merge die Laufzusammenfassung und den aktuellen Inboxstand.
Ein identischer Rerun verwendet dieselbe Operations-ID und bestätigt eine
bereits gespeicherte Entscheidung als Replay. Bei fremdem Abschluss den
Konflikt redaktionell prüfen. [Betriebsanleitung](../../server/plan_web/README.md#automatischer-vorschlagsabschluss-plan-web-g).

Für den Betreiberfallback nimmt `resolve REQUEST.json` weiterhin genau
`entry_id,expected_revision,operation_id,status,resolution` mit fertig
gebundener Integration an. Echte Statuskorrekturen abgeschlossener Eingänge
benötigen einen eigenen ausdrücklich begründeten Auftrag.

## Betrieb und Liefergrenzen

Umsetzung unter `server/plan_web/` (Dienst, GitHub-Adapter,
Session-/Datenvalidierung, Initialisierung/Pflege und Betriebsanleitung)
sowie den bestehenden Generator-/Frontend-/Aktivierungsdateien in
`tools/plan_web/`. Kleine Tests bleiben im ausgewählten Werkzeugumfang.
Keine Kopplung an `server/save_sync/`.

Der Dienst läuft unprivilegiert hinter einem gezielten Reverseproxy auf
Loopback. Die vorhandene Planungsvorlage muss den API-Präfix ausdrücklich
routen; ihre bisherige statische Allowlist lehnt diesen ab. Keine allgemeine
Proxyfreigabe, weiterhin öffentliche statische Ressourcen und gesperrte
Punkt-/Stagingdateien. Der Dienst benötigt Leserechte an Bericht und
bestehendem Aktivierungslock, eigene Sicherheitsdateien samt Schreibmerker
und Zugriff auf GitHub. Der C-Aktivierer benötigt lesenden Zugriff auf
denselben Merker. Vor C-Aktivierung müssen beide zusammenpassenden Versionen
eingerichtet sein. Die konkrete Live-Webserverkonfiguration wird im Betriebsauftrag
geprüft; die Nginx-Referenz ist keine Behauptung über den aktuellen VPS.

Zwei Ebenen bleiben ausdrücklich getrennt:

- **Vor Merge:** technische Umsetzung, CI und isolierte Dienst-/HTTP-/UI-
  Nachweise am gelieferten Head. Ein synthetischer GitHub-Adapter belegt
  Anwendung und Fehlerbehandlung, nicht reale Providerberechtigungen.
- **Vor Liveaktivierung:** Betreiber prüft mit dem vorgesehenen Credential
  den echten GraphQL-CAS-Weg einschließlich konkurrierender Änderung und
  Readback in einem ausdrücklich isolierten Testrepository mit ebenfalls
  fest gebundenem Branch `plan-web-data`.
  Anschließend aktuellen Migrationsplan, Datenbranchinitialisierung,
  Secrets/Sicherheitsdatei, Proxy/TLS, Aktivator-/Dienstversion und die
  wirkliche öffentliche/geschützte HTTP-Funktion nachweisen.

Datenbranch, Credential, Freischaltcode, VPS-Aktivierung und reale
Providerprobe werden weder in dieser Vorbereitung noch automatisch durch
einen Implementierungs-/Mergeauftrag eingerichtet. Die Umsetzung liefert
dafür konkrete ausführbare Anleitung und gezielt aufrufbare Probe.
Ein vorhandener statischer Preview-ZIP enthält keinen laufenden Dienst.
Bei Abschaltung bleibt der statische Bericht lesbar und die Bearbeitung
ehrlich nicht verfügbar; bestätigte Datenbranchinhalte bleiben erhalten.
Kein Rückweg über alte `preferred`-Werte und kein automatisches Löschen.

## Technische Vorbereitung und Prüfbedarf

Der Issue-Prüfplan ordnet Kennungen, Akteur und Gate zu. Für die Implementierung gelten Kern `docs`/`ci-required`, regulärer Windowsbau wegen
Werkzeug-/Frontendcode und das selektive Modul `tools.plan_web.writes`.
Berichtsgenerator und redaktionelle Daten wählen bei entsprechendem Diff ihre
[eigenen Module](../ci/CI_WORKFLOW_V2.md#package-plan).
`sync.server` gehört ausschließlich
zum Spielstanddienst. Keine automatischen Chromium-, Native-, Produktions-
oder Spiel-Deliveryläufe.

Gezielte kleine Dauerregressionen sichern geschlossene Formate und
Klartextausgabe, Rechte/CSRF/Sessionlebenszyklus, tatsächliche HTTP-Einstiege
mit isoliertem synthetischem GitHub-Gegenüber, CAS/Revision/Replay,
Berichtwechsel einschließlich verzögertem GitHub-Commit nach Timeout/
Dienstabbruch, Migration und Main-gebundenen Inboxabschluss.
Eine kleine Zustandsprobe verhindert alte Vormerkungen nach Rückkehr in
vorherige Dialogansichten, verspätete Leseantworten nach Speichern und
Mischanzeigen aus altem Bericht und neuem State. Keine echten Nutzerdaten und kein wachsender
realer Katalog als Testkorpus.

Einmalig am Produkt-Head: vollständiger HTTP-Speicherdurchstich einschließlich
Neustart/Antwortverlust/Konkurrenz; tatsächliche Bedienung in zwei Tabs,
breiter/schmaler Ansicht und über Dialoghistorie; isoliert geladene
Proxykonfiguration mit HTTP-Probe; verifizierte reale Berichtsvorschau.
Implementierer oder PR-Reviewer führt die Bedienprobe aus. Kein zusätzliches
persönliches Vor-Merge-Gate. Ein Screenshot allein ist keine Bedienprobe.

Technikoriginale nur für benannten aktuellen Reviewer, mit Commit, Dateihash,
Größe und Ablauf höchstens sieben Tage nach
[CI](../ci/CI_WORKFLOW_V2.md#runtime-and-artifacts). Standard `evidence.mode=none`.
Laufinterne Testdaten entfernen; einmalige Treiber enden nach dem
Reviewzweck. Die konkrete Liste dauerhafter Tests im Implementierungsplan
begründet festhalten. Keine neue allgemeine Kernlast und keine feste
maximale CI-Laufzeit-/Artefaktgröße.
