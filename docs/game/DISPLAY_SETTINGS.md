# ANZ · Feste Fenstergrößen und native Anzeigemodi

## Geltung und Vorrang

Dieser Vertrag besitzt Modus-/Presetwahl, Start/Fallback, Vorschau/Rücknahme und
die eigenständige Anzeigepräferenz im nativen Windows-Spieler. Die Regeln im
aktuellen Git-Stand sind vom technischen Liefer-/Abnahmestand im Issue/PR zu
unterscheiden. P1 besitzt Rasterzoom und Rätselsaves; HZ Schrift/Controls;
BOOK_INTEGRATION die Buchnavigation. Keine freie native Größenänderung oder
Maximierung neben den folgenden Presets.

[WEB_HOSTING](../operations/WEB_HOSTING.md) behält responsive Browserfenster; native Optionen
erscheinen dort nicht. Headless-/synthetische Tests schalten keine echten Monitore
um. Tatsächliche Windows-/Treiberwirkung muss am gebundenen Produktstand geprüft
werden; keine plattformübergreifende Exklusivgarantie.

## ANZ-D01 · Modus und Auflösung

| Einstellungswert | Tatsächliches Verhalten |
| --- | --- |
| **Fenster** | Verschiebbares, dekoriertes Fenster; seine *Clientfläche* hat genau eine wählbare feste Presetgröße. Kein Rahmenziehen zur Größenänderung und kein freies Maximieren. Programmatische Modus-/Preset-/Fallbackwechsel bleiben möglich. |
| **Rahmenloses Fenster** | Godots `WINDOW_MODE_FULLSCREEN`: bildschirmfüllend ohne Dekorationen, Desktopauflösung des aktuellen Monitors. |
| **Exklusives Vollbild** | Godots `WINDOW_MODE_EXCLUSIVE_FULLSCREEN`: ebenfalls aktuelle Desktopauflösung; kein automatischer Wechsel des Monitor-Videomodus. Ist der Modus tatsächlich nicht erreichbar, sicherer Fallback mit verständlicher Anzeige statt falscher Exklusivbehauptung. |

Beide Vollbildvarianten sind **echte Godot-Vollbildmodi**, nicht ein dekorationsloses normales Fenster mit hart gesetzter Desktopgröße. Für diese Modi zeigt die Auflösungszeile die aktuell erkannte Desktop-/Monitorauflösung nur lesbar und deaktiviert die Fenstergrößen-Presetauswahl. Bei Rückkehr zum Fenstermodus wird dessen zuletzt gewählte Presetgröße wiederverwendet. Der aktuelle Modus und dessen Wirksamkeit sind nach Anwendung zu prüfen. Treiberbedingte Schwarzbilder oder längeres Alt-Tab beim exklusiven Modus werden nicht als vermeidbar zugesagt.

Fensterpresets (logische **Clientpixel**, keine geänderten Betriebssystem-Videomodi):

| 16:9 bzw. verbreitetes HD+ | Optionale 16:10-Ergänzung |
| --- | --- |
| 1280 × 720 | 1920 × 1200 |
| 1366 × 768 | 2560 × 1600 |
| 1600 × 900 | |
| 1920 × 1080 | |
| 2560 × 1440 | |
| 3840 × 2160 | |

Alle Presets sind eine unterstützte Auswahl, aber **nur passend verfügbare** werden aktiv angeboten. Das vollständige dekorierte Fenster einschließlich tatsächlicher Rahmen und Titelleiste muss in den nutzbaren Arbeitsbereich des aktuellen Monitors passen. Windows-DPI, tatsächliche Client-/Rahmengeometrie, Taskleiste und Monitorposition berücksichtigen; eine bloße Rechnung mit nominellen Bildschirmmaßen genügt nicht. Nicht passende Optionen deaktivieren oder ausfiltern, mit verständlicher Information. Deshalb ist ein Fenster mit 3840×2160 Clientpixeln auf einem gewöhnlichen 3840×2160-Desktop nicht auswählbar; 4K bleibt im Vollbild bei 4K-Desktopauflösung möglich.

