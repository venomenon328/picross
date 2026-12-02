# PLAN-WEB · Rätselplanung

Eigenständige statische Auswertung für Kampagnenplanung, registrierten Bestand
und offizielle Motivideen. Umfang und erste Kapiteldefinition stehen in
[PLAN-WEB #974](https://github.com/venomenon328/picross/issues/974). Das
[Kampagnenkonzept](../game/CAMPAIGN.md) beschreibt die Startziele.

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
Commit, Erzeugungszeit und verfügbarer Actions-Lauf stehen am Seitenende.
Nach der ersten Auslieferung wird der Datenstand mit dem Menüpunkt
**Auswertung neu erstellen – GitHub öffnen** ausschließlich in GitHub gestartet.

Im Bestand greifen die Filter gemeinsam. Breite und Höhe beziehen sich auf die
feste Orientierung (Spalten × Zeilen). In der Kampagne öffnen die Kapitel und
Zahlen die Verteilungen beziehungsweise die zugrunde liegenden Listen. Die
Matrix verwendet dieselben Filter und aggregiert Kategorie × Schwierigkeit.
Die globalen Bestandszahlen zählen die Rätsel-IDs einmal. Die Zuordnungen in den
Kapiteln dürfen sich überlappen. Das Planziel bezieht sich auf die separaten
Vormerkungen für sichtbare fertige Rätsel. Vorgemerkte Ideen bleiben Ideen.
Die Einschätzung von Meistereignung und Freischaltgruppen bleibt redaktionell.

## Redaktionelle Pflege

1. **Eingänge bereitstellen.** Die [offizielle Ideensammlung](../production/MOTIF_IDEAS.md),
   aktuelle Kapitel mit ihren Geltungsbereichen, betroffene registrierte
   Rätsel inklusive kleiner Ansicht und vorhandene Beurteilungen öffnen. Für
   maschinenlesbare Motiv- und Kapitelbindungen im aktuellen Arbeitsbaum
   `python -m tools.plan_web basis` ausführen.
2. **In ChatGPT oder Codex kuratieren.** Neue oder fachlich veränderte Ideen
   ausdrücklich mit Name, Hauptkategorie, Bildaufbau als zusätzlichem
   Motivhinweis, vorgeschlagener Breite × Höhe und Rastertyp bearbeiten.
   Passende und denkbare Kapitel mit konkretem Motivbezug begründen. Bei
   generischen Motiven regionalen Bezug offenlassen oder nachvollziehbar
   verneinen. Für betroffene vorhandene Rätsel ebenfalls das tatsächlich
   registrierte Motiv beurteilen. Übernahme bereits realisierter Ideen und
   Vormerkungen einzeln redaktionell entscheiden.
3. **Offizielle Quellen pflegen.** Die Markdownzeile mit stabiler
   `idee-…`-ID ist die einzige pflegbare Kandidatenquelle. Kategorien werden
   per `<!-- category: stabile-id -->` an die aktuelle Kategorienquelle
   gebunden. Tabellenzellen verwenden Klartext, mit `\|` für ein Pipe-Zeichen.
   IDs bleiben bei Änderungen erhalten. Nach dem Editieren erneut `basis`
   ausführen und die tatsächlich neu beurteilten Zeilen in den getrennten
   Planungsdaten binden. Falls eine ID entfällt, auch ihre Beurteilung und
   referenzierenden Verknüpfungen nachführen.
4. **Prüfen und manuell neu erstellen.** Den geplanten Commit lokal als
   Vorschau bauen und offene Fälle prüfen. Nach Integration den Bericht über
   den [manuellen Workflow](../../.github/workflows/plan-web.yml) am Branch
   `main` erzeugen. Das Erstellen greift ausschließlich auf die
   bereits gespeicherten Daten zu.

### Daten und Referenzen

| Quelle | Autoritative Felder |
| --- | --- |
| [Kategorien](../../content/categories.json) | Stabile IDs, Namen und Sortierung. |
| [Rätselrecords](../../content/puzzles) und dort gebundene Definitionen | Name, Kategorie, Modus, Sichtbarkeit, Maße, gespeichertes Difficulty-Ergebnis und überprüftes Profil `catalog-ui100-v1`. |
| [Motivideen](../production/MOTIF_IDEAS.md) | Stabile ID, Name, Kategorie, vorgeschlagene Maße, Variante und Motivhinweis. |
| [Kapitelplan](../../tools/plan_web/chapters.json) | `format`, `targets`, `chapters`, `produced`. Kapitel haben `id,name,kind,scope`. Die Arrayreihenfolge ist die Anzeige. |
| [Rätselbeurteilungen](../../tools/plan_web/puzzles.json), [Ideenbeurteilungen](../../tools/plan_web/candidates.json) | Objekte nach registrierter Rätsel-ID beziehungsweise offizieller Ideen-ID. |

Jede Beurteilung hat die exakten Felder
`basis,chapter_basis,outcome,note,matches,preferred`. `assessed` enthält
mindestens eine Beziehung mit `chapter,strength,reason`, einer Stärke
`passend` oder `denkbar` und einer Begründung je Kapitel. `note` ist dann
`null`. `unresolved` und `no_fit` erhalten eine Begründung in `note` und
eine leere Beziehungsliste. `preferred` ist `null` oder genau eine ID aus
den Beziehungen. Fehlender Eintrag und veraltete Bindung stehen sichtbar
offen. Ihre Beziehungen zählen in keinem Kapitelpool.

`basis` aus der Ausgabe von `basis` bindet bei Rätseln den Motivnamen,
die Kategorie-ID und die Bildidentität der kleinen Katalogvorschau. Bei Ideen
bindet sie Name, Kategorie-ID, Beschreibung, Breite, Höhe und Typ. Alle
Bindungen sind SHA-256 über kanonisches UTF-8-JSON. Die Kapitelbindung
enthält bei Eignungen die aus `chapters` ausgegebenen Hashes der genannten
Kapitel. Bei offenen oder abgelehnten Einschätzungen hat sie allein den
Schlüssel `all` mit der ausgegebenen Gesamtsumme der Kapitelbindungen als
Hash. Die Darstellungsreihenfolge und Änderungen außerhalb dieser Daten
wirken sich auf keine Bindung aus. Eine weitreichende Änderung, etwa ein
neues Kapitel, kann gerade zuvor kapitellose Motive neu prüfenswert machen.

`produced` ist nach Kandidaten-ID indiziert und enthält
`puzzle_id,reason,candidate_basis,puzzle_basis`. Damit wird das bezeichnete
registrierte Motiv sichtbar verlinkt und die Idee aus dem unproduzierten
Pool genommen. Bei einer geänderten Bindung bleibt die Verknüpfung als
erneut zu prüfen ausgewiesen und verhindert weiterhin Doppelzählung.
Namensähnlichkeit erzeugt keine Verknüpfung. Die offizielle Größe und
Variante bleiben bei verknüpften Ideen als Vorschlag lesbar.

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
  wird Python 3.11+ mit `fcntl` benötigt.
- GitHub-Environment `plan-web` für `main` konfigurieren. Dort
  `PLAN_WEB_SSH_HOST`, `PLAN_WEB_SSH_USER`, optional
  `PLAN_WEB_SSH_PORT` (Standard 22), `PLAN_WEB_REMOTE_ROOT` (absoluter
  dedizierter Webroot) und `PLAN_WEB_REMOTE_ACTIVATOR` (absoluter Skriptpfad)
  setzen. Als Environment-Secrets den dedizierten privaten
  `PLAN_WEB_SSH_KEY` und die separat geprüfte `PLAN_WEB_KNOWN_HOSTS` hinterlegen.
- Den dedizierten Ordner unter der gewählten URL statisch ausliefern und
  Zugriff, Sichtbarkeit und TLS separat festlegen. Das Hosting braucht
  `index.html` bei Verzeichnisaufrufen, `text/javascript` für `.mjs` und
  `application/json` für `.json`. Das Wurzel-`index.html` mit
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

Der Stand für Entscheidungen zum tatsächlichen Webbetrieb bleibt beim
zuständigen Betriebsauftrag. Der [Spiel-Webhostingvertrag](../operations/WEB_HOSTING.md)
gilt für das separate Spiel.
