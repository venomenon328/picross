# Fachmodule und manueller Diagnosepfad

Dokument-ID: `ci-production-modules`
Status: `active`
Zuständigkeit: Auswählbare Fachgruppen und der manuelle Nichtbrowser-Diagnoseweg.

## Auswahl in der Haupt-CI

For PRs, [Package CI](CI_WORKFLOW_V2.md#package-plan) selects modules from the single new plan derived from the head repository and branch after verifying its original bytes in the test merge. Stored plans on the base supply no selection. Selection checks the PR contribution against the event base. Changes already on that base add no test, module or build obligations. Each execution part resolves the same event again and checks its membership.

Package plans and Package dispatch can explicitly select [individual catalog modes](CI_SELECTION_GUIDE.md#catalog-risks). The diagnostic scopes below retain the seven original native groups, including the complete catalog. The two internal catalog halves of a PR run ([CI-KAT-A](CI_C_NATIVE_GROUPS.md#catalog-halves-ci-kat-a)) are derived from `native.catalog` and are never plan, dispatch or diagnostic values.

The path mappings in `ci_scope.py`, `native_contract.py` and `production_contract.py` support dependency analysis and manual diagnostics. Shared and unknown paths still require a reasoned package selection. The source and plan checks apply to every PR. Apply the [build-free classes](CI_WORKFLOW_V2.md#build-free-changes) separately from test selection. For isolated Python tests, check B → M or the entire main push, including removed paths and old modes. Each part recomputes the decision with the event's modules and evidence. A `test_changes` row neither grants an exception nor runs the test. Without a required build, run just the selected modules or `source` for an empty selection.

## Branch plans

Each PR adds one `.ci/plans/<key>.json`. Use [plan_path](../../tools/ci_plan.py) before opening it, for example
```sh
python -c "from tools.ci_plan import plan_path; print(plan_path('venomenon328/picross','feat/example'))"
```
The key is the 64 lowercase hex digits of SHA-256 over UTF-8 `picross-ci-plan-path/v1\n<lowercase owner/name>\nrefs/heads/<unchanged branch>\n` with three LF bytes. Validate both names. Only the original event's `pull_request.head.repo.full_name` and `pull_request.head.ref` identify a PR plan, including forks. One branch per PR lifecycle. Rework, retries and reprojection keep the path. Use a fresh branch for a new PR, even after maintenance. There is no permanent name index or automatic rename migration.

### Plan maintenance

The resulting checkout (M on PRs) holds at most 1,024 flat regular plans of at most 64 KiB each, 8 MiB total. Warn at 768 files or 6 MiB. Writers check collisions and capacity on the bound target before publication. Fresh CI checks the merged result. Merged plans stay inert until explicitly removed.

Only a separately ordered development package `CI-PLAN-MAINTENANCE` with `modules=["tools.ci"]`, `test_changes=[]`, `core_change=null` and `evidence.mode=none` may delete plans. Add its own plan and delete at least one regular existing plan, optionally also the named legacy file. No other changes or renames. The decision and independent review must list each deletion and B blob SHA. CI reports deleted paths and checks the budget after deletions including the new plan. The package name grants no authority. Git history retains originals.

## Fachgruppen

| Paketmodul | Ausführbarer Bereich |
| --- | --- |
| `production.solver` | Solver, unabhängige Verifier, Analyse/Rating und sechs feste synthetische Mono-/Farbreferenzen |
| `production.images` | Bildimport, Paarproduktion, Reparatur und synthetische RP6-Regressionen |
| `production.adapter` | Authoring-Paketbuilder, Zieladapter und unterstützte Ableitungswege, einschließlich synthetischem ZA-1-Durchstich |
| `production.catalog` | Kategorien, Inhalts-/Bild-/Bewertungs-/Hinzugefügt-Daten, Transaktionen, Recovery und Registrierungsbudgets |

[production_contract.py](../../tools/production_contract.py) ordnet jedes aktive
Fachtestmodul genau einer Gruppe zu und benennt zugehörige Integrationen.
[production_ci.py](../../tools/production_ci.py) prüft tatsächliche Discovery gegen
Quelldeklarationen und führt genau die angeforderten Gruppen aus. Fehlende,
unbekannte oder doppelte Tests, übersprungene Fälle und fehlgeschlagener Aufbau
sind kein Erfolg. Die Import-/Konsumentenzuordnung dient der nachvollziehbaren
Auswahl; neue Quellen erhalten keine bloße Präfixausnahme.

Der unabhängige [Ergebnisleser](../../tools/production_results.py) prüft Originalberichte,
tatsächliche Test-IDs, Gruppen, Integrationen, nichtleere Logs/Proofs und Datei-/
Bytehashes samt Head, Basis, Checkout, Run und Versuch. Package CI ruft ihn im
selben erzeugenden Job auf; anschließend werden temporäre Originale verworfen.
Vor dem Aufruf stellt der Paketrunner eine temporäre kompakte Belegansicht nach
dem bestehenden Producerinventar bereit. Interne synthetische ZA-1-Checkouts
bleiben Arbeitsdaten; der unveränderte Reader prüft die Originalbelege weiterhin
exakt gegen deklarierte Dateiliste, Hashes und Pflichtumfang.
Nur eine aktuelle befristete Evidenceanforderung bewirkt einen technischen Upload.
In Package CI läuft jede angeforderte Fachgruppe auf einem eigenen isolierten
Runner; ihr vollständiger Producer/Reader bindet weiterhin denselben Gesamtplan,
Quellhead und Testmerge. Test- und Fixturebeginn/-ende sowie 30-sekündige echte
Operationszähler stehen live im Joblog. Die Trennung verändert weder Discovery
noch Prüfinhalt und benötigt keinen technischen Transport zwischen Jobs.
Ein positives Joblabel oder eine leere Gruppe ersetzt diese Prüfung nicht.

Alle Fachtests verwenden feste synthetische Eingänge. Der echte Katalog wird
nicht analysiert, neu zertifiziert oder zum wachsenden Testkorpus. Inhaltsprüfung
bleibt im Produktionsauftrag; ein ausdrücklich angeforderter Windowsbau ist keine Inhaltsabnahme.

## Ausdrücklich manueller Diagnoseweg

[ci-chromium.yml](../../.github/workflows/ci-chromium.yml) hat ausschließlich
`workflow_dispatch`. Seine sichtbaren Checks heißen `Diagnostic selection` und
`Diagnostic result`; die alten internen Job-IDs bleiben kompatibel. Er ersetzt
kein aktuelles Package-CI-Gate und läuft weder bei PR/Push noch als Main-Nachlauf.

| Dispatchinput | Wirkung |
| --- | --- |
| `scope=auto` | Bisherige Nichtbrowser-Pfadauswahl des gebundenen Dispatchvergleichs |
| `scope=native-<gruppe>` | Zusätzliche benannte native Gruppe |
| `scope=runtime` | Native core/history/catalog/completion/export |
| `scope=visual` oder `perf-b` | Native core/graphics/export |
| `scope=production` | Breiter Fach-/Native-/Zustellungsumfang |
| `scope=all` oder `toolchain` | Alle Nichtbrowserbereiche einschließlich Preflight/Zustellung |
| `browser_scope=none` | Kein Browser, auch bei allgemeinen Vollscopes |
| `browser_scope=regular/catalog/input/completion/persistence/short/all/export` | Nur der ausdrücklich gewählte [Chromiumumfang](CI_B_BROWSER_GROUPS.md) |

Scopes dieses alten Diagnosewegs erweitern dessen Nichtbrowserauswahl. Bei leerem
Dispatchdiff und `scope=auto` startet nur ein ausdrücklich gewählter Browserumfang
neben Auswahl/Gate. Ein Dispatch testet seinen Branchcommit, keinen PR-Test-Merge.
Für einen begrenzten aktuellen Nichtbrowserlauf ist die manuelle Modulauswahl von
Package CI vorzuziehen. Diagnosezweck, Umfang und erforderliche temporäre Belege
im Auftrag festhalten; kein routinemäßiger Vollaufruf zur Absicherung kleiner Diffs.

Der Diagnoseweg behält `picross-ci-selection-v6`/`picross-ci-result-v6`, kanonische
Gruppenoutputs und den ursprünglichen Event-/Dispatchinputschutz. Das Gate bindet
exakte Base-/Head-Trees, Checkout und Originalergebnisse aus demselben Run.
Rename/Delete berücksichtigt beide Seiten. Erfolgreiche Jobs dürfen nur bei
passender Quelle im selben Run wiederverwendet werden; Auswahlversuch ≤
Producerversuch ≤ Gateversuch. Fehlende/fehlerhafte ausgewählte Ergebnisse bleiben rot.

Anders als die Haupt-CI überträgt dieser explizite Diagnoseweg Belege zwischen
Jobs: Auswahl/Ergebnis, gebundene Fach-/Native-/Browserberichte und benötigte
Builds. Technikretention sieben Tage, tatsächlich angeforderte Spieler vierzehn.
Diese ausführbare Kompatibilitätsroute ist kein Grund für automatische Uploads
in Package CI. Alte deaktivierte Workflowketten oder historische Reruns werden
nicht reaktiviert; aktuelle Workflows laufen unter den vorhandenen aktiven IDs.

## Historische Herkunft

[CI2-B-T01](https://github.com/venomenon328/picross/blob/6fe91a08a4d073547df43c6aebbe8ead4c45ae0f/docs/CI2_B_VERIFICATION.md) dokumentiert die Einführung der Fachgruppen.
Der vollständige [CI-A-Verlauf vor v2](https://github.com/venomenon328/picross/blob/f3626f28899a48fa4d783716925f7425a3eb1784/docs/CI_A_SELECTION.md)
enthält frühere v4/v5-Schemata, automatische Auswahl, Firefox-/33-Fall-Matrizen
und damalige Liefergates. Diese Beschreibungen werden nicht als heutige Regeln
fortgeführt. Aktueller Testlebenszyklus: [CI test lifecycle](CI_WORKFLOW_V2.md#test-lifecycle).

## Katalogprofile für Abschlussbilder

KAT-IMG-B prüft die Farbsamples und Geometrie synthetischer PNG-/SVG-Eingänge in der Bildgruppe. Adapter- und Kataloggruppen prüfen die zusätzlichen Registrierungsziele, Revisionen und wiederaufnehmbaren Schreibseiten.