Der Fenstermodus verwendet die Resize-Sperre des nativen Fensterservers; durch OS-Maximieren oder externe Resizeereignisse darf kein frei veränderter Dauerzustand entstehen. Systeminterne Größenänderungen wie DPI-/Monitormigration bleiben Anlass für kontrollierte Neuberechnung, nicht für das Ignorieren der Anzeige. Fensterpositionen so anpassen, dass sie vollständig sichtbar bleiben.

## ANZ-D02 · Start und dynamischer Fallback

- **Ohne gespeicherte Display-Präferenz:** Fenstermodus mit 1920×1080, sofern vollständig passend; sonst größter vollständig passender Preset bis höchstens 1920×1080. Ist kein 1280×720-Fenster samt Dekorationen möglich, aber der Desktop selbst mindestens 1280×720 groß, **rahmenloses Vollbild** als sicherer Fallback.
- **Mit bestätigter Präferenz:** gespeicherten Modus und zuletzt gewählten Fensterpreset validieren und anwenden, soweit tatsächlich möglich. Bei defekter Datei sichere Defaults; bei veränderten Monitoren/Arbeitsbereichen sicherer sichtbarer Fallback und Hinweis. Bloße temporäre Fallbackanwendung überschreibt die gespeicherte Auswahl nicht.
- **Monitorkontext:** Aktuellen Monitor des Spiel-Fensters zugrunde legen; nach Monitor-, DPI- oder Arbeitsbereichswechsel nicht passende Fensterposition/-größe sicher zurückführen. Kein wählbares Monitorwechselmenü in ANZ-A.
- **Unter tatsächlichen 1280×720 Clientpixeln** bleibt die vorhandene Mindestflächenwarnung. 720p ist ein begrenzter Betrieb/Fallback, kein neues Komfortversprechen für alle Rätselgrößen. 1080p ist weiterhin der primäre Qualitätsmaßstab; 1440p, 4K und 16:10 nutzen die responsive Buch-/Katalog-/Rasterdarstellung bei unveränderten separaten Zoomfaktoren.
- **Keine Änderung der Desktopauflösung** und keine davon unabhängige konfigurierbare Renderauflösung. Die beiden Vollbildmodi erhalten die aktuelle Desktopauflösung, auch wenn der gespeicherte Fensterpreset davon abweicht.

## ANZ-D03 · Einstellungsseite, Vorschau, Persistenz

Auf der **vorhandenen linken Buch-Einstellungsseite** erscheint ein Abschnitt „Anzeige“ mit handgezeichneten, zum bestehenden [HZ-Stil](HAND_DRAWN_UI.md) passenden Controls:

1. **Anzeigemodus**: Fenster / Rahmenloses Fenster / Exklusives Vollbild.
2. **Fenstergröße**: gültige Presets, nur im Fenstermodus wählbar; andernfalls erkennbar deaktiviert und tatsächliche Vollbildauflösung lesbar.
3. **Sprache**, **UI-Skalierung** and **Buchbewegung** are available on both Windows and web.
   Web omits the first two rows.

