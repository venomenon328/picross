# Produktionsassistent · Technisches Changelog

[Versionsübersicht](README.md) · [Für die Nutzung](PW.md)

Die 15 Versionen bis einschließlich 0.6.1 wurden rückblickend vergeben. Das Datum bezeichnet den jeweiligen Quellstand. Für diese Nummern wurden keine eigenen Releases gebaut.

## 0.7.0

Veröffentlicht · 2026-12-18 · Vom ersten Entwurf bis zum fertigen Motiv

Das Atelier führt durch die fünf Produktionsschritte und zeigt Auftragsumfang, Sperren und Wiederaufnahme am Motiv. Der Vergleich von Kandidaten und der Schutz offener Eingaben begleiten Korrekturen. Deutsche Namen und Infotexte bleiben die Quelle. Englische Fassungen sind optional und werden als private Entwürfe bewusst an den Bestandseditor übergeben. Die Übergabe veröffentlicht keine Übersetzung. [PW 0.7.0 (Build 0.1.93)](https://github.com/venomenon328/picross-pw/releases/tag/pw-v0.1.93) wurde für Windows ausgeliefert.

Quellen · [2f9030af](https://github.com/venomenon328/picross/commit/2f9030af1e98564780dd65899c5f1e05456f2923) · [50a31055](https://github.com/venomenon328/picross/commit/50a31055c2a6a3dd68f53098f0760975179e8141) · [a7817e1f](https://github.com/venomenon328/picross/commit/a7817e1fa6e47a69979d43272d30633524f5da3f)

## 0.6.1

Rekonstruktion · 2026-12-17 · Die Geschichte zum Motiv mitschreiben

Der Arbeitsrecord v5 führt Entwurf, Motivbezug und Belege bis zur Registrierung. Zwei Regressionstests decken den Schutz vor Überschreiben nach einem Neustart des Eingangs und nach einer Korrektur im Editor ab.

Quellen · [82a73691](https://github.com/venomenon328/picross/commit/82a7369101b349b379c0c560fd7c816a55dda138) · [450df184](https://github.com/venomenon328/picross/commit/450df1841ae48c032f51b507ef4fdef67d7648b7)

## 0.6.0

Rekonstruktion · 2026-12-14 · Korrekturen vergleichen

Die Korrektur erhält den Ausgangskandidaten und öffnet betroffene Entscheidungen erneut. Mehrere Motivvarianten nutzen einen gemeinsamen Größenbereich. Vor der endgültigen Rasterwahl müssen alle erforderlichen Bewertungen vorliegen.

Quellen · [fc8ec71e](https://github.com/venomenon328/picross/commit/fc8ec71ea17fd7aa4cf0aeef66a492727dc1bbba) · [0768a092](https://github.com/venomenon328/picross/commit/0768a092a29cb098edfe096862bc4efc41ce2f2f) · [215e7e58](https://github.com/venomenon328/picross/commit/215e7e588ad0879418e556bdbb083ab2a85cdc4a) · [f1c976dc](https://github.com/venomenon328/picross/commit/f1c976dc85d0c60d76c276e788c9c0192f4758ea)

## 0.5.2

Rekonstruktion · 2026-12-04 · Unterbrochene Arbeit wiederfinden

Die Diagnose ordnet Anfragen anhand ihrer Identität zu. Ausführung und Wiederaufnahme prüfen die Historie von main. Die Schlussansicht zeigt den Git-Status.

Quellen · [19707f27](https://github.com/venomenon328/picross/commit/19707f271f06d19441ce21b32f58ff7fcd679e73) · [5bad28a2](https://github.com/venomenon328/picross/commit/5bad28a28e1ff7771665295696a55757aba49e27) · [0ea0180f](https://github.com/venomenon328/picross/commit/0ea0180fb261a528aa149aebc948a7aa5c7a698d) · [a8e6f565](https://github.com/venomenon328/picross/commit/a8e6f565422f1f45e93c9cf483661bc135cb1ed1)

## 0.5.1

Rekonstruktion · 2026-12-03 · Die installierte Fassung erkennen

Die Werkstatt trennt Produktionsoriginale und Programmauslieferung. PW bindet Updates an picross-pw und zeigt die installierte Buildversion an.

Quellen · [89da94d8](https://github.com/venomenon328/picross/commit/89da94d8879b584939ad0f84f9891cfaa9e2062b) · [e82612b6](https://github.com/venomenon328/picross/commit/e82612b687967f3c4ecd2cda5a8402fdf1b267b9) · [c601b42d](https://github.com/venomenon328/picross/commit/c601b42de3d33829ab71df9fee96760e1c480b64) · [3582df4b](https://github.com/venomenon328/picross/commit/3582df4b37bede8dd0249e32403a768d366c4dc9) · [533eadd2](https://github.com/venomenon328/picross/commit/533eadd211d5f5d7509a05eeca07cd7d9bcb1bf5)

## 0.5.0

Rekonstruktion · 2026-12-02 · Den Abschluss fortsetzen

Die lokale Schlusssteuerung verfolgt den gebundenen Auftrag bis zur Bereinigung. Sie prüft bei geänderter Basis oder gewechseltem CI-Lauf erneut, ob sie fortfahren darf.

Quellen · [195e5544](https://github.com/venomenon328/picross/commit/195e55446aedee82d0d233b1c7df835b1f3f6fee) · [8d636330](https://github.com/venomenon328/picross/commit/8d636330456f29e56fc46de1a49f3b7e5e7bee0d) · [ed1c7ef5](https://github.com/venomenon328/picross/commit/ed1c7ef556d524badc11e935f9045c9870cb5afb)

## 0.4.1

Rekonstruktion · 2026-11-30 · Mehrere Motive parallel betreuen

Der Bildeingang ordnet Originale dem gestarteten Auftrag zu. Eigene Arbeitskopien folgen veröffentlichten Nachfolgern. Schreibzugriffe werden je Produktion koordiniert.

Quellen · [f182cf91](https://github.com/venomenon328/picross/commit/f182cf91bd4d4676c4468975213c7937c0ad6a81) · [8dbaa6e8](https://github.com/venomenon328/picross/commit/8dbaa6e854b7fbb58003761e021eb4f011d8fa3b) · [da7a02ae](https://github.com/venomenon328/picross/commit/da7a02ae496bd4abaa5203c4220f728504ed3ef7) · [1693634c](https://github.com/venomenon328/picross/commit/1693634cab6eacaa1aebcbd9f9105e6e86887d91) · [14b86b21](https://github.com/venomenon328/picross/commit/14b86b216a35401059aa3e0485b7d621d77424ea)

## 0.4.0

Rekonstruktion · 2026-11-25 · Raster aus der Ferne bearbeiten

Die Remote-Schritte binden Originale und Ergebnisse an den Auftrag. Profilprüfung, feste Korrektur und Wahl sind getrennte Operationen. Die Zustellung unterstützt die Wiederaufnahme.

Quellen · [1902de20](https://github.com/venomenon328/picross/commit/1902de20d725a3669a27a0b39cc88feff9accbb3) · [2106e026](https://github.com/venomenon328/picross/commit/2106e0263a9432ce056bdaa2f6631f883fd69e0e) · [b3f69ffc](https://github.com/venomenon328/picross/commit/b3f69ffc878d1723355d7c7819b9f434ea5660d2) · [68645bd0](https://github.com/venomenon328/picross/commit/68645bd07ceb9919be590df33b3dfe28b0d8a903)

## 0.3.4

Rekonstruktion · 2026-11-23 · Jede Variante einzeln prüfen

Die Werkstatt ordnet Befunde und Entscheidungen dem jeweiligen Kandidaten zu. Die Rasterdiagnose ergänzt Rand- und Beschnittwerte. Monochrome Angebote erscheinen neutral.

Quellen · [129cd6ea](https://github.com/venomenon328/picross/commit/129cd6eae5a402d489a154990292b6aa47a2b848) · [99b9c83a](https://github.com/venomenon328/picross/commit/99b9c83a240b1ebb6a49982aefcbbc41e3ae9676) · [a0ef642f](https://github.com/venomenon328/picross/commit/a0ef642fd14680abce3c5003aea9b8bbe6006b3d) · [def90b84](https://github.com/venomenon328/picross/commit/def90b8481e7e7ec838cc03991218d48eaaf80bc)

## 0.3.3

Rekonstruktion · 2026-11-14 · An anderer Stelle weiterarbeiten

Die Auswahl liest aktive Produktionszweige aus dem Remote. Der Abgleich mit main entfernt bereits integrierte Arbeiten aus der Projektion.

Quellen · [26a0c5fa](https://github.com/venomenon328/picross/commit/26a0c5fa53fe9c90f8cebc2b0a672676eb0d70db)

## 0.3.2

Rekonstruktion · 2026-11-14 · Erledigte Aufträge ausblenden

Die aktive Auswahl filtert Lieferungen erst nach Abgleich mit dem aktuellen Hauptzweig. Browser und erster Git-Abruf warten auf die Updateentscheidung.

Quellen · [30ecf629](https://github.com/venomenon328/picross/commit/30ecf62917ca438f787a2147141c4aa147649be0) · [0be7ee18](https://github.com/venomenon328/picross/commit/0be7ee188e8ef1d28d03ed80476cbc237d87ba8e) · [2678597d](https://github.com/venomenon328/picross/commit/2678597dbe055c4802f2bf3ed8dde02a7b3b15ab) · [e462c6fc](https://github.com/venomenon328/picross/commit/e462c6fc3e5841c621540f43dcfc8762f2bba3d0)

## 0.3.1

Rekonstruktion · 2026-11-13 · Updates beim Start

Ein Fingerprint bestimmt den Baubedarf. Der Client prüft signierte Metadaten und Dateien unter dem festgelegten öffentlichen Schlüssel. Ein eigener Helfer übernimmt das MSI nach dem Prozessende.

Quellen · [a63be02b](https://github.com/venomenon328/picross/commit/a63be02ba258d9ce62df98e3ed495af34f82f3a6) · [ad12b215](https://github.com/venomenon328/picross/commit/ad12b21598565b0a6b117a3de4a494584739dd24) · [dd3ccdc6](https://github.com/venomenon328/picross/commit/dd3ccdc6895da536861c7befc277454c99dac056) · [5b6d8e02](https://github.com/venomenon328/picross/commit/5b6d8e02d53589a815ac9e8e14efe806b824b64b)

## 0.3.0

Rekonstruktion · 2026-11-12 · Die Werkstatt unter Windows installieren

Das Windows-Paket kombiniert einen Einzelinstanz-Launcher mit einem benutzerbezogenen MSI. Der Installer prüft laufende Instanzen vor dem Austausch von Programmdateien.

Quellen · [8dc3b515](https://github.com/venomenon328/picross/commit/8dc3b515fd4edbdb90c692333ea99ec4b994cff8) · [d045d5ac](https://github.com/venomenon328/picross/commit/d045d5ac0b48bdc078ebe22ad9c7403d63238d44)

## 0.2.2

Rekonstruktion · 2026-11-11 · Den richtigen Stand auswählen

Die Auswahl berücksichtigt überlieferte Vorgaben. Der Löschvorgang bindet die Bestätigung an den erwarteten Git-Stand und schützt zwischenzeitliche Änderungen.

Quellen · [3b29b615](https://github.com/venomenon328/picross/commit/3b29b6150e53ab8208e43692e304d0b76011cb33) · [f46844ce](https://github.com/venomenon328/picross/commit/f46844cefaec41e7f8079372b59f4304d54870e5)

## 0.2.1

Rekonstruktion · 2026-11-11 · Fünf Schritte bis zum Rätsel

Die Werkstatt verarbeitet Aufträge im Authoring-Format 0.8.0. Die Rasterwahl ist an die ausdrücklich angebotenen Alternativen gebunden. Ein Quellenwechsel räumt die vorherige Ansicht ab.

Quellen · [cdfc81e7](https://github.com/venomenon328/picross/commit/cdfc81e7084bc1383add52ac8729b35498eeea98) · [ef45870e](https://github.com/venomenon328/picross/commit/ef45870e2728b25cdd1e4657b762c329dd037707)

## 0.2.0

Rekonstruktion · 2026-11-11 · Produktionsstände ansehen

PW-A erzeugt eine lesende Ansicht aus gebundenen Git-Ständen. Der lokale Bilddienst liest Git- und ZIP-Quellen.

Quellen · [11fce3a5](https://github.com/venomenon328/picross/commit/11fce3a5ac49b17fb16b1c13e6d7425c0da31516)
