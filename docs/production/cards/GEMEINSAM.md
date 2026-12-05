# Arbeitskarten: gemeinsame Regeln

Gilt für jede Phasenkarte (Authoring 0.8.0, [#1054](https://github.com/venomenon328/picross/issues/1054)). Die Karten sind der Lesepfad der Produktion. Die Langdokumente ([Authoring](../authoring/PUZZLE_AUTHORING.md), Phasendateien, [Qualität](../PUZZLE_QUALITY.md)) bleiben die normative Referenz. Sie werden nur an den in der Karte genannten Auslösern gelesen. Widerspricht eine Karte einem Langdokument, gilt das Langdokument; der Widerspruch ist zu melden.

## Befugnis und Bindung

- Nur der tatsächliche Auftrag und echte Erklärungen des Eigentümers entscheiden. Empfehlung, Klick, Kopieren, Schweigen oder ein Korrekturwunsch sind keine Wahl. Eine Wahl bindet die konkrete Kandidaten-ID und die unveränderten Bytes.
- Den Ausführungsweg nennt der Auftrag: [PW_REMOTE](../../tools/PW_REMOTE.md) (ChatGPT, Schritt 3/5), [PW_IMPORT](../../tools/PW_IMPORT.md) (ChatGPT-Bildeingang) oder [PW-LOCAL](../../tools/PRODUCTION_GIT_WORKSPACE.md) (Codex). Dort nur die genannten Abschnitte lesen.
- Ein Job hat genau einen aktuellen Record. Builder und Reader prüfen Form, Bindungen, Proof und Phase; ihre Fehlermeldung nennt, was fehlt. Felder und Grenzen nie erraten.
- Keine Modell-, Reasoning- oder Eigenumsetzungsempfehlung. Keine Prompts, Seeds, Versuchs- oder Korrekturhistorie aufbewahren. Fehlende Fähigkeiten (z. B. Bildgenerierung) als Blocker melden, nicht ersetzen.

## Prüfen und urteilen

- Jedes fällige Kriterium erhält ein Einzelurteil `erfüllt`, `Warnung`, `nicht erfüllt` oder `nicht geprüft` mit Begründung, Methode und Prüfer. Ein Score, Solvererfolg oder Hash ersetzt kein Sichturteil.
- Gespeicherte Originale direkt ansehen, Abschlussbilder groß und klein, bei Bedarf auf neutralem Grund. Keine Buchmontage, kein Probespiel, kein Spielstart.
- Gültige Urteile und Nachweise für unveränderte Inhalte wiederverwenden. Kein vorsorgliches Replay.
- **Befunde (PW-FIND):** Der Eigentümer darf konkrete redaktionelle Befunde zusammen mit der Wahl annehmen. Das negative Urteil bleibt sichtbar. Nicht annehmbar sind harte Voraussetzungen (H-01–H-07), Abschlussbild-Kernanforderungen, Hintergrund-Transparenz und Randabschluss. Bei konkreter Annahme [Qualität §6.1](../PUZZLE_QUALITY.md#61-pw-find--befundentscheidungen-in-allen-phasen) lesen.

## Korrektur und Budget

- Mangelhafte Einzelkandidaten vor der Vorlage gezielt korrigieren oder neu erzeugen. Nach der Vorlage nur die gewählte Darstellung korrigieren.
- Nach zwei erfolglosen Bildkorrekturrunden Ursache und geänderten Plan vorlegen. Budgets zählen kumulativ über Namen, Ordner und Wiederaufnahme.
- Bei geänderten Bytes nur Abhängiges neu prüfen ([Änderungstabelle](../authoring/PUZZLE_AUTHORING_STEP_3.md#44-reparaturen-und-änderungen)).
- Ausgeschiedene Alternativen nach der tatsächlichen Wahl entfernen; der Publisher erledigt das mit der Wahl.

## Übergabe im Chat

Erreichte Phase und Zustand, feste Quelle (Arbeitscommit), ausgeführte Prüfungen, tatsächliche Abweichungen, offene Entscheidungen, Befunde und Blocker, nächster Schritt. Echte Bild- und Dateilinks und stabile Angebots-IDs. Keine Entwicklungs-HANDOFF-JSON.
