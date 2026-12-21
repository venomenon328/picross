# Arbeitskarte Schritt 1 · Abschlussbilder

Lesen: [gemeinsame Regeln](GEMEINSAM.md), diese Karte und die Bildnorm [REVEAL](../images/REVEAL.md). Referenz: [Schritt 1](../authoring/PUZZLE_AUTHORING_STEP_1.md).

## Ziel

Drei klar verschiedene qualifizierte Einzelbilder zur Wahl (`reveal_review`).

Auch bei reiner Bildvorlage für neue Aufträge deutschen Motivtext recherchieren und mit internen Belegen nach [Redaktionsregeln](../../tools/MOTIF_INFO.md) als `info` liefern.

## Ablauf

1. Briefing erfassen: Hauptmotiv, unverzichtbare Merkmale, erlaubte Umgestaltung, Einschränkungen, Kategorie nach [CATEGORIES](../../game/CATEGORIES.md).
2. Ausgangsbild vor Generierung öffnen (Referenz ohne Freigabe). Name, Länge und SHA-256 prüfen, mit erstem Reveal als `input` sichern. `faithful`, nur auf ausdrücklichen Auftrag `free`.
3. Je Achse Ziel oder exaktes Maß, Modus und Farbwunsch sichern. Offenes offen lassen (kein Stopp, keine 0 oder Quadratannahme). Keine Matrix, Abstraktion oder Hinweise.
4. Drei native Einzelbilder erzeugen (Komposition, Pose, Farben variieren). Weniger nur auf Anweisung. Kontaktbogen nur als Hilfe.
5. Jedes Original groß und klein ansehen, auf neutralem Grund oder Schachbrett. Q-B01–Q-B03 urteilen.
6. Kandidaten mit Kernmangel vor der Vorlage korrigieren oder neu erzeugen. Ein unvollständiges Angebot als solches benennen.

## Kernanforderungen (nicht annehmbar)

- **Transparenter Bildgrund** (RV-03). Die Briefingzeile `Bildgrund: ausdrücklich deckend` nur auf ausdrückliche Eigentümervorgabe vor der Qualifikation setzen. Deckender Grund oder eingebackenes Schachbrett ist keine Transparenz.
- **Hand-drawn, developed illustration** ([RV-02](../images/REVEAL.md#rv-02-illustration), [PW-REVEAL-STYLE checks](https://github.com/venomenon328/picross/issues/1152#issuecomment-7713861866)). Apply its core requirement.
- Begrenzte Stilfeinheiten sind als Befund `illustration-detail` annehmbar, der Kernbefund `illustration` nicht.

## Urteile je Kandidat

| ID | Prüfen |
| --- | --- |
| Q-B01 | Motividentität, Silhouette, Perspektive, Proportionen gegen Briefing/Referenz und geschützte Merkmale; Abweichungen einzeln nennen |
| Q-B02 | Apply RV-02 large and small: what visibly shows the drawing hand, and does it survive the small view? |
| Q-B03 | Transparenz und saubere Kanten: Außenfläche, Aussparungen, Alphakanten, helle Motivteile, Szenenumgebung |

Harte Voraussetzung: gespeicherte Originalbytes mit gelesenen Maßen und geklärter Nutzungsgrundlage (H-03).

## Übergabe

`reveal_review` mit erreichbaren Originalen. Die Wahl bindet Datei, Hash und geschützte Merkmale. Eine Wahl mit Korrekturwunsch gibt keine noch nicht vorhandenen Bytes frei. Keine Abstraktion vor der Wahl.
