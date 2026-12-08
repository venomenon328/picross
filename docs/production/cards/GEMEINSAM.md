# Arbeitskarten: gemeinsame Regeln

Lesepfad der Produktion (Authoring 0.8.0, [#1054](https://github.com/venomenon328/picross/issues/1054)). [Authoring](../authoring/PUZZLE_AUTHORING.md), Phasendateien und [Qualität](../PUZZLE_QUALITY.md) bleiben normative Referenz, gelesen an den Auslösern der Karten. Bei Widerspruch gilt die Referenz; melden.

## Befugnis und Bindung

- Nur der tatsächliche Auftrag und echte Erklärungen des Eigentümers entscheiden. Empfehlung, Klick, Kopieren oder Schweigen sind keine Wahl, ein Korrekturwunsch wählt keine künftigen Bytes vorab. Eine Wahl bindet Kandidaten-ID und unveränderte Bytes.
- Ausführungsweg laut Auftrag, dort nur diese Abschnitte:
  - ChatGPT, Schritt 3–5: [PW_REMOTE](../../tools/PW_REMOTE.md), „Call and bindings“ und der Schrittabschnitt.
  - ChatGPT-Bildeingang: [PW_IMPORT](../../tools/PW_IMPORT.md) IMPORT-02/03/04/07.
  - Codex: [PW-LOCAL](../../tools/PRODUCTION_GIT_WORKSPACE.md), „Entry and resume“.
- **Codex sichert:** vor Originalabruf oder Finalizer den Publisher-Preflight; jeden Phasenstand mit `python -m tools.work_publish publish <id> --expected <SHA>` sichern ([Kern §6.2](../authoring/PUZZLE_AUTHORING.md#62-auswahl-und-wiederaufnahme)). Ungesicherte lokale Dateien sind keine Quelle.
- Ein Job, ein aktueller Record. Builder und Reader prüfen Form, Bindungen, Proof und Phase und nennen, was fehlt. Felder und Grenzen nie erraten.
- Kein direktes Schreiben auf `main`, keine fremden Änderungen, Secrets oder privaten Daten.
- Keine Prompts, Seeds, Versuchs- oder Korrekturhistorie aufbewahren. Fehlende Fähigkeiten (z. B. Bildgenerierung) als Blocker melden.

## Prüfen und urteilen

- Jedes fällige Kriterium erhält ein Einzelurteil `erfüllt`, `Warnung`, `nicht erfüllt` oder `nicht geprüft` mit Begründung, Methode und Prüfer. Vor einem harten Gate sind `Warnung` und `nicht geprüft` kein Nachweis. Score, Solvererfolg oder Hash ersetzen kein Sichturteil.
- Gespeicherte Originale direkt ansehen. Keine Buchmontage, kein Probespiel, kein Spielstart. Gültige Urteile und Nachweise unveränderter Inhalte wiederverwenden.
- **Vorlegen** heißt: im Record veröffentlichen; der Eigentümer sieht und wählt im PW. Bilder und Raster nicht im Chat ausgeben.

## Befunde (PW-FIND)

- Der Eigentümer darf konkrete redaktionelle Befunde mit der Wahl annehmen; das negative Urteil bleibt sichtbar. Eine Annahme hebt keine harte Voraussetzung (H-01–H-07), keine feste Auftrags-, Farb- oder Maßgrenze und keine geschützte Invariante auf.
- **Vor jeder Folgearbeit** die im Record gebundenen Behandlungsvorgaben (`treatment`) angenommener Befunde lesen und einhalten, nicht nur Status oder Blockerliste.
- Bei Annahme, Widerruf oder Übertragung auf einen korrigierten Nachfolger [Qualität §6.1](../PUZZLE_QUALITY.md#61-pw-find--befundentscheidungen-in-allen-phasen) lesen.

## Korrektur und Budget

- Mangelhafte Einzelkandidaten vor der Vorlage gezielt korrigieren oder neu erzeugen. Nach der Vorlage keine eigenmächtigen Korrekturen.
- **Korrekturauftrag** („Korrigieren“ im PW): Er benennt die Korrekturgrundlage, auch ein nicht gewähltes oder blockiertes Angebot, und den Änderungswunsch. Ausführen: mit neuen Originalbytes nach dem Wunsch genau diese Variante ersetzen, sichten und veröffentlichen (`image_corrections` +1). Der Wunsch geht dem bisherigen Briefing vor. Nur bei Konflikt mit festen Vorgaben oder geschützten Merkmalen vorher rückfragen; nie ohne neue Bytes mit Verweis auf das Briefing beenden.
- Nach zwei erfolglosen Bildkorrekturrunden Ursache und geänderten Plan melden. Budgets zählen kumulativ über Namen, Ordner und Wiederaufnahme.
- Bei geänderten Bytes nur Abhängiges neu prüfen ([Änderungstabelle](../authoring/PUZZLE_AUTHORING_STEP_3.md#44-reparaturen-und-änderungen)).
- Nach der tatsächlichen Wahl ausgeschiedene eigene Alternativen samt exklusiver Hilfsdateien entfernen. Unklare Eigentums- oder Referenzbindung sperrt nur diese Löschung.

## Übergabe im Chat

Knapp: Phase und Zustand, Arbeitscommit, tatsächliche Abweichungen, offene Entscheidungen, Befunde und Blocker, nächster Schritt, Angebots-IDs mit kurzer Empfehlung. Record-Daten nicht wiederholen; keine HANDOFF-JSON.
