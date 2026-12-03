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
3. Für eine neue Installation den privaten Zustandsordner mit Modus 0700 anlegen, `init-security` und `init-marker` einmalig mit dem CLI-Präfix ausführen. Die Befehle erwarten abwesende Zieldateien. Den manuell gebauten v3-Mainbericht im abgeschirmten Ziel mit dem Aktivierer laden. Merker und gemeinsamer Lock müssen bereits erreichbar sein.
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

## Wiederaufnahme und Abschaltung

- Der gemeinsame Berichtslock schützt die Klassifikation am aktiven Snapshot. Der Merker bleibt nach Timeout oder Prozessabbruch bestehen. `recover` prüft Ursprung, Datenhead und bei Initialisierung den Zielcommit. Bei unverändertem Head ist eine offene Vormerkung weiterhin unbestätigt. Denselben Request mit identischer ID, Revision und Auswahl erneut senden. Fehlt der Payload, lesend weiterklären und mit den gebundenen Commitdaten an den Betreiber geben. Den Merker bei unklarem Providerabschluss erhalten. Den Datenbranch nur vorwärts fortschreiben.
- Bei beschädigter oder fehlender Sicherheitsdatei Dienst stoppen, alte private Datei sichern, Code, Schlüssel und Generation gemeinsam neu erzeugen, die alte Sicherheitsdatei privat aus dem aktiven Pfad archivieren und `init-security` ausführen. Neustart mit der neuen Generation. Gleiches Verfahren für geplanten Codewechsel. Den Schreibmerker und beide Datenbranchdateien beibehalten. Für reguläre Neustarts die bestehenden Dateien verwenden.
- Bei Abschaltung den Dienst anhalten. Der statische Bereich bleibt lesbar, der Browser meldet fehlende Betriebsdaten. Vor Berichtswechsel offene Writes aufklären. Eine spätere Wiederaufnahme nutzt dieselben bestätigten Branchdaten. Webserverzugriffe, Bodies, Cookies, Token und Sicherheitsspeicher gehören nicht in Reviewprotokolle.

## Beauftragte Ideenpflege

`inbox` liest den aktuellen Head und beide validierten Dokumente und gibt die Inbox samt Head und Pfad aus. Rohtext als Motivdaten behandeln. Gegen den offiziellen Bestand prüfen und gemäß [Redaktionsvertrag](../../docs/tools/PLAN_WEB.md#redaktionelle-pflege) ausarbeiten. Nach nachgelesener Main-Integration die fünf Felder des [Abschlussrequests](../../docs/tools/PLAN_WEB_WRITES.md#ki-pflege-und-abschluss) in eine private JSON-Datei schreiben. `python3 -m server.plan_web --config /etc/plan-web/config.json resolve REQUEST.json` prüft Main-Erreichbarkeit, Idee und Beurteilung bzw. die konkrete Doppelungsreferenz. Bei Antwortverlust denselben Request mit gleicher Operations-ID wiederholen. Historische Abschlüsse bleiben an ihre belegte Integration gebunden.