The [language selector](../../game/ui/language_choice.gd) follows HZ-D04 and
uses the shared settings columns. It is available to guests even with an empty
or invalid catalog. Only [released IDs](PROTOTYPE_P1.md#player-language-preference)
appear as Deutsch, English (UK), English (US) and Español with the corresponding flags. Registered additions use their endonym (Français with a flag for fr-FR, Svenska with a flag for sv-SE, Filipino with a flag for fil-PH, Dansk with a flag for da-DK, Українська with a flag for uk-UA, Português (Portugal) with a flag for pt-PT) or the locale ID until a label is registered. Selecting the current default explicitly saves it.
Opening, cancelling, rebuilding or synchronizing the control never saves.
The [flags](Z2_SELECTION.md#aktive-quellen) are decorative. The selector and
popup retain readable endonyms without them.

Before first configuration and on every change, use the [bundled selector text](../tools/I18N_MODEL.md#bundled-text)
for the label, accessible name, pending and failure messages and retry action.
Fall back to German per message. Substitute the unchanged endonym once in the accessible name.
Its own feedback clears on confirmation and retry targets the latest choice.
[Browser confirmation](../operations/WEB_HOSTING.md#language-persistence) can
arrive later. The 15-second display preview applies only to native window changes.

Die Auswahl bleibt über Buchseiten, Hilfe-/Katalog-/Arbeitsrückkehr konsistent. Keine zusätzliche Einstellungsseite oder generelle Schrift-/Buttonneugestaltung. Dialog, Bestätigung und Fehlinformation müssen innerhalb des aktuellen Viewports erreichbar sein.

**Anzeige**, **Rätselansicht** und **Spielerkonto** besitzen stabile handgezeichnete Rahmen
mit verbundenen Titellaschen. Der Block steht mittig in der sicheren linken
Papierfläche, höchstens 640 × UI breit; Inhalte bleiben linksbündig.
Bildhaupttitel und Titelvorrang folgen [VIEW_TITLE_ART](VIEW_TITLE_ART.md),
Gruppentitelfont und Schriftrollen [HAND_DRAWN_UI](HAND_DRAWN_UI.md).
Label und HZ-Dropdown stehen in einer gemeinsamen Zeile. Nur Fenstergröße und
Rätselansicht besitzen rechts ein eigenes fokussierbares handgezeichnetes Fragezeichen.
Anzeigemodus, Sprache, UI-Skalierung und Buchbewegung nutzen stattdessen die volle frei werdende Breite
einschließlich Zwischenabstand, ohne Hilfe-/Fokusplatzhalter. Alle Zeilen behalten
dieselben Label-/Dropdownanfänge und die sichere rechte Innenkante.
UI-Skalierung hat genau 100 % und 125 %, sitzungsgebunden.
Die vollständige Ansichtserklärung und die Erklärung der Vollbild-Desktopauflösung
stehen nur in den gestylten Fragezeichen-Tooltips, erreichbar per Hover und Fokus.
Das separate Fragezeichen bleibt auch neben deaktivierter Größenwahl aktiv.
Vertikales Scrollen erhält bei 1080p/720p × UI100/125 sämtliche Optionen.
Der [Kontobereich](SAVE_SYNC.md) verwendet beschriftete Eingaben und dieselben
skalierten Trefferflächen wie die übrigen Einstellungen. Nur bei geöffnetem
Kontoformular erscheint die gleich gestaltete Hilfe am Passwortfeld mit
dem Tooltip „Mindestens 8 Zeichen“. Alle drei Hilfen verwenden eine
rahmenlose Zeichnung, die bei Hover, Fokus und Druck an derselben Stelle
unverändert erscheint.
Kopfgruppe, Rückweg, Besuchsursprung, Übergang, Fokus und Scrollkontext folgen
[BOOK_INTEGRATION](BOOK_INTEGRATION.md).

Beenden-Gruppe und manueller Hinweisreset entfallen vollständig, einschließlich
des anderweitig produktiv ungenutzten `Board.reset_clue_pan()`. Kein Ersatzbefehl
oder automatischer Reset beim Einstellungsbesuch. Individuelles Hinweisziehen,
rasterseitige Slots, Default/Zoom-/Layoutnormalisierung und sichere Lesepositionen
bleiben. Katalog-Ausgang, OS-Schließen und Save-/Flush-/Recovery-/Web-Lifecycle
bleiben erhalten.

Keine zusätzliche Clientflächenzeile oder positive Speicherdauerzeile. Im Vollbild zeigt das deaktivierte Größenfeld die aktuelle
Desktopauflösung; der gemerkte Fensterpreset bleibt unverändert. Countdown,
Rücknahme-, Fehler- und Fallbackhinweise samt expliziter Übernahme bleiben sichtbar.
Ein Wechsel wird sofort **probeweise** wirksam und verlangt innerhalb von **15 Sekunden** eine explizite Bestätigung. In der Vorschau keine verketteten zweiten Moduswechsel. Abbrechen oder Timeout stellt den **letzten bestätigten funktionierenden** Zustand wieder her; auch bei fehlgeschlagener Anwendung muss ein sichtbar benutzbarer Zustand erreichbar bleiben. Ein bloßer Fokuswechsel/Alt-Tab darf nicht automatisch als Annahme gelten. Ein Prozessabbruch vor Bestätigung lässt die alte persistierte Auswahl bestehen. Erst ausdrücklich bestätigte und wirklich angewandte Änderungen werden geschrieben.

Unter **Rätselansicht** bietet „Schrift für Hinweiszahlen“ auf Windows und Web
Delight Coffee (Standard), Balsamiq Sans Regular und Patrick Hand Regular.
Unmittelbar darunter steht „Kontur der Hinweiszahlen“ mit Klassische Kontur (Standard),
Rundum (fein) und Rundum (kräftig). Beide HZ-Auswahlen teilen die vorhandenen
Spalten und Trefferflächen und gelten sofort. Die gemeinsame Vorschau darunter
zeichnet dieselben hellen und dunklen ein- und zweistelligen Beispiele in zwei
Größen mit dem [Hinweisrenderer](CLUE_TYPOGRAPHY.md), auch ohne aktives Rätsel.
Kontrastschutz bleibt in jeder Kombination automatisch.

Die zwei unabhängigen Wahlen sind lokale Spielerpräferenzen. Der bestehende Pfad
`user://p1/clue-font-preference.txt` verwendet ab HZ-Kontur-B das Textformat
`picross-clue-font-v2` mit Font- und Kontur-ID auf getrennten Zeilen. Eine
gültige Nur-Font-Datei der Version 1 liefert die gespeicherte Schrift mit
„Klassische Kontur“. Ein fehlender oder unbekannter Konturwert ergibt ebenfalls „Klassische Kontur“,
ein fehlender oder ungültiger Schriftwert Delight Coffee. Beide Wahlen gelten
nach Neustart bzw. Reload im selben Browserprofil und Origin. Rätselsaves,
Konto-/Serversync und die native Fensterpräferenz haben eigene Wege.
Die gemeinsame Datei wird validiert veröffentlicht. Ein Schreibfehler schützt den
vorherigen gültigen Stand und bietet eine Wiederholung. Der [Web-Flush](../operations/WEB_HOSTING.md)
bestätigt nur die gesicherte Generation des Paars.

Die native Windowsfassung erhält die eigenständige versionierte, streng validierte Präferenzdatei `user://p1/display-preference.json` (Modus sowie zuletzt gewählter Fensterpreset). Sie wird fehlerbewusst/atomar gespeichert; unbekannte Versionen, ungültige Presets, doppelte/überzählige Schlüssel und korrupte Daten dürfen weder einen unsichtbaren Start verursachen noch echte User-Saves beschädigen. Fehler beim Schreiben sind sichtbar, die vorherige gültige Datei wird nicht zerstört oder die Änderung nicht fälschlich als dauerhaft gesichert angezeigt. Sie ist **nicht Teil von Save-Schema 1**, `user://p1/saves/`, Browser-IDBFS oder des bestehenden Katalogpräferenzformats; UI-Skalierung und Zellanimationen werden dadurch nicht zusätzlich dauerhaft gespeichert.

## Interaktionen, explizite Nichtziele und Prüfung

Viewportwechsel erhalten Seiten-, Hinweis-, Zell- und Trefferlayout sowie den
zuletzt bestätigten Rätselstand. Navigation, Fehlermeldungen, Undo/Redo,
Rückkehrkontexte und Abschluss bleiben wirksam. Auflösungswechsel während einer
Buchseitenanimation ist kein eigener ANZ-Sonderfall; allgemeine Resize-
Stabilisierung folgt BOOK_INTEGRATION.

Nicht Bestandteil sind freie Maße, maximiertes Fenster als weitere Option,
andere Betriebssysteme, Monitorauswahl, Browsermanagement/-fullscreen,
exklusive Monitorauflösungswahl, eigene Renderauflösung oder ein allgemeiner
GPU-/DPI-Umbau. Rätselsave- und Animationsverträge erhalten ihre Zuständigkeit.

ANZ-A01–A06, T01/W01/R01/M01 und die N01–N03-Nacharbeiten stehen in
[Issue #527](https://github.com/venomenon328/picross/issues/527). Neue Prüfungen
folgen dem tatsächlichen Paketplan nach [CI_WORKFLOW_V2](../ci/CI_WORKFLOW_V2.md)
und [CI_C_NATIVE_GROUPS](../ci/CI_C_NATIVE_GROUPS.md). Komponentenprüfung, echter
Windows-Moduswechsel und persönliche Komfortprobe sind getrennte Nachweise.

## Implementierungsbindung ANZ-A

`display_policy.gd` filtert die festen Clientpresets anhand nativer Arbeitsbereichs-
und Dekorationsmaße. `display_backend.gd` sperrt Resize, setzt ausschließlich
Godot-Fenstermodi und kontrolliert tatsächliche Client-/Moduswerte. Der Controller
serialisiert Anwendung, 15-s-Vorschau und Rücknahme; Monitoränderungen und
externe Größenänderungen werden periodisch sicher abgeglichen. Die Anzeigecontrols
verwenden die vorhandene HZ-Familie, die Bestätigung liegt innerhalb des Viewports.
Web, Headless und synthetische SubViewports starten keinen physischen Controller.

Die getrennte Präferenz verwendet Format `picross-display-preference-v1` und genau
die drei Stringschlüssel `format`, `mode`, `preset`. Moduswerte sind `window`,
`borderless`, `exclusive`, Presets beispielsweise `1920x1080`. Strikte JSON-Form,
unbekannte Werte/Versionen, doppelte (auch escapte) und zusätzliche Schlüssel
werden vor Anwendung geprüft. Nach Flush und erneuter Validierung der `.tmp`-Datei
rotiert eine gültige Primary in `.bak`; anschließend wird der Kandidat auf den
abwesenden Primarypfad verschoben. So wird Godots destruktives Windows-Overwrite
vermieden. Ein Abbruch in der Veröffentlichungslücke lädt `.bak`; ein Fehler
versucht die Rücknahme, ohne die gültige vorherige Fassung zu vernichten. `.tmp`
ist nie Ladequelle. Dieser eigene transaktionale Weg ändert keine P1-Saves.

## Book transitions

Use the full-width HZ dropdown in Display after UI scale on Windows and web.
Localize its name, choices, tooltip, accessible description and save feedback
with SettingsText. Normal is the default. Short changes only the
[specified routes](BOOK_INTEGRATION.md#seiten-und-bewegungen). The choice
takes effect immediately for future requests, independently of window preview,
puzzle, guest and account.

[BookMotion](../../game/model/book_motion.gd) reads `user://p1/book-motion.txt`
after storage attachment. Accept exactly two ASCII lines with final LF,
`picross-book-motion-v1` then `normal` or `short`. Ignore malformed or unknown
records without rewriting. Flush, close and verify the sibling `.tmp`, rotate
the primary to `.bak` and restore it on replacement failure. Only a missing
primary permits backup recovery. A local error leaves the choice active and
offers retry. Native exit retries failed writes and stays open on failure.

On web the same browser profile and origin retain the last confirmed choice.
Use the [shared IDBFS queue](../operations/WEB_HOSTING.md#browserspeicher-und-abnahmen)
with a separate generation per choice, even on local failure. Only the matching
successful flush clears pending status. Relabel and retry the latest choice
without changing other settings. Include it in the browser header, unload
warning and bounded exit check.

## Live settings text

[SettingsText](../../game/ui/settings_text.gd) resolves display and puzzle options
from the [settings projection](../tools/I18N_MODEL.md#bundled-text). A language
change refreshes captions, selected item labels, help, accessible names and
visible feedback in place. Keep font names, numeric presets and percentages.
Resolve controller and preference errors by key. Successful confirmation clears
the message. Render the remaining seconds with `one` at 1 and `other` otherwise.
Relabeling leaves the active mode, modal lock, deadline and stored values intact.
Browser clue feedback follows pending, local failure and flush failure separately.
The browser has no Windows controls.

## Herkunft und Nachweise

Fachentscheidungen und tatsächliche Review-/Abnahmeergebnisse: [#527](https://github.com/venomenon328/picross/issues/527) und die dort gebundenen Produkt-PRs.
Der [historische Dokumentstand](https://github.com/venomenon328/picross/blob/6fe91a08a4d073547df43c6aebbe8ead4c45ae0f/docs/DISPLAY_SETTINGS.md)
erhält frühere Lieferchronologie und ersetzte Regeln. Er ist keine zusätzliche
Normquelle oder dauerhafte Prüfpflicht. Aktuelle Prüfungen folgen dem
[Paketvertrag](../ci/CI_WORKFLOW_V2.md) und dem jeweils betroffenen Modul.
