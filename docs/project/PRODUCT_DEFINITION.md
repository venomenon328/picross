# Produktdefinition: picross

## 1. Geltung und Zuständigkeit

- **Status:** bestätigte Produktausrichtung; konkrete Lieferung und Abnahme stehen im zuständigen Issue/PR.
- **Zuständig für:** Produktkern, Zielgruppe, Varianten, übergeordnete Produktausrichtung und ausdrücklich offene Produktentscheidungen.
- **Kampagne, Hilfen, Sterne und Freischaltungen:** [Kampagnenvertrag](../game/CAMPAIGN.md); dort stehen die verbindlichen Einzelregeln und die gekennzeichnete Planungsbasis.
- **Technischer Entwicklungsstand:** [Projektprofil](../PROJECT_PROFILE.md).
- **Visuelle Konzeption:** [Gestaltungskonzept](DESIGN_CONCEPT.md).
- **Konkrete Bedienung und Speicherung:** [Spielvertrag](../game/PROTOTYPE_P1.md).
- **Produktionsablauf:** [Authoring](../production/authoring/PUZZLE_AUTHORING.md); Bildnormen und technische Verträge werden dort nach Operation geroutet.
- **Leseregel:** Ein Vorschlag ist keine Anforderung; eine Anforderung ist kein Implementierungs- oder Abnahmenachweis. Diese Datei beauftragt keine zusätzlichen Pakete.

