# PW-ISOLATION: Produktionsassets und Appverteilung entkoppeln

Dokument-ID: `production-isolation`
Status: A und die externe Rollenbindung B sind integriert. Der Cutover-Kandidat setzt den technischen v4-Default. Der Betriebsabschluss steht aus.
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
Publish konvertieren sie implizit nach v4 oder umgekehrt. Der Cutover-Kandidat
wählt für reguläre Neuanlagen die gebundene externe v4-Rolle. Der isolierte
Fixture-Repositoryweg bleibt Legacy und test-only. Der spätere Rollout ist
von der technischen Voreinstellung getrennt.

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

1. Vor einem gesondert beauftragten Merge oder Rollout alle Neueingänge pausieren,
   einschließlich automatischer Inbox, lokaler CLI, laufender Produktionsaufträge
   und Remote-Einstiege. Begonnene Erstpublikationen mit ihrem ursprünglichen
   Writer und den privaten Journalen zu einem geklärten Stand bringen. Arbeits-
   und Produktrefs, Requests, Assetreleases und Tags sowie offene lokale Vorgänge
   und fremden Bestand erneut prüfen. Bereits veröffentlichte Jobs anhand ihrer
   Recordbindung fortführen.
2. Nach dem beauftragten Merge die erfolgreiche Main-CI und das regulär bereitgestellte
   PW-Release zurücklesen. Installierte Version, Buildcommit, Payloadfingerprint
   und CLI-/Actions-Worker-Bindungen am Hauptrechner prüfen. Alte Writer während
   des Wechsels von neuen Jobs fernhalten. Laptop und PE bleiben außerhalb der
   neuen Produktionswege. Der Betreiber bestätigt den kompatiblen Stand und den
   verfügbaren Rückweg vor der betrieblichen Freigabe.
3. **ISO-B-CUTOVER-OP01** folgt nach Rollout und einem ausdrücklichen Auftrag
   für die erste reguläre Produktion mit frischer ID. Bevorzugt den installierten
   PW-Dateiimport für die gewöhnliche Reveal-Erstlieferung verwenden. v4-Record
   und Arbeitsref im Spielrepository sowie Tag, Release und Asset-IDs am
   Assetrepository nachlesen. Länge und SHA-256 der öffentlichen Originalbytes
   unabhängig prüfen und den tatsächlich ausgeführten Umfang in #931 berichten.
   Erst nach OP01 B betrieblich abschließen. Den praktischen Actions-Continuation-
   Nachweis bei der nächsten dafür geeigneten regulären externen Produktion führen.
   Die persönliche PE-Betriebsabnahme bleibt offen.

**Rückweg.** Neueingänge pausieren und offene Erstpublikationen mit dem
ursprünglichen Writer und seinem privaten Journal aufklären. Bei Bedarf
die versionierte Erstanlagepolitik `EXTERNAL_NEW_JOBS` in
[`tools/work_refs.py`](../../tools/work_refs.py) in einem gesondert beauftragten
und geprüften Folgecommit auf `False` setzen. Kompatible Reader und Writer
erneut ausrollen, bevor die Eingänge wieder öffnen. Bereits veröffentlichte v4-
Jobs behalten Assetpin, Rechte und Reader-, Fortsetzungs-, Recovery-, Zustell-
und Entfernungswege. v2/v3 bleiben an ihrem bisherigen Ursprung. Unklare
Operationen anhalten und aufklären. Der Rückweg verwendet denselben
kompatiblen Programmstand mit geänderter Erstanlagepolitik.

### Abgeschlossene ISO-B-T02-Betriebsprobe

Der einmalige Probe-Einstieg ist stillgelegt. Die ID `pz-isolation-b-t02`
bleibt für Neuanlage, Erstpublikation und FINAL reserviert. [Der reale T02-Bericht](https://github.com/venomenon328/picross/issues/931#issuecomment-7361788818)
und [der geschlossene Draft #979](https://github.com/venomenon328/picross/pull/979)
dokumentieren den tatsächlichen Umfang. [ISO-B-A03](https://github.com/venomenon328/picross/issues/931#issuecomment-7362078911)
ist mit zurückgestellter praktischer Actions-Continuation und ausgesetzter
PE-Betriebsprobe erteilt. Der technische Kandidat, der kompatible Rollout
und OP01 haben getrennte Nachweise.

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
