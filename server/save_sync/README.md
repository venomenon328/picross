# Konto- und Snapshotdienst

Der Dienst implementiert den Serverteil des [SYNC-Vertrags](../../docs/game/SAVE_SYNC.md).
Die Spielclients und der öffentliche Betrieb folgen in eigenen Paketen.
Der Dienst prüft die Struktur des Rätselfortschritts. Die geprüfte Eigenschaft eines Snapshots heißt
`progress_structure_checked`. Sein vollständiges Schema und die Endpunkte liefert
`GET /openapi.json`.

Start und `sync.admin migrate` aktualisieren eine bestehende Datenbank in
einer Transaktion auf Stand 6. Der Schritt 1 → 2 projiziert frühere Saves auf
`picross-progress/v1`. Der Schritt 2 → 3 bindet die vorhandenen Zeilen an den
reservierten v1-Raum. Schritt 3 → 4 trennt v2- und v3-Fortschritt und legt die Typverwendungen für v3 an. Schritt 4 → 5 legt die Versuchszeit und die Abschlüsse für v4 an. Schritt 5 → 6 ergänzt die interne Markierung reiner Zeitstände. Bestehende Geräte, Wasserstände und Receiptbytes bleiben
erhalten. Neue Raumgeräte haben eigene Wasserstände und Receipts. Das Schema
schlüsselt Rätsel und Revisionen über Konto, Fortschrittsraum und Rätsel-ID.
Leistungs- und Versuchshöchststände liegen außerhalb der Versionsrotation.
Im Fortschrittsraum erhöht nur ein gemeldeter Abschluss die Bestwertung.
Dessen Wertung berücksichtigt die bereits bekannten Hilfen derselben
Versuchs-ID. Die unveränderliche Snapshotquittung meldet die dabei ermittelte
Bestwertung und die wirksamen Hilfezähler auch bei einem gespeicherten Konflikt.

Backup und direkter Restore verlangen Stand 6. Zur Übernahme eines älteren
Archivs den dazu passenden Dienststand in einer leeren isolierten Datenbank
verwenden, das Archiv mit dessen Restorewerkzeug zurücksichern, den Dienst
anhalten und die Datenbank dort mit dem neuen Dienst migrieren. Nach Kontrolle
eine Sicherung im aktuellen Format erstellen. Das ursprüngliche Archiv erhalten.
Nach Restore müssen Geräte jeden Raum separat inventarisieren. Der kompatible
Server wird vor einer späteren Clientaktivierung bereitgestellt.

## Lokaler Betrieb

Die Befehle laufen in diesem Verzeichnis mit Docker Compose und Python 3.11+.
Vor dem ersten Start `SYNC_DB_PASSWORD` als zufälliges Geheimnis in der
Prozessumgebung setzen. Im Produktivbetrieb ist ein geschützter Secret-Speicher
Aufgabe des Betreibers. Die isolierte Datenbank hat keinen Hostport. Der API-Port
bindet an Loopback. Ein fester Projektname trennt das Datenvolume von anderen Diensten.

```sh
docker compose up -d --build --wait
docker compose exec -T api python -m sync.admin migrate
curl --fail http://127.0.0.1:8000/health/ready
docker compose exec -T api python -m sync.admin invite
docker compose stop
docker compose up -d --wait
```

Der normale Start führt ausstehende Migrationen vor der API aus. Die erneute
Migration ist idempotent. Eine Einladung gilt sieben Tage. Die einmalige
Standardausgabe vertraulich übergeben. Register erzeugt Geräte-ID, Sitzung und
Recoverycode. Login mit bekannter Geräte-ID ersetzt nur deren Sitzung. Tokens
und Codes werden als SHA-256-Abdruck gespeichert. Passwörter verwenden die
Argon2id-Empfehlung der gebundenen pwdlib/argon2-cffi (64 MiB, drei Iterationen,
Parallelität vier). Registrierung, Anmeldung, Passwortwiederherstellung und
Codeerneuerung verwenden 8–128 Unicode-Codepunkte und höchstens 1024 UTF-8-Bytes.
Leerzeichen bleiben Teil des Passworts. Jede Mutation bindet Antwort und Gerätewasserstand in derselben
Transaktion wie den Spielstand. Das Kontoschloss serialisiert konkurrierende
Entscheidungen und Quotenprüfung für dieses Konto.

