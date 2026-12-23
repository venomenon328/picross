# Sidebar · Miniatur, Palette und Werkzeuge

## Geltung und Zuständigkeit

The German examples below are defaults. Resolve tools, active coordinates,
palette, help counts, disabled reasons, warnings and check results through
[PlayText](../../game/ui/play_text.gd). Refresh the current values even without
a new hover or count change. Preserve warning priority, note lifetime and hit areas.

The palette tooltip and accessibility name use the displayed RGB, not its ID,
for the approximate colour name. PlayText selects the nearest ordered Oklab
reference (millionth quantization and squared distance), using the existing
PE preview vocabulary as a display-only reference. The first sample wins ties.
The caption holds only this name and the digit key, as in “Rot (1)”, and starts
with a capital letter in every language. The name is resolved from the current
language with the usual per-message fallback; no name is written to a puzzle or save.

Dieser Vertrag führt die gemeinsame Sidebargeometrie und ihre drei Rasterrahmen.
Die Regeln im aktuellen Git-Stand sind vom Nachweis einer konkreten Lieferung zu
unterscheiden; Review und persönliche Abnahme stehen in Issue/PR.

| Detail | Maßgebliche Quelle |
| --- | --- |
| Werkzeugwirkung, Vollsicht und Save-Kompatibilität | [P1](PROTOTYPE_P1.md) |
| Miniaturinhalt und sichtbare Strichsprache | [Zeichensprache](UI_DRAWING_STYLE.md) |
| Kleine Controls, Schrift und Piktogramme | [Handgezeichnete UI](HAND_DRAWN_UI.md) |
| Navigation und Buchmaterial | [Buchdarstellung](BOOK_INTEGRATION.md) |
| Aktive Quellen und Provisionierung | [Ressourcenvertrag](Z2_SELECTION.md) |

## Bedienung und Layout

Im Spieler vier Reihen zu zwei Controls. Auf Füllen/Radieren, Undo/Redo und
Minus/Plus folgen Fehler prüfen und Feld aufdecken mit je einem sichtbaren Restzähler.
44/55px Mindesttreffer und 4×UI Abstand ergeben 92×188 beziehungsweise 115×235px.
Alle acht bleiben in den unterstützten Fenster-/UI-Konfigurationen ohne Scrollen erreichbar.
Die lokale UI-Radgrenze bleibt zur Trennung vom Rasterzoom bestehen.
Minus und Plus bleiben sichtbar. Aus der tatsächlichen Zellgröße folgt die nächste
Wunschstufe. Nur wenn sie nach Begrenzung auf den aktuellen Vollsicht-Fit die
Größe in der gewählten Richtung ändert und die Eingabe frei ist, sind Button und
Rasterrad wirksam. Abfrage und abgelehnter Schritt erhalten den gespeicherten
Wunsch. Layout- und Sperrwechsel aktualisieren beide Richtungen ohne Mausbewegung.
In der Fußzeile hat „Zu wenig Platz“ Vorrang vor der Lesbarkeitswarnung und diese
vor „Zoom durch Platz begrenzt“. Der Platzgrund bleibt am gesperrten Plus lesbar.

Einpassen und Arbeitsgröße haben keine reguläre Action, Menü-/Tastenbindung,
Tooltip oder Anleitung mehr. Die gleichnamige historische Board-API bleibt für
alte Studien erhalten, wird von der regulären Oberfläche aber nicht aufgerufen.
G/V stehen weiterhin ausschließlich in den Optionen; interne Fitgrenze bleibt.

Die Überschrift „Dein Stand“ entfällt. Miniatur, Koordinaten, Palette und Werkzeuge
teilen die tatsächliche Mitte der unveränderten oberen Dreiernavigation.
Das entspricht `material.x + material.width - (187.5 bei Breite <1700, sonst 150) - 56×UI`;
der Korrekturweg ist damit abhängig von Breiten-Breakpoint und UI-Skalierung.
Die Alpha-Hüllen sind zuvor beschnitten;
symmetrische sichere Innenräume zentrieren die sichtbare Zeichnung. Die Miniatur
ist bei kompakter Breite, knapper Höhe oder andernfalls verletzter linker
Papiergrenze 86×UI, sonst 132×UI. Wenn die neuen
Gruppen in den belegten Arbeitsblock reichen, nimmt ausschließlich ungenutztes
linkes Papier den geometrisch ermittelten Abstand auf. Boardgröße, Fit,
Zell-/Schriftmaße und Hinweisplätze bleiben unverändert; keine neue Panroute.
Gemessen werden tatsächliche Alpha-Hüllen, Rasterkontur, vollständige Hinweis-
Treffer-/Reiseflächen und native Textmaße statt leerer Controlfläche.
Die Navigation selbst folgt dem [Buchvertrag](BOOK_INTEGRATION.md).
Drei Bildtexturen bilden die Gruppenrahmen; zusätzliche Metallhalter,
Trennlinie und Mulden entfallen. Die Arbeitsminiatur zeichnet keinen doppelten
Rahmen; Albumminiaturen behalten ihren Rahmen. Buchdekoration ignoriert Mausinput.
Hover, Auswahl, Disabledzustand und tatsächliche Treffer bleiben Controls.

