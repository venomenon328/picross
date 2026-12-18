# Bestandseditor · Technisches Changelog

[Versionsübersicht](README.md) · [Für die Nutzung](PE.md)

Die 10 Versionen bis einschließlich 0.6.2 wurden rückblickend vergeben. Das Datum bezeichnet den jeweiligen Quellstand. Für diese Nummern wurden keine eigenen Releases gebaut.

## 0.7.0

Veröffentlicht · 2026-12-18 · Rätsel und Übersetzungen im Atelier pflegen

Das Atelier bündelt Serienpflege, Bildvergleich und die Wiederaufnahme bei Konflikten. Die Lokalisierungsansicht erhält die Auswahl über Filterwechsel hinweg und schützt neuere Einzelentwürfe bei der Stapelprüfung. Die direkte DE/EN-Pflege am Motiv und die Übernahme privater PW-Entwürfe trennen Prüfung und Veröffentlichung. Englische Texte gelangen über einen eigenen Sprach-PR in den Bestand. Build 0.2.66 bleibt als unveröffentlichter Entwurf reserviert. [PE 0.7.0 (Build 0.2.67)](https://github.com/venomenon328/picross-pe/releases/tag/pe-v0.2.67) wurde für Windows ausgeliefert.

Quellen · [8b35ebd7](https://github.com/venomenon328/picross/commit/8b35ebd7d605202a762322c402577a8e71b47443) · [9a69ae26](https://github.com/venomenon328/picross/commit/9a69ae26bb37dc802889f2aaffc00c728c73a889) · [50a31055](https://github.com/venomenon328/picross/commit/50a31055c2a6a3dd68f53098f0760975179e8141) · [b6804019](https://github.com/venomenon328/picross/commit/b68040199a2391889e55094f4fc9a56239251558) · [a7817e1f](https://github.com/venomenon328/picross/commit/a7817e1fa6e47a69979d43272d30633524f5da3f)

## 0.6.2

Rekonstruktion · 2026-12-17 · Motivtexte pflegen und Änderungen verwerfen

Die Motivredaktion bindet Text und Belege an das Rätsel. Nach dem Verwerfen eines geprüften Plans entwertet PE die Vorschau und sperrt die Planung bis zum erneuten Lesen des lokalen Bestands.

Quellen · [20117067](https://github.com/venomenon328/picross/commit/2011706708c0898a590ea37f0fe197cf6b4825f2) · [eebba36e](https://github.com/venomenon328/picross/commit/eebba36e75a4c9b1f9959f1373d1cd18bc8d507d) · [8fb1e830](https://github.com/venomenon328/picross/commit/8fb1e83048f8736db8caeb397df1e5250a69419e) · [314e2b94](https://github.com/venomenon328/picross/commit/314e2b94f67175174e076eac5a40975c620ef434)

## 0.6.1

Rekonstruktion · 2026-12-15 · Mehrere Übersetzungen zusammen prüfen

Das Offline-Modell bindet Übersetzungen an den deutschen Ausgangstext. Der Editor trennt lokale Vorschau, Gruppenaustausch und geprüfte Übernahme. Sprachwahl und Kategorien sind enthalten.

Quellen · [6244633a](https://github.com/venomenon328/picross/commit/6244633a8142831e516a656171b61225236c142b) · [4191ce83](https://github.com/venomenon328/picross/commit/4191ce83ce43e1926fa55b3bd7d307b016bf1e1b) · [900b3ebe](https://github.com/venomenon328/picross/commit/900b3ebecf1c82f1a795b8a4fcd009ece765513c) · [bff43453](https://github.com/venomenon328/picross/commit/bff43453db775553f3a07e65939e16ce1088d50c) · [b5b040ea](https://github.com/venomenon328/picross/commit/b5b040ea37e93788cdc85ca908c0cc2ead09242b)

## 0.6.0

Rekonstruktion · 2026-12-08 · Änderungen sammeln und veröffentlichen

Ein eigener lokaler Bestand protokolliert Änderungen und spielt sie beim Aktualisieren erneut ein. Konflikte an denselben Pfaden bleiben sichtbar. Die Rastervorschläge erfordern einen vollständigen Nachweis. Die Veröffentlichung läuft über einen eigenen PR.

Quellen · [faa29fdb](https://github.com/venomenon328/picross/commit/faa29fdb16354111fec2d8f5f32d0b3e0baa7a91) · [90bba188](https://github.com/venomenon328/picross/commit/90bba1881e6c3654f4dd34f161b477ab466b3936) · [d61f28e2](https://github.com/venomenon328/picross/commit/d61f28e220abb8e5778f220f9a33cb70b1bc7718) · [ef537ae9](https://github.com/venomenon328/picross/commit/ef537ae9dbcb21404923896fd491fd9e5ff463a7) · [5ef28984](https://github.com/venomenon328/picross/commit/5ef28984c14b0d59a0c67ec44444b16cdf58ba54)

## 0.5.1

Rekonstruktion · 2026-12-03 · Die Editorversion nachschlagen

Der Editor bindet signierte Veröffentlichungen an picross-pe. Die Oberfläche zeigt die installierte Buildversion des Editors unabhängig von der Werkstatt.

Quellen · [3582df4b](https://github.com/venomenon328/picross/commit/3582df4b37bede8dd0249e32403a768d366c4dc9) · [533eadd2](https://github.com/venomenon328/picross/commit/533eadd211d5f5d7509a05eeca07cd7d9bcb1bf5)

## 0.5.0

Rekonstruktion · 2026-11-16 · Den Editor installieren und aktualisieren

PE erhält ein eigenes MSI mit separater Produktidentität. Der gemeinsame Updateclient bestätigt den Neustart des nativen Editorfensters über eine private Verbindung.

Quellen · [37f5eeb1](https://github.com/venomenon328/picross/commit/37f5eeb105ff38f05d038c6ac9a6262e5cd06917) · [a210423e](https://github.com/venomenon328/picross/commit/a210423eedab26890925873bfe971ef32d2b9fda)

## 0.4.1

Rekonstruktion · 2026-11-14 · Änderungen in der Vorschau prüfen

Die Oberfläche zeigt nur den benötigten Ausschnitt der Auswahlliste. Gezielte Transaktionen prüfen Bildänderungen gegen den gewählten Eintrag und seine Quelle.

Quellen · [0c912d35](https://github.com/venomenon328/picross/commit/0c912d350292efb14eb8bc0e5cfe97b490fb7384) · [f186c94b](https://github.com/venomenon328/picross/commit/f186c94b36475fd886d069923f81c79d54edbca7)

## 0.4.0

Rekonstruktion · 2026-11-13 · Den Bestand im Browser bearbeiten

Ein portabler Windows-Starter öffnet den lokalen Webeditor. Der Dienst bündelt die bisherigen Pflegewege hinter einer gemeinsamen Oberfläche.

Quellen · [1facfe17](https://github.com/venomenon328/picross/commit/1facfe17689415504077fd788246a9be77dd7048)

## 0.3.2

Rekonstruktion · 2026-11-13 · Ein Raster berichtigen

Manuelle Rasterrevisionen prüfen den Vorgänger und die Kompatibilität der Spielstände. Der Neustartpfad verhindert die Übernahme unpassender alter Felder.

Quellen · [b15f3a65](https://github.com/venomenon328/picross/commit/b15f3a65498fdd4a1a2088e984a98a18a213a5a6)

## 0.3.1

Rekonstruktion · 2026-11-13 · Bilder austauschen

Bildänderungen laufen über die gemeinsame Bestandstransaktion. Eine erneute Planung prüft, ob die Quellvorschau noch zur Auswahl gehört.

Quellen · [15edb51e](https://github.com/venomenon328/picross/commit/15edb51e414e4508ab3eef2e3911fb7731000cfa)

## 0.3.0

Rekonstruktion · 2026-11-12 · Namen und Kategorien pflegen

Der erste Pflegeweg ändert Metadaten und Kategorien über den gemeinsamen Bestandsschreiber. Die Bedienoberfläche folgt in einem späteren Schritt.

Quellen · [7946a929](https://github.com/venomenon328/picross/commit/7946a92936b0fd62a011203b1efa3d30011511c6)
