# Rules package changes

## 0.3.5 — 2026-12-18

Picross #1178: the owner decides to cut larger development packages. WORKFLOW
§4 sizes a package as large as one reviewable end state allows; the
preparation status `investigate / cut smaller` becomes `investigate / recut`.
MODEL_SELECTION's order of decisions bundles the steps of one feature and
names the concrete reasons for a split. WORKFLOW §4 drops its duplicate of the
§7 rule that only a complete scope closes an issue. Authority, review, handoff
format and CI selection are unchanged.

## 0.3.4 — 2026-12-13

Picross #1155: update the catalog for GPT-6.3 Astra and make each pending
package's model/effort assessment dynamic, with fresh official research when
material. Astra Medium is the provisional quality-oriented normal-development
starting point, Sol High the established alternative; neither is mandatory.
Update owner-only production guidance without a fixed escalation threshold.
Production-agent exclusions, handoff format and merge authority are unchanged.

## 0.3.3 — 2026-12-05

Picross #1054: the MODEL_SELECTION catalog lists GPT-6.2 Astra and Sol
(checked 2026-12-05) with official positioning, relative cost and
availability, and separates development starting points from the owner's
starting points for puzzle production. Production agents still give no
recommendation. No other rule changes.

## 0.3.2 — 2026-12-04

Picross #1033: the CI_CONTRACT redirect is removed. Its last inbound links
now point directly to `docs/ci/CI_WORKFLOW_V2.md`. No rule changes.

## 0.3.1 — 2026-12-04

Picross #1020: the development sheet v3.0 merges its 19 templates into 12.
HANDOFF's template table follows the new names; fields, schema and import
rules are unchanged.

## 0.3.0 — 2026-12-04

Picross #1020 consolidates the local fork in English and removes duplicated
and historical text. The CI test lifecycle, artifact and reviewer delivery
rules move from CI_CONTRACT to `docs/ci/CI_WORKFLOW_V2.md` (CI_CONTRACT stays
as a redirect until Phase 5). MODEL_CATALOG merges into MODEL_SELECTION. The fork links
project sources directly and is no longer kept portable. Rules in force are
unchanged in meaning; the handoff schema and example are unchanged.

## 0.2.0-rc.8 — 2026-12-03

Picross #987 erlaubt den vollständig geprüften, serverseitig nicht
erzwungenen Fast-Forward eigener normaler Entwicklungsbranches über den
lokalen Git-Publikationsvertrag. Exakte atomare Leases für andere
Refmutationen und gekoppelte oder sensible Publikationen bleiben erforderlich.
Keine Änderung zentraler Regeln.

## 0.2.0-rc.7 — 2026-11-22

Picross #824 bevorzugt in ChatGPT den verbundenen GitHub-Connector und bindet
die Veröffentlichung an die unterstützten Wege des lokalen Git-Publikationsvertrags.
Die Ausführungsentscheidung bewertet Connector und lokale CLI getrennt.

## 0.2.0-rc.6 — 2026-11-06

Picross #529 bindet einen Umsetzungsauftrag nach Eigentümerfeedback an die
veröffentlichte Paketentscheidung, auch bei einem Nachtrag im selben PR.
Die Vorbereitung liest die publizierten Kennungen mit Bedeutung und
Zuständigkeit zurück. Technische Nachweise und unabhängige Abnahmen haben im
Sheet getrennte Aufträge.

## 0.2.0-rc.5 — 2026-11-06

Picross #529 ergänzt die Vorbereitung eigener Änderungswünsche nach einem
Review. Issue/Paket hält die Entscheidung fest, der PR ihren Bezug zum bisherigen
Stand. Der Abschluss erklärt Ergebnis und nächsten Schritt vor der vollständigen
v1-Übergabe. Das Sheet hilft beim Korrigieren fehlerhafter Antworten.

## 0.2.0-rc.4 — 2026-11-06

Picross #525 trennt die vollständige v1-Abschlussantwort von den kurzen
Folgeaufträgen. Arbeitsbranch und Zielbranch haben getrennte Rollen. Ein
Lieferkommentar bindet benötigte Revieworiginale an den geprüften Produkt-Head
und an einen für den Reviewer erreichbaren, befristeten Ablageort.

## 0.2.0-rc.3 — 2026-11-06

