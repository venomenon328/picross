# Arbeitskarte Schritt 4 · Kontextzeichnungen

Lesen: [gemeinsame Regeln](GEMEINSAM.md), diese Karte und die Bildnorm [BACKGROUND](../images/BACKGROUND.md). Referenz: [Schritt 4](../authoring/PUZZLE_AUTHORING_STEP_4.md).

## Ziel

Drei qualifizierte Kontextzeichnungen (Original und fertige Ableitung) zur Wahl, alternativ ausdrücklich `none`/`standard`. Endzustand `background_review`.

## Ablauf

1. Voraussetzung: tatsächliche Wahl eines qualifizierten Rasters. Wurde ein zertifiziertes Angebot ohne Urteile gewählt, zuerst [Karte 3, Punkt 4](SCHRITT_3.md#ablauf): Urteile per `assessment`, dann `select`.
2. Kontextbriefing mit Maßen und Seitenverhältnis des gewählten Rasters (HG-07) schreiben.
3. Drei inhaltlich **und** in der Raumnutzung unterschiedliche echte Originale erzeugen (HG-09). Format exakt 3:1 (Breite = 3 × Höhe), Profil `picross-background-png2304x768-v1`. Nur eine dokumentierte Eigentümervorgabe ändert die Zahl; fehlende Bilder sind kein `none`.
4. Originale speichern, Maße aus den Bytes lesen, urteilen.
5. Vor der ersten Ableitung [Hintergrundtechnik HG31, §3 und §4](../PUZZLE_BACKGROUNDS.md#hg31-two-closed-image-profiles) lesen. Jedes Original mit dem Profil ableiten:
   - ChatGPT: `step4.input.prepare` mit den Kandidaten-IDs; mit `pw-remote-v2` per `delivery` je ID `background` und `prepared` mitbestellen.
   - Codex: `current_tools background`.
   - Die fertige PNG öffnen und erneut urteilen; beide Sichtungen in den Record (ChatGPT: `step4.input.assessment`).
6. Bei Normverstoß Format oder Komposition im laufenden Auftrag korrigieren, innerhalb des Bildkorrekturbudgets. Formatheilung nur nach Bildnorm.
7. Jede fertige PNG einzeln als Auswahlangebot veröffentlichen; Original erreichbar halten. Zulässige offene Befunde mit der Wahl zur Entscheidung stellen.

## Unabdingbar (nicht annehmbar)

- **H-07 Randabschluss:** alle vier Kanten von Original und fertiger PNG gegen HG-06 prüfen.
- **Echte Transparenz** aller nicht gezeichneten Flächen, auch freier Objektinnenflächen (HG-04). Eine helle Grundfüllung ist Q-HG04 `transparent-space`, `nicht erfüllt`.
- Kontextgrenze HG-01: kein Rätselsubjekt, keine Lösung, kein Motivname.
- Keine technischen Kompositionsmanipulationen (HG-05). Rechte geklärt.

## Urteile je Kandidat (Original und fertige PNG)

| ID | Prüfen |
| --- | --- |
| Q-HG01 | Kontext statt Rätselsubjekt, gegen Briefing, Abschlussbild und geschützte Merkmale |
| Q-HG02 | Beiläufige helle Graphitskizze, sichtbare Hand in Strich, Schraffur, Imperfektionen |
| Q-HG03 | Luftige Gesamtkomposition, Seitengewichtung, Höhenverlauf der Mitte (HG-07-Regeln); HG-09 am gesamten Angebot |
| Q-HG04 | Transparenz und saubere Striche auf einem nichtweißen neutralen Prüfgrund; Alpha-Zählungen genügen nicht |

Annehmbar sind nur redaktionelle Teilabweichungen (Strichstärke, Luftigkeit, Strich-/Saumqualität), nie H-07.

## Übergabe

`background_review` zur Wahl, Korrektur oder ausdrücklichem `none`/`standard`. Die Wahl darf mit der Endabnahme im Schlussauftrag zusammenfallen; ChatGPT bindet sie im `step5`-Input `background`.
