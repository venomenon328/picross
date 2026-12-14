# Arbeitskarte Schritt 1 · Abschlussbilder

Lesen: [gemeinsame Regeln](GEMEINSAM.md), diese Karte und die Bildnorm [REVEAL](../images/REVEAL.md). Referenz: [Schritt 1](../authoring/PUZZLE_AUTHORING_STEP_1.md).

## Ziel

Drei sinnvoll unterschiedliche, qualifizierte Abschlussbilder als echte Einzeldateien zur Bildwahl. Endzustand `reveal_review`.

## Ablauf

1. Briefing erfassen: Hauptmotiv, unverzichtbare Merkmale, erlaubte Umgestaltung, Einschränkungen, Kategorie nach [CATEGORIES](../../game/CATEGORIES.md).
2. Ein eigenes Ausgangsbild ist Referenz, keine freigegebene Datei. Es vor der Generierung öffnen, Name, Länge und SHA-256 prüfen und bei der ersten Reveal-Lieferung als `input`-Asset sichern. Arbeitsmodus `faithful`, außer eine freie Interpretation (`free`) ist ausdrücklich beauftragt.
3. Maßwünsche je Achse sichern: ungefähre als bevorzugte Zielwerte, exakte als feste Vorgaben. Offene Achsen bleiben offen, ohne 0 oder Quadratannahme. Modus- und Farbwünsche ebenso. Fehlende Maße blockieren diese Phase nicht. Noch keine Zellmatrix, Abstraktion oder Hinweise.
4. Mit nativer Bildgenerierung drei Varianten erzeugen (Komposition, Pose, Farbgebung variieren). Nur eine ausdrückliche Vorgabe senkt die Zahl. Jede Variante als Einzeldatei speichern; eine Kontaktübersicht ist nur Hilfe.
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
