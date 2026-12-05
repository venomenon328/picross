# Schritt 4: Kontextzeichnungen

**Version 0.8.0 · Dokumentrevision 13 · 05.12.2026 · PROD-SPEED-C**

Einstieg: [Arbeitskarte 4](../cards/SCHRITT_4.md). Dieses Dokument ist die
normative Referenz der Phase; es wird an den Auslösern der Karte gelesen. Zusätzlich:
[Qualität](../PUZZLE_QUALITY.md) §2/§9.1 und H-07 aus §4;
[Hintergrundtechnik](../PUZZLE_BACKGROUNDS.md) HG31 und §3 vor
Auswahlvorlage/Entscheidung; §4 vor tatsächlicher Ableitung/Prüfung.
Sicherung, Wiederaufnahme und Abschlussausgabe: Kern §§6–7.

### 6.3 Hintergrundarbeit in Schritt 4

Ein bestätigtes [Remote-`select`](../../tools/PW_REMOTE.md#step-3-on-the-published-candidate)
sichert die konkrete Rasterwahl und eröffnet `background_review`. Mit diesem Record
beginnt das Kontextbriefing. Die vorhandenen Raster- und Revealentscheidungen gelten weiter.

Für jedes Angebot die fälligen Urteile einschließlich H-07 an Original und fertige HP-W2-Ableitung binden. Die [Remote-Ergebniszustellung](../../tools/PW_REMOTE.md#reviewing-originals-in-chatgpt) liefert beide Ansichten. Liegen für dasselbe Original, Profil und dieselben Ausgabebytes bereits gültige Sichturteile vor, mit der Auswahl fortfahren.

1. Voraussetzung: tatsächliche Wahl eines vollständig qualifizierten Rasters.
   Danach Kontextbriefing und drei inhaltlich und in der Raumnutzung
   unterschiedliche echte ImageGen-Originale nach HG-09 erzeugen. Das Briefing
   nennt Maße und Seitenverhältnis des gewählten Rasters für die Raumnutzung
   nach HG-07. Reine Format-/Auflösungsvarianten zählen nicht mehrfach. Nur eine dokumentierte Eigentümervorgabe ändert die anfängliche
   Bildzahl oder erlaubt frühen Kandidatenverzicht; fehlende Bilder sind kein none.
2. Originale speichern; Q-HG01–Q-HG04 und H-07 nach dem Qualitätsvertrag tatsächlich
   prüfen. Maße aus den PNG-Bytes lesen; Prompt und Vorschau ersetzen dies nicht.
   Vor einer qualifizierten Auswahlvorlage nötige Korrekturen nach §6.3.1 ausführen.
3. Jedes vorgesehene Original mit dem vereinbarten HG31-Profil vorbereiten.
   Die fertige PNG-Datei speichern, öffnen und nach Q-HG01–04 und H-07 beurteilen.
   Originalhash, Profil, Ausgabehash, Rechte und beide Sichtungen im aktuellen PW-Record sichern.
4. Jede fertige PNG-Datei einzeln als Auswahlbild vorlegen. Das Original bleibt
   als solches erreichbar. Zulässige offene Befunde mit der Wahl zur Entscheidung
   stellen. Nach der Wahl ausschließlich die benötigten Dateien behalten. Bei
   ausdrücklichem `none` oder `standard` entfällt die Lieferung eines eigenen Bildes.
5. Eine offene Hintergrundwahl darf mit tatsächlicher Endabnahme im passend
   beauftragten Schlussauftrag erfolgen. Eine eindeutige gültige Wahl derselben
   unveränderten Datei nicht erneut verlangen. Die Schlussübersicht bezeichnet
   die konkrete unveränderte Kombination.

Keine Kandidaten-Testintegration, Buchvorschau oder zusätzliche persönliche
Buchabnahme. Rechte, Sichturteile, technische Befunde und menschliche Entscheidung
bleiben eigenständige Nachweise. Die bedarfsweise Rasterangebotszahl ändert die
Hintergrundkandidatenzahl nicht.

#### 6.3.1 Formatkorrektur vor der Bildwahl

- Bei Verletzung der [Bildnorm](../images/BACKGROUND.md) die nötige
  Format-/Kompositionskorrektur im laufenden Auftrag ohne weitere Rückfrage
  innerhalb des bestehenden Bildkorrekturbudgets herstellen. Bei Bedarf eine
  passende vollständige Komposition neu erzeugen; erlaubte und ausgeschlossene
  Gestaltung beziehungsweise Formatheilung stehen ausschließlich in der Bildnorm.
- Nur die aktuell benötigten Angebote sichern. Ersetzte oder verworfene
  Fassungen nach ihrer letzten aktuellen Nutzung entfernen; keine Korrekturhistorie.
- Geänderte kreative Bytes zur normalen tatsächlichen Bildwahl vorlegen;
  frühere Freigaben nicht übertragen. Unveränderte deterministische Ableitung
  und bytegleicher Transport benötigen keine neue kreative Entscheidung.
- Nach zwei erfolglosen Bildkorrekturrunden gilt der gemeinsame Korrekturhalt
  im Kern. Keine Serienversuche zum Erraten einer Generatorgrenze;
  nicht exponierte Modell-/Seed-/Backendparameter bleiben unbekannt.
- Aktive Bestandsbilder bleiben bis zur tatsächlich gewählten und integrierten
  Ersetzung unter ihrem bestehenden Profil bytegleich. Unveränderte Raster-,
  Proof- und Schwierigkeitsbindungen erhalten.

Übergabe: `background_review` zur Wahl/Korrektur oder ausdrücklichem `none`.
`content_ready` erst bei vollständiger Hintergrundbereitschaft; kein Spieleinbau.

### PW-FIND · Annahme und Kontextwahl

Für aktuelle Befundentscheidungen gilt der Weg nach
[Kern §6.3](PUZZLE_AUTHORING.md#63-pw-find--phasenübergreifende-befundentscheidungen):
Zulässige konkrete Hintergrundabweichungen können mit Original-/Profilwahl und
beauftragter Schlussvorbereitung angenommen werden. Die unabdingbaren Teilregeln
aus [Qualität §6.1](../PUZZLE_QUALITY.md#61-pw-find--befundentscheidungen-in-allen-phasen)
bleiben bestehen. `none` verlangt den ausdrücklichen Verzicht, `standard` die
ausdrückliche Wahl des Standardhintergrunds.
Übernommene Befundannahmen wählen keine geänderten kreativen Bytes und bestätigen
keine geänderte technische Ableitung. Noch nicht fällige Hintergrundentscheidungen
sperren keine frühere Produktionsphase.
