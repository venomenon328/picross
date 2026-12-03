# PLAN-WEB-C betreiben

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

## Vorbereitete Erweiterung PLAN-WEB-F

Der [Anmerkungsvertrag](../../docs/tools/PLAN_WEB_COMMENTS.md) ist als
Spezifikation freigegeben; die neuen Routen und CLI-Befehle sind noch nicht
implementiert. Der bestehende C/E-Dienst akzeptiert weiterhin nur die beiden
bisherigen Datenfiles. `comments.json` deshalb nicht vorzeitig anlegen.

Die spätere Betriebsumstellung folgt [F-D06](../../docs/tools/PLAN_WEB_COMMENTS.md#f-d06--kompatible-einführung-der-dritten-datei):
kompatiblen F-Dienst bereitstellen, alten Dienst stoppen, vorhandenen Merker
klären, Zweidateistand prüfen, dritte Datei mit gebundenem Migrations-CAS
hinzufügen und unabhängig nachlesen, Altoberfläche erneut prüfen, dann
F-Snapshot und realen HTTPS-Weg prüfen. Vorhandene Daten und Sicherheitsdateien
bleiben erhalten. Nach Migration keinen reinen C/E-Dienst gegen den
Dreidateibaum starten. Tatsächlicher Betreiberauftrag und F-A01-Nachweise in
[#974](https://github.com/venomenon328/picross/issues/974); dieser Abschnitt
behauptet keine bereits erfolgte Umstellung.

## Wiederaufnahme und Abschaltung

- Der gemeinsame Berichtslock schützt die Klassifikation am aktiven Snapshot. Der Merker bleibt nach Timeout oder Prozessabbruch bestehen. `recover` prüft Ursprung, Datenhead und bei Initialisierung den Zielcommit. Bei unverändertem Head ist eine offene Vormerkung weiterhin unbestätigt. Denselben Request mit identischer ID, Revision und Auswahl erneut senden. Fehlt der Payload, lesend weiterklären und mit den gebundenen Commitdaten an den Betreiber geben. Den Merker bei unklarem Providerabschluss erhalten. Den Datenbranch nur vorwärts fortschreiben.
- Bei beschädigter oder fehlender Sicherheitsdatei Dienst stoppen, alte private Datei sichern, Code, Schlüssel und Generation gemeinsam neu erzeugen, die alte Sicherheitsdatei privat aus dem aktiven Pfad archivieren und `init-security` ausführen. Neustart mit der neuen Generation. Gleiches Verfahren für geplanten Codewechsel. Den Schreibmerker und beide Datenbranchdateien beibehalten. Für reguläre Neustarts die bestehenden Dateien verwenden.
- Bei Abschaltung den Dienst anhalten. Der statische Bereich bleibt lesbar, der Browser meldet fehlende Betriebsdaten. Vor Berichtswechsel offene Writes aufklären. Eine spätere Wiederaufnahme nutzt dieselben bestätigten Branchdaten. Webserverzugriffe, Bodies, Cookies, Token und Sicherheitsspeicher gehören nicht in Reviewprotokolle.

## Beauftragte Ideenpflege

`inbox` liest den aktuellen Head und beide validierten Dokumente und gibt die Inbox samt Head und Pfad aus. Rohtext als Motivdaten behandeln. Gegen den offiziellen Bestand prüfen und gemäß [Redaktionsvertrag](../../docs/tools/PLAN_WEB.md#redaktionelle-pflege) ausarbeiten. Nach nachgelesener Main-Integration die fünf Felder des [Abschlussrequests](../../docs/tools/PLAN_WEB_WRITES.md#ki-pflege-und-abschluss) in eine private JSON-Datei schreiben. `python3 -m server.plan_web --config /etc/plan-web/config.json resolve REQUEST.json` prüft Main-Erreichbarkeit, Idee und Beurteilung bzw. die konkrete Doppelungsreferenz. Bei Antwortverlust denselben Request mit gleicher Operations-ID wiederholen. Historische Abschlüsse bleiben an ihre belegte Integration gebunden.
