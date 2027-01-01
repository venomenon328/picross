# PW-FLOW-D · Zwei Wege zur Bildwahl

[HTML herunterladen](PW_FLOW_D.html) (auf GitHub „Download raw file“) und lokal öffnen. **Ansichten** zeigt Übersicht und vier Phasen für beide Richtungen mit 1440 und 390 Pixeln Breite. Die dunkelblaue Leiste gehört zum Vergleich. A/B wechselt mit denselben Daten. Der schmale Rahmen begrenzt nur die Breite. Szenarien öffnen eigene Beispiele im aktuellen Bearbeitungsstand. **Reset** stellt die Startfälle wieder her.

[Auftrag](https://github.com/venomenon328/picross/issues/1520#issuecomment-8284186425) und [Zielmatrix](PW_FLOW.md#target-matrix) bestimmen den Vergleich. Er ändert den [geltenden PW-Vertrag](PRODUCTION_WORKSPACE.md) nicht. Alle Motive, IDs, Urteile, Prüfungen und Ergebnisse sind synthetisch. Die Datei enthält eigene Vektorgrafiken und Zellmuster, keine echten Zertifikate, Originale oder Produktionsaufträge. Die Simulation hält Daten nur im Tab. Neuladen verwirft Änderungen. Kein Zugriff auf Zwischenablage, Speicher, Git, Dateien oder Netzwerk.

## Vergleich

- **A · Liste.** Auf breiten Fenstern bleiben die Produktionen links, die angebotenen Bilder stehen rechts nebeneinander. Schmal öffnet „Produktionen“ die Liste. Die Pfeile wechseln direkt zum Nachbarn. Die Karten folgen untereinander.
- **B · Galerie.** Die Übersicht zeigt Bildkacheln. In der Produktion gehört die Fläche einer Variante mit direkter Auswahl über Miniaturen, schmal über IDs. „Alle anzeigen“ öffnet die Kartenansicht. Der Wechsel zu einer anderen Produktion führt über die Übersicht.
- **Beide.** Die gleiche Quelle speist Karten, Wahl, Vergleich und Großansicht. In der Diagnose liegt die Korrektur direkt an der gesperrten Revision. Ein neues Beispiel im Szenariomenü ändert keinen anderen Auftrag.

### Vergleich nach abgebrochener Korrektur

Nach Reset in B „2 · Katze 2 + 6 (v1)“ öffnen. In der Diagnose D2 korrigieren und „Zurück zur Auswahl“ wählen. Der Fokus kehrt zu „Korrigieren“ bei D2 zurück. „Mit Bild vergleichen“ über dem Einzelbild öffnet links das sichtbare D1. Über „Details“ bei D2 öffnet derselbe Vergleich D2.

Bei „Dogū · Detailprüfung negativ“ sind die Rollen vertauscht. D1 ist gesperrt, D2 ist sichtbar. In beiden Fällen zu A und zurück wechseln, den Vergleich erneut prüfen und die wählbare Alternative bis zur Bestätigung im Kontext verfolgen.

### Gleiche Aufgaben und Zählung

Je Richtung und Breite dieselben Startfälle nach Reset. Je Aktivierung, Auswahl oder ausgefülltem Feld eine Aktion. Eingaben zählen darin als Teilmenge (Text oder Zahl). Scrollen separat als Summe der vertikalen Seitenwege in CSS-Pixeln einschließlich automatischer Positionierung, ohne interne Listen und Dialoge. Kontextwechsel zählen zwischen Übersicht, Entwurf und Produktionen, Dialoge und Phasen innerhalb derselben Produktion bleiben im Kontext. Erneut verlangte identische Eingaben und unerwartete Fehler getrennt notieren. Einrichtung, Entwurfshilfen und Wartezeit ausnehmen. Die simulierten Verzögerungen sind keine Laufzeitmessungen.

| Start | Vergleichbarer Weg und Ziel |
| --- | --- |
| Übersicht | „Katze“ suchen, pz-koto öffnen. Alternativ Motividee einfügen, Beispiel übernehmen und kopieren. Neuen Entwurf über seinen Titel wiederfinden. |
| Kitsune | E1 wählen, „Ohren erhalten“ eintragen. Unter Quelle & Stand den Abgleich verzögern. Zu pz-koto und zurück wechseln. Nach drei Sekunden Eingabe, ID und verworfene Antwort prüfen. |
| Kitsune | E2 vergrößern, schließen, wählen, Rastervorgaben öffnen, Breite 24, Vorschau öffnen und kopieren. Gegenprobe mit leerer Breite und explizitem Aufheben. |
| Katze v1 | Diagnose öffnen, D2 in Details mit dem Bild vergleichen, schließen, „Ohr trennen“ als Korrektur senden. |
| Katze v2 | A1 in Details prüfen, schließen, wählen. Die Detailprüfung führt zur offenen Kontextwahl. |
| Dogū | Bei erschöpftem Limit die fünf gezeigten Raster annehmen und D1 wählen. Getrennt Unterbrechung, automatisches Ergänzen, Konflikt, leeres Angebot und negative Prüfung öffnen. Der Altfall endet beim freigegebenen Vorlagenauftrag. |
| Kontext | Standard, Verzicht und K2 nacheinander wählen. Zum Abschluss gehen. Korrektur und Rückkehr an K3 getrennt prüfen. |
| Endabnahme | Freigeben, lokales FINAL wählen, bis Draft ausführen. Im Draft separat beauftragen, über CI und Merge-Meldung bis zum bestätigten Abschluss fortsetzen. Alternativ DE/EN bearbeiten und nur kopieren. |
| Störung | Ergebnis prüfen und den gebundenen Übernahmebeleg öffnen. |
| Kitsune | Entfernung öffnen und abbrechen. Getrennt unter Entwurfshilfe Antwortverlust wählen, entfernen, Ergebnis prüfen und lokale Vorschau abbrechen. Planablauf, parallelen Schreiber, Wechsel und Doppelklick einzeln wiederholen. |

## Funktionsabgleich

Grundlage sind die [stabilen IDs](PW_UX_TASKS.md#reading-the-inventory) am [Ausgangsstand](https://github.com/venomenon328/picross/tree/94afa8fbd8095177785c46ec43ceba24cede7ed2/tools/production_workspace). Abgeglichen mit [Desktop](../../tools/production_workspace/desktop.py), [HTML](../../tools/production_workspace/ui/index.html), [generierten Formularen und Dialogen](../../tools/production_workspace/ui/app.js) und [Auftragswegen](../../tools/production_workspace/ui/workflow.js). Die D-IDs unten kennzeichnen ergänzende Zugänge in diesem Vergleich.

**Spielbar** bedeutet im Beispiel bedienbar. **Skizze** bezeichnet nur den geplanten Ort. Bei gemischten Zeilen sind die offenen Teile genannt. „Gleich“ übernimmt den Ort der Spalte A innerhalb der Einzelansicht von B. Der native Start bleibt beiden vorgeschaltet.

| IDs | Ziel A | Ziel B | Umfang im Vergleich |
| --- | --- | --- | --- |
| L01–L03, L19–L22 | Installierter Start, Quellstart und Diagnose | Gleich | Skizze, native Wege einschließlich Selbsttest bleiben außerhalb der HTML-Datei |
| L04–L11, L15 | Einrichtung, Quelle, Ref-Filter, Statusordner und Port | Gleich | Skizze einschließlich Abbruch und Fehler |
| L12–L14, L16–L18 | Startfenster, Browser öffnen, Updates und geordnetes Ende | Gleich | Skizze einschließlich Aufschub |
| N01, N11, O10–O11 | Kopf → Einstellungen, Ausführung am Auftrag | Gleich | Thema und Ausführung spielbar. Drive, Arbeitswurzel und dauerhafte Phasenvorgaben skizziert |
| N02–N04, N07–N09, N16 | Quelle & Stand beim Motiv | Gleich | Verzögerter Abgleich spielbar. Suche nach neuen Ständen, Übernahme, Versions- und Quellenwahl sowie technische Kopie skizziert |
| N05–N06, N10, B06 | Liste, Schnellwechsel und Übersicht | Galerie mit Rückkehr | Finden, Homonyme, Öffnen und Nachbereitung spielbar. Leerer Bestand und dauerhafte Entwurfsablage skizziert |
| N13–N15 | Kopf, wirksame Wünsche und Vorlage | Gleich | Fortschritt und Gesamtvorschlag spielbar. Vollständiges Briefing, Schutz- und Grenzdetails skizziert |
| B01–B03, B07 | Liste → neues Motiv | Galerie → neues Motiv | Titel und Hinweis spielbar. Verwerfen mit einmaligem Rückgängig skizziert |
| B04–B05 | Entwurf → Referenz | Gleich | Skizze einschließlich erneuter Dateiprüfung, Entfernen und Anhanghinweis |
| B08–B19 | Entwurf oder Bildwahl → Rastervorgaben | Gleich | Achsen, Präzision, Modus, Farbzahl, Wiederherstellen, Aufheben und Zusatzwunsch spielbar. Sonderfälle der Spin-Tasten und Korrekturfelder skizziert |
| B20, O15 | Kontextauftrag vor Galerie | Kontextauftrag vor Einzelbild | Skizze für Wunsch und erneute Aufbereitung |
| C01–C05, C09–C10, O13a | Karten, Großansicht und Rückweg | Einzelbild, Vergleich und Karten | Auswahl, Zoom, Escape, Rückkehr und direkte Korrektur spielbar. Fehler beim Bildladen und Wiederholung skizziert |
| C06–C08 | Details an Karte oder Kombination | Details am Einzelbild oder Abschluss | Gründe, Stellen und Sperren spielbar. Annehmen, Umgang, Widerruf und Vererbung skizziert |
| C11 | Altfall → Vorlage und Vorschlag | Gleich | Spielbar. In v2 entfällt diese Nutzerentscheidung durch die interne Abstraktion |
| C12–C15, O08 | Diagnose an Rasterkarte | Diagnose unter Einzelbild | Skizze für Rand, Ausnahme, Vorherbild, Beschnitt und Korridorauftrag |
| O01–O05 | Phasenaktion oder Korrektur am Bild | Gleich | Fortsetzung, Wiederaufnahme und Korrektur spielbar. Freie Basisliste und frühere Phasen skizziert |
| O06–O07, O09 | Bilddetails oder bestätigtes Ergebnis | Gleich | Neubewertung skizziert. Spätere Änderungen registrierter Inhalte gehen an den Editor |
| O12–O14 | Auftrag bei der Wahl oder am Entwurf | Gleich | Vorschau, simulierte Kopie und Start mit Bindung spielbar. Manueller Kopierersatz skizziert |
| E01–E05, E14 | DE / EN am Titel und Endabnahme | Gleich | DE lesen und ändern spielbar. Art, Quellen, Veröffentlichung und Sperren skizziert |
| E06–E13, E15–E16 | DE → Belege und Fassungsvergleich | Gleich | Skizze für Einzelbelege, Ausnahme, Vorschlag, Rückgängig, Übertragung und Verlassensschutz |
| R01–R05, R03a | Übernahme bei Produktion oder Entwurf | Gleich | Beleg, Kopie, Abbruch, Rückweg und unklarer Ausgang spielbar. Wiederanlauf nach Neustart skizziert |
| R06–R09 | Übernahme → Veröffentlichung und Restarbeit | Gleich | Skizze für Vergleich mit Import, explizites Laden, Bereinigung und Quittierung |
| F01–F02, F03a–F03b | Kontextkarten und Abschluss | Einzelbild und Abschluss | Wirkung, Wahl, Verzicht, Standard, Änderung und Rückweg spielbar |
| N12, F04–F07 | Abschluss → Umfang und Ausführung | Gleich | Spielbar mit Kopie, Zugang und lokalem FINAL. Mergeoption nur beim Altfall, v2-Fortsetzung separat |
| F08–F13 | Abschluss → Protokoll und PR | Gleich | Kurzverlauf, Draft und Fortschritt spielbar. Diagnose, Kopien, Halt und gebundene Wiederaufnahme skizziert |
| X01–X02, X04–X06, X08 | Motiv → Entfernung → separate lokale Vorschau | Gleich | Ziel, Verlust, Abbruch, Sperre, Ergebnisprüfung und freiwilliger lokaler Ref spielbar. Reale Schutzprüfungen nur simuliert |
| X03, X07 | Vorschau und Bestätigung | Gleich | Tippen und Einfügesperre entfallen gemäß Paketentscheidung für beide Ziele. Lokale Vorprüfung bleibt. T9 beschreibt den Ausgangsstand |
| D01 · Motividee | Liste → Motividee einfügen | Galerie → Motividee einfügen | Beispielzeile, Validierung und Abbruch spielbar. Automatisches Lesen skizziert |
| D02 · Standwechsel | Quelle & Stand → Vormerkungen | Gleich | Tab-Eingaben und späte Antwort spielbar. Geänderte Quelle, alte Vormerkungen übernehmen oder verwerfen und Bildwiederholung skizziert |
| D03 · Erststart | Entwurf → direkter Start oder Empfang | Gleich | Kopie und gebundener Beleg spielbar. UUID-Konflikt, exklusive Bindung und Wiederanlauf skizziert |
| D04 · v2-Angebot | Rasterliste → Lücken und Verbrauch | Einzelansicht → Lücken und Verbrauch | Gruppen, Teilmenge, neues Gesamtlimit, Konflikt und Ablehnung spielbar. Keine automatische Annahme |
| D05 · Textpaar | DE / EN und privates Archiv in Liste | DE / EN und Archiv in Galerie | Getrennte EN-Fassung spielbar. Namenskorrektur, W7-Zuordnung, Feldauftrag, Antwortprüfung, Korrektur, Ablehnung, Einsetzen, Konflikt und Verwerfen skizziert |
| D06 · Privatübergabe | Archiv → Übertragung | Gleich | Skizze für Exportauswahl, erneuten Download, PE-Bestätigung, Abbruch und unabhängige Löschvorschau |
| D07 · FINAL-Ergänzungen | Schlussauswahl und Protokoll | Gleich | Kategorie sichtbar. Fehlende Kategorie, Sonderfortsetzung, neuen Schlussauftrag erteilen oder abbrechen, Wiederanbindung und Messdaten skizziert |
| D08 · Startdiagnose | Startfenster und lokale Historie | Gleich | Skizze für Version, Startnachweis, browserlosen Betrieb und belegten Port |

Die Richtungswahl, die Ausarbeitung der skizzierten Wege und die spätere Designabnahme bleiben getrennt. Bei Übernahme der gewählten Richtung den weiteren Verbleib dieser Studie prüfen.
