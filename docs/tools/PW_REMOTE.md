# Remote-Ausführung für Rasterangebote und Erstintegration

Für externe v4-Jobs lesen Routing, Worker, Zustellung, Checkpoint,
Continuation und bestätigte Entfernung die Herkunft aus dem gebundenen
Record. Das Arbeitscredential bleibt beim Spielrepository. Der Worker erhält
das separate Asset-App-Token ausschließlich im privaten Prozesskontext.
Rollout, Sperre für Neuanlagen und Zuständigkeit bei Unterbrechung stehen
im [B-Betriebsplan](PRODUCTION_ISOLATION.md#b-ausrollen-und-neuanlagen-anhalten).

PW-REMOTE-A verwendet den [portablen Arbeitsplatz](PRODUCTION_GIT_WORKSPACE.md),
den [Publisher](PW_B_CONTRACT.md) und genau einen auf Main gebundenen
[Actions-Worker](../../.github/workflows/pw-remote.yml). Der Produktionsakteur
übersetzt den kurzen Auftrag und die tatsächlichen Wahlen in den geschlossenen
Aufruf. Das Ergebnis nennt den gesicherten Arbeitsstand und den nächsten Schritt.

Der Worker hält den qualifizierten Eingang und die Katalogprofile für Plan und Registrierung in einem Aufruf. Bei getrennter lokaler Ausführung bindet der Adapter dieselbe Auswahl über den [Jobworktree](PRODUCTION_GIT_WORKSPACE.md#einstieg-und-wiederaufnahme).

Das freigegebene Ziel der Asset-/Schreibbereichstrennung steht in
[PW-ISOLATION](PRODUCTION_ISOLATION.md). Die v4-Assetrolle gilt für Release, Tag und Originalbytes. Arbeitsref, Produktref, PR und CI sind an das Spielrepository gebunden. Historische Belege verwenden unter anderem pw-remote-delivery-v3, pw-remote-continuation-v4 und pw-remote-timeout-v2. Neue Worker liefern pw-remote-delivery-v4, pw-remote-continuation-v5 beziehungsweise v6 und pw-remote-timeout-v3 mit separater Ausführungsbindung. Die bestehende Requestbindung umfasst den vollständigen Recordhash.

[PW-IMPORT](PW_IMPORT.md) beschreibt den gebundenen
Weg für neue native Originale im automatisch gebundenen Rätselordner. Nach einem
Hintergrundimport verwendet die Wiederaufnahme den veröffentlichten Record für
prepare, Originalzustellung und assessment. Die hier
beschriebenen Remoteoperationen verwenden weiterhin tatsächlich veröffentlichte
Job-/Dateibindungen. Nach bestätigtem Import können insbesondere Schritt 3 sowie
Schritt-4-Aufbereitung und Originalsichtung auf demselben Fachkern fortsetzen;
eine Uploadbestätigung allein genügt dafür nicht.

## Originale in ChatGPT sichten

Fehlen dem aufrufenden Chat die geprüften Bildbytes, stellt er selbst einen
gebundenen `inspect`-Request, bevor er weitere Binärdownloads versucht. Das
gilt auch für einen frischen Chat. Der kurze Produktionsauftrag genügt.
`input.items` enthält je benötigter Rolle genau einen Eintrag, etwa
`{"role":"motif","candidate":"motif-a"}`. Kandidaten, Profil und Referenzen
aus dem frisch gelesenen Record nehmen. Vor der Wahl für jedes Hintergrundangebot
die Rollen `background` und `prepared` mit derselben ID anfordern. Bei
`prepared:null` rendert der lesende Worker genau diese Zeichnung mit HP-W2.
Für die reguläre Vorlage zuerst mit `step4` vorbereiten und die gespeicherten Ausgabebytes direkt in der Ergebniszustellung öffnen. Für `none` und
`standard` entfällt dieser Abruf.

Für Schritt 3 das benötigte `reveal` und `motif` öffnen. Nach dem Schritt-3-
Publish den neuen Arbeitscommit und Record lesen. Für das konkrete Angebot
`definition`, `preview`, `cells-clues`, `proof` und eine vorhandene
`difficulty` anfordern. Bei einem Crop-Nachweis stehen auch `crop-before`,
`crop-preview` und `crop-protection` zur Verfügung. Die Zell-/Hinweisansicht
zeigt die vollständige Lösung und beide Hinweisachsen auf Spielpapier. Oben
stehen die 24-Pixel-Zellen, unten 14 Pixel. Von links nach rechts werden
normale, abgeschwächte und ausgekreuzte Hinweise mit der aktuellen
Spielschrift und Kontur gezeichnet. Nur diese Rolle lädt den gebundenen
Godot-Editor und die benötigten Zeichenressourcen. Zur Produktprüfung den
vollständigen gebundenen PR-Diff lesen und benötigte Lieferoriginale mit
`inspect-product`, `product`, `pr` und den Rollen `product-definition`,
`product-reveal` oder `product-background` am bestätigten Integrationscommit abrufen.

Der normale Requestref-Ablauf unten startet den Main-Worker. Sein Lesejob
braucht keine Kataloglease. Er prüft den aktuellen Record, die konkrete
Releasegeneration und die ausgewählten Originale und lädt ein Actions-Artefakt
mit einem Tag Retention hoch. Erst nach dem erneuten Download, vollständiger
Archivprüfung und erneuter Quellenprüfung quittiert ein eigener Job den Ref
mit erwarteter SHA. Die Actions-Schrittlaufzeiten und die gemeldeten
Originalzahlen, Bytezahlen und Aufbereitungszeiten sind getrennte Messungen.

Der Akteur führt diese Schritte im selben Chat aus:

1. Den erfolgreichen Push-Trigger für den vollständigen Requestref und dessen
   Commit sowie den erfolgreichen Worker auf dem aktuellen Main lesen. Die
   konkreten Run- und Attempt-IDs prüfen. Die Artefaktliste des Workerlaufs
   lesen, das Artefakt mit Namen `pw-<operation>-<Requestdigest>-<Run>-<Attempt>`
   eindeutig zuordnen. Die REST-Metadaten über die ID erneut lesen. Ist der
   Einzelendpunkt im Connector gesperrt, dieselbe ID in der frisch gelesenen
   Artefaktliste dieses Workerlaufs mitsamt `workflow_run` prüfen.
2. Das ZIP einmal per Connector in die Python-Umgebung laden. Es enthält die
   Rollenbytes, exakte Git-Recordbytes in den Contents-Originalen, den kanonischen
   Requestcommit, die erforderlichen Commits, Run-/Attempt- und Releasebindungen
   sowie beide Readerdateien. Die Gitblobs von `production_remote_delivery.py`
   und `production_remote_reader.py` unabhängig unter `tools/` am bestätigten
   Werkzeugcommit lesen. Den [gemeinsamen Bootstrap](#originale-und-reader-öffnen)
   mit Modus `originals` verwenden. `--artifact` und `--collection` stammen aus
   unabhängigen Readbacks nach Abschluss. `read-live` öffnet keine Dateien.
   Die genannten `--fresh NAME WERT` aus aktuellen Connectorantworten übernehmen,
   dann mit `--output NEUES_VERZEICHNIS` ausführen. Bei vollständigen aktuellen
   Readbacks ist auch ein einziger Readeraufruf möglich.

   `main`, `work`, `tag` und ggf. `product` sind die aktuellen Ref-SHAs,
   `record` ist der Blob am Arbeitscommit. `request` ist der Trigger-Head,
   `trigger` ist `id:run_attempt:head_sha:status:conclusion`, `repository` die
   numerische Repo-ID und `ack=absent` das bestätigte Fehlen des Requestrefs.
   Für `release` die Felder id, target_commitish, tag_name, body, draft, prerelease,
   immutable verwenden. Für jedes angeforderte `asset-ID` die Felder id, name,
   size, digest, label, state des Releaseassets lesen. Bei `inspect-product` den
   zugehörigen PR mit number, state, body sowie je head/base ref, sha und
   repo.{full_name,id} lesen. Diese drei Objektarten als kanonisches JSON
   (sortierte Schlüssel, UTF-8, kompakte Trennzeichen) übergeben.
3. PNGs dort mit dem Bilddecoder öffnen, Original und Ableitung nach ihren
   Bildnormen sichten. Die Hashes und tatsächlichen Urteile an die betrachteten
   Dateien binden. Neue Befunde mit dem PW-FIND-Verfahren behandeln. Vor der
   Folgeoperation Main, Arbeitsref, Record, Release/Assetbestand und ggf.
   Produktref/PR erneut prüfen. Der Folgeauftrag bindet diesen Stand.
4. Bei Antwortverlust zuerst die vorhandenen Runs/Attempts und das benannte
   Artefakt nachlesen. Bei abgelaufenem oder fehlerhaftem Ergebnis auf frischer
   Bindung einmal gezielt neu zustellen. Bei noch vorhandenem identischem Ref
   nur eine ausgefallene lesende Zustellung nach erneuter Quellenprüfung wiederholen. Für ein publiziertes Ergebnis den belegten Nachfolger mit einem lesenden Inspect abrufen. Kein erneuter Writerlauf oder Budgetverbrauch. Bleibt
   der Fehler bestehen, konkreten Run, Status und nächsten Akteur melden.
   Bei endgültigem Zugriffsmangel oder unverändert wiederholtem Fehler stoppen und den gesicherten Stand nennen. Keine weiteren Endpunktversuche ohne konkreten neuen Anhaltspunkt. Ein offener Publish-/Retirement-Vorgang verbleibt beim belegten Besitzer.
   Download, Sichtung, Entscheidung, Publikation, PR/CI, Merge und Rückbau
   mit ihrem tatsächlichen Stand ausweisen.

Der Main-Worker bestimmt registrierte IDs über Runtime v9, Kategorien und Recordnamen am selben Git-Commit. Zur Erstintegration nimmt der Produktbranch genau den neuen Rätselrecord, die gewählten Ressourcen und die erweiterte Runtime auf. Das bestätigte Main-Ergebnis bindet den Record vor dem Retirement.

## Aufruf und Bindungen

Der Request behält seinen kanonischen Umschlag. `origin` ist sein einziger
Parent und der ursprüngliche Wert von `main` und `tools`. `execution` ist der
tatsächliche saubere Main-Checkout des Workers. `basis` ist der für eine
Phase geprüfte Maincommit. Der Produktparent kommt aus dem zurückgelesenen
Produktcommit. Der aktuelle Mainref kann danach erneut fortschreiten.

`request-status` ordnet die öffentlichen `PW-Execution`-Belege den Jobs des
konkreten Worker-Attempts zu. Der Checker liest Commiteltern und vollständige
Gitbäume. Er prüft auch Seitenhistorien und zwischenzeitlich zurückgenommene
Änderungen. Er akzeptiert die geschlossenen redaktionellen Planungspfade und
disjunkte, gültige Fremdlieferungen mit konsistenter Runtimeprojektion. Ein
geänderter Werkzeug-, Regel-, Methoden- oder eigener Quellpfad erfordert eine
Klärung anhand des genannten Commits. Das gilt auch für Requests vor einem
Werkzeugwechsel. Bei unklarer Mutation bleiben Journal und Claim beim Besitzer.

Für eine neue Originalzustellung den Readerblob unabhängig am Worker-Head
`execution` lesen. Beim zweiten Readeraufruf den aktuellen Main als
`--fresh main SHA` und den Wert `fresh` aus der geprüften Phase
`inspect-stage` als `--fresh compatibility WERT` übergeben. Er gehört zum
selben Request, Run und Attempt. Die übrigen Ref-, Release- und Assetreadbacks
sind weiterhin erforderlich. Bei `inspect-product` außerdem `product-parent` aus dem ersten und einzigen Parent des Produktcommits angeben. Bei einer Continuation den Wert der
Publikationsphase des ursprünglichen Writers verwenden. Die PR-/CI-Fortsetzung
bindet weiterhin den aktuellen Produktparent und die aktuelle Testmergebasis.

Vor dem Schritt-5-Doppelpush protokolliert der vertrauenswürdige Worker die
beiden vorbereiteten Commit-SHAs mit Request-, Basis- und Attemptbindung als
`PW-Step5-Candidate`. Nach Antwortverlust bestätigen die tatsächlichen Refs,
Commiteltern, Record- und Releaseoriginale das publizierte Paar. Die Annotation
belegt die Vorbereitung. Der nachlesende Worker meldet seine eigene
Ausführungsbindung und bei fortgeschrittenem Main den ursprünglichen
`product_parent` separat. `recover-step5` kann das bestätigte Paar auch bei
fehlender Ergebniszeile anhand der Kandidatenannotation prüfen.
Continuation v6 trägt diesen Recoverybeleg oder die Actions-Originale eines
neueren Versuchs, der ausschließlich Folgejobs erneut ausführte. In diesem
Fall bleibt der tatsächlich ausgeführte Writer an seinen früheren Versuch
gebunden. Die Zustellung und das CI-Gate prüfen weiterhin den aktuellen Versuch.

Der Akteur liest den veröffentlichten Record an der erwarteten Arbeits-SHA.
Er prüft dessen Originalreferenzen, Wahlen, verbrauchte Budgets und den Auftrag.
Der gesamte Record einschließlich Releasegeneration, Asset-IDs, Entscheidungen,
Bytezahlen und Originalhashes ist durch `record_sha256` an die unveränderten
Git-Blob-Nutzbytes gebunden. Der Worker liest diese Bytes vor dem Bootstrap erneut.

Der Akteur übergibt UTF-8-JSON auf stdin an die [CLI](../../tools/production_remote.py).
Mit `submit --auth gh` erstellt sie einen Requestref. Der Connector kann dieselbe
Operation mit Git Data ausführen. Dazu zuerst den [validierten Envelope](#requeststatus-und-diagnose-vor-der-refpublikation)
aus den vertrauenswürdig gebundenen Werkzeugen erzeugen. Vor jedem Upload
die Daten auf Scope, Geheimnisse und Größe prüfen. Über `create_commit` genau einen Commit mit dem frisch
gelesenen Main als einzigem Parent und **identischem Baum** erzeugen. Den
Commit unabhängig lesen, vollständige Nachricht, Parent und Baum vergleichen.
Den freien Ref `work-prod-control/remote/<job>/<Digest des Objekts>` auf genau
diese SHA mit `create_branch` bedingt anlegen und zurücklesen. Eine identische
Wiederholung prüft einen vorhandenen Auftrag. Es wird keine Workflowdatei aus
einem Rätselbranch verwendet.

Der Push löst den vorhandenen Working ref publication check aus. Dessen
erfolgreiches Ereignis startet den Worker auf Main. Dieser prüft Repository,
Triggerpfad, unveränderten Baum, Parent, Nachricht, Digest und tatsächliche
Refs. Der Aufrufer liest beide Run-IDs und den Ergebnistext. Der Worker
entfernt ausschließlich den eigenen bestätigten Requestref mit erwarteter SHA.
Ein fehlgeschlagener Lauf lässt ihn für den erneuten Aufruf erreichbar.
Ein eigener autorisierter Rechner kann denselben Kern aus sauberem Main mit
`python -B -m tools.production_remote execute --auth gh --root PRIVAT` ausführen.
Die Wurzel ist ein vorhandenes privates Verzeichnis für diesen Akteur.

Ein v1-Request hat genau die Felder `format=pw-remote-v1`,
`repository=venomenon328/picross`, `operation`, `job`, `expected` (volle
Arbeitscommit-SHA), `record_sha256`, `tools`, `main` und `input` sowie die
unten angegebenen Zusatzfelder. `tools` und `main` bezeichnen den beim Start
frisch zurückgelesenen Maincommit. Jede Folgeoperation bindet ihre tatsächlichen
Eingänge erneut.

| Operation | Zusatzfelder | Inhalt von `input` und Ergebnis |
| --- | --- | --- |
| `inspect`, `inspect-product` | bei Produktprüfung `product`, `pr` | Explizite `items` aus dem aktuellen Record gemäß Originalabruf oben. Liefert die Originale mit Herkunft und Ablauf. |
| `step3` | – | `motif_sha256`, vollständiges bestehendes Bilddesign unter `design` mit einem benannten Kandidaten, dazu `profile=line\|paired` und `label`. Die gewählte Motivdatei durchläuft Bild-/Rasterhelfer, Proof und unabhängigen Verifier. Der Builder ergänzt Kandidat und Zähler, der Publisher sichert die Ergebnisse zur Sichtung. |
| `step5` | `issue` (in v2 JSON-null oder tatsächlich zugeordnete positive Issue-ID, in v1 bestehende ID) | `background` enthält die tatsächlich gewählte ID, `none`, `standard` oder JSON-null zur Wiederverwendung. `decisions` enthält nur tatsächlich erklärte, noch benötigte PW-B-Entscheidungen für background/final/integration mit Scope, Inhaltsbindung, Akteur, UTC-Zeit und Erklärung. Bereits abgenommener Record: `{"background":null,"decisions":[]}`. |
| `step4` | – | `prepare` listet die IDs aller vorgesehenen Hintergrundangebote. Der Worker sichert jede kanonische PNG-Ausgabe. Nach dem Originalabruf schreibt `assessment` die tatsächliche Sichtung je Kandidat fort. |
| `continue` (v2) | – | Bindet `expected` und `record_sha256` an die Completion. `kind=publication\|ci`, `trigger` und `worker` (beide IDs oder beide null) liefern ein neues lesendes ZIP für dieselbe Generation. |
| `status` | `product` (Commit), `pr` (Nummer) | Leeres Objekt. Aktueller Produkt-PR und tatsächlicher PR-Lauf mit Head, Basis, Testmerge, Run, Attempt und Checkzuständen. Fehlende, ausstehende oder genehmigungspflichtige Läufe verlangen einen späteren Statusabruf. |
| `retire` | `product`, `pr` | Leeres Objekt. Separater Prozess mit der nach Completion veröffentlichten Arbeits-SHA und dem aktuellen Main. Er prüft den gemergten zugeordneten PR, die Integration seines Mergecommits und die gelieferte Generation vor dem Retirement. |

Eine bereits erklärte, noch ungesicherte Motiv-/Parameterwahl kann `step3`
vor dem Design mit `input.choice` fortschreiben. Es enthält `candidate`,
`motif_sha256`, `approved` und die tatsächliche `declaration` (Akteur,
UTC-Zeit, Erklärung, ggf. `crop_protection`). Zur Sichtungsfortsetzung
nimmt `input.assessment` genau `candidate`, `definition_sha256`,
`preview_sha256`, `review`, `observations` und `ready`. Der Builder prüft die
Angebotsreife. Eine Sichtung verbraucht keinen weiteren Rasterversuch.
Der Finalizer kann die Inhaltsbindung einer tatsächlich übermittelten
Entscheidung aus den gebundenen Bytes, aktuellen Sichturteilen und akzeptierten
Befunden selbst berechnen. Mitgelieferte Bindungen müssen übereinstimmen.
`step4` mit `input.assessment.observations` nimmt aktuelle konkrete PW-FIND-Beobachtungen
an der Ableitung auf. Unveränderte kombinierte Erklärungen bleiben maßgeblich.

Für Schritt 5 laufen Finalizer, Vorbereitung/Export, lesender Plan, frische
Registrierung und Prüfung des vollständigen gestagten Produktdiffs in dieser
Reihenfolge. Der Produktcommit enthält die ausgewählte Lieferung und ihren
buildfreien Paketplan. Completion vergleicht genau diesen Commit und denselben
Eingang. Der Publisher überträgt den abgeschlossenen Arbeitsrecord und
`content/integrate-<job>` in einem atomaren Push mit zwei erwarteten Refwerten.
Der v2-Worker bestätigt die publizierte Generation. Der Akteur übernimmt
den Draft-PR und dessen PR-CI nach dem folgenden Ablauf.

### Draft-PR und Package CI über den Connector

Der Normalweg für v2 verwendet das gebundene Actions-ZIP und den Offline-Reader
im selben Chat. Vor Step 5 Repositoryname und numerische ID sowie die
Fähigkeiten für Git Data, PR, Actions-Originaldownload und Python 3.11+
prüfen. Der Download muss die ZIP-Bytes in derselben Python-Umgebung zugänglich
machen. Fehlende Fähigkeiten und den letzten gesicherten Stand konkret
melden. Reguläre Erstintegration verwendet `format=pw-remote-v2`, `operation=step5`
und `issue:null`. Eine tatsächlich zugeordnete Issue-ID kann mitgegeben werden.
Die Produkt-PR-Anlage und der genehmigte Merge liegen beim aufrufenden Akteur.

#### Originale und Reader öffnen

1. Erfolgreichen Push und Main-Worker für den ursprünglichen Step5-Request
   nachlesen. Nach bestätigtem Doppelpush liefert der lesende Job `continuation`
   das Artefakt `pw-continue-JOB-REQUEST_SHA-RUN-ATTEMPT`. Im aktuellen
   erfolgreichen Lauf muss genau dieser Name vorkommen. Artefakt-ID, Name,
   Länge, Digest, Zeitpunkte und `workflow_run` getrennt über den Einzelabruf
   oder die frisch gelesene Artefaktliste des Laufs bestätigen. Den tatsächlichen
   Run erneut nach seinem Abschluss lesen. `REQUEST_SHA` ist die ursprüngliche
   Step5-Requestcommit-SHA, auch bei neu zugestellter Fortsetzung.
2. ZIP über den GitHub-Artifact-Download des Connectors direkt als Datei in
   der Python-Umgebung öffnen. Per unabhängigem `github_fetch_file` den Gitblob
   von `tools/production_remote_reader.py` an der aktuellen Werkzeug-SHA aus dem
   geprüften Main lesen. Die zu prüfende ZIP-Mitgliedsdatei liefert der Lauf.
   Python muss vor der Ausführung genau deren Gitblob-ID prüfen.
3. Die folgende kurze Standardbibliothekssequenz im Python-Arbeitsbereich
   verwenden. `archive`, `digest` und `blob` kommen aus den getrennten Reads.
   Für Step 5 `mode=continuation` und leeres `delivery_blob` verwenden. Für Originalzustellungen gilt `mode=originals`. Die unabhängige Artefaktlänge ist `bytes`. Den CLI-Aufruf mit den übrigen Argumenten im selben Arbeitsbereich ausführen.
   Der Bootstrap entpackt keine Dateipfade und führt ausschließlich den
   Git-geprüften Reader aus.

```sh
python -I - "$archive" "$bytes" "$digest" "$common_blob" "$mode" "$delivery_blob" --tools "$execution" \
  --artifact ID NAME BYTES DIGEST CREATED EXPIRES RUN HEAD REPO_ID HEAD_REPO_ID BRANCH EXPIRED \
  --collection RUN ATTEMPT HEAD BRANCH PATH REPO_ID STATUS CONCLUSION <<'PY'
from hashlib import file_digest, sha1
from pathlib import Path
import sys, types
from zipfile import ZipFile

path, size, digest, common, mode, delivery, *options = sys.argv[1:]
if mode not in ("originals", "continuation"):
    raise SystemExit("Unknown reader mode")
pins = {"production_remote_reader": common}
if mode == "originals":
    pins["production_remote_delivery"] = delivery
archive = Path(path)
if archive.stat().st_size != int(size) or int(size) <= 0 or (mode == "continuation" and int(size) > 17 * 1024**2):
    raise SystemExit("Different ZIP length")
with archive.open("rb") as stream:
    if "sha256:" + file_digest(stream, "sha256").hexdigest() != digest:
        raise SystemExit("Different artifact digest")
    stream.seek(0)
    with ZipFile(stream) as bundle:
        code = {}
        for name, blob in pins.items():
            rows = [r for r in bundle.infolist() if r.orig_filename == name + ".py"]
            if len(rows) != 1 or not 0 < rows[0].file_size <= 131072:
                raise SystemExit("Expected one bounded reader")
            raw = bundle.read(rows[0])
            if sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest() != blob:
                raise SystemExit("Different trusted Git blob")
            code[name] = compile(raw, name + ".py", "exec")
for name, program in code.items():
    module = types.ModuleType(name)
    sys.modules[name] = module
    exec(program, module.__dict__)
args = ["--archive", path, *options]
if mode == "originals":
    module.originals_cli([*args, "--reader-blob", delivery, "--common-blob", common])
else:
    module.continuation([*args, "--reader-blob", common])
PY
```

`--artifact` entspricht der originalen Artifact-ID, `name`, `size_in_bytes`,
`digest`, `created_at`, `expires_at`, den Run-Feldern `id`, `head_sha`,
`repository_id`, `head_repository_id`, `head_branch` und `expired`. Für
`--collection` die unabhängig frisch gelesenen Run-Felder verwenden:
`id`, `run_attempt`, `head_sha`, `head_branch`, `path`, `repository.id`,
`status`, `conclusion`. `EXPIRED` ist `true` oder `false`.
Die erste Ausführung gibt `read-live` mit den benötigten Quellen und IDs aus.
Dann folgende Werte direkt über den Connector ermitteln und je einen
`--fresh NAME WERT`-Parameter ergänzen. `null`, `true` und `false` kleinschreiben,
Zahlen dezimal angeben. Gleichheit muss der Reader feststellen.

| Name | Frisch gelesener Wert |
| --- | --- |
| `repository` | Numerische ID aus dem Repositoryobjekt. |
| `main`, `work`, `head` | SHAs der Refs `main`, `content/pw/JOB` und `content/integrate-JOB`. |
| `request-commit`, `trigger`, `worker` | `head_sha` des ursprünglichen Pushs sowie je Run `id:run_attempt:status:conclusion` aus `actions/runs/ID`. |
| `tag`, `release` | Commit des Tags `work-prod-JOB` sowie `id:target_commitish:draft:prerelease:immutable:tag_name:body` aus `releases/ID`. |
| `assets` | Alle Seiten von `releases/ID/assets`. Je Asset `id:name:size:label:state`, die vollständigen Zeichenketten lexikografisch sortieren und mit Komma verbinden. Ohne Assets `empty`. |
| `workflow-file` | Blob-SHA der `.github/workflows/ci-modular.yml` am aktuellen Main. Der Sammler bindet den aktiven Workflow an das ursprüngliche Worker-Preflight. |
| `slot`, `pr` | Über `pulls?head=OWNER%3Acontent%2Fintegrate-JOB&state=all&per_page=2` den leeren Slot als `empty` oder die eindeutige PR-Nummer lesen. Für einen gebundenen PR außerdem `number:state:draft:mergeable:mergeable_state:merge_commit_sha:base.sha:head.sha:REQUESTDIGEST` direkt aus dem einzelnen PR, einschließlich seines vollständigen Besitzmarkers und der erwarteten Head-/Basis-Repositories und Refs. |
| `ci` | Nur für CI. Alle Seiten aus `actions/runs?event=pull_request&branch=content%2Fintegrate-JOB&head_sha=HEAD&per_page=100&page=N`. Nach `.github/workflows/ci-modular.yml` und gebundener Workflow-ID suchen. Den neuesten passenden `run_number` mit aktuell gelesenem Versuch als `workflow_id:id:run_attempt:status:conclusion` übergeben, ohne Treffer `missing`. |

Der strikte Attempt-Reader meldet fehlende Jobs oder vollständig fehlende
docs-Schritte eines erfolgreich abgeschlossenen, gebundenen Versuchs gesondert.
Meldet der PR ausdrücklich noch unbekannte Mergefähigkeit, wartet der lokale
Schlusscontroller auch auf die Testmerge-SHA oder das noch fehlende Original
(404 beim Lesen dieses Commits). Ein Checkout-Schritt allein bestätigt den
Testmerge nicht. Ein vorhandener abweichender Checkout, fremde Jobbindung oder doppelte Jobs
sperren die Fortsetzung. Der lokale Schlusscontroller verwendet das begrenzte
Nachprüfbudget aus [PW2-B](PRODUCTION_WORKSPACE.md#pw2-b--schlussübersicht-und-gebundener-auftrag).

Das Archiv enthält ausschließlich `manifest.json`, `originals.json` und den
Git-geprüften Reader. Der Sammler übernimmt vollständige erforderliche
REST-Originale, alle gebundenen Job- und Assetseiten, die unveränderten
Git-Recordbytes und genau zwei Originalzeilen aus dem gebundenen Workerjob.
Der Sammler fordert den zeitgebundenen Logdownload mit dem lesenden Actions-Token
an und lädt die Bytes separat ohne Token vom GitHub-Logspeicher. Derselbe
Abruf gilt für die Erstzustellung und für ältere gebundene Step-5-Läufe.
Bei einem Transportfehler meldet der Sammler Job-ID, Abrufstufe und Fehlerklasse.
Der Reader vergleicht die vollständigen Lieferpfade mit Completion. Er prüft
ZIP-Länge, SHA-256, Mitgliedsnamen, Manifest, Ausführungsrevision, Attempt und
Ablauf. Actions bewahrt das ZIP einen Tag auf. Die Manifestfrist endet mit
einer Minute Reserve zur sekundengenauen Actions-Frist. Die Nutzdaten müssen
keine Chatnachricht und keine händisch erstellte JSON-Hülle durchlaufen.

#### Draft, CI und Wiederaufnahme

Bei `pr-ready` die `draft_pr`-Daten unverändert für den Draft
`content/integrate-JOB → main` verwenden. `issue` als API-Parameter entfällt.
Danach PR-Slot, PR-Head, Basis, Besitzer und Draftstatus separat frisch
zurücklesen. Bei Antwortverlust zuerst denselben Slot zurücklesen. Ein
offener zugehöriger PR ergibt `pr-bound`, mehrere, geschlossene oder fremde
Treffer blockieren. Ein bestätigter Slot und ein gültiger aktueller Reader benötigen keinen weiteren Produkt-PR oder Statusworker. Der vollständige Produktdiff, erforderliche
Originalsichtungen und die gebundene Endabnahme bleiben Voraussetzungen.

Sobald GitHub die PR-CI ausgeführt hat, die noch benötigten Originale einmal gezielt über
`operation=continue` mit `input.kind=ci` zustellen. Die Aufrufform entspricht
dem normalen Requestcommit mit unverändertem Main-Baum und dem erwarteten
neuen Requestref. Vor dem Sammeln den zu prüfenden Draft-/Ready-Stand herstellen,
sobald dessen zugehörige Freigaben vorliegen.
Die Lesestrecke startet über den vorhandenen Push-Trigger, arbeitet ohne
Kataloglease und quittiert ausschließlich ihren eigenen Requestref nach
Rückdownload und Archivprüfung. Sie publiziert keine Arbeit/Produkte.
`expected` und `record_sha256` binden hier die **Completion**. `main` und
`tools` binden den frisch gelesenen Main. `input` enthält genau `kind`,
`trigger` und `worker`. Für `trigger` und `worker` die ursprünglichen
Step5-Run-IDs angeben, falls bekannt, sonst beide `null`. Die automatische
Suche verwendet den gemeinsamen Besitzdigest aus den publizierten Commits.
Bei mehrdeutigem Suchergebnis die unabhängig belegten IDs verwenden.
Für eine verlorene oder abgelaufene Erstzustellung `kind=publication`
verwenden. Auch ein passender publizierter E-Stand kann so fortgesetzt werden,
wenn der ursprünglich gebundene Step5-Main weiterhin passt. Wenn Main
weitergerückt ist und der Produktparent nicht mehr passt, den gebundenen
Recoveryweg prüfen und die nötige Nacharbeit melden.

`checks-passed` setzt erfolgreiche `docs`, `verify (source)` und
`ci-required`, einen übersprungenen `review-attachment`, die exakte
erfolgreiche `PR N / HEAD / BASE / TESTMERGE`-Zeile und die tatsächlichen
Testmerge-Eltern voraus. Fehlende, ausstehende, genehmigungspflichtige und
rote Läufe behalten ihren Status. Vor einem autorisierten Merge Main,
PR, Head, Basis, Testmerge, neuen Run oder Attempt, Konfliktfreiheit und
Branchschutz direkt per Connector erneut bestätigen. Schutz am
`branches/main`-Objekt und die für den Akteur erreichbaren Regeln nach [Schritt 5 §8](../production/authoring/PUZZLE_AUTHORING_STEP_5.md#8-abgenommenes-ergebnis-ins-spiel-integrieren) prüfen.
`status` bleibt Diagnose für ältere gebundene Aufträge und liefert keine
strengere CI-Freigabe. Historische v1-Aufträge behalten den direkten
Original-CLI-Eingang `python production_remote_reader.py originals.json`.
Vor einem Aufruf ohne bestätigte Completion gilt der bestehende
[Recoveryweg](#antwortverlust-und-wiederaufnahme).

Im Produkt-PR Auswahl, Endabnahme, Originale, vollständigen Diff, eigenes
Selbstreview und den tatsächlichen CI-Lauf belegen. Nach bestätigtem Main
die passende Generation mit `retire` abschließen und das Ergebnis im
Produkt-PR dokumentieren.

## Aufrufzugang und Betrieb

Für die bedingte Neuanlage benötigt der Aufrufer Contents-Schreibzugriff auf das konkrete Repository. Der Worker verwendet Contents und Pull requests zum
Schreiben, Actions und Issues zum Lesen. Git, REST und Originalreader erhalten
dieselbe ausgewählte Laufidentität. Die lesende Diagnose unterscheidet von einer
tatsächlich bestätigten Mutation. Zugangsdaten gehören ausschließlich in den
Laufkontext. Ein konfigurierter App-Zugang verwendet die Repositoryinstallation
über `PW_REMOTE_APP_ID` und `PW_REMOTE_APP_PRIVATE_KEY`. Der Worker beschränkt
das kurzlebige Installationstoken auf das aktuelle Repository und die benannten
Operationen. Die Bereitstellung gehört zum Betreiberauftrag.

Für bestehende v1-Aufträge bleibt Worker-PR-Anlage samt
`pr-access-required` nach bestätigtem Doppelpush verfügbar. Ohne App nutzt
Actions sein Repositorytoken. Ein v1-PR-Ereignis kann eine Genehmigung
erfordern. Der Akteur kann aus der gebundenen Completion mit der
Connector-Route fortsetzen und den tatsächlichen PR-Lauf lesen.
[GitHub-Tokenverhalten](https://docs.github.com/en/actions/concepts/security/github_token)
und [Triggerregeln](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/trigger-a-workflow).

Der isolierte Testmodus `PICROSS_PW_REMOTE_TEST=1` bindet ausschließlich
`venomenon328/picross-remote-test`, dessen numerische Repository-ID, ursprünglichen
Git-Anker und synthetischen Job `pz-remote-t02`. Der Publisher prüft `test_only`;
die Registrierung verlangt den committed synthetischen Katalogmarker. Die
[Paketentscheidung](https://github.com/venomenon328/picross/issues/859#issuecomment-7131900027)
trennt den isolierten Nachweis von der produktiven Betriebsfreigabe.

### Schritt 3 am veröffentlichten Kandidaten

| Vorgang | Vor C | Aufruf in `step3.input` | Verbrauch (Rasterversuche, Reparaturrunden) und neu fällige Prüfung |
| --- | --- | --- | --- |
| Motivwahl, Import, Originalabruf, Sichtung | A/B | `choice`, `design`, separate `inspect`-Operation, `assessment` | Import 1/0. Eigene Definition, Proof, Difficulty und Ansichten prüfen. Sichtung 0/0. |
| Offene Domains, Kreuzlinien, bei Bedarf Lösungszeugen | Proof abrufbar | `diagnosis` | 0/0. Gelesene Definition und Proof binden. Suche nur bei ausdrücklicher Anforderung für einen offenen Fall. |
| Profilprüfung | lokaler Rasterhelfer | `profile_check` | 0/0. Definition, Revision und gestalterische Urteile bleiben gebunden. Geänderten Proof, Difficulty und Q-H03 prüfen. |
| Feste Korrektur, leerer Randbeschnitt | lokale feste Ableitung, Crop-Reader | `fixed` | 1/0 je tatsächlichem Ableitungsversuch. Voller unveränderter Ausschnitt ohne Edit 0/0. Nach Zell- oder Maßänderung neue Revision und Rasterprüfung. |
| RP-5 | Suchkern mit Importbundle | `repair` | 1/1 für die tatsächlich ausgeführte Suche einschließlich Nichtfund oder Abbruch. Nur einen neuen Nutzstand bei Fund aufnehmen. |
| Korridor, Motivschutz oder Budget anpassen | Builder | `parameters`, `budget` | 0/0. Tatsächliche Erklärung binden. Nur betroffene technische Fakten aktualisieren. |
| Technische Ausnahme, Befundannahme, Wahl | PW-B und PW-FIND | `exception`, `findings`, `select` | 0/0. Konkrete Belege bzw. angenommene Befunde an den Kandidaten binden. Die erklärte Wahl führt direkt zu `background_review`. |

Keine dieser Operationen verbraucht eine Bildkorrektur. Ungültige Eingänge
scheitern vor der Fortschreibung. Die bestätigte Arbeits-SHA und der
Requestdigest identifizieren die Wiederaufnahme nach Antwortverlust.

`pw-remote-v1` deckt die Einzeloperationen ab. Die nachfolgenden
[D-Erweiterungen](#pw-remote-d) verwenden `pw-remote-v2`.
`input` enthält genau einen Operationsnamen mit einem Objekt. Dessen
`source` enthält `candidate,revision,definition_sha256,matrix_sha256,proof_sha256,motif_sha256,parameters_sha256`.
Dateihashes beziehen sich auf die unveränderten Bytes. Der Matrixhash bindet
das kanonische JSON der numerischen `solution`, der Parameterhash die vollständige
Liste `parameters.approved` (SHA-256 ohne Abschluss-LF, wie `contract.digest`).
Ein fehlender Proof hat den Wert null. Der äußere Recordhash bindet zusätzlich
Releasegeneration, Asset-IDs, Befunde und Entscheidungen.

| Objekt | Weitere Pflichtfelder neben `source` |
| --- | --- |
| `diagnosis` | `uniqueness` (bool), `max_nodes` (0–100000). Antwort enthält offene Domains mit Originalkoordinaten, Zeilen/Spalten, Profil und Endgrund. Bei angeforderter Suche kommen Ressourcen, geprüfte Zeugen und bei zwei Lösungen deren Differenzpositionen hinzu. |
| `profile_check` | `profile` (line oder paired), `rationale`. Eine vollständige Zertifizierung wird wiederverwendet. Das aktuelle Runtimeformat verwendet auch für eine Vordergrundfarbe v2-Hinweise. Der konkrete Paarproof nennt sein passendes Wireprofil. |
| `fixed` | `output,label,profile,rationale,cells,mask_sha256,edits,crop,max_changes`. Die Maske ist eine vollständige boolesche Matrix. Ihr Hash gilt für die kanonischen Dateibytes einschließlich LF von `{before_sha256,motif_sha256,cells}`. `edits` verwendet numerische IDs und 0 für leer, `crop` ist das halboffene Originalrechteck. Beispiel für einen einzelnen Edit ist `{"x":4,"y":0,"before":0,"after":1}`. |
| `repair` | Dieselben Felder bis einschließlich `mask_sha256`, dazu `config,extra_changes_reason`. Das Config-Objekt enthält die [RP-5-Suchparameter](../../examples/rp5/README.md). Nur zulässige Regionen der Hypothese freilassen. Ein höheres Zellbudget in einer späteren Runde braucht eine konkrete Vorabbegründung, sonst ist `extra_changes_reason` null. |
| `exception` | `criterion,evidence,declaration`. Für einen diagnostizierten Randbefund `frame` verwenden, für ein konkretes negatives Farbpaar z. B. `palette:1:2`. Der Worker speichert die erklärten Belegbytes und bindet die Definition. |
| `findings`, `select` | `finding_decisions` enthält pro behandeltem Befund `id,expected,action,treatment,actor,timestamp_utc,statement`. `expected` ist dessen aktueller PW-FIND-Bindungshash. Die Wahl enthält zusätzlich `declaration`. Für eine bereits wirksame Annahme genügt die leere Liste. |

`parameters` verwendet anstelle von `source` die Felder
`previous,motif_sha256,approved,declaration`. `previous` bindet die alte
Parameterliste. Die neue Erklärung bindet den tatsächlich genehmigten vollständigen
Korridor und gegebenenfalls `crop_protection` (Definitionshash → Maskendateihash).
Der Worker prüft frühere Beschnitte am neuen Korridor und Motivschutz. Kompatible
Beschnitte behalten ihre Originalbelege. Inkompatible entfernt der Builder aus
der aktuellen Auswahl, die Antwort nennt ihre IDs in `retired_crops`.
Bereits verbrauchte Versuche zählen weiter.
Für geänderte Grenzen bei `budget` gelten `previous,limits,declaration` mit
dem Digest der alten Limits. Jede Erklärung enthält `actor,timestamp_utc,statement`.
Für ein gespeichertes Raster ohne frühere Maskendatei können RP-5 und feste
Zelledits die vorhandene Merkmalsfreigabe direkt nutzen. Dazu in
`feature_cells` jeden genehmigten Merkmaltext als `feature` mit zugehörigen
geschützten Originalkoordinaten `cells:[[x,y],…]` angeben und die tatsächlich
richtige Maske anhand des Motivs prüfen. Eine bereits gebundene Maske muss
bytegenau passen. Für einen Beschnitt an geschützten Motiven gilt zusätzlich
die PW-B-Bindung der Schutzdatei in der tatsächlichen Motiventscheidung.
Bei RP-5 ist die Suchregion durch die ungeschützten Zellen festgelegt.
Mit `region:[[x,y],…]` lässt sie sich vor der Suche auf einzelne
ungeschützte Originalkoordinaten einschränken, etwa auf eine offene Lasche.
Eine tatsächliche Korridoränderung und eine Rasterableitung erfordern zwei
gebundene Requests. Bei unverändertem Korridor kann die neue Schutzbindung
mit der festen Ableitung über v2 erfolgen. Vor der Wahl die neue
Qualifikation und aktuelle Source am bestätigten Arbeitsref zurücklesen.

Die Workerantwort nennt Requestdigest, Vorgänger, Arbeitscommit, Recordhash und
gemessene Sekunden. Bei Festkorrektur, Profilprüfung oder RP-5 kommen Kandidat,
Proofstatus und Zertifizierung bzw. bei Nichtfund Suchendgrund und Verbrauch
hinzu. Die Zahl tatsächlich vorhandener Alternativen kann unter dem kumulativen
Versuchszähler liegen. Nach Publikation die Ansichten über `inspect` öffnen.
Bei RP-5 teilen sich die Solverläufe und die unabhängige Verifikation der
Endproofs das reservierte Abschlussbudget. Auch die erneuten R4-Prüfungen
für die aktuelle SD2-Bewertung verwenden dieselben verbleibenden Linien,
dieselbe Paararbeit und dieselbe monotone Frist. Die eigenständige SD2-Analyse
und deren Spurprüfung behalten ihre eigenen Budgets. Ein kontrollierter Abbruch
speichert den konkreten Endgrund und den Verbrauch am bisherigen Entwurf.
Der Worker verwendet
bei fester Korrektur und Profilprüfung standardmäßig 120 Sekunden und 100000
Linienauswertungen für den Solver sowie dieselben Grenzen für den Prüfer.

### Hintergrundwahl und Befundannahmen in Schritt 5

Vor der Auswahl fordert der Akteur in Schritt 4 die Vorbereitung aller
angebotenen IDs an. Danach öffnet er die gespeicherten Originale und Ausgaben
in der Ergebniszustellung. Ein lesendes `inspect` ist bei fehlender gültiger Zustellung erforderlich. Je Kandidat enthält `input.assessment` die Felder `candidate`,
`original_sha256`, `profile`, `sha256` der Ausgabe, die vollständigen Urteile
in `review` und die konkreten `observations`. Nach der Veröffentlichung genügt
in Schritt 5 die gebundene Wahl mit den tatsächlichen Schlusserklärungen.
Für `none` und `standard` entfällt der Ableitungsnachweis.

Mit `input.finding_decisions` kann derselbe Auftrag offene Befunde der Auswahl
oder ihrer Kombination annehmen. Jeder Eintrag nennt `target`, Befund-`id`,
den erwarteten PW-FIND-Bindungshash `expected`, `action=accept`, `treatment`,
`actor`, `timestamp_utc` und `statement`. End- und Integrationsentscheidung
binden den Stand einschließlich Befundannahmen, Sichturteilen und Ausgabehash.

## PW-REMOTE-D

Die bisherige Einzelzustellung mit `pw-remote-v1` und `inspect-product`
bleibt verfügbar. `pw-remote-v2` gilt für `inspect`, `step3`, `step4` und `step5`.
Der Requestumschlag, der kanonische Digest und der erwartete Requestref
bleiben dieselben. Alle Felder und Rollen sind geschlossen.

- Ein `step3.input.fixed` darf zusätzlich `protection` mit den Feldern
  `actor`, `timestamp_utc` und `statement` enthalten. Die tatsächliche
  Erklärung gilt für die im selben Fixed-Plan gebundenen Zellen und den
  dortigen `mask_sha256`. `feature_cells` ordnet alle genehmigten
  Schutzmerkmale den geschützten Koordinaten zu. Der veröffentlichte
  Parameterkorridor und die Budgetgrenzen gelten unverändert. Die Ergänzung
  setzt eine neue Maskenbindung für genau diese Quelle voraus und
  bewahrt bestehende Crop-Freigaben. Der Builder speichert die Bindung und
  die abgeleitete Variante gemeinsam. Ein unveränderter Ausschnitt ohne
  Zelledit bleibt ein No-op. Eine dann noch benötigte Maskenbindung erfordert
  eine eigene Parameterentscheidung.
- `inspect.input.items` in v2 nennt explizit jedes Paar aus `candidate`
  und `role`. Zum Beispiel können drei angebotene Hintergründe mit
  jeweils `background` und `prepared` in einem ZIP angefordert werden.
  Jede Rolle wird aus demselben gepinnten Record und aus ihrer eigenen
  Kandidatenrevision aufgelöst. Dateinamen haben die Form
  `<candidate>--<role>.<suffix>`. Der Consumer prüft auch bei gleichnamigen
  Rollen Pfad, Originalreferenz, Medienart, Länge und Digest je Paar.
- Ein v2-Schreibrequest kann das Feld `delivery` mit derselben Liste von
  Rollenpaaren enthalten. Für Fixed, Import und RP-5 muss mindestens
  eine Rasterrolle die deklarierte Ergebnis-ID nennen. Bei Profilprüfung
  ist die Ergebnis-ID der überprüfte Kandidat. Bei `step4.input.prepare`
  stehen ausschließlich die benannten Hintergrund-IDs und die Rollen
  `background` und `prepared` zur Verfügung. Der Zustelljob liest die
  tatsächlich veröffentlichte unmittelbare Folgegeneration im selben Run.
  Der v2-Manifestteil `missing` nennt angeforderte Proof-, Difficulty- oder
  Crop-Rollen, für die der Record keinen Beleg enthält. Bricht die
  Beschaffung eines gebundenen Originals ab, bleibt die Zustellung offen.
  Duplikate, reine Nichtfunde und No-ops liefern keine erfundene Variante.
  Bei Bedarf den existierenden Kandidaten anschließend gezielt sichten.

Das v2-Ergebnis-ZIP liefert beide Git-Commitobjekte und die exakten
Recordbytes an Eingang und Nachfolger maschinell im selben Archiv.
Für den [Originalabruf](#originale-in-chatgpt-sichten) den Nachfolger
und Recordblob unabhängig am aktuellen Jobref bestätigen. Der Consumer prüft den einzigen Parent, den
`PW-Remote`-Requestdigest, beide Recordhashes, Job- und Releasegeneration
sowie die ursprünglichen Trigger-, Worker-, Attempt- und Artefaktdaten.
Für lokal fehlgeschlagene oder abgelaufene Abrufe zuerst den tatsächlichen
Jobref, die Publikation und den erwarteten Requestref zurücklesen.
Bei bestätigter Publikation den einzelnen Parent und den PW-Remote-Besitzdigest
am Nachfolger mit dem ursprünglichen Request vergleichen. Zuerst das gültige
Artefakt des bestehenden Attempts verwenden. Nur bei notwendiger Neuzustellung
ein lesendes Inspect für dieselben Rollen am bestätigten Nachfolger einreichen.
Bei einem noch offenen identischen Request bleibt dessen gebundene Recovery
dem Besitzer vorbehalten. Kein automatischer Writer-Neustart.
Der ursprüngliche Requestref wird erst nach erfolgreichem Rückdownload
und erneuter Bindungsprüfung der zuständigen Ack-Operation entfernt.
Bei einem gezielten Inspect zuerst dessen eigenes Zustellergebnis prüfen.

Zell-/Hinweisansichten verwenden den offiziellen Editorarchivpin aus
`p1_preflight`. Der Actions-Schlüssel bindet Cacheformat, Repository-ID,
System, Architektur, Release und Archiv-SHA-256. Jeder Lauf prüft die
reguläre Datei und den Digest vor dem Entpacken. Bei beschädigtem
Cacheinhalt wird der lokale Eintrag isoliert und der offizielle Download
wiederholt. Editor und Import des isolierten Projekts bleiben pro Lauf
gemeinsam für mehrere Ansichten. Definitionen und Ansichten liegen
außerhalb des Importscans. Der Renderer erhält keine Schreibidentität.
Cachezustand, Archivbytes und Zeiten für Prüfung, Download, Entpacken,
Import und Ansichten erscheinen im Staging-Ergebnis.

## Antwortverlust und Wiederaufnahme

Bei regulärem Wechsel zum lokalen Writer bindet der Folgeauftrag die aktuell
bestätigte Arbeits-SHA. [PW-LOCAL](PRODUCTION_GIT_WORKSPACE.md) prüft und
materialisiert ihren gesicherten Nachfolger im eigenen Jobarbeitsbaum. Die
fachliche Operation und laufende Remote-Requests behalten ihre jeweils
ursprüngliche Revisions- und Originalbindung.

Vor einer Erfolgsmeldung und der Produkt-PR-Anlage prüft der Remote-Einstieg
den tatsächlichen Assetbestand der gebundenen Releasegeneration. Meldet er
offene Rest-IDs aus dem Vorgänger, führt der Besitzer denselben Auftrag im
ursprünglichen privaten Operationsordner fort. Ungebundene IDs sind separat
zu klären. Der frische Aufruf führt dafür keine Löschung aus.

Bei gleichem Auftrag bleibt die Request-ID stabil. Nach verlorener Ref-/PR-Antwort
prüft der Akteur zuerst den gebundenen Nachfolgecommit, dessen Eltern, den
Produktref und die PR-Zuordnung. Die getrennten Zeitfelder sind Sekunden für
tatsächlich gemessene Abschnitte. Unbeobachtete Queue-, CI- und Wartezeiten
sind offen; die Dauer eines API-Abrufs misst nur diesen Abruf.

**Kontrollierter Timeout nach der Fachrechnung im Main-Worker.** Wenn die
Publikationsfrist vor Beginn der Mutation endet, behält der Worker den
Requestref und sichert den geprüften Draft für einen Tag als Actions-Artefakt
in `venomenon328/picross`. Personen mit Lesezugriff auf die Actions-Artefakte können
diese Daten lesen. Die Sicherung enthält den lokalen Record, neue oder
veränderte referenzierte Originalbytes und bei Schritt 5 die geprüften
Dateien des vorbereiteten Produktcommits. Bereits veröffentlichte Originale
bezieht der nächste Worker aus der gebundenen Releasegeneration. Private
Journale, Besitzbelege, Git-Konfiguration und Zugangsdaten bleiben im Worker.

Nach Freigabe der Lease innerhalb der Aufbewahrungsfrist **die fehlgeschlagenen
Jobs desselben PW-remote-Laufs erneut ausführen**. Der neue Worker prüft
Requestcommit und Digest, frühere Ausführungsbindung und Produktparent, Vorgänger, betroffene Releasegeneration,
Ursprung und SHA-256 des Artefakts sowie die einzelnen Nutzdaten. Aus
diesen Daten erzeugt er seinen eigenen lokalen Publikationsstand. Der
ursprüngliche Schritt und seine Entscheidungen werden damit weiterverwendet.
Fehlt die erforderliche Sicherung, ist sie abgelaufen oder weichen Bindungen
ab, endet die Wiederaufnahme mit Klärungsbedarf. Ein unklarer Mutationsausgang
oder harter Runnerverlust begründet keine übertragbare Lease oder Zusage zur
Wiederherstellung unveröffentlichter Bytes.

Bei übersprungener Timeout-Übertragung darf ein neuer Worker nur dann erneut
rechnen, wenn der frühere Ausführungsschritt nachweislich übersprungen wurde
und Arbeitsref, Produktref, Release und Claim den neuen Beginn zulassen.
Ein Abbruch im Ausführungsschritt ohne validen Checkpoint hält den Request
für die Klärung durch den ursprünglichen Besitzer offen. Bei bereits bestätigter
Publikation gilt der lesende Weg oben.

Der eigene private Operationsordner enthält die Publish-Absicht und gegebenenfalls
das PW-LOCAL-Journal sowie den Besitzbeleg für den Jobclaim und bei Legacy für die zusätzliche Kataloglease. Dieselbe Operation
mit derselben privaten Wurzel fortsetzen. Für einen bereits gepushten
v2-Nachfolger mit ausstehendem Publisherabschluss den unveränderten Request
auf stdin an `python -B -m tools.production_remote recover --auth gh --root PRIVAT`
übergeben. Dafür die ursprünglich gebundene saubere Werkzeugrevision und die
ursprüngliche private Wurzel verwenden. Für Step5-v2 stattdessen denselben
unveränderten Request mit `execute` im eigenen privaten Ordner fortsetzen.
Der jeweilige Einstieg verlangt das passende
Journal. Eigene Lease-Recovery erfordert einen zum Auftrag und zum Remote-Ref passenden Besitzbeleg.
Die Wiederaufnahme bestätigt den vorhandenen Arbeitscommit, bereinigt seine
gebundenen Vorgängerreste und führt das Journal nach. Fachrechnung, Zähler und
Arbeitscommit bleiben dabei erhalten. Für eine noch fehlende Zustellung den bestätigten Nachfolger nach dem
[Originalabruf](#originale-in-chatgpt-sichten) lesen.

Nach Verlust eines Runners kann ein
neuer Prozess bestätigte Ergebnisse aus Git und gebundenen Originalen wiederfinden.
Ein fremder Writer darf während Preflight, Fachrechnung und lesender Zustellung
publizieren. Der eigene Publisher wartet bei Konkurrenz innerhalb der gemeinsamen
Erwerbsfrist. Der Ergebnisleser prüft den Assetbestand der gebundenen Release-ID,
den unmittelbaren Nachfolger und die Originalbytes erneut. Trägt die aktuell belegte
Lease dieselbe Job-/Vorgängerbindung im öffentlichen Committext, ist der eigene
Publisher noch offen. Ein zwischenzeitlicher Besitzerwechsel bei einem anderen Job
berührt die Zustellung nicht. Offene Vorgängerreste
oder ungebundene IDs sperren die Zustellung. Eine eigene unvollständige Transaktion
erfordert weiterhin die ursprüngliche private Arbeitswurzel oder eine getrennte Klärung. Eine abgelaufene Uhr überträgt
keine Lease. Nach bestätigtem Abschluss die entbehrlichen eigenen Arbeitsdaten
entsprechend dem Auftrag entfernen. Es entsteht kein Recovery-Download.

### Requeststatus und Diagnose vor der Refpublikation

Die Eingangsprüfung läuft für den CLI- und Connectorweg aus den vertrauenswürdig
gebundenen Werkzeugen. Sie benötigt keine Bildpakete oder Zugangsdaten:

`python -S -B -m tools.production_remote prepare-request < request.json`

Für den Preflight-Modus `--diagnose-only` ergänzen. Das Ergebnis enthält den
kanonischen Envelope, vollständigen Ref, Commitnachricht, Envelope-Digest,
fachlichen Requestdigest, einzigen Parent sowie Werkzeug-, Arbeits- und
Recordbindung. Den zu Parent und Main gehörenden Baum unabhängig lesen.
Die Vorbereitung prüft alle genehmigten Parameteralternativen mit demselben
Fachvalidator wie die Parameteränderung. Bei einem Eingabefehler zuerst die
benannte Eingabe berichtigen und nur tatsächliche Freigaben verwenden. Der
Worker validiert denselben Inhalt erneut.

Für einen veröffentlichten oder quittierten Request:

`python -B -m tools.production_remote request-status --auth gh --ref refs/heads/work-prod-control/remote/JOB/DIGEST --commit SHA`

Die Diagnose trennt einen belegten Fehler am Request-Gate von Fehlern bei
Lese-/Render-Vorbereitung, Upload oder Verifikation anhand der Schritte des
gebundenen Actions-Versuchs. Ohne ausreichenden Schrittbeleg bleibt die Phase
unbekannt. Ein Artefaktfund (`found`) ist keine Lesefreigabe: `available`
setzt einen erfolgreichen aktuellen Versuch, nachgewiesene Verifikation und
Quittierung, den entfernten Requestref und bestätigte aktuelle Quellen sowie
bei Ergebniszustellung einen geklärten Publisher voraus. Der Originalreader
prüft weiterhin das Archiv und alle frischen Bindungen eigenständig. Bei
laufendem Versuch abwarten; bei fehlgeschlagener Zustellung eines bestätigten
Nachfolgers kommt nach Quellenprüfung ein rein lesender Inspect infrage.
Unklare Artefaktmetadaten oder Quellenbindungen und unbelegte Quittierungen
erlauben keine Empfehlung für einen neuen Request. Verifikations- und
Quittierungsschritte werden getrennt als bestätigt, ausstehend,
fehlgeschlagen oder unbelegt ausgewiesen; ein noch vorhandener Requestref
bleibt offen. Der Diagnoseweg öffnet kein ZIP und schreibt keine Refs.

Optionale `--trigger ID` und `--worker ID` dienen als Suchhilfe. In Python sind
`production_remote.prepare_request(req, mode)`,
`production_remote_status.request_status(ref, commit)` und
`production_remote_status.diagnose_request(req, mode, commit=..., observation=...)`
die entsprechenden Einstiege. Remote-Leseaufrufe laufen im ausgewählten
`work_publish.publisher_auth`-Kontext. Benötigt werden Leserechte für Contents,
Actions und Check-Run-Annotationen sowie bei externen Ergebnissen der gebundene
Assetzugang. Die Diagnoseabfrage liefert ihr Ergebnis einmalig.

Der Status liest die historische Herkunft vom ursprünglichen Parent und dessen
identischem Baum, auch bei weitergelaufenem Main. Er prüft aktuelle Eingangsform,
exakten Ref, Trigger (Ref und Commit) und Worker (Main-Workflow). Der Workertitel
findet Kandidaten. Die Zuordnung zum konkreten Trigger und dessen Versuch belegt
der Worker unter `PW-Invocation:` im Joblog und in der Check-Run-Annotation.
Die geschlossene Meldung enthält ausschließlich Repository-ID, Requestref und
-commit, Trigger- und Worker-Run/-Attempt sowie tatsächliche Ausführungs-SHA.
Sie wird vor der Ausführungsprüfung ausgegeben. Ein alter Lauf ohne diese
Bindung bleibt als unbestätigter Kandidat sichtbar. Eine erneute Ausführung
macht alte Versuche als aktuellen Erfolgsnachweis unbrauchbar.

Ref, Lauf, Publikation, Publisherrest und Originalzustellung sind getrennte
Befunde. Bei einem passenden unmittelbaren Nachfolger zuerst den belegten
Nachfolger bzw. das aktuelle Artefakt mit dem Originalreader lesen. Bei belegten
Vorgängerresten oder einem offenen eigenen Claim setzt der ursprüngliche
Besitzer die gebundene Transaktion aus seiner privaten Arbeitswurzel fort.
Bei unbekanntem Zugriff, einer abweichenden Generation oder unvollständigen
Actions-Daten vor jeder neuen Operation den tatsächlichen Stand klären. Der
Status liest kein Originalarchiv. Ein fehlender Treffer kann verzögerte
Sichtbarkeit bedeuten. Bei einem Mainfortschritt stehen die geprüften Phasen und der aktuelle Kompatibilitätsbefund im Workerstatus. Ein belegter Konflikt stoppt die betroffene Phase.

**Vor einer bestätigten Commit-/Refantwort.** Die beim Aufrufer bestätigten
Abschnitte einzeln festhalten: `preparation`, `ref_check`, `commit_create`,
`commit_readback`, `ref_create`, `ref_readback`. Bei einem Abbruch nach
der Ausgabe vorbereiteter Daten ist nur die tatsächlich bestätigte Phase
gesichert. Git-Objekt- und Refprüfung aus dem obigen Ablauf gelten auch hier.

`python -B -m tools.production_remote request-diagnose --auth gh < request.json`

Den ursprünglichen validierten Request und dieselbe Modusoption verwenden.
`--commit SHA` ist optional und setzt eine tatsächlich bestätigte Commit-SHA
voraus. Der Diagnoseweg bestimmt den exakten Ref, liest Main und Workref und
prüft zuordenbare Actions-Belege. Einen vorhandenen Ref gleicht er mit dem
erwarteten Envelope und dem tatsächlichen Commitinhalt ab. Ein fehlender Ref
lässt unreferenzierte Objekte und frühere Laufresultate offen.

Mit `--observation DATEI` eine redigierte tatsächliche Aufruferbeobachtung
in UTF-8-JSON zuführen. Die geschlossenen Felder sind:

| Feld | Inhalt |
| --- | --- |
| `class` | `platform_blocked` ausschließlich bei explizit gemeldeter externer Blockade, sonst `input_schema`, `provider`, `transport` oder `unknown` |
| `last_confirmed_phase`, `operation` | Letzter belegter Abschnitt und betroffene Operation oder möglicher Abschnitt |
| `message`, `observed_at` | Tatsächliche Meldung ohne Geheimnisse und bekannter Zeitpunkt |
| `http_status`, `error_code`, `request_id` | Vorhandene Fehler-/Requestkennungen |
| `unpublished_approvals` | Nur tatsächlich erklärte und noch nicht gesicherte Freigabescope-Namen, z. B. `["motif","parameters"]` |

Unbekannte Werte sind `null`. Kein Rohdump, keine Zugangsdaten oder privaten
Journale übergeben. Die Beobachtung stammt vom Aufrufer, etwa aus der
Connectorantwort. Die Python-CLI hat keinen Zugang zu interner
Plattformtelemetrie. Bei einer ausdrücklichen externen Blockade die betroffene
Operation stoppen und den Zugang regulär beim Anbieter klären. Kein erneuter
Schreibversuch zur Umgehung, kein anderer Schreibkanal und keine Änderung
der Prüfungen. Nach geklärtem Zugang den tatsächlichen Record, Quellen,
Freigaben, Refs und vorhandene Läufe neu lesen und den gebundenen
Produktionsweg verwenden. Technische Diagnose und Vorbereitung verbrauchen
kein Budget. Bei unklarem Ausgang gelten die im zurückgelesenen Record
belegten Zähler und der gesicherte Phasenstand.

## Veröffentlichte Schritt-5-Lieferung auf aktuellem Main fortsetzen

Für einen qualifizierten, veröffentlichten `registered`-Job gilt die Operation
`recover-step5`. Der Akteur liest die beiden Refs, den SHA-256 der exakten
Recordbytes und den PR-Slot. Der Commit des ursprünglichen Schritt-5-Requests
steht im Push-Trigger als `head_sha`. Eine ältere rote Worker-Conclusion nach
dem Doppelpush ist zulässig. Einen offenen Publisher zuerst aus seinem
ursprünglichen privaten Journal abschließen.

```json
{
  "format": "pw-step5-recovery-v1",
  "operation": "recover-step5",
  "repository": "venomenon328/picross",
  "job": "pz-beispiel",
  "expected": "<aktueller Arbeitshead>",
  "record_sha256": "<SHA-256 seiner Recordbytes>",
  "main": "<frisch gelesene Integrationsbasis>",
  "tools": "<sauber ausgecheckte aktuelle Main-SHA>",
  "issue": null,
  "input": {
    "origin_request": "<ursprünglicher Schritt-5-Requestcommit>",
    "product": "<bisheriger Produkthead>",
    "pr": null
  }
}
```

`issue` entspricht dem ursprünglichen Auftrag. Bei belegtem Slot steht in
`input.pr` die tatsächliche Nummer. Vor Veröffentlichung bindet der Writer
den offenen PR anhand seiner Branches, Repository-IDs, des erwarteten
Produktheads und des Besitzmarkers. GitHub kann bis zur Synchronisierung
des PR-Heads dessen frühere Basis-SHA melden. Maßgeblich für die neue
Integration sind der separat gelesene Main-Ref und der neue Produktparent.
Der Reader prüft zur CI weiterhin die aktuelle PR-Basis und den Testmerge.
Lokal den Request auf stdin an
`python -B -m tools.production_remote execute --auth gh --root PRIVAT` geben.
In Actions denselben Request über den vorhandenen Requestref oder `submit`
einsenden. Die Werkzeuge stammen aus dem aktuell gebundenen Main.
Der Produktcommit der Wiederaufnahme trägt den ursprünglichen PR-Besitzmarker
und im Format `pair-v2` den vollständigen Recoveryrequest samt Digest.
Sein Arbeitscommit ist für diesen Produktcommit eindeutig. Writer und Reader
berechnen aus dem gebundenen Vorgängerbaum und den freigegebenen Recordbytes
den neuen Baum. Nur die Completion-SHA wechselt. Parent, Nachricht, feste
Git-Identität und UTC-Commitzeit des Produkts bestimmen die Arbeits-SHA.
Der Reader erhält im Continuation-Original v3 die Einträge der Verzeichnisse
auf dem Recordpfad. Andere Inhalte muss er dafür nicht laden.

Bei einem älteren Recoverypaar ohne `pair-v2` bindet das Original des damaligen
Workers die tatsächlich publizierten SHAs. Der Writer prüft dazu den damaligen
Requestcommit, die Entscheidungs- und Budgetdaten und denselben geschlossenen
Baumwechsel. Fehlt bei diesem älteren Format der unabhängige Paarbeleg, bleibt
der Zustand zur Klärung erhalten. Die erste Recovery einer ursprünglichen
Schritt-5-Publikation verwendet weiter deren Request und Eltern. Neue Paare
bleiben auch nach Ablauf der Workerlogs und nach verlorener Pushantwort prüfbar.

Bei `pr-ready` den freien Slot über den bestehenden Akteur als Draft belegen,
bei Antwortverlust zuerst den Slot nachlesen. Bei `pr-bound` dieselbe Nummer
weiterverwenden. Der lesende `continue`-Request mit `kind=ci` bestätigt den
aktuellen PR-Head, Main, Testmerge und Attempt. Bei erneutem Basiswechsel
dieselben Schritte mit aktuellen Refs und demselben `origin_request` ausführen.
`integrated` enthält den nachgelesenen Integrationsstand und bei bestätigtem
PR-Merge dessen SHA. Retirement erfordert den gebundenen Merge und seine
bestehende Befugnis.

## Lokale Schritt-5-Ausführung

Die Werkstatt verwendet Finalizer, Registrierung und Paarpublikation im eigenen
PW-LOCAL-Store. Der unveränderte Mainbaum und sein einziger Parent binden den
lokalen Ursprungsauftrag im Gitcommit mit Titel `PW local final v1`. Der Body
enthält kanonisches JSON mit `request` und `execution` (scope, actor, timestamp_utc).
Die Recovery prüft diese Form zusätzlich zur bisherigen Remote-Invocation. Der
lokale Controller bindet die tatsächlichen Refs, Completion, PR und CI bei jedem
Übergang. Nach bestätigter Integration kann ausschließlich das Retirement offen sein.
