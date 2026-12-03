# Picross: modularer Entwicklungsworkflow v2

Dokument-ID: `ci-workflow`
Status: `active`
Zuständigkeit: Picross-Paketplan, automatische Auswahl, Buildpflicht und
Aufbewahrung. Generische Befugnisse/Testlebenszyklen bleiben in `dev-rules`.
Ursprüngliche Entscheidung: [#517](https://github.com/venomenon328/picross/issues/517).

## Geltung und Herkunft

[WORKFLOW](../dev-rules/WORKFLOW.md), [CI-Vertrag](../dev-rules/CI_CONTRACT.md), [Arbeitsablage](../dev-rules/WORKSPACE.md) und [Übergabe](../dev-rules/HANDOFF.md) sind generisch. Dieses Profil bindet ihre tatsächliche Picross-Ausführung. Der lokale Regelstand wird ausdrücklich weiterentwickelt; `venomenon328/dev-rules` und andere Projekte werden nicht geändert.

Dieser Vertrag ersetzt frühere automatische Vollauswahl, verpflichtende Gesamtlaufzeiten, feste CI-Artefaktmengen, pauschale technische Uploads und den P3-A-Fingerprint-Freigabeprozess. Die alten CI2-/P3-A-Berichte bleiben historische Nachweise. Produktgarantien und erforderliche aktuelle Abnahmen werden dadurch nicht aufgehoben. Module verwenden die jeweils aktuellen nativen Reader/Verträge; [P2-F-C/D03](CI_C_NATIVE_GROUPS.md#p2-f-c-v01--502-buch-lifecycle-nur-auf-ausdrücklichen-anlass) entfernt den eigenen Buch-Lifecycle auch aus dem ausdrücklich gewählten `native.export`.

## Automatischer Kern

[Package CI](../../.github/workflows/ci-modular.yml) läuft für PRs und main; die stabilen Checks heißen `docs` und `ci-required`.

- `docs`: aktuellen Paketplan prüfen, kleine Plan-/Ergebnisregressionen, Dokumentintegrität und Metadatencheck gegen neue generierte Archivklassen. Kein vollständiges `unittest discover` im Kern.
- `ci-required`: echte erfolgreiche Kernprüfung voraussetzen, Plan aus ursprünglichem Ereignis/Quellcommit erneut lesen, bei buildpflichtigem Umfang das reguläre Windows-x64-Paket erstellen und ausschließlich angeforderte Zusatzmodule ausführen. Originale der gewählten nativen/Fachmodule werden im selben Job unabhängig geprüft.
- Die angeforderten Module laufen als exakte `verify`-Matrixteile auf getrennten
  Runnern. Jeder Teil liest denselben ursprünglichen Gesamtplan und prüft seine
  Zugehörigkeit sowie Head/Basis/Testmerge frisch. Modulinhalt und Originalreader
  bleiben vollständig; keine Ergebnisübernahme zwischen Jobs. Der Windowsbau ist
  ein eigener Teil, außer `native.export` liefert ihn bereits. `ci-required`
  verlangt erfolgreiche `docs` und **alle** angeforderten Matrixteile; fehlende,
  übersprungene, abgebrochene oder fehlgeschlagene Teile sind kein Erfolg.
  Ohne Zusatzmodule und Baupflicht prüft ein expliziter `source`-Teil die Bindung.
- Windows-Download: EXE, Konsolenhilfe, PCK, Anleitung und Lizenzen; ein flaches ZIP durch den Uploaddienst. Kein Technikbaum. Ein Linuxexport ist kein behaupteter nativer Windows-Start. Bei gewähltem `native.export` wird dessen geprüftes Paket wiederverwendet statt doppelt gebaut.
- main führt nur diesen Kern aus und übernimmt keine Zusatzmodule des gerade abgeschlossenen Pakets. Die Buildausnahmen gelten auch im Main-Nachlauf. Quellen-/Planintegrität und Ergebnisgate bleiben erforderlich.

### Buildfreie Änderungen

Die Auswahl bindet den vollständigen Ereignis-Diff, einschließlich Löschungen und
beider Seiten einer Umbenennung. Dokumente (Markdown in den Dokumentationsbereichen,
HTML-Sheets und ihre Dokumentressourcen), reine Produktionsdateien gemäß
[`content_path`](../../tools/ci_paths.py), der aktuelle Paketplan und die
unten genannten Planungsdatenpfade lösen allein keinen Player-Build aus.
Die Produktionsausnahme umfasst Authoringablage, registrierte Rätselinhalte,
generierte Runtime-Daten/-Bilder und deren reine Datenbereinigung. Dazu gehören
auch die Rätselrecords `content/puzzles/pz-<id>.json`
und ihre Assets `game/art/backgrounds/pz-<id>.png` / `.txt`. Diese vollständigen
Pfadmatches verwenden dieselbe geschlossene ID-Grammatik wie das flache Recordinventar:
`pz-[a-z0-9][a-z0-9-]{0,59}`. Capabilitydateien, Loader, Shader und `.import`-Dateien
sind keine Produktionsdaten. Code, gemeinsame Spielgrafik, Werkzeug-/CI-Änderungen,
unbekannte Pfade oder nicht reguläre Dateimodi
fallen nicht unter die Ausnahme. Der Diff darf die erlaubten Klassen kombinieren.
Die getrennte Serverausnahme behält ihren Umfang.

Diese Planungsdatenpfade sind in PR und Main buildfrei, jeweils mit Git-Modus
`100644` oder `000000` für die fehlende Seite:

- `tools/plan_web/chapters.json`
- `tools/plan_web/candidates.json`
- `tools/plan_web/puzzles.json`
- `tools/plan_web/idea-resolution-requests/<UUIDv4>.json` mit kanonischer
  kleingeschriebener UUIDv4. Das Datenmodul prüft Neuanlage und Löschung.

`player.required` und der Auswahlgrund stehen im Laufplan. Ohne Buildpflicht werden
weder Player erzeugt/hochgeladen noch Enginearchive wiederhergestellt. Die Wahl eines Werkzeugmoduls oder von
`production.*` erzwingt allein keinen Player. Ausdrücklich angeforderte
`native.*`, `preflight` und `delivery` benötigen dagegen die Toolchain und aktivieren
den Build; das ist zusätzlicher technischer Prüfauftrag, keine Pflicht je Rätsel.
Ein manueller Package-CI-Dispatch bleibt ein ausdrücklicher Bauauftrag. Ohne sicher
klassifizierbaren Diff wird die Ausnahme nicht angenommen.

## Paketplan und verfügbare Module

[.ci/package.json](../../.ci/package.json) gehört zum aktuellen PR und muss gegenüber dessen Basis geändert sein. Kein Plan, unbekannte/duplizierte Module oder fehlende Testlebenszyklusentscheidung sind Fehler; es wird nicht ersatzweise alles gestartet. Der Plan bindet Issue, Paket, Auswahl, Zweck, bewusst ausgelassene Abdeckung, Änderungen an Tests/Kern und optionale technische Aufbewahrung. Neue Pakete setzen `evidence.mode` standardmäßig auf `none`.

| Modul | Tatsächlicher Umfang |
| --- | --- |
| `sync.server` | Isolierter Konto-/Snapshotdienst, HTTP, PostgreSQL und Restore gemäß SYNC-A |
| `tools` | Ausdrücklich gewählte vollständige Python-Werkzeugdiagnose mit optionaler Produkthead-Vorschau |
| `tools.plan_web.data` | Vollständiger gebundener PLAN-WEB-Bericht, Manifestprüfung, statische Abschlussaufträge und kleine synthetische Modulregressionen |
| `tools.plan_web.generator` | Berichtsgenerator und Darstellung mit Python, Node und POSIX |
| `tools.plan_web.writes` | Schreibdienst und atomarer Vorschlagsabschluss mit synthetischem GitHub, SQLite, Threads und isoliertem Loopback |
| `tools.pw.remote` | PW-Remote und Originalreader mit synthetischer API und lokalen Git-Remotes |
| `tools.pw.workspace` | Workspace, Inbox, Entfernung, Lieferungen, Launcher, GitHub-HTTP und Authoring-Sheet |
| `tools.pw.publication` | Arbeits- und FINAL-Publikation mit lokalen Git-/Worktree-/Lease-Fällen |
| `tools.editor` | Bestandseditor mit synthetischen Bild- und Loopbackfällen |
| `tools.updates` | Installer, Launchersmoke und signierte Update-/Release-Eingänge |
| `tools.production` | Vorhandene top-level Produktions-, Katalog- und JS-Werkzeugtests |
| `tools.ci` | CI-Auswahl, Offline-Harness-/Reader-, Speicherbrücken- und Git-Publikationsregressionen |
| `preflight` | Gebundene Toolchain-/Smoke-/Exportprüfung |
| `native.core`, `native.history`, `native.catalog`, `native.completion`, `native.adapters`, `native.graphics`, `native.export` | Unabhängige Gruppen des aktuellen nativen Harness; aktuelle Gruppenverträge und Reader |
| `production.solver`, `production.images`, `production.adapter`, `production.catalog` | Bestehende synthetische Fachgruppen und zugeordnete Integrationen |
| `delivery` | Regulärer Webbuild und isolierte lokale SSH-/HTTP-Referenz; kein Live-Deployment |

Für eine reine erstmalige RI-Lieferung genau einer regulären `pz-<id>`
auf `content/integrate-<id>` gilt der geschlossene Plan
`production-ci-plan/v1`. Er ersetzt das Feld `issue` durch
`puzzle_id`, nennt `package=Integration-<id>`, begründet
Zweck und ausgelassene Abdeckung und setzt `modules=[]`,
`test_changes=[]`, `core_change=null` sowie
`evidence={mode:none,purpose:null,expires:null}`.
Record und Produkt-PR tragen die tatsächliche Produktionsentscheidung.
Die [gemeinsame Planerzeugung](../../tools/ci_production_plan.py) gilt für
Codex lokal und den ChatGPT-Worker v2.

CI liest den neuen Plan aus dem Original-PR-Head. Der vollständige
Git-Diff muss genau den regulären Satz neuer Lieferdateien für die gebundene
ID, den Paketplan und die bestehende Runtimeprojektion enthalten. Der Vergleich prüft beide Seiten einer Umbenennung und die Git-Dateimodi. Die Runtime erhält ausschließlich die Zeile der neuen ID. Neu entstehen genau der Einzelrecord, die Definition, Reveal mit Notice und beide UI-Profile. Bei selected kommen Hintergrund-PNG und Notice hinzu. none und standard benötigen allein die Entscheidung im Record. Gemischte Diffs, weitere IDs, Bestandsrevisionen und Cleanup benötigen einen Entwicklungsplan.
`development-ci-plan/v1` behält die eigene Issue-URL und den bisherigen
Test-/Kernvertrag. In beiden Fällen folgt die Buildpflicht aus dem tatsächlichen
Diff.

Die Module `tools.ci` und `tools` enthalten die Offline-Regressionen zum
[Git-Publikationsvertrag](../tools/GIT_PUBLICATION.md). Der Metadatencheck im
Kern läuft nach Veröffentlichung. Die Objektprüfung vor dem ersten Upload
gehört zum jeweiligen Publisher.

Chromium bleibt ein separat ausdrücklich manuell gestarteter Diagnosepfad. Allgemeine Module, `tools` oder ein gemeinsamer Dateipfad starten keinen Browser. Der alte [Diagnoseworkflow](../../.github/workflows/ci-chromium.yml) besitzt keine automatischen PR-/Push-Trigger; sein Ergebnis heißt `Diagnostic result`, nicht `ci-required`. Alte Auswahl-/Lifecyclehelfer sind kein zweiter aktueller Normvertrag. Ein manueller Diagnosevollumfang erteilt keine dauerhafte Pflicht.

Der manuelle Einstieg in Package CI erlaubt die ausdrücklich angegebenen Module, standardmäßig keine; er übernimmt keine gespeicherte Feature-Uploadanforderung. Die Auswahl allein beweist keine fachlich ausreichende Abdeckung: diese Entscheidung gehört in Spezifikation und Review.

## SYNC-A: Servermodul

[SYNC-A in #821](https://github.com/venomenon328/picross/issues/821#sync-a) wählt das optionale Modul `sync.server` für den [Konto-/Snapshotdienst](../../server/save_sync/README.md).

`sync.server` baut das wirkliche Serviceimage aus einem abgegrenzten Serverkontext,
startet eine isolierte Compose-/PostgreSQL-Umgebung und prüft die HTTP-Grenze mit
synthetischen Konten: Authentifizierung/Mandantentrennung, Einladung/Recovery,
geschlossene Fortschrittsstruktur, echte konkurrierende Schreiber, Antwortverlust und
Sequenzwiederholung, Reset, Konfliktentscheidung, Kontingente, Neustart sowie
echtes Backup/Restore in einer zweiten leeren Datenbank einschließlich sicherem
Abgleich nach Restore. SQLite oder ausschließlich interne Funktionsaufrufe
ersetzen diesen Durchstich nicht. Leere, übersprungene oder fehlende erwartete
Prüfungen und fehlerhafte Ergebnisbindung sind kein erfolgreicher Matrixteil.

Das Modul ist `change-scoped`; kein automatischer Einbau in `tools`, Browser-
diagnose oder den Main-Kern. Kleine Gegenproben für Auswahl, Ergebnisgate und
Buildklassifikation bleiben im bestehenden Kern `test_ci_modular.py`. SYNC-A
wählt deshalb kein zusätzliches vollständiges `tools`-Modul; andere Fachmodule
werden nur bei tatsächlichem Änderungsbedarf neu begründet.

Reine reguläre `server/**`-Dateiänderungen sind vom Windows-Playerbau ausgenommen. Der
vollständige Diff einschließlich Umbenennung/Löschung muss ausschließlich diese
Klasse und bereits buildfreie Dokument-/Paketplandateien enthalten. Gemeinsame
Werkzeuge/CI-Dateien, Spielcode, unbekannte Pfade und nicht reguläre Dateimodi
bleiben außerhalb. Der erste gemischte SYNC-A-PR mit CI-Kern-/Workflowänderungen
behält deshalb den regulären Windowsbau.

Einmalige Liefernachweise, ausgelassene Spiel-/Liveabdeckung und Gatezeitpunkte
stehen im Paket. Standardmäßig `evidence.mode=none`, kompakte Actions-Ergebnisse
und laufinterne Entfernung eigener Testdaten/Compose-Ressourcen. Keine Dumps
oder Testgeheimnisse als routinemäßige Downloads; gezielt erforderliche
Revieworiginale folgen dem bestehenden Zustell-/Aufbewahrungsvertrag.

## CI-SLIM-A: redaktionelle Planungsdaten

[CI-SLIM-A in #995](https://github.com/venomenon328/picross/issues/995#ci-slim-a)
legt Paketschnitt, Akzeptanz und Prüfplan fest. Pakete mit redaktionellen
Änderungen an offiziellen Ideen, Kapiteln, Beurteilungen oder Abschlussaufträgen wählen den
eigenständigen Matrixteil **`tools.plan_web.data`**.
Es erzeugt bei jeder Auswahl, auch bei `evidence.mode=none`, aus den realen
Quellen des gebundenen `tested_checkout` einen vollständigen Bericht mit
`kind=preview` und prüft das wirkliche Paket mit den vorhandenen Manifest-/
Ausgabereadern. Erwarteten Commit und Kind kontrollieren. Fehlende oder
inkonsistente Pflichtdateien, ungültige Daten/Referenzen und Readerfehler sind
Fehler. `basis`, bloßer Befehls-Exitcode, Mockdaten oder alte Ergebnisse
ersetzen diese Prüfung nicht. Keine feste reale Motiv-/Rätselzahl als Regression.

[PLAN-WEB-G](https://github.com/venomenon328/picross/issues/1002) bindet auch
reine Abschlusslieferungen an dieses Modul. Es prüft die geänderten
Auftragsdateien samt Modi, Form und Main-Referenzen im gebundenen Testmerge.
Inboxbeleg und Revision werden erst beim tatsächlichen Abschluss geprüft.
Das Modul verwendet keinerlei Betriebsdatenwrites.
Der separate [Abschlussworkflow](../../.github/workflows/plan-web-resolve.yml)
rechnet den Main-Pushbereich selbst nach. Er läuft unabhängig vom
Package-CI-Nachlauf und benötigt weder Player noch Berichtsbau. Der
Implementierungs-PR von G behält den regulären Windowsbau und wählt
`tools.plan_web.data` sowie `tools.plan_web.writes`.

Die [PLAN-WEB-Datensemantik](../tools/PLAN_WEB.md#daten-und-referenzen) bleibt
unverändert: gültige offene oder veraltete Beurteilungen und
`unresolved`/`no_fit` werden sichtbar ausgewiesen, nicht pauschal abgewiesen.
Keine automatische Kuration, Hashbestätigung, Solverläufe, Neubewertungen,
Neuproduktion oder Reads des Betriebsbranches.

Für eine angeforderte Reviewvorschau nennt der Plan
`evidence.files["tools.plan_web.data"] = ["plan-web-preview.zip"]`.
Bei `mode=review` wird dieses Original an `source_head` gebunden und
manifestgeprüft. Der Lauf protokolliert Zweck, Commit, Kind und Dateiumfang
für jedes geprüfte Ergebnis. Bei identischen Commits erfüllt das einmal
geprüfte ZIP beide Zwecke.
Aufbewahrung bleibt optional, zweckgebunden und befristet. Kein Live-Publish.

Der Daten-Matrixteil benötigt ausschließlich den vorhandenen Python-/Git-Weg:
keine vollständige `tools`-Discovery, fachfremden Tests, Playererzeugung,
Enginecache- oder Bild-/Kryptografieinstallation. Ein gesondert wegen des
tatsächlichen Diffs oder ausdrücklich gewählter Module erforderlicher
Playerteil bleibt erhalten. Der Implementierungs-PR von A ändert CI-Code und
benötigt deshalb selbst den regulären Windowsbau.

Head/Basis/Testcheckout/Lauf/Versuch, exakte Matrixzugehörigkeit und vollständiges
Ergebnisgate bleiben verbindlich. Main erbt weiterhin keine Featuremodule.
Das neue Modul ist kein Kernbestandstest und erzwingt keine automatische
Modulauswahl für beliebige Datenänderungen; der Paketplan entscheidet.
A erhält den bisherigen ausdrücklich gewählten `tools`-Umfang samt
Previewweg, ohne neuen Vollsuite-Fallback. Kleine Auswahl-/Bindungsregressionen
gehören begründet in den vorhandenen Kern, fachliche Modulprüfungen bleiben
`change-scoped`; reale Durchstiche und Kostenvergleiche sind einmalige
Paketnachweise nach #995.

## CI-SLIM-B: gezielte Werkzeugprüfungen

Je nach Änderung wählt der Paketplan die betroffenen Werkzeugmodule
aus der Tabelle. Der [Werkzeugrunner](../../tools/ci_tools.py) enthält
die ausführbare Dateizuordnung und lädt nur die gewählten Suites mit ihren
bisherigen Importnamen. Importierte Fixturemodule bleiben als Helfer nutzbar.
`tools.ci` und `tools` gleichen zusätzlich die discoverbaren Dateien mit
der Zuordnung ab. Jede Datei muss genau einmal zugeordnet sein. Der Runner
prüft beim Laden eindeutige Test-IDs, Dateizugehörigkeit und Loaderfehler und
gleicht sie nach dem Lauf mit den gestarteten Fällen und protokollierten
Ergebnissen ab. Leere Ausführung und fehlende Ergebnisse verhindern Erfolg.

Ausdrücklich deklarierte Windows-Ausnahmen erscheinen mit Test-ID und
Grund im Log des Linuxjobs. Dazu gehören die Windows-Dateidisposition
im Inbox-Test, die liveness-Prüfung des Editors, der Kernelmutex des
Installers und ein separater stderr-Handle im Windows-Fensterbetrieb des
Publikationswerkzeugs.
Fehlende Pflichtabhängigkeiten und sonstige Skips verhindern Erfolg.

`tools` verwendet denselben Runner für die vollständige Python-Werkzeugdiagnose.
Der bestehende optionale Vorschauweg am Produkthead bleibt für diese Auswahl
verfügbar. Der Paketplan und der manuelle Dispatch weisen die Kombination
mit einer bereits enthaltenen Werkzeuggruppe zurück. Die Kombination mit
`tools.plan_web.data` ist zulässig, weil der gebundene Datenbericht und seine
eigenen Regressionen einen separaten Prüfauftrag erfüllen.

Bilder und Kryptografie werden getrennt anhand des tatsächlichen Matrixteils
installiert. Die Daten-, Generator- und Schreibdienstteile benötigen weder
Pillow noch Kryptografie. Kryptografie benötigen ausschließlich `tools.updates`
und `tools`. Die Werkzeugteile setzen je nach Gruppe das vorhandene Git, Node
oder Bash/POSIX voraus. Playerbau und Toolchain folgen dem tatsächlichen Diff
und den ausdrücklichen Bauaufträgen.

Die [Paketentscheidung](https://github.com/venomenon328/picross/issues/995#issuecomment-7383501388)
legt die Vorher-/Nachhermessungen und den Testlebenszyklus der
Publikationswächter, der Node-Speicherbrücke und der Workspace-Abbruchprüfung
fest. Zeit- und Bytewerte dienen dem Vergleich. Das allgemeine Laufzeitziel
bleibt weich.

## Laufzeit und Artefakte

Weiches Ziel: **600 Sekunden / zehn Minuten**. Der Runner warnt bei Überschreitung und arbeitet weiter. Die weiche Uhr beginnt vor dem ersten Checkout und umfasst Kernprüfung, Wartezeit zwischen Jobs, Setup und Verifikation bis zum Upload. Verifikation, Modulzeiten und Byteumfang werden getrennt gemessen; anfängliche Queuezeit und endgültige Gesamtlaufzeit einschließlich Upload kommen aus Actions. Es gibt keine maximale Gesamtlaufzeit oder Artefaktgröße als Projekt-Erfolgsgate. Bestehende Prozess-/Netzwerk-Hängerschutzgrenzen bleiben getrennt. Allgemeine Workflow-Timeouts des alten Browserpfads sind entfernt; Plattformgrenzen werden nicht umgangen.

Ohne gesonderte Anforderung bleiben technische Originale nur im eigenen temporären Laufordner. Nach den Readerprüfungen beseitigt der Kontextmanager diesen Ordner. Der kompakte Ergebnistext steht in Actions-Log/Summary. Ein dauerhafter Sammlungskatalog entsteht nicht. Aktive Produktressourcen,
Nutzungsrechte, echte Nutzerdaten und kompakte Freigaben sind keine entbehrlichen
Prüfarbeitsdaten; deren Zuständigkeit steht im [Bestandswegweiser](../history/README.md).

`evidence.mode=review` liefert aktuelle begrenzte Originale/Logs für den benannten Reviewer; `failure` nur bei einem Fehllauf. Beide verlangen einen Zweck und ein Datum. Uploadretention höchstens sieben Tage und nicht über die gewählte Frist hinaus, Windows vierzehn Tage. Das ist eine Aufbewahrungsregel, kein Mengenlimit. Ein späterer Bedarf wird neu angefordert. Liegt eine persönliche Abnahme nach dem Ablauf, muss ihr passender Kandidat bis dahin anderweitig gesichert oder gezielt neu gebaut werden; die verfügbaren Bytes nicht nur behaupten.

### Gezielte Reviewdateien

Für erforderliche unabhängige Abnahmen gilt der [Zustellvertrag](../dev-rules/CI_CONTRACT.md#zustellung-an-einen-unabhängigen-reviewer).
Der Paketplan nennt für review/failure unter evidence.files genau die
Laufdateien pro Matrixteil, beispielsweise {"tools": ["tools.log"]}. Namen
sind relative Pfade im temporären Modul-Arbeitsordner. Fehlende Originale,
Muster und indirekte Dateipfade sind Fehler. Für ausschließlich lokale
Originale gilt die direkte Dateizustellung nach dem Zustellvertrag. Liegt
das lokale Original bereits als aktueller Jobanhang vor, kann ein manueller
Package-CI-Dispatch am Produkt-Head aus dem Eingabefeld review_attachment
(eine vollständige PW-B-Dateireferenz) genau diese Datei als siebentägiges
Reviewartefakt übernehmen. Der Dispatch liest und verifiziert die externen
Bytes vor dem Upload. Er benötigt weder Playerbau noch technische Matrix.

HK-A wählt die erforderlichen HS-PNGs aus dem Grafiklauf per Dateiname. Die
Option `web-review.zip` in `evidence.files["native.graphics"]` exportiert bei
`review` bis zur Planfrist den gebundenen Produkt-Head mit der regulären
Web-Toolchain in einem temporären Checkout. Das Archiv für den menschlichen
Tester enthält die Anleitung zur lokalen Bereitstellung und das Manifest der
Exportdateien. Dieser befristete Zustellweg startet keinen Browser.
Vor dem Upload schreibt der Lauf pro Reviewdatei Pfad, Größe, SHA-256,
Produkt-Head und Frist ins Log.

## Lokale Arbeitsablage

Die im Sheet gespeicherte Codex-Wurzel wird in den Auftrag übernommen; neue eigene Checkouts, Worktrees, Downloads und temporäre Arbeitsdaten bleiben ausschließlich darunter. Ein nicht verfügbarer Pfad ist ein zu meldender Konflikt, keine Erlaubnis für einen Ersatzpfad. Das Sheet beauftragt keine zusätzliche lokale Abschlussbereinigung; alte gespeicherte Bereinigungswerte werden ignoriert. Laufinterne Test-/Artefaktbereinigung und außerhalb des Sheets separat ausdrücklich beauftragte Bereinigung folgen [WORKSPACE](../dev-rules/WORKSPACE.md). Fremde Checkouts und ungesicherte Änderungen bleiben erhalten. Dies konkretisiert [HIL-F01](https://github.com/venomenon328/picross/pull/501#issuecomment-6601103689); Full Access bleibt unverändert. Historisch blockierte Altpfade werden nicht als bereits bereinigt gemeldet.

## Sheet und Abnahme

[Entwicklungssheet](../workflow/Entwicklungsworkflow_Cheat-Sheet.html): Offline-Datei mit Projekten, Browserpersistenz, wählbarer Darstellung (System/Hell/Dunkel), Sicherungsexport, geprüftem JSON-Import und aktiver bedingter Mergeoption. Einstellungen sind browser-/originabhängig; ein anderer Browser oder verschobene lokale Datei kann einen Sicherungsimport benötigen. JSON-Import ändert keine Mergefreigabe oder lokale Arbeitswurzel; frühere Bereinigungswerte sind keine neue Beauftragung.

Mergebefugnis, Review und Selbstreview folgen [WORKFLOW](../dev-rules/WORKFLOW.md)
und dem aktuellen Auftrag. Ein Merge startet den Main-Kern und kein Spieldeployment.
Ein separat freigegebener aktiver App-Releaseworkflow kann nach erfolgreicher
Main-CI geänderte Programmpayloads veröffentlichen; Produkt- und Betriebszuordnung
stehen im [Projektprofil](../PROJECT_PROFILE.md) und [Updatevertrag](../tools/PRODUCTION_UPDATES.md).
Historische #517-Einführungsgates sind keine neuen Aufträge.