| Prozessvariable | Standard und Wirkung |
| --- | --- |
| `SYNC_PORT` | 8000, Hostport an 127.0.0.1 |
| `SYNC_ORIGINS` | leer, sonst kommagetrennte exakte Weborigins |
| `SYNC_AUTH_NAME`, `SYNC_AUTH_IP` | 10 je Name, 100 je IP pro gleitenden 15 Minuten, gemeinsame DB |
| `SYNC_BYTES`, `SYNC_PUZZLES`, `SYNC_DEVICES` | 536870912 Snapshotbytes, 2000 Rätsel und 100 Geräte je Konto |
| `SYNC_ALLOW_TIMETEST` | 0: Registrierungen mit `timetest…` sind reserviert. Nur `1` hebt die Reservierung für isolierte Testumgebungen auf (CI, lokale Referenz), nie im Livebetrieb. |
| `COMPOSE_PROJECT_NAME` | picross-save-sync, für unabhängige Instanzen eigene Namen setzen |

Zehn frühere gespeicherte Fassungen und fünf offene Konflikte je Rätsel. Eine Quotensenkung
löscht keine Daten. Proxyheader sind deaktiviert. Bei Weiterleitung zählt die
tatsächliche Peer-IP für das IP-Limit. Für einen öffentlichen Anschluss müssen
TLS, vertrauenswürdige Proxygrenze und Betriebswerte in SYNC-C eingerichtet
und geprüft werden. Containerbasis und PostgreSQL-Image sind per Digest,
Python-Pakete einschließlich transitiver Abhängigkeiten per Version/Hash gebunden.

## Kompatibilität der Passwortgrenze

Zuerst die neue API-Version bereitstellen und prüfen, danach die passenden
Windows- und Webclients veröffentlichen oder verifizieren. Sobald neue
Passwörter mit 8–11 Codepunkten vergeben wurden, weist eine API mit dem
früheren Minimum 12 deren Anmeldung und Codeerneuerung ab. Bestehende längere
Passwörter und Hashes bleiben nutzbar. Die neue Untergrenze benötigt keine
Passwortmigration.

## Sicherung und kontrollierte Rücksicherung

Ein privates, vom DB-Volume getrenntes Sicherungsverzeichnis anlegen. Nur
vertrauenswürdige Archive des eigenen Dienstes zurückspielen. Der Betreiber
startet täglich `backup` mit eigenem Tagesnamen, hält sieben tägliche und vier
wöchentliche Stände und rotiert erst nach erfolgreicher neuer Sicherung.
Eine wöchentliche Fassung vor dem Entfernen der Tagesfassung geschützt kopieren.
Eine externe Kopie und deren Wiederherstellungsprobe gehören zum Livebetrieb.
Der Dump enthält vertrauliche Kontodaten. Verzeichnisrechte und Backups schützen.

```sh
python db_archive.py backup /private/backup/picross.dump
export COMPOSE_PROJECT_NAME=picross-save-sync-restore
export SYNC_PORT=8001
docker compose up -d --wait db
python db_archive.py restore /private/backup/picross.dump
docker compose up -d --wait
docker compose exec -T api python -m sync.admin restore-code spielername
```

Die zweite DB bleibt bis zum Restore leer und die API aus. Der Befehl dekodiert
das Archiv zuerst vollständig. Einspielen, Generationswechsel, Kontosperren und
Entwertung alter Zugangsdaten werden gemeinsam veröffentlicht. Bei Fehlern ist
der Exitcode ungleich null. Der ursprüngliche Dienst bleibt unabhängig.
Pro identifiziertem Kontoinhaber einen neuen Code geschützt übergeben. Nach
Recovery mit neuem Passwort und Login zuerst alle Inventarseiten lesen. Alte
Warteschlangen anhand des Bestands und der Gerätewasserstände abgleichen.
Ein alter Generationsheader wird abgewiesen. Reguläre Neustarts behalten die
Generation bei.

## Prüfweg

