# Batchverarbeitung: autorisierte Einzelintegration (BA-B)

Ein separat eingereichtes Eingangsverzeichnis benötigt dieselben Nachweise wie im Einzelaufruf. Der Batch bindet die Originale und den tatsächlichen Auftrag an den einzelnen Job und verwendet den gemeinsamen Registrierungswriter.

## Geltung und Quellen

- **Status:** aktiver technischer Vertrag für den ausdrücklich aufgerufenen BA-B-Runner. Der frühere lokale Produktionsbatch BA-A für Regelwerk 0.6.0/0.7.0 wurde mit [#1025](https://github.com/venomenon328/picross/issues/1025) entfernt; seine alten Arbeitsstände werden nicht weiter unterstützt.
- **BA-B, §8:** autorisierte serielle Einzelintegration über den aktuellen [RI-Kern](../production/PUZZLE_INTEGRATION.md) und separate aktuelle Editoroperationen.
- **Aktuelle Phasen-/Ergebnisformen:** [PW-B](PW_B_CONTRACT.md); Bildprofile und Ableitung nach [Hintergrundvertrag](../production/PUZZLE_BACKGROUNDS.md).
- **Bedienung:** [Werkzeuganleitung](../../tools/puzzle_production/README.md).
- **Entscheidungs- und Lieferhistorie:** [BA-A / #491](https://github.com/venomenon328/picross/issues/491#issuecomment-6779908657) und [BA-B / #491](https://github.com/venomenon328/picross/issues/491#issuecomment-6782256272). Historische Paket- und Reviewstände sind keine zusätzlichen aktuellen Runnerzustände.

## Aktuelle Ergebnisübergabe

Neue Authoringjobs verwenden den einzelnen aktuellen Record nach PW-B und die
archivfreien Ergebnishelfer. BA-B konsumiert weiterhin exakt den aktuellen
RI-ONE-Eingang oder den gemeinsamen aktuellen Editorrequest. Es fordert weder
alte Authoring-ZIPs noch Handoffs/Inventare/Regelquellen oder Erzeugerketten nach.
Keine automatische Konversion alter BA-A-WIP. Vollständig abgeschlossene
temporäre Batchoperationen dürfen ihre nicht mehr benötigten Arbeitsdaten nach
der tatsächlichen Ergebnisübergabe entfernen. Offene Transaktionen/Recovery und
noch laufende Budgets bleiben durch ihren wirklichen Runner geschützt.

## 8. BA-B: autorisierte serielle Einzelintegration

Die
[BA-B-Paketentscheidung D01–D06/K01–K12](https://github.com/venomenon328/picross/issues/491#issuecomment-6782256272)
begründet die getrennte Runnerfamilie. Ihr aktueller Plan v2 konsumiert den
finalen Eingang nach [ZA-1](../production/ZA1_ADAPTER.md), keine historische Export-/Receiptgeneration.
BA-B bietet genau
`register` und `background_adopt`, keinen zusätzlichen Fachwriter, keine
Gesamttransaktion und keine kreative Arbeit. Bestehende Export-, Proof-,
Endfreigabe-, Difficulty-, Quellen-, Transaktions- und Recoveryverträge bleiben
zuständig. Der Runner erzeugt weder Entscheidungen noch Requests oder Ratings.
Er führt keine Gitmutation, Netzbeschaffung, Retirement oder echte Inhaltsproduktion
als Werkzeugtest aus. Ein Abschluss bezeichnet ausschließlich den Zielcheckout.

### 8.1 Einstieg, Roots und vorgezogene Prüfung

`python -m tools.puzzle_production.integration_batch_cli validate|run|resume|status`
und die gleichnamigen Funktionen in `integration_batch_runner` verwenden
`plan_path,source_root,repo_root,target_root,work_root,history_root` als API-Argumente.
CLI: `--plan`, `--source-root`, `--repo-root` (ausführender Werkzeugcheckout),
`--target-root` (genau ein Zielcheckout), `--work-root`, optional `--history-root`.
Bei `validate` ist der Arbeitsroot optional; `status` benötigt nur `--work-root`.
`validate` und `status` schreiben nichts. Status ist historisch, `fresh=false`.
Run benötigt einen noch nicht vorhandenen eigenen Root, Resume dessen ausdrücklich
benannten vorhandenen Stand. Kein impliziter Quellen-/Historywechsel.

Alle Pfade sind lokale reguläre Dateien/Verzeichnisse; UTF-8, eindeutige JSON-Schlüssel,
höchstens Tiefe 32, Zahlenlexeme höchstens 128 Zeichen, keine NaN/Infinity oder
Bool-Zahlen. Unbekannte Felder, Traversal, Links, Hardlinks, Reparsepunkte und
abweichende Groß-/Kleinschreibung werden verworfen. Pfade in Refs sind relative
POSIX-Pfade. Eigene Arbeits-/Ausgaberoots dürfen weder Eingänge noch Ziel-/History-
oder Werkzeugroots überdecken. Werkzeug- und Zielcheckout dürfen identisch sein;
native Authoringquellen dürfen ausdrücklich innerhalb des Zielcheckouts liegen.
Ausgaben entstehen ausschließlich unter dem eigenen Versuchspfad. Die Fachwege
dürfen ihre eigenen sicheren temporären Bereiche wie bisher verwenden.

Vor dem ersten Fachschreiber prüft BA-B den gesamten ausgewählten Plan: Form,
Identitäten, Pfade, alle deklarierten Bytes und vollständigen Inventare, Zuordnung
der Aufträge und Budgets. Fehlende optionale Erklärung bleibt `waiting_human`,
fehlender noch nicht deklarierter Eingang `waiting_input`; deklarierte fehlende,
veränderte oder widersprüchliche Bytes sind ungültige Eingaben. Teure Proof-/Export-
und Katalogprüfungen gehören weiterhin zum nativen zuständigen Einzelaufruf.

### 8.2 Exakte neue Planformen

Der aktuelle Plan ist `picross-integration-batch-plan-v2`. Die geschlossene
äußere Plan-, Job-, Referenz-, Ledger- und Checkpointform wird weiterhin durch
`integration_batch_contract.py` geprüft. Jeder Job führt eine eigene gebundene
`authorization`; ein Inputstatus ersetzt keinen Auftrag.

- `register`: `inputs.current` inventarisiert den finalen Inputordner nach ZA-1.
  Für eine gebundene PW-Lieferung enthält das Inventar auch `pw-source.json`.
  Dazu bindet `inputs.pw_record` den tatsächlichen Record im verwalteten Jobworktree
  als Dateireferenz mit `file`, `bytes` und `sha256`. Beide Pfade liegen unter
  dem expliziten Quellroot. Run und Resume lesen diese Bindung vor dem Export
  und dem Zielabgleich. Bei externen Eingängen entfällt `pw_record` und der
  native Intake prüft den Inhalt vollständig. `parameters` ist `{}`. Die Phasen bleiben
  `export`, `plan`, `apply`, `reconcile`; alle benutzen denselben aktuellen Kern.
- `background_adopt`: `inputs` enthält exakt `request` und `work`, den aktuellen
  Editorrequest v2 und seine ausgewählten Dateien. `parameters` ist `{}`.
  `store`, `plan`, `adopt`, `reconcile` bleiben separate Editoroperationen.
  `store` prüft den ausdrücklichen aktuellen Request und seine Zuordnung zum
  ausgewählten Arbeitsroot; es erzeugt keine Inhaltsmutation oder historischen
  Authoringpakete.

Veraltete Plan-/Inputformen werden abgewiesen. Es gibt keine Kompatibilitäts-
oder Migrationszusage für bestehende Batch-WIP. Neue Aufträge bewahren explizite
Identität, Quelleninventar, Budgets, Werkzeugbindung und unveränderliche Buchführung.

### 8.3 Budgets und feste Einzelaufrufe

Die vorhandenen endlichen Jobbudgets bleiben getrennt: `export_seconds`,
`plan_seconds`, `publication_seconds`, `recovery_seconds`, `reconcile_seconds`
für Registrierung; `store_seconds`, `plan_seconds`, `adopt_seconds`,
`recovery_seconds`, `reconcile_seconds` für den separaten Hintergrundeditor.
Publikation und Recovery nutzen eigene Budgets nach RI. Die Batchausführung
startet keine zusätzliche Lösungsfindung und keinen historischen Full-Checkout-
Replay. Jeder Wiederanlauf prüft aktuelle Eingaben, Auftrag, Werkzeugbindung und
erreichtes ausgewähltes Ziel neu. Eine alte Erfolgsmeldung genügt nicht.

### 8.4 Lock, Auftragslinie und dauerhafte Formen

Der stabile OS-Lock liegt unter `<target>/.picross-integration-batches/`, außerhalb
von content/game/authoring, unversioniert. Kanonischer geprüfter Root und seine
Dateisystemidentität binden ihn unabhängig vom Arbeitsroot. Native Writerlocks
gelten zusätzlich. Nicht löschen/reparieren, keine parallelen BA-B-Schreiber.
Der Kontrollordner enthält `owner.json`, `.batch-writer.lock`, `claims/` und
`anchors/`. Claims binden den unveränderten Auftragshash sowie pz-ID/Operation
an genau den eigenen Workroot. Umbenennung, Planrevision oder neuer Workroot
derselben Auftragslinie füllt keine Erlaubnis auf. Im bisherigen Planverlauf
werden Versuche pro pz-ID/Operation/Phase gezählt, nicht pro Jobnamen/Revision;
Budgets und Maxima dürfen in einer Fortschreibung nur gleich bleiben/sinken.

Der Arbeitsroot enthält ausschließlich `owner.json`, `plans/`, `attempts/`,
`checkpoint.json`, `report.json` und eigene atomare Schreibreste. Pro Versuch
`attempts/NNNNNN/reservation.json`, optional `result.json` und `output/`.
Höchstens 4096 dauerhaft reservierte Versuche. Vor *jedem* Fachaufruf, auch
Abgleich, werden Reservation und Checkpoint samt externem Anchor dauerhaft
geschrieben und gelesen. Jede Reservation bleibt unverändert; Ergebnis separat
append-only. Die ursprünglichen Plandateien bleiben unter
`plans/NNNNNN-<sha256>.json`. Plan-/Versuchslücken, unbekannte Ledgerdateien,
gekürzte Historie oder ein widersprüchlicher Checkpoint sind ein gemeinsamer
technischer Stopp. Atomarer Replace überschreibt nur die zuletzt gelesenen Bytes.
Ein Ergebnisfile ohne bestätigten externen Anchor bleibt erhalten, aber im
Checkpoint ausdrücklich `result=null`: erst der passende native lesende Abgleich
darf den unbekannten Abschluss feststellen, niemals dessen gespeicherter Flag.
Genau eine vor dem Anchor unterbrochene Ergebnisbuchung ist auch innerhalb einer
vorreservierten Abgleichgruppe erkennbar; sie erzeugt keine Erfolgsautorität.
Eine noch nicht im Anchor bestätigte Reservation kann kein Fachresultat besitzen,
weil vor dessen Bestätigung kein Fachaufruf starten darf. Der Anker bindet sowohl
alle vorhandenen Resultbytes als auch separat die Liste bestätigter Resultslots.
Erhaltene unbestätigte Dateien bleiben dadurch gegen spätere Veränderung gebunden,
ohne im Checkpoint eine Erfolgsautorität zu erhalten.
Bei einem direkten Nachfolgeplan darf ausschließlich dessen Anchor hinter dem
vollständig geschriebenen Checkpoint zurückliegen: lückenlose Originalplankette,
identische Reservierungs-/Result-/Bestätigungshashes und noch keine Reservation
der neuen Revision sind zwingend. Die unveränderten Writerbarrieren werden auch
für diesen erneut eingelesenen Plan geprüft. Reines status schreibt nichts;
erst ein ausdrückliches resume bestätigt den belegten Planübergang dauerhaft,
bevor es gegebenenfalls eine weitere Nachfolgerevision annimmt.
Offene oder erfolglos gebuchte mutierende Linien bleiben bis zu ihrem tatsächlich
bestätigten Abschluss im Plan. Ein Nachfolgeplan darf sie weder entfernen/ersetzen
noch durch neue Writer davor überholen; zuvor abgeschlossene Jobs dürfen davor
weiterhin ausschließlich lesend abgeglichen werden.

| Objekt | Exakte Schlüssel |
| --- | --- |
| PlanRef | `revision,file,sha256,bytes` (Datei relativ zum Workroot) |
| Bindings | `source_root,repo_root,target_root,work_root,history_root,work_identity,target_identity,tool_binding` |
| Identity | `device,inode` (nichtnegative Integer) |
| ToolBinding | `files,python,pillow,codecs`; files = sortiertes vollständiges relevantes FileRef-Inventar relativ zum Werkzeugroot, python = vollständiger Versionstext, pillow = Versionstext, codecs = `zlib,littlecms,jpeg,jpeg_turbo` als Text/null |
| Owner | `format` = `picross-integration-batch-owner-v1`, `batch_id,bindings` |
| Kontrollowner | `format` = `picross-integration-batch-control-v1`, `target_root,target_identity` |
| Claim | `format` = `picross-integration-batch-claim-v1`, `lineage,puzzle_id,operation,authorization_sha256,work_root,work_identity` |
| Anchor | `format` = `picross-integration-batch-anchor-v1`, `batch_id,work_root,work_identity,plan_sha256,attempts,reservations_sha256,results_sha256,acknowledged_sha256` |
| Reservation | `format` = `picross-integration-batch-reservation-v1`, `number,plan_sha256,job_id,puzzle_id,operation,phase,ordinal,inputs_sha256,tool_sha256,budgets,output_dir` |
| Result | `format` = `picross-integration-batch-result-v1`, `number,status,native,diagnostics,elapsed_seconds,error,exit_code,reached,output_files,remaining` |
| Attempt | `reservation,result` (Result/null; null heißt unklar/unterbrochen, niemals erfolgreich) |
| Reached | `entry,files` (aus dem bestätigten Einzelrecord abgeleitete Identität und sortierte FileRefs relativ zum Zielcheckout) |
| Lesender Batchabgleich | `status` = `reconciled`, `id`, `reached`; beziehungsweise `status` = `rollback-confirmed`, `id`, `plan_hash` für den vollständig frisch bestätigten alten Bildplanstand, niemals für Erfolg |
| JobView | `job_id,puzzle_id,operation,status,historical_completed,current_verified,attempt,reached,reason,next_step` |
| Checkpoint | `format` = `picross-integration-batch-checkpoint-v1`, `batch_id,plan,plans,bindings,attempts,jobs,status` |
| Report | `format` = `picross-integration-batch-report-v1`, `batch_id,plan,source_commit,tool_binding,status,exit_code,jobs,attempts,journal,elapsed_seconds,execution_seconds,reconciliation_seconds,waiting_seconds,human_seconds,fresh,next_step` |
| JournalView | `pending,staging` (relative Pfade/null beziehungsweise Pfadliste) |

Alle neuen Formen sind geschlossen geprüft. Roots sind absolute Texte, History
Text/null. `bindings` enthält tatsächliche relevante Modul-/Norm-/Methodenbytes
und Codec-/Pythonbindung; auch ausgeführte Module müssen zu `repo_root` passen.
Die Commitprovenienz allein reicht nicht. Toolwechsel stoppt Wiederverwendung
als stale; Originale werden weder umgehasht noch allein wegen eines anderen
Git-HEAD neu erzeugt. Die historische Bindung bleibt lesbar.

Reservation: `number` Integer 1..4096, `ordinal` Integer 1..100, Phase eine der
festen Schlüssel aus `max_attempts`, drei Hashfelder echte SHA-256, Budgets
exakt der zugehörigen historischen Planzeile, `output_dir` exakt
`attempts/NNNNNN/output`. `inputs_sha256` bindet das vollständige unveränderte
Jobobjekt ohne Namen/Budgets/Versuchszähler; Identität/Originale/Regeln/Parameter
bleiben darin. `tool_sha256` bindet die tatsächliche ToolBinding. Anchorzähler
ist Integer 0..4096, seine Hashes binden geordnete Listen tatsächlicher
Reservation-/Resultbytes (fehlende Datei null), einschließlich konservativ
verbrauchter Erlaubnisse. `acknowledged_sha256` bindet die entsprechend geordnete
Boolliste tatsächlich bestätigter Resultslots. Claims/Anchor sind keine Inhaltsfreigabe.

Result: Status `completed,blocked,failed,aborted,interrupted,recovery_required`;
`native` das unveränderte vollständige native JSON-Ergebnis, das oben ausdrücklich
geschlossene lesende BA-B-Abgleichergebnis oder null,
`diagnostics` das vollständige reale RI-Diagnoseobjekt, `elapsed_seconds`
endliche nichtnegative Zahl/null, `error` Text/null, `exit_code` Integer 0..255,
`reached` Reached/null, `output_files` vollständiges Inventar relativ zu output,
`remaining` Liste eigener Restpfade. Native Objekte behalten ihre eigenen
geschlossenen Verträge; BA-B führt keine zweite vereinfachte Fachautorität ein.
Unbekannte Crashzeit bleibt null. Native `planned,stored,registered,adopted,no-op`,
Blockade, vollständiger Rollback und offener Recoveryfall bleiben unterscheidbar.

### 8.5 Stopp, Crash und drei getrennte Resumewege

Jobs laufen strikt in Planreihenfolge. Der erste ungeklärte Eingang, Fachfehler,
Abbruch, Teil-Store, fremde Bytekonflikt oder Ledger-/Checkpointfehler stoppt vor
jedem folgenden Writer. Die vorhandene gemeinsame Erkennung erfasst sowohl
`content/.registration-pending.json` als auch das vom nativen gemeinsamen
Publikationsreader erkannte Journalstaging.
Der vollständig erfolgreiche Präfix bleibt erhalten. Automatischer nativer
Rollback innerhalb des laufenden Einzelaufrufs bleibt erlaubt; danach offene
Recovery wird niemals im Runner gestartet. Erst ausdrücklich separat autorisierte
native Recovery, dann frisches Resume. Kein Locklöschen als Reparatur.

1. Register publiziert, Result noch nicht gebucht: erhaltenen vollständigen Export
   byteprüfen, frisches natives `registration(apply=False)` mit Ergebnis
   `no-op,registered=true,changes=[]` bestätigt den eigenen Abschluss. Kein
   mutierender Wiederholungsaufruf zur Diagnose. Bei nachgewiesenem vollständigem
   Rollback darf erst ein ausdrückliches Resume und verbleibende Erlaubnis wieder
   frisch planen/apply aufrufen; kein automatischer Retry im selben Lauf.
2. Hintergrund publiziert, Result noch nicht gebucht: den unveränderten gebuchten
   aktuellen Editorplan verwenden, **kein neuer Plan**.
   `catalog_background_change.adopt(..., no_op_only=True)` prüft die tatsächlich
   benötigten `reads` und die beiden vorbereiteten Änderungsseiten nach
   [PE](PUZZLE_EDITOR.md#13-pe-edit2-gezielte-pflege-statt-vollbestandsprüfung).
   Nur der exakt erreichte eigene Zielstand bestätigt `no-op`; der vollständig
   erhaltene alte Stand bestätigt `rollback-confirmed`. Fremde oder gemischte
   Bytes stoppen. Dieser lesende Pfad führt keine Mutation aus und spielt keine
   alten Bilder zurück. Fehlender Plan oder unbekannter Stand braucht Diagnose.
   Nach separat erfolgter Recovery darf ein ausdrückliches Resume den gebundenen
   Altstand bestätigen. `rollback-confirmed` ist kein Erfolg; erst dann darf
   dieselbe Wiederaufnahme eine verbleibende Plan-/Adopterlaubnis verwenden.
   Keine neue Herkunfts-/Namespaceprüfung und kein Mutationsfallback.
3. Gebuchter Erfolg, danach weitere Erfolge: alten Bildplan nicht mehr aufrufen.
   Für jeden Job wird vorher eine eigene endliche Abgleicherlaubnis reserviert.
   `integration_batch_operations.reached` liest die Runtime v9, Kategorien und das flache ID-Inventar
   und ausschließlich die ausgewählte Lieferung über `current_registration.Snapshot`.
   Aktueller Einzelrecord, Runtimezeile und jobbezogene Livebytes müssen exakt zur gebuchten
   `reached`-Bindung passen. Keine Vollkatalogaufnahme, Produktionsarchivprüfung
   oder Wiederherstellung alter Bildpläne. Dieser `reconciled`-Abgleich ist kein
   gelockerter nativer Bild-No-op.

Nach neu ausgeführten Fachaufrufen bestätigt ein abschließender lesender Abgleich
alle erreichten Jobs jeweils anhand ihrer frisch geprüften aktuellen Lieferung.
Auch dafür je Job eine vorher dauerhaft gebuchte endliche `reconcile`-Erlaubnis;
keine automatische Aufstockung. Ein reines Resume einer bereits vollständig
gebuchten Auswahl verwendet nur seinen bereits beschriebenen Abgleich. Das
Ergebnis ist eine aktuelle geprüfte Momentaufnahme, keine atomare Zusicherung
gegen erst später schreibende fremde native Prozesse.

Nur aktuell vollständig bestätigte eigene Ziele werden übersprungen. Historischer
Erfolg bleibt `historical_completed=true`, auch wenn heute `current_verified=false`
und `status=stale`. Fremder/abweichender/retirierter Stand stoppt ohne Rekonstruktion.
Verbrauchte Versuche bleiben bei Crash, Umbenennung und neuer Planrevision verbraucht.
Separate Resumeprüfungen zählen `reconcile`. Keine automatische Erhöhung oder
unendliche Wiederholung. Ein gebuchtes P6 wird durch späteren Berichtfehler nicht
als fachlicher Rollback ausgegeben; Originalresult/Journalzustand bleiben sichtbar.

Eine ungebuchte Exportausgabe besitzt keine Wiederverwendungsautorität und wird
niemals für Registrierung konsumiert. Ihre Bytes bleiben erhalten. Ausschließlich
ein ausdrücklich gestartetes Resume darf mit einer verbleibenden bereits
gebundenen Exporterlaubnis einen neuen lokalen Exportversuch in einem neuen
Versuchspfad aus den erneut gebundenen Originalen ausführen. Erst dessen echtes
Fachresultat und vollständig gebuchtes Inventar dürfen zur Registrierung führen.
Ohne verbleibende Erlaubnis Stopp; kein Retry im ursprünglichen Lauf und kein
Neuaufbau allein wegen eines anderen Git-Heads.

### 8.6 Ergebnisse, Nachweise und Lebenszyklus

Jobstatus exakt `pending,running,completed,waiting_input,waiting_human,blocked,
failed,aborted,interrupted,stale,recovery_required`. `historical_completed` und
`current_verified` sind echte Bool, `attempt` Integer 1..4096/null, `reason` und
`next_step` Text/null, `reached` Reached/null. Checkpoint-/Report-Gesamtstatus und
Exit: `completed/0,invalid_input/2,incomplete/3,aborted/4,technical_error/5`.
Completed erfordert jeden Job historisch erfolgreich und aktuell bestätigt.
Report führt vollständige Attempts, ursprüngliche Fachresultate/Exitcodes,
Bindings und aktuelle Journalreste. Fresh ist bei ausgeführtem Lauf true,
historischem status false. Reine Statuslektüre erneuert keine Zielaussage und
führt ohne neue Prüfung `incomplete/3` mit erhaltenem historischem Einzelabschluss.

Reportzeiten sind endliche nichtnegative Zahlen/null. `execution_seconds` summiert
bekannte Einzelaufrufe außer reconcile; `reconciliation_seconds` nur Abgleiche.
Bei unbekanntem enthaltenem Crashintervall ist die jeweilige Summe und die
Gesamtlaufzeit null. Inklusive RI-Phasen werden nicht zusätzlich addiert.
`waiting_seconds,human_seconds` bleiben ohne Messung null. Kein behaupteter
Zeitgewinn und keine Inhalts-/Mainfreigabe durch completed.

Kleine synthetische BA-B-Regressionen prüfen aktuelle Register-/Editorinputs,
Auftragsbindung, Journal-/Stagingstopp, Crashgrenzen, erhaltene Erfolgspräfixe und
lesenden Resume. Konkrete CI-Auswahl und Prüfumfang folgen dem aktuellen
CI-Vertrag; der Runner begründet keinen zusätzlichen Algorithmus-/Bild- oder
Runtimeprüfauftrag.

Die einmalige BA-B-T01-Probe, ihre sechs Textoriginale und gegebenenfalls
Nachfolgepläne sind in [Issue #491](https://github.com/venomenon328/picross/issues/491)
und der [gebundenen Nachweiszuordnung](https://github.com/venomenon328/picross/blob/6fe91a08a4d073547df43c6aebbe8ead4c45ae0f/docs/PRODUCTION_BATCH.md#86-ergebnisse-nachweise-und-lebenszyklus)
auffindbar. Temporäre Reviewrefs und deren damalige Fristen sind keine aktive
Runnerkonfiguration und erteilen keinen Merge- oder Gesamtabschlussauftrag.

## PW-PERF-D · Snapshotverbrauch

Die geschlossene Quellenmenge für neue Authoringarbeit und die getrennte
Lesbarkeit gespeicherter Phasensnapshots definiert ausschließlich
[PW-B](PW_B_CONTRACT.md#pw-perf-d--regelquellen-und-snapshotgeneration).
BA-B konsumiert für Erstregistrierung ausschließlich den aktuellen finalen
Input nach [ZA-1](../production/ZA1_ADAPTER.md) und den aktuellen [RI-Vertrag](../production/PUZZLE_INTEGRATION.md).
Bild-, Raster-, Metadaten- und Hintergrundänderungen bleiben eigene Operationen
nach [PE](PUZZLE_EDITOR.md#13-pe-edit2-gezielte-pflege-statt-vollbestandsprüfung).
Historische Formbeispiele erteilen keine aktuelle Schreibbefugnis.

## Katalogprofile für Abschlussbilder

Die Toolbindung enthält resvg_py und die eingebettete resvg-Version. Der erreichte Zustand bindet die aktuelle Revealquelle und beide PNGs. Resume prüft die vollständige Lieferung erneut. Ältere versiegelte Jobs benötigen ihren zugehörigen Werkzeugstand.
