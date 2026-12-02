# PW-ISOLATION: Produktionsassets und Appverteilung entkoppeln

Dokument-ID: `production-isolation`
Status: A integriert. B bindet die externe Rolle. Der produktive Cutover ist gesperrt.
Entscheidung: 30.11.2026 · [#931](https://github.com/venomenon328/picross/issues/931)
Zuständigkeit: Repositoryrollen, Transportbindung, Schreibbereiche und Umstieg.

## 1. Geltung und Lieferstand

Die Spezifikation trennt Produktionsoriginale, Appveröffentlichungen und
Produktintegration. Der aktuelle Betriebsweg bleibt bis zum jeweils
nachgewiesenen Paketabschluss in [PW-B](PW_B_CONTRACT.md),
[PW-LOCAL](PRODUCTION_GIT_WORKSPACE.md), [PW-REMOTE](PW_REMOTE.md) und
[App-Updates](PRODUCTION_UPDATES.md) beschrieben. Ein Dokumentmerge schaltet
keine Repositoryrolle um und aktiviert keine Veröffentlichung.

Der abgeschlossene [PW-CONCURRENT-Fix](https://github.com/venomenon328/picross/issues/923#issuecomment-7272152885)
liefert begrenztes Warten und Wiederaufnahme unter den bisherigen Sperren.
Er ist keine Lieferung der hier beschriebenen Entkopplung. Paketstand,
Akzeptanz, Prüfplan und nächste Umsetzung stehen ausschließlich in #931.
Die folgenden Regeln sind das freigegebene Ziel; ihre tatsächliche Umsetzung
muss im jeweiligen Paket belegt werden.

## 2. Problem und Ziel

Eigene Branches isolieren Gitstände. Sie isolieren weder eine gemeinsam
verwendete lokale Gitbasis noch den repositoryweiten GitHub-Releasekatalog.
Heute liegen Appreleases und Produktionsprereleases im selben Repository.
Die Appclients lesen bis zu vier Seiten des gesamten Katalogs und filtern
erst danach ihr Produkt. Arbeits- und Apppublisher schützen diese begrenzte
Sicht mit derselben Kataloglease und Kapazitätsprüfung. Der lesende Updater
selbst nimmt keine Schreibsperre.

Im Ziel dürfen unterschiedliche Rätsel ihre Originale und Arbeitsrecords
unabhängig fortschreiben. Längere Berechnung, Bildabrufe, Upload und
Rückdownload eines Rätsels benötigen keine exklusive Sperre gegen andere
Rätsel oder Appveröffentlichungen. Derselbe Job bleibt gegen konkurrierende
Fortschreibung geschützt. Gemeinsame Gitverwaltung und tatsächliche
Produktintegration behalten ihre notwendigen kurzen Schutzbereiche.

Eine Repositorytrennung allein erfüllt das Ziel nicht. Alle Leser, Writer,
Entfernungswege und Recoverypfade müssen ihre tatsächliche Zuständigkeit
verwenden. Account-/Dienstkontingente und Fehlerbehandlung bleiben auch bei
getrennten Repositories relevant. Eine Beschleunigung wird erst nach einer
passenden Messung behauptet.

## 3. Repositoryrollen

| Rolle | Ziel und Inhalt | Bleibt ausgeschlossen |
| --- | --- | --- |
| Produkt- und Arbeitsrepository | `venomenon328/picross`: Spiel, registrierter Inhalt, Produktionsrecords, Arbeits- und Integrationsrefs; zunächst auch PW-/PE-Programmquellen und gemeinsame Module | Produktionsoriginale als neue Gitblobs oder ein zweiter Inhaltswriter |
| Produktionsassets | Eigenes öffentlich lesbares Repository für die gebundenen Releaseassets je Produktion; Git enthält nur notwendige kleine Vertrauens-/Ankerquellen | Appreleases, Spiegelung der Spielhistorie, Kandidatenbilder in Git |
| PW-Distribution | Eigenes Repository für geprüfte PW-Installer und deren signierte Releaseautorität | Frei wählbare Programmquellen oder Übernahme von Code aus Produktionsbranches |
| PE-Distribution | Eigenes Repository für geprüfte PE-Installer und deren eigene signierte Releaseautorität | Git-/Releasewriter im Bestandseditor |
| PG-Distribution | Zunächst weiterhin `venomenon328/picross` | Unbeauftragter Kanalwechsel oder eine vorsorgliche Spielmigration |

`picross-production-assets`, `picross-pw` und `picross-pe` sind
Arbeitstitel, keine bereits provisionierten oder numerisch gebundenen Ziele.
Vor dem jeweiligen Betriebspaket müssen tatsächlicher Name, numerische
Repository-ID, Sichtbarkeit, eigener Anker und benötigte Rechte geprüft und
in vertrauenswürdigen Programm-/Betriebsquellen festgelegt werden.
Produktionsrecords, Browseroptionen und freie URLs erteilen keine Zielbefugnis.

Separate PW-/PE-Quellrepositories bleiben eine offene Architekturentscheidung.
Die Distribution kann vorher getrennt werden. Eine spätere Quelltrennung
benötigt ein ausdrückliches Modell für gemeinsam verwendete Reader, Solver,
Bewertungsmethoden, Ressourcen, Installer und Updater mit fest gebundenen
Versionen/Commits. Kopierte konkurrierende Implementierungen sind kein
freigegebenes Ergebnis. Ein zusätzliches gemeinsames Core-Repository ist
ebenfalls noch nicht beschlossen.

## 4. Produktionsoriginale und Datenautorität

### 4.1 Explizite Herkunft

Produktquellen und Assetziel sind verschiedene Identitäten. Der Record bleibt
im Arbeitsrepository; jede externe Originalreferenz bindet weiterhin
Dateipfad, tatsächliche Bytezahl, SHA-256, Job, Release-ID und Asset-ID.
Die Releasebindung muss zusätzlich die geprüfte Repositoryidentität tragen,
auch wenn der Job noch kein Bildangebot besitzt. Kein Ableiten des Zielrepos
aus dem ersten vorhandenen Asset, aus einem Dateinamen oder einer URL.

Die bisherige geschlossene v2-/v3-Form wird nicht still um weitere Felder
erweitert. Eine neue versionierte Recordform mit geschlossener Draft- und Releasebindung bezeichnet
die externe Rolle ausdrücklich. Der Writer erzeugt sie aus seiner
vertrauenswürdigen Zielbindung; der Reader gleicht sie dagegen ab.
Unbekannte Formen, gemischte Releaseherkunft innerhalb eines Arbeitsstands,
falsche numerische Repository-ID oder fremde Job-/Release-/Assetzuordnung
werden vor einer Mutation beziehungsweise Verwendung abgewiesen.

`source_commit` bezeichnet weiterhin die geprüfte Spiel-/Regelbasis.
Der Taganker im Assetrepository ist dessen eigener geprüfter Commit.
Ein Spielcommit darf dort nicht allein deshalb als vorhandenes Tagziel
behauptet werden, weil seine SHA bekannt ist. Die Trennung verändert weder
Originalbytes und fachliche Identität noch bestehende Auswahl- und
Freigabesemantik.

### 4.2 Vollständiger Transportweg

Dieselbe Herkunftsbindung gilt für Preflight, Anlegen, Upload, Rückdownload,
Recordfortschreibung, Wiederaufnahme, Originalzustellung, eigene
Assetbereinigung und vollständiges Retirement. Dazu gehören auch lokale
Importe, Remote-Schritte, die lesende PW-Ansicht sowie der bestätigte
Entfernungsauftrag. Eine nur im Bildreader vorhandene Allowlist genügt nicht.

Git- und REST-Fähigkeiten werden getrennt für die tatsächlich benötigte Rolle
geprüft. Ein eingebautes Token des Spielrepositories ist kein nachgewiesenes
Schreibrecht auf einem zweiten Repository. Der laufende Prozess verwendet
nur explizit gebundene Zugänge; keine Credentials in Record, Prompt, Browser,
Log, Jobanhang oder App-Payload. Öffentliche Lesbarkeit bleibt nachzuweisen.

Vor Recordfortschreibung müssen alle neuen eigenen Assets vollständig
hochgeladen und anhand der tatsächlichen Originalbytes zurückgeprüft sein.
Danach folgt die erwartungsgebundene Fortschreibung des Arbeitsrecords.
Erst der bestätigte neue Stand erlaubt den eng begrenzten Abbau ersetzter
eigener Assets. Ein unbekannter Mutationsausgang wird anhand der exakten
Repository-, Job-, Release-, Asset- und Vorgängerbindung aufgeklärt; kein
blindes Wiederholen und kein Ausweichen auf ein anderes Repository.

Private Journale und Besitzbelege binden beide Rollen. Vorhandene Belege
ohne externe Herkunft gelten ausschließlich im bisherigen Ziel. Eine
Formatkonversion oder ein Wiederanlauf erteilt keine neue Betriebsbefugnis.
Die bisherigen Regeln für echte fehlende Quellen, unklaren Zugriff,
unvollständige Veröffentlichung und erhaltene technische Reste bleiben.

Cache- und Vergleichsschlüssel enthalten die tatsächliche Repositoryidentität
zusätzlich zu Job, Release- und Asset-ID. Gleiche numerische IDs oder Tagnamen
in zwei Repositories dürfen keine Cachetreffer untereinander erzeugen.
API- und Assetredirects behalten die bestehenden Host-/Pfadgrenzen; ein Token
wird nicht auf einen Assetredirect oder einen ungebundenen Ursprung übertragen.

### 4.3 Integration bleibt zusammen

Arbeitsref `content/pw/<id>` und Produktref `content/integrate-<id>`
bleiben im selben Spielrepository. Der gekoppelte Schritt-5-Push behält
seine atomare Aktualisierung beider erwartungsgebundenen Refs.
Externe Assets schaffen keine atomare Transaktion über zwei Repositories;
das vorhandene Verfahren aus vollständiger Vorprüfung, Veröffentlichung,
Recordbindung und kontrollierter Recovery muss diesen Zwischenzustand tragen.

Eine Verlagerung der Arbeitsrecords oder Integrationsrefs in ein weiteres
Repository ist nicht Teil dieser Spezifikation. Spielstände, registrierte
Rätsel, Quellenrechte und bestehende Produktidentitäten bleiben erhalten.

### 4.4 Geschlossene Formen für Paket A

Paket A führt ausschließlich folgende neuen Generationen ein. Die zusätzlichen
Angaben sind Bindungen gegen den vertrauenswürdigen Zielresolver, keine
frei wählbare Repositorykonfiguration.

| Form | Exakter Unterschied zur entsprechenden v3-Form |
| --- | --- |
| `picross-authoring-current-v4` | Dieselben fachlichen Felder und optionalen Qualifikationsdaten wie current-v3; `work_release` enthält exakt `repository,repository_id,id,anchor` |
| `picross-authoring-draft-v4` | Dieselben fachlichen Felder wie draft-v3, zusätzlich `asset_origin` mit exakt `repository,repository_id,anchor`; kein veröffentlichtes `work_release` |
| `picross-production-presentation-v4` | Dieselbe fachliche Ansichtsform wie presentation-v3, an den geprüften current-v4-Record und dessen vollständige Originalherkunft gebunden |

`repository` ist der kanonische freigegebene Name in `owner/name`-Form.
`repository_id` und `id` sind positive ganze Zahlen, keine Booleans.
`anchor` ist eine volle kleine 40-stellige Commit-SHA im zugehörigen
Assetrepository. Der Tag ist ausschließlich `work-prod-<puzzle_id>`.
Assetreferenzen behalten ihre geschlossene Form aus PW-B mit
`asset={repository,job,release_id,asset_id}`. Ihre Herkunft und Release-ID
müssen zur übergeordneten Releasebindung passen; numerisch gleiche IDs in
einem anderen Repository sind nicht dieselbe Quelle.

Der bestehende Builderrequest `picross-authoring-current-request-v1` behält
seine äußeren Felder und nimmt die ausdrücklich unterstützte neue Recordform
auf. Beim vertrauenswürdigen Aufbau eines neuen v4-Drafts liefert der
Zielresolver die drei Werte von `asset_origin`. Vor dem Publish einer neuen
Generation existiert noch keine behauptete Release-ID.
Die aktuelle v3-Fachsemantik einschließlich findings, instructions,
Hintergrundprofilen, Qualifikation und finaler Auswahlbindung gilt vollständig
weiter; ein neuer Formatname darf nicht in einen älteren Prüfzweig fallen.

Der normalisierte Draft eines veröffentlichten v4-Stands erhält
`asset_origin` exakt aus dessen `work_release`. Die bisherige kontrollierte
Entfernung veröffentlichter Transport-IDs bei lokaler Hydrierung darf diese
Herkunft nicht verlieren. Resume und erneute Publikation bestätigen sie gegen
den erwarteten Vorgänger und frische Repository-/Release-/Tagdaten.
Innerhalb derselben Jobgeneration sind Ursprung und Anker unveränderlich.

Aktuelle v2-/v3-Records und ihre lokalen Formen bleiben ausschließlich an den
bisherigen Ursprung gebunden und unverändert unterstützt. Weder Resume noch
Publish konvertieren sie implizit nach v4 oder umgekehrt. Die erstmalige
externe v4-Generation ist eine Neuanlage nach dem späteren Betriebspaket.
A prüft sie nur im isolierten synthetischen Adapter; produktive Neuanlagen
verwenden weiterhin den bisherigen Default.

Private Journal-/Besitzformen werden bei zusätzlichen Bindungsfeldern ebenfalls
explizit versioniert. Ältere Belege dürfen ausschließlich ihren bisherigen
Legacyvorgang fortführen. Der synthetische Zweirepository-Adapter gelangt nicht
in Frozen-Images, normale CLI-/Appoptionen oder Umgebungsvariablen.

## 5. Schreibbereiche nach dem Assetumstieg

Die globale Kataloglease wird erst für die externen Produktionen entfernt,
wenn deren vollständiger Schreib- und Rückbauweg ohne Appkatalogscan arbeitet.
Für noch im bisherigen Repository laufende Jobs bleibt der notwendige Schutz
installierter Appclients erhalten. Keine teilweise Umstellung, bei der ein
alter Writer weiterhin dieselben Ressourcen unkoordiniert verändern kann.

| Bereich | Erforderliche Schutzwirkung |
| --- | --- |
| Eine Produktion | Exklusiver Writer für dieselbe Job-/Zielidentität, auch bei mehreren Worktrees, lokalen Importen, Remote-Aufrufen und Wiederaufnahme |
| Unterschiedliche Produktionen | Unabhängige Berechnung, Hydrierung und Originaltransaktionen; keine globale Lease für deren lange Arbeit |
| Gemeinsame lokale Gitverwaltung | Kurzer Schutz nur für tatsächlich gemeinsame Verwaltungsänderungen; keine darüber hinaus gehaltene Sperre während Bildtransfer oder Berechnung |
| Produktintegration | Frische Produktbasis, eigene gebundene Integration und koordinierte Mainänderung nach bestehendem Integrationsvertrag |
| Appveröffentlichung | Eigene Produkt-/Versionsautorität und Serialisierung innerhalb des betreffenden Distributionskanals |

Eine rein worktreebezogene Sperrdatei genügt nicht: Import und Produktion
können mehrere Worktrees desselben Jobs haben. In nicht verwalteten
Vollcheckouts kann der Authoringindex mehrere Jobs enthalten. Bestehende
Legacy-/Mehrjobwriter, Finalisierung und Retirement dürfen nicht durch eine
isolierte Umbenennung ihrer bisherigen Sperre unkoordiniert werden.
Der konkrete Paketentwurf muss alle beteiligten Writer inventarisieren
und diese Gegenfälle mit echten getrennten Prozessen prüfen.

Besitzprüfung, erwartete Vorgänger, monotone begrenzte Wartezeit,
Timeout vor Mutation und private Recovery bleiben erhalten.
Keine Übernahme einer fremden Sperre allein wegen ihres Alters.
Ein Prozessabbruch oder verlorene Antwort ist kein Freigabenachweis.

## 6. PW-/PE-Verteilung und Updateautorität

Die Programmquellen und Builds bleiben zunächst in `picross`.
Ein späteres Distributionspaket trennt vertrauenswürdiges Quellenrepository
samt Commit vom Releaseziel samt dessen eigener Repository-/Tagidentität.
Dafür werden geschlossene, versionierte Manifest-, Provenienz- und
Verifikationsformen konsistent angepasst. Ein Austausch der Download-URL
allein ist keine vollständige Umstellung.

Signaturwurzel, Produktadapter, Upgradeidentität, monotone Versionierung,
Fingerprints, binärer Rückdownload vor Sichtbarkeit und Schutz gegen fremde
oder unvollständige Veröffentlichungen bleiben verbindlich.
Ein Repositorieswechsel ist weder Schlüsselrotation noch Versionsreset.
Gemeinsame Module bleiben in jedem tatsächlich betroffenen App-Image
vollständig inventarisiert und geprüft.

Für PW und PE ist keine automatische Brückenversion für alte Installationen
gefordert. Ein einmaliger manueller Bezug des neuen geprüften Installers
ist zulässig. Der Umstieg erhält jeweils vorhandene Einstellungen,
Arbeitsstände, externe Checkouts und die feste MSI-Upgradeidentität.
Die normale Selbstupdatefunktion des neuen Kanals bleibt erhalten.
Altveröffentlichungen werden nicht still nachsigniert, umetikettiert
oder als Teil dieses Auftrags gelöscht.

PG behält zunächst sein bisheriges Ziel. Eine Brücke ist durch den Umzug
anderer Produkte nicht erforderlich. Sollte später die PG-Discovery oder
dessen eigener Ursprung geändert werden, sind weiter nutzbare Altclients
und eine mögliche Übergangsversion vorab im eigenen Paket zu entscheiden.

Getrennte Kataloge verringern die gemeinsame Last; ein unverändert über vier
Seiten suchender Appclient hat dennoch keine unbegrenzte Releasehistorie.
Bestehende Schutzgrenzen werden nicht ersatzlos aufgehoben. Ein kleiner
direkter Updateindex je Produkt bleibt eine mögliche gesonderte Verbesserung;
diese Spezifikation legt dafür noch kein Wireformat und keinen PG-Umstieg fest.

## 7. Paketfolge und Betrieb

| Paket | Eigenständiges Ergebnis | Abhängigkeit |
| --- | --- | --- |
| PW-ISOLATION-A | Vollständige technische Trennung von Arbeitsrepository und Assetherkunft einschließlich Reader, Writer, Recovery und synthetischem Zweirepo-Durchstich; bestehendes Ziel bleibt produktiver Standard | Aktueller Mainstand; keine neuen Repos oder Secrets erforderlich |
| PW-ISOLATION-B | Reales Assetziel prüfen, provisionierte Bindungen und Zugänge ausliefern, kontrollierter Umstieg neuer Produktionen | A, gesonderter konkreter Betriebsauftrag und erreichbare Originale |
| PW-ISOLATION-C | Remote- und lokale Schreibbereiche passend begrenzen; tatsächliche Parallelität unterschiedlicher Jobs und gegenseitiger Ausschluss desselben Jobs nachweisen | B; Legacy-/Mischbetrieb und sämtliche Writer berücksichtigt |
| PW-ISOLATION-D | PW-/PE-Distribution mit eigenen Versionsautoritäten und manuellem Erstumstieg; Programmquellen zunächst gemeinsam | Eigenständig konkretisiertes Paket samt realen Ziel-/Betriebsbindungen |

A ist mit [PR #933](https://github.com/venomenon328/picross/pull/933) integriert.
Der [B-Paketplan](https://github.com/venomenon328/picross/issues/931#issuecomment-7348603416)
und die [bestätigten Betriebsbindungen](https://github.com/venomenon328/picross/issues/931#issuecomment-7350722497)
gelten für die Einführung. C und D haben eigene Paketentscheidungen.

### B ausrollen und Neuanlagen anhalten

Das Arbeitsrepository hat die ID `1381196633`. Die externe Rolle bindet
`venomenon328/picross-production-assets`, ID `1480862642`, Initialcommit
`dfc702e374ee07961dea8a3a8fb0fa1571154736`. Der eigenständige Offline-Reader
trägt denselben Pin. Die installierte Ansicht verwendet den gewählten Windows-Zugang für
gebundene API-Metadaten. Öffentliche externe Originalbytes liest sie anonym. Ein Actions-Worker ermittelt die Rolle aus dem gebundenen Record.
Bei v4 erhält er für dieses eine Repository ein kurzlebiges Token der App
`6027190`, Installation `188293804`. Lesende Jobs erhalten Contents read,
Writer und bestätigte Entfernung Contents write. Der Hauptrechner verwendet
für beide Rollen die ausdrücklich gewählte lokale Anmeldung. Zugriff auf das
Repository und seine Gitrefs wird vor dem Schreiben geprüft. Ein lesender
Preflight meldet Schreiboperationen bis zur tatsächlichen Ausführung als ungeprüft.

1. Vor dem Cutover führen die Worker den geprüften Mainstand aus. Der
   Betreiber prüft bei PW und PE die installierte Version, den Buildcommit und
   den Payloadfingerprint gegen die bereitgestellten Releases. CLI, installierter
   Import, FINAL und die beiden Actions-Workflows müssen diesen Rollenvertrag
   enthalten. T01 dokumentiert die Diagnoserevisionen im PR. Die tatsächlich
   ausgerollten Versionsnummern und Fingerprints gehören in A03. Der Laptop
   ist vorerst außerhalb des Rollouts.
2. Laut Betreiber sind beim geplanten Clean Cut keine Produktionen offen.
   T02 verwendet separat genehmigte eigene Prüfobjekte für Upload und anonymen
   Rückdownload, Fortschreibung, Wiederaufnahme und vollständigen Rückbau.
   Nach diesem Nachweis bestätigt der Betreiber A03 und beauftragt den ersten
   produktiven Job. Die versionierte Freigabe `EXTERNAL_NEW_JOBS` in
   `tools/work_refs.py` gilt ausschließlich für Erstanlage und Erstpublikation.
3. Zum Anhalten neuer externer Jobs den Eingang pausieren und die Freigabe
   auf `False` setzen. Vor Auslieferung des geänderten Stands offene
   Erstpublikationen mit ihrem jeweiligen Writer und seinem privaten Journal
   klären. Die bereits veröffentlichten v4-Generationen behalten Readerpin,
   Assetzugang und Fortschreibung. Ein lokaler Import/FINAL bleibt bei seinem
   Besitzer und Zustand. Ein Remote-Checkpoint wird am gebundenen Request
   und Lauf fortgesetzt. Bei der Entfernung liest der Besitzer Release,
   Arbeitstag und Arbeitsref vor der Bestätigung erneut nach.

Standard für den späteren Umstieg: Bereits veröffentlichte Jobs werden anhand
ihrer bestehenden Herkunft am bisherigen Ort abgeschlossen. Neue Jobs wechseln
erst nach bestätigter Betriebsfreigabe. Eine Migration laufender Jobs oder
historischer Originale ist kein beiläufiger Cleanupauftrag; sie benötigt einen
eigenen gebundenen Plan und einen überprüften Rückweg. Vor Umschaltung muss
für alle tatsächlich verwendeten Writer/Reader die nötige Version bereitstehen.
Ein Rückweg nach externer Veröffentlichung muss die externen Jobs lesbar halten;
bloß das alte Programm erneut zu starten ist kein nachgewiesener Rollback.

Repositoryanlage, Berechtigungen, Secrets, Releaseflags, produktive Testdaten,
Appreleases und bestehende Assets werden im Spezifikationsauftrag nicht verändert.
Die frühere [lokale Werkzeugumstellung](https://github.com/venomenon328/picross/issues/895#issuecomment-7194279074)
ist bestätigt. [PW-FINAL](https://github.com/venomenon328/picross/issues/907)
bleibt ein angrenzender Verbraucher des gemeinsamen Writers, keine Voraussetzung
dieser Entkopplung.

### T02 mit dem reservierten Prüfjob durchführen

Der [PROBE-Auftrag](https://github.com/venomenon328/picross/issues/931#issuecomment-7356018813)
liefert den technischen Einstieg. Der Windows-Nachweis T01 im Draft-PR verwendet
zwei synthetische Ursprünge. Der folgende Ablauf benötigt einen eigenen Betriebsauftrag
für Anlage, Änderung, Unterbrechung und Entfernung der benannten Objekte.

1. Der Betreiber hält am Hauptrechner für installiertes PW **und** PE Version,
   Buildcommit und Payloadfingerprint fest und vergleicht sie mit den bereitgestellten
   Releases. CLI und Actions-Worker müssen den geprüften, kompatiblen Mainstand
   verwenden. Im getrennten PW-Zustand und in eigenen Arbeits-/Eingangsordnern
   arbeiten. Der lokale Zugang ist ausdrücklich `env` für beide Rollen. Actions
   verwendet die bestehende kurzlebige Asset-App-Berechtigung. Der Laptop bleibt
   außerhalb der Probe.
2. Im sauberen Werkzeugcheckout den frischen Maincommit in `$main` und einen
   neuen eigenen Arbeitsordner in `$area` binden. Unter PowerShell den verwalteten
   Jobbaum vorbereiten und den rein lesenden Plan ausgeben:

   ```powershell
   $job = 'pz-isolation-b-t02'
   $paths = python -m tools.production_git_workspace $job --root $area --tools $main --main $main --expected new --auth env | ConvertFrom-Json
   $plan = python -m tools.isolation_b_probe plan --job-tree $paths.job | ConvertFrom-Json
   $plan | ConvertTo-Json -Depth 8
   ```

   Prüfen und im Betriebsauftrag bestätigen: Arbeitsrepo `venomenon328/picross`
   (1381196633), Assetrepo `venomenon328/picross-production-assets` (1480862642),
   Anker `dfc702e374ee07961dea8a3a8fb0fa1571154736`, Main-/Tool-SHA,
   Arbeitsbaum, Prüfdraft, Objektgrenzen und Planhash. Der reguläre
   v4-Draft enthält ein synthetisches 8×8-PNG und `test_only=False`.
   Vor Erstpublikation und unter der Kataloglease prüft der Publisher auch kollidierende
   Ref-Vorfahren und -Nachfahren am jeweiligen Ursprung. Ein früherer geschlossener
   Produkt-PR belegt den FINAL-Slot auch bei freiem Produktref und stoppt die Erstprobe.
3. Nur mit diesem bestätigten Hash ausführen. Nach einem unklaren Ausgang
   denselben Werkzeugstand, Arbeitsbaum und privaten Vorgang beibehalten:

   ```powershell
   python -m tools.isolation_b_probe execute --job-tree $paths.job --confirm $plan.confirm
   # Nur bei unterbrochener eigener Erstpublikation
   python -m tools.isolation_b_probe recover --job-tree $paths.job
   ```

   Das private Journal im Git-Verwaltungsordner bindet Plan und Vorgangskennung.
   Bei Antwortverlust vergleicht der Publisher eigenen Releasenamen, Taganker,
   bestätigte Release-ID, Originalbytes und erwarteten Arbeitsref. Bei fremder
   Generation stoppen und die Journale sichern. Weder neu planen noch ein
   vorhandenes Objekt übernehmen. Den resultierenden v4-Record am zurückgelesenen
   Arbeitscommit öffnen. Release-ID, Asset-ID, Länge und SHA-256 des anonymen
   Originaldownloads unabhängig gegen den Record prüfen.
4. Über installiertes PW den veröffentlichten Job fortsetzen und einen gebundenen
   synthetischen Dateieingang mit dem regulären Import ausführen. Die vorgesehenen
   Actions-Lese-, Schreib- und Continuationwege auf die konkreten Vorgänger-SHAs
   binden. Für die Unterbrechungsprobe nach bestätigtem Upload und vor lokalem
   Abschluss am ursprünglichen Writer unterbrechen. Dessen private Aufzeichnung
   erhalten und denselben Vorgang fortsetzen. Gleiche Release-/Assetgeneration,
   Entscheidungen, Budgets, Arbeitsref und Bestand anderer Jobs vor/nach
   vergleichen. Bei FINAL erklärt der benannte Akteur die tatsächlichen Entscheidungen.
   Ausschließlich `scope=draft`, eigener Produktref `content/integrate-pz-isolation-b-t02`
   und eigener Draft-PR. Der FINAL-Writer weist `integrate` für den reservierten Job
   bei Auftragsanlage und bei Ausführung eines gespeicherten Auftrags vor der ersten Mutation ab.
5. Den eigenen Draft-PR ungemergt schließen. Den separat beauftragten Produktref
   im Spielrepo mit Lease auf die dokumentierte volle SHA entfernen und seine
   Abwesenheit nachlesen. Anschließend im PW die **P2-Entfernung** für
   `content/pw/pz-isolation-b-t02` vorprüfen und den angezeigten Branch ausdrücklich
   bestätigen. P2 bindet Arbeitsrelease und Tag `work-prod-pz-isolation-b-t02`
   am Assetursprung, Arbeitsref und Quittung im Spielrepo. Der normale
   `retire` benötigt eine echte Mainintegration. Weitere eigene Requestrefs nur
   über ihren bestehenden bestätigten Lebenszyklus behandeln. Bei abweichender
   SHA oder unbekanntem Rest anhalten und Objekt/Beobachtung dokumentieren.
6. In #931 ursprünglichen Plan, Akteur, installierte App-/Toolstände, IDs/SHAs,
   Originalhashes, Wiederaufnahme und Rückbau mit bestätigter Abwesenheit und
   erhaltenem Fremdbestand berichten. Private Journale und Credentials verbleiben
   beim Betreiber. Der befristete technische Windows-Treiber endet mit PROBE-R01.
   Nach bestätigtem ISO-B-T02 den Probe-Einstieg in einer eigenen beauftragten
   und geprüften Änderung schließen und die kleinen Regressionen bewerten.
   Offene Vorgänge vorher aufklären. A03, der allgemeine Cutover und der erste
   produktive Neujob benötigen die dafür vorgesehenen Folgeentscheidungen.

## 8. Nachweise

Jedes Umsetzungspaket legt nach [CI v2](../ci/CI_WORKFLOW_V2.md) seine Auswahl,
bewusst ausgelassene Abdeckung, erforderliche Windowsbelege und Lebenszyklen fest.
Produkt-/Originaldaten werden nicht zum wachsenden Testbestand.
Synthetische Transportfälle bestätigen keine produktiven Crossrepo-Rechte.
Quellenprüfung und ein erfolgreicher Dokumentkern bestätigen kein Spiel-,
Update- oder Parallelitätsverhalten.

Für die spätere Sperrenumstellung muss die Beobachtung zeigen, dass Job B
vor Ende der langen eigenen Transaktion von Job A vorankommt. Getrennte
Zeitstempel ohne nachgewiesene überlappende Operation genügen nicht.
Derselbe Versuch muss eine konkurrierende Fortschreibung desselben Jobs
verhindern und unveränderte fremde Refs/Assets nachweisen.
