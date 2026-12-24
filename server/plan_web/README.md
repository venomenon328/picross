# PLAN-WEB betreiben

Der Dienst liefert die [PLAN-WEB-API](../../docs/tools/PLAN_WEB_WRITES.md). Die statische Auswertung bleibt eigenständig. Der Dienst benötigt Python ab 3.11 auf POSIX, die Module dieses Produktcommits und einen unprivilegierten Benutzer. Befehle unten im Repository oder im installierten Modulverzeichnis ausführen.

## Konfiguration und Generation

Die Datei /etc/plan-web/config.json ist nur für den Dienstbenutzer lesbar (0600), außerhalb des Repositorys und aller HTTP-Wurzeln. Sie enthält ein JSON-Objekt mit folgenden Werten.

| Feld | Inhalt |
| --- | --- |
| `repository`, `github_token` | Festes Betreiberrepository in der Form owner/name und dafür vorgesehenes Credential. Datenref ist immer `plan-web-data`. Minimale Contents-Rechte und tatsächlich wirksame Branchregeln bei A01 prüfen. |
| `origin`, `base_path` | Exakte öffentliche HTTPS-Origin ohne abschließenden Slash und absoluter Planungspfad, z. B. `/planung/`. |
| `root`, `state` | Absoluter veröffentlichter Planungsordner und privater separater POSIX-Zustandsordner. |
| `code`, `key`, `auth_epoch` | Unabhängig zufällig erzeugte Base64url-Werte ohne Padding. Mit Python `secrets.token_urlsafe(16)`, `secrets.token_urlsafe(32)` und `secrets.token_urlsafe(16)` direkt in die geschützte Konfigurationsdatei schreiben. |
| `port` | Optionaler Loopback-Port, Standard 8764. Der lokale Nginx-Proxy überschreibt X-Real-IP. |
| `limits` | Optionales Objekt mit positiven Höchstzahlen pro Zeitfenster. Standardwerte und Bedeutung stehen im [Freigabevertrag](../../docs/tools/PLAN_WEB_WRITES.md#csrf-herkunft-und-begrenzung) und in [security.py](security.py). Änderungen auf beobachtete Last begründen. |

Alle Befehle verwenden denselben privaten Konfigurationspfad. Unter systemd beispielsweise `WorkingDirectory=/opt/picross`, `User=plan-web`, `UMask=0077`, `NoNewPrivileges=true`, `Restart=on-failure` und `ExecStart=/usr/bin/python3 -m server.plan_web --config /etc/plan-web/config.json serve` setzen. Den Dienst und den auf Loopback vertrauenswürdigen Proxy auf einem kontrollierten Host betreiben. Der Dienst braucht Leserechte am Bericht und der vorhandenen .plan-web.lock sowie Schreibrechte im privaten Zustandsordner. Der Aktivierer benötigt Lese-/Durchgangsrechte zum Merker, auch nach atomarem Ersatz. Zum Beispiel Dienst und Aktivierer unter demselben dedizierten Planungsbenutzer ausführen.

## Erstinbetriebnahme und Probe

1. **A01 im isolierten Testrepository.** Konfiguration, separates Veröffentlichungsziel und synthetischen Quellstand für das Testrepository binden. Dort mit den folgenden Initialisierungsschritten einen ausschließlich synthetischen Datenbranch vorbereiten. Anschließend `python3 -m server.plan_web --config /etc/plan-web/test.json provider-probe --isolated-repository OWNER/TESTREPO` ausführen. Die Probe schreibt zwei konkurrierende synthetische Eingänge auf demselben erwarteten Head. Sie prüft genau einen Gewinner, Parent, Dateibytes und unveränderten Main-Head. Resultat, verwendete Berechtigungen und tatsächliche Regeln gesondert dokumentieren. Eine unklare Providerantwort vor weiterer Probe lesend klären.
2. **A02 im beauftragten Betrieb.** Quellcommit auf Main, beide Beurteilungsquellen, vorhandene Daten und gewünschten Einstieg frisch feststellen. Einen neuen abgeschirmten Zielbereich vorbereiten. Den identischen Aktivierer des Produktcommits außerhalb des Webroots installieren. `PLAN_WEB_PENDING_FILE` in dessen serverseitiger Startumgebung auf `<state>/pending.json` setzen, alternativ `--marker` bei direktem Aufruf. Der Default ist `<root-Elternordner>/.plan-web-state/pending.json`. Der Pfad muss mit dem Dienst übereinstimmen und außerhalb ausgelieferter Verzeichnisse liegen.
3. Für eine neue Installation den privaten Zustandsordner mit Modus 0700 anlegen, `init-security` und `init-marker` einmalig mit dem CLI-Präfix ausführen. Die Befehle erwarten abwesende Zieldateien. Den manuell gebauten Mainbericht im abgeschirmten Ziel mit dem Aktivierer laden. Merker und gemeinsamer Lock müssen bereits erreichbar sein.
4. `python3 -m server.plan_web --config /etc/plan-web/config.json migrate --main MAIN_SHA` zeigt den vollständigen Leseplan. Alle gesetzten Kandidatenwerte und ungeklärten Rätselwerte einzeln entscheiden. Nur nach bestätigtem Plan, gesicherter Ausgangslage und Betriebsfreigabe denselben Befehl um `--apply` ergänzen. Der Initialisierer prüft beide Dokumente am vorbereiteten parentlosen Commit und legt die Ref bedingt an. Bei Unterbrechung denselben Befehl auf derselben Quelle wiederholen.
5. Dienst starten, [Nginx-Include](../../tools/plan_web/nginx-planning.conf) im TLS-Server für den Planungspfad laden. Für abweichenden Basisordner URL in Vorlage, Bericht und Dienst gemeinsam anpassen. `nginx -t`, danach Reload. Unter der tatsächlichen öffentlichen URL statischen Einstieg und Ressourcen, anonymen Rohideeneingang samt Quittung, verweigerte anonyme sowie freigeschaltete Vormerkung, Logout und Ausfallzustand prüfen. Eigens freigegebene Probeeinträge verwenden. Erst nach dokumentierter Prüfung für Besucher freigeben.

## Aktualisierung auf PLAN-WEB-E

Vor der späteren Liveaktivierung im bestehenden isolierten A01-Repository den
gebündelten GraphQL-Read, eine gezielte Blob-Nachladung bei gekürztem Text,
die CAS-Mutation und den unabhängigen Readback am E-Head prüfen. Die bestehende
`provider-probe` meldet getrennte REST-/GraphQL-Aufrufzahlen, vom Reader
beobachtete GraphQL-Punkte und verfügbare Kontingentheader. Zuordnung zum
Test-Head und die tatsächlichen Kosten dort dokumentieren. Eine bestehende
Installation verwendet ihren Datenstand und ihre vorhandenen Sicherheitsdateien.

Zuerst den kompatiblen Dienst aktualisieren und die alte Snapshotoberfläche
gegen ihn prüfen. Danach den E-Snapshot unter demselben engen
`/planung/api/v1/`-Proxy aktivieren. State, öffentliche Ideenliste und
bestätigte Antwortprojektion prüfen. Ein älterer Dienst liefert weiterhin
Einzelquittungen, die E-Oberfläche weist auf die erforderliche Aktualisierung hin.

## Aktualisierung auf PLAN-WEB-F

1. Im gesonderten Betriebsauftrag F-A01 zuerst mit der vorgesehenen Konfiguration im isolierten Provider-Testrepository ausführen. Die folgenden Kommandos verwenden das Präfix `python3 -m server.plan_web --config KONFIGURATION`. Alten Dienst stoppen, offene Operationen mit dem kompatiblen Dienst klären und dieselbe Sicherheitsdatei, Generation, Merker und Locks verwenden.
2. F-Dienst und zugehörigen Aktivierer bereitstellen. Auf dem Zweidateistand die Altoberfläche mit Vormerkung und Rohideeneingang prüfen. `comments-upgrade` zeigt Datenhead und geplante Datei. Nach Prüfung `comments-upgrade --apply --expected-head SHA` ausführen. Bei Konflikt erneut planen. Bei unklarem Ausgang zunächst lesend klären. Der Befehl erhält vorhandene F-Daten bei Wiederaufnahme.
3. Am bestätigten Migrationscommit Parent, beide unveränderten Altblobs, alte Historie und neue leere Datei prüfen. Im isolierten Repository Add, Delete und beide Replays mit der v2-API durchführen. Reale Quotenheader und GraphQL-Kosten im Betreiberbeleg festhalten. Altoberfläche erneut prüfen, anschließend F-Snapshot aktivieren und den realen HTTPS-/Proxyweg prüfen. Nach Migration bei Störung Writes stoppen und mit kompatibler F-Version wiederaufnehmen.
4. Eine ausdrücklich beauftragte Zuordnung nach bestätigtem Motivabgleich mit `comments-transfer REQUEST.json` planen. Die Datei enthält `operation_id,idea_id,puzzle_id,source_main,target_main`. Beide Main-Belege, Ziel im aktiven Bericht, Datenhead und Anzahlen prüfen. Derselbe Request mit `--apply` speichert die Zuordnung. Eine Wiederholung verwendet dieselbe Operations-ID.

Öffentliche Kommentarwrites haben eigene Zähler `comments_ip` und `comments_all`. Ein unklarer Kommentarwrite hält den Berichtswechsel gesperrt. Die betroffene Operation mit ihrer ursprünglichen ID und Nutzlast klären. [Datenvertrag und Rückfall](../../docs/tools/PLAN_WEB_COMMENTS.md) und [Betriebsgate F-A01](https://github.com/venomenon328/picross/issues/974#issuecomment-7382993569).

## Aktualisierung auf PLAN-WEB-H-B

Die Umstellung erfolgt im gesonderten Betreiberauftrag nach bestätigtem Merge.

1. Aktiven v3-Snapshot mit Kennung, Quellcommit und Manifesthash, installierten
   Dienst/Aktivierer, Main-SHA, Datenhead sowie Proxyregeln und Zustand feststellen.
   Offene Writes nach dem Recoveryvertrag mit ihrer ursprünglichen Operations-ID
   abschließen. Konfiguration, Datenbranch, Sicherheitsdatei, Locks und Merker
   bleiben erhalten. Initialisierungs- und Migrationsbefehle entfallen.
2. Gebundenen H-B-Dienst einschließlich `tools/plan_web/publication.py` und
   den selbstständigen Aktivierer aus demselben Commit in einer neuen
   Modulversion bereitstellen. Dienst kontrolliert auf die neue Version
   umstellen. Den bereits aktiven v3-Bericht und seine API-Projektionen
   zuerst unter dem neuen Reader prüfen.
3. In der [Nginx-Referenz](../../tools/plan_web/nginx-planning.conf) erweitert
   H-B ausschließlich die Snapshot-PNG-Freigabe. Bei Caddy den bestehenden
   statischen Snapshot-Matcher im isolierten Planungs-Handler um
   `^/planung/snapshots/[1-9][0-9]*-[1-9][0-9]*-[0-9a-f]{40}/backgrounds/pz-[a-z0-9][a-z0-9-]{0,59}[.]png$`
   ergänzen, etwa als zusätzliche Alternative in dessen `path_regexp`.
   Den vorhandenen Dateiserver und Header
   `Cache-Control: public, max-age=31536000, immutable` gemeinsam verwenden.
   `Content-Type: image/png`, 404 für ungültige Pfade und den unveränderten
   direkten API-Proxy separat prüfen. API-, Zugangs- und Fallback-Regeln
   anderer Bereiche bleiben erhalten. Die tatsächliche Caddy-Datei und
   Handler-Reihenfolge vor Anpassung lesen. Zuerst `caddy validate` und
   eine isolierte HTTP-Probe ausführen, anschließend nur die geprüfte Fassung laden.
4. v4 am aktuellen Main-Commit manuell bauen und prüfen. Erst nach
   ausdrücklicher Livefreigabe den Workflow **PLAN-WEB Auswertung** dort mit
   Publish ausführen. Anschließend Snapshotkennung, Commit, Manifest,
   PNG-URL, Detailbilder, Anmerkungsdatum, State, Anmerkungen und Vormerkungen
   sowie den H-A-Bestand prüfen. Schreibproben brauchen eine eigene Freigabe
   oder eine isolierte Umgebung.

Vor fehlerhafter Aktivierung bleibt der alte Snapshot aktiv. Nach erfolgter
Aktivierung bei Bedarf Schreibzugriff anhalten, den offenen Zustand mit
dem kompatiblen Reader klären und kontrolliert wiederaufnehmen. Falls ein
v3-Bericht erforderlich wird, über einen separat beauftragten und geprüften
Generator-/Frontend-Rückfall-PR H-A und spätere Main-Änderungen erhalten.
Den v3-Bericht anschließend am neuen Main-Commit über den normalen manuellen
Workflow mit höherer Laufkennung und derselben Markerprüfung aktivieren.
v3/v4-kompatibler Dienst, Aktivierer und Betriebsdaten bleiben dabei installiert.
Der Einstieg wird nur durch eine reguläre Aktivierung fortgeschrieben.

## Aktualisierung auf PLAN-WEB-I-A

I-A-L01 gehört zum gesonderten Betreiberauftrag vor dem ersten v5-Snapshot.

1. Kennung, Quellcommit und Manifesthash des aktiven Snapshots sowie die
   installierte Dienst-, Aktivierer- und Proxyfassung erfassen. Offene
   Operationen mit dem bestehenden Recoveryverfahren klären.
2. Den neuen Dienst und Aktivierer einschließlich
   `tools/plan_web/publication.py` aus demselben freigegebenen Produktcommit
   installieren. Den vorhandenen Snapshot und die API unter `/planung/api/v1/`
   mit diesem Reader prüfen. Der Datenbranch braucht keine Migration.
3. Die [Nginx-Referenz](../../tools/plan_web/nginx-planning.conf) übernimmt den
   zusätzlichen Kapitelbildpfad. Bei Caddy den statischen Matcher im
   Planungs-Handler um
   `^/planung/snapshots/[1-9][0-9]*-[1-9][0-9]*-[0-9a-f]{40}/chapter-images/[a-z][a-z0-9-]{0,63}[.]png$`
   ergänzen. Dieselbe Auslieferung für `image/png` mit
   `Cache-Control: public, max-age=31536000, immutable` verwenden. Die
   Konfiguration prüfen und laden, bevor ein v5-Snapshot aktiviert wird.
4. Den v5-Bericht zunächst isoliert mit Manifest, Schreibmerker und realer
   Planungspfadstruktur prüfen. Nach Livefreigabe den gebundenen Snapshot
   regulär aktivieren. Am tatsächlichen Ziel Einstieg, Manifest, Kapitelbilder,
   404 für unbekannte Ressourcen und lesenden State mit passendem Kontext prüfen.

## Wiederaufnahme und Abschaltung

- Der gemeinsame Berichtslock schützt die Klassifikation am aktiven Snapshot. Der Merker bleibt nach Timeout oder Prozessabbruch bestehen. `recover` prüft Ursprung, Datenhead und bei Initialisierung den Zielcommit. Bei unverändertem Head ist eine offene Vormerkung weiterhin unbestätigt. Denselben Request mit identischer ID, Revision und Auswahl erneut senden. Fehlt der Payload, lesend weiterklären und mit den gebundenen Commitdaten an den Betreiber geben. Den Merker bei unklarem Providerabschluss erhalten. Den Datenbranch nur vorwärts fortschreiben.
- Bei beschädigter oder fehlender Sicherheitsdatei Dienst stoppen, alte private Datei sichern, Code, Schlüssel und Generation gemeinsam neu erzeugen, die alte Sicherheitsdatei privat aus dem aktiven Pfad archivieren und `init-security` ausführen. Neustart mit der neuen Generation. Gleiches Verfahren für geplanten Codewechsel. Den Schreibmerker und beide Datenbranchdateien beibehalten. Für reguläre Neustarts die bestehenden Dateien verwenden.
- Bei Abschaltung den Dienst anhalten. Der statische Bereich bleibt lesbar, der Browser meldet fehlende Betriebsdaten. Vor Berichtswechsel offene Writes aufklären. Eine spätere Wiederaufnahme nutzt dieselben bestätigten Branchdaten. Webserverzugriffe, Bodies, Cookies, Token und Sicherheitsspeicher gehören nicht in Reviewprotokolle.

## Aktualisierung auf PLAN-WEB-RESERVATIONS-A

Vor dem ersten neuen Snapshot nach Merge im separat beauftragten Betrieb
zuerst die aktuelle Dienstversion aus demselben gebundenen Produktcommit
installieren. Offene Operationen und Merker nach dem bestehenden
Recoveryvertrag klären; Konfiguration, Datenbranch, Sicherheitsdatei,
Aktiviererformat und Proxy bleiben unverändert. Kein Migrationsbefehl.
Mit dem neuen Dienst zunächst den aktiven Altbericht und dessen State lesen.
Anschließend den neuen Mainbericht manuell bauen, manifestprüfen und erst
nach Livefreigabe aktivieren. Vor Freigabe den tatsächlichen Snapshotcommit,
State, aktuelle und vorläufige Vormerkungen prüfen (Schreibproben nur isoliert
oder eigens beauftragt). Ein älterer Dienst weist vorläufige Vormerkungen
noch zurück; daher die neue Oberfläche nicht vor dem Dienst ausliefern.

## Aktualisierung auf KAMP-P

Vor dem ersten v6-Snapshot im gesonderten Betreiberauftrag:

1. Kennung, Quellcommit und Manifesthash des aktiven Snapshots sowie die
   installierte Dienst- und Aktiviererfassung erfassen. Offene Operationen und
   Merker nach dem bestehenden Recoveryvertrag klären.
2. Zuerst Dienst und Aktivierer einschließlich `tools/plan_web/publication.py`
   aus demselben freigegebenen Produktcommit installieren. Mit ihnen den aktiven
   v5-Bericht, State, Anmerkungen und Vorschläge lesen. Konfiguration,
   Datenbranch, Sicherheitsdatei und Proxy bleiben unverändert. Kein
   Migrationsbefehl.
3. Danach den v6-Bericht am aktuellen Main-Commit manuell bauen, manifestprüfen
   und erst nach Livefreigabe aktivieren. State, Vormerkungen und Anmerkungen am
   neuen Snapshot lesen, Meilen und Bekanntheit an einem Kapitel prüfen.

Die umgekehrte Reihenfolge funktioniert nicht. Ein alter Aktivierer lehnt den
v6-Bericht ab, und der bisherige Bericht bleibt aktiv. Ein alter Dienst meldet
bei aktivem v6-Bericht `report_unavailable` und nimmt keine Vormerkungen oder
Anmerkungen an. Nach der Aktivierung deshalb nicht auf einen älteren Dienst
zurückgehen.

## Beauftragte Ideenpflege

`inbox` liest den aktuellen Head und den vollständigen validierten
Betriebsbaum und gibt die Inbox samt Head und Pfad aus. Rohtext als Motivdaten
behandeln. Gegen den offiziellen Bestand prüfen und gemäß
[Redaktionsvertrag](../../docs/tools/PLAN_WEB.md#redaktionelle-pflege) ausarbeiten.
Nach Einführung von G erfolgt der reguläre Abschluss aus der Batchdatei des
integrierten PRs.

## Automatischer Vorschlagsabschluss PLAN-WEB-G

Der [Workflow](../../.github/workflows/plan-web-resolve.yml) enthält einen
lesenden Gatejob und einen Schreibjob mit kurzlebigem `GITHUB_TOKEN` und
`contents: write`. Der Schreibjob verarbeitet ausschließlich gebundene neue
Main-Aufträge über GraphQL `createCommitOnBranch(expectedHeadOid)` gegen
`plan-web-data`. Die Repositoryvariable `PLAN_WEB_RESOLUTION_ENABLED` mit
dem Wert `true` schaltet den Schreibjob nach der Einführung frei.
Ein Auftrag bei deaktiviertem Writer ergibt einen sichtbaren Gatefehler.
Ein Main-Push ohne neue Aufträge bleibt lesend.

### Einmalige isolierte Einführung G-A01

1. Erst mit separater Freigabe das isolierte Repository
   `venomenon328/picross-plan-web-a01` verwenden. Die bewusst synthetische
   Main-Historie, den integrierten Workflowcode und einen eigenen
   F-kompatiblen Datenbranch mit den drei gültigen Betriebsdateien frisch
   nachweisen. Vorhandene fremde Probedaten erhalten. Ein anderes
   isoliertes Repository benötigt eine bewusst geprüfte Bindung im Code.
2. Actions- und Branchregeln für `main` und `plan-web-data` prüfen.
   Im autorisierten Testrepository den Writer freischalten. Einen
   synthetischen Redaktions-PR mit Auftragsdatei prüfen und per Squash
   in dessen `main` integrieren. Den tatsächlichen Lauf samt Versuch,
   Integrations-SHA, verwendeter Credential-Art und effektiven Rechten
   festhalten. Den Datenref und die drei Blobs separat lesen. Parent,
   tatsächliche Operations-ID, Revision und bytegleiche Fremdblobs prüfen.
3. Eine konkurrierende Datenaktion und einen identischen Rerun prüfen.
   Einen falschen Revisionsbeleg und eine isolierte Rechteablehnung
   nachweisen. Bei Ablehnung geschlossen fehlschlagen und den
   beobachteten Ref prüfen. Lauf, Versuch, vorherige und nachfolgende
   SHAs sowie das Ausbleiben von Main-, Produktionsdaten- und
   Deploymentwrites im PR oder Issue belegen.
4. Vor dem ersten autorisierten produktiven Batch Ref- und
   Workflowrechte des Produktionsrepositorys prüfen. Bei passendem
   isoliertem Nachweis und gesonderter Betriebsfreigabe die
   Repositoryvariable setzen. Beim ersten genehmigten Batch den
   bestätigten Readback nachlesen. Ein zusätzliches Credential erfordert
   eine konkret begründete gesonderte Freigabe.

### Fehlgeschlagene oder unterbrochene Läufe

Die Zusammenfassung führt je Entscheidung Operations-ID, Datenhead,
Revision und Ergebnis. `confirmed` und `replayed` sind bestätigte Abschlüsse.
Bei `conflict` den konkret betroffenen Eingang prüfen. Bei
`open_unconfirmed` den aktuellen Inboxstand lesen und nach Behebung der
Ursache denselben GitHub-Lauf erneut ausführen. Für eine gezielte
Wiederaufnahme **PLAN-WEB Vorschläge abschließen** auf `main` starten und
`batch_id` sowie `integration_main` aus dem ursprünglichen Auftrag beziehungsweise
der Laufzusammenfassung angeben. Die SHA bezeichnet den Commit, der die
Datei eingeführt hat. Der Workflow prüft die Herkunft und die weiterhin
unveränderte Datei. Erfolgreiche Einträge werden als Replay bestätigt.
Der Lauf schreibt keine zweite Statusdatei. Tokenwerte und Rohtexte
gehören nicht in Statusprotokolle.

Der CLI-Fallback bleibt für autorisierte Betreiber verfügbar.
Bei nachgelesener Main-Integration die fünf Felder des bestehenden
[Abschlussrequests](../../docs/tools/PLAN_WEB_WRITES.md#ausführung-und-bestätigung)
mit gebundener Integration in eine private JSON-Datei schreiben.
`python3 -m server.plan_web --config /etc/plan-web/config.json resolve REQUEST.json`
prüft Main-Erreichbarkeit, Idee und Beurteilung beziehungsweise die
Doppelungsreferenz. Bei Antwortverlust dieselbe Operations-ID und
Nutzlast verwenden.