## Ergebnis der Fehlerprüfung

Die Koordinaten unter der Miniatur zeigen nur die einsbasierte Zeile und Spalte.
Die passive Notiz am unteren Papierrand hat einen eigenen Platz zwischen
Layoutwarnung und Testhinweis. Sie lässt die Maus durch und ändert weder
Raster-Fit noch Werkzeugflächen. Der Speicherfehler bleibt im Arbeitsblatt
unter dem Titel, auch beim Skalieren.

Nach [lokaler Bestätigung](CAMPAIGN.md#41-aktuellen-stand-auf-fehler-prüfen)
zeigt die Notiz auch einen fehlerfreien Stand ausdrücklich an. Eine neue
bestätigte Prüfung ersetzt die Momentaufnahme. Bis dahin erhalten Hover,
Werkzeug-, Farb- und Zoomwechsel, abgebrochene Vorschauen, wirkungslose
Eingaben und gescheiterte Wechsel das gültige Ergebnis. Eine übernommene
Zelländerung einschließlich Undo, Redo oder Aufdeckung entfernt Notiz und
Markierungen gemeinsam. Dasselbe gilt beim Verlassen des Blatts (auch zur
Information), bei Abschluss, neuem Versuch, Wiederherstellung und Wechsel
von Blatt, Sitzung oder Profil. Die Momentaufnahme wird nicht gespeichert.

## Ressourcen und Save-Kompatibilität

[Original, Bildauftrag und Aufbereitung](../design/sidebar_frames/README.md),
[aktives Rahmenmanifest](../../game/art/book/frames.json) und
`tools/sidebar_assets.py` binden die drei PNGs. Historische BP-Eingaben und
Herkunftsnachweise bleiben unverändert. Aktive Iconquellen und Exportbindungen
stehen im [Ressourcenvertrag](Z2_SELECTION.md); frühere Iconzahlen sind kein
zweites Inventar.

Die Normalisierung der gespeicherten Ansicht von `overview`, Handwerkzeug und Pan sowie
der Erhalt von Zoomwunsch, Spielstand und Recoverygrenzen stehen ausschließlich
in [P1 §6](PROTOTYPE_P1.md#6-speicherung-und-wiederaufnahme).

## Prüfzuordnung

SL-A01–A07 bezeichnen die ursprünglichen Kriterien aus
[#65](https://github.com/venomenon328/picross/issues/65): Save-Kompatibilität,
sechs bedienbare Controls, gemeinsame Achse, sichere Alpha-/Text-/Trefferhüllen,
Originalressourcen und vollständige Lieferung. Der aktuelle Paketplan wählt die
hierfür betroffenen Prüfungen gemäß [nativem Modulvertrag](../ci/CI_C_NATIVE_GROUPS.md).
Historische Vollmatrizen und frühere Bild-/ZIP-Grenzen sind keine erneuten Gates.

## Herkunft und Nachweise

Fachentscheidungen und tatsächliche Review-/Abnahmeergebnisse: [#65 / PR #66](https://github.com/venomenon328/picross/pull/66).
Der [historische Dokumentstand](https://github.com/venomenon328/picross/blob/6fe91a08a4d073547df43c6aebbe8ead4c45ae0f/docs/SL65_IMPLEMENTATION.md)
erhält frühere Lieferchronologie und ersetzte Regeln. Er ist keine zusätzliche
Normquelle oder dauerhafte Prüfpflicht. Aktuelle Prüfungen folgen dem
[Paketvertrag](../ci/CI_WORKFLOW_V2.md) und dem jeweils betroffenen Modul.
