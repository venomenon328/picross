# Arbeitskarte Schritt 5 · Abschluss und Integration

Lesen: [gemeinsame Regeln](GEMEINSAM.md) und diese Karte. Keine Bildnorm. Referenz: [Schritt 5](../authoring/PUZZLE_AUTHORING_STEP_5.md).

## Ziel

Die abgenommene Kombination (Reveal, Raster, Hintergrund oder `none`/`standard`) als genau ein neues Rätsel auf `main` integrieren und die Arbeitsgeneration abbauen.

## Voraussetzungen

- Vollständige aktuelle Raster- und Hintergrundbereitschaft und die tatsächliche Endabnahme der konkreten Kombination. Fehlende Sichtungen gehören in ihre Phase zurück; fehlende Entscheidungen nie technisch erzeugen.
- Gültige Entscheidungen und Befundannahmen übernehmen, nicht erneut verlangen. Neue zulässige Befunde dürfen mit der Endentscheidung angenommen werden.
- Merge nur mit passender ausdrücklicher oder bedingter Freigabe. Ein ausdrücklicher Draftumfang bleibt Draft.

## Ablauf

- **ChatGPT:** `step5` über [PW_REMOTE](../../tools/PW_REMOTE.md) mit den gebundenen Entscheidungen. Der Worker bestätigt Completion und Produktref. Das Fortsetzungs-ZIP öffnen, den Draft-PR per Connector anlegen und die CI prüfen.
- **Codex:** vor der ersten Benutzung [RI](../PUZZLE_INTEGRATION.md), den aktuellen Eingang in [ZA-1](../ZA1_ADAPTER.md) und die CLI-Anleitung lesen. Sauberer Branch `content/integrate-<id>` von aktuellem `main`, Publisher-Preflight, dann `prepare-integration`, `target_adapter plan`, `target_adapter register` und den `projector` (Befehle: [Schritt 5 §8](../authoring/PUZZLE_AUTHORING_STEP_5.md#8-abgenommenes-ergebnis-ins-spiel-integrieren)). Nach Register Diff und Lieferbytes prüfen und committen. Den Record mit `tools.work_publish publish` sichern und den Produktcommit mit `tools.publish_git` veröffentlichen.
- **CI-Plan:** `production-ci-plan/v1` mit `modules=[]` ([Produktionsplan](../../ci/CI_WORKFLOW_V2.md#production-plan)); kein Windowsbau, keine rätselspezifischen Tests.
- **Review:** den vollständigen PR-Diff selbst prüfen und an Head und Basis binden. Kein GitHub- oder Copilot-Zweitreview anfordern, keine PR-Inhalte weitergeben. Nur eine konkret beauftragte Zweitprüfung ist Vor-Merge-Gate. Der Produkt-PR trägt Liefer-, Endabnahme-, Selbstreview- und CI-Belege.
- **Merge:**
  1. Unmittelbar vorher Head, Basis, Pflichtchecks (`docs`, `ci-required` und tatsächlich verlangte weitere), Konfliktfreiheit, Endabnahme und Befugnis bestätigen, außerdem die erreichbaren Schutzregeln. Schutzregeln einhalten und unverändert lassen.
  2. Squash-Merge ausführen und `main` erst am zurückgelesenen Mergecommit melden.
  3. Bei `dirty` oder Schutzsperre stoppen und die konkrete Meldung angeben.

## Abschluss (§9)

1. Die gemergte Lieferung mit dem bestätigten Maincommit vergleichen: `content/puzzles/<id>.json`, die Runtimezeile und die gewählten Definition-, Bild- und Noticebytes.
2. Retirement ausführen: `python -m tools.work_publish retire <id> --expected <SHA>` (die nach Completion veröffentlichte Arbeits-SHA der eigenen Generation) (ChatGPT: separater Retirement-Aufruf). Das Fehlen von Arbeitsbranch, Arbeitsrelease und Tag zurücklesen.
3. Mainstand und Retirement-Ergebnis im Produkt-PR kommentieren. Offene Reste mit Generation und Wiederholungsbefehl melden. Der gemergte Integrationsbranch bleibt bestehen.

## Nur bei Bedarf lesen

- Mainfortschritt nach einem bestätigten Doppelpush: [Recoveryrequest](../../tools/PW_REMOTE.md#continuing-a-published-step-5-delivery-on-current-main).
- Publikationsfehler: [Diagnose](../../tools/PW_REMOTE.md#approved-publication-failure-handling).

Für Aufträge mit `info` vor der Endabnahme Motivbezug, vollständigen Text und Quellen nach [Redaktionsregeln](../../tools/MOTIF_INFO.md) prüfen. Die tatsächliche Erklärung aus dem Auftrag in final übernehmen. Bei Abweichung anhalten. Nach Registrierung das v2-Paar mit Auswahl, Zielbild und deutscher Sprachzeile vergleichen. Belege bleiben intern.