Das optionale Modul `sync.server` baut das Image und führt die neun Szenarien
aus [Issue 821](https://github.com/venomenon328/picross/issues/821#sync-a) aus.
Zwei technische Clients verwenden echte HTTP-Verbindungen. Die beiden
Compose-Projekte verwenden eigene Namen, lokale Ports, Datenvolumes und
synthetische Konten. Das Modul entfernt sie nach dem Lauf. Der CI-Reader
verlangt alle Kriterien und die konkrete Commit-/Laufbindung.

## Gerätebeleg und Requestabbruch

Der authentisierte Client kann für sein eigenes Gerät den letzten
Requesthash, HTTP-Status und gespeicherten Receipt über GET /v1/device/checkpoint
abgleichen. POST /v1/device/abandon schließt eine freie Originalsequenz
ausdrücklich unter ihrem Originalhash ab. Beide Operationen verwenden die
Generation und denselben Kontolock wie normale Mutationen. Die vorhandenen
Gerätespalten werden durch Backup und Restore mitgeführt. Wireformen und
Sequenzentscheidungen stehen in [SAVE_SYNC](../../docs/game/SAVE_SYNC.md).

## Einführung des v3-Clients

Zuerst ein Archiv mit dem bisherigen kompatiblen Dienst erstellen. Dann den
kompatiblen Server bereitstellen. Die Startmigration führt unter der bestehenden
Transaktionssperre auf DB-Stand 4. `help_uses` bindet jede Vorgangs-UUID an
Konto, Raum, Rätsel und Versuch. `attempt_highs.completion_uses` bewahrt die
angenommene Abschlussgrundlage. v3-Schlüssel haben intern das Präfix `/v3/`,
das außerhalb der v2-Raumgrammatik liegt. Readiness, v3-Checkpoint und einen
isolierten Backup-/Restore prüfen, anschließend den B-Client veröffentlichen.
Alte Archive behalten den oben dokumentierten Wiederherstellungsweg.

## v4 attempt time (ZEIT-SYNC-B)

`/v4/spaces/{space}` reads and writes the same progress rows, device watermark
and receipts as `/v3/spaces/{space}`. A v4 snapshot adds `time`: the absolute,
confirmed active time of its attempt UUID (`open`, `measured` or `unknown`).
Migration 005 adds `attempt_times` (one current time per attempt),
`completions` (append-only, one row per account, space, puzzle and attempt) and
an `attempt_time` column on versions and candidates. An applied v4 snapshot
replaces the attempt's time; a conflict keeps the candidate's own time and
never sums. A resolve or restore takes the chosen version's stored time. A
booked completion freezes the attempt's time. The service assigns its first
solution flag, check and reveal counts and stars from the frozen help basis.
An identical repeat returns the booked completion; a differing one is rejected
with `completion_conflict`. v3 requests leave stored time unchanged and their
records show none. Quotas count the time data. Backup and restore include it.
No live operation, deployment or real account is part of this package.

## Time-only versions and reserved names (ZEIT-DIENST-B)

Migration 006 adds the internal `versions.time_only` flag; no wire form
shows it. An applied v4 snapshot is a time-only version when its progress
row, after the service's help and best values are applied, equals the
previous current version's and its time is not `measured`. A time-only
version that follows a time-only version replaces it in the history, so a run
keeps only its newest version. Other progress, another attempt, a booked
completion, v3 writes, `reset`, `resolve`, `discard` and `restore` are never
replaced and end a run. The history limit counts stored versions: the current
one plus ten earlier ones. A replaced revision behaves like one that fell out
of the history (`404`, `history_missing`). Revision numbers, receipts,
watermarks, candidates, completions and quotas are unchanged. Backup and
restore carry the flag.

`POST /v1/auth/register` rejects a username that starts with `timetest`
(after lowercasing) with `422 invalid_request`. No account is created and the
invitation stays valid. `SYNC_ALLOW_TIMETEST=1` lifts this for isolated test
services only; the Compose default is `0`. Any other value stops the start.
Existing accounts, login, recovery and sync are unchanged.

Before a live deployment check that no live account starts with `timetest`:

```sh
docker compose exec -T db psql -XAt -U picross -c "SELECT count(*) FROM accounts WHERE username LIKE 'timetest%'"
```

## Updating the API to an exact commit (ZEIT-HÄRTUNG-B)

Build the image from a `git archive` of the exact commit, never from the
working checkout: the archive carries the file modes recorded in git, while a
root-owned checkout can carry other owners and modes into the image.

```sh
commit=<full 40-character commit SHA>
work=$(mktemp -d)
git -C /path/to/picross fetch origin "$commit"
git -C /path/to/picross archive --format=tar "$commit" server/save_sync | tar -x -C "$work"
docker build -t "picross-save-sync-api:$commit" "$work/server/save_sync"
rm -rf "$work"
```

In the service directory with its `.env`, set `SYNC_IMAGE=picross-save-sync-api:<commit>`,
take the backup described above, then replace only the API container:

```sh
docker compose up -d --wait --no-deps --no-build api
```

`--no-build` refuses to build from the local directory and `--no-deps` leaves
the database running. Apply new migrations with `sync.admin migrate` as in
local operation. Without a new migration, roll back by setting the previous
image tag and repeating the same command; after a migration, restore the
backup as described above.
