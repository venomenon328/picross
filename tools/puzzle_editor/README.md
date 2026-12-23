# Lokaler Picross-Bestandseditor · PE-APP-B

Eigenständiges Offlinewerkzeug für bereits registrierte Rätsel. Der
[Fachvertrag §13](../../docs/tools/PUZZLE_EDITOR.md#13-pe-edit2-gezielte-pflege-statt-vollbestandsprüfung)
definiert die lokale API und ihre Grenzen; der
[Paketentscheid](https://github.com/venomenon328/picross/issues/640)
führt K01–K08, T01–T03, unabhängiges Review A01 und persönliche Bedienprobe U01.

## Beide Sprachen am Motiv

Öffne **DE / EN · Texte** am ausgewählten Rätsel, auch wenn es ausgeblendet ist. Prüfe Namen über die Rätselpflege. Vergleiche den deutschen Text mit Bild, Kategorie und Belegen. Speichere den Entwurf, prüfe die Fassung und bestätige beim Übernehmen gegebenenfalls das Ersetzen. Kontrolliere den neu gelesenen Stand.

Rechts steht der wirksame englische Text: der aktuelle öffentliche Stand plus deine gespeicherten eigenen Änderungen. Neue oder geänderte öffentliche Texte erscheinen automatisch, solange du den Text nicht selbst geändert hast. **Vorschau** zeigt den Vergleich. Bestätige geschützte Änderungen einzeln. Eine KI-Antwort kannst du korrigieren oder ablehnen. Markiere nur selbst geprüfte Fassungen als geprüft. **Lokalisierung** zeigt dieselbe offene Eingabe. Bei Konflikten wähle zwischen Eingabe und gespeichertem Text und prüfe erneut. Nur gespeicherte Arbeit überlebt sicher einen Neustart. Steht am Text **Konflikt mit main** oder **Herkunft unbekannt**, entscheide ihn unter **Lokalisierung**. Solche Texte bietet **Für Sprach-PR** nicht an.

Für **Private PW-Übergabe** wähle die Datei am registrierten Motiv. Vergleiche den Eingang mit Deutsch, Zielbasis und beiden heutigen Fassungen. Entscheide jedes Feld einzeln. Bei unklarem Ausgang öffne dieselbe Datei erneut. Übertrage erst die angezeigte Eingangsbestätigung zurück ins PW. Bei einem ungeklärten Zwischenstand behalte beide Originale.

Im eigenen Bestand kannst du geprüfte Namen und Informationen für einen späteren **Sprach-PR** auswählen. Prüfe die Schlüssel und die Dateiliste gegen den aktuellen Hauptbranch. Die Ausgabe ist eine lokale Vorschau. Die Pflegeliste bleibt unverändert. Veröffentlichung und erneute Prüfung gehören zu einem eigenen Auftrag.

## Motivinformationen

1. **Motivinformationen** öffnet direkt das ausgewählte Rätsel im lokalen Stand. Eingaben aus der Rätselpflege bleiben bis zur Übernahme getrennt. Ohne Auswahl zuerst nach Name, ID oder Kategorie suchen. Zielsprache bei Bedarf wählen. Mehrere Filter gelten gleichzeitig. Auch ausgeblendete Rätsel erscheinen. Bei gleichen Namen entscheidet die ID. „Deutsch ausgesetzt“ bedeutet, dass die alte Prüfung nicht mehr zum Motivkontext passt.
2. Aktuelles Bild, Text und Belege anhand des [Leitfadens](../../docs/tools/MOTIF_INFO.md#editorial-checklist) prüfen. Text, Art und für jeden Beleg Titel, Fundstelle und Aussage eintragen. Abweichungen von 50–90 Wörtern oder ein bis zwei Absätzen begründen. **Entwurf lokal speichern** erhält die Eingaben über einen Neustart. **Eingaben zurücksetzen** lädt den gespeicherten Stand. **Letzte Bearbeitung zurücknehmen** holt den Vorgänger zurück.
3. Für einen Vorschlag zuerst Handarbeit speichern. Änderungswunsch eintragen, Auftrag kopieren und mit **Aktuelles Bild speichern** genau das angezeigte Bild manuell an ChatGPT oder Codex übergeben. Gerade bei unveröffentlichten Bildern kann das Bild auf GitHub abweichen. Nur die vollständige JSON-Antwort einfügen. Vorschlag mit Bestand und Entwurf vergleichen, verwerfen oder gegebenenfalls korrigiert als ungeprüften Entwurf übernehmen.
4. Bei geändertem Kontext die bisherige Fassung am neuen Bild prüfen und als neuen Entwurf speichern. Erst nach fachlicher Kontrolle **Motiv und Belege geprüft** wählen. **Übernahme prüfen** zeigt beide vollständigen Fassungen. Auch bei einer reinen Quellenkorrektur den Ersatz bestätigen. **In Bestand übernehmen** schreibt nur den gewählten Rätselrecord. Im eigenen Bestand anschließend die Pflegeliste unter **Zur Rätselpflege** prüfen. Veröffentlichen bleibt eine separate Aktion. Mit `--root` bleibt die Änderung im gewählten Checkout.
5. **Zur Übersetzung** öffnet die passende Zeile. Fehlt die Sprache, lege sie unter **Lokalisierung** an. Eine neue deutsche Fassung lässt die bisherige Übersetzung zur Prüfung stehen. Nur geänderte Belege lassen die Sprachprüfung gültig. Offene Eingaben vor dem erneuten Öffnen sichern.

Bei Unterbrechung denselben PE-Zustandsordner verwenden. Den privaten Verlauf in
`motif-desk.sqlite` und den gesamten Ordner `bestand` einschließlich Schlüssel und
Pflegeliste zusammen sichern. Ein offenes Inhaltsjournal über die angezeigte Recovery
auflösen. Danach Bestand und Liste neu lesen. Bei unklarer Zuordnung keine Dateien
löschen oder von Hand nachtragen. Bei einem Konflikt mit main vor dem Verwerfen
auch die abhängigen Änderungen prüfen. Die [Dienstbeschreibung](../../docs/tools/PUZZLE_EDITOR.md#note-replay)
erklärt die Wiederaufnahme.

<a id="übersetzungen"></a>

## Lokalisierung

Öffne **Lokalisierung** auch ohne Rätselauswahl. **Zur Rätselpflege** wechselt zurück. Ungespeicherte Übersetzungseingaben bleiben beim Wechsel im Tab. Speichere sie vor dem Schließen oder Neuladen. Für geprüfte Pflegepläne gilt [Verwerfen und Bereichswechsel](#verwerfen-und-bereichswechsel). Entwürfe gelten nur für die deutschen Spieltexte aus Katalog, Kategorienamen, Motivnamen, Motivinformationen, Spielerhilfe, Sprachwahl, Einstellungen, Buchnavigation, Spielerkonto, Sync, Partie, Webrahmen und drei Bildtiteln. Ältere Entwürfe lassen sich direkt öffnen. Neue Texte aus main erscheinen sofort, fehlende Übersetzungen als fehlend. Entwürfe bleiben im PE-Zustandsordner unter `catalog-translations`, außerhalb der Pflegeliste. Die private Entwurfsdatei bleibt lokal.

Die **Sprachverwaltung** zeigt je Zielsprache den gespeicherten Fortschritt. **Implementiert** bezieht sich auf den geladenen Spielbestand. Ein Entwurf kann davon abweichen. Öffne **Französisch · fr-FR** direkt. Alle noch fehlenden Einträge haben im Auftrag leere Textfelder.

Mit **Treffer zur Prompt-Liste hinzufügen** sammelst du über mehrere Filter und Seiten hinweg. Gleiche Schlüssel zählen einmal. **Ganze Prompt-Liste** zeigt auch verdeckte Treffer. Über **Weitere Texte suchen** kannst du ergänzen. Für Motivinformationen sind 15, für Hilfetexte 30, für gemischte UI-Texte 50 und für kurze Namen 100 gute Startwerte.

Im eigenen Bestand öffnet **Implementieren** die Liste deiner gespeicherten Änderungen dieser Sprache. Vorher zeigt den Text in main, Nachher deinen Text, jeweils mit allen Mehrzahlformen. Wähle einzelne Änderungen oder nutze **Alle auswählen** und **Keine auswählen**. Offene Abgleiche, veraltete, ungeprüfte und entfallene Texte stehen mit Grund in der Liste, sind aber nicht wählbar. **Auswahl mit main vergleichen** zeigt genau diese Änderungen. Ändert sich danach die Auswahl, ein Text oder main, vergleiche erneut. Prüfe insbesondere Ersetzungen öffentlicher Fassungen und die GitHub-Anmeldung unter Rätselpflege. Der Spieler unterstützt die Formen one und other. Erst nach Bestätigung erstellt der PE einen separaten Entwurfs-PR für diese eine Sprache.

Der PR ändert deinen Entwurf nicht. Veröffentlichte Texte tragen bis zum Merge den Hinweis **im PR #n**. Bearbeitest du einen davon weiter, ist die neue Fassung wieder wählbar. Nach dem Merge den Bestand aktualisieren. Der PE erkennt die übernommenen Texte und entfernt sie aus deinem Entwurf. Neuere und nicht gewählte Änderungen bleiben. Wird der PR ohne Merge geschlossen, bleibt alles erhalten und ist nach dem Aktualisieren wieder wählbar. Der kurze Bericht je Sprache steht danach oben beim PE-Bestand. Ohne Verbindung oder Anmeldung bleibt der Hinweis auf den PR stehen. Nimmst du eine Änderung zurück, die schon im PR steckt, schließe auch den PR, sonst gilt nach dem Merge dessen Text.

Kommt beim Erstellen keine Bestätigung, wähle dieselben Änderungen und vergleiche erneut, bevor du weiterarbeitest. Ein schon angelegter PR wird dann fortgesetzt. Meldet der PE einen offenen Sprach-PR ohne lokalen Nachweis, merge oder schließe ihn zuerst auf GitHub. Einen geschlossenen PR mit genau diesem Stand kannst du dort wieder öffnen. Lösche die Datei `published-<Sprache>.json` neben dem Entwurf nicht. Fehlende Texte verwenden die vorhandene öffentliche Fassung oder Deutsch. Die Spielversion ändert sich erst mit einem neuen Build.

1. Unter **Sprache anlegen** die Kennung (z. B. `en`) und die Mehrzahlformen wählen. `other` gehört immer dazu. Für Englisch wähle `one` und `other`. Eine vorhandene Sprache mit **Öffnen / aktualisieren** laden.
2. Bereich und Prüfbedarf eingrenzen. **Webrahmen** filtert die Browsertexte innerhalb der Einstellungen. Behalte Produktname und Buildkennung als Platzhalter und setze das Prozentzeichen passend zur Sprache. Nutze für die Vorschau `--scope settings`. Den gemeinsamen Knopf „Speichern erneut versuchen“ findest du im Katalog. **Partie** enthält Fortsetzen, Arbeitsblatt, Speichern, Wiederherstellung und Abschluss. Prüfe bei Handpflege und KI-Import beide Formen für Restmengen, Fehler und Sterne. Achte auf die Richtung beim Ersetzen von Spielstand oder Backup. **Einstellungen und Buchnavigation** umfasst Anzeige, Rätselansicht und Wege im Buch. Prüfe beim Countdown für Handarbeit und KI beide Formen mit `{count}`. **Sprachwahl** bleibt ein eigener Bereich. **Katalog** enthält auch Meldungen mit mehreren Formen. Bei `ui.catalog.best` gibst du zum Beispiel `Best: {count} star out of 3` für `one` und `Best: {count} stars out of 3` für `other` ein. Prüfe bei Handarbeit und KI-Vorschlägen beide Zeilen zusammen. **Kategorien** zeigt alle Kategorienamen, auch unbenutzte. Du übersetzt nur den Namen. Geschweifte Klammern gehören dort zum Text. Die deutschen Kategorien verwaltest du weiter in der Rätselpflege. Unter **Spielerhilfe** findest du alle vier Kapitel samt Lehrbeispielen. Prüfe Zahlen, Farben, X und Leerfelder am Diagramm. Behalte F für Füllen und R für Radieren bei. Der Schriftzug „Hilfe“ gehört zu **Bildtitel**. Wähle **Sprachwahl** für die Texte der Spracheinstellung. Beim zugänglichen Namen steht `{name}` für die unveränderte Eigenbezeichnung. Du kannst den Platzhalter im Satz verschieben. Alle gesetzten Filter müssen zutreffen. Unter dem Schlüssel stehen Kontext, Fundstelle und Hinweise. **Bearbeiten** öffnet den Zieltext. Platzhalter wie `{number}` je Form genau einmal verwenden. Auch zur reinen Prüfung eines gespeicherten Textes **Vorschau erstellen** wählen.
3. Suche in Schlüssel, Deutsch oder Ziel mit Bereich und Prüfbedarf kombinieren. **Menü und Navigation** fasst die Navigation zusammen. Zum Übersetzen alle passenden Treffer markieren oder einzelne Haken setzen. Eine Wahl umfasst alle Formen. Die Zähler beziehen sich auf sämtliche Treffer, auch auf weiteren Seiten. Filterwechsel lassen die Auswahl bestehen. **Markierte** zeigt nur Gewähltes. Geprüfte Texte erst nach Warnung einbeziehen. Fehlendes oder ausgesetztes Deutsch sperrt die Zeile.
4. **Auswahl prüfen** zeigt auch verdeckte Texte. Zum Ändern zurück über **Bearbeitung verwerfen**. Vor dem Bestätigen alle Zeilen und das optionale Glossar auf private Angaben prüfen. Wähle 1 bis 150 Texte pro Gruppe. Der Editor kann die Gruppen verkleinern. Nur den einzelnen Auftrag manuell in den Chat kopieren, bei gesperrter Zwischenablage mit Strg+C. Den Tab und den PE offen lassen.
5. Antworten in beliebiger Reihenfolge als vollständige JSON-Objekte ohne Markdown einfügen. Mehrere mit einer eigenen Zeile aus drei Bindestrichen trennen. **Antworten prüfen** merkt gültige Gruppen vor. Fehler im Eingabefeld korrigieren. Zu große Gruppen über **Kleiner aufteilen** mit neuen Kennungen erneut anfordern. **Nächste Gruppen** öffnet die nächste Runde, sobald alle laufenden Antworten gültig sind.
6. Öffentliche Fassung, eigene gespeicherte Änderung, Vorschlag und Ergebnis vergleichen. **Korrigieren** und **Korrekturen erneut prüfen** machen eine neue Entscheidung für den geänderten Text nötig. Jede Zeile einzeln oder gesammelt annehmen oder verwerfen. Sammelannahme lässt geschützte Zeilen aus. Ersetzen geprüfter Handarbeit und unveränderte Neubindung eines veralteten Textes einzeln bestätigen. **Als geprüft markieren** ist eine eigene Entscheidung. **Entscheidungen speichern** übernimmt alle Gruppen zusammen. Die Bildprüfung bleibt separat.
7. Bei geändertem Bestand oder unklarer Speicherantwort **Öffnen / aktualisieren** wählen. Prüfe zuerst, was tatsächlich gespeichert wurde. Die bisherigen Markierungen gelten nur für den alten Stand. Nach ausdrücklichem Leeren kannst du frühere Eingaben im Tab mit den neuen Quellen vergleichen. Für dieselbe Sprache als neue Einzelpflege verwenden oder nach neuer Auswahl unter **Korrigieren** einsetzen. Vorschau und Entscheidung wiederholen. Entfallene Texte bleiben separat lesbar. Fehlende Quelldateien zuerst im Bestand klären. Nach dem Neustart bleiben nur gespeicherte Entwürfe.

Wähle **Motivnamen** für Handpflege oder KI-Aufträge. Prüfe jede Übersetzung am Motiv, auch bei unveränderten Eigennamen. Verwende höchstens 128 Zeichen in einer Zeile. Akzente und geschweifte Klammern gehören zum Namen. Öffne die Sprache nach deutscher Rätselpflege erneut. Neue Namen fehlen zunächst, umbenannte behalten ihre bisherige Übersetzung als veraltet. Entfallene Texte bleiben einsehbar. Eine neue Kategorie ändert keine Namensprüfung. Für die [Offline-Vorschau](../../docs/tools/I18N_MODEL.md#offline-previews) nutze `--scope names`.

Ohne lokalen englischen Entwurf zeigt **en** unter **Sprachstände** den geprüften englischen Spielbestand aus `content/i18n/en.json`. Er enthält Katalog, Kategorien, Motivnamen, Sprachwahl, Spielerhilfe, Einstellungen, Buchnavigation, Spielerkonto, Sync, Partie, Webrahmen und drei Bildtitel. Unter **Bildtitel** siehst du die Textprüfung, die Bindung an den Zieltext und das Prüfergebnis der deutschen und übersetzten Datei getrennt. Steht ein anderer Wortlaut in Klammern, passt die Zeichnung nicht zum Text. Auch eine geprüfte Übersetzung braucht eine passende Bilddatei. Handpflege und KI-Antworten bestätigen kein Bild. Erst das Speichern legt deine private Arbeitsfassung an. Sie enthält nur deine eigenen Änderungen. In der Vorschau siehst du öffentliche Fassung und eigene Änderung nebeneinander. Die deutschen Quellen sind Katalog, Spielerhilfe (`game/ui/help_text.gd`), Sprachwahl, Einstellungen (`game/ui/settings_text.gd`), Spielerkonto und Sync (`game/model/account_messages.gd`), Partie (`game/ui/play_text.gd`), Kategorien, registrierte Rätsel, Bildtitel und deren Manifest.

Unter **Spielerkonto und Sync** kannst du Texte filtern, direkt bearbeiten oder für den KI-Austausch auswählen. Verschiebe Platzhalter wie `{name}` bei Bedarf. Verwende keine echten Kontodaten oder Codes. Prüfe nach dem Speichern den erneut geöffneten Entwurf. Mit `--scope account` exportierst du die geprüften Kontotexte.

Für die [Offline-Vorschau](../../docs/tools/I18N_MODEL.md#offline-previews) eine Kopie des Entwurfs verwenden. Sie verbindet deine geklärten Änderungen mit dem öffentlichen Stand des Checkouts. Offene Abgleiche zeigt sie mit der öffentlichen Fassung. Die Vorschau veröffentlicht nichts. Mit `--scope categories` erhältst du die aktuellen geprüften Namen je Kategorie-ID, mit `--scope language` die Sprachwahl und ohne Bereichsangabe den Katalog. Mit `--scope settings` exportierst du Einstellungen und Buchnavigation. Mit `--scope play` erhältst du die Partietexte. Mit `--scope help` exportierst du nur die geprüften aktuellen Hilfetexte. Verwende für jede Ausgabe einen neuen Dateinamen. Beispiel mit einer Entwurfskopie außerhalb des Checkouts

```sh
python -m tools.i18n_preview ../draft-en.json ../help.json --locale en --forms one other --scope help
```

Die [Integration ins Spiel](../../docs/tools/I18N_MODEL.md#bundled-text) erfolgt getrennt. Englisch ist für Spieler noch gesperrt.

### Abgleich mit main

Der private Entwurf speichert nur deine eigenen Änderungen je Text, zusammen mit der öffentlichen Fassung, von der du ausgegangen bist. Alles andere folgt dem geladenen Bestand. Nach **Bestand aktualisieren** gilt:

- Unberührte Texte und Texte, die du auf den Ausgangsstand zurückgesetzt hast, zeigen die neue öffentliche Fassung.
- Stimmt deine Änderung mit main überein, ist sie erledigt und verschwindet aus deinem Entwurf. Spätere Änderungen in main gelten dann wieder.
- Hast nur du geändert, bleibt deine Fassung (**Eigene Änderung**).
- Haben du und main unterschiedlich geändert, steht der Text unter **Abgleich mit main** als **Konflikt mit main**.

Ein älterer Entwurf (v1) hat keinen Verlauf. Gleiche Texte folgen main, fehlende werden aus main ergänzt. Abweichende Texte stehen als **Herkunft unbekannt** im Abgleich, auch wenn main den Text gar nicht kennt. Der PE rät keine Herkunft. Die Datei bleibt beim Öffnen unverändert.

Unter **Abgleich mit main** siehst du je Text Sprache, Ausgang, deine lokale und die aktuelle öffentliche Fassung. Mit dem Filter **Abgleich offen** findest du sie auch in der Tabelle. **Öffentlich übernehmen** entfernt deine Änderung. **Lokal behalten** macht die angezeigte öffentliche Fassung zur neuen Basis. **Lokal behalten und bearbeiten** öffnet danach die normale Bearbeitung. Jede Entscheidung betrifft nur diesen Text, alle anderen bleiben nutzbar. **Abgleich speichern** schreibt erledigte Änderungen fort und wandelt einen älteren Entwurf um. Die alte Datei bleibt dabei bis zur bestätigten Rücklesung als `v1-backup-<Sprache>.json` erhalten. Schlägt ein Speichern oder eine Entscheidung fehl oder bleibt die Antwort aus, sperrt der Tab weitere Eingaben. Öffne die Sprache dann neu und prüfe, was gespeichert ist, bevor du erneut entscheidest.

## Windowsstart

Den MSI-Kandidaten installieren: per-user ohne Administrator unter
`%LOCALAPPDATA%/Programs/PicrossPuzzleEditor`. Startmenü und optionale
Desktopverknüpfung starten die private Laufzeit. Vor Upgrade oder Deinstallation
alle PE-Instanzen geordnet beenden, auch mit anderem Checkout/Zustandsordner.
Ein laufender oder unklarer Zustand sperrt MSI; es gibt keinen Hardkill.
Checkout, Port, Theme, Inhaltsdateien, portable Ordner und PW bleiben erhalten.

### Eigener PE-Bestand und Veröffentlichen

Der PE arbeitet mit einem eigenen Bestand unter
`%LOCALAPPDATA%/PicrossPuzzleEditor/bestand` ([§16](../../docs/tools/PUZZLE_EDITOR.md#16-pe-pflege-b--eigener-bestand-und-veröffentlichen)).
Der erste Start lädt einmalig den aktuellen main-Stand (Git im Suchpfad nötig,
etwa 1 GB, einige Minuten). Danach:

- **Speichern** übernimmt eine geprüfte Änderung in den Bestand und in die Liste
  unveröffentlichter Änderungen oben im Editor.
- **Aktualisieren** holt den neuesten main-Stand und wendet offene Änderungen
  erneut an. Ohne offene Änderungen geschieht das beim Öffnen automatisch.
- **Änderungen veröffentlichen** legt einen PR an, wartet auf die CI und mergt.
  Anmeldung wie im PW: GitHub CLI (`gh auth login`) oder Umgebungstoken.
- **Verwerfen** zeigt zuerst alle betroffenen Einträge. Eine Kategorieänderung
  kann eine Motivinformation und darüber einen späteren Bildimport betreffen.
  Prüfe die Rätsel-IDs und Änderungsarten. Erst die Bestätigung löscht die
  angezeigten Einträge samt Importkopien und baut den Bestand neu auf.
  Abbrechen erhält alles. Bei geänderter Liste die Auswahl erneut prüfen.

Bei einem Konflikt zeigt die Liste, wie weit der PE gekommen ist. Nach 1 von 5
ist Eintrag 2 blockiert. Die letzten drei warten noch auf ihre Prüfung.
Bearbeiten bleibt gesperrt. Prüfe den ersten offenen Eintrag und vor dem
Verwerfen auch die abhängigen Änderungen und Importkopien.

Bei **Veröffentlichung fortsetzen** zuerst Phase, Branch und die gegebenenfalls
bestätigte PR-Nummer prüfen. Auch nach fehlgeschlagenen Checks oder einem
Neustart gilt der gespeicherte Vorgang. In der Phase CI kann das Ergebnis
des Merges noch unklar sein. Nach Bestätigung liest der PE zuerst den PR.
Ist er offen, kann er nach erfolgreichen Prüfungen gemergt werden. Ist der
Merge bestätigt, prüft der PE die Dateien und schließt den Vorgang lokal ab.
Die Wiederherstellung des Inhaltsjournals ist davon unabhängig.

Meldet der PE „ohne Merge geschlossen“, wurden die Änderungen vielleicht über
einen anderen PR in main übernommen. **Übernahme auf main prüfen** liest den
PR und den aktuellen main-Stand nur. Die Vorschau zeigt Ursprungs-PR, geprüften
main-Stand und jeden Eintrag. Fehlt ein Nachweis, nennt sie Einträge und Gründe
und ändert nichts. Auch lokale Indexabweichungen vom veröffentlichten Stand
sperren den Abschluss. Nur bei vollständigem Nachweis erscheint **Veröffentlichung
lokal abschließen**. Danach steht der Bestand auf dem geprüften main-Stand, die
Pflegeliste samt Importkopien ist geleert und das Ergebnis heißt „anderweitig
integriert“. Wird der Abschluss unterbrochen, setzt **Lokalen Abschluss
fortsetzen** genau diesen Vorgang fort, auch bei einem nur teilweise umgestellten
Bestand. Abweichende, keinem gebundenen Stand zugehörige Dateien bleiben erhalten
und sperren die Fortsetzung. Auch die vom unterbrochenen Abschluss eindeutig
gebundenen Git-Sperren werden bei der ausdrücklichen Fortsetzung abgeschlossen.
Fremde oder nicht belegbare Git-Sperren bleiben erhalten und blockieren den
Abschluss. Auf GitHub ändert sich nichts.

Alternativ das portable Diagnose-ZIP vollständig in einen eigenen Programmordner entpacken und
`Picross-Bestandseditor.exe` doppelt anklicken. Kein Administrator, Pythonsetup,
Gitdownload oder Internet zur Bedienung erforderlich. EXE und `_internal` gemeinsam
erhalten. „Ordner wählen“ öffnet ein bestehendes Picross-Gitcheckout; Pfad und
Port bleiben im Starter sichtbar. „Editor starten“ öffnet den Standardbrowser.
Bei Portbelegung einen freien anderen Port ausdrücklich wählen. Ein weiterer
Start für dasselbe Checkout meldet die bestehende Instanz und schreibt nicht.

Das native Fenster bleibt für „Browser öffnen“ und „Geordnet beenden“ verfügbar.
Tab schließen beendet den Dienst nicht. Beenden wartet laufende Fachoperationen
ab; dabei weder Task-Manager-Kill noch Löschen von Journal-/Lockdateien verwenden.
Für einen Checkoutwechsel zuerst Browseränderungen übernehmen/verwerfen,
geordnet beenden und mit der neuen Ordnerwahl starten. Kein Import von Pythoncode
oder UI aus dem Datencheckout. App-Updates verwenden ausschließlich den getrennten signierten PE-Kanal.

Entwicklerfallback mit CPython 3.13.14 x64, Pillow 12.3.0 und Tcl/Tk 8.6.15 aus
dem vertrauenswürdigen Programmcheckout:

```powershell
python -m tools.puzzle_editor
python -m tools.puzzle_editor --root E:\Test\picross --state E:\Test\pe-state --port 0
```

Ohne `--root` startet der eigene PE-Bestand. `--root` ist der Entwicklermodus
mit gewähltem Checkout, ohne Bestandsliste und ohne Veröffentlichen; gestartet wird erst per Button.
Der separate Zustandsordner enthält `config.json` mit letztem Pfad/Port und Hell/Dunkel-Auswahl; eigene Updateentscheidungen und temporäre Übergaben stehen getrennt in `.updates/`.
Standard: `%LOCALAPPDATA%/PicrossPuzzleEditor`. Keine Bilder, Inhalte oder Saves
in Einstellungen/Browserstorage. Temporäre Importe und Pläne außerhalb des
Checkouts verschwinden beim Verwerfen, Ablauf beziehungsweise regulären Stop.

## App-Updates beim Start

Nur die installierte, nicht erhöhte Windows-App bietet eine eigene ausdrückliche
Zustimmung. Ohne Aktivieren erfolgt kein Update-Netzabruf. Ablehnen beziehungsweise
Ausschalten bleibt gespeichert. Portable Ausgabe, Entwickler und Worker installieren
keine Updates. Erstinstallation und der erste updaterfähige MSI bleiben manuell;
ein noch nicht veröffentlichter PE-Kanal wird ehrlich als nicht verfügbar gemeldet.

Bei Zustimmung prüft die App einmal vor der ersten Editoröffnung. Das native
Fenster bleibt bedienbar; „Ohne Update fortfahren“ verwirft den aktuellen Versuch
und erhält die Zustimmung. Offline-, Signatur- und Downloadfehler geben die
vorhandene App frei. Eine signiert bestätigte Gleichversion meldet „Keine neuere
Appversion veröffentlicht.“; Downgrades und abweichende Gleichversionen werden
abgewiesen. „Editor starten“ bleibt die ausdrückliche Handlung für Server/Browser.

Nach sicherer Helferübernahme sind Skip und Opt-out gesperrt. Laufende Arbeit
wird vollständig abgewartet. Weitere PE-Instanzen, auch mit anderem Checkout
oder --state, verhindern Installation. Nach erfolgreichem MSI und bestätigtem
Wiederanlauf erscheint wieder das Auswahlfenster mit unverändertem Zustand;
der Editorserver startet erst per Button. Fehler oder unbestätigter Wiederanlauf
verlangen die angezeigte manuelle Prüfung. Es gibt keinen automatischen Retry,
Hardkill, erzwungenen Neustart oder allgemeines Rollbackversprechen. Eigene noch
belegte Updateablage bleibt erhalten und wird als solche gemeldet.

## Bearbeiten

Links stehen Suche, Kategorie und Sortierung dauerhaft über einer eigenen
scrollbaren Liste. Name A–Z/Z–A und Kategorie/Name sind rein visuell. Pfeil-,
Bild-, Pos1-/Ende-Tasten verschieben den Fokus, Enter/Leertaste öffnen die Auswahl.
Auch bei 1.000 Einträgen werden nur sichtbare Zeilen und ein kleiner Puffer
angelegt. Die genaue ID im Suchfeld hat Vorrang vor Namenstreffern. Filter gelten
weiterhin. Im Atelier steht die ID unter dem Motivnamen. Fällt das geöffnete
Rätsel nach dem Speichern aus dem Filter, bleibt sein Detail gekennzeichnet.
Enter öffnet die nun fokussierte Zeile. Ohne Treffer geht der Fokus zur Suche.

Öffnen liest nur die ausgewählte Definition und ihre aktuellen kleinen
Referenzen; sichtbare Bilder werden erst bei Bedarf geladen. Rechts
Name/Kategorie bearbeiten und Bilder über Dateiauswahl oder Drop bereitstellen.
PNG/SVG-Reveal: höchstens 32 MiB, 8192 Pixel je Achse, 8 Mio. Pixel und
mindestens zwei Pixel je Rasterzelle. Hintergrund: 2304×768 PNG (neues Profil) oder 2304×576 PNG (Legacy) mit sichtbaren
und transparenten Pixeln. Importbytes werden nicht umgerechnet.

Standard folgt der gewählten Kategorie, eigenes Bild und kein Hintergrund sind
eigene Präferenzen. Die zusammengesetzte Vorschau zeigt das Abschlussbild
proportional mit Alpha auf dem echten Spielpapier und der gewählten Zeichnung.
Geprüfte Importe erscheinen vor dem Speichern. Bei Ablehnung bleibt ein
vorheriger gültiger Import erhalten. Prüfe die Hilfe am Feld und öffne bei
Bedarf **Technische Diagnose**. Herkunfts-, Rechte-, Akteur- oder
Erklärungsfelder sind nicht erforderlich.

Die grafische Rastervorschau zeigt die tatsächliche Palette, Leerzellen und
Gitter; Zoom/Einpassen und gültiger Rastertext wirken unmittelbar lokal.
Fehler nennen Zeile/Spalte und leeren die Grafik statt falsche Daten zu zeigen.
Hell/Dunkel oben im Fenster gilt für die gesamte Oberfläche und bleibt nach
Neustart und Portwechsel erhalten. Motivfarben und Spielpapier bleiben original.

Öffne **Rastertext bearbeiten · Palette**. Ändere ein Farbfeld mit dem
Farbwähler oder gib einen Hexwert wie #173354 ein. **Farbe hinzufügen** hängt
eine ID an. Trage sie im Rastertext an den gewünschten Stellen ein. Vor
**Entfernen** einer belegten Farbe wählst du eine Ersatz-ID oder ausdrücklich
**0 · leeren**. Höhere IDs rücken auf. Prüfe danach die Zellzahlen.
**Palette und Raster zurücksetzen** stellt beides gemeinsam wieder her.

Verwende alle ein bis acht Farben. 0 bleibt leer. Zeilen und Spalten zählen
ab 1. Speichere Größenänderungen, Bilder und Metadaten separat. Vergleiche
vor der Übernahme beide Papieransichten, Motiv, kleine Zahlen und Warnpaare.
Bei gesperrten Paaren vergrößere den Abstand. Reine Farbwertänderungen erhalten
den Fortschritt. Bei Konflikten bleibt der Entwurf stehen. Sichere Text und
Hexwerte vor dem Neuladen und vergleiche sie mit dem neuen Stand.

Nach einer Palettenänderung erstellst du den Rasterprompt erst nach der
Prüfung. Jede weitere Bearbeitung erfordert eine neue Prüfung. Vorschläge
aus dem Abschlussbild stehen nach Zurücksetzen oder Speichern wieder bereit.
Kontrolliere vor der Veröffentlichung die Zielfarben in der Pflegeliste.

„Prüfen / Vorschau“ führt den gezielten aktuellen Editorplan aus; bei neuer Logik
einschließlich Deduktion und aktuellem Rating. Paarlinien ist eine ausdrückliche
Profilwahl. Unvollständige Logiknachweise sind gesperrt. Die Vorschau nennt die
wirklich betroffenen Dateien und warnt bei neuer Revision vor dem nächsten
Spielstandneustart genau dieser ID. Kein Zugriff auf echte Spielerprofile.

„Rastervorschläge aus dem Abschlussbild“ rastert ohne KI das aktuelle oder ein
neu importiertes PNG-Abschlussbild mit der bisherigen Palette in Größen rund um
das aktuelle Raster, auch von Einzelzellen bereinigt. Angeboten werden nur
eindeutig lösbare neue Raster; ein Klick setzt den Rastertext, „Bisheriges Raster“
nimmt ihn zurück. Gespeichert wird erst über Prüfen und Übernehmen.

„KI-Auftrag für ChatGPT oder Codex“ erstellt für Abschlussbild, Hintergrund
oder Raster einen schlanken Prompt mit main-Stand, Dateilinks, Wunsch und Bildnorm
und kopiert ihn. Das Ergebnis kommt über die normalen Importe zurück (Bild ablegen,
Rastercodeblock einfügen); es gibt keinen neuen Produktionsdurchlauf.
Im KI-Auftragsbereich „Lokaler Arbeitsordner für Codex“ bei Bedarf ändern und
speichern. Bildaufträge verwenden den gespeicherten Ordner; Ablage und Dateinamen
bestimmt allein [§18.1](../../docs/tools/PUZZLE_EDITOR.md#181-pe-image-files).

Die Tabelle zeigt auch ein neues Bild unter demselben Pfad. Ein abgewählter
Import zählt nicht als Bildwechsel. Erst **Lokal übernehmen** schreibt. Danach
liest der PE die Auswahl mit Bildern und Raster neu und entfernt die
Importhinweise. Ein unveränderter Plan erhält Dateien und Pflegeliste.
Fehlt die Bestätigung, mit **Stand erneut lesen** das Ergebnis prüfen. Stale Quellen, geänderte
Imports, fremde Locks/Journale und abgelaufene Pläne stoppen vor Mutation.
Plan höchstens zehn Minuten, Imports 15 Minuten gültig; erneuter Upload/Plan
entwertet ältere Vorschau.

Kategorienverwaltung ist ein eigener Speichervorgang: Anlegen, Umbenennen,
Löschen leerer oder vollständige Neuzuordnung belegter Kategorien. Die visuelle
Listensortierung ist davon unabhängig; neue Kategorien hängen im Spiel an. Kategorieaktionen
mit ID-Änderungen nicht als gemeinsame atomare Transaktion darstellen.

### Verwerfen und Bereichswechsel

- **Noch nicht geprüft** – Zu **Motivinformationen** oder **Lokalisierung** wechseln und im selben Tab zurückkehren. Die Eingaben bleiben am bisherigen Rätsel als ungespeichert markiert. Vor dem Schließen oder Aktualisieren des Browsertabs offene Arbeit sichern.
- **Plan geprüft** – Beim Wechsel in einen der beiden Bereiche kannst du abbrechen und mit dem Plan weiterarbeiten, solange er gültig ist. Bestätigst du das Verwerfen, entfernt der Editor den Plan samt Eingaben und zugehörigen Importen. Gespeicherte Änderungen in der Pflegeliste sowie Motiv- und Übersetzungsentwürfe bleiben erhalten.
- **Verwerfen**, **Vorschau verwerfen**, **Neu laden**, Kategorienverwaltung und Wechsel zu einer anderen Zeile fragen auch bei offenen Änderungen nach. Nach dem Verwerfen zeigt der Editor den frisch gelesenen lokalen Stand des bisherigen Rätsels oder der bewusst gewählten Zeile. Fehlt das Rätsel, bleibt die Auswahl leer.
- **Stand wird geprüft** – Warte, bis die Pflege wieder freigegeben ist. Fehlt die Bestätigung des Dienstes, wähle **Verwerfen erneut versuchen**. Mit **Stand erneut lesen** wiederholst du nur das Laden. Nach einem Fehler bleibst du in der Rätselpflege. Öffne den gewünschten Bereich anschließend erneut.

## Versionen und Recovery

Der Editor nutzt den [RI-ONE-Bestand](../../docs/production/PUZZLE_INTEGRATION_SINGLE_PATH.md)
mit einem führenden Record je Rätsel unter `content/puzzles/<id>.json`, dem
gemeinsamen Kategorienkatalog und der erzeugten Runtime v9. Ungültige Quellen
führen zu einem gezielten Fehler.

Start und Liste prüfen Kategorien, Runtime v9 und Recordnamen. Detailansicht
und Pflege lesen zusätzlich die betroffenen Records und Definitionen. Bildwechsel
benötigen keinen Solver. Unveränderte Rasterlogik
erzeugt weder neue Analyse noch Revision. Explizite Produktionsdiagnosen bleiben
separate Werkzeuge und werden vom Editor nicht automatisch gestartet.

Ein offenes Journal sperrt neue Arbeit. „Gebundenen Altstand wiederherstellen“
stellt nur nachweislich eigene Zustände der betroffenen Dateien wieder her,
wiederholbar und mit Runtime zuletzt. Bei fremden Bytes bleiben Journal und
Daten erhalten. Recovery verarbeitet das aktuelle Editorjournal. Abweichende
oder unklare Journale bleiben zur Klärung erhalten.
Request-/Tababbruch beendet keinen Writer. Bei verlorener Browserquittung erst
neu laden und den tatsächlichen Zustand prüfen, dann gegebenenfalls neu planen.
Keine freie Restorepfad- oder Löschfunktion.

## Paketbau und Prüfgrenzen

Sauberen veröffentlichten Programmcommit in einem eigenen Checkout verwenden,
offizielles CPython 3.13.14 Windows x64 und eine frische virtuelle Umgebung:

```powershell
python -m venv E:\Test\pe-build-env
E:\Test\pe-build-env\Scripts\python -m pip install pip==26.1.2
E:\Test\pe-build-env\Scripts\python -m pip install --only-binary=:all: -r tools/puzzle_editor/requirements-windows.txt
E:\Test\pe-build-env\Scripts\python -m tools.puzzle_editor.build_installer --output E:\Test\pe-build --version 0.2.1
E:\Test\pe-build-env\Scripts\python -m tools.puzzle_editor.verify_installer --build E:\Test\pe-build --output E:\Test\pe-inspection --expected-commit <volle-SHA> --version 0.2.1 --compare-build
```

Der gemeinsame PW-/PE-Bauer prüft exakte Pins, Runtime-/Wheellizenzen,
reale Analysis-/PYZ-Inputs, aktuelle Editorreader und bytegleiche Methodenquellen.
`tests` und `za1_fixtures` fehlen im Produkt. Der portable Builder bleibt unter
`tools.puzzle_editor.build_windows` verfügbar. Das vollständige Inventar wird vor
Bereitschaft geprüft. MSI, EXE, UI, Komponenten und Delivery verwenden dieselbe
injizierte Version ohne Quelländerung. 0.2.0 ist nur Portable-Startanker; erster
MSI-Kandidat 0.2.1. Feste PE-Upgradeidentität, neuer ProductCode je Version;
Gleichversion und Downgrade sind gesperrt. EXE/MSI haben kein Authenticode.

Der eigene Workflow `Puzzle editor release` folgt erfolgreicher Main-Push-CI.
Tatsächliche Paketinputs bestimmen den Fingerprint; identische Bytes ergeben
keinen neuen Installer. Nur der gegatete Publisher signiert PE-Metadaten und
veröffentlicht nach Rückdownloadprüfung unter `pe-vX.Y.Z`. Diagnose-Dispatch
veröffentlicht nie. Ohne gesonderten Betriebsauftrag und PE-Environment/Flags/
Signierbereitstellung bleibt Publikation gesperrt. B ergänzt den standardmäßig ausgeschalteten Selbstupdateclient. Keine private Laufzeit aus dem Datencheckout.

Maßgeblich sind [PE §14](../../docs/tools/PUZZLE_EDITOR.md#14-pe-app-a--feste-windows-produkt--und-releasebindung)
sowie [PE §15](../../docs/tools/PUZZLE_EDITOR.md#15-pe-app-b--startgate-und-sicherer-wiederanlauf)
und [#691 / PE-APP-B](https://github.com/venomenon328/picross/issues/691#umsetzungsvorbereitung-pe-app-b--startgate-selbstupdate-und-sicherer-wiederanlauf).
Projektkern plus tools, `evidence.mode=none`; separate einmalige Windows-MSI-/
Frozen-/Releaseproben T02/T03. Tatsächliche Originale und Ergebnisse stehen im
Draft-PR. MSI-Inspektion ist keine Installation. Unabhängiges A01 vor Merge,
reale Windows-11-Installation/Upgrade/Uninstall und Browserbedienung R01/U01 vor
Release bleiben getrennt. Keine automatische Chromiumprüfung.

## HG31: explizite Profilwahl

Neue Einzelkompositionen sind exakt 3:1. HP-W2: `describe --profile-id
picross-background-png2304x768-v1` (in einer Zeile aufrufen), dann dessen
vollständiges Profil/Hash in Request v2 und Entscheidung binden. Ausgabe
2304×768 RGBA8; verify prüft dieselbe Bindung. Altes Profil bleibt unverändert.
Fertigimport erkennt 2304×768 bzw. 2304×576 aus validierten PNG-Bytes und
übernimmt unverändert. V1-Capability erlaubt ausschließlich das alte Profil.
[Geschlossener Vertrag](../../docs/production/PUZZLE_BACKGROUNDS.md#hg31-two-closed-image-profiles).
Keine Kandidatenintegration vor geprüftem Mainmerge oder neue WIP-Migration.
