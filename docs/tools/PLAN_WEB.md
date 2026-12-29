# PLAN-WEB · Rätselplanung

Eigenständige Auswertung für Kampagnenplanung, registrierten Bestand und
offizielle Motivideen. Zuständig für Bericht, Darstellung, redaktionelle Pflege
und statische Veröffentlichung. Der [Schreibvertrag](PLAN_WEB_WRITES.md) besitzt
Vormerkungen, Rohideen und ihre getrennten Betriebsdaten. Der freigegebene
[F-Anmerkungsvertrag](PLAN_WEB_COMMENTS.md) besitzt die
öffentliche Kommentierung offizieller Objekte.
Das [Kampagnenkonzept](../game/CAMPAIGN.md) beschreibt die Startziele.
The [chapter overview](PLAN_WEB_CHAPTERS.md) owns the reservation-focused cards,
chapter illustrations and the shared unreserved puzzle filter.

## PW-UX-B

Approved clipboard target for [#1501](https://github.com/venomenon328/picross/issues/1501), pending implementation. In the official idea detail, place „Für PW kopieren“ by „Schließen“ with brief success feedback. Export one plain-text row with exactly five fields separated by literal tabs, no header or metadata.

| Position | Value |
| --- | --- |
| 1 | Nonblank motif name as text |
| 2 | Motif hint as text, empty if absent |
| 3 | Width in cells, decimal integer 1–50 or empty |
| 4 | Height in cells, decimal integer 1–50 or empty |
| 5 | mono or color, empty if unspecified |

Escape backslash, tab, carriage return and line feed in text as `\\`, `\t`, `\r` and `\n` respectively. Decode once, preserving empty fields and Unicode. Reject unknown or incomplete escapes, extra rows, wrong field counts and invalid values. Never truncate or clamp. No ID, date, chapter, category, assessment or comment.

In [PW](PRODUCTION_WORKSPACE.md#pw-ux-b), „Motividee einfügen“ beside „+ Neues Motiv“ reads on demand. Offer manual paste if reading is denied. Validate the entire row before opening a fresh editable draft. Preserve the previous draft on failure. Default precision to „Ungefähr“, leave colour count and reference empty and keep personal execution and directory preferences. No sync, binding or production start. Round-trip „Singzikade“ with its hint, 15 × 20 and mono.

## Lieferstand und freigegebene Folgepakete

Die statische Erstfassung ([PR #975](https://github.com/venomenon328/picross/pull/975)),
[PLAN-WEB-B](https://github.com/venomenon328/picross/pull/977) und
[PLAN-WEB-D](https://github.com/venomenon328/picross/pull/980) sind integriert.
B enthält Darstellung und öffentliche statische Auslieferung, D die unten
beschriebene Kapitel- und Ideenpflege. Der
[bestätigte Livebericht zu B](https://github.com/venomenon328/picross/issues/974#issuecomment-7361354600)
ist keine Behauptung einer späteren Liveaktivierung von D oder C.

Für PLAN-WEB-C ist [D01 entschieden](https://github.com/venomenon328/picross/issues/974#issuecomment-7361506758):
Lesen und Rohideen sind öffentlich; Vormerkungsmutationen benötigen den
gemeinsamen Freischaltcode. Der [Schreibvertrag](PLAN_WEB_WRITES.md) konkretisiert
Datenformen, HTTP, Sessions, Konkurrenz, Migration und Prüfbedarf.
Die v3-Umsetzung und ihre technischen Nachweise gehören zu [PR #983](https://github.com/venomenon328/picross/pull/983).
Die [Betriebsanleitung](../../server/plan_web/README.md) beschreibt Einrichtung und Wiederaufnahme.

PLAN-WEB-C, der [CAS-Fix](https://github.com/venomenon328/picross/pull/989) und
[PLAN-WEB-E](https://github.com/venomenon328/picross/pull/992) sind integriert.
E umfasst gebündelte GitHub-Reads und die kompakte Vorschlagsliste. Der aktuelle
Betriebsstand wird in #974 anhand tatsächlicher Betreiberbelege geführt.

**PLAN-WEB-F ist im [Draft-PR #997](https://github.com/venomenon328/picross/pull/997) umgesetzt.**
[Anmerkungen](PLAN_WEB_COMMENTS.md) gelten für integrierte Rätsel und offizielle
Motivideen, öffentlich ohne Bearbeitungsmodus. Eingegangene Rohvorschläge
bleiben ausgeschlossen. Bedienung, dritte Betriebsdatei, Kompatibilität und
expliziter Idee-zu-Rätsel-Transfer sind dort abschließend abgegrenzt.

## Eingegangene Vorschläge in Motivideen

Unter den Filtern zeigt **Eingegangene Vorschläge** die noch offenen, unkuratierten
Motivnamen. Acht Namen bilden eine Seite. Suche und Seitenwechsel arbeiten auf
der vollständig gelesenen Liste im Browser. Offizielle Filter, Kapitelzahlen und
Beurteilungen verwenden weiter die redaktionellen Quellen. **Motiv vorschlagen**
öffnet das Formular. Eine bestätigte Einreichung zeigt ihre Seite und eine
aufklappbare Quittung. Bei unterbrochener Bestätigung bleibt derselbe Entwurf
im Tab für den nächsten Versuch erhalten.

## Darstellungsvertrag ab PLAN-WEB-B

- **Motivideen haben keine Schwierigkeit.** In ihren Listen, Details und
  kapitelbezogenen Ideenansichten erscheinen weder Schwierigkeitswerte oder
  -hinweise noch entsprechende Tags. In der Ideenansicht entfallen
  Schwierigkeitsfilter, -sortierung und Kategorie-×-Schwierigkeit-Matrix.
  Der bisherige Schalter zum Einbeziehen unbekannter Ideenschwierigkeit
  entfällt vollständig. Ein internes nullable Feld darf erhalten bleiben.
- **L1–L5 gelten für integrierte Rätsel.** In Kampagne und Bestand wirken
  diese Filter nur auf fertige Rätsel. Ideen folgen den fachlich passenden
  gemeinsamen Filtern; ein Ansichtswechsel übernimmt keine versteckte
  Schwierigkeitsauswahl oder -sortierung auf Ideen. Keine reguläre
  Unbekannt-Stufe in Bestandsfiltern, Matrizen oder Kapitelverteilungen und
  kein Tag „Unbekannt · 0“. Fehlende gültige Bestandsbewertung ist ein
  Datenfehler; es wird weder eine Stufe erfunden noch ein Rätsel still entfernt.
- **Raster links, Abschlussbild rechts.** Jeder bisherige Abschlussbildkontext
  eines integrierten Rätsels zeigt beide Darstellungen nebeneinander:
  Bestandslisten, aus Kapiteln/Zahlen/Verteilungen/Matrix geöffnete
  Rätsellisten und Rätseldetails, auch beim Aufruf aus einer verknüpften Idee.
  Beide bleiben vollständig und proportional, einschließlich schmaler
  Ansichten. Das Raster verwendet gespeicherte Lösung, Palette und Maße
  derselben gebundenen Definition. Keine Neuproduktion, Solverläufe oder
  Änderung von Spielassets. Beide Darstellungen gehören zum selben Snapshot.

| Stabile Kapitel-ID | Name und geografischer Umfang ab B |
| --- | --- |
| `nordafrika` | **Nordafrika und Arabien**: bisheriges Nordafrika plus Arabische Halbinsel. |
| `afrika-suedlich-sahara` | **Subsahara-Afrika**: nur Umbenennung, gleicher Umfang. |
| `west-zentralasien` | **West- und Zentralasien**: ohne Arabische Halbinsel; Levante, Anatolien, Kaukasus, Iran und Zentralasien bleiben enthalten. |

Kapitelzahl, Reihenfolge, Mengen und Freischaltplanung blieben in B erhalten.
Betroffene Beurteilungen und Vormerkungen tatsächlich neu prüfen, einschließlich
`unresolved`/`no_fit` mit `chapter_basis.all`. Neue Hashes dürfen keine
ungeprüften Aussagen bestätigen. Keine pauschale Verschiebung aller asiatischen
Motive; begründet offene Fälle bleiben sichtbar.

## Kapitel- und Ideenpflege ab PLAN-WEB-D

[PLAN-WEB-D](https://github.com/venomenon328/picross/issues/974#issuecomment-7361842433)
trennt das bisherige Kapitel `sued-osteuropa` in zwei eigenständige stabile IDs:

| Kapitel-ID | Geografischer Umfang |
| --- | --- |
| `suedeuropa` | Iberische und italienische Halbinsel, ihre Inseln und Kleinstaaten, Malta, Griechenland, Zypern. |
| `osteuropa` | Polen, Tschechien, Slowakei, Ungarn, Baltikum, Balkan außer Griechenland, Rumänien, Bulgarien, Moldau, Ukraine, Belarus und europäisches Russland; kulturelle Grenzbezüge zur europäischen Türkei möglich. |

Die übrige Anzeigereihenfolge blieb erhalten. KAMP-G teilt nach der
[Entscheidung vom 24.12.2026](https://github.com/venomenon328/picross/issues/935#issuecomment-8013871450)
zwei weitere Kapitel. Die neuen stehen an der Stelle ihres Vorgängers:

| Entfallene ID | Kapitel-ID | Name und geografischer Umfang |
| --- | --- | --- |
| `west-mitteleuropa` | `westeuropa` | **Westeuropa**: Britische Inseln, Frankreich und Benelux. |
| `west-mitteleuropa` | `mitteleuropa` | **Mitteleuropa**: deutschsprachiger Raum und mitteleuropäische Alpen. |
| `ostasien` | `japan` | **Japan** |
| `ostasien` | `china-korea-mongolei` | **China, Korea und Mongolei**: China, Korea, Taiwan und Mongolei. |

Entfallene IDs werden nicht umgedeutet. Vormerkungen darauf bleiben als
[prüfbedürftig](PLAN_WEB_WRITES.md#vormerken-eines-rätsels) erhalten, bis sie
auf der Website neu gesetzt oder aufgehoben werden.

Die Startplanung umfasst 17 geografische und zwei Bonuskapitel. Mengen je
Kapitel und Schwellen folgen der
[Startkonfiguration](../game/CAMPAIGN.md#21-route-network), derzeit 28 Rätsel
je Kapitel und 532 insgesamt. Dies ist ein Planwert, keine endgültige Freigabe
der Mengen oder Reiseroute.

Offizielle Motivideen sind ausschließlich noch nicht realisierte Motive. Bei
beauftragter Ideenpflege den aktuellen registrierten Bestand vollständig
abgleichen. Tatsächlich realisierte Motive aus der Ideentabelle, ihren
Beurteilungen und aktiven `produced`-Verweisen entfernen. Historische
Zuordnungen bleiben über frühere Git-Stände nachvollziehbar. Bloße
Namensähnlichkeit ist kein Nachweis; inhaltlich eigenständige Varianten bleiben.
Keine automatische Kuration beim Berichtsbau.

Bei Kapitelbeurteilungen eine bis vier gut begründbare Eignungen explizit als
`passend` oder `denkbar` aufführen, auch wenn keine eindeutige Herkunft feststeht.
`unresolved` erst ab mindestens fünf ähnlich plausiblen Kapitelalternativen ohne
klareren Motivschwerpunkt; eine knappe Begründung genügt statt einer langen
Liste. `no_fit` bleibt für Motive ohne konkreten sinnvollen Kapitelbezug;
fehlende oder veraltete Prüfung bleibt von beiden Statuswerten verschieden.
Die KI begründet tatsächliche kulturelle, historische oder natürliche Bezüge,
nicht bloße weltweite Verbreitung. Diese Regel ist ein Kurationsvertrag, keine
automatische neue Zuordnungslogik.

## Vorschau aus einem Git-Commit

Python 3.11+ mit dem aktuellen Sicherheitsupdate und Git genügen. Im
Repository ausführen und einen neuen Ausgabeordner unter einem bestehenden
Verzeichnis wählen.

```sh
python -m tools.plan_web build --commit "$(git rev-parse HEAD)" --output ../vorschau/planung
python -m http.server 8765 --bind 127.0.0.1 --directory ../vorschau
```

Danach [http://127.0.0.1:8765/planung/](http://127.0.0.1:8765/planung/) öffnen.
Alternativ eine neue `.zip`-Datei als Ausgabe angeben und ihren Inhalt im
statischen Zielordner entpacken. CI-Reviewpakete funktionieren auf demselben Weg.
`manifest.json` bindet alle HTML-, CSS-, JavaScript-, JSON- und Bilddateien.
Seit Berichtsformat v2 bindet der Generator je Rätsel das Abschlussbild unter
`images/<id>.png` und das gelöste Raster unter `grids/<id>.png` an die
Rätsel-ID. Die Manifestprüfung prüft beide Ressourcen und den Rasterkopf mit
den gebundenen Maßen. Commit, Erzeugungszeit und verfügbarer Actions-Lauf
stehen am Seitenende.

### Rätseldetail und Hintergrund (PLAN-WEB-H-B)

Listen und Karten laden weiterhin das Lösungsraster und das Abschlussbild.
Im geöffneten Rätseldetail steht danach bei individuell gewähltem Hintergrund
ein drittes beschriftetes Bild. Bei genügend Platz sind die drei Bildflächen
gleich hoch, bei schmaler Ansicht umbrechbar. Die Bilder behalten ihr
Seitenverhältnis. Der Hintergrund liegt in voller Auflösung auf neutralem
Papier und lässt sich per Klick oder Enter vergrößern. Escape oder Schließen
führt zum Detail und zur aktuellen Schaltfläche zurück. Filter, Navigation und
Anmerkungsentwurf bleiben erhalten. Die Vergrößerung verwendet dieselbe
statische URL. Ein Ladefehler wird im Detail angezeigt. Für `none` erscheint
„Kein Hintergrund“, für `standard` „Kein individuelles Hintergrundbild (Standard)“.

Das mit `picross-plan-web-report-v4` eingeführte Hintergrundformat gilt auch in
neuen Berichten. Jede Rätselzeile enthält genau
`background: {status, file, width, height}`. Bei `selected` verweist
`file` auf `backgrounds/<id>.png`, mit 2304 × 576 oder 2304 × 768 laut PNG.
Bei `none` und `standard` sind diese drei Werte `null`. Ideen enthalten
kein Hintergrundfeld. Das Original aus `record.background` unter
`game/art/backgrounds/<id>.png` stammt aus demselben gebundenen Git-Commit.
Pfad, reguläre Datei, Bytezahl, SHA-256, PNG-Struktur und Geometrie werden
geprüft, mit der bestehenden 32-MiB-Einzelgrenze und den
[HG31-Profilen](../production/PUZZLE_BACKGROUNDS.md#hg31-two-closed-image-profiles).
Der Bericht enthält exakt die referenzierten Originale. ZIP, Manifest,
Aktivierer und statische Allowlist verwenden dieselben relativen Pfade.
Fehlende oder ungültige `selected`-Quellen stoppen den Build.
Die redaktionelle `basis` bleibt unabhängig vom Hintergrund. v5 ergänzte die
[Kapitelillustrationen](PLAN_WEB_CHAPTERS.md#chapter-06--asset-and-rollout-boundary).
Neue Berichte verwenden `picross-plan-web-report-v6` mit
[Meilen und Bekanntheit](#planungsziele-meilen-und-bekanntheit-kamp-p).
Das Bundleformat bleibt gültig und v1 bis v5 bleiben lesbar. Vor dem ersten
v6-Livebericht die
[kompatible Betriebsaktualisierung](../../server/plan_web/README.md#aktualisierung-auf-kamp-p)
durchführen.

### Planungsziele, Meilen und Bekanntheit (KAMP-P)

`chapters.json` hat das Format `picross-plan-web-v2`. `targets` enthält genau:

| Feld | Bedeutung je Kapitel |
| --- | --- |
| `regular`, `master` | Reguläre Rätsel und Meister, zusammen das Planziel. |
| `roles` | Anzahl je [Wegrolle](../game/CAMPAIGN.md#21-route-network): `start`, `junction`, `way`, `goal`, `master`. |
| `miles` | Anzahl der Rätsel je Meilenwert `1`, `2`, `3`. |

`roles.master` entspricht `master`. Die Summen von `roles` und `miles`
entsprechen jeweils dem Planziel. Abweichungen stoppen den Bericht.

Meilen gelten nur für Rätsel. Sie folgen der
[Kampagnenregel](../game/CAMPAIGN.md#51-miles) aus Stufe und Modus. Der
Generator übernimmt Regel und Meilenschwellen aus
[campaign_data.py](../../tools/campaign_data.py) als `campaign` in den Bericht,
und die Oberfläche wendet sie an. Weder Quellen noch Bericht speichern einen
Meilenwert je Rätsel. Ideen haben keine Schwierigkeit und keine Meilen.

`familiarity` ist die redaktionelle Einschätzung, wie bekannt ein Motiv dem
erwarteten internationalen Publikum ist: `familiar` („Vertraut“), `rare`
(„Selten gezeichnet“) oder `null` („Offen“, noch nicht eingeschätzt). Sie
bewertet keine Kultur, ist von Eignung und `outcome` unabhängig und gehört in
keine Bindung. Ohne tatsächliche Beurteilung bleibt sie `null`.

Quellstände mit `picross-plan-web-v1` werden nicht umgedeutet: Der Berichtsbau
lehnt sie mit „Unbekannte Version“ ab. Ausschließlich der
[Vorschlagsabschluss](PLAN_WEB_WRITES.md#ausführung-und-bestätigung) liest sie
noch, wenn der gebundene Integrationscommit vor KAMP-P liegt.

Nach der ersten Auslieferung wird der Datenstand mit dem Menüpunkt
**Auswertung neu erstellen – GitHub öffnen** ausschließlich in GitHub gestartet.

Inventory filters combine. Width and height use the fixed orientation
(columns × rows). The inventory list, puzzle filter statistics and
category × difficulty matrix with its cell lists use the shared filtered
inventory in the applicable views. This includes the
[unreserved puzzle filter](PLAN_WEB_CHAPTERS.md#chapter-03--unreserved-puzzle-filter)
in Kampagne and Bestand. Ideas follow the presentation contract above.
The [chapter reservation basis](PLAN_WEB_CHAPTERS.md#chapter-01--shared-reservation-basis)
governs reservation counts, distributions and their lists independently.

Global inventory counts use each puzzle ID once; chapter suitability may overlap.
The planning target refers to separate reservations of visible completed puzzles.
Ideas close no difficulty or master gap. Master suitability and unlock groups
remain editorial decisions.

## Redaktionelle Pflege

1. **Eingänge bereitstellen.** Die [offizielle Ideensammlung](../production/MOTIF_IDEAS.md),
   aktuelle Kapitel mit ihren Geltungsbereichen, betroffene registrierte
   Rätsel inklusive kleiner Ansicht und vorhandene Beurteilungen öffnen. Für
   maschinenlesbare Motiv- und Kapitelbindungen im aktuellen Arbeitsbaum
   `python -m tools.plan_web basis` ausführen. Wenn der Auftrag Vorschlagspflege
   einschließt, zusätzlich `planning/idea-inbox.json` explizit am aktuellen
   Head von `plan-web-data` lesen und den Beobachtungscommit festhalten.
2. **In ChatGPT oder Codex kuratieren.** Neue oder fachlich veränderte Ideen
   ausdrücklich mit Name, Hauptkategorie, Bildaufbau als zusätzlichem
   Motivhinweis, vorgeschlagener Breite × Höhe und Rastertyp bearbeiten.
   Passende und denkbare Kapitel mit konkretem Motivbezug begründen. Bei
   generischen Motiven die Eignungen nach der Kapitel- und Ideenpflege ab D
   konkret prüfen; Mehrdeutigkeit allein ist kein Grund für `unresolved`. Für betroffene vorhandene Rätsel ebenfalls das tatsächlich
   registrierte Motiv beurteilen. Bei beauftragter Vorschlagspflege die
   Eingänge gegen offizielle Ideen und integrierten Bestand auf Doppelungen
   prüfen. Bereits realisierte
   Ideen nach tatsächlichem Motivabgleich entfernen; etwaige Vormerkungen
   einzeln redaktionell prüfen. Keine automatische
   KI-Ausarbeitung durch Formular, Seitenaufruf oder Berichtsbau.
3. **Offizielle Quellen pflegen.** Die Markdownzeile mit stabiler
   `idee-…`-ID ist die einzige pflegbare Kandidatenquelle. Kategorien werden
   per `<!-- category: stabile-id -->` an die aktuelle Kategorienquelle
   gebunden. Tabellenzellen verwenden Klartext, mit `\|` für ein Pipe-Zeichen.
   IDs bleiben bei Änderungen erhalten. Nach dem Editieren erneut `basis`
   ausführen und die tatsächlich neu beurteilten Zeilen in den getrennten
   Planungsdaten binden. `familiarity` nur bei tatsächlicher Einschätzung
   setzen, sonst `null`. Falls eine ID entfällt, auch ihre Beurteilung und
   referenzierenden Verknüpfungen nachführen.
4. **Auftrag im normalen PR prüfen.** Bei Vorschlagspflege die beschlossenen
   Übernahmen, Doppelungen und Ablehnungen als neue Batchdatei zusammen mit
   den redaktionellen Änderungen prüfen lassen. Eine Lieferung kann auch
   ausschließlich Doppelungen oder Ablehnungen enthalten. Der
   [Schreibvertrag](PLAN_WEB_WRITES.md#ki-pflege-und-abschluss) definiert Eingänge
   und Bindung. Einen vollständigen Vorschau-Bericht am geprüften Stand lesen.
5. **Abschlüsse nachlesen.** Nach Einführung von G verarbeitet der
   [Abschlussworkflow](../../.github/workflows/plan-web-resolve.yml)
   die gebundenen Entscheidungen nach dem freigegebenen Main-Merge. Den
   Actions-Lauf und anschließend den aktuellen Inboxstand für die betroffenen
   IDs nachlesen. Erst bestätigte Einzelabschlüsse als erledigt führen.
   Für eine neue statische Auswertung den
   [manuellen Berichtsworkflow](../../.github/workflows/plan-web.yml) am Branch
   `main` gesondert starten. Die öffentliche Liste liest den Betriebsstand.
6. **Anmerkungen realisierter Ideen nachführen.**
   Bei Entfernung einer offiziellen Idee deren stabile ID und den belegten
   Main-Quellstand erhalten. Nur mit ausdrücklich bestätigtem Motivabgleich
   auf ein integriertes Rätsel die [Anmerkungszuordnung](PLAN_WEB_COMMENTS.md#f-d05--explizite-zuordnung-von-idee-zu-rätsel)
   separat im Datenbranch ausführen. Ohne eindeutige Zuordnung bleiben die
   Anmerkungen erhalten; keine Namensheuristik und kein Produktionsdatenfeld.

### CI bei redaktioneller Pflege

Bei Änderungen an offiziellen Ideen, Kapiteln, Beurteilungen oder
Abschlussaufträgen wählt der Paketplan das Modul `tools.plan_web.data`.
[CI_WORKFLOW_V2](../ci/CI_WORKFLOW_V2.md#modules)
regelt den Prüfweg und die Buildausnahme für die Planungsdaten.
Das Modul prüft neue Batchdateien und ihre Main-Referenzen im gebundenen
Testmerge sowie die Leser mit kleinen Beispieldaten. Die ausgelieferten Ideen
und Kapitel prüft kein Test, sondern der Bau der Planungswebsite. Nur eine
ausdrücklich angeforderte `plan-web-preview.zip`-Reviewdatei baut den Bericht
aus dem Produkthead. Vor der Abgabe redaktioneller Daten den
Bericht lokal bauen; ein `basis`-Abgleich allein ersetzt das nicht. Fachliche Sichtung der tatsächlich
geänderten Beurteilungen bleibt Aufgabe des jeweiligen Redaktionspakets.
Für Änderungen am Berichtsgenerator oder seiner Darstellung wählt der
Paketplan `tools.plan_web.generator`. Der [Schreibdienst](PLAN_WEB_WRITES.md#technische-vorbereitung-und-prüfbedarf)
hat eine eigene Werkzeugprüfung. Die CI erzeugt keine neue Kuration oder
Liveveröffentlichung.

### Wiederverwendbarer Einstieg für die Bestandsanalyse

> Analysiere den aktuellen registrierten Rätselbestand und seine
> Kapitelbeurteilungen nach PLAN-WEB. Pflege offizielle Ideen im beauftragten
> Umfang. Beziehe offene Motivvorschläge nur ein, wenn ich diese Option
> ausdrücklich wähle. Lies dann den aktuellen Datenhead und die daran
> gebundene Inbox. Lege eindeutige Entscheidungen als Batchdatei in den
> regulären PR und lass mehrdeutige Einträge offen. Der Auftrag zum
> Redaktions-PR umfasst keine direkte Datenrefmutation. Prüfe nach einem
> freigegebenen Merge den Abschlusslauf und den aktuellen Inboxstand.

Auch bei älteren Arbeitsaufträgen gelten die aktuellen verlinkten Quellen.

### Daten und Referenzen

| Quelle | Autoritative Felder |
| --- | --- |
| [Kategorien](../../content/categories.json) | Stabile IDs, Namen und Sortierung. |
| [Rätselrecords](../../content/puzzles) und dort gebundene Definitionen | Name, Kategorie, Modus, Sichtbarkeit, Maße, gespeichertes Difficulty-Ergebnis und überprüftes Profil `catalog-ui100-v1`. |
| [Motivideen](../production/MOTIF_IDEAS.md) | Stabile ID, Name, Kategorie, vorgeschlagene Maße, Variante und Motivhinweis. |
| [Kapitelplan](../../tools/plan_web/chapters.json) | `format`, `targets`, `chapters`, `produced`. Kapitel haben `id,name,kind,scope`. Die Arrayreihenfolge ist die Anzeige. |
| [Rätselbeurteilungen](../../tools/plan_web/puzzles.json), [Ideenbeurteilungen](../../tools/plan_web/candidates.json) | Objekte nach registrierter Rätsel-ID beziehungsweise offizieller Ideen-ID; fachliche Eignungen bleiben in `main`. |
| `plan-web-data:planning/reservations.json` | Ab C alleinige aktuelle Vormerkungsquelle nach einmaliger überprüfter Migration; kein Bestandteil der statischen Berichtswahrheit. |
| `plan-web-data:planning/comments.json` | Öffentliche Anmerkungen und ausdrücklich bestätigte Idee-zu-Rätsel-Zuordnungen ab F. |
| `plan-web-data:planning/idea-inbox.json` | Ab C rohe Motivnamen und Bearbeitungsstatus; keine offiziellen Kandidaten. |

Die folgenden Beurteilungsfelder beschreiben die redaktionellen Quellen
und das gelieferte statische Format bis einschließlich D. C löst die Autorität
von `preferred` gemäß [Schreibvertrag](PLAN_WEB_WRITES.md#datenautorität-und-umstellung)
ab: Das Altquellenfeld dient nur der einmaligen kontrollierten Übernahme;
Berichte ab v3 geben es weder bei Rätseln noch bei Ideen aus. Berichtsbau
liest keine Betriebsdaten und importiert keine alten Vormerkungen erneut.
Die Oberfläche erhält seit v3 aktuelle Vormerkungen ausschließlich über den
getrennten Dienst; Ausfall ist kein Anlass für einen Snapshotfallback.

Jede Beurteilung hat die exakten Felder
`basis,chapter_basis,outcome,note,matches,preferred,familiarity`. `assessed` enthält
mindestens eine Beziehung mit `chapter,strength,reason`, einer Stärke
`passend` oder `denkbar` und einer Begründung je Kapitel. `note` ist dann
`null`. `unresolved` und `no_fit` erhalten eine Begründung in `note` und
eine leere Beziehungsliste. `preferred` ist `null` oder genau eine ID aus
den Beziehungen. Fehlender Eintrag und veraltete Bindung stehen sichtbar
offen. Ihre Beziehungen zählen in keinem Kapitelpool. Bei Rätseln bleiben
frühere passende und denkbare Empfehlungen als vorläufige Vormerkung
[auswählbar](PLAN_WEB_WRITES.md#vormerken-eines-rätsels).

`basis` aus der Ausgabe von `basis` bindet bei Rätseln die redaktionelle
Motividentität: SHA-256 über das kanonische UTF-8-JSON-Array
`["puzzle-motif-v2", id, name, category_id]`. Die stabile Rätsel-ID, der
Motivname und die Kategorie-ID sind maßgeblich; die Bild-, Raster- und
Hintergrundbytes gehören nicht dazu. Die Vorschau und alle anderen
Berichtsressourcen bleiben unabhängig davon vollständig an den Quellcommit
und ihre geprüften Hashes gebunden. Eine reine gestalterische Überarbeitung
ändert die Kapitelbeurteilung nicht. Ändert sich bei gleichem Namen und
gleicher Kategorie der fachlich relevante Bildinhalt, muss diese Änderung
redaktionell neu beurteilt werden; der Bericht erkennt keine Motivsemantik
in Pixeln. Bei Ideen bindet `basis` weiterhin Name, Kategorie-ID,
Beschreibung, Breite, Höhe und Typ. Alle Bindungen sind SHA-256 über
kanonisches UTF-8-JSON. Die Kapitelbindung
enthält bei Eignungen die aus `chapters` ausgegebenen Hashes der genannten
Kapitel. Bei offenen oder abgelehnten Einschätzungen hat sie allein den
Schlüssel `all` mit der ausgegebenen Gesamtsumme der Kapitelbindungen als
Hash. Die Darstellungsreihenfolge und Änderungen außerhalb dieser Daten
wirken sich auf keine Bindung aus. Eine weitreichende Änderung, etwa ein
neues Kapitel, kann gerade zuvor kapitellose Motive neu prüfenswert machen.

Die einmalige Umstellung auf `puzzle-motif-v2` in
[PLAN-WEB-RESERVATIONS-A](https://github.com/venomenon328/picross/issues/1308)
vergleicht alle alten Motiv- und Kapitelbindungen; nur bereits aktuelle
oder anhand der tatsächlich geänderten Vorschau fachlich neu geprüfte
Beurteilungen erhalten die neue Bindung. Sie ändert weder Eignungsstärken
noch ungeklärte Entscheidungen automatisch. Keine Migration beim
Berichtsbau, keine Änderung an Ideen- oder Betriebsdaten.

`produced` ist ein weiterhin lesbares Kompatibilitätsfeld für ältere
Quellstände: nach Kandidaten-ID indiziert mit
`puzzle_id,reason,candidate_basis,puzzle_basis`. Es verlinkt dort das
registrierte Motiv und verhindert Doppelzählung, auch bei veralteter Bindung.
Ab D sollen fertig produzierte Motive nach redaktioneller Bestätigung nicht
als aktive Ideen oder `produced`-Verweise verbleiben. Bei Entfernung einer
Ideen-ID auch ihre Beurteilung und Verknüpfung entfernen; historische Stände
bleiben lesbar. Namensähnlichkeit allein löst keine Entfernung aus.

## Statische Veröffentlichung

Vorgesehen ist der statische Bereich `/planung/` auf dem vorhandenen VPS.
Alternativ funktionieren ein eigener Host oder ein anderer Unterpfad.
Ressourcen liegen relativ zum jeweiligen Snapshot. Das Standardziel ist über
die Repositoryvariable `PLAN_WEB_BASE_URL` ersetzbar. Beim Build muss es
die URL des Einstiegs mit abschließendem Schrägstrich bezeichnen.

Für eine separat beauftragte Erstbereitstellung:

- Eigene POSIX-Zielablage und eigenes unprivilegiertes SSH-Konto einrichten.
  Das Konto darf in diesen Planungsordner schreiben. Spielverzeichnis und
  Spiel-Deploykonto sind getrennt. Das [Aktivierungsskript](../../tools/plan_web/publication.py)
  als betreiberverwaltete Datei außerhalb des Webroots installieren. Remote
  wird Python 3.11+ mit `fcntl` benötigt. Vor dem ersten v6-Snapshot
  Dienst, Aktivierer und Proxy wie in der Betriebsanleitung aktualisieren.
  Bereits ausgelieferte Snapshots bleiben unter ihren URLs lesbar.
- GitHub-Environment `plan-web` für `main` konfigurieren. Dort
  `PLAN_WEB_SSH_HOST`, `PLAN_WEB_SSH_USER`, optional
  `PLAN_WEB_SSH_PORT` (Standard 22), `PLAN_WEB_REMOTE_ROOT` (absoluter
  dedizierter Webroot) und `PLAN_WEB_REMOTE_ACTIVATOR` (absoluter Skriptpfad)
  setzen. Als Environment-Secrets den dedizierten privaten
  `PLAN_WEB_SSH_KEY` und die separat geprüfte `PLAN_WEB_KNOWN_HOSTS` hinterlegen.
- Den dedizierten Ordner unter der gewählten URL mit TLS **öffentlich ohne
  vorgeschalteten Passwortschutz und ohne verpflichtende Ersatzanmeldung**
  ausliefern. Dies gilt für Einstieg, Snapshotseiten und sämtliche benötigten
  Ressourcen. Ab B die konkrete Webserveranleitung beziehungsweise vorhandene
  Planungskonfiguration darauf abstimmen: bisherige Basic-Auth-Regeln für
  diesen Bereich entfernen beziehungsweise geerbte Regeln dort gezielt
  aufheben. Keine pauschale Änderung der Zugriffsregeln anderer Dienste.
  Die tatsächliche Serveränderung bleibt Teil eines gesonderten Liveauftrags.
  Das Hosting braucht
  `index.html` bei Verzeichnisaufrufen, `text/javascript` für `.mjs` und
  `application/json` für `.json` und `image/png` für die explizit erlaubten
  Rätsel-PNGs unter `images/`, `grids/` und `backgrounds/` sowie Kapitel-PNGs
  unter `chapter-images/`. Das Wurzel-`index.html` mit
  `Cache-Control: no-cache` ausliefern. `snapshots/` kann wegen
  unveränderlicher URLs mit langem Cache ausgeliefert werden.
  Verzeichnisauflistung und Dateien mit Dot-Präfix bleiben gesperrt.
- Unter GitHub Actions **PLAN-WEB Auswertung** starten, Branch `main`
  auswählen. Der Standardlauf liefert das ZIP für eine Probe. Erst
  `publish` aktiviert den SSH-Veröffentlichungsweg. Der Lauf bindet den
  vom Dispatch erfassten Main-Commit. Bei Bedarf URL, Quellenstand und
  Ressourcen über HTTP prüfen.

Ein Archiv wird zuerst vollständig übertragen, anhand seines Transferhashes
und Manifests geprüft und außerhalb des sichtbaren Einstiegspunkts entpackt.
Der Host verschiebt die unveränderlichen Dateien in `snapshots/<lauf>-<versuch>-<commit>/`.
Dann ersetzt er ausschließlich die Einstiegsdatei atomar. Eine Sperre und
die Reihenfolge nach Laufnummer und Versuch schützen vor später eintreffenden
älteren Läufen. Bereits offene Seiten bleiben in ihrem versionierten Ordner.
Alte Snapshotordner bleiben für offene Seiten und bewusstes Aufräumen
verfügbar. Ein fehlgeschlagener Build oder Transfer verändert den Einstieg
nicht. Eine Reviewvorschau ist kein Main-Release und wird vom Aktivierungsskript
abgewiesen.

### Gezielte Umstellung eines passwortgeschützten Planungsbereichs

Die [Nginx-Referenz](../../tools/plan_web/nginx-planning.conf) ist eine
eigenständig prüfbare Vorlage für den Unterpfad `/planung/`. Die konkrete
Webserverplattform und die bestehenden Regeln sind vor dem Liveeingriff am
Ziel zu prüfen. Bei Nginx den bisherigen Planungspfadblock im zuständigen
TLS-`server` durch ein Include der Vorlage ersetzen. Den Wert von `root`
auf das Elternverzeichnis von `PLAN_WEB_REMOTE_ROOT` zeigen lassen. Der
Ordnername muss zur URL passen. Bei abweichendem Unterpfad sämtliche
`/planung`-Pfade der Vorlage entsprechend ändern. Eine nur für den Bereich
geltende Passwortregel entfernen. `auth_basic off` im Planungsblock hebt
eine geerbte Basic-Auth-Regel für den Einstieg und die freigegebenen
Snapshotpfade auf. Einen gegebenenfalls vorgeschalteten Auth-Proxy ebenfalls
gezielt nur für diese Pfade umstellen. TLS-, Server- und Zugangseinstellungen
anderer Bereiche beibehalten.

Bei einer anderen Serverplattform im zuständigen virtuellen Host denselben
Pfadbereich ausdrücklich öffentlich konfigurieren. Den vorhandenen
Authentifizierungsschutz für diesen Bereich auf der Ebene entfernen oder
übersteuern, auf der er tatsächlich greift. Der Pfadvertrag umfasst
`/planung/`, dessen `index.html` und die vollständig geprüften
`snapshots/<lauf>-<versuch>-<commit>/` mit HTML, CSS, JS, JSON und PNGs.
Staging-, Punktdateien und Verzeichnisauflistungen bleiben gesperrt.

Bei Nginx die wirksame Konfiguration mit `nginx -t` prüfen und im
Liveauftrag neu laden. Einstiegsseite, Ziel der Weiterleitung und sämtliche
Einträge des Snapshotmanifests per HTTP ohne `Authorization` abrufen. Status,
MIME-Typ und das Ausbleiben von `WWW-Authenticate` prüfen. Zusätzlich
überprüfen, dass ein bisher geschützter Nachbarpfad seine Zugangskontrolle
behält. Der Draft-PR dokumentiert die isolierte Referenzprobe. Die echte
Entsperrung und ihr HTTP-Nachweis erfolgen im gesonderten Liveauftrag.

Für die Schreibaktionen gilt die entschiedene
[D01-Zugriffstrennung](PLAN_WEB_WRITES.md#öffentlicher-zugriff-und-schreibberechtigung):
Rohideen öffentlich, Vormerkungen mit Freischaltcode. Die C-Umsetzung ergänzt
einen eng begrenzten API-Pfad, ohne den statischen Bereich wieder zu sperren.
Dienst, echte Datenbranchinitialisierung und Geheimnisse benötigen anschließend
den gesonderten Betriebsauftrag. Der tatsächliche Betriebsstand bleibt dort.
Der [Spiel-Webhostingvertrag](../operations/WEB_HOSTING.md) gilt für das separate Spiel.
