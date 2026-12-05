# Arbeitskarte Schritt 4 · Kontextzeichnungen

Lesen: [gemeinsame Regeln](GEMEINSAM.md), diese Karte und die Bildnorm [BACKGROUND](../images/BACKGROUND.md). Referenz: [Schritt 4](../authoring/PUZZLE_AUTHORING_STEP_4.md).

## Ziel

Drei qualifizierte Kontextzeichnungen, jeweils als Original und fertige Ableitung, zur Wahl; alternativ ausdrücklich `none` oder `standard`. Endzustand `background_review`; `content_ready` erst bei vollständiger Hintergrundbereitschaft.

## Ablauf

1. Voraussetzung: tatsächliche Wahl eines qualifizierten Rasters (bestätigtes `select`).
2. Kontextbriefing schreiben. Es nennt Maße und Seitenverhältnis des gewählten Rasters für die Raumnutzung nach HG-07.
3. Drei inhaltlich **und** in der Raumnutzung unterschiedliche echte Originale erzeugen (HG-09). Format exakt 3:1 (Breite = 3 × Höhe), Profil `picross-background-png2304x768-v1`. Reine Format- oder Auflösungsvarianten zählen nicht mehrfach. Nur eine dokumentierte Eigentümervorgabe ändert die Zahl.
4. Originale speichern, Maße aus den PNG-Bytes lesen und urteilen.
5. Jedes Original mit dem Profil ableiten:
   - ChatGPT: `step4.input.prepare` mit den Kandidaten-IDs.
   - Codex: `current_tools background`.
   - Die fertige PNG öffnen und erneut urteilen. Originalhash, Profil, Ausgabehash, Rechte und beide Sichtungen gehören in den Record (ChatGPT: `step4.input.assessment`).
6. Bei Normverstoß Format oder Komposition im laufenden Auftrag korrigieren, innerhalb des Bildkorrekturbudgets. Erlaubte und verbotene Formatheilung stehen nur in der Bildnorm.
7. Jede fertige PNG einzeln als Auswahlbild vorlegen, das Original bleibt erreichbar. Zulässige offene Befunde mit der Wahl zur Entscheidung stellen.

## Unabdingbar (nicht annehmbar)

- **H-07 Randabschluss:** alle vier Kanten von Original und fertiger PNG gegen HG-06 prüfen.
- **Echte Transparenz** aller nicht gezeichneten Flächen, auch freier Objektinnenflächen (HG-04). Eine helle Grundfüllung ist Q-HG04 `transparent-space`, `nicht erfüllt`. Dichte Graphitschraffur ist kein Mangel.
- Kontextgrenze HG-01: kein Rätselsubjekt, keine Lösungssilhouette, keine Rasterkopie, kein Motivname.
- Keine technischen Kompositionsmanipulationen (HG-05). Rechte geklärt.

## Urteile je Kandidat (Original und fertige PNG)

| ID | Prüfen |
| --- | --- |
| Q-HG01 | Kontext statt Rätselsubjekt, gegen Briefing, Abschlussbild und geschützte Merkmale |
| Q-HG02 | Beiläufige, gekonnte helle Graphitskizze: sichtbare Hand in Strich, Schraffur und Imperfektionen |
| Q-HG03 | Luftige Gesamtkomposition, Seitengewichtung, Höhenverlauf der Mitte (HG-07-Regeln); HG-09 am gesamten Angebot |
| Q-HG04 | Transparenz und saubere Striche auf einem nichtweißen neutralen Prüfgrund; Alpha-Zählungen genügen nicht |
| H-07 | Randabschluss, siehe oben |

Annehmbar sind nur redaktionelle Teilabweichungen wie Strichstärke, Luftigkeit oder begrenzte Randqualität.

## Nur bei Bedarf lesen

- Technische Ableitung oder Ableitungsbefund: [Hintergrundtechnik HG31 und §4](../PUZZLE_BACKGROUNDS.md#hg31-two-closed-image-profiles).
- Bereitschaft und `accepted_deviations`: [§3.4](../PUZZLE_BACKGROUNDS.md#34-effective-state-and-reference-graph).

## Übergabe

`background_review` zur Wahl, Korrektur oder ausdrücklichem `none`/`standard`. Die Wahl darf mit der Endabnahme im Schlussauftrag zusammenfallen.
