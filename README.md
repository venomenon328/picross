# picross

Ein thematisch zusammenhängendes Nonogramm-Spiel in Entwicklung: kuratierte
Bildrätsel, präzise Mausbedienung und ein illustriertes Album.

Das reguläre Godot-Spielprojekt liegt unter [game/](game/README.md). Der integrierte
Stand lädt registrierte Rätsel aus der v9-Projektion `game/data/registry.json` und bietet
Buchpräsentation, Vollsicht, unabhängige Hinweisnavigation, Undo/Redo sowie lokale
Save-/Backup-Recovery. Der aktuelle [Projektvertrag](docs/PROJECT_PROFILE.md)
führt Entwicklungsbindungen und Fachquellen. Godot Standard 4.7.2-stable und Windows sind die aktuelle Entwicklungsbindung;
die abschließende Veröffentlichungsplattformmatrix bleibt davon getrennt.
App-Installerkanäle besitzen eigene Releaseverträge.

## Entwickeln und starten

Mit der [gebundenen Toolchain](docs/ci/TOOLCHAIN.md) im Repository-Root:

```sh
godot --headless --path game --import
godot --headless --path game --script res://tests/run_tests.gd
godot --headless --path game --script res://tests/run_tests.gd -- --suite=time
godot --path game
```

[Spiel- und Windows-Anleitung](game/README.md) beschreibt Bedienung, Speicherort
und isolierte Exportprüfung. [Werkzeuganleitung](tools/puzzle_production/README.md)
beschreibt die separate Python-/Pillow-Umgebung für Bilder und Rätselproduktion.
Automatische Prüfungen verwenden temporäre Projekte und Profile.

## Aktuelle Entwicklungsverträge

[Dokumentationsindex](docs/README.md): Themenordner, Quellenzuständigkeit und gezielte Leserouten.

- [AGENTS.md](AGENTS.md), [Workflow](docs/dev-rules/WORKFLOW.md) und
  [Projektprofil](docs/PROJECT_PROFILE.md): Einstieg, Pflichtquellen und Befugnisse.
- [Produktdefinition](docs/project/PRODUCT_DEFINITION.md) und
  [Gestaltungskonzept](docs/project/DESIGN_CONCEPT.md): beschlossene Ausrichtung und offene Entscheidungen.
- [P1-Vertrag](docs/game/PROTOTYPE_P1.md): weiterhin geltende Eingabe-, Spiel- und Saveverträge.
- [Zeichensprache](docs/game/UI_DRAWING_STYLE.md), [Zellrendering](docs/game/CELL_RENDERING.md)
  und [Rätselproduktion](docs/production/PUZZLE_PRODUCTION.md): aktuelle Fachverträge.
- [CI-Vertrag](docs/ci/CI_WORKFLOW_V2.md): Paketmodule, Pflichtgate `ci-required`, weiches Laufzeitziel und befristete Nachweise.
- [Entwicklungssheet](docs/workflow/Entwicklungsworkflow_Cheat-Sheet.html): als HTML speichern
  und lokal öffnen; Projekteinstellungen und JSON-Übergaben für den nächsten Auftrag.

## Prüfen

Python 3.11+, Standardbibliothek für den kleinen Dokument-/Paketkern:

```sh
python -m unittest discover -s tools -p 'test_ci_modular.py' -v
python tools/check_docs.py
```

Die [Package-CI](.github/workflows/ci-modular.yml) liefert das Windows-Paket außer bei reinen Dokumentenänderungen
und reiner Rätselproduktion. Sie ergänzt ausschließlich die im eigenen [Branchplan](docs/ci/CI_WORKFLOW_V2.md#package-plan) begründet gewählten Module.
Der [Paketvertrag](docs/ci/CI_WORKFLOW_V2.md) beschreibt Auswahl und Lebenszyklus;
`tools` aktiviert bei Bedarf die vollständige Werkzeugtestsuite. `ci-required`
verlangt echte erfolgreiche Prüfungen am zugeordneten Head/Test-Merge.
Technische Uploads sind standardmäßig aus, Chromium ausschließlich manuell.
Native Renderprüfung und Windows-Spielerexport ersetzen keine persönliche Mausprobe.

## Historische Nachweise

P1 bleibt als Name des ursprünglichen Vertrags und der unveränderten Appidentität
bestehen. Frühere Prüfberichte sind Nachweise ihres jeweiligen Commits.
[Archiv und Bestandsinventar](docs/history/README.md) erklärt erhaltene
Referenzen, entfernte Studienprogramme und deren Commit-/Hashbindungen.
[Regelherkunft](docs/project/DEV_RULES_ADOPTION.md) bindet die lokale Workflowkopie;
[ChatGPT-Projekteinstellungen](docs/project/CHATGPT_PROJECT_INSTRUCTIONS.md) werden durch den Nutzer eingesetzt.

