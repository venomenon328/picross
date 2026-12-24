# Kampagne: Kapitel, Hilfen, Sterne und Fortschritt

## 1. Geltung und Zuständigkeit

- **Dokument-ID:** `CAMPAIGN`.
- **Status:** beschlossene Produktausrichtung; Zahlen in der Startkonfiguration sind eine zu erprobende Planungs- und Balancingbasis.
- **Zuständig für:** Kapitel und Wegenetz, Hilfen und Wertung, Meilen und Freischaltungen, dauerhaften Fortschritt und den einmaligen Übergang aus dem freien Entwicklungskatalog.
- **Datenform und Zugangsmodell:** [CAMPAIGN_DATA](CAMPAIGN_DATA.md). **Kapitelkarte:** [CAMPAIGN_MAP](CAMPAIGN_MAP.md).
- **Produktkern und Grenzen:** [Produktdefinition](../project/PRODUCT_DEFINITION.md).
- **Gestalterische Richtung:** [Gestaltungskonzept](../project/DESIGN_CONCEPT.md).
- **Aktuelle Spiel-/Speicherverträge:** [P1](PROTOTYPE_P1.md) und [Kontosynchronisierung](SAVE_SYNC.md). Ihre bestehenden Formate sind kein Nachweis, dass die hier beschriebenen Erweiterungen bereits implementiert sind.
- **Paketfolge, konkrete Schnittstellen und Lieferstand:** [KAMP #935](https://github.com/venomenon328/picross/issues/935) und seine PRs. Dieses Dokument ist kein Implementierungs-, Test- oder Abnahmenachweis.

Diese Datei ist die einzige fachliche Quelle für die Kampagnenregeln. Die
Planungswebsite zeigt ab Berichtsformat v6 Wegrollen, Meilen und Bekanntheit.
Ältere Berichte nennen noch die früheren Kapitelsternschwellen; diese gelten
nicht mehr. Diese Datei ersetzt
die frühere fehlerbasierte Wertung mit Undo-Ausschluss, getrennte unterstützte
Spielmodi und die Pflichtbelohnung für perfekte Lösungen aller regulären Rätsel
einer Sammlung. Allgemeine Spiel- und Produktionsregeln werden hier nicht kopiert.

## 2. CAMPAIGN-01 · Chapters and routes

The campaign is a world tour through geographic or cultural regions. Each
chapter mixes motif categories. A chapter is never a single category.
"The Road Less Drawn" is the provisional working title ([product definition](../project/PRODUCT_DEFINITION.md#81-working-title)).

The planning basis is **15 geographic and two bonus chapters** (Fantasy,
Science Fiction) of 28 puzzles each, 476 in total. A split into 17 geographic
and two bonus chapters is [decided](https://github.com/venomenon328/picross/issues/935#issuecomment-8013871450)
and follows separately. All chapters have the same size and may later grow to
30 puzzles with additional `way` nodes and the same structure. Regions, order
and motif lists stay open to trial. A campaign puzzle belongs to exactly one chapter and one
node. The assignment replaces neither the [category](CATEGORIES.md) nor the
difficulty rating.

### 2.1 Route network

A chapter is a network of puzzle nodes. Paths fork at junctions and join again.
It is not a pure tree: rejoining keeps every produced puzzle on a useful route.

| Role | Meaning | Start configuration per chapter |
| --- | --- | --- |
| `start` | Open as soon as the chapter opens | 4 |
| `junction` | Solving it opens every arm that leaves it | 2 |
| `way` | Regular puzzle on an arm | 16: arms of 4 and 3 after the first junction, of 4, 3 and 2 after the second |
| `goal` | Landmark at its real place on the regional map, the end of an arm | 3 |
| `master` | Optional peak behind its own goal | 3 |

```
4 starts ─ junction 1 ─┬─ familiar: 4 puzzles ─┬─ junction 2
                       └─ rare:     3 puzzles ─┘      │
          ┌───────────────────────────────────────────┤
          ├─ easy, well known:  4 puzzles ─ goal ─ master
          ├─ medium:            3 puzzles ─ goal ─ master
          └─ hard, rare:        2 puzzles ─ goal ─ master
```

25 puzzles are regular and three are masters. Counts, arm lengths, connections
and positions may differ between chapters. The
[data contract](CAMPAIGN_DATA.md) defines the checked limits.

**Every arm of the second junction ends in a master.** A master directly follows
exactly one goal, a goal leads to at most one master, and nothing follows a
master. Masters stay optional. A goal without a master is possible but
deviates from the start configuration.

- A master is in color and at least L4. One master per chapter should be L5.
  That stays a wish until a color L5 exists. Ratings are never adjusted to fit.
- The three masters of a chapter come from different fields where possible:
  nature, place and building, people and culture, technology and everyday life.
- The arms differ in difficulty. Better known motifs tend to lie on the easier ones.

**A junction never locks anything.** All its arms open together and stay open.
The player's first choice is the arm whose entry puzzle is solved first. It is
recorded once and never changes. Opening or starting a puzzle is no choice.

**The road less drawn.** At a junction with a familiar and a rare arm, the rare
arm is shorter and more demanding. Its motifs tend to be less widely known.
This is an editorial tendency with deliberate exceptions, never a claim about a
single puzzle. A sign may say only "vertraut" or "selten gezeichnet", never the
motif. "Selten gezeichnet" describes how familiar a motif is to the expected
international audience, not the value of a culture.

## 3. CAMPAIGN-02 · Sterne und dauerhafte Bestleistung

Jeder gültige Rätselabschluss erhält **einen bis drei Sterne**. Die einzige
Wertungsgröße ist die Anzahl tatsächlich ausgeführter lösungsverratender Hilfen
im gesamten abgeschlossenen Versuch:

| Verwendungen beider Hilfsarten zusammen | Sterne für den Abschluss |
| --- | --- |
| 0 | 3 |
| 1 | 2 |
| 2 oder mehr | 1 |

Jeder Versuch beginnt mit drei Fehlerprüfungen und drei Feldaufdeckungen.
Ab der zweiten Verwendung sinkt die Wertung bei weiteren verfügbaren Hilfen nicht mehr. Ein erfolgreich gelöstes Rätsel erhält immer mindestens einen Stern.
Falsche Einträge, manuelle Korrekturen, Radieren, Undo/Redo, Pause und Lösungszeit
verändern die Wertung nicht. Lösungsunabhängige Bedienhilfen wie Zoom,
Hinweisnavigation oder Strichzähler verbrauchen keine Sterne. Die bestehenden
Abschlussbedingungen des Spielvertrags gelten weiterhin.

Es zählt dauerhaft **die beste abgeschlossene Wertung je Rätsel**, nicht die
Summe aller Durchgänge. Eine Verbesserung von einem auf drei Sterne erhöht den
Sternbestand um zwei. Eine gleich gute oder schlechtere Wiederholung verändert
ihn nicht. Ein noch nicht abgeschlossener Versuch liefert keine Sterne.

Ein neuer Versuch beginnt mit leerem Arbeitsraster und null Hilfeverwendungen.
Er erhält die frühere Bestleistung, das bereits verdiente Abschlussbild und
erlangte Freischaltungen. Wiederholen ist damit eine Möglichkeit zur Verbesserung,
kein Weg zum beliebigen Ansammeln zusätzlicher Sterne für dasselbe Rätsel.

Der Hilfenzähler gehört zum Versuch. Undo/Redo, Zurücknehmen einer vorgegebenen
Zelle, Speichern, regulärer Neustart der Anwendung und Fortsetzen auf einem
anderen Gerät setzen ihn nicht zurück. Ein neues leeres Raster und die Wiederaufnahme
eines bestehenden Versuchs müssen unterscheidbar sein. Aktueller Versuch,
Bestleistung und erlangte Zugänge dürfen nicht als derselbe Speicherzustand
behandelt werden.

Sterne werden **nicht ausgegeben**. Sie sind eine dauerhaft erreichte Leistung.
Globale Sterne öffnen die [Bonuskapitel](#54-bonus-chapters); innerhalb der
Kapitel entscheiden Wege und [Meilen](#51-miles). Kapitelsterne sind die Summe der
Beststerne der Rätsel dieses Kapitels; globale Sterne summieren die Beststerne
aller Kampagnenrätsel, einschließlich bereits zugänglicher Bonuskapitel.

## 4. CAMPAIGN-03 · Zwei gleich bepreiste Hilfen

Beide Hilfen kosten jeweils eine Verwendung im gemeinsamen Hilfenzähler. Ihre
unterschiedliche Informationsmenge führt nicht zu verschiedenen Sternkosten.
Die vierte Werkzeugreihe zeigt beide Restvorräte getrennt. Die Tooltips
beschreiben ausschließlich kurz die jeweilige Funktion, auch bei deaktiviertem
Button; sie nennen weder Vorrat noch Sterne, Wertung oder Kosten. Ein zusätzlicher
Bestätigungsdialog bei jedem Aufruf ist keine Voraussetzung.

### 4.1 Aktuellen Stand auf Fehler prüfen

Eine ausgeführte Prüfung vergleicht **alle aktuell bestätigten Zellangaben**
mit der Lösung und markiert die dabei falschen Einträge. Dazu gehören falsche
Füllungen, falsche Farben und fälschlich gesetzte Leermarkierungen. Unbekannte
Zellen und noch unbestätigte Eingabevorschauen gelten nicht als Fehler.
Die Prüfung korrigiert keine Zelle automatisch.

Auch eine Prüfung ohne gefundenen Fehler zählt als eine Hilfe: Die Bestätigung
des bisherigen Stands liefert ebenfalls Lösungswissen. Ein Aufruf ohne prüfbare
Einträge, ein Abbruch vor der Ausführung oder ein technischer Fehlschlag zählt
nicht. Erneutes Anzeigen desselben bereits ermittelten Ergebnisses ist keine
zweite Prüfung; eine ausdrücklich neu ausgeführte Prüfung zählt erneut.

Das Ergebnis ist eine Momentaufnahme. Es aktualisiert sich nach weiteren
Einträgen nicht automatisch und bildet keinen dauerhaften Live-Fehlermodus.
Das Entfernen oder Verändern einer Markierung nach einer Eingabe darf nicht
verraten, ob die Korrektur richtig war. Eine erneute Richtig-/Falsch-Auskunft
erfordert eine neue ausdrückliche Prüfung.

<a id="42-ein-ausgewähltes-feld-vorgeben"></a>

### 4.2 Reveal a random filled cell

Clicking **Feld aufdecken** immediately requests one reveal; there is no second
cell-selection click or persistent reveal tool mode. Eligible cells are exactly
those that are unknown in the confirmed player grid (`-1`) and filled in the
solution (`> 0`). Choose uniformly over these cells, without weighting by line
or color, and enter the solution's exact color. Existing fills and X marks,
including incorrect ones, are not eligible. The help never reveals an empty cell.

With no eligible cell the button is disabled and no use is consumed, even if
the puzzle is still unsolved. The existing allowance, pending-save and input
guards also apply. The compact tooltip is defined in
[HAND_DRAWN_UI](HAND_DRAWN_UI.md).

Select the target once for each new action and bind it to the existing durable
help transaction. Only the matching successful local confirmation releases the
cell, exactly one help use and the feedback below. A failed operation reveals
nothing and consumes nothing; retry continues the same target and operation.
The help use precedes any resulting completion evaluation. Undo removes the cell
entry without refunding the use; redo restores the same entry without another
use. A separately requested new help after undo consumes another use.

After confirmation, briefly highlight the revealed cell's grid row and column,
independently of pointer position and normal hover/gesture orientation. Reuse
the restrained transparent band style in [HN-D03](CLUE_INTERACTION.md#hn-d03-hervorhebung-aus-der-gültigen-kontextquelle),
without obscuring marks or doubling the intersection. Keep the bands for
**2 seconds in total**, fading gently during the final **0.5 seconds**.
This feedback does not own input: normal play, ruler, color pickup, zoom and
undo/redo remain available once the durable transaction has finished.
A later successful reveal replaces the previous feedback and restarts its time.

The effect is transient and belongs only to its confirmed session and attempt.
Leaving the work page, replacing the puzzle/profile/attempt, restoring state,
losing focus or entering completion clears it; reopening never replays it.
Completion starts immediately and does not wait for the effect. Geometry changes
keep any remaining feedback aligned with its cell. The cell-animation preference
does not disable this orientation feedback, and no new setting is introduced.
Fading updates only the transient feedback layer, without full cell/fit/clue
analysis; expiry leaves no redraw work caused by this effect.

The reveal supplies a correct entry, not an explanation of the logical solution.
No intelligent hint solver is required. Existing storage/sync formats, history,
allowances and star rules remain unchanged. As for error checking, disclosed
information and counted use must stay together across saving and synchronization;
there is no separate assisted play mode.

The approved follow-up [KAMP-REVEAL-A](https://github.com/venomenon328/picross/issues/1134#kamp-reveal-a)
records delivery and acceptance separately from this target contract.

## 5. CAMPAIGN-04 · Miles and access

### 5.1 Miles

Every campaign puzzle carries one to three **miles** (UI: „Meilen“). The first
valid completion earns them once, independent of hints, stars and repeats.

| Miles | Difficulty level and mode |
| --- | --- |
| 1 | L1 monochrome or color, L2 monochrome |
| 2 | L2 color, L3 monochrome or color |
| 3 | L4 or L5, monochrome or color |

Editors derive the value from the current [rating](../difficulty/SD_CATALOG.md)
and store it in the campaign data. A later reassessment or raster revision does
not change a released value. Miles measure distance travelled, stars measure
performance. They use different names and symbols and are never spent. Chapter
miles are the sum over the solved puzzles of that chapter, masters included.

### 5.2 Access within a chapter

A puzzle in an open chapter is accessible when at least one direct predecessor
is solved and the chapter miles reach its gate. Start puzzles have neither
condition. A solved puzzle always stays accessible. Stars open nothing here.

| Start configuration | Value |
| --- | --- |
| Miles available | 50: 41 regular, 9 from masters |
| Composition | 11 puzzles with one mile, 12 with two, 5 with three |
| Gate of each goal | 16 chapter miles |
| Gate of each master | 22 chapter miles |

The following minimums count every solved puzzle, the named goal or master
included. They belong to one example distribution of the miles, not to a tested
balance.

| Arm of the second junction | Goal | Master |
| --- | --- | --- |
| Hard | 9 | 12 |
| Medium | 10 | 13 |
| Easy | 11 | 14 |

They use the rare arm of the first junction. Over its familiar arm the goals
take 11, 12 or 13 puzzles and the masters 14, 14 or 15. No master is needed for
a goal and one star per puzzle is enough. All regular puzzles together reach
every gate.

### 5.3 Travelling on

The first geographic chapter is open. The next one opens with the **first
solved goal** of the chapter before it. A solved goal in the last geographic
chapter completes the world tour. Neither step requires masters, all goals or a
star count. Visited chapters stay open.

### 5.4 Bonus chapters

Bonus chapters require the completed world tour and global stars:

| Global stars | Access |
| --- | --- |
| at least 330 | One bonus chapter of the player's choice |
| at least 420 | Both bonus chapters |

The first choice is recorded. Stars from the first bonus chapter count towards
the second threshold. There is no fixed order. A bonus chapter in which a puzzle
is already solved is open.

### 5.5 Balancing and lasting access

All numbers in §2.1 and §5 are a start configuration for the pilot, not a
measured balance. Fifteen chapters take at least 135, 150 or 165 completions
to a goal of the hard, medium or easy arm. With two stars each that yields 270,
300 or 330 stars. The shortest tour therefore stays below the first bonus
threshold. The pilot checks both thresholds. These sums do not replace play testing.

Access is derived from the campaign data and the lasting solved state, not
stored as a second truth. Released data may therefore change only in ways that
never withdraw access ([compatibility](CAMPAIGN_DATA.md#released-chapters)).
Repeats, worse results and new attempts change no access.

## 6. CAMPAIGN-05 · Difficulty and curation

Difficulty tends to rise within a chapter and across the tour. Neighbouring
chapters overlap: a master in chapter 1 may be harder than a start puzzle in
chapter 2. The chapter number is not a difficulty level.

[SD](../difficulty/PUZZLE_DIFFICULTY.md) and the
[active method](../difficulty/SD2_INTEGRATION.md) own the rating. The campaign
uses the rated level for miles and never adjusts a rating to fit a chapter.
Size or color alone does not mean harder. The higher value for L2 color rewards
the additional work and is no difficulty statement.

Chapter planning combines region, motif mix, mode, size, level, familiarity and
route role. Familiarity is an editorial assessment and cannot command a raster
difficulty: the final level is known only after rating the finished raster. The
[planning website](../tools/PLAN_WEB.md) shows stock and gaps. New motifs follow
the [authoring contract](../production/authoring/PUZZLE_AUTHORING.md). This
contract orders no puzzles and makes the catalog no CI test corpus.

## 7. CAMPAIGN-06 · Map, catalog and feedback

Each chapter appears as a regional map in the travel album. The
[map contract](CAMPAIGN_MAP.md) owns presentation, tooltips and navigation. A
global catalog lists the accessible puzzles across chapters. Categories, filters,
resume and every other route respect the same access rule.

A lock states its actual condition and the progress towards it: a missing
predecessor, chapter miles, a goal of the previous chapter, or world tour and
global stars. Every valid completion shows the full picture regardless of stars.
The spoiler limits of [catalog presentation](CATALOG_PRESENTATION.md) and the
product definition apply until then. Difficulty, miles and stars stay
distinguishable. The interface separates **world tour completed**, **all puzzles
solved** and **all stars earned**.

### 7.1 Route statistics

After the player's own first choice, a junction may show which share of players
chose each arm first. Statistics are optional and never influence access, miles
or stars. The game works fully without them.

- Show no share before the own choice, so the number does not steer it.
- Only accounts contribute, each at most once per junction, with the first choice
  the service receives. Guests send nothing and may see no share.
- Contributing needs an explicit, revocable consent without a preselected answer.
  Refusing has no disadvantage in the game.
- The service publishes whole percentages only and only from 20 contributing
  accounts per junction. It never publishes counts or individual choices.
- At the end of a chapter the player's own choices may be summed up locally:
  at how many junctions they took the rare arm.

The recorded first choices exist from the campaign start, independent of
whether statistics are available. They are the only basis of a later upload.

## 8. CAMPAIGN-07 · Einmaliger frischer Kampagnenfortschritt

Bei der tatsächlichen Einführung des Kampagnenmodus beginnt ein **neuer
Kampagnenfortschritt**. Fortschritt aus vorherigen Versionen mit frei zugänglichem
Rätselkatalog wird nicht übernommen: keine Arbeitsraster oder Versuche, keine
Abschlüsse oder Sterne, keine Bild-/Namensfreigaben, Kapitelzugänge oder
Fortsetzen-Verweise. Es gibt weder pauschale Drei-Sterne-Gutschriften noch eine
spätere Anerkennung alter Lösungen nach deren Freischaltung.

Das gilt auch für Hilfen und Sterne, die gegebenenfalls schon vor Einführung der
Kampagne in vorbereitenden Versionen angeboten werden. Diese Abschlüsse gehören
noch zum Prä-Kampagnenbestand. Das Bereitstellen einer solchen Vorstufe aktiviert
den Kampagnenneustart nicht vorzeitig.

Alte Spielstände bleiben passiv und getrennt erhalten oder werden gesichert.
Eine Löschung echter Nutzerdaten gehört nicht zum Kampagnenstart. Kontozugang,
Einstellungen und Anzeigepräferenzen bleiben erhalten. Eine spielbare
Legacy-Galerie oder allgemeine Profilverwaltung ist dafür nicht gefordert.
Vor der Aktivierung muss der einmalige Neuanfang verständlich angekündigt werden.

Die Trennung benötigt eine **stabile Kennung des Kampagnenfortschritts**, die
lokal und serverseitig dieselbe Datengrenze beschreibt. Ein neuer lokaler Ordner
allein genügt nicht. Alte Clients, Offlinebestände und bereits vorbereitete
Uploads bleiben im bisherigen Datenraum oder werden vor einem Zugriff auf den
neuen Bestand zurückgewiesen. Sie dürfen weder neue Kampagnenleistungen
überschreiben noch alte Abschlüsse in die neue Kampagne eintragen.

Mit dem Kampagnenraum beginnen auch die [gespeicherten Entscheidungen](CAMPAIGN_DATA.md#recorded-choices)
leer. Entscheidungen aus Pilot- oder Testprofilen werden nicht übernommen.

Diese Kennung ist weder die Rasterrevision eines Rätsels noch die bestehende
Server-Restoregeneration. Beide behalten ihre eigenen Bedeutungen und
Sicherheitsregeln. Exakte Save-/Protokollformen, Kompatibilitätsprüfung und
Einführungsreihenfolge werden in P1, SAVE_SYNC und dem Umsetzungspaket definiert.

Der Wechsel erfolgt einmalig. Gewöhnliche Softwareupdates, Schwellenanpassungen
und neue Rätsel oder Kapitel lösen keinen erneuten Kampagnenneustart aus und
entziehen keinen bereits verdienten Fortschritt oder Zugang. Die Kampagnenkennung
bleibt bei solchen Änderungen stabil. Die tatsächliche Aktivierung und ihre
geprüften Übergangsfälle werden im zuständigen Lieferpaket nachgewiesen;
diese Spezifikation führt keinen Reset aus.
