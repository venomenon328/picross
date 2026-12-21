# Picross · Technisches Changelog

[Versionsübersicht](README.md) · [Für die Nutzung](PG.md)

Die 30 Versionen bis einschließlich 0.5.9 wurden rückblickend vergeben. Das Datum bezeichnet den jeweiligen Quellstand. Für diese Nummern wurden keine eigenen Releases gebaut.

## 0.6.0

Veröffentlicht · 2026-12-18 · Kürzere Wege durchs Buch

Die geräteweite Option „Kurz“ verkürzt Öffnen und Fortsetzen von 3,00 auf 1,20 s, die Rückkehr von 1,80 auf 0,75 s und das Blättern von 0,85 auf 0,40 s, jeweils ohne Seitenvorbereitung. Seit 0.5.9 kamen lokale Zeitarchive und das optionale Journal v6 mit Wiederherstellung, Versuchswechseln und bestätigten Hilfen hinzu. Nach erfolgreicher lokaler Bestätigung entfernt es verdrängte Zeitarchive und erhält die aktuelle Fassung und ihre Sicherung. Nach 30 weiteren aktiven Sekunden fordert das Journal beim nächsten sicheren Prüfzeitpunkt eine lokale Sicherung an. Verzögerungen und fehlende Bestätigungen können das Verlustfenster verlängern. Das Modell kann für bestätigte v5-Versuche ein separates Zeitarchiv zur Vorschau erzeugen, ohne ins Profil zu schreiben. Eine Zeitanzeige ist damit noch nicht freigeschaltet. **Rückblick seit Build 0.1.125** · Sprachwahl, lokalisierte Motivnamen und Sternfilter ergänzen den Katalog. Die Freischaltung der Motivtexte ist an den Spielstand gebunden. Der Export enthält für alle 156 Texte passende englische Fassungen, die Anzeige steht noch aus. Die Builds 0.1.126 und 0.1.127 bleiben dauerhaft als unveröffentlichte Entwürfe reserviert. [Picross 0.6.0 (Build 0.1.128)](https://github.com/venomenon328/picross/releases/tag/pg-v0.1.128) wurde für Windows ausgeliefert.

Quellen · [50b8e81b](https://github.com/venomenon328/picross/commit/50b8e81bfa9be3c5e8db9e938034caacbe27b516) · [ef4c1f19](https://github.com/venomenon328/picross/commit/ef4c1f1932638b19bc45b9fc59fbe3dc3528c56d) · [6ef013f3](https://github.com/venomenon328/picross/commit/6ef013f352ee6fbda1f31461e3d8afba56e35685) · [0d86a96d](https://github.com/venomenon328/picross/commit/0d86a96d336ec8ca994e119c63e3347356f9da39) · [fa0afc04](https://github.com/venomenon328/picross/commit/fa0afc0418e94d9ee2c0645dd7177cc7865e1a50) · [c42dd570](https://github.com/venomenon328/picross/commit/c42dd570353cbb176e4dc63e278d8cf7a8a1fcf1) · [3ad269d0](https://github.com/venomenon328/picross/commit/3ad269d0bf6f2ce7e244c2fed18da58dc6fab470) · [81b1226a](https://github.com/venomenon328/picross/commit/81b1226aebd7b9d1608c2c05ae3484aa2ac647d7) · [58998001](https://github.com/venomenon328/picross/commit/58998001dced335d8e87828bcb8392cbd8a64e5b) · [0e4e20b1](https://github.com/venomenon328/picross/commit/0e4e20b1ae6cec38497596afa1e653416647657c) · [ec91b8d9](https://github.com/venomenon328/picross/commit/ec91b8d993846063fd00b46e5ecefed14df41cd3)

## 0.5.9

Rekonstruktion · 2026-12-17 · Wo ist noch ein Stern drin?

Der freie Katalog wertet Beststerne profilbezogen aus und zählt Treffer vor der Seitenteilung. Bei null Treffern berechnet er wirksame einzelne Lockerungen. Die Hilfe erläutert die Wertung.

Quellen · [3bbc158e](https://github.com/venomenon328/picross/commit/3bbc158ef40f840559b0db13962827d5dafb5c96) · [5e54149b](https://github.com/venomenon328/picross/commit/5e54149b9e60530802790cdcc2850fb74231d37e) · [7693399d](https://github.com/venomenon328/picross/commit/7693399d050eda7993356a9db47b68ff444f8cc5)

## 0.5.8

Rekonstruktion · 2026-12-17 · Was steckt hinter dem Motiv?

Die Offline-Projektion bindet den Textzugriff an ein freigespieltes Motiv. Der Bestand umfasst 152 Sachtexte, eine Überlieferung und drei erfundene Miniaturen. Englische Fassungen sind ein eigener Arbeitsschritt.

Quellen · [00229dfb](https://github.com/venomenon328/picross/commit/00229dfba271f4c044b2162bc110c86ff75fa8d9) · [3e64799e](https://github.com/venomenon328/picross/commit/3e64799eaa84bfade772622b31b669d1b96ba2ba)

## 0.5.7

Rekonstruktion · 2026-12-16 · Deutsch und Englisch

Beide Spieler nutzen dieselbe Sprachfreigabe. Katalog, Hilfe, Konto, Partie und freigespielte Motivnamen werden lokalisiert. Fehlende Ressourcen fallen einzeln auf Deutsch zurück.

Quellen · [29e7e8f2](https://github.com/venomenon328/picross/commit/29e7e8f229e5cc0092a3ac80456216035ce6676d) · [96571e32](https://github.com/venomenon328/picross/commit/96571e3284678457bdc08f949efbacd842a31853) · [db69e771](https://github.com/venomenon328/picross/commit/db69e771b0a604902f78b046aa6e90cac5fb4f0c) · [4a74a6d6](https://github.com/venomenon328/picross/commit/4a74a6d62e6b84110cd3f03a7dbe55e03edc81da) · [6c35ebfd](https://github.com/venomenon328/picross/commit/6c35ebfd43653df435cf7358820b09f19cd1280e) · [7a372163](https://github.com/venomenon328/picross/commit/7a3721637b024e71461ed61d12e4a4f9ef9e1d5a) · [52b3c7ac](https://github.com/venomenon328/picross/commit/52b3c7ac7405577d0a6dc5674c9df815a348a119) · [0fc47123](https://github.com/venomenon328/picross/commit/0fc47123dadb8fc0898c3c9a47061487ca24250f)

## 0.5.6

Rekonstruktion · 2026-12-13 · Ein Feld als Starthilfe

Die Hilfe wählt ein belegtes Lösungsfeld. Die Sternanzeige verwendet handgezeichnete Zustände. Die Schwierigkeit des Bestands wechselt auf Orientierung v3.

Quellen · [005248d2](https://github.com/venomenon328/picross/commit/005248d208c878b5c5c50cfad35b8e051bd9f230) · [49862b86](https://github.com/venomenon328/picross/commit/49862b86e599ac11b72dc3eabe580e301f34550d) · [8eb6c7dd](https://github.com/venomenon328/picross/commit/8eb6c7dd24418dbf14a585583c82ad647a3ebf6a)

## 0.5.5

Rekonstruktion · 2026-12-05 · Messen und Farben aufnehmen

Die Arbeitsseite ergänzt ein temporäres Lineal, Tastaturkürzel und die Farbaufnahme aus der Zelle. Für Hinweiszahlen ist eine umlaufende Kontur wählbar.

Quellen · [4ac2d97f](https://github.com/venomenon328/picross/commit/4ac2d97f0dab2d595276cfe35ceae6756fa8b5b2) · [5be55bac](https://github.com/venomenon328/picross/commit/5be55bac7cc158ce762f34852726448e8a525e31) · [16327b66](https://github.com/venomenon328/picross/commit/16327b66d380a7450f4137718b56a6c81a7ab101)

## 0.5.4

Rekonstruktion · 2026-12-01 · Sterne verdienen

Die Spielsession verbindet gewertete Lösungshilfen mit dem Abschluss und speichert Bestleistungen. Diese Änderung umfasst noch keine spielbare Weltreise.

Quellen · [ed44775a](https://github.com/venomenon328/picross/commit/ed44775a25514c5c15e2cf7cbcdd078d9906541d)

## 0.5.3

Rekonstruktion · 2026-12-01 · Zahlen nach deinem Geschmack

Die lokale Präferenz steuert die Schrift für Hinweise. Die Darstellung wählt den Kontrastschutz abhängig von der jeweiligen Palettenfarbe.

Quellen · [4da66388](https://github.com/venomenon328/picross/commit/4da663886aa84b9ce7fece148424f4bc1f701354) · [2adfcbf1](https://github.com/venomenon328/picross/commit/2adfcbf1d24013f4c07c5b9eb4663232a5390256)

## 0.5.2

Rekonstruktion · 2026-11-24 · Mit einem Konto weiterspielen

Der Client synchronisiert Fortschritt über eine dauerhafte Warteschlange. Verlauf, Farbe und Ansicht bleiben lokal. Windows verwendet den Schreibprozess für mehrere Zellaktionen wieder.

Quellen · [2f817f69](https://github.com/venomenon328/picross/commit/2f817f696240d834033d7a36c40e08f1b0fd56af) · [a1853370](https://github.com/venomenon328/picross/commit/a18533701f71e217854a1c9d3bd8c09ecf094565) · [135da24f](https://github.com/venomenon328/picross/commit/135da24f364495a489aa055d33d817c99563c0aa) · [59f9f6c3](https://github.com/venomenon328/picross/commit/59f9f6c30b816ad51a861074a836fb6e55541da0) · [fb481baa](https://github.com/venomenon328/picross/commit/fb481baa2abc49e9600744d448694ba0bab41ace) · [7348b785](https://github.com/venomenon328/picross/commit/7348b785943aa488cb427cbe4494b819513dedf7)

## 0.5.1

Rekonstruktion · 2026-11-21 · Flüssiger im Katalog blättern

Die Katalognavigation übernimmt vorgemerkte Seitenwechsel und Zielkarten. Größenabhängige Vorschauen verwenden abgeleitete Abschlussbilder mit fester Quellbindung.

Quellen · [c7760b20](https://github.com/venomenon328/picross/commit/c7760b2041456e46398d9a8ba45cb5f17d208789) · [7e8b90e8](https://github.com/venomenon328/picross/commit/7e8b90e88f342bed6ccc4be1028a44dc7f3ad78a) · [5b689e77](https://github.com/venomenon328/picross/commit/5b689e775ea89ae80ee1a3d8323b1a2c1f728f9a)

## 0.5.0

Rekonstruktion · 2026-11-21 · Ein eigener Windows-Startbildschirm

PG erhält ein eigenes Windows-MSI und einen Launcher. Suche und Installation sind getrennt. Der Helfer bestätigt nach dem Upgrade den Neustart des Launchers.

Quellen · [31a4d7ae](https://github.com/venomenon328/picross/commit/31a4d7ae0f2482c20204125afa18d290d4514b11) · [01e983c2](https://github.com/venomenon328/picross/commit/01e983c2f8751463c900c8d93163d2984d50575c) · [f720fe4a](https://github.com/venomenon328/picross/commit/f720fe4a4083df06d69dd68a9060af942416fa95) · [16aca236](https://github.com/venomenon328/picross/commit/16aca236af4bc98458f31d63d9e6b6f825c2bac1)

## 0.4.4

Rekonstruktion · 2026-11-10 · Zeichnungen am Seitenrand

Der Player lädt rätselspezifische Hintergründe bedarfsgerecht und begrenzt den geladenen Bestand. Im Web erfolgt die Dekodierung ohne separaten Thread.

Quellen · [dd58e723](https://github.com/venomenon328/picross/commit/dd58e7238de60490c043b4997f96706cf8245158)

## 0.4.3

Rekonstruktion · 2026-11-08 · Vom Raster zum Bild

Die Abschlussansicht koppelt den Bildvergleich an das bestätigte Raster. Das Register liegt außerhalb des Artikel-Scrollbereichs. Katalogkarten teilen sich eine gemessene Umbruchlogik.

Quellen · [f53a1cdc](https://github.com/venomenon328/picross/commit/f53a1cdc921299923a8953f81c8ee1bcfcbce068) · [6444bcc6](https://github.com/venomenon328/picross/commit/6444bcc61f38ebc248a58b77dafd5a4f3d0f0c98) · [e923b8e5](https://github.com/venomenon328/picross/commit/e923b8e59f49c39b3740257570228da3383c9aab) · [ed3cca6e](https://github.com/venomenon328/picross/commit/ed3cca6e9b58681d53584594f1048ff41387c6ea)

## 0.4.2

Rekonstruktion · 2026-11-07 · Zurück zum letzten Rätsel

Ein separater Merker bindet Fortsetzen an ID und Revision. Sitzungsfilter wirken vor der Seitenteilung. Windows erhält eine abgesicherte Vollbildvorschau.

Quellen · [dc0b88f3](https://github.com/venomenon328/picross/commit/dc0b88f3d2a17e10543cc1989d12854c895c6cb6) · [e850e5c5](https://github.com/venomenon328/picross/commit/e850e5c5a186a0d2f254a4c6fd8cc310241b83e5) · [e71bcf5e](https://github.com/venomenon328/picross/commit/e71bcf5e0d607db0c82ee923d946cb56f65bbdc2) · [528d2b95](https://github.com/venomenon328/picross/commit/528d2b9509cf059ba27008d8da5944cefd153a14)

## 0.4.1

Rekonstruktion · 2026-11-03 · Vier Kapitel zum Nachschlagen

Die Buchoberfläche integriert vier Hilfekapitel mit Lehrbeispielen.

Quellen · [a7ba6769](https://github.com/venomenon328/picross/commit/a7ba6769aca1124aa6f7e88846a279d80c8c6646)

## 0.4.0

Rekonstruktion · 2026-11-02 · Durch ein dreidimensionales Buch blättern

Der reguläre Windows- und Webplayer bindet die 3D-Buchszene ein. Die Spielansicht wechselt damit von der flachen Darstellung zur räumlichen Buchnavigation.

Quellen · [83601b42](https://github.com/venomenon328/picross/commit/83601b429e94e9d6f844cf4f33d578a8d59002de)

## 0.3.7

Rekonstruktion · 2026-10-26 · 45 Rätsel neu eingestuft

SD2 trennt Analyse und Kalibrierung. Die Methode 0.4 ersetzt den bisherigen Standard und liefert die 45 übernommenen Bewertungen.

Quellen · [e6e50e85](https://github.com/venomenon328/picross/commit/e6e50e857782b3e9b4ec0282b70e960aa62b33dc) · [f8629e33](https://github.com/venomenon328/picross/commit/f8629e335682b6be0edb478f4d053bcaf5dc38bb) · [f88d999f](https://github.com/venomenon328/picross/commit/f88d999f2cd2b8e34a7b8a50e301c0b97465e83c)

## 0.3.6

Rekonstruktion · 2026-10-21 · Handgezeichnete Bedienelemente

Die Oberfläche führt Tidy Hand mit gemessenen Textflächen und eine gemeinsame Piktogrammfamilie ein. Die Korrektur trennt kleine Schriftgrößen und richtet die Grundlinien aus.

Quellen · [c26c8e1f](https://github.com/venomenon328/picross/commit/c26c8e1fa44994244f409014bbbb4726e4cc25e8) · [248f83db](https://github.com/venomenon328/picross/commit/248f83dbf54d206c9e42c1a5fb609de903dc4679) · [eade3fce](https://github.com/venomenon328/picross/commit/eade3fce92326762c86291728de8839ac93d42aa)

## 0.3.5

Rekonstruktion · 2026-10-19 · Freigestellte Motive

Die Bildrevision übernimmt 26 transparente Abschlussbilder mit gebundener Quelle. Die Aktualisierung sichert die bisherigen Bildbytes für die Wiederherstellung.

Quellen · [7f5b0b09](https://github.com/venomenon328/picross/commit/7f5b0b0938ad8c42010be9991c9a79a842168fd2) · [6b0e0ba3](https://github.com/venomenon328/picross/commit/6b0e0ba3cf2fc187e73db023cb33da2cec309737)

## 0.3.4

Rekonstruktion · 2026-10-18 · Neue Rätsel finden

Der Katalog speichert den Hinzufügezeitpunkt als eigenes Merkmal. Die Sortierung nutzt diese Daten und zeigt die gewählte Richtung an.

Quellen · [0fd73e5e](https://github.com/venomenon328/picross/commit/0fd73e5e5a41c1fa712ca78b2abb5eb5a6fbf45f) · [96090d80](https://github.com/venomenon328/picross/commit/96090d8040d1fb41773fcd56c5f323fd0ce74b0b)

## 0.3.3

Rekonstruktion · 2026-10-18 · Schwierigkeit vorab einschätzen

Der Katalog kombiniert verdeckte Vorschauen mit einer numerischen Schwierigkeit. Die Laufzeitdaten übernehmen 26 geprüfte Bewertungen der damaligen Methode 0.3.

Quellen · [0f7f8b73](https://github.com/venomenon328/picross/commit/0f7f8b734ce9417f9ae4190048c67716b0aef4fc) · [b6831952](https://github.com/venomenon328/picross/commit/b68319521dd0257156556167ff7d5f10f683602a) · [e5be3b8c](https://github.com/venomenon328/picross/commit/e5be3b8c6097f81f6fc060aa1501b4843f0a0103)

## 0.3.2

Rekonstruktion · 2026-10-16 · Die richtige Zeile im Blick

Die Hinweisnavigation bindet den linken Mauszug, die Cursorlinien und die vollständige Hinweisanzeige an denselben Eingabezustand.

Quellen · [0a8f2d9a](https://github.com/venomenon328/picross/commit/0a8f2d9ab42ece75fbcf0c305bec8b724472eb43) · [6c46256e](https://github.com/venomenon328/picross/commit/6c46256e22c029a7741a5d9f72105c4e77c8d661)

## 0.3.1

Rekonstruktion · 2026-10-16 · Das Bild hinter dem Raster

Die Abschlussansicht führt die Enthüllung auf der Buchseite aus und bietet einen Neustart. Rasterzüge verarbeiten die letzte Position beim Loslassen bis an den Rand.

Quellen · [55d45700](https://github.com/venomenon328/picross/commit/55d4570065fcac27e9674c0a3b3645b3d6e5aaeb) · [3f505c02](https://github.com/venomenon328/picross/commit/3f505c02f9a2d3d7f50aee00d7db1888475291d9) · [1d9c148d](https://github.com/venomenon328/picross/commit/1d9c148d810919846e7d6376be584712df34091b)

## 0.3.0

Rekonstruktion · 2026-10-15 · Im Browser spielen

Der statische Webexport ergänzt den Windows-Spieler. Browserpersistenz und der manuelle SSH-Auslieferungsweg sind getrennt vom lokalen Windows-Speicher.

Quellen · [bbb1ddeb](https://github.com/venomenon328/picross/commit/bbb1ddeb76c217eb18e9a875b374abe02ba3cda6)

## 0.2.5

Rekonstruktion · 2026-10-15 · Lange Zahlenfolgen lesen

Die Ansicht nutzt freie Fläche auf beiden Achsen und misst den Platz für die vollständige Hinweisfolge im Overlay. Die Rasterverarbeitung unterstützt bis zu acht Farben.

Quellen · [b27be842](https://github.com/venomenon328/picross/commit/b27be842e5a360e6a7fdb46a95d3826ee6fda70a) · [8e663aa8](https://github.com/venomenon328/picross/commit/8e663aa8b6ede1580e9d0cee52821df87cb30f66)

## 0.2.4

Rekonstruktion · 2026-10-14 · Zehn Motive für den Anfang

Die Spielauswahl entfernt F-01 bis F-09 und behält zehn redaktionelle Rätsel. Die Hinweisgeometrie berücksichtigt Zellgröße und die Schrift Delight Coffee.

Quellen · [6133e5b0](https://github.com/venomenon328/picross/commit/6133e5b002f6e98601b524adf5a71b08094e0a6e) · [d592d75a](https://github.com/venomenon328/picross/commit/d592d75a0b4a8adf24c1b79039b1dd3810015557) · [a31a0174](https://github.com/venomenon328/picross/commit/a31a01745a5c922266011b98d941d7b34de29485) · [3df0f229](https://github.com/venomenon328/picross/commit/3df0f229237f89702185415152ebb8018c711e47) · [196f0d6c](https://github.com/venomenon328/picross/commit/196f0d6c2be65853f78d072ee7bea2852e21f28a) · [81744765](https://github.com/venomenon328/picross/commit/81744765dda0715c469057152d7baf8d0faf7221) · [5d3a30de](https://github.com/venomenon328/picross/commit/5d3a30ded5eac8bcd3b10ad86da1dd07fa7faac2)

## 0.2.3

Rekonstruktion · 2026-10-12 · Den Katalog durchstöbern

Der Katalog liest Kategorien aus der Registry. Statuskarten und Navigation verwenden die zugehörigen Rätselkennungen.

Quellen · [52fffc93](https://github.com/venomenon328/picross/commit/52fffc93070d042987f017ace3ddbb14dae29c1b) · [09af29f9](https://github.com/venomenon328/picross/commit/09af29f964656ac99c1956c4d31c31172f410d47)

## 0.2.2

Rekonstruktion · 2026-10-11 · Mehr Platz für große Rätsel

Die reguläre Vollsicht nutzt variable Reserven für Hinweise. Die Seitenleiste und der Zellrenderer mit Texturatlas unterstützen den 50×50-Bestand.

Quellen · [4870071f](https://github.com/venomenon328/picross/commit/4870071f53d4c3f61cc74939b47e39deea1de78f) · [6a26e2dc](https://github.com/venomenon328/picross/commit/6a26e2dc1f4009a4ff55d6a02f33a16fc479f438)

## 0.2.1

Rekonstruktion · 2026-10-09 · Strich für Strich

Die Zeichenoberfläche staffelt Zellanimationen entlang der Zugrichtung. Schraffur und X haben getrennte Laufzeiten. Ein Druck auf die Gegentaste kann den Zug abbrechen.

Quellen · [536c84a2](https://github.com/venomenon328/picross/commit/536c84a2aa4c24e378bbc0d7a42b81a5f23c91ea)

## 0.2.0

Rekonstruktion · 2026-10-03 · Ein Arbeitsplatz im Buch

Z2 führt die native Arbeitsansicht und die Informationsseite N1 in einer gemeinsamen Buchansicht zusammen.

Quellen · [dab36f42](https://github.com/venomenon328/picross/commit/dab36f423d4f33e3453f5f973126f6b14768ad2b)

## 0.1.0

Rekonstruktion · 2026-09-25 · Erste spielbare Raster

P1 speichert Sitzungen je Testrätsel und kann gültige Sicherungen wiederherstellen. Die Linienanalyse markiert eindeutige Erfüllung ohne Zugriff auf das Lösungsbild.

Quellen · [9653dfe4](https://github.com/venomenon328/picross/commit/9653dfe488e9f8c06da0011502003f74111692ac) · [d170a98b](https://github.com/venomenon328/picross/commit/d170a98b8daea39156cd91a71455ee231eca9422) · [265bfbca](https://github.com/venomenon328/picross/commit/265bfbcaadef5a629547ce1ef481bbdd542fd715)