Die Produktgespräche vom 22.09.2026 und ihre bestätigten Folgeentscheidungen sind
in den folgenden Anforderungen konsolidiert. Historische Paketchronologien stehen
im [gebundenen Vorgänger](https://github.com/venomenon328/picross/blob/6fe91a08a4d073547df43c6aebbe8ead4c45ae0f/docs/PRODUCT_DEFINITION.md).

## 2. Produktkern und Zielgruppe

Ein thematisch zusammenhängendes Nonogramm-Spiel für PC, dessen Hauptreiz in logischen Erkenntnissen und dem Bearbeiten größerer Bildrätselprojekte liegt. Eine präzise, komfortable Bedienung soll auch große Raster und mehrteilige Spielsitzungen angenehm machen. Anspruch entsteht aus dem Rätsel, nicht aus vermeidbarem Zählen, Fehlbedienung oder Orientierungsverlust.

Die Zielgruppe sind erfahrene Nonogramm-Spieler sowie interessierte Rätselspieler, die sich schnell einfinden. Die Spielerhilfe bietet vier direkt erreichbare Bereiche: Spielprinzip, farbige Rätsel, Bedienung und kurze freiwillige Lösungstipps. Feste passive Lehrbeispiele erklären vollständig bestimmte Linien, das Zusammenwirken von Zeile und Spalte, Überlappungen sowie Farbkontakt und Farbabstand. Sie verwenden die normalen Spielzeichen auf der rechten Buchseite. Menschen umfassend das Nonogramm-Lösen beizubringen, ist nicht der Schwerpunkt; umfangreiche Lernstrecken bleiben nachrangig ([HIL-1 / #500](https://github.com/venomenon328/picross/issues/500)).

Prioritäten des Spielerlebnisses:

1. Logische Erkenntnisse und das Bewältigen großer Projekte.
2. Erkennbare Motive und ihre befriedigende Enthüllung als wesentlicher Bestandteil der Belohnung.
3. Persönliche Entwicklung und Leistungsvergleich als Ergänzung, nicht als dominierender Spielzweck.

Groß und schwierig sind unterschiedliche Eigenschaften. Ein großes, flüssig lösbares Projekt und ein kleines, sehr kniffliges Rätsel dürfen beide ihren Platz haben. Ein neuartiger Regel-Twist ist keine Voraussetzung für ein eigenständiges Basisprodukt.

## 3. Rätselbestand und Qualitätsversprechen

### 3.1 Umfang und Größen

Das Basisprodukt wird als vorab erstellte und kuratierte Kampagne geplant.
Bestandsumfang und Kapitelmengen stehen zentral im [Kampagnenvertrag](../game/CAMPAIGN.md).
Diese Planungsbasis ist kein Nachweis eines bereits produzierten oder abgenommenen
Katalogs. Die konkrete Größen- und Variantenverteilung folgt der Kapitelplanung
und den Ergebnissen repräsentativer Produktion und Spielerprobung.

Reguläre Rätsel haben höchstens 50 Spalten und 50 Zeilen. Die verbindliche
[Vollsichtstrategie](../game/VS1_DECISION.md) bestimmt Zielkapazität, geeignete Rechtecke
und Darstellungsgrenzen. Kleine Rätsel sind zulässig; ein Format allein garantiert
keine Bedienbarkeit. 100×100 ist ausschließlich eine theoretische Stressgröße,
kein reguläres Inhaltsformat.

Ein größeres Rätsel darf sich über mehrere Sitzungen erstrecken. Die Bedienung und Fortschrittsspeicherung müssen diesen Nutzungsfall von Anfang an berücksichtigen.

Eigentümerauftrag vom 15.10.2026 / [#144](https://github.com/venomenon328/picross/issues/144):
Mehr als vier Vordergrundfarben werden unterstützt. Der aktuelle Zielvertrag
begrenzt sie auf acht plus Leer, passend zum Produktionskern. Farbwahl und
Rasterhinweise müssen alle unterstützten IDs unverändert zugänglich halten.
Die [aktuelle Rasterpflege](../tools/PUZZLE_EDITOR.md#9-raster-und-spielstandrevision) erlaubt ausdrücklich beauftragten Ersatz
eines Rasters unter gleicher ID und höherer Runtime-Revision; alte Spielstände
werden dabei nicht stillschweigend auf eine geänderte Definition übertragen.

### 3.2 Lösbarkeit und Schwierigkeit

- **MUSS:** eindeutig und vollständig deduktiv aus den regulären Randhinweisen lösbar sein, ohne notwendiges Raten oder versuchsweises Zurückspringen.
- **MUSS:** Deduktionsnachweis und Eindeutigkeitsdiagnose unterscheiden; Eindeutigkeit allein erfüllt das Lösbarkeitsversprechen nicht.
- **DARF:** über einzelne Linien hinausgehende zwingende Schlüsse verwenden. Zulässige Profile und unabhängige Prüfung stehen in [Produktion](../production/PUZZLE_PRODUCTION.md) und [Paarlinien](../production/PAIRED_LINES.md).
- **DARF NICHT:** zusätzliche redaktionelle Startfelder voraussetzen. Direkt aus Hinweisen ableitbare Felder sind keine solchen Vorgaben.

The fixed difficulty calculation is owned by [orientation v3](../difficulty/DIFFICULTY_PREVIEW.md).
Its approved productive role, removal of old calculators and temporary reader for
unchanged stored values belong to [SD2-Integration](../difficulty/SD2_INTEGRATION.md);
actual implementation and activation remain separately evidenced. [SD-Catalog](../difficulty/SD_CATALOG.md)
keeps reassessment and adoption separate. The model distinguishes reasoning demand,
search effort and workload. Time, geometry and additional colors are not blanket
evidence of high logical demand. Its five levels are instrumented orientation,
not an empirically promised solving time, and change neither puzzle logic nor stars.
The campaign derives fixed [miles](../game/CAMPAIGN.md#51-miles) from the level once per
released puzzle; a later reassessment does not change them.

### 3.3 Motive und Abschlussansicht

- **MUSS:** ein tatsächliches Motiv darstellen; zufälliges Rauschen und reine abstrakte Formen gehören nicht in den regulären Katalog. Für die kleinsten Dimensionen wurden begründete Ausnahmen lediglich erwogen; ihre Kriterien sind weiterhin offen (§11, O-03). Daraus entsteht kein bereits freigegebener Ausnahmeweg.
- **MUSS:** als Belohnung das erarbeitete Motiv selbst zeigen. Das Verhältnis von Illustration, Motivvorlage und Lösungsraster sowie die unterschiedlichen Erkennbarkeitsmaßstäbe für Mono/Farbe stehen in den [Bildnormen](../production/images/README.md).
- **MUSS:** vor Abschluss Lösungsbild und Motivname verbergen. Die eigene Miniatur zeigt ausschließlich tatsächliche Spielereingaben einschließlich Fehlern; sie darf keine korrigierte Lösung vorwegnehmen.
- **MUSS:** Katalogvorschau und Abschluss aus derselben freigegebenen Bildquelle darstellen; die Anzeigegröße darf sich unterscheiden.

Abschlussbewegung, stabiler Endzustand und die Umschaltung **Bild | Raster** werden
im [Spielvertrag §5.4](../game/PROTOTYPE_P1.md#54-abschluss-und-detaillierteres-ergebnisbild)
definiert. Die [Katalogdarstellung](../game/CATALOG_PRESENTATION.md) besitzt die konkrete
Spoiler- und Vorschausemantik. Künstlerischer Bildstandard und technische
Bildrevision sind getrennte Quellen im Produktionsrouting; diese Produktdefinition
wiederholt ihre Einzelregeln nicht.

### 3.4 Inhaltsproduktion

Das Basisprodukt enthält eine vorab kuratierte Sammlung. Laufzeitgenerator,
Community-Nachschub und spielerseitiger Bildimport sind keine Voraussetzungen.
[Authoring](../production/authoring/PUZZLE_AUTHORING.md) ist die einzige Ablaufautorität für
neue Produktionen, Bildkorrekturen und Wiederaufnahme. [Qualität](../production/PUZZLE_QUALITY.md)
definiert redaktionelle Kriterien, Urteile und zulässige Abweichungen;
[Produktion](../production/PUZZLE_PRODUCTION.md) die technischen Raster-/Proofgarantien.
Ein generiertes Bild ist noch kein geeignetes oder freigegebenes Rätsel.

**Produktgrenze KI:** Modellnutzung erfolgt ausschließlich in ChatGPT oder Codex.
Das lokale Produktionswerkzeug besitzt keine direkte Modell-API-Anbindung,
benötigt keine Modell-API-Keys und startet keine automatischen Modellaufrufe.
Reproduzierbare Verarbeitung beginnt bei den tatsächlich gespeicherten
Eingabedateien; ein Prompt ersetzt keine Bildquelle.

Ausbeute, Kurationsaufwand und konkrete Quellenrechte bleiben anhand realer
Produktionen zu beurteilen. Ein DLC oder spielerseitige Generierung sind
unentschiedene Erweiterungsmöglichkeiten.

## 4. Varianten und Priorisierung

| Variante | Produktstatus |
| --- | --- |
| Klassische monochrome Nonogramme | Verbindlicher Kern des Basisprodukts. |
| Farbige Nonogramme | Verbindlicher Kern; Farben werden früh in Daten- und Bedienkonzept berücksichtigt. |
| Logisch verknüpfte Verbundraster | Früh mit einem begrenzten Prototyp evaluieren; kein notwendiges Merkmal der ersten Veröffentlichung. |
| Zusätzliche Regionenbedingungen | Ebenfalls evaluierbar, aber mit geringerer Priorität als Verbundraster. |
| Unvollständige beziehungsweise unbekannte Hinweise | Vorerst ausdrücklich außen vor. |

Für farbige Nonogramme gilt: Aufeinanderfolgende Blöcke derselben Farbe benötigen mindestens ein leeres Feld dazwischen. Blöcke unterschiedlicher Farbe dürfen unmittelbar aneinandergrenzen, müssen es aber nicht. Die Hinweise geben Blocklänge und Farbe an.

Verbundraster bezeichnen echte logische Abhängigkeiten durch gemeinsame Felder oder Bereiche, nicht bloß unabhängige Einzelrätsel, die am Ende ein großes Bild ergeben. Der erste Prototyp soll prüfen, ob solche Abhängigkeiten interessant und verständlich sind. Die konkrete Geometrie ist nicht festgelegt.

Regionenbedingungen würden zusätzliche Bedingungen für markierte Bereiche ergänzen, etwa eine Anzahl gefüllter Felder. Ihre genaue Form und Aufnahme in das Produkt sind nicht entschieden.

## 5. Bedienung, Orientierung und visuelle Identität

### 5.1 Verbindliche Leitlinien

- **MUSS:** präzise, intuitive Bearbeitung, Unterbrechung und Fortsetzung auch über mehrere Sitzungen unterstützen. Anspruch entsteht aus dem Rätsel, nicht aus vermeidbarem Orientierungsverlust.
- **MUSS:** reguläre Darstellung nach [Vollsichtstrategie](../game/VS1_DECISION.md) und [Spielvertrag](../game/PROTOTYPE_P1.md) ausführen. Fenstergröße, UI-Skalierung und Rasterzoom sind verschiedene Größen.
- **MUSS:** Maus und Tastatur als primäre Produktausrichtung sowie Controller als geplante alternative Eingabe berücksichtigen. Der tatsächlich verpflichtende Entwicklungs-Eingabepfad steht im Projektprofil; daraus folgt keine bereits gelieferte Controllersteuerung.
- **MUSS:** komfortables Undo/Redo ermöglichen. Die Abgrenzung zwischen wertungsneutraler Bedienung und lösungsverratenden Hilfen steht im [Kampagnenvertrag](../game/CAMPAIGN.md).

| Konkrete Regel | Einzige Fachautorität |
| --- | --- |
| Achsenbindung, Zellgesten, Umwandlung, History, Speicherung | [P1](../game/PROTOTYPE_P1.md) |
| Strichzähler, Raster-/Fensterränder, freigegebenes temporäres Lineal (LI-A) | [CELL_DRAG](../game/CELL_DRAG.md) |
| Hinweiszugriff und Cursororientierung | [CLUE_INTERACTION](../game/CLUE_INTERACTION.md) |
| Lösungsunabhängige Erfüllungsmarkierung | [CLUE_STATUS](../game/CLUE_STATUS.md) und dort bezeichnete P1-Logik |
| Vorschau, Markierungen, Zellanimation | [UI_DRAWING_STYLE](../game/UI_DRAWING_STYLE.md) |
| Fenster- und Vollbildoptionen | [DISPLAY_SETTINGS](../game/DISPLAY_SETTINGS.md) |

Hypothesen sind weiterhin eine unentschiedene Zusatzfunktion. Sie verändern
weder das deduktive Lösbarkeitsversprechen noch automatisch die Wertung.

### 5.2 Visuelle Identität

Das [Gestaltungskonzept](DESIGN_CONCEPT.md) besitzt die bestätigte Reisealbumrichtung,
Atmosphäre und die noch offenen visuellen Ausgestaltungen. Die konkrete Buchdarstellung
folgt [BOOK_INTEGRATION](../game/BOOK_INTEGRATION.md); Fonts, Controls, Katalog und
Bildproduktion besitzen jeweils eigene Fachverträge. Visuelle Erprobung und
funktionale Entwicklung erfolgen gemeinsam; ein Mock ist keine Bedienabnahme.

Sound ist nachrangig. Kleine unauffällige Effekte und ein guter Erfolgsjingle
sind gewünscht, zurückhaltende Hintergrundmusik ist denkbar. Eine konkrete
Audioproduktion ist nicht beauftragt.

### 5.3 Persönliche Referenzen aus dem Produktgespräch

Dies sind vom Nutzer benannte Erfahrungen und Vorbilder, keine recherchierte Marktanalyse:

- Mario's Picross (Game Boy) und Mario's Super Picross (SNES): positive Referenzen für Präsentation und Progression. Insbesondere die kolorierte Auflösung abstrahierter monochromer Motive dient als Anschauung für das gewünschte Erlebnis.
- Griddlers (PC): Erfahrung mit sehr großen und farbigen Rätseln. Trotz Zoom kam es beim Scrollen großer Raster zu Orientierungsverlust; genau diese Schwäche soll das eigene Bedienkonzept vermeiden.
- Squeakross (Screenshotvergleich vom 07.10.2026): veranschaulicht den gewünschten Grad einer charaktervollen Spieloberfläche. Ausdrücklich keine Vorlage für das eigene UI, seine Anordnung oder seine Assets; die eigene Buchrichtung bleibt Grundlage.

Die Referenzen legen weder eine Nachbildung ihrer Gestaltung noch die Übernahme fremder Assets nahe.

## 6. Kampagne, Sterne und Sammlung

Der [Kampagnenvertrag](../game/CAMPAIGN.md) ist die einzige Fachautorität für
Kapitelstruktur, Rätselmengen, Schwellen, Hilfesemantik, Sternberechnung,
Bestleistungen und die Einführung des Kampagnenfortschritts. Die folgenden
Abschnitte beschreiben die Produktausrichtung, ohne diese Regeln zu duplizieren.

### 6.1 Weltreise mit Bibliothek

Geographic chapters combine different motif categories in a travel album. Each
chapter is a regional map with forking and rejoining routes. The player starts
with a few puzzles, chooses a route at each junction and may take the others
later. Familiar routes are longer and easier, rarely drawn ones shorter and more
demanding. Solved puzzles earn miles according to their difficulty. Miles open
the goals of a chapter and the optional master behind each goal.

One solved goal opens the next chapter. Travelling on never depends on stars or
masters. Demanding puzzles are reachable early without a long mandatory line.
The library lists all accessible puzzles independent of the chapter. The album
fills with the earned pictures. An additional room or exhibition view is no
confirmed requirement.

### 6.2 Hilfebasierte Sterne und Bestleistung

Completed puzzles earn stars according to voluntary hint use. Mistakes,
corrections, undo/redo and solving time do not reduce stars. Every solved puzzle
reveals its full image. Replays can improve the lasting best performance; they
do not create repeatable star income. The approved visual representation is
[hand-drawn stars](../game/HAND_DRAWN_UI.md#hz-d05-s--performance-stars).

### 6.3 Vertiefung und Bonuskapitel

Weitere Wege, Ziele und Meisterrätsel bieten Vertiefung innerhalb eines
Kapitels. Fantasy- und Science-Fiction-Bonuskapitel erweitern die abgeschlossene
Weltreise. Reiseabschluss, vollständig gelöster Bestand und vollständige
Sternsammlung sind unterschiedliche Ziele. Achievements und zusätzliche
Abschlussinszenierungen bleiben gesondert auszugestalten.

### 6.4 Einführung der Kampagne

Bei der erstmaligen Einführung beginnt der Kampagnenfortschritt frisch.
Prä-Kampagnenfortschritt wird nicht als Kampagnenleistung übernommen; seine
Erhaltung und die Abgrenzung zu Konto, Einstellungen und späteren normalen
Updates sind im Kampagnenvertrag festgelegt. Diese Anforderung behauptet weder
eine bereits durchgeführte Umstellung noch eine Löschung vorhandener Spielstände.

## 7. Spielhilfen, Logbuch und Leistungsvergleich

### 7.1 Freiwillige Hilfen

Lösungsverratende Unterstützung wird gezielt angefordert: durch eine Prüfung des
aktuellen Arbeitsstands oder die Vorgabe eines korrekten Felds. Ihr Verhalten,
ihre Wertung und die Anzeige von Funktionen und Restvorräten stehen im
[Kampagnenvertrag](../game/CAMPAIGN.md). Ein dauerhafter Modus mit automatischer
Live-Fehleranzeige gehört nicht zum beschlossenen Kampagnenumfang.

Die bestehende passive Spielerhilfe und lösungsunabhängige Bedienhilfen behalten
ihren eigenen Zweck. Deren Nutzung darf nicht mit den gezielten lösungsverratenden
Hilfen verwechselt werden.

### 7.2 Logbuch, Ranglisten und Offline-Spiel

Das persönliche Logbuch soll Lösungszeit, Ergebnis beziehungsweise Bewertung und
verwendete Hilfen erfassen. Die Zeit ist eine freiwillige Vergleichsgröße und
keine Freischaltbedingung. Globale und Freundesranglisten gehören zur gewünschten
Produktausrichtung; genaue Vergleichsmetriken, die Einordnung unterstützter
Leistungen und Plattformintegration folgen später. Wochenherausforderungen sind
eine mögliche spätere Erweiterung, keine Startvoraussetzung.

Das vollständige Solo-Spiel funktioniert offline, einschließlich Fortschritt und persönlicher Statistik. Offline gespielte Durchgänge werden lokal protokolliert und können später optional für Ranglisten übertragen werden. Eine dauerhafte Onlineverbindung ist keine Voraussetzung für reguläre Rätsel oder ihre Freischaltungen.

Optionale Spielerkonten und gemeinsame Spielstände zwischen Web und mehreren
Windowsgeräten sind als [SYNC-Spezifikation](../game/SAVE_SYNC.md) freigegeben.
Ohne Konto bleibt die bisherige lokale Speicherung getrennt. Ein Kontoprofil
arbeitet ebenfalls offline und überträgt später gebündelt den Rätselfortschritt.
Undo-/Redo-Verlauf, Farbe und Ansicht bleiben auf dem Gerät. Anmelden,
Registrieren und Passwortwiederherstellung öffnen ihre Formulare in den
Einstellungen. Angemeldet sind Abmeldung und Codeerneuerung verfügbar.
Gast- und Kontospielstände bleiben getrennt. Ungelöste Konflikte werden angezeigt,
ihre Fassungen bleiben ohne Auswahl im Spielclient erhalten.
Der eigenständige [Konto-/Speicherdienst](../../server/save_sync/README.md) und
die Clientanbindung sind implementiert.
Der derzeitige SYNC-P04-Vertrag synchronisiert noch keine Wertung oder dauerhafte
„jemals gelöst“-Statistik. Die für die Kampagne erforderliche Erweiterung folgt
dem [Kampagnenvertrag](../game/CAMPAIGN.md) und dem jeweiligen Umsetzungspaket;
sie ist durch diese Produktdefinition nicht bereits implementiert. Ranglisten
bleiben ein separates Vorhaben. Lieferstatus der bisherigen Kontosynchronisierung
in [#821](https://github.com/venomenon328/picross/issues/821).

Ein plausibles Prüf- und Übertragungsmodell ist zu spezifizieren. Es wird kein manipulationssicherer Wettkampf und keine nachweisbare Verhinderung externer Lösungshilfen versprochen. Online-Ranglisten ergänzen das Spiel, bestimmen aber nicht seinen Hauptzweck.

## 8. Entwicklungs- und Veröffentlichungsrahmen

Das Projekt wird als Solo-Entwicklung mit dem mittelfristigen Ziel einer kommerziellen Veröffentlichung und späterer Erweiterung geplant. Unterstützung durch befreundete Designer wird für Grafiken in Betracht gezogen. Umfang, Budget, Zeitplan und konkrete Zusammenarbeit sind noch nicht festgelegt. Sound hat vorerst geringere Priorität.

PC ist die beschlossene Produktzielrichtung. Die aktuelle Entwicklungsbindung für Engine, Sprache, Windows/Web, Datenhaltung und Prüfwege steht im [Projektprofil](../PROJECT_PROFILE.md); eine abschließende Veröffentlichungsplattformmatrix folgt daraus nicht. Steam ist ein angestrebter beziehungsweise naheliegender Veröffentlichungskontext, aber keine bereits eingerichtete oder abschließend spezifizierte Integration. Preis, Lizenzierung und ein konkretes Erweiterungsmodell sind nicht beschlossen.

Konkrete neue Implementierungen folgen ihren Fachverträgen und dem aktuellen Issue-/PR-Umfang. Dokumentprüfung allein belegt kein Produktverhalten.

### 8.1 Working title

**"The Road Less Drawn"** is the provisional title and guides further campaign
decisions. It is a proper name and stays untranslated. It changes no app name,
package, save identity or `picross · P1`. Before any public use, the name needs a
check of trademark and store conflicts and an explicit owner decision.

## 9. Abgrenzung des ersten Produkts

Zum Produktkern gehören klassische und farbige kuratierte Bildrätsel, das reguläre Vollsichtziel mit 40×40 und mindestens 30×30 Größenkapazität, geeigneten Rechtecken und möglichen Großraster-Sonderfällen, komfortable Bearbeitung und Fortsetzung, die vierteilige Grundhilfe mit festen Lehrbeispielen und kurzen optionalen Strategien, das geografische Reisealbum mit Kampagnenprogression, gezielte Spielhilfen und hilfebasierte Bestbewertungen nach dem [Kampagnenvertrag](../game/CAMPAIGN.md) sowie Logbuch und vorgesehene Leistungsvergleiche.

Nicht als Startvoraussetzung beschlossen sind Verbundraster, Regionenbedingungen, Raster jenseits von 50×50, ein öffentlicher Editor, Community-/Workshop-Inhalte, Koop, spielerseitige Bildgenerierung, Wochenherausforderungen und umfangreiche Lern- oder Erklärhilfen. Diese Themen dürfen nicht stillschweigend den verbindlichen Umfang vergrößern. Unvollständige Hinweise sind vorerst ausgeschlossen.

Eine umfangreiche Geschichte, ein zusätzliches Wirtschaftsspiel, ein Mobile-/Touch-Produkt und laufend verpflichtend zu liefernde neue Inhalte wurden nicht beauftragt. Marktpotenzial und Verkaufszahlen sind nicht belegt; die angenommene Positionierung ist keine bestätigte Nachfrageprognose.

## 10. Bereits diskutierte, noch zu prüfende Ausgestaltungsideen

Die folgende Sammlung bewahrt sinnvolle Ansätze aus dem Gespräch, ohne sie zu fertigen Fachverträgen oder zugesagtem Releaseumfang zu erklären:

| Bereich | Vorschlag beziehungsweise Untersuchung |
| --- | --- |
| Großraster | Fixierte Hinweise, Hervorhebung der aktiven Zeile/Spalte, vollständiger In-Context-Zugriff bei Überlauf, Lesezeichen und aussagekräftige Ausschnittnavigation. |
| Eingaben | Eindeutige Aktion pro Ziehvorgang statt unerwartetem Umschalten überfahrener Felder; Längenzähler und Abbruchmöglichkeit. Das temporäre Lineal ist in §5.1 geregelt. |
| Hypothesen | „Unsicher gesetzt“ beziehungsweise „unsicher leer“, bei Farben mit Farbzuordnung; separate Notizebene als Vorschlag. Aufnahme, Darstellung und Übernahme-/Verwerfverhalten bleiben offen. Daraus folgt keine zusätzliche Sternstrafe. |
| Arbeitszustand | Neben dem Raster auch Zoom, Ausschnitt, aktive Farbe und gegebenenfalls Notizen speichern; optionale Hervorhebung der letzten Änderungen beim Wiedereinstieg. |
| Farbdarstellung | Symbole oder Muster zusätzlich zu Farben, geeignete Paletten und schnelle Farbwahl über Hinweise. |
| Automatischer Komfort | Die lösungsunabhängige optionale Erfüllungsmarkierung ist durch #19/H1 bestätigt; siehe §5.1 und P1 §5.2. Zusätzliche Komfortfunktionen brauchen eine eigene Entscheidung; gezielte Spielhilfen sind im Kampagnenvertrag geregelt. |
| Qualitätssicherung | Linien- und Paarlinienprofil samt unabhängigen Nachweisen sind in [Rätselproduktion](../production/PUZZLE_PRODUCTION.md) spezifiziert. Separate Eindeutigkeitsdiagnose ersetzt keinen Deduktionsnachweis. Weitere Profile, Spielerhilfe und menschliche Kalibrierung bleiben Folgearbeit. |
| Zeitmessung | Explizite Pausen und Sitzungswechsel definieren, Denkzeit nicht durch bloße Inaktivität herausrechnen; Erstlösungen und Wiederholungen unterscheiden. |
| Spätere Erweiterungen | Erklärende Hilfen, Technik-Übungsstrecken, öffentlicher Editor mit Prüfung, Community-Inhalte und Koop wurden diskutiert, aber nicht für das Basisprodukt zugesagt. |

## 11. Entscheidungsstand für die weitere Spezifikation

| Kennung | Stand und verbleibende Entscheidung |
| --- | --- |
| O-01 | Das geografische Reisealbum ist gewählt. Offen bleiben konkrete Regionen, Reihenfolge, Kapitelgestaltung und neue Enthüllungsdetails innerhalb der bestätigten Produkt- und Bildverträge. |
| O-02 | Die bestehenden Deduktionsprofile und die aktive [Schwierigkeitsmethode](../difficulty/SD2_INTEGRATION.md) sind festgelegt. Darüber hinausgehende Profile und empirische menschliche Kalibrierung bleiben offen; daraus entsteht kein neues Gate für bestehende Methoden. |
| O-03 | Der Mengenrahmen steht im Kampagnenvertrag. Offen bleiben der konkret produzierte Startbestand, Größen- und Variantenverteilung sowie Auswahlkriterien und zulässige Ausnahmen bei winzigen Motiven. |
| O-04 | Dateibasierte Produktion mit KI ausschließlich in ChatGPT/Codex, ohne direkte Modell-API, und die erste Vergleichs-/Pilotphase sind spezifiziert. Offen bleiben die nachzuweisende Ausbeute, der reale Kurationsaufwand, Rechte konkreter Quellen und weitere ausdrücklich beauftragte Erweiterungen der bestehenden [Produktionsoberfläche](../tools/PRODUCTION_WORKSPACE.md). |
| O-05 | Entschieden: Fehler und manuelle Korrekturen sind keine Wertungsgrundlage. Die Fehlerprüfung als freiwillige Hilfe steht im Kampagnenvertrag. Eine Hypothesen-/Notizfunktion bleibt eine separate offene Erweiterung. |
| O-06 | Entschieden: Hilfebasierte Sterne, dauerhafte Bestleistungen und Wiederholungen nach dem Kampagnenvertrag. Die frühere Fehlerfrei-/Undo-Perfektionsregel und ein Wechsel zwischen Fehlerrückmeldungsmodi sind abgelöst. |
| O-07 | Kampagnenstruktur mit Wegenetz, Meilen, Freischaltlogik und Bonuszugang sind im Kampagnenvertrag festgelegt. Die dort gekennzeichnete Planungsbasis wird am Pilotkapitel ausbalanciert; konkrete Inhaltszuordnung bleibt Folgearbeit. |
| O-08 | Achievement-Katalog, sichtbare Anerkennung der unterschiedlichen Abschlussziele und gegebenenfalls weitere Abschlussinszenierung. Daraus folgt kein zusätzliches pflichtmäßiges Perfektions-Bonusrätsel. |
| O-09 | Zusätzliche Tastatur-/Controllerbedienung und über den aktuellen [Spielvertrag](../game/PROTOTYPE_P1.md) hinausgehende Komfortfunktionen. Bereits konkretisierte Maus-, Hinweis-, Ansichts- und Saveverträge bleiben entschieden. |
| O-10 | Zeitmessung und Pausen, Erst-/Wiederholungslösungen, Ranglistenmetriken, Offline-Upload und Ergebnisprüfung. |
| O-11 | Abschließende Veröffentlichungsplattformen und künftige technische Erweiterungen. Aktuelle Engine, Sprache, Persistenz, Datenformen und Prüfstrategie sind im [Projektprofil](../PROJECT_PROFILE.md) und seinen Fachverträgen gebunden. |
| O-12 | Endgültiger Titel ([Arbeitstitel](#81-working-title)), Veröffentlichungskanal und Integration, Preis, Lizenz-/Erweiterungsmodell, Budget und Umfang externer Unterstützung. |
| O-13 | Ergebnis der Verbundraster-Erprobung; gegebenenfalls spätere Entscheidung über Regionenbedingungen. |

Die verbleibenden offenen Punkte verhindern nicht die Arbeit an unabhängigen
Konzepten. Sie sind vor einer davon abhängigen Implementierung gezielt zu
entscheiden. Die bereits bestätigten Antworten werden dabei nicht erneut zur
Disposition gestellt.