Lokale Weiterentwicklung für Picross #521, kein zentraler Release.
HANDOFF samt Schema als verbindliche Repoquelle präzisiert; Sheet-Prompts
transportieren Auftragsdaten und Freigaben statt Formatvordruck und Dauerregeln.
Fehlende Vertragsquellen werden nicht durch einen Promptfallback ersetzt.
Persönliche Abnahme und deaktivierte Abschlussbereinigung im zuständigen
Verfahrensvertrag konkretisiert. Übergabeformat v1 und seine Feldstruktur bleiben
unverändert; bestehende Plausibilitätsprüfungen sind vollständig benannt.

## 0.2.0-rc.2 — 2026-11-05

Lokale Konsolidierung im selben beauftragten Picross-Fork (#517), kein zentraler Release.
Auswahl von CI-Modulen und weiterhin verbindliche Akzeptanzkriterien getrennt;
verbundene Review-/Korrekturaufträge ausdrücklich von reinem Review abgegrenzt.
Sheet-JSON statt parallelem Codex-Prompt in die Ausgaberegel integriert.
Modellkatalog anhand aktueller offizieller Quellen datiert aktualisiert.
Reine Dokumente und reine Inhaltsproduktion ausdrücklich vom Player-Build ausgenommen;
Picross setzt die Ausnahme diffgebunden auch im Main-Nachlauf um.

## 0.2.0-rc.1 — 2026-11-05

Ausdrücklich beauftragter lokaler Picross-Fork (#517), kein zentraler Release.
Generischer modularer CI-/Test-/Artefaktlebenszyklus, Arbeitswurzel und Bereinigung,
versioniertes JSON-Handoff und überarbeitetes Review mit bedingter Mergefreigabe.
Picross-Ausführung steht außerhalb dieses Pakets im Projektprofil/CI_WORKFLOW_V2.


## 0.1.0-rc.2 – 2026-09-09

Überarbeiteter Abnahmekandidat nach der inhaltlichen Rückmeldung zur Modellwahl; weiterhin kein Release oder automatischer Rollout.

- Ergebnisqualität neben Zuverlässigkeit und Gesamtkosten als eigenständiges Auswahlkriterium verankert. Qualitätsgewinne können Mehrkosten auch ohne eingesparte Korrekturschleifen rechtfertigen.
- High ersetzt Medium als Standard-Reasoning. Absenkungen benötigen eine konkrete aufgabenbezogene Begründung ohne erwartbaren relevanten Qualitätsverlust.
- Redaktionelle/kuratorische Qualität von rein mechanischen Textänderungen abgegrenzt. Modellklassen und höhere Reasoning-Stufen sind keine starren Obergrenzen für kleine oder nichttechnische Aufgaben.
- Erwarteten Qualitätsnutzen auch beim bevorzugten Ausführungsweg berücksichtigen; reine Umsetzbarkeit erzwingt keine Eigenumsetzung.
- Modellkatalog, Strukturbegründung und fünf zusätzliche inhaltliche Abnahmeszenarien abgestimmt. Der inhaltlich akzeptierte Workflow, die Empfehlungstrigger und die Befugnis-/Mergegrenzen bleiben unverändert.

## 0.1.0-rc.1 – 2026-09-09

Erster Abnahmekandidat; kein veröffentlichter Release und keine automatische Aktivierung in anderen Projekten.

- Zuständigkeit von Issue, Projektprofil, Workflow und PR ausdrücklich getrennt.
- Angemessene Rückfragen und Pakete, umgebungsbezogene Startprüfung sowie kurze Übergaben definiert.
- Reviewbefunde, Abnahmen, Nacharbeiten und commitgebundene Mergefreigaben getrennt.
- Modellheuristik gegenüber der bisherigen `Codex-Empfehlung.txt` vereinfacht: Paket vor Modell prüfen, Gesamtkosten bis zur Abnahme betrachten, bevorzugten Ausführungsweg nennen.
- Aktuelle Modellnamen und Bezeichnungen in einen datierten Katalog ausgelagert.
- Im Aufbau-Review präzisiert: neue Ideen setzen kein vorhandenes Issue voraus; Schutz vor direkten Zielbranchänderungen gilt auch ohne technische GitHub-Erzwingung.

Die erste Fassung ersetzt bestehende Projektanweisungen erst nach deren expliziter, widerspruchsfreier Migration. Herkunftscommit und Übernahmeentscheidung werden im Zielrepository dokumentiert, nicht durch diese Versionsnummer allein bewiesen.

