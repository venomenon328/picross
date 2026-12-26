# Lokaler Rätselbestand-Editor (PE)

Dokument-ID: `puzzle-editor`
Status: `active`
Zuständigkeit: Editorumfang, Importgrenzen, lokale API, gezielte Änderungen,
Save-Neustart sowie die feste Windows-Produktbindung.

## Quellen und Geltung

| Gegenstand | Maßgebliche Quelle |
| --- | --- |
| Aktuelle Inhalts- und Bildquellen, Integration | [RI](../production/PUZZLE_INTEGRATION.md) und [RI-ONE](../production/PUZZLE_INTEGRATION_SINGLE_PATH.md) |
| Editorrequest, Plan, Journal und Prüfgrenze | §13 dieses Dokuments |
| Lokaler Dienst und HTTP-Formen | §11 dieses Dokuments |
| Usability tasks and controls | [PE task matrix](PE_UX_TASKS.md) |
| Local translation drafts | [Translation workspace](#translation-workspace) and [offline editing](I18N_EDIT.md) |
| Hintergrundprofile und Geometrie | [Hintergrundvertrag](../production/PUZZLE_BACKGROUNDS.md#hg31-two-closed-image-profiles) |
| Gestalterische Bildanforderungen | [Bildnormen](../production/images/README.md) |
| Gemeinsames App-Updateprotokoll | [Updatevertrag](PRODUCTION_UPDATES.md); PE-spezifische Werte in §14–15 |
| Freigegebene Zielarchitektur der Distribution | [PW-ISOLATION](PRODUCTION_ISOLATION.md); noch nicht implementiert, §14–15 beschreiben weiterhin den gelieferten PE-Weg |
| Bedienung und Bau | [Werkzeuganleitung](../../tools/puzzle_editor/README.md) |

Der aktuelle Editor verwendet den gezielten PE-EDIT2-Weg und die aktuellen
RI-ONE-Quellen. Frühere v4/v7-Migrationen und alte Bild-/Rasterjournalformen sind
keine alternativen aktuellen Schnittstellen. Die getrennte aktuelle
Metadaten-Fach-API aus §7.1 bleibt ausdrücklich erhalten. Die früheren Abschnittsnummern
bleiben für die Navigation erhalten; historische Formen stehen im festen
[Vorgängerstand](https://github.com/venomenon328/picross/blob/6fe91a08a4d073547df43c6aebbe8ead4c45ae0f/docs/PUZZLE_EDITOR.md).
Aufträge, technische Lieferung, unabhängige Reviews und persönliche Abnahmen
werden im jeweiligen Issue/PR geführt, insbesondere [#576](https://github.com/venomenon328/picross/issues/576),
[#640](https://github.com/venomenon328/picross/issues/640) und
[#691](https://github.com/venomenon328/picross/issues/691).

## 1. Ziel und freigegebener Umfang

Eine lokale Weboberfläche öffnet einen vorhandenen Projektcheckout und pflegt
bereits registrierte Rätsel. Name, Kategorie, Abschlussbild und tatsächlich
wirksamer Hintergrund sind unmittelbar sichtbar und änderbar. Die Autorenansicht
darf alle Motivnamen und Bilder zeigen; die Spoilergrenze des Spiels bleibt erhalten.
Speichern übernimmt gültige Änderungen direkt in den lokalen Inhaltsbestand und
seine Laufzeitprojektion. Seit PE-PFLEGE-B ist das der eigene PE-Bestand; die
Veröffentlichung per PR und Merge löst der PE selbst aus (§16). Für Bearbeiten,
Prüfen, Speichern und Veröffentlichen ist kein KI-Zwischenschritt nötig.

| Bereich | Verbindliches Verhalten |
| --- | --- |
| Einstieg | Bequemer Start unter Windows; lokaler Backendprozess und Browseroberfläche. Der eigene PE-Bestand (§16) ist eindeutig sichtbar. Kein gehosteter Dienst; GitHub-Zugang nur zum Aktualisieren und Veröffentlichen. |
| Auswahl | Durchsuchbare, virtualisierte Liste mit Name und Kategorie, eigener Scrollfläche und rein visueller Sortierung. Keine technischen Keys oder vorab geladenen Bilder in den Zeilen. |
| Metadaten | Motivname und genau eine Kategorie direkt bearbeiten. Stabile IDs dienen der Zuordnung und sind keine gewöhnlichen Eingabefelder. |
| Sichtbarkeit | Rätsel im Spielkatalog aus- und wieder einblenden (§7.2). |
| Kategorien | Anlegen, Anzeigenamen ändern, zuweisen. Löschen nur leer oder zusammen mit ausdrücklicher Neuzuordnung sämtlicher betroffener Rätsel. Keine Sortierungsverwaltung. |
| Bilder | Abschlussbild und Hintergrund ansehen, vorbereitete Datei auswählen oder hineinziehen, prüfen und unverändert importieren. |
| Hintergrund | Standard, eigenes Bild oder ausdrücklich kein Hintergrund. Auch erstmals bei einem bestehenden Legacyrätsel zuweisen und später zu Standard zurückkehren. |
| Raster | Grafische Vorschau mit echter Palette, Leerzellen, Gitter und Zoom/Fit; nachgeordnete Textbearbeitung. Lokale Vorschau ohne Solver. Kein Zeichenwerkzeug. |
| Speichern | Explizites Speichern und Verwerfen, erkennbare ungespeicherte Änderungen, konkrete Fehler. Zusammengehörige Änderungen werden konsistent übernommen. |

Keine Neuanlage oder Duplikation von Rätseln, keine Rätsellöschung, Bildgenerierung,
Bildbearbeitung, Onlinekonten oder Mehrbenutzerlösung. Git-Zugriff gibt es nur im
festen Umfang von §16.
Die Inhaltsverwaltung bekommt keine zweite dauerhaft unabhängig bearbeitbare
Datenkopie in Browserstorage oder einer Datenbank. Eine schlichte Arbeitsoberfläche
genügt; der Editor übernimmt keine verpflichtende Buchinszenierung des Spiels.

## 2. Datenautorität und Änderungsgrenzen

Für jede registrierte ID ist `content/puzzles/<id>.json` die führende Quelle. Die relationale Zuordnung
von Kategorien und Rätseln wird durch den gemeinsamen Datenzugriff geprüft.
Private editorial history is separate from content authority. See [German motif information](#german-motif-information).
Bilder bleiben Dateien. Der Spieler liest vorbereitete Laufzeitdaten und benötigt
weder Produktionspakete noch Python, Editor oder KI.

| Gegenstand | Zuständigkeit |
| --- | --- |
| Identität | Bestehende Rätsel-ID, Schlüssel und Save-Slot bleiben bei normaler Pflege erhalten. Technische Dateinamen werden beim Umbenennen nicht neu abgeleitet. |
| Aktuelle Metadaten | Genau eine aktuelle Namens-/Kategoriezuordnung je registrierter ID, getrennt von historischen Produktionsangaben. |
| Rasterlogik | Maße, Lösungsmatrix und Bedeutung der logischen Farbkennungen. Hinweise sind abgeleitete Daten. |
| Darstellung | Abschlussbild und Hintergrund haben eigene Inhaltsbindungen. Ein Bildwechsel ist keine Rasterrevision. |
| Produktionshistorie | Bestehende Exporte, Receipts, Freigaben und Rechte behalten ihren damaligen Inhalt. Neue Editorquellen folgen §13 und behaupten keine frühere Produktionsfreigabe. |

Ein Bytehash darf sich ändern, ohne Rätselidentität oder Spielstandkompatibilität
zu ändern. Name, Kategorie, Bildbytes und JSON-Formatierung gehören nicht zur
logischen Identität. Prüfungen binden die tatsächlich relevanten Eingaben.
Unveränderte Logik erfordert keinen neuen Solver-/Schwierigkeitslauf. Neue
Bilddateien und Kategoriebezüge werden dennoch fachlich geprüft.

Editor, CLI, Standardproduktion und Laufzeitprojektion verwenden dieselbe
Auflösung der aktuellen Daten. Eine Pflege im Editor darf nicht durch einen
späteren Produktionsschritt aus historischen Angaben überschrieben werden.

## 3. Namen und Kategorien

Der bestehende Anzeigenamenbereich von 1 bis 128 Zeichen und nicht ausschließlich
Whitespace bleibt erhalten. Kategorien behalten den exakten Wertebereich aus
[CATEGORIES](../game/CATEGORIES.md), insbesondere ihre stabilen IDs. Neue Kategorie-IDs
werden einmalig kollisionsfrei erzeugt; ein späterer Anzeigenamenwechsel ändert
die ID nicht. Bestehende technische `order`-Werte bleiben, neue Kategorien werden
automatisch angehängt. Erschöpfte Vertragsgrenzen werden als Fehler gemeldet.

Jedes registrierte Rätsel gehört genau einer aktuell vorhandenen Kategorie an,
auch wenn es nicht sichtbar ist. Beim Löschen einer belegten Kategorie muss der
Benutzer eine andere vorhandene Kategorie wählen. Neuzuordnung und Löschung
bilden einen gemeinsamen Speichervorgang. Historische Kategorien in alten
Produktionsbelegen werden dadurch weder umgeschrieben noch zu einer Pflicht,
die gelöschte Kategorie im aktuellen Katalog weiterzuführen.

## 4. Bilder und Hintergrundauswahl

### 4.1 Fertige Dateien unverändert importieren

Import übernimmt genau die ausgewählten Dateibytes in den verwalteten Assetbereich.
Die weitere Nutzung hängt nicht vom ursprünglichen externen Speicherort ab.
Keine Skalierung, Drehung, Beschneidung, Leinwanderweiterung, Freistellung,
Farbkonvertierung oder Neukodierung im Editor. Prüfung und Vorschau verändern
die Quelle nicht. Ein unzulässiger Eingang wird mit erwarteten und tatsächlichen
Eigenschaften zurückgewiesen; es gibt keine automatische Reparatur.

| Bildtyp | Importgrenzen |
| --- | --- |
| Hintergrund | Fertiges Einzel-PNG nach einem ausdrücklich unterstützten [Hintergrundprofil](../production/PUZZLE_BACKGROUNDS.md#hg31-two-closed-image-profiles), höchstens 32 MiB. Profil, Geometrie, sRGB-/Alphaeigenschaften und Mindestbelegung werden gemeinsam geprüft. |
| Abschlussbild | Bestehende PNG-/begrenzte lokale SVG-Zulassung und Bildprüfung. Höchstens 32 MiB, 8192 Pixel je Achse und 8.000.000 Pixel insgesamt; mindestens zwei Bildpixel je Rasterzelle in jeder Achse. PNG bereits korrekt orientiert. |
| Abschlussbildgröße | Keine neue Einheitsgröße, keine Gleichheit mit den bisherigen Bildmaßen und kein erzwungenes Seitenverhältnis zum Raster. |

Der [Transparenzstandard](../production/REVEAL_TRANSPARENCY.md) bleibt inhaltlich maßgeblich.
Ein technischer Alphacheck ersetzt keine menschliche Motivbeurteilung. Auswahl
und Speichern durch den Eigentümer erfassen die manuelle Inhaltsentscheidung;
es wird weder ein KI-Auftrag noch eine erfundene frühere Produktionsfreigabe erzeugt.
Gültige historische Assets verhindern eine reine Namens-/Kategoriepflege nicht.

Der vorhandene [Hintergrundweg](../production/PUZZLE_BACKGROUNDS.md) leitet Originale deterministisch
ab und kodiert sie dabei neu. PE benötigt einen gesondert versionierten Eingang
für bereits fertige Assets; er darf nicht behaupten, eine solche Ableitung sei
ausgeführt worden. Die reguläre Produktionsableitung bleibt für ihre Eingänge
bestehen. Der spätere isolierte Godot-Texturimport ist ein davon getrenntes
Laufzeitnebenprodukt; Quellbilder bleiben bytegleich.

Ein Formatwechsel eines Abschlussbilds darf nicht in einen Writer eingeschleust
werden, der einen unveränderten Dateipfad beziehungsweise dieselbe Endung verlangt.
Der aktuelle Writer führt zulässige PNG-/SVG-Wechsel samt verwaltetem Zielpfad
und aktueller Referenz gemäß §13 aus.

### 4.2 Drei verständliche Hintergrundzustände

| Auswahl | Wirkung |
| --- | --- |
| Standard | Vorhandene Standardzeichnung der aktuell zugewiesenen Kategorie; ohne solche Zeichnung kein Hintergrund. |
| Eigenes Bild | Individuelles importiertes Bild ersetzt die Kategoriezeichnung. |
| Kein Hintergrund | Kategoriezeichnung ausdrücklich unterdrücken. |

Alle Wechsel zwischen diesen Zuständen sind Teil des Gesamtumfangs. Der Bestand
ohne individuelle Bindung startet ohne optische Änderung mit Standard. Ein
Kategoriewechsel aktualisiert die Standardvorschau; eigenes Bild und ausdrückliches
Kein Hintergrund behalten ihre Bedeutung. Eine defekte individuelle Quelle ist
ein Fehler und kein stiller Wechsel zu einem anderen Zustand.

Die geschlossenen aktuellen Bildquellen stehen in [RI](../production/PUZZLE_INTEGRATION.md),
die Runtimeprojektion in [RI-ONE §2.1](../production/PUZZLE_INTEGRATION_SINGLE_PATH.md#21-closed-current-runtime-projection).
Historische `legacy`-Werte werden nicht als neue manuelle Entscheidung ausgegeben.

## 5. Rastertext und Spielstandrevision

Das Textfeld bearbeitet die numerische `solution`-Matrix: Zeilen von oben nach
unten, Zellen von links nach rechts, `0` leer, positive Werte als IDs der
angezeigten Palette. Fehler nennen Zeile/Zelle und Ursache. Dimensionen und Palette
werden geprüft, `rows/columns` reproduzierbar erzeugt. Ungültige oder noch nicht
erfolgreich geprüfte Änderungen werden nicht in den spielbaren Bestand übernommen.
Ein eigener dauerhafter Entwurfsbestand ist für den ersten Editor nicht erforderlich.

Eine echte Änderung der kanonischen Rasterlogik erhöht die spielstandrelevante
Revision genau einmal pro erfolgreicher Übernahme. Identische Wiederholung,
andere Textformatierung oder identisch abgeleitete Hinweise erhöhen sie nicht.
Name, Kategorie und Bildwechsel erhöhen sie ebenfalls nicht. Der Editor führt
die erforderlichen bestehenden Logik-/Qualitätsprüfungen selbst aus; kein KI-Gate.
Eine veränderte Logik darf keine unverändert behauptete alte Bewertung übernehmen.

Beim nächsten Laden im Spiel beginnt ein eindeutig zuordenbarer Spielstand einer
älteren Rasterrevision desselben Rätsels automatisch neu. Zellen, History/Redo,
Undo-Merkmal, Abschluss, rätselbezogene Ansicht und alter Fortsetzen-Merker
werden zusammen behandelt. Andere Rätsel und allgemeine Einstellungen bleiben.
Ein kurzer Hinweis erklärt die Rätselüberarbeitung. Neue Fortschritte der aktuellen
Revision bleiben bei weiteren Starts erhalten.

Ein gültiger aktueller Primärstand beziehungsweise ein gültiges aktuelles Backup
hat Vorrang. Alte Backups dürfen weder alte Fortschritte zurückbringen noch nach
erfolgreichem Wechsel das Speichern blockieren. Unlesbare Daten, unbekannte
Saveformate, falsche IDs und höhere gespeicherte Revisionen bleiben Fehler-/
Recoveryfälle; ein Git-Downgrade löscht keinen neueren Spielstand automatisch.
Die Erkennung einer älteren Revision verwendet einen lesbaren, konsistenten
Speicherumschlag mit unterstütztem Schema, gleicher ID und positiver kleinerer
Revision. Sie verlangt keine Prüfung gegen eine nicht mehr verfügbare alte Lösung
und übernimmt keine alten Zellen in das neue Raster.

Der Revisionswechsel ist wiederholbar und abbruchsicher. Die bestehenden vollständigen
Prüfungen aktueller Saves bleiben. Editor und Inhaltswriter greifen auf kein
Spielerprofil zu; die Laufzeit behandelt den Wechsel. Die allgemeinen Save-/Recoveryregeln stehen in [P1](../game/PROTOTYPE_P1.md);
der automatische revisionsbedingte Neustart wird in §9.3 festgelegt.

## 6. Gemeinsamer Zugriff, Speichern und Effizienz

Liste und Detail verwenden die Zugriffsgrenzen aus §13.1. Der Editor prüft die ID-Menge und die Kategorien der Runtime v9 gegen den gebundenen Bestand. Eine Detailansicht bindet den ausgewählten Einzelrecord an die aktuelle Definition. Beim Speichern werden die vorbereiteten Seiten unter dem gemeinsamen Lock verglichen. Die Runtime wird zuletzt ersetzt. Der abgeschlossene Schreibvorgang liest die tatsächlich veröffentlichten Werte zurück.

## 7. Metadatenpflege

Eine Namens- oder Kategorieänderung gilt für die ausdrücklich ausgewählte ID. Bei Kategorienlöschung mit Neuzuordnung bestimmt die Runtime alle betroffenen IDs. Der Plan bindet ihre Records und Definitionen. Die Schreibmenge besteht aus den geänderten Records, bei Kategorienpflege gegebenenfalls dem Kategorienkatalog und der abgeleiteten Runtime. Identische Pläne schreiben keine Dateien. Konflikt und Recovery folgen [SD-Catalog](../difficulty/SD_CATALOG.md#aktuelle-katalogjournale). Eine Datums-, Bild- oder Bewertungsänderung erfordert die jeweilige fachliche Operation.

### 7.2 Sichtbarkeit

Entscheidung in [#1115](https://github.com/venomenon328/picross/issues/1115) (PE-PFLEGE-A). `visible` ist ein Metadatenfeld wie Name und Kategorie. Ausgeblendete Rätsel erscheinen nicht im Spielkatalog; die Runtime filtert bereits über `visible`. Spielstände, Raster, Bilder, Bewertung, Datum und Revisionen bleiben unverändert, kein Solverlauf. Der Plan schreibt nur Record und Runtime; Wiedereinblenden ist dieselbe Operation. Ein final in die Kampagne integriertes Rätsel wird fachlich nicht ausgeblendet; eine technische Sperre besteht nicht. Löschen bleibt ausgeschlossen.

## 8. Bildpflege

Importgrenzen und drei Hintergrundzustände stehen in §4; Request, Bytebindung,
Schreibmenge und Recovery in §13. Die technischen Bildprofile definiert der
Hintergrundvertrag. Vorhandene historische Rechte-/Lizenzinformationen bleiben
erhalten; neue Editoraktionen erzeugen keine Provenienznotices.
Die früheren PE-A2-Quellen-, Notice-, Namespace- und Migrationsformen stehen im
[historischen §8](https://github.com/venomenon328/picross/blob/6fe91a08a4d073547df43c6aebbe8ead4c45ae0f/docs/PUZZLE_EDITOR.md#8-pe-a2-geschlossener-bild--und-präferenzvertrag).

## 9. Raster und Spielstandrevision

### 9.1 Rastereingang

`text` ist ein UTF-8-String bis 64 KiB mit einer nichtleeren Zeile je Matrixzeile.
Whitespace trennt vorzeichenlose Dezimaltokens. Ein abschließender Zeilenumbruch
ist erlaubt; CRLF und LF sind semantisch gleich. Jede Achse umfasst 1…50 Zellen.
`0` bezeichnet leer; positive IDs beziehen sich auf die aktuelle Palette oder die ausdrücklich angegebene Zielpalette aus §13. Fehlerpositionen sind 1-basiert. Die Profile `line` und `paired` verwenden
die bestehende Mono-/Farbverifikation; Paarwahl allein behauptet keine R4-Notwendigkeit.

Kanonisch gleiche Maße, Farb-ID-Semantik und Matrix lösen keinen Solverlauf,
keine neue Raster- oder Ratingrevision aus. Ohne weiteres Delta bleiben Bytes
und mtimes unverändert. Eine echte Logikänderung folgt §5 und §13.

### 9.2 Transaktion

Raster, ausdrücklich gewählte Metadaten und Bilder werden im gemeinsamen
gezielten Änderungsplan aus §13 verarbeitet. Neue dauerhafte Editor-Rasterpakete
oder historische Quellenketten werden dabei nicht erzeugt.
Die abgelösten PE-A3-Paket-, Plan- und Journalformen sind im
[historischen §9](https://github.com/venomenon328/picross/blob/6fe91a08a4d073547df43c6aebbe8ead4c45ae0f/docs/PUZZLE_EDITOR.md#9-pe-a3-geschlossener-raster--und-revisionsvertrag)
dokumentiert; sie ändern den aktuellen Vertrag nicht.

### 9.3 Sicherer automatischer Save-Neustart

Alte mittlere Hinweislesefenster müssen innerhalb der alten Linienlänge liegen:
`0 < start < end < width` für Zeilen, entsprechend `< height` für Spalten.
Die alte Lösung wird dafür nicht benötigt; ein darüber hinausreichender Index
ist schon anhand des gespeicherten Umschlags unplausibel und bleibt Fehler.

Schema 1, Slotnamen und vollständige `SaveStore.validate`-Prüfung aktueller
Revisionen bleiben. Ältere Erkennung verlangt den exakten Schema-1-Umschlag,
gleiche ID, Integerrevision `0 < saved < current`, plausible positive Maße,
typisierte Zellen, History/Redo mit konsistentem Replay und Viewgrundformen.
Keine Prüfung gegen eine nicht mehr vorhandene Alt-Lösung. Unlesbare, fremde,
höhere oder unbekannte Fassungen werden nicht automatisch entfernt.
Gültiges aktuelles Primary hat Vorrang, sonst aktuelles Backup mit bestehender
bewusster Restoresemantik. Ein eindeutig altes Backup sperrt aktuelle Saves nicht.

Vor automatischem Entfernen entsteht im selben Slotverzeichnis ein atomar
publizierter Marker `<save_slot>.revision-reset.json`, Format
`picross-save-revision-reset-v1`, exakt `format,id,revision,files,recent`.
`files` ist exakt `.json,.bak,.tmp` → SHA-256 oder null für geprüfte Abwesenheit.
`recent` ist SHA-256 der eigenen alten Merkerdatei oder null; die Merkerdatei
wird nur bei derselben ID entfernt. Zielrevision 1…1.000.000, gleiche ID/Slot.
Marker-Temp ist ausschließlich `<save_slot>.revision-reset.tmp` und wird vor
Publikation vollständig geschrieben, geflusht und zurückgelesen. Fremde
Temp-/Markerbytes blockieren. Vor jedem Schritt werden Marker und alle noch
vorhandenen Zielbytes erneut geprüft; nur gebundene eigene Hashes oder bereits
entfernte Dateien sind zulässige Recoveryzustände. Neue aktuelle Fortschritte,
fremde Slots und allgemeine Präferenzen bleiben erhalten; Konflikt stoppt.
Alle Schreib-/Reparatur-/Resetwege beachten offene Marker. Erst nach vollständigem
eigenen Reset werden Marker und eigener Temp entfernt. Webpersistenz erhält
den Abschluss über die bestehende Bridge. Der sachliche deutsche Hinweis wird
nur nach abgeschlossenem automatischem Reset gezeigt, nie aufgrund alter Bytes.

The regular Windows and web book uses journal v6 for guests and accounts.
It migrates v5 once before opening the profile. Only isolated legacy fixtures
still run on v5. The same safeguards and notice apply to v6. The reset runs
[when the profile opens](../game/SAVE_SYNC.md#settling-sheets-at-the-open)
without creating a new slot marker. Before any change, the book preserves
the exact old slot bytes under `recovery/`. The journal reference to the old
grid makes each interrupted step repeatable. Best scores and help history
survive. Measured completions remain readable under their original revisions.
Damaged files and newer revisions stay untouched. Removed puzzles retain
all their files until they return.

## 10. Lieferung und Abnahme

Technischer Lieferstand, unabhängiges Review, persönliche Bedienprobe und Merge
sind getrennte Aussagen und werden am tatsächlichen Issue-/PR-Stand geprüft.
Die frühere Aufteilung in PE-A1/A2/A3/B steht im
[historischen §10](https://github.com/venomenon328/picross/blob/6fe91a08a4d073547df43c6aebbe8ead4c45ae0f/docs/PUZZLE_EDITOR.md#10-lieferung-abnahme-und-paketgrenzen).
Aktuelle Änderungen wählen ihren Prüfplan nach [CI-Workflow](../ci/CI_WORKFLOW_V2.md);
eine frühere Paketliste ist kein Dauerauftrag.

## 11. PE-B: lokaler Dienstvertrag v1

Lokaler HTTP-Vertrag auf Grundlage der
[PE-B-Entscheidung](https://github.com/venomenon328/picross/issues/576#issuecomment-6855913029),
mit den aktuellen gezielten Operationen aus §13.
Programmcode und UI kommen ausschließlich aus `tools/puzzle_editor/` und dem
gebundenen Programmpaket. Das lokal im Starter gewählte bestehende Checkout
liefert nur Daten. Keine Codeimporte, Gitbefehle oder externen URLs aus diesem
Checkout. Windowsausgaben gemäß §14; keine PW-Zustandsübernahme.

### 11.1 Transport, Sitzung und Lebenszyklus

Nur HTTP auf `127.0.0.1:<tatsächlich gebundener Port>`.
Der Windows-Listener setzt vor Bindung `SO_EXCLUSIVEADDRUSE` und deaktiviert
`SO_REUSEADDR`; auch ein späterer zweiter Prozess darf denselben Port nicht teilen.
Feste statische GETs
`/`, `/app.js`, `/translations.js`, `/notes.js`, `/style.css`; alle Daten unter `/api/pe/v1/`. Exakter Host,
kein Query/Fragment/Prozentpfad, kein CORS, Fetch-Site nur fehlend/none/same-origin.
Jeder API-Aufruf benötigt `X-PE-Session` mit 256-Bit-Sitzungsgeheimnis;
POST zusätzlich exakt den eigenen Origin. Fehlender Origin ist nur lesend erlaubt.
Der Starter öffnet die UI mit Token im Fragment; JS entfernt das Fragment sofort
und hält die Sitzung in tabgebundenem sessionStorage, niemals Inhaltsentwürfe.
Alle Antworten: no-store, nosniff, keine Referrer; CSP beschränkt Skript/Stil/API
auf eigene Ressourcen und Bilder auf Blob-URLs. SVG nur nach bestehender Prüfung
als Bild-Blob, nie als Dokument, HTML, object oder Inline-SVG.

Keine Transfer-Encoding-/Chunked-Anfragen, doppelte Längen-/Typ-/Sicherheitsheader
oder Bodies an GET. POST genau eine dezimale Content-Length und passenden Typ.
JSON streng UTF-8, ohne doppelte Schlüssel/NaN; höchstens 256 KiB. Upload roh,
1…32 MiB, Content-Type image/png oder image/svg+xml. Socket-Lesegrenze 15 s;
höchstens acht gleichzeitige Requests, davon nur eine fachliche Operation.
Fehler sind `{format:"picross-pe-error-v1",error:<Text>}` mit 400 (Eingabe),
403 (Sitzung/Ursprung), 404 (Route), 409 (belegt/stale beziehungsweise
Fach-/Zustandskonflikt einer Operation) oder 413 (Länge).
JSON-Erfolgsantworten haben `format:"picross-pe-api-v1"` und die unten benannten
Felder; Settings-Antworten folgen der Form ohne `format` in
[§11.2](#112-geschlossene-routen-und-formen). Bild-/statische GETs liefern ihre
jeweiligen Originalressourcen. Ein asynchrones Fachergebnis
steht im `result` des Jobstatus und hat die jeweilige unten genannte Form.

Ein OS-Lock pro kanonischem Checkout verhindert zweite Editorinstanzen auch
bei unterschiedlichem Port/Zustandsordner. Ein Zweitstart meldet die laufende
Zuordnung; fremde Prozesse werden nie beendet. Belegter Port führt im Starter
zur bewussten Wahl eines freien Ports. Tabende beendet keinen Prozess.
Stop sperrt neue Arbeit und wartet auf bereits gestartete Reader/Writer,
bevor Server, eigene Tempdaten und Lock geschlossen werden. Kein Kill einer
Mutation. Offenes gemeinsames Journal verlangt ausdrücklich Recovery.

### 11.2 Geschlossene Routen und Formen

Alle Objekte geschlossen. Kennungen sind serververgebene 32-stellige Hexwerte,
Puzzle-IDs müssen im aktuellen validierten Katalog vorkommen. Ein Plan bleibt
höchstens zehn Minuten gültig, Uploads höchstens 15 Minuten, höchstens zwei
Uploads und ein Plan gleichzeitig. Jeder neue Upload/Plan entwertet alte Pläne.
No caller-supplied content file/checkout path or command API.
`codex_work_root` is only a prompt parameter (§13.4).

| Methode/Route | Exakter Eingang / Ergebnisfelder zusätzlich zu format |
| --- | --- |
| GET `status` | Kein Body; `checkout,origin,stopping,recovery_required,job`. job null oder `{id,operation,state,stage,elapsed_seconds,result,error}`, state running/done/error. Status führt keine Vollprüfung aus. |
| GET `settings` | No body; exactly `{theme,codex_work_root}`, no `format`. Values per §13.4; no worker or catalog access. |
| POST `settings` | Nonempty subset of `{theme,codex_work_root}`; unknown keys rejected. Validate all supplied values before one atomic update; return the same closed pair as GET. |
| GET `catalog` | Kein Body; `snapshot,categories,entries,runtime_format,migration_required`. Die Katalogansicht liest aktuelle Indizes; snapshot bindet deren Bytes und Runtime. Keine Bild-/Paketprüfung in Suche/Filter. Ein inkompatibler Stand erlaubt keine Mutation; der Editor bietet keine Migration. |
| POST `detail` | `{id,snapshot}`; startet Job. Ergebnis exakt `detail,raster,snapshot,record_sha256,definition_sha256,source_migration_required,pictures`; gezielte Ansichten gemäß §13. `pictures={reveal:[asset-id],background:[asset-id],paper:asset-id}` mit null bis zwei Hintergrundbildern. Keine Vollbestandsprüfung. |
| GET `image/<asset-id>` | Tokenheader, kein Body. Nur im Detail/Upload freigegebene aktuelle Datei; Ref-Hash/Bytes und Pfadsicherheit beim Abruf erneut prüfen. Originalbytes, kein Encoding. |
| GET `standard/<category-id>` | Nur aktuelle validierte Kategorie; `assets` mit null bis zwei opaken Bildkennungen für die vorhandene Kategoriezeichnung. Keine Definition-/Paketprüfung, kein freier Bildpfad. |
| POST `upload/<reveal|background>/<png|svg>` | Rohbytes, Hintergrund nur png. Startet Prüfjob; Ergebnis exakt `upload,asset,sha256,bytes` mit opaker Import- und Vorschaukennung; keine Clientdateinamen/Pfade. Vor Vorschau vorhandene Bildprüfer aufrufen; keine unvalidierten SVG ausliefern. |
| POST `plan` | `{snapshot,id,metadata,text,profile,reveal,background}`. Bei `id=null` genau eine `category_create`-, `category_rename`- oder `category_delete`-Operation in metadata; alle übrigen Fachfelder null. Sonst metadata null oder die aktuelle ID-Änderung, text null oder Rasterstring, profile line/paired, reveal null oder `{upload}`, background null oder `{status,upload}`. Kein authority-/provenance-Feld. |
| POST `plan` (palette) | Exactly `{snapshot,id,record_sha256,definition_sha256,profile,colors,matrix}`. Use one open detail and the full §13 v4 matrix. Reject mixed operations. |
| POST `raster/offer` | `{id,snapshot,upload}`; gebunden an das angezeigte Detail, upload null oder die opake Kennung eines geprüften PNG-Abschlussbildimports. Startet Job; Ergebnis `picross-pe-raster-offer-v1` mit `definition_sha256` des angezeigten Rasters, `source` current/import und `candidates` (Rastertext, Maße, Bereinigungsstufe, Farben, Einzelzellen, Beschriftung). Schreibt nichts; siehe §17. |
| POST `prompt` | `{id,snapshot,target,wish,puzzle}`; synchron, gebunden an das angezeigte Detail. For a checked palette also send the plan handle in `plan` (§18). target reveal/background/raster, puzzle exakt `name,category,reveal,background,palette,raster` wie angezeigt (Rastertext geprüft). Ergebnis `picross-pe-prompt-v1` mit `text`, `commit` (Bestandsstand oder null) und `local` (unveröffentlichte Einträge dieses Rätsels). Schreibt nichts; siehe §18. |
| POST `apply` | `{plan,id}`; gebundener vorbereiteter Plan, ID null ausschließlich bei Kategorienaktion. Frische relevante Altbyte-/Planhashprüfung gemäß §13; Ergebnis tatsächliche Writerquittung. |
| POST `recover` | `{confirmed:true}`; gezielte Pending-Prüfung und bei vorhandenem Journal gemeinsames `content_registry.recover`. Ohne Journal/Staging bestätigter No-op ohne Vollbestandsprüfung. Keine freien Restore-/Löschpfade. |
| POST `discard` | `{confirmed:true}`; eigene Pläne/Uploads verwerfen, `discarded:true`; keine Inhaltsdatei ändern. |
| POST `stop` | `{confirmed:true}`; `stopping:true`, anschließend geordnetes Drain. |

Detail/Upload/Plan/Apply/Recovery liefern zunächst 202 mit `job`-Kennung.
Polling über status liefert den echten Abschluss. Nur ein Workerprozess aus dem
vertrauenswürdigen Programmpaket arbeitet seriell; Kontrollstatus bleibt erreichbar.
Stage zeigt gestartete Fachoperation/Originaldiagnose und verstrichene Zeit,
keine simulierten Prozentwerte. Fachbudgets bleiben je 300 s; Abbruch eines
Requests beendet keine Mutation. Fertige Ergebnisse bleiben bis zur nächsten
Operation/Stop. Ein Planresultat enthält exakt
`plan,id,plan_hash,kind,files,before,after,quality,logic_changed,expires_seconds`;
kind metadata/images/raster/palette/palette-raster. Vorher/nachher stammen aus dem echten Plan.
Apply vergleicht Planbundle, Eingangsbytes, Snapshot, ID, Sitzung und Frist frisch.
Alle Änderungen verwenden denselben gezielten Writer aus §13;
Kategorien bleiben eine eigene Aktion.

### 11.3 Ablage, Benutzerführung und Lieferung

Uploads, Requests, Planbundle, Workerprofile und Protokolle liegen in einem
eigenen temporären Verzeichnis außerhalb des Inhaltscheckouts. Sichere I/O-Guards
gelten für Wurzel, Vorfahren und einzelne Dateien einschließlich Junctions,
Hardlinks, Aliase und Austausch während des Lesens. Die bei Import geprüften
unveränderlichen Bildbytes bleiben über den vorbereiteten Plan gebunden;
Apply prüft dessen Planhash und relevante Altbytes nach §13, ohne die
Bildvorbereitung erneut auszuführen. Bei Ablauf/Verwerfen/Stop eigene Daten beseitigen;
gemeinsame Recoverydaten im Checkout niemals automatisch löschen.
Lokale Einstellungen und GET/POST `settings` folgen §13.4.

**Maintenance state in the browser**

- Mark edits as unsaved. Without a checked plan, switching to **Motivinformationen** or **Lokalisierung** keeps the fields with their original ID in this tab. Warn before leaving the tab. Resolve pending work before changing rows or checkouts, opening category management or reloading.
- Checking writes no content. Compare actual file targets against both old and new runtime image references under `game/`. Count same-path replacements, distinguish background preferences and exclude unused uploads, identical bytes and unrelated files. Show the writing set, including changed catalog profiles, and a reset warning and proof only for changed logic on this ID.
- Apply only on explicit request. An unchanged plan has a normal plan ID and a no-op receipt without a queue entry. After writer acknowledgement reopen the catalog and selected detail, including effective images and grid. Clear import notices. If the receipt is missing, block new work until explicit readback. Never replay the write. Publication is separate (§16).
- With a checked plan, either workspace switch, direct discard, preview cancellation, row change by mouse or keyboard and **Neu laden** ask once about discarding the plan, inputs and imports. Cancel keeps the current selection, focus in maintenance, fields, preview and original lifetimes. Independent editorial drafts retain their own protections.
- On confirmation, invalidate the form, derived views, upload references and plan locally. Show **Stand wird geprüft** and block editing, planning and applying until the service confirms discard and fresh local data is available. Read the catalog and use its snapshot to open the same stable ID, or the chosen destination on a row change. Clear the selection if absent. A category plan needs no puzzle ID. Ignore stale responses.
- On failure stay in maintenance and focus retry. Only an explicit retry may resend an unconfirmed discard. After acknowledgement retry reads only. Never replay a write. Discarding a preview changes neither content nor the §16 queue. Show **Gespeichert** only after successful readback. Use the confirmed values as the baseline for the next plan.

**Palette in the raster detail.** Use a picker or opaque sRGB hex. Append a color and assign its ID in the numeric text. Removing a used ID requires an explicit replacement or 0. Rewrite all cells once in the displayed numbering, then close the gap. Reset restores palette and text together after confirmation. Every edit invalidates preview and prompt. Keep the draft on rejection. A verified pre-write input conflict returns exactly status=conflict and id in the job result. An uncertain write still requires readback.

Compare both plan definitions on the original paper with small colored clues, symbols, usage, mode, affected positions, pair distances, warnings and save impact. The measurement grants no visual approval. Check the motif and clue contrast separately against this plan hash before applying.
Dimensionen und Hinweise deterministisch aus numerischem Text,
Zellfehler 1-basiert. Der aktuelle Editor bietet keine Migrationsaktion.

Portable Windowsausgabe bindet CPython 3.13.14 x64, Pillow 12.3.0, Tcl/Tk und
alle Fachmodule, UI, Schemata und Lizenzen. Build prüft Versionen, vollständiges
Bundleinventar und saubere Quellbindung, kein Laufzeitdownload. Entwicklerstart
`python -m tools.puzzle_editor` verwendet denselben Starter/Dienst.
Bedienung/Bau und technische Einschränkungen stehen in der
[Werkzeuganleitung](../../tools/puzzle_editor/README.md). Die jeweils erforderlichen
Reviews und persönlichen Proben ergeben sich aus dem aktuellen Auftrag.

## 12. Betriebsdiagnose und Effizienz

Detail, Planung und Übernahme sind getrennte Vorgänge mit jeweils endlichen
300-s-Rahmen. Ein allgemeiner Cache ersetzt keine frische relevante Quellbindung.
Die genaue Lese-, Prüf- und Schreibgrenze sowie zulässige Vorbereitung stehen in
§13. Frühere T8/K8/C8-Vollbestandsbindungen sind keine zusätzliche Editorpflicht.

Der Jobstatus zeigt die tatsächlich betretene Prüf-/Publikationsphase und monoton
verstrichene Zeit. Es gibt keine geschätzten Prozentwerte. Phasen und I/O-Zähler
sind Betriebsdiagnose außerhalb fachlicher Plan-/Journalidentitäten.
Kontrollstatus und geordnetes Beenden bleiben erreichbar; Stop wartet Reader und
Writer sicher ab. Diagnosefehler erweitern keine Schreibbefugnis. Fehler nennen
Phase, lesbaren Runtimezustand oder unbekannt sowie den wirklichen Journal-/
Recoverybedarf, ohne Sitzungstoken oder private Pfade offenzulegen.

Ein verlorenes Browserergebnis ist kein Rollbackauftrag: frischer Readback
entscheidet zwischen erledigt und offen. Die früheren einmaligen Performanceproben
und der abgelöste Vollbestandsvertrag stehen im
[historischen §12](https://github.com/venomenon328/picross/blob/6fe91a08a4d073547df43c6aebbe8ead4c45ae0f/docs/PUZZLE_EDITOR.md#12-pe-perf1-gebundene-effizienz-und-betriebsdiagnose).

## 13. PE-EDIT2: gezielte Pflege statt Vollbestandsprüfung

Aktueller gezielter Schreibvertrag gemäß
[#640](https://github.com/venomenon328/picross/issues/640) und RI-ONE.
Neue Pläne verwenden ausschließlich diesen Weg; alte Journale werden nicht als
aktuelle Recoveryeingänge zugelassen. Die einmalige Bestandsüberführung gehört
zur Einführungshistorie, nicht zum normalen Editorbetrieb.

### 13.1 Lese- und Prüfgrenze

Start und Liste prüfen Kategorien, Runtime v9 und Recordnamen. Detail und
Pflege lesen zusätzlich die ausgewählten Records und Definitionen. Bilder
werden bei Bedarf gelesen. Kategorienpflege bindet die von einer Neuzuordnung
betroffenen IDs. Eine Schreiboperation prüft die erwarteten Bytes unter
gemeinsamer Sperre. Die Bestandsüberführung ist einmaliger Teil des Produktdiffs.
Die unveränderten Runtimezeilen werden übernommen, nicht aus allen Definitionen
rekonstruiert. Suche und Sortierung laufen ausschließlich im Browserspeicher.

Ein Bildimport prüft nur seine neuen Bytes auf bestehende Format-, Größen-,
Alpha- und SVG-Grenzen. Rastertext wird kanonisch verglichen; nur geänderte Logik
startet den bestehenden Solver-/Ratingweg samt unabhängiger Proofprüfung für
diese ID. Apply verwendet dessen vorbereitete Bytes ohne erneute Analyse.
Beschädigte, nicht benötigte historische Belege blockieren die Pflege nicht.
Normale Editorrequests benötigen keine Herkunfts- oder Akteursfelder und
erzeugen keine Platzhalter oder erfundenen Herkunftsnotices. Eine aktuelle
Produktionsübergabe darf tatsächlich angegebene Rechte für ihren ausgewählten
neuen Hintergrund kompakt mitgeben; der gemeinsame Writer erhält diese
Angaben als aktive Notice. Bibliothekslizenzen bleiben erhalten.
Derselbe Grundsatz gilt für den späteren Mainvergleich und den
[Abschluss nach Authoring Schritt 5 §9](../production/authoring/PUZZLE_AUTHORING_STEP_5.md#9-produktionsabschluss-und-bereinigung):
Ein unter PE-EDIT2 ausgewählter Hintergrund ohne Live-`.txt` ist vollständig;
der Abschlussreader darf keinen Ersatztext fordern oder erzeugen. Eine
tatsächlich vorhandene ältere TXT-Datei bleibt hingegen schutzwürdig und
wird unverändert gegen den bestätigten Mainstand verglichen; auch ihr Fehlen
wird als aktuelle Abwesenheit geprüft. Reveal-Notices und vorhandene echte
Rechte-/Lizenzinformationen bleiben unberührt.

### 13.2 Geschlossener Änderungsplan und kleines Journal

Der allgemeine CLI-Einstieg ist `python -m tools.puzzle_production.editor_cli`.
`list`, `detail --id`, `plan --request --output`, `apply --plan` und `recover`
verwenden jeweils `--target-root`. Die allgemeine Requestform heißt
`picross-editor-request-v2`, mit exakt `format,id,metadata,text,profile,reveal,
background,imports`. `metadata` ist bei einer ID die optionale Name/Kategorie-
Änderung mit mindestens einem von `name`, `category_id`, `visible` (Boolean), sonst eine Liste der unten definierten
Kategorien-/Metadatenoperationen. Alle Requestfelder sind vorhanden; nicht
verwendete Einzeländerungen sind null. `text` ist optionaler Rastertext,
`profile` bei Rasteränderung `line` oder `paired`, sonst auch null; Reveal ist
null oder `{upload}`, Hintergrund null oder `{status,upload}`. Für eine
ausgewählte neue Hintergrunddatei erlaubt die aktuelle Produktionsübergabe
zusätzlich exakt `rights={author,usage_basis,source,changes}` mit den tatsächlichen
Angaben nach PW-B; keine leeren/erfundenen Texte und kein `rights` ohne Upload.
Der gemeinsame Editorwriter schreibt dafür ausschließlich
`game/art/backgrounds/<id>.txt` im selben geprüften Plan/Journal. Ohne dieses
explizite Feld bleiben vorhandene Notices unverändert; ein fehlender TXT bleibt
zulässig. `imports` ordnet
nur benutzte Uploadschlüssel relativen neuen PNG-/SVG-Pfaden neben dem Request
zu. Eingaben und Plan liegen außerhalb des Inhaltscheckouts. Kein Akteur,
keine Herkunft, Bestätigung oder implizite Migrationsaktion. Die HTTP-Route
`/api/pe/v1/plan` überträgt diese fachlichen Werte mit dem aktuellen Index-
Token und sitzungseigenen bereits geprüften Uploadschlüsseln.

| Metadatenoperation | Exakte zulässige Requestfelder und Wirkung |
| --- | --- |
| `set_metadata` | `op,id` und mindestens eines von `name,category_id,visible`; verändert die genannten Metadaten einer vorhandenen Rätsel-ID. |
| `category_create` | `op,name`; erzeugt eine stabile ID `cat-` plus UUID-Hex und hängt die Kategorie nach der höchsten vorhandenen `order` an. Die separate Metadaten-Fach-API ergänzt diese erzeugte `id` in ihrem gespeicherten Plan. |
| `category_rename` | `op,id,name`; ändert nur den Anzeigenamen einer vorhandenen Kategorie. |
| `category_delete` | `op,id` und optional `reassign_to`; eine belegte Kategorie verlangt die vollständige Neuzuordnung auf eine andere vorhandene Kategorie. Ohne Belegung darf `reassign_to` fehlen oder null sein. |

Namen, IDs, Zuordnungen und Reihenfolge werden nach jeder einzelnen Operation
gegen den [Kategorienvertrag](../game/CATEGORIES.md) und den Bestandszustand des
Plans geprüft. Der Plan bindet die Runtime v9 und die betroffenen Einzelrecords.
Die CLI akzeptiert bei `id=null` eine Liste mit höchstens 10.000
Operationen; die Metadaten-Fach-API nimmt dieselbe Operationsliste direkt an.
Eine leere Liste ist ein No-op. Die HTTP-Route
beschränkt denselben Fall auf genau eine `category_*`-Operation. Bei `id=null`
sind `text,profile,reveal,background` stets null. Eine ausgewählte Rätsel-ID
verwendet stattdessen `metadata=null` oder das Name-/Kategorieänderungsobjekt.

Die logischen Formen sind geschlossene UTF-8-JSON-Objekte ohne Doppelschlüssel,
kanonisch mit abschließendem LF. Hashes sind SHA-256, Ganzzahlen keine bools.
Plan und entpacktes Journal sind auf 128 MiB begrenzt; einzelne Seiten auf
64 MiB, importierte Bilder weiterhin auf 32 MiB. Physisch speichert allein das
neue Journal die ASCII-Kennung `PICROSS-EDITOR-CHANGE-JOURNAL-V2` plus LF und
einen RFC-1950/zlib-Strom (Level 6) seines kanonischen JSON mit kanonischer Schlüsselsortierung.
Der Reader begrenzt bereits die Dekompression, verlangt genau einen vollständigen
Strom ohne Nachlauf und prüft die kanonische Rekodierung. Das vermeidet erneutes
Lesen der Base64-Vergrößerung der betroffenen Bildbytes; alte Journale werden nicht mehr als aktuelle Recoveryeingänge zugelassen.

| Form | Exakte Felder |
| --- | --- |
| `picross-puzzle-editor-plan-v1` | `format,action,id,entry,reads,changes,before,after,quality,plan_hash` |
| `action` | `metadata`, `images`, `raster`, `palette` or `palette-raster`, plus internal `info` for [stock intake](MOTIF_INFO.md#registered-stock) only. Kategorienpflege ist metadata mit id/entry null. |
| `entry` | Der aus dem ausgewählten Record abgeleitete Identitätseintrag, bei Kategorienpflege null. Er begrenzt technische Zielpfade, keine erneute Produktionsabnahme. |
| `reads` | Pfad → SHA-256 oder null für tatsächlich benötigte aktuelle Quellen/Abwesenheiten. Keine Namespace- oder Vollbestandsbindung. |
| `changes` | Pfad → exakt `{old,new}`; jede Seite Base64 der tatsächlichen Bytes oder null. Nur unterschiedliche Seiten, ausschließlich tatsächliche Schreibmenge. |
| `before,after` | Lesbare fachliche Vorschau der betroffenen Werte; keine zusätzliche Schreibautorität. |
| `quality` | null ohne Logikänderung; sonst der tatsächlich erzeugte Rating-/Proofbefund mit `method,checked,proof,baseline,proof_data,baseline_data`. `proof` und gegebenenfalls `baseline` sind Byte-Refs `file,bytes,sha256`; die zugehörigen `*_data` enthalten die tatsächlich geprüften JSON-Belege. Ohne Paired-Profil sind beide Baselinefelder null. |
| `plan_hash` | Kanonischer Hash aller anderen Planfelder. |
| `picross-puzzle-editor-journal-v1` | `format,action,id,entry,reads,changes,quality`; dieselben bereits vorbereiteten Quellen, Schreibseiten und gegebenenfalls Prüfbelege. |

Ein Zielpfad muss aus den drei Indexpfaden oder der ausgewählten Entry-ID und
ihren festen Definitions-/Bildstämmen herleitbar sein. Kategorienpflege
dürfen keine Einzeldateien schreiben. Keine freien Restorepfade, Spielstände,
Programmdateien oder fremden IDs. Quellen und vorbereitete Schreibseiten bleiben bytegebunden;
der Dienst bindet zusätzlich Sitzung, Plan-ID und zehnminütige Gültigkeit.
Ein sitzungseigener Worker hält höchstens die zwei ausdrücklich importierten,
einmal technisch geprüften Bytefolgen (15 Minuten) und einen vorbereiteten Plan
(zehn Minuten). Es gibt keinen Index-/Bestandscache und keine Leerlaufarbeit.
Jede neue Detail-/Planaktion liest ihre aktuellen kleinen Eingänge erneut;
Apply prüft den vorbereiteten Planhash und frisch die relevanten Altbytes.
Workerende verwirft die Vorbereitung, niemals ein offenes Recoveryjournal.
Der Browser hält nur bereits sichtbare Bilder der aktuellen Auswahl; reine
Kompositions- und Themeänderungen brauchen keinen erneuten Inhaltsread.
Ein alter sichtbarer Detailstand autorisiert kein Überschreiben neuer relevanter
Index-/Definitionsbytes. Metadatenänderungen hängen nicht an Raster-/Bildbytes.

Der gemeinsame exklusive Writerlock bleibt `content/.registration-pending.json`.
Die feste neue Journalstagingdatei heißt `content/.editor-change-journal.tmp`.
Beide werden gezielt geprüft. Keine Repositorysuche nach Journalen. Ein belegter
Lock oder fremdes/unklares Staging wird erhalten und blockiert neue Mutationen.
Vor der ersten Inhaltsänderung wird das vollständige Journal dauerhaft und
atomar ohne Ersetzen eines vorhandenen Locks veröffentlicht. Unter diesem Lock
werden alle relevanten Eingangs-/Zielaltbytes frisch verglichen. Vor jedem
Dateiersatz folgt ausschließlich dessen lokale Pfad-/Altbyteprüfung; Runtime
zuletzt. Kein erneutes Lesen sämtlicher Abhängigkeiten je Schreibziel.
Ergebnisse werden gezielt zurückgelesen. Flush und atomare Veröffentlichung
bleiben Pflicht. Ein No-op erzeugt weder Journal noch neue Dateien oder mtimes.

Recovery validiert Form, Pfade und alle betroffenen Zustände vor Mutation und
stellt nur exakt eigene Alt-/Neu-/belegbare temporäre Bytes wieder her. Fremde
Bytes stoppen mit erhaltenem Journal. Wiederholung bleibt möglich, Runtime
wird zuletzt zurückgestellt. Ein verlorener Browserabschluss allein löst keine
Recovery aus; frischer Readback entscheidet zwischen erledigt und offen.
Die gemeinsamen Recoverydispatches erkennen diese Generation ausdrücklich.

The internal `info` action requires one selected ID. It binds exactly the category file, runtime, record, definition and actual reveal under the same lock. Only the canonical record can change, limited to format and the approved pair. Quality is null. The generic plan input rejects this action. Recovery verifies the same closed delta and dependencies without a desk. All other actions preserve the pair, including when a context change suspends its use.

### RGB maintenance by chat or CLI

Use [PALETTE-A](https://github.com/venomenon328/picross/issues/1401#palette-a) for one registered puzzle in a development checkout. Read the selected ID, current source commit and local edits first. Confirm the intended old palette against `detail`. Resolve conflicting instructions before planning. Show the actual comparison before applying and follow the owner's order separately for application and publication. Leave unregistered PW candidates in PW.

| Input or result | Contract |
| --- | --- |
| CLI `detail` | Adds `record_sha256` for the selected canonical record. The existing `definition_sha256` binds the entire original palette and grid. HTTP detail exposes the same hashes. |
| `picross-editor-request-v3` | Exactly `format,id,record_sha256,definition_sha256,updates`. Use the two lowercase SHA-256 values from the same detail. Supply 1–8 objects with exactly `id,from,to`. Each ID is a distinct existing foreground integer 1–8. Both colors are opaque sRGB `#rrggbb`, case insensitive. Check all old values. Store changed colors as six lowercase digits. Keep unchanged bytes including spelling. No metadata, image, cell, ID or symbol edits. |
| Plan and journal | Action `palette`, quality null. Bind both indexes, one record and its definition. No-op writes nothing in the checkout. Otherwise change just the definition and record. The writer derives the delta from actual bytes on apply and recovery. It accepts only the expected RGB values with the corresponding definition and rating source lengths and hashes plus the recomputed rating hash. Check the unchanged runtime row. No deduction, reassessment, revision increment or save reset. |
| `before,after` | Each has `definition,assessment,affected_cells,save,visual_review`. Use the [P-B1 report](../../tools/puzzle_production/README.md#p-b1-palette-diagnosis-and-p-b2-gates) with runtime ID and revision, source ID `runtime`, actual definition hash, `c1`…`c8` and `empty`. Count all used pairs. List affected cells as one-based row/column pairs. Save is `preserved`. Visual review stays `not_checked`. |
| Review | Inspect both paper views, motif, small clue digits and all warning pairs under [Quality §§8.4–8.5](../production/PUZZLE_QUALITY.md#84-verbindliche-berechnung-und-randwerte). Record the visual decision separately with the plan hash. Approximate German labels use the nearest Oklab reference for display only. Hex values govern. Negative pairs block a change. PE accepts no inherited exception or free-text override. Choose more distinct colors and plan again. |

PowerShell 7 example from the code root with an isolated registered two-color fixture. Replace the ID and expected values only after reading the intended target. Use a fresh external directory. The preview command verifies the plan and sources and emits standalone HTML.

```powershell
$root = (Get-Location).Path
$work = New-Item -ItemType Directory -Path (Join-Path $env:TEMP ([guid]::NewGuid()))
$cli = "tools.puzzle_production.editor_cli"
git status -sb
git rev-parse HEAD
$d = python -m $cli detail --target-root $root --id pz-current | ConvertFrom-Json
$d.raster.palette
@{
  format = "picross-editor-request-v3"
  id = $d.detail.id
  definition_sha256 = $d.definition_sha256
  record_sha256 = $d.record_sha256
  updates = @(
    @{ id = 1; from = "#202020"; to = "#123457" }
    @{ id = 2; from = "#dd6600"; to = "#fabcde" }
  )
} | ConvertTo-Json -Depth 4 | Set-Content -Encoding utf8NoBOM "$work/request.json"
python -m $cli plan --target-root $root --request "$work/request.json" --output "$work/plan.json"
python -m $cli preview --target-root $root --plan "$work/plan.json" > "$work/preview.html"
if ($LASTEXITCODE -eq 0) { Invoke-Item "$work/preview.html" }
```

Only after review and an order to apply, compare the plan hash against the preview and run

```powershell
python -m $cli apply --target-root $root --plan "$work/plan.json"
python -m $cli detail --target-root $root --id $d.detail.id
git diff --stat
```

Read back after a lost response. Only for a confirmed interrupted transaction, with no active writer, run `python -m $cli recover --target-root $root` and read the detail again. Recovery rolls back the bound changes. For a repeat, build a fresh request with today's hashes and current RGB as `from`. A stale request fails even if the desired colors are already present.

### Add, merge or remove colors by chat or CLI

[PALETTE-B](https://github.com/venomenon328/picross/issues/1401#palette-b) uses the same registered source, review, preview, apply and recovery steps as [RGB maintenance](#rgb-maintenance-by-chat-or-cli). The PE sends the complete matrix form from §11.2. The service supplies v4, mapping=null and cells=null. A net RGB-only edit uses the same delta checks as v3. Confirm the full old palette and grid in `detail`. Before applying, show the ID, both modes, symbols, colors, assignments, affected cells, clues, warnings and save consequence from the verified plan.

The closed `picross-editor-request-v4` has exactly these required fields.

| Fields | Meaning |
| --- | --- |
| `format,id,record_sha256,definition_sha256` | Use v4 and the same ID and source bindings as v3. |
| `colors` | Complete ordered array of 1–8 opaque sRGB strings as in v3. Position 1…K is the final ID. Assign every color or omit it and adjust the target IDs. No implicit removal, approximation or exception carry-over. |
| `profile` | `line` or `paired`. |
| `mapping,cells,matrix` | Choose exactly one of the two forms below. All numbers are integers. Target 0 explicitly clears a cell. Dimensions stay fixed. |

1. Set `matrix=null`. Supply one `mapping` element per original foreground ID in numeric order. Each element is a final ID or 0. Read every source cell once. Empty stays empty. Then assign the explicit `cells` array (possibly empty) of exact `{row,column,id}` objects in final IDs, with unique one-based positions. For example, removing old 2 into old 1 and moving old 3 into position 2 uses `[1,1,2]`. No cascading replacement.
2. Set `mapping=null,cells=null`. Supply the entire rectangular `matrix` of final IDs in row order, including empty cells.

For the two-color example above, substitute this request before running `plan` and `preview`. It fills the empty center with a third color and changes the first RGB.

```powershell
@{
  format = "picross-editor-request-v4"
  id = $d.detail.id
  record_sha256 = $d.record_sha256
  definition_sha256 = $d.definition_sha256
  colors = @("#000000", "#dd6600", "#00ffff")
  profile = "line"
  mapping = @(1, 2)
  cells = @(@{ row = 2; column = 2; id = 3 })
  matrix = $null
} | ConvertTo-Json -Depth 5 | Set-Content -Encoding utf8NoBOM "$work/request.json"
```

With identical final numeric cells and ID set, v3 delta rules apply, preserving symbols and skipping analysis even for a net no-op. Otherwise `palette-raster` assigns A…H by final ID, stores lowercase RGB, derives clues, sets `mono` for one used color or `color` for 2–8, and increments raster and rating revisions once. Both views add `mode`, set `save=restart` and list cells whose ID or RGB changes. The after view adds `assignments` with each source ID and the sorted destination IDs actually reached. Warn about the [older save restart](#93-sicherer-automatischer-save-neustart) even when the picture looks unchanged.

Check all used target pairs before analysis. Require a complete independently verified deduction ending at this matrix and a fresh active assessment. Bind the method default in addition to the v3 reads. Write only definition, record and any changed runtime projection together. Preview, apply and rollback validate the actual delta, proof and assessment bindings without rerunning the solver. Retry with fresh detail and the final assignments after a confirmed write.

### 13.3 Aktive Quellen

Der Rätselrecord enthält Name, Kategorie, Modus sowie Reveal- und Hintergrundentscheidung nach [RI-ONE §2](../production/PUZZLE_INTEGRATION_SINGLE_PATH.md#2-current-content-as-the-only-stock-authority).
Die Runtime v9 projiziert die Spielerwerte. Nur eine tatsächliche Bildänderung erhöht die betroffene Bildrevision.

Der Editor führt keine automatische Migration aus. Runtime-/Rätselrevision,
Slots, Bewertung und Datum bleiben bei Bild-/Metadatenpflege gleich. Rasteränderung
verwendet das vorhandene Analyzer-/Proofverfahren für die betroffene neue Logik;
aktuelle Bildquellen werden an die neue Definition gebunden. Proof und gegebenenfalls
Baseline liegen im privaten Plan/Journaleingang, kein neues dauerhaftes Rasterpaket.
Unabhängige Verifikation bleibt vor Apply Pflicht; Recovery analysiert nicht neu.

### 13.4 Oberfläche, Einstellungen und Nachweise

**Atelier.** Keep the motif, stable ID, edit state and primary action together. Search exact IDs before name substrings within category and visibility filters. Keep name and category sorting local. Render only visible rows plus a small buffer. Scroll the list separately. After saving or discarding, keep filters, order and the nearest possible position. Mark an open detail outside the results. Focus its list position or the nearest remaining row without opening it. Use search for an empty list. Arrow keys move focus, Enter or Space opens. Return focus to the trigger on cancellation.

Fit the whole game paper, effective drawing and proportional reveal beside the actual grid with palette, empty cells and lines. Preserve artwork across themes. Allow independent grid zoom. Invalid text reports row and column and clears the canvas. Check both themes at 960×680 and 1600×1000 at 100%, with visible focus, adjacent checkbox labels, no horizontal page scroll and at least 4.5:1 text contrast.

Show German help in the active dialog or at the field, focus the first error and keep technical detail separate. Stage picker and drop inputs only after validation. A failed replacement retains the previous validated import and other edits. Sending a new upload invalidates a checked plan.

`config.json` outside the content checkout contains `checkout,port,theme,auth`
and `codex_work_root`. `theme` is `light` (also when absent) or `dark`; `auth`
follows §16. Missing `codex_work_root` reads as `E:\Zeuch\Coding\picross_codex`.
The root is a literal absolute Windows directory path (drive-rooted or UNC),
1–1024 characters, without surrounding whitespace or C0/C1 controls; null and
relative paths are invalid. No variable or tilde expansion. The serialized
configuration stays within the existing 4096-byte limit.

The KI-Auftrag area exposes “Lokaler Arbeitsordner für Codex” with explicit save.
This program preference is independent of the content stock, checkout and PW.
Serialized atomic updates preserve all other preferences; invalid input writes
nothing. Restart, port changes and the existing update path preserve the value.
Settings and prompt creation neither access/create the output directory nor
start a worker or mark content dirty. Image prompts use the saved value (§18);
`POST prompt` gains no caller-supplied path field.

Die begrenzten Zugriffs-, Konflikt-, Recovery-, Metadaten- und Einstellungstests
prüfen diesen Vertrag mit synthetischen Daten. Historische Messbudgets und
Einführungsproben stehen in [#640](https://github.com/venomenon328/picross/issues/640);
sie sind keine erneute Abnahme eines bloßen Dokumentationsumbaus.


## RI-ONE · Abschluss aktueller Quellen

Für ausgewählte abgeschlossene Arbeit gilt [Authoring Schritt 5 §9](../production/authoring/PUZZLE_AUTHORING_STEP_5.md#9-produktionsabschluss-und-bereinigung).
Aktuelle Definitionen, Bilder, Notices, Ratings und Datumsdaten bleiben erhalten.
Kein neuer Receipt und kein Nachproduzieren entfernter Originale. Fachlich eigenständige
Bild-/Rasteränderungen bleiben eigene ausdrückliche Änderungsaufträge.

## 14. PE-APP-A · feste Windows-Produkt- und Releasebindung

Vertrag vor konsumierendem Code gemäß [#691 / PE-APP-A](https://github.com/venomenon328/picross/issues/691#umsetzungsvorbereitung-pe-app-a).
Der bestehende gezielte Editor aus §13 bleibt unverändert. MSI und portable
Diagnoseausgabe enthalten dieselben privaten Programmbytes; der Entwicklerstart
bleibt nutzbar. Der clientseitige Updateweg steht in §15.

Die neue feste PE-Distribution verwendet die [D-Formen und Betriebsregeln](PRODUCTION_UPDATES.md#pw-isolation-d--pw-pe-distributionsbindung). Die unten beschriebenen v1-/v2-Formen gelten für die Altveröffentlichungen.

Die feste PE-UpgradeGUID lautet `6A6CBDE3-60BA-4A72-A44E-D1F3AF186985`.
ProductCode ist UUIDv5 dieser GUID und der Version. Programmziel ist ausschließlich
`%LOCALAPPDATA%/Programs/PicrossPuzzleEditor`, Zustand bleibt
`%LOCALAPPDATA%/PicrossPuzzleEditor`. Registry und produktweites Running-Ereignis
verwenden `PicrossPuzzleEditor`; PW-Identitäten bleiben unverändert.
Installation, Upgrade und Uninstall verändern ausschließlich eigene Programmdateien
und Links. Alle laufenden PE-Instanzen veröffentlichen das Lebenszeichen vor
Einrichtung bis nach vollständigem Writer-Drain, unabhängig von Checkout/--state.
MSI prüft es und reale Dateibelegungen ohne Kill oder erzwungenen Neustart.

PE verwendet exakt die geschlossenen Feld-/Byte-/Asset-/Prüfformen des
[PW-Updatevertrags §6](PRODUCTION_UPDATES.md#6-app-b1--signierte-autorität-und-feste-roots),
mit folgenden ausschließlich festen Ersetzungen: `picross-pe-release-v1`
als unsignierte Bauprovenienz, `picross-pe-release-v2` als ausschließlich vom
Publisher erzeugte Updateautorität, `picross-pe-signature-v1`,
`picross-pe-trust-v1`, Signaturdomäne ASCII `picross-pe-release-v2` plus NUL.
Tags heißen `pe-vX.Y.Z`, MSI `Picross-Bestandseditor-X.Y.Z-windows-x64.msi`.
The portable baseline is 0.2.0. MSI versions start at 0.2.1 and
advance through 0.2.68 before the [manual switch to 0.7.69](PRODUCTION_UPDATES.md#build-070), preserving the
[permanent PE reservation](PRODUCTION_UPDATES.md#pe-rec-066).
PW-Kandidaten sind in PE und PE-Kandidaten in PW unzulässig. Feste Produktadapter
kommen aus dem Programmpaket, niemals aus Inhaltscheckout oder Updateauftrag.

Der feste PE-Trust enthält denselben bereits freigegebenen öffentlichen
Ed25519-Root wie PW, mit eigener Format-/Signaturdomäne. Keine Schlüsselerzeugung,
keine dynamische Rootübernahme. `PE_RELEASE_ENABLED` und
`PE_UPDATE_SIGNING_ENABLED` sowie das vorbestehende exakt Main-only-Environment
`pe-app-release` sperren Veröffentlichung bis zum gesonderten Betriebsauftrag.
Nur dessen Publisher erhält `PE_UPDATE_SIGNING_KEY`; es muss zur festen Wurzel
passen. Die Implementierung allein autorisiert keine Änderung dieser Betriebsfreigaben.
Der tatsächliche Aktivierungs- und Abnahmestand steht in #691.

Der getrennte PE-Workflow prüft erfolgreiche Main-Push-Package-CI, aktuellen Head,
Payload und veröffentlichte PE-Autorität vor Bau und Veröffentlichung. Gleicher
Payload ist No-op; Diagnose-Dispatch kann nie veröffentlichen. Draft-first,
Rückdownload sämtlicher Bytes, monotone Versionierung, Teilupload-Recovery und
Rennschutz verwenden denselben Code wie PW. Kein PE-Pflichtmodul in Package CI.
The fingerprint binds every effective code/data/collector/Analysis input, paper
and frame resource, guide, pin and license; unknown potential inputs fail. Test
fixtures are neither frozen nor copied as method sources. The productive
difficulty method Orientation v3 and its stored rating follow
[SD2-Integration](../difficulty/SD2_INTEGRATION.md).
PE includes the complete new method, no old calculation resources, and proves
new raster calculation versus unchanged old-value maintenance in its frozen diagnostic,
under the [Windows build contract](../../tools/production_workspace/WINDOWS_BUILD.md).

Das [PE-App-Symbol](../../tools/puzzle_editor/assets/editor.ico) ist ein eigener
Fingerprintinput. Die Windows-EXE, das native Auswahlfenster, der
MSI-Programmeintrag und beide Verknüpfungen verwenden dieselben Symbolbilder.
Der gemeinsame Builder wählt die ICO-Datei aus der festen Produktidentität.

Die technischen und persönlichen Einführungsnachweise werden in
[#691](https://github.com/venomenon328/picross/issues/691) geführt. Eine MSI-Inspektion
ersetzt keine persönliche Installations-/Bedienprobe und keine Betriebsfreigabe.


## 15. PE-APP-B · Startgate und sicherer Wiederanlauf

Vertrag vor konsumierendem Code gemäß [Paketentscheidung #691](https://github.com/venomenon328/picross/issues/691#umsetzungsvorbereitung-pe-app-b--startgate-selbstupdate-und-sicherer-wiederanlauf).
Der gemeinsame PW-Client, Verifier, private Stage und C#-Helfer verwenden nur
fest eingebaute PW-/PE-Adapter. PE bleibt an pe-v0.2.x und pe-v0.7.x, eigene MSI-Identität,
Programmpfad und PE-Trust gebunden; Datencheckout und --state liefern keine
Programmautorität. PW-Wireformen und sein aktiver Releasebetrieb bleiben erhalten.

Das native Auswahlfenster erscheint zuerst. Eine eigene ausdrückliche Zustimmung
liegt unter --state/.updates/app-updates.json, mit der geschlossenen Form
picross-app-update-preference-v1 und ausschließlich format,enabled (Boolean).
Fehlende oder ungültige Zustimmung erlaubt keinen Netzabruf. Portable, Entwickler,
Worker und Service führen kein Installationsupdate aus. Nach Zustimmung höchstens
eine nebenläufige Prüfung vor der ersten Editor-/Browseraufnahme. Pfad und Port
bleiben bedienbar. Ohne Update fortfahren verwirft diesen Versuch, erhält aber
das Opt-in. Erst die atomare GUI-Übernahme des READY-Helfers sperrt Skip/Opt-out.
Ohne Update oder bei Fehlern wird der manuelle Editorstart freigegeben; kein
Gitrefresh, automatischer Editorstart oder weiterer Versuch in dieser Instanz.

Anonyme HTTPS-, Katalog-, Signatur-, Versions-, Asset-, Byte- und Zeitgrenzen
entsprechen [PW §7](PRODUCTION_UPDATES.md#7-app-b2--client-übergabe-und-abschluss).
Signiert bestätigte Gleichversion verlangt erneut dieselbe lokale MSI-/Source-/
Fingerprintidentität und meldet ausschließlich: Keine neuere Appversion
veröffentlicht. Keine lokale Manifestautorität aus Kandidatenbytes erfinden.
Eigene flache Stages, Pending und Ergebnisse liegen ausschließlich in .updates;
PW-Zustand bleibt getrennt. Fremde Dateien verhindern Bereinigung. Unbestätigte
Aufträge werden niemals wieder ausgeführt, Fehler nennen den manuellen Weg.

Der gemeinsame Helfer wird mit fester PE-Identität separat kompiliert. Sein
picross-pe-update-handoff-v1 verwendet die geschlossene PW-Feldmenge plus selection; no_browser
ist für PE immer true. state_hashes bindet config.json (Hash oder sichere
Abwesenheit) und .updates/app-updates.json. Die echte Elternprozesshandlebindung,
Benutzerprüfung, verifizierten Programm-/MSIbytes und noncegebundenes READY/GO
bleiben Pflicht. PE-Konfiguration samt Checkout, Port und Theme bleibt bytegleich.
selection ist ein kanonischer ASCII-JSON-String mit genau checkout und port als
Anzeigestrings (höchstens 8192 bzw. 16 Zeichen). Er erhält auch ungespeicherte
Auswahl und CLI-Vorgaben, ohne config.json zu schreiben. Änderungen zwischen
Snapshot und GUI-Übernahme verwerfen den Versuch. GUI-Eingaben beeinflussen
keine Installationsautorität. Nach READY: Service-/Writer-/HTTP-
Drain, vollständiger Abschluss eigener Threads und Desktopfinally; erst danach
GO. Der Helfer wartet zusätzlich auf das echte Ende des alten Prozesses samt
InstallInterlock. Andere PE-Instanzen und fremde Dateibelegungen sperren MSI.
Kein Kill, Elevation, erzwungener Reboot oder Update während einer Transaktion.

Erfolg verlangt MSI-Exit 0, neue registrierte Version, neue EXE-Bytes und einen
neuen authentisierten nativen PE-Start. Eine private zufällige Windows-Pipe
bindet den vom Helfer selbst gestarteten Prozess mittels echter Client-PID,
frischer Challenge und HMAC-SHA256 mit ausschließlich vererbtem Einmalgeheimnis.
Die Antwort bindet pid,commit,state,selection,challenge und den Hash beziehungsweise die
Abwesenheit von config.json. Antwort erst aus dem laufenden nativen Fenster;
kein HTTP-Editorstart, PID-/Fensterexistenzorakel oder Browserstart. Pipe und
Geheimnis sind flüchtig, nicht in Konfiguration, Logs oder Updateaufträgen.
state ist der SHA256 des UTF-8-Zustandspfads, selection der SHA256 des ASCII-
Auswahlstrings. Der neue Prozess verwendet denselben --state und erhält selection
nur über seine private Startumgebung; Theme bleibt aus unveränderter Konfiguration. Fehlende Bestätigung bleibt unconfirmed.

Technische Kandidatenprüfung, unabhängiges Review, persönliche Windows-/
Bedienprobe und Betriebsfreigabe werden in #691 getrennt nachgewiesen.
Dieser Vertrag allein autorisiert keine Erstpublikation oder Updateinstallation.

## 16. PE-PFLEGE-B · eigener Bestand und Veröffentlichen

Entscheidung in [#1115](https://github.com/venomenon328/picross/issues/1115):
Der PE arbeitet mit einem eigenen Bestand und integriert gespeicherte Änderungen
ohne manuelles Git. Code: `tools/puzzle_editor/stock.py` und `publication.py`.

| Gegenstand | Verbindliches Verhalten |
| --- | --- |
| Bestand | `--state/bestand`: flacher Git-Speicher `objects.git` (nur main, Tiefe 1, öffentlicher Abruf ohne Anmeldung) und abgekoppelter Arbeitsstand `daten`. `stock.json` bindet den main-Stand und die Zahl angewendeter Einträge. Einrichtung beim ersten Start; eine abgebrochene Einrichtung wird nur mit eigener Markierung neu begonnen. `--root` bleibt Entwicklermodus ohne Bestand. |
| Pflegeliste | Jede übernommene Änderung wird als Eintrag gespeichert: Editorrequest, importierte Bildbytes und SHA-256 alt/neu der eigenen Pfade (ohne `categories.json` und Runtime). Eine neue Kategorie behält ihre erzeugte ID. |
| Eigene Änderungen | Der Arbeitsstand darf vom gebundenen main nur um die Pfade angewendeter Einträge mit genau deren Endhash abweichen; jede fremde Abweichung blockiert. Nur dann darf der PE ihn verwerfen und neu setzen. |
| Aktualisieren | main abrufen, Arbeitsstand auf main setzen und alle Einträge der Reihe nach über den Editorwriter neu planen und anwenden. Ein Eintrag gilt nur, wenn seine Altbytes auf main unverändert sind und der neue Plan exakt dieselben eigenen Pfade und Neubytes ergibt; sonst Konflikt. Ohne offene Einträge aktualisiert der PE beim Öffnen automatisch. |
| Konflikt und Verwerfen | Ein Konflikt hält die Anwendung an; Bearbeiten ist bis zur Klärung gesperrt. Before dropping, POST `stock/drop/preview` with `{name}` returns format, selection and the ordered affected entries (id, summary, imports boolean). Include transitive file and category dependencies. Show every affected entry and warn about import copies. Cancel writes nothing. Only after confirmation POST `stock/drop` with `{name,selection}`. Before reset or deletion, recompute the session binding to stock state, ordered queue and selected entries. Reject changes. Drop only the confirmed set and rebuild the rest. |
| Veröffentlichen | Aktualisieren, dann genau ein Commit mit dem frischen main als einzigem Elternteil über die GitHub Git Data API: Blob- und Baumhashes werden lokal berechnet und müssen GitHubs Ergebnis exakt entsprechen; der Commit wird zurückgelesen, der Branch `pe/pflege-<UTC>-v<Versuch>` nur neu angelegt. Choose the branch before building the tree. Allow only queued paths and both indexes under `content/`, `game/data/` or `game/art/`, plus the [branch plan](../ci/CI_WORKFLOW_V2.md#package-plan). Resume the journal with its bound branch, tree and commit. A new conflict attempt uses its own branch and plan. |
| CI-Plan und PR | `development-ci-plan/v1` mit #1115, ohne Module (Player-Build und Pflichtprüfungen laufen). Der PR listet die Änderungen. |
| Merge | All head checks must finish without errors. Require the latest successful Package CI PR attempt, its successful `docs`, verification and `ci-required` jobs and matching head checks. Compare the checkout step to the current PR, head, main and test merge with parents [main, head]. Compare the gate step's plan path and SHA-256 to the journal tree. Recheck the attempt and PR against current main immediately before the head-bound squash. Read back the merge. Only a confirmed conflict permits closing the own PR and retrying on fresh main (three attempts in total). |
| Abschluss | Eigene Pfade im Mergecommit mit den Bestandsbytes vergleichen, Bestand auf main setzen, Pflegeliste leeren, eigenen Branch löschen. Der Zustand `veroeffentlichung.json` macht jeden Schritt nach Neustart fortsetzbar. |
| Anmeldung | Wie im PW wählbar: aktive GitHub-CLI-Anmeldung (Standard) oder Umgebungstoken; gespeichert als `auth` in `config.json`. Der Token verlässt den PE-Prozess nur in der GitHub-Anfrage. |

For palette changes keep the v4 request, original record and definition hashes and full target matrix in the ordinary queue. Replay through §13 and compare the actual file hashes. Show ID, target colors, affected count and save impact in the queue and publication confirmation. A no-op creates no entry.

**Browser state.** The applied prefix is confirmed. Mark only the first remaining entry as blocked and later entries as waiting, untested. Lock editing while replay is blocked or a publication is pending. Keep the drop preview available for replay conflicts. For a publication, show its journal step, branch and confirmed PR number if present before confirmation. In `ci` the merge outcome is unknown. Resume that operation through the normal publisher, read the PR first and check the merge and local completion before reporting success. Content recovery (§13.2) is a separate explicit decision.

**Resume.** A missing, stale or failed check keeps the PR open. After a base change, obtain a fresh PR event for this head and base, then publish again. Rerunning the old event cannot update its checkout. A changed attempt or PR stops the merge. GitHub's squash request binds the head. It cannot lock main between the final read and the request.

**Unmerged singleton journal.** The updated PE stops before creating another ref, PR or merge. The owner can restart deliberately as follows.

1. Stop PE. Check the original branch, commit and tree against `bestand/veroeffentlichung.json`, including after a lost ref response. Look up any PR for that branch even if its number is missing. Stop on ambiguous ownership, different bytes or an uncertain merge. A confirmed merge only needs normal completion.
2. If present, close only the verified own unmerged PR without merging. Keep the original branch and commit. Once non-integration is confirmed, move the unchanged journal to a unique backup outside `bestand`. Keep the stock and entire `pflege` queue intact.
3. Restart the updated PE and publish the queue again. PE fetches main, replays the entries and checks their bytes before creating a new attempt with its own branch and plan. Resolve any replay conflict first. Only the new PR's fresh checks can qualify it for merge.

**Integrated elsewhere (PE-LOKALABSCHLUSS-A, [#1300](https://github.com/venomenon328/picross/issues/1300)).** A `ci` journal whose own PR was closed without merge can be finished locally when main already holds its changes. Code: `tools/puzzle_editor/integrated.py`. The normal resume names this option when it finds the PR closed.

| Step | Binding behavior |
| --- | --- |
| Check | POST `stock/integrated/check` with `{auth}` runs as a task and writes nothing to stock, queue or journal; it only fetches Git objects. Allowed only for a `ci` journal with PR number. The PR must match number, repositories, `main` base, branch and journal head, and be `closed` with `merged=false` and no `merged_at`. Open or merged PRs keep the normal flow. A missing remote branch does not matter. Any API error or unclear identity blocks. The journal commit must have the journal tree and the base as its only parent. |
| Local proof | The queue must equal the journal entries and summaries in order, be fully applied on the journal base, and match the worktree (`check_own`) and the stored import copies. A pending content recovery or motif intent blocks. The journal tree must hold the local final bytes of every own path and both shared indexes. Any local index deviation blocks before confirmation. |
| Compare | Bind the fresh main SHA. Per own path, the last entry of the whole queue counts, deletions included; main must hold exactly those bytes. Compare both indexes from the original journal tree per affected puzzle ID (runtime row) and category ID (catalog and runtime entry), including the categories of affected puzzles, deletions and remaining references to a deleted category. Other main additions are allowed. An empty path set is no proof. Plans, merge history, PR titles and comments are ignored. |
| Preview | Original PR, checked main, every entry with its result and reasons, and the import copies that completion deletes. Without a complete proof there is no selection and nothing changes. |
| Complete | POST `stock/integrated/complete` with `{auth, selection}`. The selection is an HMAC of the session over journal bytes, stock state, queue, entry digests, main, PR state and result. Re-run the whole check first; any change needs a new check. Then record `integrated` (main, PR) in the journal, verify that every worktree path holds the own final, the old base or main's bytes, and check out the confirmed main. Each shared index must match the journal tree or the confirmed main. Git prepares the target index away from the live index. The PE binds the prepared index and detached HEAD files to the journal and reserves Git's `index.lock` and `HEAD.lock` via hard links to those files. Under the OS-owned editor instance lock, the PE rechecks each file immediately before atomically installing the required blob bytes and publishes the index and HEAD through their locks. Clear the queue, set the stock to main and write `letzte-veroeffentlichung.json` with `merge: null` and `integrated`. Delete the journal last. |
| Restart | A journal with `integrated` blocks publish and update. Start the service and return a resume preview even if an interrupted checkout has left the catalog inconsistent. Completion checks the transition bytes and continues exactly the recorded main. A remaining Git lock is owned only if its file identity and bytes match the prepared journal-bound file. A foreign or unprovable lock blocks the completion and is preserved. No child Git checkout can outlive the editor's instance lock and write the worktree. All invocations through the stock Git runner disable optional locks, so status and comparison readers cannot refresh the live index or replace a journal-bound index file. Clean up the bound lock files only after verifying the target Git state and indexes. The normal catalog readback is required after completion. No automatic action at start. |

GitHub stays read-only on this path: no push, ref, PR, merge, close or branch deletion.

Die Merge-Freigabe ist die ausdrückliche Bedienhandlung „Änderungen
veröffentlichen“ des Eigentümers. Die persönliche Bedienprobe erfolgt am
produktiven PE.

## 17. PE-PFLEGE-C · Rastervorschläge ohne KI

Entscheidung in [#1115](https://github.com/venomenon328/picross/issues/1115):
Rasterpflege braucht keine KI und keinen Wiedereinstieg in die Produktion.
Code: `tools/puzzle_production/editor_raster_offer.py`.

| Gegenstand | Verbindliches Verhalten |
| --- | --- |
| Quelle | Das aktuelle Abschlussbild (Hash gegen den Record geprüft) oder ein geprüfter, noch nicht gespeicherter PNG-Import. SVG wird nicht gerastert. |
| Rasterung | Der deterministische Sweep aus #1054/#1105 mit der unveränderten Palette des Rätsels: Farbe per Mehrheitsklasse, Monochrom per Flächenschwelle um Otsu. Größen von zwei Dritteln (mindestens 5) bis zwei Linien über dem aktuellen Raster, leere Randlinien entfernt. Bereinigte Varianten (Stufe 1 und 2) verschmelzen Einzelzellen und kleine Innenlöcher mit ihrer Umgebung. Farbige Vorschläge dürfen weniger Farben nutzen, nie neue. |
| Angebot | Höchstens acht Vorschläge, je Größe der beste originalgetreue und bereinigte. Angeboten wird nur, was sich vom aktuellen Raster unterscheidet und einen unabhängig verifizierten vollständigen Deduktionsnachweis hat. |
| Übernahme | Ein Klick setzt nur den Rastertext. Prüfen und Übernehmen laufen über den normalen Rasterplan (§13) mit erneutem Nachweis und Rating; Hintergründe und Bilder bleiben unberührt. Im eigenen Bestand wird die Übernahme wie jede Änderung gespeichert und veröffentlicht (§16). |

The offer uses the stored palette. Editing colors clears offers and hides generation until reset or fresh detail. Never apply a stored-palette suggestion under renumbered IDs.

## 18. PE-PFLEGE-D · KI-Aufträge für ChatGPT oder Codex

Scope: short maintenance prompts, without a production run or record.
Decisions: [#1115](https://github.com/venomenon328/picross/issues/1115) and
[PE-PFLEGE-D2](https://github.com/venomenon328/picross/issues/1126); delivery status stays there.
Code: `tools/puzzle_editor/prompts.py`.

| Subject | Contract |
| --- | --- |
| Context | Target (reveal, background or raster), puzzle name, stable ID, category, grid size, bound main stock commit, asset links, owner's wish and the applicable REVEAL/BACKGROUND/RASTER norm link. Assets and existing image norm links remain bound to the stock commit; norms are linked, not copied. |
| Image output | Read `codex_work_root` from program settings. Each reveal/background prompt supplies that root and the concrete absolute final file path, using UTC at prompt creation for its filename. Add only [§18.1](#181-pe-image-files) as the mandatory storage source, with an explicit instruction to read that subsection. Link it on current main, independently of the stock commit, which may predate D2. Do not copy its rules or add the full PE/development/production manuals as required reading. |
| Raster | Include the palette and displayed raster text. For an edited palette require the current plan handle, compare both source hashes and the displayed colors and matrix with the request, and attach plan and definition hashes. A raster prompt without a handle must use the stored colors. For raster output, return exactly one code block in the PE raster format. No image output parameters or storage source. |
| Return | Images follow §18.1, then the owner drops the file into the appropriate PE image input. Paste raster code into the raster input. Use normal check/apply (§13) and stock publication (§16). |
| Local changes | Warn when the puzzle has unpublished entries: asset links show the bound main stock version. |

### 18.1 PE image files

Scope: final files from PE reveal/background prompts. The linked image norm
owns artwork and PNG requirements; this subsection owns naming and delivery.

| Item | Rule |
| --- | --- |
| Filename | `<id>_<target>_<timestamp>.png`: use the unchanged stable puzzle ID, target `reveal` or `background`, and the prompt's UTC timestamp `YYYYMMDDTHHMMSSZ`. Never derive the ID from the display name. |
| Codex | Save under `<work_root>\pe\<id>\` at the absolute path supplied in the prompt; create directories as needed. If the configured root is unavailable, report the path conflict and stop. No silent fallback. Return the actual full absolute file path. |
| Collision | Never replace an existing file. Before `.png`, append the next free suffix `_02`, `_03`, …, including when repeating the same prompt. |
| Codex temporary work | Use an owned, unique subdirectory below the work root; final files go to the Codex location above. Cleanup covers only the execution's own temporary files. |
| ChatGPT | Provide one downloadable PNG using the same filename convention. Do not claim that it was written to the user's local Windows path. |

## German motif information

**Motivinformationen** opens the current stable ID directly, including hidden puzzles, or starts with the list if there is no selection. Read the local version, keeping unsaved maintenance fields separate. Confirm before abandoning unsaved editorial input. Cancellation preserves input and focus.
Use the [editorial guide](MOTIF_INFO.md) for all copy and evidence. See the
[operator steps](../../tools/puzzle_editor/README.md#motivinformationen) for recovery.
The leading record remains the only content authority. The private SQLite desk
`--state/motif-desk.sqlite` stores events and exchange bindings outside the checkout.
Its current response token per ID also binds the checkout, stock state and five
input hashes. Keep it separate from CLI desks. Only the local ID selection reads
the definition and reveal. Listing checks records against runtime and uses the
latest event per ID, with the [translation workspace](#translation-workspace)
target precedence and model evaluation. Search and filter in the browser.
A suspended source has an old pair but no active German language row text.
A local review, an applied queue entry and integration on main are distinct.

### Note actions

Use §11 POST transport under `/api/pe/v1/notes/`, HTTP 202 and the normal worker
and status protocol. JSON request limit 256 KiB, resulting record limit 128 KiB.
All inputs are closed. Except for list and open, send `id,view` plus only the
fields below. The worker binds the latest view to the session, complete current
inputs, event and generation. New stock operations invalidate it. Tokens are
opaque 32-digit lowercase hex. Each write rechecks the live state.

| Action | Additional fields | Job result |
| --- | --- | --- |
| list | `locale` (target code or null) | `rows` with id, name, category, hidden, present, suspended, local (event status or null), queued, check, conflict, key and optionally language (model status). Faults return id and error. |
| open | `id` only | Detail with view, context, asset (image handle), saved (pair or null), current (event or null), prior (event before proposal or null), revision (draft digest or null), can_withdraw and status |
| edit / accept | `draft` per [exchange v1](MOTIF_INFO.md#exchange-v1) | Detail, edited and unreviewed. Only accept can adopt a proposal. |
| discard | none | Detail after restoring the predecessor or withdrawing a local review |
| request | `wish` string | `prompt` with one v1 task and response template |
| reply | `raw` original response string | Detail with proposed event only |
| review | `revision` of displayed edited event | Detail after human decision |
| preview | none | `identical=true` or `plan,before,after,previous,revision`. Complete pairs and approval digests, before and previous null for first intake. |
| apply | `plan,previous,revision` from that preview | `applied=true` after readback |

Preview replaces the one session plan. Apply rebuilds it under the immediate
desk transaction, matching its hash, both digests and ten-minute deadline.
Only the internal §13.2 action can write. No caller path or approval object.
Treat all received strings as data. Transfer images manually from the local
preview. No model call or external URL retrieval.

### Note replay

For §16, the private `pe-reviewed-info-v1` entry contains exactly format, id,
info (approved pair), previous (old review digest or null), changes (record
path to old/new SHA-256), summary (ID and operation only) and seal. The index
row adds seal. A local HMAC-SHA256 binds the entry to its folder name using
`bestand/info-key` (32 private random bytes). Keep this state together. It
detects changes to receipts, not an attacker controlling the whole local account.

Before initial write or replay, `bestand/info-pending.json` binds base, position,
row, list prefix and suffix hashes and replay flag under the same key. Resolve
the content journal first. At restart, accept only the bound old or new record,
list position and dependencies. Complete a missing list update once for the new
side. Retain the old side for retry. Unknown states block changes. Replay checks
the seal, category context, actual definition and reveal and reconstructs the
exact target without consulting today's draft. Check dependencies even for an
already matching record. Dropping an earlier category edit also drops dependent
notes. The existing publication command, gates and merge readback still apply.
Developer checkouts use the same content transaction without a queue.

## Paired motif editing

Open **DE / EN · Texte** from the selected registered ID, including hidden entries. The dialog uses the actual reveal, existing name plan and the private German desk. Validate the entire reviewed pair, including evidence and any exception. Confirm replacement separately, apply through the existing writer, then reopen the actual ID and extract translations again. Evidence alone does not change a text version. A different image suspends info until the German context matches again. An unchanged name remains independent.

The English column and Lokalisierung share pending values by exact motif key with their source and target snapshots in the tab. Returning to a changed row requires reconciliation. An open batch still owns its selection. A paired prompt contains one eligible German key regardless of other marks. Preview, correction, replacement protection and explicit review use the same service as single editing. Discard explicitly or save before quitting. Reopen to resolve uncertain writes. The column shows the [effective reconciled value](#translation-reconciliation), the reconciliation state and the own saved change. An open conflict or unknown history is decided under Lokalisierung and never offered for a language PR.

### Private intake and release selection

The existing authenticated translation POST routes, profile lock and revision limits also govern the [handoff](I18N_EDIT.md#paired-motif-exchange).

| Action | Body and effect |
| --- | --- |
| `intake` | `id,revision,raw`. Compare the selected ID, current registered German, both current targets, previous basis and proposal. A missing source blocks that field. Returns preview or prior receipt. |
| `receive` | Same plus `preview,choices`. Each key maps to null to keep or to booleans `compare,confirm` for reconciliation and individual protection. Reopen on any change. One private write, verified before confirmation. |
| `release` | `keys,revision`. Select current reviewed private EN name or info keys for a later order. Requires a managed stock at fresh main. |
| `candidate` | Same plus `preview`. Repeat the full comparison and supply validated file contents for inspection only. |

A private `catalog-translations/intake-<uuid>.json` intent binds packet digest, transfer, before/after private digests and the unchanged source and target basis. Retry only the same proven decision from the same before state. A matching after digest recovers a lost confirmation. A sealed completed receipt remains idempotent even after later edits. With unexplained bytes stop and compare. No receipt depends on a production branch.

D3 reads the selected main objects in a temporary directory, validates the merged language, reports coverage, retired keys and title checks, and projects names and info. Only selected reviewed entries may differ in `content/i18n/en.json`. Only necessary matching overrides may differ in `game/data/i18n-names-en.json`. Check selected local German against main and verify both main and draft revision again before output. Keep unrelated and retired entries. Missing, stale or unchecked translations stay out of the projection. Preserve German fallback and the game's earned access. Generated info files belong exclusively in an isolated game export. No queue edits, automatic Git operation for publication, activation or release. A later content order must compare again and verify published bytes.

## Translation workspace

Open **Lokalisierung** without selecting a puzzle. Translation inputs stay in the tab when switching workspaces. Checked maintenance plans follow [§11.3](#113-ablage-benutzerführung-und-lieferung). Only saved drafts survive a restart. The [operator guide](../../tools/puzzle_editor/README.md#übersetzungen) covers decisions and recovery. The [editing API](I18N_EDIT.md) owns selection, prompts, validation and decision semantics.

### Translation reconciliation

Contract for [#1393](https://github.com/venomenon328/picross/issues/1393), connected to the running editor by PE-I18N-B and to publication by PE-I18N-C. These rules supersede whole-draft precedence, including the paired English column, and the automatic overlay of every reviewed difference. Publication follows the [boundary](#publication-boundary) and the [private proof](#publication-proof).

**Identity and refresh.** Use the exact target locale and stable text key across all languages, areas and entry points. Compare complete model values, including all plural forms, independent of JSON layout. On the first saved local change retain the original public target row or proven absence from the bound editing snapshot. A German source digest alone cannot establish that baseline. Keep the baseline across further edits and refreshes until resolved. Opening remains read-only. Derive the effective view on open and stock refresh from the latest verified public snapshot available there. Offline work never proves a new main state.

| Case on refresh | Effective result |
| --- | --- |
| Untouched, or local change reverted to baseline | Follow public, including additions and removals. |
| Local and public agree | Use public and clear the satisfied change. A later public edit must win. |
| Only local differs from the baseline | Keep local and its original baseline. |
| Both changed differently | Preserve all variants for an explicit decision, including edit versus removal and different concurrent additions. |

Show original, local and public values with the language, key and source status. Accepting public clears that change. Keeping or revising local establishes the displayed public row as its new baseline. Recheck the decision against the same revisions. Never infer a deletion from a missing draft row. Keep unresolved work across restarts. A conflict excludes that key without preventing other valid selections.

**Pure reconciliation API (PE-I18N-A).** [translation_reconciliation.py](../../tools/puzzle_editor/translation_reconciliation.py) provides `reconcile(sources, public, edits, locale=..., forms=...)` for a single exact locale. Supply validated model row lists and a map of saved `LocalEdit(locale, local, baseline, review_intent=False, exact_intent=False)` by exact key. A baseline row or null records proven public presence or absence. `UNKNOWN` records unknown history; `legacy_edits` constructs these entries from every present v1 row. Missing local rows carry no intent. Results include source, public, original edit, effective value, status and model source status (null for a retired source). Status `public` clears the edit, `local` retains it, and `conflict` or `unresolved` retain all variants with private wording effective for comparison. Carry each non-null `remaining` into the next refresh. `eligible` means a resolved local row with current reviewed text; actual artwork checks and publication selection remain separate. Known edits compare complete values independently of variable declaration and object key order. For matching wording and source binding, incidental origin, review and illustration differences follow public. Mark intentional review changes with `review_intent`. `resolve(result, choice, revised=None)` accepts public (clear) or local (keep or revise against displayed public); the latter records explicit full-row intent. Callers must bind decisions to the displayed revisions. PE-I18N-B persists and connects it as described below.

**Protection.** Preserve the [model bindings](I18N_MODEL.md#versions-and-review). Equal wording must not restore older public metadata. Distinguish an intentional review from incidental snapshot differences. Retain a genuinely divergent review decision for explicit resolution. Never manufacture review or illustration approval. Keep stale, unchecked, missing-source and retired work recoverable and out of publication. A removed source does not delete private work.

**Private storage.** Version the private envelope separately from the public model. Keep guarded paths, bounded validation, locking, revision checks and atomic replacement. A v1 draft has no reliable edit history. Fill absent rows from public, take matching public values and preserve divergent private rows as unresolved, even if public lacks the key. Show the unknown baseline and require explicit classification before publication. Never guess authorship from origin, review, timestamps or the current main value. Preserve the original on failed conversion. No silent write on open.

**Publication.** Offer individual inclusion and exclusion of resolved, current reviewed local changes with before/after values. Build from fresh main and overlay exactly the confirmed eligible subset. Bind preview and confirmation to locale, selected keys and values, German sources, public state, main and local revision. Invalidate stale previews and require renewed confirmation. Empty selection produces no translation PR. Preserve unrelated public rows, independent registration requirements and existing projection and publisher safeguards. The paired preview grants no publication authority.

A PR opening, failed attempt or closed unmerged PR does not clear work. Reconcile against verified public results after refresh. A confirmed integrated value retires only that version. If the user edited it again, retain the newer change against the proven integrated baseline. Preserve unselected edits. Unproven divergent outcomes require resolution. Repeated reconciliation is idempotent.

**Private envelope v2 (PE-I18N-B).** [translation_draft.py](../../tools/puzzle_editor/translation_draft.py) is the pure codec. `catalog-translations/draft-<locale>.json` holds exactly `format` = `picross-pe-translation-draft-v2`, `locale` (the exact target), `forms` and `edits`. Edits map each exact key with saved intent to exactly `local` (complete model row including all plural forms), `baseline` (complete original public row, null for proven absence, or the string `unknown` for converted v1 history), `review` and `exact` (booleans for an explicit review or decision). Nothing else is stored: no copy of public rows, no origin, timestamp or path. Every variant is validated against the model and its forms. Limits: at most 50,000 edits and `2 × 16 MiB + 50,000 × 256 + 1024` bytes, so every valid v1 draft (16 MiB + 1024) converts with headroom. Unknown formats, fields, keys or types fail closed and leave the file untouched.

**Effective view.** Every reader builds the same view from the guarded German sources, the fixed public target of the bound checkout (managed stock at its verified base, or developer `--root`) and the private intent through `reconcile`: the table, inventory, language overview, German motif information list, paired DE/EN column and both publication paths. Without a draft public is effective. Offline work proves no new main state; a refresh shows only what the bound checkout contains. A v1 draft is classified read-only on every open (`legacy_edits`): equal rows follow public, absent rows are filled from public, divergent rows (also when public lacks the key) stay unresolved with the private wording effective for comparison. Opening, restart and the overview never write.

**One writer.** Direct edits, AI groups and corrected suggestions, exact batches (`finish`), the paired column and PW intake/receive all end in the same service save. It rebuilds the bound view, rejects a changed revision, derives the keys actually changed by the accepted decisions and records the public row or absence of that same bound snapshot as baseline on the first saved change; later saves keep it. Only a decision with `review` sets review intent. Reject, mark, preview, discard and no-op save nothing new. Editing an unresolved or conflicting key keeps it unresolved. After reconciliation only remaining intent is written: a value equal to public, or reverted to its baseline, leaves the draft for good, so a later public change wins. A v1 draft converts only on a confirmed save, decision or `settle`: its original bytes are first copied to `v1-backup-<locale>.json` and read back, then the v2 bytes are atomically replaced and read back, then the backup is removed. A failed, oversized or unclear write keeps the original and asks to reopen; it is never replayed blindly. An existing different backup stops the write. PW intake still binds packet, basis, before/after private digests and done; the after digest is the exact composed v2 result, so a lost answer recovers and sealed receipts stay idempotent.

**Refresh.** A successful **Bestand aktualisieren** reconciles every v2 draft and [publication proof](#publication-proof) against the new base and persists the remaining state per locale. The task result maps each locale under `translations` to `status` (`settled`, `unchanged`, or `legacy` with the draft untouched), the counts `cleared` (satisfied own changes), `integrated` (proven published rows), `local`, `conflict` and `unresolved`, and the PR numbers `open` and `released`. A failing locale returns `status` = `error` with `error`, keeps its private state and never affects another. The PE shows one line per locale. In developer mode or for a v1 draft use **Abgleich speichern** (`settle`), which applies the same rules to the bound checkout without asking GitHub.

**Decisions.** The tab lists every key with saved intent, including retired and missing-source keys, with locale, German source state, original (unknown for v1, proven absence), local and current public variant. The filter **Abgleich offen** and the counter show conflicts and unknown history; **Eigene Änderungen** shows resolved own work. **Öffentlich übernehmen** clears the change (for a key absent from main this drops the private row). **Lokal behalten** binds the displayed current public row as new baseline with explicit full-row intent; **Lokal behalten und bearbeiten** then opens the normal edit. Only the selected key changes. A stale revision, another save, a refresh or a language switch rejects old decisions and jobs; after any failed or lost decision the tab locks editing until the language is reopened.

### Sources and state

- Use the bound PE checkout (§16 or developer `--root`). Read only the [fixed German sources and registered records](I18N_EDIT.md#partial-german-export) through guarded reads. Use the extractor limits for records, registry, categories and scripts. Extract on demand. A source error stops the operation and leaves drafts intact.
- **Spielerhilfe** selects `ui.help` for direct edits and AI groups, including the chapter tabs and teaching examples. Keep `ui.title.help` under **Bildtitel**.
- List and open English from the fixed [public target](../../content/i18n/en.json) when there is no local English draft. Use the same guarded read with the model's 16 MiB limit, exact locale and forms one/other. Creating English also uses this baseline if present. It covers the catalogue, categories, player help, language selector, settings, book navigation, player account, sync, play, illustrated titles and motif names. [Player resources](I18N_MODEL.md#bundled-text) are generated separately. Opening writes nothing. A private draft never hides new public keys or later public edits; see [effective view](#translation-reconciliation). Saving only writes the private draft.
- **Katalog** selects `ui.catalog` for all catalog messages. Use one field per target form for a count message and compare all forms in the preview. Manual, corrected and AI suggestions must satisfy the complete variable and form contract before any decision can be applied. Saved changes keep their bindings. New keys appear as missing unless public has them, changed source versions as stale.
- **Alle Motivtexte** selects `puzzle`. **Motivnamen** and **Motivinformationen** select `puzzle.name` and `puzzle.info` respectively. Keep the existing private draft format. A missing German note disables editing and group selection. Corrections retain the old translation for explicit review, including paragraph breaks. Reopen after saving German changes. New IDs have missing targets, renamed motifs retain the previous translation as stale, removed IDs retain their retired entries. Category changes alone preserve name reviews. Keep translations outside the maintenance queue.
- **Kategorien** selects `category` for the same table, review filters, manual edits and AI groups. Translating a label leaves the German category and puzzle queue unchanged. A rename or ID set change invalidates pending previews. Reopen to see stale translations with their review protection, missing new IDs and retired targets. Equal names never transfer work between IDs. Reordering alone leaves text versions intact.
- **Einstellungen und Buchnavigation** selects `ui.options` for the table, direct edits and AI exchange. Check both forms of `display.countdown` together.
- **Webrahmen** narrows the settings projection to `ui.options.web` in the table and AI exchange. Creating a language with a public baseline saves an empty v2 envelope with its own revision. Opening alone keeps the public binding until the first save.
- **Partie** selects `ui.play` for review filters, manual edits and AI groups. Older drafts show missing rows until edited. Reopen after saving and project with `--scope play`.
- **Spielerkonto und Sync** selects `ui.account` for review filters, manual edits and AI groups. Keep only the declared variables in place of dynamic data. Reopen private edits to check their bindings before projecting with `--scope account`.
- **Sprachwahl** selects `ui.settings.language` for the table, review filters, manual edits and AI groups. New public keys follow main. No automatic migration or rebinding. A wording change invalidates pending previews across the draft and marks only the affected translation stale.
- Under the program state directory only, `catalog-translations/draft-<locale>.json` holds the [v2 envelope](#translation-reconciliation). An older v1 draft (exactly `format` = `picross-pe-catalog-titles-v1`, `forms` and `target`, at most 16 MiB + 1024 bytes) is read and classified until converted. Validate the locale before constructing a path. No full language files, browser persistence, puzzle queue, Git operations or automatic transfers.
- Serialize under the service and settings locks. Bind the session, stock generation and base, source, language policy and saved target to a revision. Opening a language reads fresh data. Selection, preview, correction and application reject stale state across the entire draft. Recheck before writing. Flush and atomically replace one valid draft. An interrupted or lost response requires reopening to see which version persisted.
- For illustrated titles, open, preview and save report German and target wording, illustration binding and actual file checks separately. See [title verification](I18N_EDIT.md). A draft never supplies paths or confirms a drawing. Saved title work stays private intent even if the public language now has verified titles.
- Keep up to 16 active jobs across all tabs. A stock operation or service restart invalidates them. Each new preview replaces the previous decision binding for that job. Job snapshots and decision tokens stay on the server.

### HTTP contract

Use §11 transport, including the 256 KiB request limit. POST under `/api/pe/v1/translations/` with closed JSON objects. Success returns HTTP 200 with the API format and fields below. A conflict requires a new selection. Split oversized replies into smaller jobs **before** translation.

| Route | Request fields | Response fields |
| --- | --- | --- |
| `list` | none | `locales` array of language codes |
| `create` | `locale,forms` per model | Inventory for a new empty draft. Existing drafts cannot be replaced. |
| `open` | `locale` | Inventory |
| `direct` | `locale,revision,key,text` for one complete manual text | Preview |
| `group` | `locale,revision,filters,index,glossary` with zero-based integer index and optional glossary text (null if absent) | `job,prompt` as strings. Copy only prompt. |
| `reply` | `job,raw` with the original reply as a string, preserving duplicate keys for validation | Preview |
| `revise` | `job,preview,edits` mapping selected keys to complete replacements relative to the original suggestion | New preview |
| `apply` | `job,preview,choices` covering every key. Null rejects, otherwise exactly `confirm,review` (booleans). Confirm must equal the protection flag. | Saved inventory |
| `decide` | `locale,revision,key,choice` with choice `public` or `local` for one key with status `conflict` or `unresolved`. Variants come from the server's bound view only. | Saved inventory |
| `settle` | `locale,revision`. Persist remaining intent; converts a v1 draft. No write when nothing changes. | Inventory |

Inventory returns `locale,forms,revision,rows,retired,private,public,reconcile,counts,legacy,settle`. Revision is a session-bound SHA-256 over generation, base, policy, source, effective target, public bytes and private envelope digest or absence. Rows are the Stock inventory of the effective target. Retired is the effective retired array. Private says whether a draft file exists. Public maps keys to published rows, empty without a baseline. Reconcile maps every key with non-public status to `status` (`local`, `conflict`, `unresolved`), `local`, `baseline` (row, null or `unknown`), `public`, `eligible`, `review`, `exact`, `source` (boolean), `blocked` (null if selectable for a language PR, otherwise `conflict`, `unresolved`, `retired`, `missing_source`, `stale`, `unchecked` or `published`) and `pr` (number of the proven open PR holding exactly the local row, or null). Counts sums the three statuses. Legacy marks an unconverted v1 draft; settle says a confirmed `settle` would change the stored file. Preview returns `job,preview,changes`. Both IDs are 32 lowercase hex digits. Changes expose the Job preview with `accept,confirm,review` replaced by `protected` (boolean). No client-supplied origin, decision token, path or source snapshot.

### Language management

The overview uses the same fixed public targets and private drafts as editing.
[French](../../content/i18n/fr-FR.json) starts with zero entries. Absent entries
produce blank template strings. Never store empty strings as completed rows.
An installed locale can also have a partial private draft. Count current
translations and reviewed texts separately. Exclude retired keys from totals.

| POST route | Closed request | Result |
| --- | --- | --- |
| overview | Empty | managed and languages with locale, private, installed, total, translated, text_ready, missing_source, missing, stale, unchecked, retired, own (selectable changes), published (waiting in a proven open PR), local, conflict, unresolved, legacy or locale and error |
| implementation | locale, revision, keys (nonempty array of unique exact keys, each selectable) | main, preview digest, exactly these changes with before and after text, ready, total and file hashes |
| implement | Same keys plus preview and auth (gh or env) | Open draft PR with pr, head, branch and base after explicit confirmation |

Only the managed stock can publish. Rebuild the preview against fresh main
objects and check the local revision again. Require matching German and public
targets. Overlay only the selected keys within the [boundary](#publication-boundary),
preserving other public rows byte for byte. The tab lists every saved change with its
complete main and local forms, lets the user pick keys one by one or all or none of the
selectable ones, and shows the others with their reason. Nothing is preselected and an
empty selection sends no request. The digest binds locale, sorted keys with exact rows,
German sources, public bytes, main, the saved draft and the file hashes. Any later selection,
edit, decision, refresh, main or language change needs a new preview and confirmation.
Show replacements before upload. For additional
languages use the [release list](I18N_MODEL.md#bundled-text). A private draft
never enters the Git index. Stage only the target, changed projections,
registration if needed and a branch plan in a separate temporary index.
Use the [verified PE publisher](GIT_PUBLICATION.md) with one parent and a
deterministic branch from the digest. On retry verify the same tree, parent, message and head.
Then record the [publication proof](#publication-proof). Never merge or write the maintenance
journal. Refresh the stock after merge.
The paired motif selection remains preview-only.

#### Publication boundary

- Every output consumes only `eligible` reconciliation results: proven own, resolved
  (`local`) changes with current reviewed text. Public or untouched, unresolved,
  conflicting, stale, unchecked, missing-source and retired keys never overlay main,
  and a fresh divergent German or public state stops the output.
- `implementation`/`implement` publish exactly the listed keys. There is no implicit
  whole set, and one unsuitable key rejects the request with its name. One locale per PR
  ([#1326](https://github.com/venomenon328/picross/issues/1326)).
- `release`/`candidate` and the paired DE/EN output stay preview-only: each selected EN
  name or info key must be eligible, otherwise the request fails with the key.
- No consumer falls back to a v1 whole copy. The offline
  [preview](I18N_MODEL.md#offline-previews) is a read path only.

#### Publication proof

[translation_receipts.py](../../tools/puzzle_editor/translation_receipts.py) is the pure
codec. The proof is a separate private file `catalog-translations/published-<locale>.json`,
so the draft envelope, its digest and PW intake keep meaning saved intent only. It holds
exactly `format` = `picross-pe-translation-publication-v1`, `locale` and `receipts`. Each
receipt holds exactly `pr`, `branch`, `head`, `base` (main) and `rows`, the complete
published row per exact key. Limits: 100 receipts, 50,000 rows and the byte limit of the v2
draft. Unknown fields, formats, branches or rows fail closed for that locale only and leave
the file untouched. Writes use the settings lock, a comparison with the state read before,
atomic replacement and byte readback.

| Event | Effect |
| --- | --- |
| Draft PR read back (number, branch, head, main) | Record the published rows. The draft bytes do not change. |
| Failed attempt | Nothing is written. |
| Lost response or restart | Compare the same selection again. The unchanged saved state on the same main gives the same digest and branch, so the existing commit and PR continue and the proof is written then. If main or the draft changed meanwhile, an open PR of this locale without a proof blocks a further PR until it is merged or closed. |
| Own value equals a row in a proven open PR | Shown as **im PR #n**, not selectable. A newer value of the same key is selectable again. |
| Public row equals the proven row | This version is integrated and leaves the proof. An equal draft change is done. A newer one stays an own change with the integrated row as baseline, not a conflict. |
| Public row equals neither proof nor baseline | Nothing is proven. Normal conflict or unknown-history rules apply. |
| PR verified online as closed without merge, or as merged without main holding the row | Only the proof is released. The change stays and can be selected again. |
| PR open, offline or not verifiable | Proof and changes stay, with no statement about main. |

A change reverted to its baseline while its PR is open is no saved change any more: it
follows main, including the PR result. Close the PR to withdraw it. PR results are read with the
chosen sign-in before main is fetched, read-only and only if a proof exists. Settlement writes
the draft first and the proof last, so an interruption repeats the same result. A second run
writes nothing. If a PR for exactly this state was closed, reopen it on GitHub to continue it.

### Exact selection and joint review

The UI uses the following routes for external exchange. The single-group filter route remains for existing callers. Follow [selection and protection](I18N_EDIT.md#selection). All IDs except the 64-hex batch preview are random 32-hex handles. All operations use the same service and settings locks.

| Route | Request fields | Result |
| --- | --- | --- |
| plan | `locale,revision,keys,size,include_reviewed,glossary` plus optional `batch`. Nonempty unique key array, integer 1–150, boolean, string or null | Wave |
| wave | `batch` | Wave with available slots filled |
| split | `batch,job` for one active group of at least two rows | Wave replacing that group with smaller groups and new IDs |
| stage | `batch,job,raw` with one original reply string | Batch plus preview for that active job. Accept each job once |
| correct | `batch,job,preview,edits` as for revise | Batch plus new preview bound to original reply and corrections |
| finish | `batch,answers` with exactly one `{preview,choices}` per job, choices as for apply | Read-back inventory after reconciling all groups |
| cancel | `id` of batch or single job | `cancelled=true`. No write |

Before sending a plan the tab generates a fresh random 32-character lowercase hex `batch` and keeps it through the response. The service rejects collisions. Older callers may omit it for a server-generated ID. On response loss cancel that handle, retaining it until cancellation succeeds. After an uncertain apply or finish, lock editing across workspace switches and discard until the same locale reopens successfully. Keep inputs for comparison and never replay the write.

A wave returns `batch,order,groups,prompts`. Order lists all job IDs. Groups maps each to its keys and prompts maps only active IDs to copyable strings. Retain the ordered union digest, group bindings, original accepted replies, corrections and preview bindings until completion, cancellation or invalidation. Inactive planned slots and staged previews require no live Job. Count single jobs and active prompts together. Never evict another tab's work to make room.

For oversized plan, finish, correct, direct, revise, implementation or implement bodies, call `begin` with `action,batch,bytes,sha256` for the whole UTF-8 JSON. Use the same batch as the payload for plan, correct and finish, otherwise null (also null for a plan without a handle). Use the returned `upload` to send consecutive `chunk` objects with `upload,index,text` starting at zero. Each returns cumulative `received` bytes. End with `complete` or `forget`, each taking only `upload`. Complete consumes the upload, verifies length and digest and dispatches the same closed action. Forget returns `cancelled=true`. No chunk can authorize copying or writing on its own. Every POST including escaping stays within 256 KiB. Never segment a returned AI answer to bypass this limit.

The shared pool charges actual compact UTF-8 JSON for batches and pending transfers. Reserve the estimated escaped return per missing answer and correction, preview overhead and a decision allowance per job and key. Check 64 MiB before issuing prompts and before retaining each addition. On excess leave accepted siblings intact. The bound concerns serialized data only. At finish rebuild every preview and check every decision against fresh inputs before encoding once. Compare again before a changed draft's single atomic replacement and verify the private bytes on readback. No-op decisions keep the previous binding.

## Katalogprofile für Abschlussbilder

Ein echter Bildwechsel bereitet Original und beide Katalogprofile im Änderungsplan v2 vor. Rasterpflege übernimmt die technische Profilbindung. Normale Namens- und Kategoriepflege liest nur die gemeinsamen Indizes. Die separate Metadaten-API bindet zusätzlich die erhaltenen Bildhashes. Das logische Journalbudget beträgt 128 MiB, das Metadatenplanbudget 32 MiB mit maximal 24 MiB Katalogjournal.
