# SYNC: optionale Konten und gemeinsame Spielstände

Dokument-ID: `save-sync`
Status: `approved-specification`
Zuständigkeit: Konto-/Gastgrenze, synchronisierter Spielstand, Protokoll,
Konflikte und Wiederherstellung. Freigabe und Paketstatus: [#821](https://github.com/venomenon328/picross/issues/821).

## 1. Geltung und Liefergrenze

Der [isolierte Konto-/Snapshotdienst](../../server/save_sync/README.md) implementiert den Serverumfang von SYNC-A. SYNC-B
bindet die Windows-/Webclients an; SYNC-C umfasst den separat beauftragten
Livebetrieb und die persönliche geräteübergreifende Abnahme. Paketkriterien,
Prüfplan, Ausführungswahl und tatsächlicher Lieferstatus stehen im Issue.

Das bestehende lokale Saveformat und seine vollständige Validierung bleiben in
[P1 §6](PROTOTYPE_P1.md#6-speicherung-und-wiederaufnahme), die Browserpersistenz
in [WEB_HOSTING](../operations/WEB_HOSTING.md) maßgeblich. Dieser Vertrag ergänzt
eine äußere Konten-/Übertragungsschicht.

Der normale Spielstart nutzt v4 mit der unten beschriebenen v3-Slotstruktur. Altclients verwenden v1. Der in KAMP-A ausdrücklich geöffnete
Fortschrittsraum verwendet den unten beschriebenen v2-Weg. Hilfen, Wertung und die spätere
Kampagneneinführung regelt [CAMPAIGN](CAMPAIGN.md).

## 2. Produktgarantien

### SYNC-G01: vollständiger Betrieb ohne Konto

Der Gast in `picross · P1` speichert lokal im Raum
`user://p1/guest-spaces/v3/precampaign-v1/` mit Gastsave v3 und Journal v6.
Schema 1 unter `user://p1/saves/` gehört zum früheren Gastprofil. Windows und unterschiedliche
Browserorigins/-profile bleiben getrennt. Kein Syncrequest, Registrierungszwang
oder neues Onlinegate für Rätsel, Speichern und Wiederaufnahme.

Beim erneuten Öffnen im Web wartet das Buch für jede unterschiedliche
lokale Version aus Slots und Einträgen auf das eigene IDBFS-Ticket.
Der Gast kann bis zur Bestätigung nicht in ein Konto wechseln.
Nach einem Fehler fordert die lokale Wiederholung nur offene, fehlgeschlagene
Versionen mit neuen Tickets an. Alte oder fremde Antworten geben die
Bindung nicht frei. Ein Profilwechsel ersetzt den bisherigen Wartezustand.

### SYNC-G02: getrennte Kontoprofile und Offlinebetrieb

Eine Anmeldung aktiviert ein gesondertes lokales Profil, gebunden an
Serveridentität und unveränderliche Konto-ID. Dazu gehören Saves, Fortsetzen-
Merker, Syncmetadaten, offene Konflikte und dauerhaft gespeicherte Uploads.
Konten oder Server dürfen diese Daten nicht teilen. Gerätebezogene Anzeige-/
Fensterpräferenzen bleiben lokal; sie werden nicht als Spielstand synchronisiert.

Gast- und Kontospielstände bleiben getrennt. Der Client bietet keine Gastübernahme
an. Abmelden kehrt zum Gastprofil zurück. Ausstehende Kontodaten und die
ursprünglichen Bytes bereits gespeicherter Übertragungsaufträge bleiben bei
Abmeldung oder Tokenablauf für eine spätere Anmeldung erhalten.

Ein bereits lokal verfügbares Kontoprofil bleibt offline spielbar. Lokale
Save-/Recoverygarantien, im Web einschließlich bestätigtem IDBFS-Callback,
gelten auch dort. Uploadwarteschlange und unveränderliche ausstehende Requests
überstehen einen regulären Neustart. Netzfehler blockieren keinen erfolgreich
lokal gesicherten Stand; lokale Sicherungsfehler bleiben echte Savefehler.
„Lokal gespeichert“, „Synchronisierung ausstehend“, „Synchronisiert“ und ein
behebbarer Fehler/Konflikt müssen unterscheidbar sein. Ein Servererfolg bestätigt
nur die zugehörige lokale Generation, niemals später entstandene Änderungen.

### SYNC-G03: vollständige Fassungen statt Zellmerge

Ein Snapshot überträgt die Rätselidentität, Rasterrevision, Dimensionen, aktuelle
Zellen und die Durchgangsmerkmale `undo_used` und `completed`. Undo/Redo wirkt
über den resultierenden Fortschritt. History, Cursor, aktive Farbe und sämtliche
Ansichtsdaten bleiben im vollständigen lokalen Save. Eine identische Projektion
braucht keinen weiteren Upload. Der B2-Sender bündelt ausstehende
Fortschritte zu den [beschlossenen Sammelanlässen](https://github.com/venomenon328/picross/issues/821#issuecomment-7095903230).
Verschiedene Rätsel haben unabhängige aktuelle Stände. Für dasselbe Rätsel bleiben
konkurrierende Fassungen und die Schutzregeln für ausstehende lokale Fassungen
erhalten. Inkompatible Rätselrevisionen bleiben als solche erkennbar. Der Client
wendet nur vollständig validierbare Stände an.

Der Client zeigt ungelöste Konflikte und offene Fassungsentscheidungen im Status
an. Er bietet derzeit weder Vergleich noch Auswahl, Verwerfung oder
Wiederherstellung dieser Fassungen an. Er wählt bei einem Konflikt keinen
automatischen Gewinner. Serverprotokoll, Versionsbestand, Konfliktkandidaten
und Wiederholungsregeln gelten weiter.

### SYNC-G04: Reset, Inhalte und Abschluss

Im v3-Buchspieler veröffentlicht „Neuer Versuch“ einen frischen Snapshot mit erhaltener Bestleistung. Der Reset im v1-Protokoll ist eine eigene versionierte Operation. Eine fehlende
lokale Datei, ein leeres neues Profil oder der automatische lokale Rasterreset
nach [PE §9.3](../tools/PUZZLE_EDITOR.md#93-sicherer-automatischer-save-neustart)
sind keine Löschanweisung an den Server. Alte Rasterfassungen werden nicht
stillschweigend in neue umgeschrieben. Vor lokalem Revisionsreset bleiben im
Kontoprofil noch nicht übertragene alte Fassungen als eigene Syncdaten erhalten.

`completed` bezeichnet weiter den Abschluss dieses konkreten gespeicherten
Durchgangs und dieser Rasterrevision. v3 führt die dauerhafte Bestleistung
in `performance` und die typisierten Hilfevorgänge im Versuch. Der v1-Fortschritt
enthält ausschließlich den jeweiligen Durchgang.

## 3. SYNC-A: Dienst und kleine Kontofunktion

### SYNC-S01: abgegrenzte Technik

Der Dienst liegt unter `server/save_sync/`: Python/FastAPI, psycopg und PostgreSQL,
versionierte SQL-Migrationen, eigener Container-/Compose-Betrieb und eigene
Abhängigkeiten. Kein ORM-/Jobplattformzwang. Umsetzung bindet konkrete unterstützte
Versionen und Containerdigests; keine ungebundenen `latest`-Images. Der Buildkontext
bleibt im Serverbereich, ohne versteckte Abhängigkeit auf Spiel-/Produktionsdaten.

Ein eigener Compose-Projektname, eigenes DB-Volume und eigener DB-Benutzer trennen
Picross von Mise en Dice und Gridwords. Die Datenbank erhält keinen Hostport;
der API-Port bindet am Host nur Loopback. Öffentliches HTTPS kommt vom separat
konfigurierten Reverse Proxy. CORS erlaubt ausschließlich konfigurierte Weborigins.
Erlaubte Requestheader umfassen `Authorization`, `Content-Type` und
`X-Picross-Generation`; für den Webclient lesbar sind `X-Picross-Generation`
und `Retry-After`. Die konfigurierte API-Basis ist die feste Serveridentität
des lokalen Profils; eine Restoregeneration eröffnet kein neues lokales Profil.
HTTP ist nur für isolierte Loopback-/CI-Prüfungen zulässig. Proxyheader gelten
nur von ausdrücklich konfigurierten vertrauenswürdigen Proxys.

Der angebotene Host wurde für SYNC nicht geprüft. Eine Beispielkonfiguration
ist Lieferung; Installation, Domain, Secrets und Änderungen an laufenden Diensten
sind ein späterer Betriebsauftrag. Kein automatisches Deployment durch Merge.

### SYNC-S02: Zugang

Benutzername und Passwort genügen. Registrierung verlangt zusätzlich einen
einmaligen Einladungscode, den der Betreiber über einen lokalen Verwaltungsbefehl
erstellt. Einladungen gelten sieben Tage und werden atomar verbraucht. Kein
öffentlicher Adminendpunkt, Maildienst, OAuth oder gemeinsames Botkonto.

- Benutzername: ASCII `[a-z0-9][a-z0-9_-]{2,31}` nach alleiniger Umwandlung
  von ASCII-Groß- in Kleinbuchstaben; eindeutig, kein Trim oder weiterer Alias.
- Passwort: 8–128 Unicode-Codepunkte, höchstens 1024 UTF-8-Bytes; keine stille
  Normalisierung oder Kürzung. Argon2id über `pwdlib[argon2]`, Bibliotheksparameter
  dokumentieren; keine selbst entwickelte Passworthashfunktion.
- Einladung, Recoverycode und Sitzungstoken: jeweils 32 kryptografisch zufällige
  Bytes als ungepaddetes base64url, also 43 Zeichen. Serverseitig nur geeignete
  Hashes speichern. Codes/Tokens, Passwörter und Snapshotinhalte gehören nicht
  in Logs, URLs oder Repositorydateien.
- Sitzung: opaque Bearer-Token, an Konto und Gerät gebunden, 30 Tage ab Ausstellung
  gültig. Login auf einem bekannten eigenen Gerät ersetzt dessen bisherige Sitzung,
  ohne Spielstände, Requestsequenz oder letzte Antwort zu löschen. Andere Geräte
  bleiben angemeldet. Logout widerruft die betreffende Sitzung.
- Gerätekennung: vom Server erzeugte UUIDv4, niemals vom Client frei anlegbar
  oder wiederzuverwenden. Login kann eine bekannte eigene Gerätekennung erneut
  binden. Eine fremde/ungültige Kennung erzeugt keine Ersatzidentität. Ohne lokale
  Kennung entsteht ein neues Gerät; alte Uploads werden erst nach Bestandsabgleich
  bewusst neu vorbereitet, nicht blind umnummeriert.
- Authendpunkte begrenzen Versuche: Standard höchstens 10 je normalisiertem
  Benutzernamen und 100 je Quell-IP innerhalb 15 Minuten. Grenzen zählen auch
  unbekannte Namen, liefern `429` mit `Retry-After` und gelten pro Dienstbestand,
  nicht unabhängig je Worker. Konfiguration darf diese Betriebsgrenzen ändern;
  ausgelieferte Werte und ihr Test sind zu dokumentieren.

Bei Registrierung wird ein Recoverycode einmal angezeigt. Recovery mit
Benutzername, Code und neuem Passwort verbraucht den Code, ändert das Passwort
und widerruft alle Sitzungen atomar. Ein neuer Code wird einmal zurückgegeben;
Spielstände und Gerätewasserstände bleiben erhalten. Eine angemeldete Person
kann mit erneuter Passwortbestätigung einen neuen Recoverycode erzeugen, wodurch
der alte ungültig wird. Das deckt auch eine verlorene Registrierungs-/Recovery-
Antwort ab: mit dem bekannten Passwort erneut anmelden und Code neu erzeugen.
Recoverycodes haben keine Zeitablauffrist, gelten aber nur einmal.

## 4. Protokoll und Daten

### SYNC-P01: gemeinsame Grenzen und Identität

Protokoll v1 verwendet UTF-8-JSON, `application/json` und `/v1`. Fehlende Pflicht-
felder, unbekannte Schlüssel/Enumwerte, doppelte Schlüssel, ungültiges UTF-8,
NaN/Infinity und unzulässiges `null` sind Fehler. Keine stillen Typkonvertierungen.
Ganzzahlig bedeutet eine endliche JSON-Zahl ohne Bruchteil im jeweils angegebenen
Bereich, niemals Boolean; Obergrenze ist `9007199254740991`. Zeiten sind serverseitige
UTC-Zeitpunkte als RFC3339-String mit `Z`, nur Anzeige-/Betriebsinformation.

Konto- und Geräte-IDs sind kanonische kleingeschriebene UUIDv4-Strings. Rätsel-IDs
sind 1–128 Zeichen aus `[A-Za-z0-9_-]`, ohne Pfadbedeutung; der Client bestätigt
zusätzlich die exakte registrierte Inhalts-ID. Identität ist `(account_id, puzzle_id)`.
Die Konto-ID stammt aus der Sitzung, nie aus einem frei wählbaren Uploadfeld.
Fremde Ressourcen sind nicht lesbar oder auflistbar; ihre Existenz wird nicht
durch unterschiedliche Ressourcenantworten offengelegt.

| Version | Bedeutung |
| --- | --- |
| `format = "picross-sync/v1"` | Äußerer Übertragungsvertrag. |
| `save.schema = 1` | Bestehender lokaler Savevertrag. |
| `definition_revision` | Rasterrevision; bei Snapshot gleich dem inneren Savefeld. |
| `server_revision` | Monotoner Zähler pro Konto/Rätsel; erste angenommene Fassung 1, nie angelegt 0. |
| `request_seq` | Monotoner Mutationszähler pro Konto/Gerät, erste Anfrage 1. |

Der aktuelle Stand ist Snapshot oder Resetmarker. Der Zähler und ein aktueller
Resetmarker werden durch Historienbereinigung niemals entfernt oder auf 0 gesetzt.
Serverrevision und Definitionsrevision sind nicht austauschbar. Entfernen eines
alten Payloads erzeugt keine neue fachliche Revision und hebt keine Sperre auf.

### SYNC-P02: Mutationsform und atomare Ergebnisse

`POST /v1/puzzles/{puzzle_id}/mutations` enthält genau die vier gemeinsamen Felder
`format`, `request_seq`, `base_server_revision`, `operation` plus die Felder der
jeweiligen Zeile. `request_seq >= 1`, `base_server_revision >= 0`; andere Zahlen
in dieser Tabelle sind ebenfalls sicher darstellbare ganze Zahlen.

| `operation` | Zusätzliche Pflichtfelder | Wirkung |
| --- | --- | --- |
| `snapshot` | `save`: `picross-progress/v1` nach P04 | Aktuellen Fortschritt anbieten. |
| `reset` | `definition_revision`: Zahl >= 1 | Bewussten Reset für diese Rasterrevision anbieten. |
| `resolve` | `candidate_id`: UUIDv4 | Genau diesen erhaltenen Konflikt zum aktuellen Stand machen. |
| `discard` | `candidate_id`: UUIDv4 | Genau diesen Konflikt ausdrücklich verwerfen; aktuellen Stand nicht ändern. |
| `restore` | `history_revision`: Zahl >= 1 | Genau diese noch gespeicherte frühere Fassung erneut zum aktuellen Stand machen. |

Bei `snapshot`/`reset` stimmen Basis und, falls ein aktueller Stand existiert,
Rasterrevision überein: neue aktuelle Fassung, `server_revision + 1`. Bei abweichender
Basis **oder** Rasterrevision bleibt der aktuelle Stand unverändert und der
vollständige angebotene Snapshot/Reset wird als Konfliktkandidat gesichert.
Das gilt auch für eine unerwartet höhere Basis; keine Annahme durch Clientzeit.

`resolve` und `restore` sind ausdrückliche Entscheidungen und dürfen auch eine
andere Rasterrevision auswählen; der Spielclient darf dennoch nur mit seiner
Definition vollständig validierbare Daten anwenden. Beide verlangen die aktuelle
Basis und erzeugen eine neue Serverrevision. Die vorige aktuelle Fassung wird
Historie. Bei `resolve` wird nur der gewählte Kandidat nach erfolgreicher Übernahme
entfernt; andere Kandidaten bleiben bestehen. `discard` verlangt ebenfalls die
aktuelle Basis, entfernt nur den benannten Kandidaten und erhöht keine Serverrevision.
Veraltete Auswahl, falsches Rätsel oder fehlender Kandidat ändern nichts.

DB-Transaktion und Sperren/bedingte Updates umfassen Kontingent, aktuellen Stand,
Historie/Konflikt, Gerätewasserstand und Antwortbeleg. Zwei konkurrierende neue
Schreiber auf derselben Basis können nicht beide neue aktuelle Fassung werden.
Ein `409` mit gespeichertem Kandidaten ist ein fachlicher Konflikt, kein
gescheiterter Transport: nur `candidate_id != null` bestätigt dessen Speicherung.
Kann der Server den Kandidaten nicht speichern, behält der Client seine Fassung
dauerhaft lokal und zeigt die fehlende Serversicherung.

### SYNC-P03: sichere Wiederholung

Je Gerät dauerhaft speichern: `last_request_seq`, SHA-256 des letzten verarbeiteten
Requests, HTTP-Status und exakten Antwortbody. Hashinput ist UTF-8 von Methode,
Newline, kanonischem API-Pfad, Newline und den unveränderten Requestbodybytes;
kein Tokenheader. Geräte-/Kontobindung kommt zusätzlich aus der DB-Zuordnung.

| Sequenz | Verhalten |
| --- | --- |
| `last + 1` | Einmal atomar verarbeiten und fachliche Antwort samt Wasserstand speichern. |
| `last`, identische Requestbytes | Gespeicherten Status/Body zurückgeben, keine erneute Mutation. |
| `last`, andere Bytes | `409 sequence_reused`, keine Änderung. |
| `< last` | `409 sequence_stale`, keine Änderung, auch nach Historienbereinigung. |
| `> last + 1` | `409 sequence_gap`, keine Änderung. |

Nach erfolgreicher Syntax-/Schema-/Authprüfung verbrauchen auch terminale
Fachantworten eine Sequenz: gespeicherter Konflikt, veraltete Auswahl, fehlende
historische Fassung oder ausgeschöpftes Kontingent. `400/401/413/415/422/429`,
Sequenzfehler und ein vor Commit zurückgerollter `5xx` verbrauchen keine Sequenz.
Eine verlorene Antwort ist keine Information über Commit/Verbrauch; der Client
wiederholt exakt die dauerhaft gespeicherten Bytes, bis das Ergebnis feststeht.
Anschließend wird erst die nächste Mutation vorbereitet. Keine parallelen
Mutationen desselben Geräts; verschiedene Geräte dürfen parallel schreiben.

Erneute Anmeldung/Tokenrotation verändert den Wasserstand nicht. Bei Verlust
lokaler Metadaten zuerst anmelden und Bestand abgleichen. Niemals alte Requests
unter neuer Sequenz/Identität automatisch als neue Entscheidung ausgeben.
Eine unbekannte Gerätekennung wird bei Mutationen nicht implizit angelegt.

### Gerätebeleg und ausdrücklicher Abbruch (B2)

GET /v1/device/checkpoint liest unter dem Kontolock ausschließlich das
Sitzungsgerät. Die Antwort picross-device-checkpoint/v1 bindet account_id,
device_id, last_request_seq, last_request_hash, response_status und response_body.
Die letzten drei Felder sind bei Sequenz null leer (JSON null). Sonst enthält
response_body den unverändert gespeicherten UTF-8-Text. Ein Wiederholungsbeleg
muss Methode, Pfad und Originalbytes über den P03-Hash bestätigen.

POST /v1/device/abandon erwartet picross-request-abandon/v1 mit request_seq,
expected_last_request_seq, request_hash und puzzle_id. Dieselbe bereits
verbrauchte Sequenz mit demselben Hash liefert den bestehenden Beleg. Für die
nächste freie Sequenz speichert der Dienst unter dem Originalhash einen
terminalen 409-Receipt mit rejected/request_abandoned und liefert den
Checkpoint mit HTTP 200. Rätselbestand, Historie und Konflikte bleiben dabei
erhalten. Die im Abbruchreceipt beobachtete Revision bestätigt keinen Upload.
Restore verlangt weiterhin einen vollständigen Bestandsabgleich.

### SYNC-P04: strukturelle Saveprüfung und Aussagegrenze

Das innere Objekt `save` hat genau acht Pflichtfelder. `format` ist
`picross-progress/v1`, `definition_id` entspricht dem URL-Rätsel und
`definition_revision` ist eine positive sichere Ganzzahl. `width` und `height`
liegen jeweils zwischen 1 und 50. `cells` enthält genau Breite × Höhe
sichere Ganzzahlen ab −1 und höchstens acht verschiedene positive Farb-IDs.
`undo_used` und `completed` sind boolesch. Zusätzliche Felder, null-Werte und
der frühere Vollsave ergeben `422 invalid_request` vor dem Sequenzverbrauch.

`progress_structure_checked` bestätigt diese Struktur. Palette und Lösung kennt
der Dienst nicht. Die B2-Übernahme validiert gegen die eigene Definition.
Gleicher Fortschritt erhält History und Ansicht. Ein übernommener anderer Stand
beginnt mit einer lokalen Ausgangsmatrix und leerer History am Cursor 0. Eigene
gültige Ansicht und Farbe bleiben erhalten. Der Empfang gehört zum B2-Paket.

### SYNC-P05: HTTP-Schnittstelle

Die Umsetzung liefert einen geschlossenen, versionierten OpenAPI-Vertrag mit
den folgenden Requests/Antworten; keine weiteren Produktfunktionen über freie
Zusatzfelder. Alle unten genannten Objektfelder sind Pflicht. Nur ausdrücklich
als nullable bezeichnete Felder erlauben `null`. Listen sind auch leer zulässig.

| Methode und Pfad | Request / Erfolg |
| --- | --- |
| `POST /v1/auth/register` | Exakt `username`, `password`, `invitation`, `device_name`; `201 Session`. |
| `POST /v1/auth/login` | Exakt `username`, `password`, `device_name`, `device_id` (UUID oder null für neues Gerät); `200 Session`. |
| `POST /v1/auth/logout` | Bearer, kein Body; `204`, Token widerrufen. |
| `POST /v1/auth/recover` | Exakt `username`, `recovery_code`, `new_password`; `200 Recovery`. Danach normal anmelden. |
| `POST /v1/auth/recovery-code` | Bearer, exakt `password`; `200 Recovery`, vorheriger Code ungültig. |
| `GET /v1/account` | Bearer; exakt `account_id`, `username`, `device_id`, `last_request_seq`. |
| `GET /v1/puzzles` | Bearer; `List` mit `Inventory`-Einträgen, nur eigenes Konto, einschließlich Rätseln mit Konflikten ohne aktuellen Stand. |
| `GET /v1/puzzles/{id}` | Bearer; `Record` oder `404`, falls nie angelegt. |
| `GET /v1/puzzles/{id}/history` | Bearer; `List` mit früheren `Summary`-Einträgen, absteigende Revision. |
| `GET /v1/puzzles/{id}/history/{revision}` | Bearer; `Record` oder `404`, falls nicht mehr vorhanden. |
| `GET /v1/puzzles/{id}/conflicts` | Bearer; `List` mit `CandidateSummary`, aufsteigende Erstellzeit/ID. |
| `GET /v1/puzzles/{id}/conflicts/{candidate_id}` | Bearer; `Candidate` oder `404`. |
| `POST /v1/puzzles/{id}/mutations` | Bearer, SYNC-P02; `200 Mutation`, bei Fachkonflikt `409 Mutation`. |
| `GET /health/live`, `GET /health/ready` | Ohne Auth, kein Body; exakt `{"status":"ok"}` mit `200`, Ready bei nicht nutzbarer DB/Migration `503` mit `{"status":"unavailable"}`. Keine Infrastrukturdetails. |

`device_name` ist ein nichtleerer String mit höchstens 64 Unicode-Codepunkten,
ohne Steuerzeichen; rein beschreibend. Authrequests höchstens 16 KiB.

| Form | Exakte Felder und Bedeutung |
| --- | --- |
| `Session` | `account_id`, `username`, `device_id`, `token`, `expires_at`, `last_request_seq` (>= 0), `recovery_code` (nur Register String, bei Login null). |
| `Recovery` | `recovery_code`: neuer String. |
| `Inventory` | `puzzle_id`, `server_revision` (>= 0; 0 ohne aktuellen Stand), `conflict_count` (>= 0, höchstens konfigurierte Konfliktquote). |
| `Summary` | `puzzle_id`, `server_revision` (>= 1), `definition_revision` (>= 1), `kind` (`snapshot`/`reset`), `updated_at`, `device_id`, `device_name` (beschreibender Name zum Schreibzeitpunkt). |
| `Record` | Alle `Summary`-Felder plus `save` (bei Snapshot Objekt, bei Reset null), `validation` (`progress_structure_checked` bei Snapshot, null bei Reset). |
| `CandidateSummary` | `candidate_id`, `puzzle_id`, `base_server_revision` (>= 0), `definition_revision`, `kind`, `created_at`, `device_id`, `device_name` (beschreibender Name zum Schreibzeitpunkt). |
| `Candidate` | Alle `CandidateSummary`-Felder plus `save` und `validation` wie bei `Record`. |
| `List` | `items`: Liste der pfadspezifischen Form; `next_cursor`: opaker String oder null. |
| `Mutation` | `format`, `request_seq`, `outcome` (`applied`/`conflict`/`discarded`/`rejected`), `server_revision` (>= 0), `candidate_id` (UUID oder null), `code` (unten), `sequence_consumed` (Boolean). |
| `Error` | `code`: unten definierter String. Keine Geheimnisse oder Frameworkdetails. |

Listen erlauben ausschließlich `limit` (1–100, Default 100) und `cursor` (opaker,
servervalidierter Fortsetzungsschlüssel, 1–1024 UTF-8-Bytes; bei erster Anfrage
weglassen). Unbekannte Queryparameter sind `422`.
Puzzlelisten sortieren nach ID; Fortsetzung ist Schlüssel-basiert und nicht
offsetbasiert. Gleichzeitige Änderungen garantieren keinen Gesamtsnapshot über
mehrere Seiten; ein Client wiederholt den Abgleich vor Upload. Historie/Konflikte
sind ohnehin durch SYNC-P06 begrenzt. Cursor binden Konto und Listenart; fremde
oder ungültige Cursor sind `422` und öffnen keine andere Liste.

`Mutation.code` ist `ok`, `conflict_saved`, `revision_conflict`, `candidate_missing`,
`history_missing`, `conflict_limit`, `storage_limit`, `sequence_reused`,
`sequence_stale` oder `sequence_gap`. Nur `ok` ergibt `200`; andere ergeben `409`.
`conflict_saved` hat `outcome=conflict` und eine gespeicherte Kandidaten-ID,
`ok` bei `discard` hat `outcome=discarded`, sonst `applied`; andere Codes haben
`outcome=rejected`. Bei `code=ok` für `resolve`/`discard` nennt der Erfolg den
betroffenen Kandidaten; bei anderen `ok`-Ergebnissen und bei `rejected` ist das
Feld null. `conflict_saved` behält seine gespeicherte Kandidaten-ID.
Sequenzfehler haben `sequence_consumed=false`,
andere terminale Mutationsantworten true. Alle HTTP-Responses sind `no-store`.

Außerhalb terminaler Mutationsantworten gilt `Error`: `400 malformed_json`,
`401 authentication_failed`, `404 not_found`, `409 registration_unavailable`,
`413 payload_too_large`, `415 unsupported_media_type`, `422 invalid_request`,
`429 rate_limited`, `503 unavailable`. Falscher Benutzer, Passwort oder Recoverycode
ergeben denselben Authfehler; fremde Ressourcenschlüssel ergeben `404`. Bei
Registrierung sind ungültige/verbrauchte Einladungen und belegte Namen einheitlich
`registration_unavailable`. Fehler oder Timeout sind kein Sicherungsnachweis.

### SYNC-P06: begrenzte Historie und Kontingente

Default: aktueller Stand plus zehn frühere angenommene Fassungen je Rätsel
(gezählt werden gespeicherte Fassungen; v4-Zeitstände fasst [ZEIT-DIENST-B](#service-rules) zusammen);
maximal fünf offene Konfliktkandidaten je Rätsel. Überzählige älteste **angenommene**
Historienfassungen dürfen beim erfolgreichen Schreiben entfernt werden, offene
Konflikte nie automatisch. Bei voller Konfliktablage folgt `conflict_limit`
ohne neuen Kandidaten. Eine Auswahl, bewusste Verwerfung oder Historienrestauration
läuft ausschließlich über SYNC-P02 und die aktuelle Basis.

Ein Mutationsrequest ist höchstens 16 MiB UTF-8; dessen Grenze wird vor teurem
JSON-Aufbau geprüft. Authbodygrenze steht in SYNC-P05. Der gesamte gespeicherte
Snapshotbestand aus aktuell/Historie/Konflikten hat standardmäßig höchstens
512 MiB je Konto, maximal 2000 Rätsel und 100 registrierte Geräte. Berechnung auf
der tatsächlich gespeicherten UTF-8-Snapshotdarstellung, nach der regulären
Historienrotation der beabsichtigten Transaktion. Keine Komprimierung als Umgehung
der Eingangsgrenze. Metadaten haben die geschlossenen Formen dieses Vertrags.
Der Betreiber kann Quoten dokumentiert erhöhen; keine automatische Entfernung
aktueller Stände, Konflikte oder Gerätewasserstände zur Platzgewinnung.
Eine volle Gerätequote verhindert nur die Neuanlage eines Geräts und meldet
`409 registration_unavailable`. Login auf einem bekannten eigenen Gerät bleibt
möglich. Es gibt keine automatische Geräteentfernung, die Wasserstände verliert.

Bei Überschreitung `storage_limit`, ohne fachliche Änderung außer dem terminalen
Requestbeleg. Lokaler Fortschritt bleibt gültig; eine Transportgrenze macht aus
einem lokalen Save keinen defekten Save. Grenzsenkung entfernt keine Bestandsdaten.
Ein ausdrücklich gewähltes `discard` bleibt auch oberhalb einer nachträglich
gesenkten Quote zulässig: es entfernt nur den gewählten Kandidaten und fügt
keinen Payload hinzu. Für neue Stände/Kandidaten gelten die aktuellen Grenzen.
Tombstones und monotone Zähler bleiben erhalten. Sichern/Wiederherstellen umfasst
auch diese Metadaten; bloßes Kopieren aktueller Snapshotdateien genügt nicht.

## 5. Sicherung und Wiederherstellung

SYNC-A liefert ausführbare Betreiberbefehle für konsistenten PostgreSQL-Dump und
Restore in eine **leere, isolierte** Zieldatenbank einschließlich Schema/Migration,
Konten, Einladungen/Recovery, Sitzungen, Geräten/Wasserständen/Antwortbelegen,
aktuellen Ständen, Historie und Konflikten. Erfolgreicher Exit allein genügt nicht:
Restoreprüfung liest Werte, prüft die unten definierte Zugangsentwertung und
lässt nach kontrollierter Wiederanmeldung einen alten Request erneut abweisen
sowie einen neuen korrekt fortsetzen. Kein Restore in eine produktive DB im Testweg.

Backups liegen getrennt vom DB-Volume, mit eingeschränktem Dateizugriff. Der
Lieferumfang beschreibt tägliche Sicherung und Rotation mit sieben täglichen
und vier wöchentlichen Fassungen; vorhandene gültige Sicherungen werden erst
nach neuer erfolgreicher Sicherung rotiert. Automatische Einrichtung auf dem
realen Host bleibt SYNC-C. Dort müssen externe Kopie, Zugang und tatsächliche
Wiederherstellbarkeit nachgewiesen werden. Ein Dump auf derselben Maschine
ist kein Schutz gegen den vollständigen Verlust dieser Maschine.

Nach Rücksicherung einer älteren DB können zuvor bestätigte neue Stände und
Sequenzen fehlen; auch alte Passwörter und bereits verbrauchte Codes kämen zurück.
Der Restoreweg sperrt deshalb zunächst alle restaurierten Konten für normalen
Login und entwertet sämtliche Sitzungen, Einladungen und Recoverycodes. Ein lokaler
Betreiberbefehl stellt pro geprüftem Konto einen neuen einmaligen, an die neue
Generation gebundenen Recoverycode bereit. Nur Recovery mit diesem Code, neuem
Passwort und normaler Codeerneuerung
hebt dessen Sperre auf. Gesicherte Spielstände und Gerätewasserstände bleiben
erhalten. Ausgabe/geschützte Übergabe eines solchen Codes ist eine ausdrückliche
Betreiberhandlung; keine öffentliche Selbstfreischaltung mit alten Zugangsdaten.
Gesperrter Login ergibt den allgemeinen `401 authentication_failed`. Der Restore
ist erst nach atomarem Abschluss von neuer Generation, Kontosperren und
Zugangsentwertung für Anfragen bereit; ein Teilabbruch bleibt gesperrt.

Zusätzlich erzeugt der Restore eine neue serverseitige Instanzgeneration als
UUIDv4. Nach kontrollierter Wiederanmeldung ist vor weiteren Uploads ein
Bestandsabgleich erforderlich. Die Generation wird als zusätzlicher
Pflichtheader `X-Picross-Generation` auf allen `/v1`-Antworten ausgegeben und
bei authentifizierten Requests verlangt. Falsche Generation ergibt
`409 Error` mit `code=server_generation_changed`, ohne Mutation oder
Sequenzverbrauch; fehlender/ungültiger Header ergibt `422 invalid_request`.
Nur wenn die Generation wegen fehlender DB-Bereitschaft noch nicht ermittelt
werden kann, darf sie in einer `503 unavailable`-Antwort fehlen. Login/Register/
Recovery und Health verlangen den Header nicht. Kein automatisches Replay alter
Warteschlangen gegen einen zurückgesetzten Serverbestand. Gerätewasserstände aus
dem Dump werden trotzdem nicht genullt. Generation wechselt nur bei Restore,
nicht bei normalem Dienst-/DB-Neustart.

## Lokaler Profilkern und B2-Client im v1-Altpfad

[AccountProfile](../../game/model/account_profile.gd) ist der native Einstieg für
explizite Kontokontexte. Der Aufrufer liefert die konfigurierte HTTPS-API-Basis
und die vom Dienst erhaltenen Konto-, Geräte- und Generationskennungen.
`open(..., initialize=true)` ist ausschließlich für ein neu zugeordnetes Gerät
mit bestätigtem Wasserstand 0 vorgesehen. Die Neuanlage beansprucht ein noch
fehlendes Kontoverzeichnis. Das normale Öffnen prüft die vorhandenen Metadaten.
Der Root ist `user://p1/accounts/<SHA-256 der API-Basis>/<Konto-UUID>/`.
Die Profilinstanz kapselt SaveStore (`saves/`) und RecentPuzzle
(`recent-puzzle.json`). Aufrufer bearbeiten Kontodaten nur über diese Instanz.
Gerätepräferenzen und der Startpfad der Anwendung bleiben gerätelokal.

`journal.json` enthält Format `picross-local-sync/v3`, den vollständigen
JSON-Payload als UTF-8-Text und dessen SHA-256. Er bindet Kontext, erwartete
Servergeneration, lokale Generation, verbrauchte Sequenz, ausstehende
Fassungen/Entscheidungen, höchsten bekannten Stand pro Rätsel, einen vorbereiteten
Request, den letzten Antwortbeleg, Schreibabsicht, gesicherte alte Rasterbytes und
Abgleichsgrund. Mutationen halten während der kurzen lokalen Transaktion ein
exklusiv angelegtes Lockverzeichnis und prüfen den zuvor gelesenen Journalhash.
Ein zweiter, inzwischen veralteter Kontext muss erneut öffnen. Journalpublikation
schreibt einen Geschwistertemp, flusht, schließt, vergleicht alle Bytes und
ersetzt per Rename. Erst ein erfolgreicher Vergleich des Ziels schließt die
Publikation ab. Unter Windows öffnet der Helfer den unabhängigen Lesehandle
vor dem Schreiben und hält ihn über den Austausch. Der SHA-256 über sämtliche
Bytes und der Dateikennungsvergleich binden den gelesenen Inhalt jeweils an
den Kandidaten- und Zielpfad.

Unter Windows initialisiert ein Autoload vor der ersten Spielszene einen gemeinsamen
PowerShell/.NET-Prozess für Journal, Fortsetzen-Merker und die weiteren Aufrufer
des Metadatenaustauschs. Nach einmaligem Add-Type und Bereitschaftsmeldung erhält
der Helfer über eine private Pipe Auftragsnummer, Modus und beide absoluten Pfade
als Base64-Daten. Der geprüfte Temp erhält für die Übergabe einen einmaligen
Geschwisternamen. MoveFileExW verwendet WRITE_THROUGH, beim Ersetzen zusätzlich
REPLACE_EXISTING. Nur die passende Erfolgsantwort schließt den Austausch ab.

Für den Start gelten zehn Sekunden, für eine Auftragsantwort zwei Sekunden.
Bei fehlender oder unpassender Antwort schließt der Aufrufer vor der Fehlermeldung
seine Pipe. Ein noch vorhandener Kandidat kann auf den Tempnamen zurückgenommen
werden. Liegengebliebene Arbeitsnamen nehmen an der Wiederaufnahme nicht teil.
Unter dem gemeinsamen Windows-Mutex prüft der Helfer den Spielprozess und den
offenen Auftragskanal vor der Mutation. Er hält die Sperre bis zum Ende des
Austauschs. Andere Profilzugriffe passieren nach dem Erwerb des Lockverzeichnisses
denselben Mutex, bevor sie Journal oder Slot prüfen. Damit berücksichtigen sie
einen bereits ausgeführten Austausch auch bei verlorener Quittung. Der
Merkeraustausch und das vergleichende Löschen des Merkers verwenden denselben
Mutex. Der Neustart eines Helfers passiert ihn vor seiner Bereitschaft.
Beim regulären Beenden schließt der Player die Pipe und beendet seinen Helfer.
Ein Journalfehler führt in die bestehende Save-/Recoverybehandlung. Ein Fehler
allein beim Fortsetzen-Merker bleibt am separaten Metadaten-Retry sichtbar.

Vor Slotänderung sichert das Journal die vollständige Schreib-/Resetabsicht
einschließlich des SHA-256 der erwarteten Primarybytes bei einem Save. Je Rätsel
bindet es die letzte lokale Generation und einen Hash der Fortschrittsprojektion.
Bei unverändertem Hash wird der lokale Save bestätigt, während Warteschlange und
vorbereiteter Request ihre Identität behalten. Nur die acht P04-Felder gelangen
in sendefähige Snapshots. Ein Journal im Vorgängerformat `picross-local-sync/v1`
bleibt einschließlich Originalrequest unverändert für den Bestandsabgleich gesperrt.
Nach dem P1-Temp-/Backupweg liest der Kern das Primary bzw. die Abwesenheit
aller Resetziele zurück. Für Zell- und Ansichtssaves unter Windows kann derselbe
gesperrte Aufruf die zuvor vollständig validierten Bytes über den gehaltenen
Lesehandle nachweislich dem Primarypfad zuordnen. Intent und Rücklesung müssen
denselben vollständigen Hash besitzen. Erst dann veröffentlicht der Kern die
zugeordnete Generation.
Beim Wiederanlauf kann ein passendes Primary eine noch offene Absicht abschließen.
Eine widersprüchliche Teilrotation, fremde Metadaten oder ein nach hartem
Prozessabbruch stehengebliebener Lock sperren Änderungen bis zur Wiederherstellung.
Die Übergabe `reconciliation()` benennt den eigenen Root, das Journal und die
erhaltene Bindung. Bei einer ausdrücklich gewählten Wiederherstellung archiviert der Client
Originaljournal und vorhandene Slotbytes im Profil unter recovery/ mit ihrem
SHA-256. Der Benutzer bestätigt den Wiederanlauf nach neuer Authentisierung,
Gerätebeleg und paginiertem Bestandsabgleich. Ein noch ausführbarer Altrequest
erfordert einen dauerhaft gesicherten Abbruchauftrag. Einem bereits verarbeiteten
Original wird sein gespeicherter Beleg zugeordnet. Eine ältere Sequenz oder
Generation erhält einen Hinweis auf die unbekannte historische Wirkung.
Erhaltene lokale Slots bekommen den Status recovery_choice und bleiben für
die Übertragung gesperrt. Der Client zeigt den ungelösten Zustand im Status an.
Der Kern stiehlt keine Locks. Ein Backup verlangt weiterhin
ausdrückliche Reparatur. PE liest beim Rasterwechsel ausschließlich den
Profilmerker. Vor der Bereinigung werden ältere Slotbytes mit ihrem Hash ins
Journal übernommen. Vorbereitete Requests und Konfliktfassungen bleiben erhalten.

`save`, `reset` und `decision` geben eine lokale Generation bzw. 0 bei einem
Fehler zurück. `locally_confirmed` unterscheidet den abgeschlossenen nativen
Dateivorgang von einem noch ausstehenden Adaptercallback. Jede Rückmeldung ist
einmalig an ihren ursprünglichen Kontext und ihre Generation gebunden. Beim
nativen Wiederöffnen belegt das zurückgelesene Journal die dauerhaften Einträge.
Der jüngere Stand desselben Slots kann einen wartenden, bereits lokal bestätigten
Snapshot derselben Rasterrevision ablösen. Ausstehende Requests, explizite
Entscheidungen, alte Rasterrevisionen und abgewiesene Fassungen bleiben erhalten.

`prepare` benötigt die lokale Generation und eine ausdrücklich übergebene
Basisrevision. `resume_request` gibt den gespeicherten Auftrag zurück. Der
Sender verwendet Methode, Pfad, Generationsheader und `body.to_utf8_buffer()`
ohne erneute Serialisierung. Zugangsdaten kommen außerhalb dieses Bestands hinzu.
`receive` verlangt den Originalauftrag, die beobachtete Servergeneration,
HTTP-Status und den strikt dekodierten v1-Antwortbody. Ein Transportfehler lässt
den Auftrag offen. Ein verbrauchtes Ergebnis veröffentlicht Beleg, Wasserstand,
Slotstatus und Freigabe gemeinsam. Gesicherte Kandidaten behalten ihre ID,
abgelehnte Fassungen den angebotenen Fortschritt. Unverbrauchte
Sequenzfehler und eine andere Servergeneration sperren automatische Wiederholung.
Der spätere Bestandsabgleich entscheidet ausdrücklich über die weitere Verwendung.

### Account messages

[AccountMessages.DE](../../game/model/account_messages.gd) defines the stable keys and German defaults. Keep action feedback, profile and sync state separate. Resolve known local, protocol and transport failures by key. Use a generic account error for an unknown reason. Never display raw responses or credentials. Combine a conflict with another status exactly once.

The profile keeps the blocking reason as a key in memory. Existing save callers still receive the German diagnostic through `last_error()`. Recovery keeps the original German effect in the archive and supplies its key separately to the book. Language changes have no effect on persistence, request bytes, session binding or epoch checks. Resolve delayed results in the current language.

<a id="unresolved-inventory"></a>

### Unresolved inventory (SYNC-DIAG-A)

[Package decision](https://github.com/venomenon328/picross/issues/1426#issuecomment-7953292311). The client lists every inventory item it cannot apply, by puzzle ID. Each case holds the reason (`unknown` definition or incompatible grid `revision`), the local grid revision and the `definition_revision` of the server version. Both revisions of an unknown puzzle stay unknown, and the client sends no extra request for them. The general sync reason covers only transient and account-wide states.

- **Lifetime:** add or update a case as soon as it is found. Remove it only after a complete successful inventory pass of the same profile binding in which it no longer occurs. Uploads, offline phases and aborted passes remove nothing. A new binding (profile change, sign-out) starts empty. The list stays in memory and the next startup pass rebuilds it. It changes no save, journal, queue or sync occasion.
- **Catalog:** a short warning with the number of cases stands beside any other state or conflict, and alone where “Synchronisiert” would otherwise apply. Never report success while a case exists. A conflict still appears exactly once.
- **Details:** “Spielerkonto” shows one line per case below the sync status, with label, cause and, for a grid mismatch, both revisions. The lines stay visible during transient states. Known puzzles come first by sheet number, then unknown ones by ID.
- **Spoilers:** use the localized motif name only under the earned rule of the [catalog card](CATALOG_PRESENTATION.md), otherwise the sheet label, and a neutral label for an unknown definition. IDs can reveal the motif, so they appear only in these lines and only after the player shows them. That choice is not stored and ends with the profile binding. Accessible texts keep the same limit.

In „Spielerkonto“ stehen abgemeldet die direkten Aktionen Anmelden,
Registrieren und Passwort wiederherstellen bereit. Die Auswahl öffnet nur das
jeweilige Formular. Bei gültiger Sitzung stehen Abmelden und Neuerzeugung eines
Wiederherstellungscodes bereit. Letztere öffnet ein Formular zur Bestätigung
mit dem aktuellen Passwort. Ein vorhandenes lokales Kontoprofil kann ohne
gültige Sitzung geöffnet bleiben und erlaubt dann erneutes Anmelden. Ein
bloßer Netzfehler entwertet die Sitzung nicht. Geschützte Profil- und
Gerätewiederaufnahme bleiben erreichbar.

Aktionsstatus, aktives Profil und Synczustand sind getrennt sichtbar.
Authentifizierungserfolg setzt eine gültige Serverantwort und dauerhaft
bestätigte lokale Aktivierung voraus. Bei
Registrierung mit fehlgeschlagener lokaler Aktivierung bleibt das bisherige
Profil aktiv und der ausgegebene Code verfügbar. Passwortwiederherstellung
fordert zur erneuten Anmeldung auf. Die lokale Abmeldung kann auch bei
ausstehender Bestätigung des serverseitigen Sitzungsendes gelingen.

Registrierung, Passwortwiederherstellung und Codeerneuerung zeigen den
ausgegebenen Code im auswählbaren Feld bis zur bewussten Schließung. Kopieren
überträgt nur den Code. Wenn sich der Clipboard-Zugriff nicht bestätigen lässt,
bleibt der Weg über manuelle Auswahl und Kopieren sichtbar. Die Anzeige hält
den Code nur vorübergehend im Formular. Nach dem Schließen erhält eine
sichtbare Kontoaktion den Fokus.

Die feste API-Basis ist Teil der Profilidentität. Zugangsdaten der Sitzung liegen
getrennt von den Rätseldateien in session.json des Kontos. Die Auswahl im
Serververzeichnis bleibt über einen Neustart erhalten.

Jede ausstehende Fassung bindet ihre lokale Generation, base_server_revision
und parent_local. Letzteres bezeichnet die zugehörige vorbereitete lokale
Vorgängerfassung. Ein eigener angewendeter Snapshot kann diese Bearbeitungslinie
auf seine bestätigte Revision fortführen. Ein späterer GET ändert die
Bearbeitungsbasis einer bereits ausstehenden Fassung nicht. Die lokale
Schreibabsicht eines Empfangs führt received_revision. Ihre Veröffentlichung
aktualisiert Basis und lokalen Stand ohne einen Rückupload. Ein Abbruchauftrag
liegt mit unveränderten Bodybytes unter abandon neben dem Originalrequest.
Auf Web warten Slot-/Dirtyzustand, vorbereiteter Request oder Abbruch und
anschließender Receipt jeweils auf eine eigene IDBFS-Transaktion.

Der Sender bündelt beim Verlassen eines Rätsels und bei neuem Abschluss zwei
Sekunden. Bei durchgehender Bearbeitung prüft er nach 600 Sekunden, ob sich
der Fortschritt geändert hat. Fehlversuche verwenden 30, 60, 120, 240 und
anschließend 300 Sekunden Wartezeit. Ein längeres Retry-After gilt weiter.
Der Transporttimeout beträgt 30 Sekunden.

Die Migration von Datenbankstand 1 auf 2 projiziert aktuelle und frühere
Versionen sowie Konfliktkandidaten in einer Transaktion. Resetmarker, Identitäten,
Revisionen, Zeiten, Gerätewasserstände, Requesthashes und Antwortbelege bleiben
erhalten. Beim damaligen Dienst verlangten Readiness und Sicherung/Restore Stand 2. Der aktuelle Dienst verwendet Stand 4.

## 6. Prüfung und Zuständigkeit

Die konkrete Auswahl, Kernbaupflicht und Aufbewahrung stehen ausschließlich in
[CI v2](../ci/CI_WORKFLOW_V2.md#modules), die paketbezogenen
Kriterien SYNC-A-01–10 und ausgelassene Abdeckung in [#821 / SYNC-A](https://github.com/venomenon328/picross/issues/821#sync-a).
SYNC-A benötigt echte HTTP-/PostgreSQL-/Compose-Prüfungen mit synthetischen Konten;
ein erfolgreicher Diensttest ist keine Windows-/Web-Spielabnahme.

Fachliche Implementierungsquellen: [FastAPI zu pwdlib/Argon2](https://fastapi.tiangolo.com/tutorial/security/oauth2-jwt/),
[psycopg-Transaktionen](https://www.psycopg.org/psycopg3/docs/basic/transactions.html),
[PostgreSQL pg_dump](https://www.postgresql.org/docs/17/app-pgdump.html) und
[pg_restore](https://www.postgresql.org/docs/17/app-pgrestore.html).
Die gewählte Bibliothek ersetzt nicht den hier festgelegten Zugriffs-, Konkurrenz-
und Wiederholungsvertrag. Versionsbindung und tatsächlich ausgeführte Tests
stehen im Serverbereich und im zugehörigen Implementierungs-PR.

## KAMP-A · Raumgebundene Fortschrittssynchronisierung

Das Schema in `GET /openapi.json` beschreibt beide geschlossenen Versionen.
Der neue Pfad lautet `/v2/spaces/{space}` mit einem kleingeschriebenen
ASCII-Buchstaben und bis zu 47 weiteren Kleinbuchstaben, Ziffern oder Bindestrichen.
Darunter stehen die v1-Suffixe für Inventar, Rätsel, Historie, Konflikte,
Mutationen, Gerätecheckpoint und Abandon zur Verfügung. Authentifizierung,
Konto, Gerät und Generationsheader verwenden die bestehenden Identitäten.

| Objekt | Geschlossene v2-Form |
| --- | --- |
| Snapshot | `picross-progress/v2`, die sieben bisherigen Fortschrittsfelder sowie `progress_space`, `attempt` und `performance` gemäß [P1](PROTOTYPE_P1.md). |
| Mutation und Receipt | `picross-sync/v2`, jeweilige operationsspezifische v1-Felder plus `progress_space`. Bei einem Snapshot stimmen Raum und Rätsel mit dem Pfad überein. Eine angewandte oder als Konflikt gespeicherte Snapshotmutation quittiert zusätzlich `achievement` mit `performance`, `help_count` und `completion_help_count` (ohne Abschluss `null`). Ältere Originalquittungen bleiben in ihrer gespeicherten Form lesbar. |
| Inventar-, Historien- und Kandidatenseite | `progress_space`, `items`, `next_cursor`. Der Cursor bindet Konto, Raum, Listenart und gegebenenfalls Rätsel. |
| Vollständige Fassung | Bisherige Metadaten plus `progress_space` und `performance`. Ein Reset behält die bekannte Leistung. Bei einem Snapshot stimmt die äußere Leistung mit der im Snapshot überein. |
| Checkpoint / Abandon | Jeweilige v1-Felder mit Format `picross-device-checkpoint/v2` bzw. `picross-request-abandon/v2` und zusätzlichem `progress_space`. |

Ein neues Gerät liest seinen raumgebundenen Checkpoint und das Inventar. Der
Hash umfasst Methode, adressierten v2-Pfad und Originalbody. Der v1-Wasserstand
der Authantwort, alte Sequenzen und unveränderliche Offlineaufträge verbleiben in
ihrem Kontext. Ein fehlender v2-Endpunkt lässt die Arbeit lokal ausstehend.
Ein ungelöster Konflikt schützt das betroffene Rätsel und bleibt als Status
sichtbar. Der Startabgleich übernimmt unabhängige konfliktfreie Rätsel auch dann.
Eine lokal abgelehnte Serverfassung, etwa bei einer älteren Rasterrevision,
bleibt für die Profil-/Sitzungsbindung im Sammler sichtbar, bis sie übernommen
oder beim erneuten Bestandsabgleich geklärt werden kann. Die Anzeige regelt
[Unresolved inventory](#unresolved-inventory). Nach dem Startabgleich
bearbeitet der gebundene Sender bei Sammelanlässen nur ausstehende Arbeit.
Ein unveränderter Zwischenabgleich erzeugt keinen HTTP-Aufruf.
Die bestehende D04-Uhr bündelt Anlässe und berücksichtigt Backoff und Retry-After.
Bestätigte Offlinefassungen desselben Versuchs mit identischer Editbasis werden
zusammengefasst. Ein ausstehender Stand eines vorigen Versuchs behält seinen
Platz, damit dessen Hilfenhöchststand vor einer späteren Wiederherstellung ankommt.
Die Prüfung gegen Lösung, Palette und History erfolgt im Client. Der Dienst
prüft die Struktur und verwaltet pro Rätsel die höchste akzeptierte Wertung
sowie pro Versuchs-ID den höchsten bekannten Hilfenverbrauch. Nur ein gemeldeter
Abschluss kann die Bestleistung erhöhen. Für dessen Wertung zählen mindestens die
vor der Mutation bekannten Hilfen des Versuchs. Eine bereits akzeptierte Leistung
bleibt erhalten. Auswahl, Wiederholung und Rücksicherung einer Rasterfassung
führen diese Höchststände mit. Die Quittung enthält die bei der Mutation
ermittelten Werte und wird bei identischen Originalbytes unverändert wiederholt.
Kandidaten behalten ihre ursprüngliche Rasterfassung.

Das lokale Journal `picross-local-sync/v4` verwendet dieselbe Prüfsummenhülle
wie v3. Der gebundene Kontext enthält zusätzlich `progress_space`. Der Payload
enthält zusätzlich `highs` je Rätsel mit `best_stars` und `attempts` (UUID auf
Hilfenhöchststand). Kontoeinträge führen die serverbestätigten Beststerne und
zusätzlich die lokalen Abschlusswertungen (`completions`) und servergemeldete
Korrekturen (`corrections`) je Versuchs-ID. Alte Kontoeinträge mit reinem Aggregat
behalten ihre Hilfenhöchststände. Ihre Wertungsbelege kommen aus erhaltenen
Abschlüssen und bestätigten Serverfassungen.

Das Schreiben von Intent, Slot und abgeschlossenem Journal folgt dem
bestehenden Recoveryweg. Die Quittungskorrektur wird mit dem Originalbeleg im
selben Journal veröffentlicht. Der Restoreabgleich verlangt den Checkpoint des
betroffenen Geräts und Raums sowie ein vollständiges Inventar mit derselben Raum-
und Generationsbindung. Er sichert ursprüngliche Journal- und Slotbytes. Beim
Laden aus Primary oder Backup gelten die bekannten Korrekturen auch für ältere
Slotbytes. Ein anderer Raum besitzt einen eigenen Slot-, Journal- und
Fortsetzenpfad. Die alten Journalbytes verbleiben im alten Profil.

## KAMP-B · typisierte Hilfeverwendung

Der Raum `precampaign-v1` beginnt leer. Der Client adressiert
`/v3/spaces/precampaign-v1`. Alle Fortschritts-, Mutations-, Checkpoint- und
Abandonformate tragen v3. Authentisierung bleibt auf v1. v2 und v3 besitzen
auch bei identischem Raumnamen getrennte Daten und Gerätewasserstände.
Das frühere lokale Journal `picross-local-sync/v5` bewahrt Requestbytes und Quittung.

Der Versuch in `picross-progress/v3` enthält genau `id`, `help_count`,
`uses` und `completion_uses`. Jede Verwendung bildet eine UUIDv4 auf
`check` oder `reveal` ab. Die Zahl entspricht der Größe dieser Menge.
Die Abschlussgrundlage ist bis zum ersten Abschluss null, danach eine
Teilmenge mit den für die Wertung bestätigten UUIDs und Typen.
Eine Mutationsquittung für einen gespeicherten Snapshot enthält unter
`achievement` den wirksamen Versuch mit den vier Feldern und `performance`.

Jedes Gerät darf seinen bekannten Vorrat lokal ausschöpfen. Zwei getrennte Geräte
können denselben letzten Einsatz verwenden. Beim Abgleich gilt je Typ
`max(0, 3 − Anzahl unterschiedlicher Verwendungen)`. Der Server berücksichtigt
für die erste Abschlussannahme zusätzlich alle vorher bekannten UUIDs.
Spätere Hilfen ergänzen den Verbrauch bei erhaltener angenommener Bestleistung.
Ein konkurrierendes Raster bleibt ein Konfliktkandidat. Die lokalen Hilfen nutzen
die gewöhnlichen Sammeltermine. Ein älterer Server lässt den Upload ausstehend.

## Read-only v5 time preview

The [model preview](PROTOTYPE_P1.md#previewing-a-v5-attempt) requires an already
open, confirmed `precampaign-v1` profile. Under the journal writer lock it rereads
the checksummed v5 image and compares it with the opened instance and context.
It validates both slot files without normal load, reset, archival or recovery.
The slot digest covers `Protocol.progress` of the validated Primary **before**
applying retained help and best results. It does not authenticate local history
or view bytes. A missing v6 archive never authorizes this path.

`ready` returns detached game `data`, `origin`, deterministic v1 `archive` bytes,
`binding` (profile, space, puzzle, revision, attempt), slot generation `local`,
`journal_sha256` and `primary_sha256` over the actual files. Recheck all sources
under lock before migration. The preview only takes and releases the
temporary lock. It leaves files, the recent marker, queue and request bytes alone.

All other results contain only `status`.

| Status | Meaning |
| --- | --- |
| `no_slot` | No journal slot, Primary or Backup. No UUID allocated. |
| `not_v5`, `blocked.*`, `locked`, `pending`, `intent` | Wrong mode, existing profile block, lock unavailable, outstanding durability or unfinished publication |
| `invalid_journal`, `stale`, `context_mismatch` | Invalid image, changed journal or inconsistent instance |
| `definition`, `unsafe_path`, `reset`, `temporary` | Unregistered or changed sheet, unsafe path, reset marker or unfinished file |
| `revision`, `backup_revision`, `invalid_backup` | Different raster revision or damaged backup |
| `missing_primary`, `invalid_primary`, `recovery_required` | Missing or damaged Primary, with a usable Backup reported separately |
| `untracked`, `ambiguous_slot`, `digest_mismatch`, `attempt_mismatch` | Missing slot association, conflicting generation or queue, changed progress or inconsistent attempt ledger |
| `binding`, `archive` | Clock binding or independent archive round trip failed |

## Local time journal v6

The Windows and web book pass `timed = true` to `AccountProfile.open_guest`
and `open_space` in `precampaign-v1`. The model default remains available for
the migration reader and explicitly isolated legacy fixtures. Initialization must
create the space directory exclusively. Reopening requires the same mode,
profile and server generation. Opening either mode never converts the other. The
[session contract](PROTOTYPE_P1.md#saving-and-resuming-timed-test-sessions)
defines clock binding, loading and error reporting.

`journal.json` retains the three-field envelope. Set `format` to
`picross-local-sync/v6`, `payload` to compact sorted Godot JSON text with
full precision and integral values encoded as integers, and `sha256` to the
lowercase SHA-256 of its UTF-8 bytes. Reject duplicate keys in both layers,
noncanonical payloads and invalid counts. Use the v5 payload with the
following closed changes. The image rules never compare a slot with the
registry: a changed raster or a removed puzzle does not invalidate a profile.

| Object | Exact change |
| --- | --- |
| `slots[id]` | Keep `local` and the progress `digest`. Add mandatory `primary` and nullable `backup`, each non-null value a [v1 reference](PROTOTYPE_P1.md#prepared-local-time-files). Primary generation equals `local`. Backup has an older generation. Both bind the same profile, space, puzzle and revision. Only a `carried` image may have a null `primary`: its file was unusable, or with a null `backup` nothing about the sheet is proven and its files decide at the next open. Each attempt UUID must belong to that sheet's typed ledger and match its own file pair. Generations are unique across slot roles. |
| `carried` | Mandatory boolean, `false` for a new profile. `true` once a migration, a raster reset, a repair of such a sheet or device recovery took over a stock. Then the queue and ledger may hold attempts without a slot of their own and entries of an earlier raster, always with their own revision. It never returns to `false`. |
| `time_basis` | Mandatory object, always empty for a guest. Names each attempt whose own time did not start from the service's state, by attempt UUID: exactly `id` (sheet), `rule` (`add` or `max`) and `free` (a local number up to `local`). The attempt belongs to that sheet's typed ledger. Meaning: [time basis before the first upload](#time-basis-before-the-first-upload). A v6 image without this field does not open; only the time test mode ever wrote one. |
| Nonempty `intent` | Only a pending local snapshot. Keep the final v3 `value` and `primary_sha256`. Add `time`, a v1 reference to that same snapshot and the next profile generation. The unchanged slot entry in the same image binds both prior files, with no entry meaning both were absent. Only an explicit attempt change adds `previous_attempt`, the canonical UUIDv4 of the confirmed Primary. |
| Queue | Account snapshots, conflict decisions, prepared requests and receipts follow [attempt time over v4](#zeit-sync-b--attempt-time-over-v4). A local account snapshot carries `attempt_time`, the closed v4 time of its own generation. A request prepared before that keeps its exact v3 bytes and path. Guest queue stays empty. No time reference or archive enters progress, queue entries, requests or receipts. |

### Isolated guest migration

The [explicit model call](PROTOTYPE_P1.md#migrating-an-isolated-guest) returns
a status string. Hold the existing writer lock from the fresh v5 checks through
exchange and readback. Every profile that v5 opens migrates. A sheet that v6
cannot prove migrates without a reference and is
[settled at the v6 open](#settling-sheets-at-the-open). Migration writes no slot
file, no recent marker and no v5 archive entry.

Each file is read like the v5 load reads it, against the current raster.
A valid Primary and a valid Backup get a reference with their own UUID, typed
uses and completion basis; the slot digest follows the actual Primary. An open
Backup can predate a solved Primary, and both files can hold the same bytes.
A file that is damaged, missing, unreadable or of another raster gets none.
The ledger only gains what the v5 load would remember from the files.

Keep an empty profile at zero. Otherwise sort by puzzle ID and assign consecutive
generations above the v5 counter, Backup first if present, then Primary. A sheet
with only a Backup keeps one further number for its unusable Primary.
Prepare immutable archives, validate the v6 image and restore every referenced
pair. Copy a leftover `journal.json.tmp` to `recovery/`, then remove it.
Before exchanging `journal.json`, publish and verify `journal.json.migration`
beside it. The record binds the SHA-256 digests of the original v5 bytes and
the exact v6 candidate. SyncJournal exchanges against the original digest.
Read back the journal and all referenced pairs under lock, even after a lost
reply. Clear the record only for a confirmed outcome. Never write back v5.

On restart, check the record under the writer lock and Windows publisher
fence before recovery, settlement, sweep or profile selection. Require the
same context and generation. Only the exact original permits a fresh v5
migration. Only the exact v6 target with every pair verified permits v6.
A damaged record, mismatch or failed removal keeps the profile blocked.
Established v6 profiles without a record follow the ordinary open path.

| Status | Action |
| --- | --- |
| `unsupported_profile`, `not_v5`, `unsafe_path` | Check isolation, space, adapter, mode and links. Never migrate v6 again. |
| `locked`, `stale`, `pending`, `context_mismatch`, `intent`, `blocked.*`, `invalid_journal` | This instance is not idle, or v5 does not open the profile either. Every byte stays. Reopen v5 first. |
| `unsupported_state` | A guest journal with account data, which no v5 writer creates. |
| `overflow` | The required numbers exceed 2^53 - 1. |
| `archive_error`, `invalid_target`, `pair_changed` | No exchange. Retry reuses only byte-identical verified candidates and never replaces a conflicting file. |
| `exchange_failed` | The old v5 digest remains. Discard the blocked instance and reopen v5 before retrying. |
| `exchange_unknown` | Stop with the instance blocked. Resolve the writer and inspect the actual journal and pairs before reopening in the verified mode. |
| `migrated` | Reopen v6 even if the exchange originally reported failure. |

Never break an abandoned lock or remove orphaned candidates during migration.
The boundary covers process restart with a released lock. It gives no OS
durability or power-loss guarantee. [Account migration and the web
path](#zeit-härtung-b--hardening-the-time-test-profile) follow the same rules;
the book now uses these rules at startup. The [stock table](#zeit-bestand-b--raster-changes-and-real-stocks)
records every former refusal.

### Settling sheets at the open

Every v6 open brings its sheets to the current registry under the writer lock,
after a pending intent and before it requests a confirmation
([TimeSettle](../../game/model/time_settle.gd)). A sheet that cannot be settled
keeps its files and shows its own card. All others open.

- **Changed raster.** If the files are all older or missing, the sheet starts
  anew with the `revision_reset` notice and the protection rules of
  [PE §9.3](../tools/PUZZLE_EDITOR.md#93-sicherer-automatischer-save-neustart).
  Best stars and the typed ledger stay as in v5. The new attempt has an
  unstarted, complete clock. The old open attempt never becomes a completion.
  An account queues nothing for the reset.
- **Completions of earlier rasters** move into the archive of the new attempt.
  Each record keeps its own `revision`, below the archive's own. So every later
  save, attempt, repair, sweep and device recovery keeps them like any other.
  Old archives also stay on disk (`revision` in the sweep report).
- **Unproven sheet** (both references null). The files decide as in the v5
  load: track them with the lower bound of readable archives of the same
  attempt, reset an older raster, or keep the card.
- **Removed puzzle.** Files, references, archives and queue entries stay
  untouched. When it returns, the same rules apply again.
- **Leftovers** of a registered sheet (`.tmp`, v5 reset markers, an older
  `.bak` beside a valid Primary) go only after an exact copy. If that fails the
  sheet stays readable, a save is refused visibly and the next open retries.
- Damaged files and files of a newer raster are never replaced here.

First publish what the ledger learns from old files. Then per sheet: copy the
slot files to `recovery/<sha256>.<ext>`, prepare the archive, clear the own old
recent marker, install Primary, remove Backup and leftovers. One journal image
for all sheets comes last. Until then the old reference marks the sheet as due,
so an interruption at any step ends in the same result at the next open. On the
web that image is confirmed like any other: before the storage callback nothing
loads, and a failed one is retried with the same generation.

An open intent of a changed raster is completed from the journal if its
archive has the exact hash: ledger, results and queue follow, then the sheet
starts anew. Without that proof, or if the puzzle is gone, the intent is
dropped and the files decide. Its exact snapshot is copied to `recovery/` first;
if that copy fails, the open fails and changes nothing.

### Attempt changes

An ordinary save retains the current UUID and all prior completions.
For [a confirmed switch](PROTOTYPE_P1.md#saving-and-resuming-timed-test-sessions),
require an existing Primary and a target UUID absent from the profile's
attempt ledger. Verify the default fresh snapshot with the retained best,
the unstarted checkpoint and an exact copy of the predecessor's records.
Apply these checks both when staging and during recovery. Before exchange
the predecessor is Primary. After exchange verify it as Backup using
its original generation, bytes and archive. Strip the switch field and
time reference before queuing progress.

Account snapshots retain their local generation order and edit basis.
Before the first receipt or server revision, each attempt has a last pending snapshot matching
its typed ledger entry. A prepared request may pin an earlier snapshot of
the same attempt. Preserve its exact bytes and use its generation as
`parent_local` for later snapshots of that sheet. Otherwise the parent is
zero. The server base remains zero. Compact only within the same attempt
and edit line. Check queued revisions and overlapping slot generations
against their own bindings, even after another attempt has rotated out.

### Timed help confirmation

[Timed help](PROTOTYPE_P1.md#saving-and-resuming-timed-test-sessions)
uses two local tickets for one prospective generation. Both bind context,
server generation, local number, stage and a fresh ticket ID. Install the
pending action and ticket before calling the adapter. Ignore mismatched,
duplicate and superseded replies. Block loads, saves, attempt changes and
further help through both stages, including failed confirmations.

1. Under the writer lock reserve a private copy of the game, clock checkpoint,
   completion records and one typed use UUID. Pause the live clock. The
   `help_reservation` ticket confirms only this action in memory. Until it
   succeeds there is no intent, charge or start on disk. On success take one
   calendar sample and evaluate the paused copy with the charge included.
2. Recheck ownership, attempt, generation, game and journal under lock.
   Publish one ordinary v6 snapshot and its complete archive through the
   transaction below. The same cancellation and recovery boundaries apply.
   A safe abort drops the reservation and removes only its clock blocker.
   An uncertain exchange stays blocked. Reopening uses the verified old or
   new pair and never replays a callback.
3. Issue `help_save` only after publication. On matching success recheck
   the session and journal before applying the saved state. A replaced
   session cannot receive it. Preserve all intervening playability changes.
   Confirm the generation before calling the recipient outside the lock.

Release the writer lock before each adapter call. Retry a failed ticket at
its own stage with a new ticket ID. After publication this never repeats the
action, samples a new date, rewrites the pair or rotates Backup. Queue and
request rules are unchanged.

### Periodic local publication

The [explicit coordinator](PROTOTYPE_P1.md#coordinating-timed-saves)
publishes once at the first safe poll after 30,000 additional active
milliseconds. Start at zero or the last confirmed Primary checkpoint.
Keep the exact milliseconds from the verified archive. A later callback
only confirms that sample. Regular saves and confirmed help also advance
the baseline. A pause includes partial intervals and a first start at
zero. A frozen completion replaces the open checkpoint even after undo.

Allow one publication and coalesce later requests into one current
snapshot on the next safe poll. Thinking continues during background
confirmation. A rejected write retains demand for explicit retry.
A negative ticket requires `retry_local()` on the same generation.
Neither a positive generation nor a pending follow-up authorizes a
transition. A first account slot queues its normal progress projection.
Time alone leaves existing progress, queue and prepared bytes unchanged.

An interruption can lose everything since the last actual confirmation.
Delayed polls, gestures, failed writes and outstanding tickets can extend
that window beyond 30 seconds. No platform durability guarantee follows
from the polling interval.

In the book the [page coordinator](PROTOTYPE_P1.md#book-save-coordination)
is the sole caller for a v6 profile. It polls on every frame,
sends regular saves, deferred view saves, undo, redo and the first
completion through the same writer and lets a navigation pass only after
`CONFIRMED` or an untouched `IDLE`. While a publication is pending,
navigation and quit are refused rather than awaited, so nothing beyond the
coalesced follow-up is ever queued. A navigation refused only for the
publication it made itself keeps the clock stopped until the next sheet
input, so the repeated navigation passes without another write. A failed save keeps its demand until an
explicit retry; a negative ticket is retried on its own generation. A
profile switch forced past this check leaves the old writer serving only its
outstanding ticket. The loss window above still applies to the book.

### Transaction and recovery

1. Hold the existing writer lock and check the journal digest. Verify both
   prior pairs or their expected absence. Reconstruct the validated v3
   snapshot with integer indices, floating view coordinates and the bundled
   revision. Hash the exact slot serialization including its final LF.
   Prepare and verify the immutable time file before publishing the intent.
2. For changed bytes use the existing verified slot writer. Rotation makes
   the previous Primary the new Backup. The first save has no Backup.
   For identical Primary bytes skip the slot writer completely and retain
   the previous Backup reference.
3. Verify the resulting files and archives. Publish both references,
   generation, highs and queue together and clear the intent. Equal progress
   preserves the existing queue and prepared request bytes. A time save
   creates neither an edit nor a resume marker.
4. For a live save, attempt change or help publication, compare the verified
   predecessor with the published slot under the same lock. Keep at most
   one displaced reference in memory, bound to this profile instance, root,
   sheet, target generation and journal digest. A first save displaces
   nothing. Rotation displaces only a previous Backup. An identical Primary
   displaces only its old time file, even if the time also stayed unchanged.
5. Only the matching local ticket confirms the generation. A failed
   confirmation blocks loading and further saves. Retry the same generation
   with a fresh ticket. Ignore foreign, late or duplicate callbacks.
6. Keep the candidate across failed tickets. Consume it once after final
   confirmation and any required session replacement, before calling the
   recipient outside the lock. A help reservation never authorizes removal.
   Reacquire the writer lock, require the same committed journal with no
   intent and verify the affected sheet's current pairs again. Check that
   Primary retains all results in the displaced archive. Remove only the
   safe, unreferenced [file derived from that old reference](PROTOTYPE_P1.md#prepared-local-time-files)
   with its exact hash. Absence is success. On contention, changed state,
   unsafe paths or other errors, stop and report cleanup separately. Never
   repeat a booking or queue a later sweep.

On restart without an intent use only committed references. Register all
required v6 confirmations before sending any of them to the adapter, after
releasing the writer lock. Recovery never reconstructs removal authority,
scans the directory or deletes an orphan.
With an intent, finish a verified target exactly once, including the
identical-byte case.
If a changed target was never installed, use the same cancellation on
writer failure and restart. Under the profile lock verify the complete prior
state, the intended snapshot and its prepared archive. Remove a slot
`.tmp` only if its full hash matches that open intent. Confirm absence
before clearing the intent. If interrupted, the intent still identifies
the candidate and cancellation can resume even after removal. A later
save may use different bytes, including a new attempt ID on a fresh sheet.

Reopening after the slot writer began rotating a changed slot with a
predecessor resumes exactly two intermediate states.

| Actual state | Remaining steps |
| --- | --- |
| The journal names an earlier Backup whose slot file is missing. Primary is exactly the confirmed predecessor. | Move Primary to Backup, then continue with the next row. |
| Primary is missing. Backup is exactly the confirmed previous Primary. | Install the temp as Primary. Keep the Backup unchanged. |

Under the existing writer lock, before the first change and again before
each move, require the unchanged journal digest and intent, a safe slot
without reset marker and the exact roles. Treat only a true absence as a
free path. The temp must equal the intent's serialization including the
final LF and hash. Import the predecessor with its Primary reference and
the target with its prepared time reference separately, then verify the
transition with the regular validators. After each move reread the actual
files. Any interruption leaves one of these states, the installed target
or a block, and a new process continues from there. Then use the regular
target check and publication. Only that clears the intent and takes over
generation, time base, best, help and completions once. Never sample a
clock, repeat help, roll back, break a lock or remove the orphaned archive
of the earlier Backup. The failed live call confirms nothing.

A temp without a matching intent blocks writes even if it matches the next
save, until an open [settles it](#settling-sheets-at-the-open). Any other partial rotation, an intact pre-state the cancellation
cannot prove, an unsafe path, a mismatched temp or a damaged required pair
blocks recovery and preserves the files.
Never select by timestamp or maximum generation. Never steal an abandoned
lock. Repair, reset, device recovery and request abandonment remain disabled
in this mode. Remote adoption follows [attempt time over v4](#zeit-sync-b--attempt-time-over-v4).
This protocol makes no power-loss or IDBFS claim.

## ZEIT-SYNC-B · Attempt time over v4

[Package decision](https://github.com/venomenon328/picross/issues/1178#issuecomment-7840398134).
The regular account client uses v4 on Windows and web, without a capability
probe. Guests stay local. Existing v3 requests keep their original bytes and
route. The service and wire formats are unchanged.

### Protocol

`/v4/spaces/{space}` is a closed extension of v3. It reads and writes the
same progress rows, history, conflicts, device watermark and receipts as
`/v3/spaces/{space}`. A v3 client on the same account sees no time, cannot
remove it and keeps its formats, receipts and sequence. Auth stays on v1.
`GET /openapi.json` holds the complete schema.

| Shape | v4 change |
| --- | --- |
| Mutation | `format: picross-sync/v4`. A snapshot adds `time`, the attempt time below for `save.attempt.id`. `time.status` is `open` exactly while `completion_uses` is null. `reset`, `resolve`, `discard` and `restore` keep their v3 fields. |
| Attempt time | Exactly `attempt_id`, `status` (`open`, `measured`, `unknown`), `started`, `incomplete`, `start_unix`, `active_ms`, `end_unix`. It is the confirmed absolute active duration, never a delta. `unknown` has all values null or false. Otherwise `active_ms` is set and `start_unix` is null exactly when the attempt is unstarted or incomplete. `open` has no end and is started or empty at zero. `measured` is started and has an end. No process time and no time per move. |
| Completion | Exactly `attempt_id`, `definition_revision`, `first_solution`, `incomplete`, `start_unix`, `active_ms`, `end_unix`, `checks`, `reveals`, `stars`. `start_unix` is null exactly for an incomplete measurement. Stars are `max(1, 3 - checks - reveals)`. |
| Receipt | `format: picross-sync/v4`. The snapshot achievement adds `time`, the attempt's effective time or null, and `completion`, its booked completion or null. New code `completion_conflict`. |
| Record and history version | Adds `time` (the version's stored time, for the current record the attempt's effective time) and `completions`, all booked completions of this account, space and puzzle in booking order. |
| Candidate | Adds `time`, the candidate's own offered time, and `completions`. |
| Checkpoint and abandon | `picross-device-checkpoint/v4` and `picross-request-abandon/v4` over the one shared watermark. |

### Service rules

- An applied v4 snapshot replaces the attempt's stored time. Retries, lost
  responses and replays return the stored receipt and change nothing.
- A snapshot on an older base is a conflict candidate with its own time. The
  current time is never summed, for equal or different rasters alike.
  `resolve` and `restore` take the chosen version's stored time.
- A `measured` snapshot books exactly one completion per account, space,
  puzzle, revision and attempt UUID, whether applied or saved as a conflict.
  An identical repeat returns the booked completion. A differing one is
  rejected with `completion_conflict` and consumes the sequence. Rows are
  append-only. A booked completion freezes the attempt's time.
- A booked completion closes its attempt, as the v3 help ledger freezes its
  basis on the same request. `resolve`, `discard` and `restore` choose the
  board only. If an unsolved version of that attempt stays or becomes
  current, the record still shows the frozen `completion_uses` and the
  booked `measured` time, never an open time. Later open times of the
  attempt count nothing. A device adopts the closed attempt without an open
  clock. When it finishes the board it sends the booked time, which is
  accepted as the identical repeat; its own differing measurement is
  rejected with `completion_conflict`.
- The service assigns first solution, both help counts and stars from the
  frozen help basis. The first solution needs no earlier best and no earlier
  completion of the puzzle. Best, help highs and unlocks stay independent of
  time. `unknown` and v3 completions book nothing.
- v3 writes keep the stored time. Quotas count time and completions, the
  history limit (SYNC-P06) applies to stored versions, and backup and
  restore include all time data. v1 and v2 are unchanged.
- **Time-only versions** ([ZEIT-DIENST-B](https://github.com/venomenon328/picross/issues/1178#issuecomment-7867793048), ZS-O1).
  An applied v4 snapshot whose progress row (after the service applies help
  and best values) equals the previous current version's, and whose time is
  not `measured`, is a time-only version: it changes only the time of the
  same attempt. A time-only version that follows a time-only version
  replaces it in the history, so a run keeps only its newest version.
  Versions with other progress or another attempt, a booked completion,
  v3 writes, `reset`, `resolve`, `discard` and `restore` are never replaced
  and end a run. The history limit counts stored versions (the current one
  plus ten earlier ones), so a run counts once. A replaced revision behaves
  like one that fell out of the history: `404` on read, `history_missing`
  on restore. Revision numbers, receipts with retries and lost responses,
  watermarks, conflict candidates with their own time, completions, the v3
  view and quotas are unchanged. Backup and restore keep the coalesced
  history exactly.
- **Reserved test names** (ZS-O2). By default the service rejects a new
  registration whose lowercased username starts with `timetest` with
  `422 invalid_request`. No account is created and the invitation stays
  valid. Only the explicit test configuration `SYNC_ALLOW_TIMETEST=1` of an
  isolated service lifts it. Existing accounts, login and sync are unchanged.

### Client in time test mode

Only test builds and the editor enable profile isolation through these switches. A native launch argument
`--picross-time-test=<name>` or a web URL parameter `picross-time-test=<name>`
opens an isolated profile root `user://time-test-<name>` with its own access
files. Only accounts whose username starts with `timetest` sign in there.
Guests use the same root. Device recovery follows
[the hardening rules](#zeit-härtung-b--hardening-the-time-test-profile).

- A local account snapshot queues its `attempt_time`, computed from the
  verified target of the same generation. A save that changes neither progress
  nor time queues nothing. A time-only change queues a snapshot and compacts
  older pending ones of the same attempt as before. Uploads use the existing
  D04 schedule with its collection delay, backoff and `Retry-After`; never per
  second.
- A request prepared before keeps its exact v3 bytes and path. Snapshots with
  `attempt_time` and all decisions of a timed account use v4.
- Journal v6 records requests and receipts in the same checksummed image. A
  synchronized image allows terminal entries, server revisions and edit lines.
  Recovery and archive rules are unchanged.
- Start reconciliation reads the v4 inventory and checkpoint. Equal progress
  and equal time confirm the upload. A server state without local work is
  adopted with `accept_record(session, record, clock)`: a new local
  generation whose archive takes the service's time and completions. Local
  completion records are kept; booked completions are final. The adopted
  clock resumes paused (Z2). The live session changes only after local
  confirmation.
- An attempt marked in `time_basis` sends no time before its sheet's v4 record
  was read, see [below](#time-basis-before-the-first-upload).
- Conflicts appear in the existing conflict list. Each version brings its own
  time.
- An older service without v4 answers 404. The work stays locally pending.

The web build uses the same journal, archive and rotation rules over the
serialized IDBFS path. It confirms only after the real storage callback.
Visibility and `leave_app` reach the clock through the existing event
binding and page coordinator.

That package preceded automatic migration. Time remains invisible.

## ZEIT-BESTAND-B · Raster changes and real stocks

[ZEIT-BESTAND-B](https://github.com/venomenon328/picross/issues/1178#issuecomment-7997082718)
makes every `precampaign-v1` profile that a v5 player opens migratable, for
guest and account, native and web. A problem of one sheet stays with it. It
shipped first in the isolated time test mode and now runs during ordinary startup.

| Former refusal | Now |
| --- | --- |
| `definition` | Removed puzzle: migrates without references, files untouched, usable again after its return. |
| `revision`, `backup_revision` | Changed raster: migrates and starts anew at the v6 open. An older Backup beside a valid Primary leaves after its copy. |
| `reset` | An interrupted v5 reset ends at the v6 open. |
| `unsupported_state` | Guest: the bytes v5 archived at a raster reset stay in `archive`. Account: ledger attempts and queue entries without a slot stay. |
| `invalid_primary`, `missing_primary`, `recovery_required`, `invalid_backup` | Migrates. The sheet shows the v5 card case and its repair works there. |
| `temporary` | Leftover slot or journal temp file: migrates, removed after its copy. |
| `untracked`, `missing_slot`, `ambiguous_slot`, `digest_mismatch`, `attempt_mismatch`, `backup_mismatch` | v5 loads these files, so they migrate with new generations and their own digest. |
| `identical_slots` | Migrates: v5 writes equal files. |
| `unreadable` (foreign files in the save directory) | Migrates, foreign files stay. |
| `binding`, `archive` | Not reachable for a file that v5 validates. A write failure is `archive_error` and leaves v5 intact. |
| `intent`, `invalid_journal`, `context_mismatch`, `blocked.*`, other server generation | v5 does not open or use the profile either. Every byte stays. |
| `overflow` | v5 refuses further saves at the same limit. Not reachable by play. |

An entry or prepared request of the old raster leaves with its bytes, path,
time and order. The service answers as for v5: the old raster is booked once,
the first save of the new raster becomes a visible conflict beside it, and a
service state of another raster stays the `revision` case.

**Backup bound (ZH-O2).** If the Primary archive and the Backup slot file are
both unusable, the time rebuild takes the lower bound of the Backup archive the
journal names for the same attempt, `incomplete` with the notice.

**Limit.** The records of all rasters share `TimeArchiveStore.SHEET_LIMIT`.

## ZEIT-HÄRTUNG-B · Hardening the time test profile

[ZEIT-HÄRTUNG-B](https://github.com/venomenon328/picross/issues/1178#issuecomment-7874469447)
introduced the following safeguards in isolated profiles. They now apply to
the regular Windows and web book. The service still accepts v3 and v4.

### Account and web migration

[TimeMigration](../../game/model/time_migration.gd) migrates a v5 guest or
account profile before opening v6 on Windows or web. The book calls
`TimeMigration.upgrade(old, root, open_v5)` for the selected guest at startup
and the selected account at activation, including local re-entry. Only the
exact guest or server-hash/account path of the active root qualifies. The
campaign test root allows its guest alone. A combined start is refused.
A fresh profile starts directly on v6 and a v6 reopen skips the exchange.
Failure blocks opening until repair or retry. A v5 player cannot open a
migrated root. Correct forward and never rewrite it as v5.

`--picross-time-test-journal=v5` (web: `picross-time-test-journal=v5`) next to
the test name opens the isolated root on v5 over v3 instead, as a fixture.

- The [guest rules](#isolated-guest-migration) apply: one lock,
  exchange against the v5 digest, readback, statuses.
- Account queues migrate as they are: pending snapshots, conflict decisions,
  a prepared request with its exact v3 bytes and path, receipts, server
  revisions, conflicts and edit lines. A queued snapshot keeps its v3 value and
  gets no `attempt_time`; the next local save queues the v4 time. The
  confirmed-local counter follows the new Primary generations.
- v5 work without time becomes the `LEGACY_STARTED` or `LEGACY_SOLVED` origin
  of [the preview](#read-only-v5-time-preview): a paused, `incomplete` measured
  remainder with unknown start, never a 0 result. Booked completions stay.
- Mixed devices: a v5 device of the same account still writes v3; the service
  keeps the stored time. A v6 device adopts that time once; nothing is booked
  twice.
- Web: the v5 source was just read from the IndexedDB mirror and wrote nothing
  in this page; its reopen barrier counts as confirmed. The exchange and the v6
  open use the serialized IDBFS path; v6 reports confirmed state only after the
  real storage callback. A reload shows exactly the confirmed journal.

### Time basis before the first upload

[ZEIT-UEBERGANG-B](https://github.com/venomenon328/picross/issues/1178#issuecomment-8008158189):
the service replaces an open attempt's time with each applied v4 snapshot. A
device whose own time did not start from the service's state therefore reads
that state first. This is client work only; service and protocol v4 stay
unchanged, and guests never need it.

**Marks.** The journal field `time_basis` names such attempts
([TimeBasis](../../game/model/time_basis.gd)):

| Origin | Rule | Settled time |
| --- | --- | --- |
| Migration from v5, or an unproven sheet referenced at the open without own time | `add` | Service time **plus** the time measured here since |
| Rebuilt time, adopted Backup, device recovery, or an unproven sheet with own time | `max` | The **larger** value, never a sum |

A repaired attempt stays `max`; `max` never turns into `add`. A fresh attempt
and a card restart get no mark.

**Waiting.** While an attempt is marked, its queued snapshots with
`attempt_time` above `free` are not sent: neither an open time nor a measured
completion. They stay pending, `prepare` refuses them and `confirm_equal` does
not drop them, even at equal numbers. Playing, saving and solving offline stay
possible at any time. A prepared request and queued v3 snapshots without time
leave first, with unchanged bytes, path and order.

**Settling.** The account client sends everything else first. Then it reads
`GET .../puzzles/{id}` for the oldest waiting sheet and calls
`AccountProfile.settle_time(id, record, session)` (`null` for `404`). A failed
read or write changes nothing and uses the ordinary backoff.

| The record shows | Result |
| --- | --- |
| The version this entry builds on, with a started open time of the same attempt | The rule above. The result is always `incomplete` with unknown start, for `max` also if the own time is larger or equal |
| The version this entry builds on, without a started time of this attempt | The own remainder stays as it is. For `max` the largest queued time of the attempt counts too; only a time raised by it becomes `incomplete` with unknown start |
| A booked completion of the attempt, solved here as well | The booking is final: the own completion takes its time and end |
| A booked completion of the attempt, still open here | Own time stays, the entry leaves. The mark stays for a later completion |
| A newer version of another device, or another raster | Own values stay, nothing is added. The entry leaves into the existing conflict path. The mark stays as `max` for later entries |

In that last case a completion measured here is booked with its own time, as
for every conflicting completion.

**Exactly once.** One journal image replaces the archive references of both
slot roles, the queued times and the mark
([TimeRebase](../../game/model/time_rebase.gd)). The rewritten archives keep
generation, slot bytes and all other results, and are published before that
image. An interruption at any step leaves the old image with its mark; the
repetition starts from the unchanged own time. A repeated or lost upload
answer changes nothing: the prepared bytes already hold the settled time. The
live session and the writer's baseline follow in memory by the same rule, so
the next save, upload and booking stay `incomplete` too; an open sheet keeps
its running clock. Adopting a service state (`accept_record`) removes the
marks of that sheet, because its time becomes the basis.

### Orphaned time files

Only two fixed points remove files in `time-archives`: the first confirmed
v6 open after a migration, and every confirmed v6 open (`open` arms the sweep;
it runs once the journal is locally confirmed). Both run under the writer lock
and with an empty intent. A file is removed only if the confirmed image no
longer references it, its exact SHA-256 is read before removal, and its
records are contained in the sheet's current pair. A completion whose time was
settled with the service counts as contained if the current record has the same
attempt and end, is `incomplete` and is not smaller. `<uuid>.tmp` leftovers of
this profile are removed the same way.

Every other file stays and is reported by reason in
`AccountProfile.time_sweep_report()`: `busy`, `unknown`, `unreadable`,
`invalid`, `foreign`, `no_slot`, `revision`, `pair`, `results` and
`remove_failed`. Recovery and migration remove no time file.

### Storage limits

Each completed attempt adds one record to the sheet's ledger. Measured with
`time_hardening_cases.gd`: 492 bytes for the first archive, then 548 bytes per
completion (test budget 640). `TimeArchiveStore.SHEET_LIMIT` is 65 536 bytes
for Primary and Backup archive of one sheet, which leaves room for more than
100 further completions. A full disk or storage quota fails before the first
new byte: the save returns 0, the existing error and retry path shows the
message, and journal, slot and archives keep their bytes.

### Repair limits

`repair_from_backup`, `discard_invalid_backup`, `restart_error_slot`, device
recovery and request discarding work for v6. None invents time or loses a
completion; booked service completions stay final.

| Case | Result |
| --- | --- |
| Primary archive missing or damaged, slot valid | The card reset (`restart_error_slot`) first keeps the progress: a new archive for the same slot bytes takes the lower bound of a valid Backup archive of the same attempt, else an unknown start, always `incomplete`. The card shows the fixed notice. An unusable Backup leaves in the same step; its archive still counts if only the slot file is gone. |
| Slot damaged, Backup slot as the journal names it, only its archive missing or damaged | The card reset keeps the Backup's attempt and board, merged as in the next row. A known completion keeps its exact record. An open attempt takes the lower bound of the Primary's archive if that is exactly the referenced file of the same attempt, else an unknown start, always `incomplete` with the notice. The adopted sheet has no Backup until the next save. |
| Slot damaged, Backup pair valid | `repair_from_backup` adopts the Backup pair as a new generation, merged with what the ledger and the sheet's readable archives know: typed help, a completion of the same attempt with its exact record, and all other records. A completed attempt keeps the Backup board but no open clock. Help booked after an untouched Backup makes the start unknown, `incomplete`. |
| Primary pair valid, Backup unusable: slot file or archive missing or damaged, or a file the journal does not name | Loading reports `backup_invalid`, because every save needs the whole Backup pair. The card offers the renewal: `discard_invalid_backup` drops the Backup reference, then the file. Primary, its time and every completion record stay. |
| No slot file that is readable and named by the journal | `restart_error_slot` starts a fresh attempt that keeps every readable completion record and the best stars. |
| Device recovery | Rebuilds the v6 image from verified slots and archives, Backup reference first; an open attempt keeps its largest own lower bound, `incomplete`. A sheet with files of an earlier raster starts anew at the next open. It removes nothing: a slot temp file stops it with the file in place. Queue entries come back as `recovery_choice`. |
| Request discard | `prepare_abandon` keeps the original route version: v3 stays v3, v4 stays v4. |

A repair the player chose replaces slot files only after an exact copy of each
is in `recovery/<sha256>.<ext>`.

An adopted completion of an account is queued over v4 with its recorded time,
because the queued upload it replaces may be the only one. The service books
equal offers once. Open adopted progress goes over v3 as before. A held request
keeps its bytes.

**Interruption.** The new Primary is staged, verified and exchanged while the
Backup file stays. The Backup file goes only afterwards, and only if its bytes
equal the new Primary; merged bytes keep the Backup pair. A Backup without a
usable archive never stays referenced: the new journal image drops it, then the
file goes. A file left behind shows `backup_invalid`. A failure or process
end before any single write, removal or rename leaves files from which the
action offered next reaches the same result.

**Order.** The card reset tries the time rebuild, the Backup adoption and the
fresh card in this order. The next one runs only if the milder one provably does
not apply. A failed write or an unproven read error ends the action with a
visible error and keeps the valid files. A valid Primary is never restarted.

Loading never repairs: a missing or damaged Primary archive shows the error
card, an unusable Backup the renewal. Nothing is written until the player
chooses the repair.

### Writer switch (BS-O3)

A profile switch forced past `safe_switch` keeps the outgoing writer and its
recent-marker update as one entry. The marker is written only after that
writer's confirmation. A writer that ends in `FAILED` or `BLOCKED` keeps its
ticket: reopening the same root retries once and is refused visibly
(`action.flush`) until the ticket is confirmed. A `BLOCKED` ticket ends the
entry and reopens through the normal blocked-profile path.

### Release lock (ZS-O2)

Only the editor binary and test exports with the custom feature
`picross_time_test` read `--picross-time-test=` and `?picross-time-test=`.
Release exports for Windows and the web ignore both.
