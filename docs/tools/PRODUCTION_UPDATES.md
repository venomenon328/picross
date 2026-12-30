# PW: Automatisierte App-Releases und Selbstupdate

## Geltung und Quellen

- **Status:** aktiver technischer Vertrag für PW-Publisher, Signaturprüfung und installierten Updateclient.
- **Betriebsautorität:** [Issue #612](https://github.com/venomenon328/picross/issues/612); die [Abschlussentscheidung](https://github.com/venomenon328/picross/issues/612#issuecomment-6878665809) aktiviert den PW-Betrieb. Ein Implementierungsmerge allein erteilt keine neue Betriebsbefugnis.
- **Vertrauenswurzel:** [APP-ROOT1](https://github.com/venomenon328/picross/issues/612#issuecomment-6851636493) und [öffentlicher Root mit Eigentümerfreigabe](https://github.com/venomenon328/picross/issues/612#issuecomment-6852316923); feste technische Bindung in Abschnitt 6.
- **PE-Mitnutzung:** derselbe technische Kern mit festen getrennten Produktidentitäten; [PE-Vertrag](PUZZLE_EDITOR.md#15-pe-app-b--startgate-und-sicherer-wiederanlauf). PW-Betrieb aktiviert keinen PE-Betrieb.
- **Freigegebenes Distributionsziel:** [PW-ISOLATION](PRODUCTION_ISOLATION.md) trennt künftig Produktionsassets und PW-/PE-Veröffentlichungen. Die derzeitige Publikation und installierten Clients folgen bis zur jeweils nachgewiesenen Umstellung weiterhin diesem Vertrag.
- **PG:** feste dritte Produzenten-, Client- und Helferidentität mit eigenem [Windows-Spielvertrag](../operations/WINDOWS_GAME_APP.md), Runtime-Fingerprint und zustimmungsgebundenem Startgate. PG verwendet die gemeinsamen Netzgrenzen und eine eigene [Größen- und Zeitpolitik](#pg-update-size-a). [GAME-APP-E](https://github.com/venomenon328/picross/issues/733) bindet die automatische Metadatensuche an sichtbare Launcheröffnung und Opt-in. Erst der ausdrückliche Installationsklick lädt den angebotenen Kandidaten. PG verwendet die passive MSI-Anzeige und kehrt zum authentisierten sichtbaren Launcher zurück. Bestehende Helfer behalten ihren privaten Spielwiederanlauf.
- **Lieferhistorie und Abnahmen:** zuständige Issues, Pull Requests und Releases. Dieser Vertrag ersetzt keine historischen [P4-Liefernachweise](https://github.com/venomenon328/picross/issues/588).

## PW-ISOLATION-D · PW-/PE-Distributionsbindung

Die folgenden Regeln ergänzen die historischen APP-A-/APP-B-Formen für die
feste neue PW-/PE-Distribution gemäß [#931](https://github.com/venomenon328/picross/issues/931#issuecomment-7386910423).
Programmquelle, Main-CI und Signierumgebungen liegen in
`venomenon328/picross` (ID 1381196633). PW verteilt ausschließlich über
`venomenon328/picross-pw` (ID 1482489022, Anker
`20d14e217ac8b95c26eacb3610ca66ddabe0b948`), PE ausschließlich über
`venomenon328/picross-pe` (ID 1482489689, Anker
`734afb36050f4893f4dcb70aea8feedb5f86a3d6`). PG führt die bestehenden
Formen und die Versionsautorität im Spielrepository weiter.

- `picross-{pw,pe}-release-v3` verwendet genau die Felder der jeweiligen
  v1-Bauprovenienz sowie `repository_id` und `distribution`. `repository`
  und `repository_id` bezeichnen die Programmquelle, `source_commit`
  den Baueingang. `distribution` enthält genau `repository`, `repository_id`
  und `anchor`. Releaseziel und leichtgewichtiger Tag verwenden diesen Anker.
- `picross-{pw,pe}-release-v4` verwendet genau die Felder der jeweiligen
  v3-Bauprovenienz sowie `platform`, `channel` und `signing_key_id`.
  Die Signaturdomäne ist die jeweilige v4-Formatkennung in ASCII mit NUL.
  Signaturhülle, Roots, Inspektion, Dateiinventar, Delivery- und Helferform
  bleiben gleich. Die Manifestbytes und ihr Hash binden den Kanal bis zur
  Helferübergabe. v1/v2 behalten ihre historische Bedeutung.
- `picross-{pw,pe}-plan-v2` verwendet genau die v1-Planfelder plus
  `repository`, `repository_id` und `distribution`. Die Autorität enthält
  ID, Manifest, Manifesthash und Signaturhash des verifizierten veröffentlichten
  Originals. Nur der leere Zielkatalog kann mit der fest gebundenen alten
  signierten Autorität starten. Ein Draft für genau die nächste Version darf
  mit demselben gebundenen Kandidaten fortgesetzt werden.

### PE-REC-066

[Bound originals](https://github.com/venomenon328/picross/issues/1253) identify
the one permanently unpublished PE draft 486337810 (0.2.66). Preserve all seven
files, its tag and its reservation at the PE anchor. Public readers can account
for this exact ref pair without seeing the draft. The authenticated publisher
must verify the ID, title, body, unpublished state, pinned manifest, signature
and every payload byte before signing and again under confirmed ownership
before each release, asset or ref write and visibility. Reject any other gap, changed binding or publication
of 66. Only public 485392333 (0.2.65) with its pinned manifest can advance to
0.2.67 for a changed payload. After 0.2.68 the next line starts at 0.7.69. A separate interrupted
successor still requires the identical original candidate.

Both gate and publisher require repository variable `PE_RECOVERY_PLAN_SHA256`
for this transition. Keep it unset until the owner approves the exact product,
main push, CI attempt, authority and fingerprint. Use the lowercase SHA-256 of
the canonical plan.json from that run. Remove the value after use. Coordinate
all publishers before merge because the shared code changes PG and PW inputs.
Stop on unknown state and reconcile the original inventory without deleting
or relabeling anything. After a lost publication response verify visibility
and bytes first. Escalate unresolved outcomes to the operator. Release only
the confirmed own claim. Keep 66 reserved after the transition.

### BUILD-070

[PE und PW](https://github.com/venomenon328/picross/issues/1273) wechseln direkt auf PE 0.7.69 bzw. PW 0.7.95. Die Produktbezeichnung 0.7.0 bleibt erhalten. Vor dem Wechsel die Arbeit speichern, das jeweilige Programm schließen und das passende veröffentlichte Windows-MSI über die vorhandene Installation installieren. Das alte Programm kann den neuen Katalog ablehnen. Es gibt kein Brückenupdate. Nach dem Start die angezeigte Version und die eigenen Einstellungen prüfen.

Der Publisher erhält die vollständige Historie bis PW 0.1.94 und PE 0.2.68 einschließlich PE-REC-066. Die letzte alte Reservierung muss je Produkt der festen Release-ID und dem Manifestdigest in `BUILD_CUT` entsprechen. Für den Wechsel prüft er das signierte Original und setzt die Buildnummer mit dem nächsten Patch der neuen Reihe fort. PE requires every patch from 69. PW requires every patch from 95 except [PW-REC-130](#pw-rec-130). Die alte Reihe erhält keine weiteren Builds. Advance one patch on changed payload outside these transitions. Ein identischer Stand bleibt ohne neuen Build. Die bisherigen Anker und UpgradeCodes bleiben erhalten.

Die Clients prüfen auch bei fehlenden Zwischenversionen die numerisch höchste veröffentlichte unterstützte Version gemäß §7. Automatische Installation und Helfer bleiben auf die jeweils installierte Reihe beschränkt. Der technische Wechsel ändert keine historische Produktzuordnung. PG follows [PG-BUILD-060](#pg-build-060).

### PG-BUILD-060

[Owner decision](https://github.com/venomenon328/picross/issues/1274) after the [regular follow-up](https://github.com/venomenon328/picross/issues/1270#issuecomment-7842782971). Keep the patch counter. Picross 0.6.0 retains its original [build designation](../releases/README.md).

- Close 0.1.x at [0.1.131](https://github.com/venomenon328/picross/releases/tag/pg-v0.1.131). Bind its release ID, source, tag target and both signed metadata digests to [the pinned values](../../tools/app_products.py). The publisher checks the complete history including the three [unpublished reservations](#pg-rec-129). Reject any other gap, duplicate or line.
- For changed payload only, plan 0.6.131 directly and then increment by one. The normal main CI, signing, claim, exact draft recovery and readback rules apply. The earlier recovery approvals do not apply to this switch. Coordinate PG, PW and PE before integration because shared files affect all three fingerprints.
- Install the first MSI manually over the old installation. Old clients may ignore the new line. The new client verifies the highest signed candidate. It checks the pinned 0.1.131 identity when present, without requiring old rows for 0.6 updates. Automatic updates stay within the installed line. See [Windows installation](../operations/WINDOWS_GAME_APP.md#installation-und-start).

### PG-UPDATE-SIZE-A

[Package decision](https://github.com/venomenon328/picross/issues/1427). Build 0.6.135 exceeded the 512 MiB limit of the client it shipped, so every search failed before the version comparison.

| Limit (inclusive) | PG | PW and PE |
| --- | --- | --- |
| Five signed payload assets together | 2,147,483,648 bytes | 536,870,912 bytes |
| Each sidecar | 8 MiB | 8 MiB |
| Download including verification | 1800 s | 300 s |
| Second verification before the handoff | 1800 s | existing byte check |
| Helper READY, after it hashed every file | 300 s | 20 s |

- **One source:** [`app_products.py`](../../tools/app_products.py) holds the values. Client, PG `seal` and PG publisher use the same `check_sizes`. The separately compiled helper adds 1 MiB for the signed metadata. A test compares both.
- **Current before installable:** After signature, channel, tag, inventory and published sizes are confirmed, an identical installed build is current at any payload size. Only a higher version must fit. An oversized one gets its own status with the fixed release link, no download and no older fallback.
- **Streamed files:** PG hashes the MSI in 1 MiB chunks after the download and again right before the handoff. Sidecars stay bounded in memory. `verify_staged` and `verify_candidate` share signature, manifest and cross-binding checks. Both compute every length and hash from the actual bytes. The helper still locks and rehashes all files.
- **Publisher:** `seal` checks the inspected files before it reads or binds them. `authorize` and `publish`, including a resumed draft, check them again before the first request. A refused candidate creates no claim, draft, upload, tag or visibility. Published releases keep their version authority under any later policy.
- **Changing the policy:** Check whether the installed predecessor accepts the candidate. If not, document and approve a manual bridge. Never announce it as an automatic update.
- **Current bridge:** Clients without this package, including 0.6.135, refuse more than 512 MiB. If the first corrected build is larger, install its official MSI once over the existing installation. Do not uninstall. Saves and settings stay. That build then handles later updates within the PG limit.

Gate: The shared files are fingerprint inputs of PG, PW and PE. Coordinate the merge with running publishers and #1295. The owner's Windows 11 installation and first real follow-up update are recorded in #1427.

### Regular distribution reservations

Der Publisher reserviert jede Version vor der Sichtbarkeit des geprüften
Drafts dauerhaft am Distributionsanker. Der vom Taginventar getrennte Ref
`refs/heads/picross-release-reserved/<Release-Tag>/<Release-ID>/<Manifest-SHA256>`
bindet Versionsnummer, Release-ID und Hash des signierten Manifests. Plan und
Publisher gleichen das vollständige begrenzte Release- und Taginventar ab.
Veröffentlichte Versionen müssen seit der Übernahme lückenlos belegt sein und
je einen passenden Releasetag und Reservierungsref besitzen. Die höchste
Autorität wird weiterhin anhand der signierten Originale verifiziert. Fehlt
ein belegter Release oder widersprechen sich die Inventare, stoppt der
Publisher vor jeder Mutation. Die Version bleibt reserviert, auch wenn der
gewöhnliche Releasetag mit dem Release verschwindet. Reservierungsrefs und
Releasetags gehören zur Distributionshistorie und bleiben erhalten.

Nur erfolgreiche aktuelle Main-Push-CI des Quellrepos kann einen Release
auslösen. Zusätzlich zu den bisherigen Flags muss der Betreiber nach dem
abgestimmten Übergang `PW_DISTRIBUTION_ENABLED` bzw.
`PE_DISTRIBUTION_ENABLED` setzen. Pro Signierumgebung wird eine gesondert
provisionierte GitHub-App mit `PW_DISTRIBUTION_APP_ID` und
`PW_DISTRIBUTION_APP_KEY` bzw. den entsprechenden PE-Namen verwendet.
Ihr Installationstoken wird für genau ein Distributionsrepository und
Contents write ausgestellt. Der Quellenworkflow behält nur Leserechte.
Der Produktionsplan und das vorgeschaltete Gate prüfen den öffentlichen
Zielkatalog. Ein Diagnosedispatch plant aus dem festen signierten
Übernahmeoriginal am Quellrepo und baut für den fest gebundenen Zielkanal.
Er benötigt keinen Live-Zielabruf und autorisiert keine Veröffentlichung.
Public planning stops at any unpublished reservation except the exact
[PE historical pair](#pe-rec-066) and the [PW historical pair](#pw-rec-130).
Only a separate successor draft can resume with the original plan, release ID
and fully verified candidate bytes. Dazu den fehlgeschlagenen
Publisherjob des ursprünglichen Laufs wiederholen, solange Plan und
Kandidat verfügbar und ihre Bindungen weiterhin gültig sind.
Ein verbliebener Claim ist über Zielref, Commit, Vorgang und Nonce
aufzuklären. Vor einer manuellen Bereinigung muss der Betreiber das Ende
des ursprünglichen Vorgangs und den unveränderten Besitz bestätigen.

Der erste Installer wird je Produkt einmal manuell über die vorhandene
Installation aktualisiert. Anschließend sucht die App nur in ihrem neuen
Kanal. Opt-in, Zustand, MSI-Identität und Start-/Stopgrenzen bleiben erhalten.
Die persönlichen Installations- und Folgeupdateproben stehen in #931.
Bei Rücknahme den betroffenen Publisher anhalten und seinen gebundenen
Vorgang aufklären. Ein Rückkanal benötigt einen eigenen Auftrag und eine
kompatible höhere Version.

### PW-REC-130

[Issue #1515](https://github.com/venomenon328/picross/issues/1515) pins PW
draft 504268025, its seven assets and both refs at the distribution anchor.
Keep 0.7.130 unpublished and unchanged permanently. Never reuse its number,
replace assets or refs, sign it again or take it as authority. Public planning
and the gate can check only the exact tag and reservation pair. The publisher
also verifies the draft ID, title, body, unpublished state, pinned asset IDs,
signature and all bytes before signing, before acquiring the claim and under
confirmed ownership before each release, asset, ref and visibility write.
Preserve those checks after 131. Reject other gaps and foreign drafts.

Only verified public 504236059 (0.7.129) advances to 0.7.131 for a changed
fingerprint. An unchanged payload produces no build. Resume increments of one
after 131. A separate interrupted successor requires the same candidate.

1. Released 128 and 129 reject 131 without public 130 before signature
   discovery. The [owner decision](https://github.com/venomenon328/picross/issues/1515#issuecomment-8236906461)
   allows one manual MSI transition. Before merge verify the per-user upgrade
   identity and the shared client behavior in §7. A diagnostic is no release.
2. Coordinate PW, PE and PG publishers and hold main stable during recovery.
   Leave repository variable `PW_RECOVERY_PLAN_SHA256` unset through merge.
   Retain the canonical plan and candidate from the successful main push.
   Both gate and publisher require the exact lowercase SHA-256 of plan.json
   for 129 to 131, including reruns. This binds source, successful CI run and
   attempt, target, authority, fingerprint, trust and version. Check the
   supplied value again before writes. Keep all existing flags and roles.
3. Only a separate operational order with owner approval for that exact plan
   permits setting and reading back the value and rerunning the matching jobs.
   Replan and seek fresh approval on change. Remove the value after confirmed
   success and verify the removal, public latest, authenticated originals,
   refs and claim release. Never carry approval forward.
4. Only then provide the owner with instructions and the verified official
   0.7.131 Windows x64 MSI link. The owner alone saves work, closes PW normally,
   installs over the existing installation and starts PW normally. No uninstall,
   forced stop, elevation or data/configuration changes. Confirm 131, settings,
   opt-in, existing production, Continue and saved state in ordinary use.
   Keep the same UpgradeCode and a new ProductCode. Subsequent updates use
   the regular consent path. No agent launch or blanket production rebind.

After one PW reservation or tag POST, including a lost response, read the
exact ref up to three times. Wait one and two seconds only on absence.
Conflicts or unresolved outcomes stop further publication. Never repeat a
write to resolve uncertainty. After a lost visibility response read the
release by ID and verify its bytes, refs and inventory before claiming success.
Release only the confirmed own claim. The original conflict cause is unknown.

## 1. Autorität und Grenzen

Der Windows-Produktionsassistent ist eine installierte lokale Anwendung mit
fester vertrauenswürdiger Python-/Reader-/UI-Laufzeit und eigenen Zustandsdaten.
Ein `main`-Commit oder eine Gitdatenaktualisierung ist kein installierbares
Update. Nur eine erfolgreich verifizierte, veröffentlichte höhere Appversion
kann zur Aktualisierung dienen. Der PW-Fingerprint schließt Game-Export,
Inhalts-/Bildproduktion, Godot, Entwicklungs-HTML und Produktionsbranches aus.
PG verwendet seine eigene Auswahl für den regulären Windows-Spielinhalt.

Die Installations-, Zustands- und Erstumstiegsregeln stehen ausschließlich in
Abschnitt 7. Insbesondere autorisiert ein Produktionscheckout keine Programmbytes.

## 2. APP-A · Buildauswahl, Version, Veröffentlichung

Abschnitt 5 besitzt den vollständigen Publishervertrag: Main-Push-Auslöser,
Payload-Fingerprint, monotone Versionsautorität, MSI-Prüfung, Veröffentlichung
und Recovery. Abschnitt 6 ergänzt die signierte Installationsautorität.
Bauprovenienz und veröffentlichte Updateautorität sind getrennte Formen.

## 3. APP-B2 · Verifizierter Updateclient

Abschnitt 6 besitzt Wireformen, feste Vertrauenswurzel und Verifierschnittstelle.
Abschnitt 7 besitzt Zustimmung, Startgate, Netzwerkzugriff, Download, sichere
MSI-Übergabe, Wiederanlauf und Bereinigung. Der Client ist kein dauerhafter Dienst.

## 4. Prüf- und Abnahmegrenzen

Appbau und Appveröffentlichung bleiben außerhalb des regulären Spiel-
Windowspakets und der normalen Zusatzmodule. Auswahl und Freigaben folgen dem
[CI-Vertrag](../ci/CI_WORKFLOW_V2.md) und der jeweiligen Paketentscheidung in
[Issue #612](https://github.com/venomenon328/picross/issues/612), einschließlich
der ursprünglichen [APP-A-Kriterien K01–K10](https://github.com/venomenon328/picross/issues/612#issuecomment-6834815644).

When a change alters which dependencies an installed app bundles or excludes,
require the affected app's non-publishing Windows installer diagnostic on the
final PR head before merge. Record the source SHA, run and attempt, actual
input audit and MSI comparison in the PR for independent review. This remains
a separate check. Neither the Package CI player build nor installer unit tests
establish that the app packages successfully.

Reguläre technische Prüfungen verwenden synthetische Identitäten und Negativfälle.
Diagnose-Dispatches bauen fixierte echte Windowskandidaten ohne Veröffentlichung;
private Testschlüssel existieren nur im Prozess. Vor Veröffentlichung werden die
gebundenen Originalassets zurückgeladen und erneut geprüft. Der PG-Installer
verlangt schon vor Kandidatenabschluss und Upload einen erfolgreichen
[normalen Start seines inspizierten Frozen-Images](../operations/WINDOWS_GAME_APP.md#diagnose-und-veröffentlichung).
Unabhängige Reviews,
Betriebsfreigaben und persönliche Windows-11-Abnahmen bleiben an konkrete
Produkt-Heads und Artefakte gebunden; ihr tatsächlicher Status steht im Issue/PR.

Eine erfolgreiche Linuxprüfung oder Hosted-Windows-Server-MSI-Inspektion ersetzt
keinen echten Windowsstart, keine nicht erhöhte Installation und keinen
Windows-11-Upgrade-/Selbstupdate-Lebenszyklus. Hosted Windows Server ist wegen
Policy 1625 für die erforderliche unprivilegierte MSI-Installation ungeeignet.
Erhaltene Benutzerzustände, Browserorigin, Offline-/Abbruch-/Fehlerverhalten und
geordneter Prozessstop sind am tatsächlich gelieferten Kandidaten nachzuweisen.
Die [Windows-Start-/Buildanleitung](../../tools/production_workspace/WINDOWS_BUILD.md)
beschreibt Bedienung und Bau.

## 5. APP-A-Ausführung und Recovery

Die eigene Release-Pipeline darf ausschließlich durch eine tatsächlich erfolgreiche
Package-CI für einen Main-Push dieses Repositorys veröffentlichen. Der isolierte
`workflow_run`-Folgetrigger ist dafür zugelassen; PR, Fork, Dispatch und fremdes
Repository sind keine Veröffentlichungsquellen. Nur der dedizierte Publisher
erhält `contents:write`; Prüf-/PR-Code erhält kein Release-Schreibrecht.

[`payload.py`](../../tools/production_workspace/payload.py) bildet die sortierten
committeten Gitdateien samt Pfad, Gitmodus, Bytezahl und SHA-256 auf einen kanonischen
Fingerprint ab. Sämtliche eingesammelten Produktions-Pythonmodule, App-Reader,
UI, MSI-/Build-/Prüfcode, Pins, Guard, Lizenztexte, Icon und START sind Eingaben.
Der Originalempfang und seine Git-/Publishermodule sind PW-Baueingaben. Der Appstop wartet auf den Empfangsthread.
The sole productive difficulty method is Orientation v3, with stored forms in
[SD2-Integration](../difficulty/SD2_INTEGRATION.md#c-v01-01--methoden-und-tatsächliche-readergrenze).
PW and PE carry the complete actual code/resource dependency set of that method,
including its fixed definition JSON and physically read source bytes. For PW,
`pw_method_files` derives it from `SOURCES`/`METHOD_FILE` of
`difficulty_preview_rating.py`: 20 Python sources and `difficulty_preview_method.json`. The current bundle contains the Orientation v3 implementation and definition. Retained shared deduction modules are selected by actual use.
The fingerprint, Analysis/PYZ audit, physical resource inventory and MSI inspection
must agree; missing, changed or unexpected method resources remain errors. No ignore
exception may hide the productive method JSON. The existing physical image/background
reader bindings remain under the [Windows build contract](../../tools/production_workspace/WINDOWS_BUILD.md).
The method switch changed no release-channel identity or operating authorization.
Ausgenommen bleiben tatsächlich nicht verwendete Dokument-/Schemadateien und
Anforderungen der Entwicklerumgebung, CMD-Fallbackbau, manuelle Smokes und
ausdrücklich ausgeschlossene Test-/Diagnosemodule. Neue Pythonmodule werden
einbezogen. Unbekannte mögliche Paketinputs und nichtreguläre Modi stoppen die
Vorprüfung. Änderungen
außerhalb dieser Eingaben (insbesondere Inhalt, Spiel und allgemeiner CI-Kern)
ändern den Fingerprint nicht. Der echte Bau gleicht die repositorybezogenen
Dateien aus `Analysis-00.toc` gegen `inputs.json` ab; ein nicht inventarisierter
eingefrorener Input oder abweichende Arbeitsbytes brechen den Bau ab.

Vor Draftanlage und vor Sichtbarschaltung prüfen PW, PE und PG unter derselben
Remote-Lease wie der Arbeitsasset-Publisher die Grenzen bereits installierter
Clients. Kapazitätsreserve, Wartezeit und Rückbau stehen im
[PW-B-Vertrag](PW_B_CONTRACT.md). Ein gesperrter Versuch lässt die signierte
Versionsautorität bestehen.

[`release_channel.py`](../../tools/production_workspace/release_channel.py) liest
den letzten gültigen veröffentlichten PW-Release samt kanonischem
`manifest.json` und lädt dessen gebundene Assets binär zurück. Unvollständige
oder fremde veröffentlichte PW-Einträge sind Fehler, keine neue Startlinie.
Gleicher Fingerprint erzeugt keinen Bau, keine neue Version und keinen Release;
für den einmaligen Reihenwechsel und die folgenden Patches gilt [BUILD-070](#build-070).
`--version` injiziert die geplante Version in den vorhandenen Builder und Inspector,
ohne `release.json` oder den Sourcecheckout zu verändern. ProductCode bleibt
deterministisch je Version, UpgradeCode bleibt gleich. Der Inspector prüft auch
die tatsächlichen EXE-Versionsressourcen und den Hash des portablen Bauarchivs.
MSI, EXE, Manifest, Dateiname und `delivery.json` müssen dieselbe Versions- und
Produktidentität verwenden. Same-Version-Installation und Downgrade bleiben
gesperrt. Der 0.1.0-Startanker bezeichnet eine Actions-Auslieferung, keinen
historischen GitHub Release. Vor Sichtbarkeit prüft
[`verify_installer.py`](../../tools/production_workspace/verify_installer.py)
den fixierten Kandidaten gegen reale MSI-/Payload-/Lizenz-/Versions-/Hashbytes.

Der Workflow ist global seriell (`pw-app-release`, kein Abbruch laufender Builds).
Nur der Publisher hat `contents:write`; er führt ausschließlich Maincode aus.
Vor Draftanlage und unmittelbar vor Sichtbarkeit prüft er Main-SHA, die echte
erfolgreiche Package-CI-Pushquelle einschließlich `docs`/`ci-required` und deren
Versuch sowie die veröffentlichte Autorität erneut. Überholte Kandidaten stoppen;
ein nachfolgender erfolgreicher Mainlauf plant neu. Die letzte Mainabfrage und
der GitHub-Publishaufruf sind keine gemeinsame atomare Transaktion: ein danach
eintreffender Push wird durch seinen eigenen Folgelauf verarbeitet. Die serielle
Pipeline verhindert, dass ein älterer Pipelinebuild einen neueren überholt.

Uploads erfolgen ausschließlich in einen gebundenen unsichtbaren Draft; erst
nach binärem Rückdownload aller Dateien und frischer Vorprüfung wird er
veröffentlicht. Fehler bleiben sichtbar im Lauf. Ein Re-Run übernimmt nur den
gleichen Draft mit gleicher Quell-/Fingerprintbindung und identischen vorhandenen
Bytes; fehlende Assets werden ergänzt. Abweichende Assets, fremde Tags/Drafts
und zwischenzeitlich geänderte Releaseautorität stoppen ohne Ersetzen oder Löschen.
Für PG gilt allein die eng begrenzte Ausnahme [PG-PUB-STAU](#pg-pub-stau): Sie
löscht nur Assets eines eigenen, durch Main abgelösten Entwurfs und eigene
unfertige Uploads (`state=starter`) im Entwurf desselben Source.
Mutierende API-Aufrufe werden nach unbekanntem Ausgang nicht blind wiederholt.
Veröffentlichte Vorgänger bleiben erhalten. Die v1-Form von Manifest und Delivery bleibt Bauprovenienz; die zusätzliche
v2-Signatur wird ausschließlich im Publisher erzeugt (Abschnitt 6).

Ein manueller Dispatch baut den fixierten Workflow-Branchcommit ausschließlich
diagnostisch und veröffentlicht nie. Vor Merge kann damit der neue Code im
Draft-PR geprüft werden; die Herkunft wird als PR-Branch, nicht als bereits
integrierte Mainfassung ausgewiesen. Der reguläre Folgetrigger verwendet nur
erfolgreiche Main-Pushquellen. Eine Erstaktivierung braucht nach Review/Integration
einen eigenen Betriebsauftrag einschließlich Root-/Environmentbereitstellung,
beider Repositoryvariablen und eines gezielten erfolgreichen Main-CI-Re-Runs.
Ein Implementierungsmerge oder Diagnosebau aktiviert diese Voraussetzungen nicht.
Für den freigegebenen PW-Betrieb gelten weiterhin alle Quellen-, Signatur- und
Veröffentlichungsguards; der Betriebsentscheid steht unter „Geltung und Quellen“.


### PG-060-B

[Verified originals](https://github.com/venomenon328/picross/issues/1250#issuecomment-7823481780)
bind the first PG reservation. Keep unpublished draft 483213447 (0.1.126) and all seven
assets permanently, without a tag. Its pinned signed manifest binds the old source,
fingerprint and MSI. Never resume, publish or replace it. Also preserve [empty draft 487184982](https://github.com/venomenon328/picross/issues/1250#issuecomment-7825000050)
(0.1.127) permanently without assets or tag. Signing finished before the first
upload failed. Check its exact source, title, status and body including manifest,
trust, fingerprint and signature digests. No signature file exists on this draft.
With unchanged payload
there is no build. Only public 483172876 (0.1.125) with its pinned manifest can
advance to 0.1.128. Apply [PG-REC-129](#pg-rec-129) to the next transition.
Keep both earlier reservations protected. Read-only jobs can see only the public history.
The publisher must verify both reservations and the signed originals under the fixed PG root before signing,
under the catalog lease and before visibility.

Keep publication closed until the owner approves the exact main push, CI attempt,
fingerprint, authority and plan. For the transition only, both gate and publisher
require repository variable `PG_RECOVERY_PLAN_SHA256` equal to the lowercase SHA-256
of the canonical plan.json bytes from that run. Existing flags alone cannot approve it.
A changed plan requires fresh approval. Clear the variable after use. Before merging,
coordinate all affected publishers because the shared release code changes PW and PE
inputs too. Stop on lost ownership or uncertain results and reconcile by reading
the original entries. Never roll back by deleting releases or tags.

### PG-REC-129

[Approved target and exact identities](https://github.com/venomenon328/picross/issues/1270).
This change does not activate publication.
Keep the [earlier reservations](#pg-060-b) and the existing 125-to-128 transition.
Also preserve empty draft 487247862 (pg-v0.1.129) indefinitely without a tag.
Never resume, publish, replace or delete it. Pin its ID, tag name, title, source
target, unpublished non-prerelease state, null publication time, exact body
and empty asset inventory. Body digests do not prove any files exist.
Reject other gaps, unexpected drafts and tags for reserved versions.
Public planning accounts for the fixed gaps without asserting hidden state.
The authenticated publisher checks all reservations before signing, under
confirmed ownership and before visibility.

Only verified public 487220688 (0.1.128) with its pinned manifest and signature
can advance to 0.1.130. An unchanged fingerprint still means no build.
For this transition both gate and publisher require the owner's exact
`PG_RECOVERY_PLAN_SHA256` under the same plan and removal rules as PG-060-B.
After 130 resume ordinary patch increments without a recovery variable.
Only an identical, independently verified successor may resume.

After a PG write, reconcile the release by ID, its assets and the full catalog
against the expected change. Only a plausible lag in observing that write
permits more reads with increasing delays, bounded by both time and attempts
within existing budgets. Allow four metadata observations per mutation,
waiting 1, 2 and 4 seconds before retries. Reject observations at or beyond
45 seconds from the first read. A missing new draft, the single pending
asset or the prior draft state during publication may lag. Only the exact
new state permits progress. Binary verification is separate. Stop immediately on conflicting identities, content
or ownership. Never assume a missing result means a failed write. Resolve lost
responses by reads only. Stop if the outcome cannot be bound uniquely.
Require agreement before proceeding. Recheck ownership, current main, push CI
and attempt, trust, authority, reservations, tags, candidate and catalog capacity
before further writes. Confirm visibility and signed bytes before reporting
success. Release only the confirmed own claim. Diagnose phase, read source,
attempt and differing field without logging raw bodies, credentials or headers.

### PG-PUB-STAU

[Package decision](https://github.com/venomenon328/picross/issues/1295#issuecomment-7867381662),
extended by [D4–D8](https://github.com/venomenon328/picross/issues/1295#issuecomment-8029309689).
It applies only to `PGPublication`. PW, PE, `release_catalog.catalog`, the workflow,
reservations, recovery variables and trust stay unchanged.

**D1 · Stable catalog after own writes.** After the claim, every PG catalog
observation is stabilized. This covers `read()`, the capacity check and the
final authority check before visibility. That check reuses the stabilized rows
of the `visibility` observation.
- Rows with the same `id` and identical `pg_identity` are merged. The same `id`
  with a different identity stops (`duplicate id`). The same tag under several
  IDs also stops (`duplicate`).
- Snapshot entries missing from the list are read directly by
  `GET /releases/{id}`, at most three per observation (the page boundaries
  under `PAGE_LIMIT`). An entry is accepted only if the direct read matches its
  snapshot identity exactly. More missing entries count as lag and trigger a new
  observation within the existing budget (4 observations, 1/2/4 s, 45 s).
- An ID that is neither in the snapshot nor the own candidate, a changed
  identity and a missing direct read stop with `field=history`.
- Plan, gate and claim acquisition, before the first own write, keep the
  unstabilized check.

**D2 · Adopting a superseded own draft.** A draft of the planned tag whose
`target_commitish` is not the own source counts as a superseded own draft only
if every condition holds:
1. Its tag is the planned tag, not in `PG_RESERVED_TAGS`, and its ID is not one
   of the fixed reservation IDs. It is `draft=true`, `prerelease=false` and
   `published_at=null`, with `name==tag_name`, and no git tag exists.
2. Its body is exactly the PG APP-A `draft_body` form for this tag. `Source` is
   a 40-hex commit S_old that differs from the own source and equals
   `target_commitish`. `Trust` equals the planned `trust_sha256`. `Fingerprint`,
   `Manifest` and `Signature` are 64-hex values.
3. S_old is a real ancestor of the own main source:
   `GET /compare/{S_old}...{source}` returns `status=ahead`, `behind_by=0`, a
   positive `ahead_by` and merge base S_old.
4. The draft's `author.login` and every asset's `uploader.login` are
   `github-actions[bot]`.
5. Asset names are unique and a subset of the expected upload names. Every asset
   is `state=uploaded` or an own unfinished upload (D4). A finished
   `manifest.json` matches the body digest `Manifest` byte for byte and binds
   S_old, the planned version and the tag. A finished signature file matches the
   body digest `Signature`. An unfinished one counts as absent here.

Any violation rejects the draft as before: no deletion, no patch. The catalog,
direct and asset views must agree with the adopted draft before the first
deletion, within the limits of D5.

Adoption runs under the catalog lease, with `check_source()` before each write
and a reconciliation after each:
- Delete each present asset with `DELETE /releases/assets/{id}`, one at a time.
  A deleted asset that is still visible may lag. Any other change stops.
- Then `PATCH /releases/{id}` sets the own `target_commitish`, `body` and `name`
  with `draft=true` and repeats the unchanged `tag_name`. Without it GitHub drops
  the draft's tag (`untagged-…`) and the retarget stops with `field=tag_name`.
  Only the exact pre-patch draft may lag after it.
- The normal upload and publication path then continues with the same release
  ID.

Every intermediate state stays adoptable. A partly emptied draft with the old
body still meets condition 5. A patched empty draft is an ordinary own resume,
or, after a further main push, a superseded own draft again. The release itself
is never deleted. Published releases, tags and reservations stay untouched.

**D3 · Abort on `main/push` during upload.** The main check before each upload
stays, because a superseded candidate must never become visible. The error stays
`PG upload view=ci … field=main/push`, and the next run adopts the partial
draft through D2.

**D4 · Own unfinished upload.** An aborted upload can leave an asset with
[`state=starter`](https://docs.github.com/en/rest/releases/assets#upload-a-release-asset).
It counts as an own unfinished upload only if every condition holds:
1. Its `state` is exactly `starter`. Any other state except `uploaded` stops.
2. Its name is unique and one of the expected upload names.
3. Its `uploader.login` is `github-actions[bot]` and its `id` is a positive number.
4. Its draft meets all other conditions: the own draft of the same source, or a
   superseded own draft under D2-1 to D2-4.

Its `size` and `digest` prove nothing and are not compared. Its bytes are never read.

**D5 · Views.** `GET /releases/{id}/assets` is authoritative. The catalog and the
direct release view may omit an unfinished upload. If they show it, ID, name,
state and uploader must match. Finished assets must still agree in all views.

**D6 · Cleanup.** It runs under the catalog lease, with `check_source()` before each
deletion and a reconciliation after it, as in D2.
- Superseded draft: the unfinished asset is deleted one by one with the others,
  before the retarget.
- Draft of the same source (phase `cleanup`): only the unfinished asset is deleted,
  before the first upload and after all finished assets were verified byte for
  byte. Those stay and are not uploaded again.
- A deleted asset that is still visible may lag (`asset.deleted`). An unfinished
  upload that changes its state or ID while observed stops the run without a
  further write. The next run evaluates it again.

**D7 · During an upload.** If the file just uploaded appears as `starter`, that is
lag within the existing budget. If it stays, the run stops with
`field=asset.state`. The same run neither deletes it nor uploads it again.

**D8 · Messages.** State and uploader are checked separately and reported as
`asset.state` and `asset.uploader`.

Gate: `release_channel.py` is a fingerprint input of PW, PE and PG. Coordinate
the merge with running publishers, as for PG-060-B. Record the first real
adoption, unfinished upload or page shift after the merge in #1295; that record is not a merge gate.

### Historische Quellbindung bei REPO-SLIM-A

Für die 23 veröffentlichten PW-Versionen bis 0.1.23 und die drei PE-Versionen
bis 0.2.3 enthält der Publisher eine geschlossene Zuordnung je Release-ID
und SHA-256 des ursprünglichen signierten Manifests. Bei diesen Releases darf
der Lightweight-Tag auch auf den geprüften Commit mit identischem vollständigem
Quellbaum und bereinigter Elternhistorie zeigen. Manifest, Signatur, Nutzassets
und die ursprüngliche Source in Delivery, Inspektion und Releaseziel bleiben
bytegebunden. Die höchste veröffentlichte Version bestimmt weiterhin die
Autorität. Entwürfe und neue Publikationen erfordern den exakten ursprünglichen
Tagvertrag. Bestehende Installationen lesen denselben signierten Release.

Die Zuordnung wird erst mit der separat geprüften und freigegebenen Refumstellung
wirksam. Vor dem Merge des Publisher-PRs beide Publisher für das Wartungsfenster
koordinieren. Jede zusätzliche Publikation oder geänderte Quelle verlangt einen
frischen Abgleich vor der Umschaltung. Refplan, Prüfbasis und Rückweg stehen in
[REPO-SLIM-A](https://github.com/venomenon328/picross/issues/717#repo-slim-a).

## 6. APP-B1 · Signierte Autorität und feste Roots

[`release_manifest.py`](../../tools/production_workspace/release_manifest.py) prüft
beide geschlossenen Manifestformen und alle tatsächlichen Nutzassetbytes.
[`update_verifier.py`](../../tools/production_workspace/update_verifier.py) authentifiziert
v2 mit Ed25519 aus der stabilen `cryptography`-Bibliothek. Keine selbst geschriebene
Kryptografie, kein Netzwerk-/Datenwriter und kein Aufruf von MSI oder Shell.

### Wireform und Schnittstelle

`picross-pw-release-v2` enthält exakt die v1-Felder
`format,repository,status,version,tag,source_commit,payload_fingerprint,product_code,
upgrade_code,assets,inspection` und zusätzlich `platform="windows-x64"`,
`channel="stable"`, `signing_key_id`. Repository ist `venomenon328/picross`, Status
`production`; Source ist eine volle SHA, Fingerprint SHA-256, Version höher als
0.1.0 in der historischen MSI-Linie 0.1.x. Für die Distribution gilt [BUILD-070](#build-070). ProductCode ist versionsspezifisch, UpgradeCode fest.
`assets` bindet genau MSI, `.sha256`, `START.txt`, `delivery.json`, `inputs.json`
mit jeweils exakt `bytes` (positive Ganzzahl, kein Boolean) und `sha256`.
Die bestehenden geschlossenen Inspektionsfelder und Delivery-/Inputbindungen bleiben.

`manifest.sig.json` enthält exakt `format="picross-pw-signature-v1"`,
`algorithm="Ed25519"`, `key_id`, `signature`. Schlüssel-ID ist der kleingeschriebene
SHA-256 der 32 rohen Public-Key-Bytes, identisch zu `signing_key_id`.
Signatur: striktes kanonisches Base64, genau 64 dekodierte Bytes. Signierte Nachricht:
ASCII `picross-pw-release-v2`, genau ein NUL, dann die unveränderten kanonischen
UTF-8-Manifestbytes. Kanonisch: `payload.canonical`, sortierte Schlüssel, keine
Trennleerzeichen, `ensure_ascii=False`, genau ein LF. Auch die Signaturdatei ist
kanonisch. Manifest höchstens 64 KiB, Signatur höchstens 4 KiB. Ungültiges UTF-8,
Duplikate, Zusatzfelder, Typabweichungen, NaN/Infinity, andere Formen oder
nichtkanonische Bytes scheitern. Die Signaturdatei ist kein gehashtes Nutzasset;
v2 hat genau sieben Releaseassets, historisches v1 weiterhin sechs.

`verify_candidate(manifest_bytes, signature_bytes, files)` verwendet immer den
festen Programmtrust und liefert erst nach Signatur- und vollständiger Assetprüfung
einen unveränderlichen `VerifiedCandidate`. PG prüft große abgelegte Dateien
mit `verify_staged` unter [denselben Regeln](#pg-update-size-a). `VerifiedCandidate` bindet Originalmanifest/-signatur,
Version, Source, Fingerprint, Schlüssel und MSI-Hash/-Bytes. `binding` ist SHA-256
der kanonischen Manifestbytes. `assess_update(candidate, local_version,
local_binding=None)` liefert nur für höhere Version `update`, bei gleicher Version
und identischer zuvor authentifizierter Manifestbindung `noop`. Ohne belastbare
Same-Version-Bindung, bei abweichendem Inhalt oder älterer Version: Fehler.
Lokaler Zustand wird weder gelesen noch gespeichert. Ein gültiges Ergebnis führt
keinen Download oder Programmstart aus. v1 ist ausschließlich historische
Versions-/Fingerprintautorität, niemals automatische Installationsautorität.

### Bootstrap, Geheimnisse und Wechsel

[`update-trust.json`](../../tools/production_workspace/update-trust.json) ist eine
explizit eingefrorene öffentliche Programmressource mit exakt
`format="picross-pw-trust-v1"`, `accepted` (ID → striktes Base64 des 32-Byte-Public-Keys),
`blocked` (eindeutige gesperrte IDs), `active_signer` (genau eine akzeptierte ID).
Sperren haben Vorrang. Die unprovisionierte Form `accepted={}` und `active_signer=null`
bleibt gültig und sperrt Signierung. APP-ROOT1 enthält genau den freigegebenen
öffentlichen Schlüssel `a+FfCpsBYUS/pDwRIDeV8X/VGTk5h0gv61fBP4Nlku4=` unter
seiner SHA-256-ID `7434f1625066c40b5b1ee43e5202745cccd2986d542bec6af5071688c9b9a134`,
dieselbe ID als `active_signer` und `blocked=[]`. Der Eigentümer bestätigt die
sichere private Sicherung; die öffentliche Hashbindung beweist keine private
Paarzugehörigkeit. Der separat beauftragte Signierbetrieb muss diese zusätzlich prüfen.
Kein Root aus Environment, Nutzereinstellungen, Gitdatencheckout, Browser,
Produktionsrecord oder beliebigem Download; kein TOFU und kein Testkey-Schalter.

Nur Public Key/ID werden über den geprüften PR in das Payload aufgenommen.
Die Bereitstellung des privaten 32-Byte-Seeds verlangt einen gesonderten Betriebsauftrag.
Er wird kanonisch Base64-kodiert als
`PW_UPDATE_SIGNING_KEY` im vorab eingerichteten Environment `pw-app-release`
bereitgestellt. Dessen benutzerdefinierte Branchpolicy erlaubt exakt den Branch
`main`, keine Tags/Wildcards. Privater Schlüssel nie in Git, Chat, Logs, App oder
Artefakten; kein privater Clienttoken. Eine Implementierungsänderung erteilt
keine Befugnis zur Bereitstellung oder Änderung des Secrets.

Beide Repositoryvariablen `PW_RELEASE_ENABLED=true` und
`PW_UPDATE_SIGNING_ENABLED=true` sind nötig. Eine secretfreie `publication-gate`
prüft Main-/Push-/CI-/Versuchs-/Quellbindung, Kandidat, Autorität und provisionierten
Trust sowie das bereits vorhandene Environment samt Main-only-Policy, bevor der
Publisher es referenziert. Ohne Freigabe kann ein Lauf kein Environment implizit
anlegen. Nur `publish` hat Release-Schreibrecht; nur dessen finaler Schritt erhält
das Secret als Laufzeitwert. Dort werden sämtliche Prüfungen erneut ausgeführt.
Fehlender/falsch kodierter/fremder/gesperrter Schlüssel stoppt ohne Secret-Echo.
Diagnose, PR, Fork, Plan und Installer erhalten kein Produktionssecret.

Der Publisher bindet den Trusthash in den Plan, erzeugt aus geprüfter v1-Provenienz
die v2-Form und signiert deterministisch. Draft-first und serielle Ausführung
bleiben erhalten. Vor Sichtbarkeit lädt er alle sieben Dateien binär zurück,
prüft Signatur und Nutzassets erneut und wiederholt den Quellen-/Autoritätscheck.
Teiluploads sind nur bei identischen bereits vorhandenen Bytes wiederaufnehmbar.
Geänderte Roots/Signierkonfiguration, fremde Signaturassets oder Autoritätsänderungen
stoppen ohne Überschreiben. Bestehende Releases/Tags werden nicht nachsigniert.
Ein blockierter v2-Autoritätsstand erfordert einen eigenen Recoveryauftrag;
kein stilles Überspringen und kein Reset auf den Startanker.

Geplante Rotation: neuen Public Key zunächst in einer noch vom alten Schlüssel
signierten App ausliefern. Ein Altclient, der diese Übergangsversion verpasst,
benötigt nach Stilllegung des alten Keys eine vertrauenswürdig bezogene manuelle
Installation. Bei Verlust/Kompromittierung Signierung/Veröffentlichung stoppen,
alte ID sperren, neue Wurzel separat prüfen und betroffene Installationen manuell
erneuern. Keine dynamische Rootübernahme oder automatische Brückeninstallation,
keine nahtlose Rotation aller Offlineclients und keine sofortige Fernsperre
eines offline installierten Roots. Reguläre Updates unter gültigem Root bleiben
automatisierbar; Erstinstallation, produktive Provisionierung und Betriebsgates bleiben erforderlich.

### Bau und technische Prüfung

`requirements-update.txt` pinnt die gemeinsame Kryptografiebasis für ausgewählte
tools-Tests und den separaten Appkanal. Dokumentkern und Main-Modulauswahl erhalten
keine zusätzliche Kryptografielast. Der Frozenbau sammelt Verifier und benötigte
Kryptografiemodule ausdrücklich ein, prüft tatsächlichen PYZ-/Native-Erweiterungs-
bestand und inventarisiert ausschließlich öffentliche Trust-/Produktressourcen.
Wheel-Lizenzen für cryptography, cffi und pycparser sowie die tatsächlich eingebundene
OpenSSL-4.0.3-Lizenz werden mitgeliefert. MSI/EXE bleiben ohne Authenticode.
Eine Metadatensignatur ersetzt keine Windows-Codesignatur; SmartScreen und
bestehende Plattformrichtlinien bleiben wirksam.

Die technischen Verifierprüfungen verwenden RFC-8032-Vektor, temporäre
Testidentitäten und positive/negative Wire-/Root-/Asset-/Versions-/Publisherfälle.
[`update_diagnostic.py`](../../tools/production_workspace/update_diagnostic.py)
ist ein ausdrücklich vom Frozen-Payload ausgeschlossener synthetischer Adapter.
Er prüft am fixierten echten Kandidaten gültige Signaturen und die Ablehnung
manipulierter MSI sowie eines Testroots im Produktionspfad. Private Testkeys
existieren nur im Prozess, keine privaten Schlüsseldateien. Prüfauswahl,
Artefaktbindung und Abnahmegrenzen folgen Abschnitt 4.

Primärquellen geprüft 13.11.2026: [Ed25519-API](https://cryptography.io/en/50.0.2/hazmat/primitives/asymmetric/ed25519/),
[stabile Version/Wheel-OpenSSL](https://cryptography.io/en/50.0.2/changelog/),
[Windows-Wheels](https://cryptography.io/en/50.0.2/installation/),
[RFC 8032](https://datatracker.ietf.org/doc/html/rfc8032),
[Environmentfreigaben](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/manage-environments).

## 7. APP-B2 · Client, Übergabe und Abschluss

**PW start boundary** (approved target, [PW start isolation](PRODUCTION_WORKSPACE.md#pw-start-isolation)). Production work must never initiate an update check, helper, installer or app restart, even indirectly or with an existing opt-in. Keep the normal interactive update path and its verified restart. Apply the same local diagnostic limits to helper starts. A helper launch alone proves neither an MSI invocation nor a successful installation.

Gemäß [APP-B2-S](https://github.com/venomenon328/picross/issues/612#issuecomment-6859867142)
erscheinen natives Fenster und lokale Dienstbereitschaft sofort. Der normale
installierte Windows-GUI-Start mit bereits bestätigtem Opt-in prüft höchstens
einmal nebenläufig **vor** erster Browseröffnung und initialem Git-Refresh.
Bei signiert bestätigter höherer Version bleiben beide auch während Download,
Kandidatenprüfung und sicherer Helferübergabe zurückgestellt. Erst die bestätigte
neue App nimmt nach dem MSI-Neustart regulär die Arbeit auf. Ohne Opt-in oder
ohne bestätigten höheren Kandidaten, auch bei Offline-/Kanal-/Trust-/Versions-
oder Downloadfehlern, startet die vorhandene App Browser und initiales Git genau
einmal. Der Kanalstatus bleibt ehrlich; keine Zusicherung allgemeiner Aktualität.

Während Prüfung/Download ist „Ohne Update fortfahren“ bedienbar. Die Aktion
verwirft diesen Versuch, ohne die gespeicherte Zustimmung zu ändern. Abbruch
und Helferstart sind synchronisiert; ein verworfener Versuch erhält niemals GO.
Nach Übernahme der sicheren Helferübergabe durch die GUI sind Skip und Opt-out
gesperrt, der bestehende Stop-/MSI-Vertrag entscheidet. Reguläres Beenden bleibt
vorher möglich, ohne Browser/Git noch nachzustarten. Browseröffnungswünsche eines
Zweitstarts heben während des Gates nur das Steuerfenster hervor. Manuelles
„Im Browser öffnen“ wird erst nach Arbeitsaufnahme freigegeben; ein Browserfehler
erlaubt danach einen ausdrücklichen neuen Öffnungsversuch, keinen zweiten
initialen Refresh. Tk-Änderungen erfolgen ausschließlich im GUI-Thread.
Ein nach Arbeitsaufnahme begonnener Git-Refresh/P2-Vorgang läuft beim Stop
weiterhin geordnet aus; APP-B2-S führt keinen allgemeinen Gitabbruch ein.

Die Identität stammt aus übereinstimmenden gebauten
`build.json`/`components.json`, festem per-user-Programmziel und tatsächlich
registrierter MSI-Version. Sie bindet Version, Product-/UpgradeCode, Quellcommit
und gültigen Payload-Fingerprint. Setup, Entwickler-/portable Fassung, Headless- und
Zweitstart autorisieren keine Installation. Bei leerem festem Trust bleibt der
Kanal sichtbar inaktiv. Unbestätigte Kanalfrische heißt niemals „aktuell“.

Das native Steuerfenster bietet einmalig ausdrücklich Ablehnen/Aktivieren und
anschließend einen sichtbaren Schalter. `.launcher/app-updates.json` enthält nur
`format=picross-app-update-preference-v1` und den booleschen Wert `enabled`.
Fehlender/ungültiger Zustand ist keine Zustimmung. Die Datei wird im privaten
Launcherzustand atomar ersetzt; Browserstorage und `config.json` bleiben getrennt.
Ohne Opt-in findet auch kein automatischer Netzabruf statt. Ausschalten oder
reguläres Beenden verwirft einen laufenden Download. Nach abgeschlossener Übergabe
zeigt die Oberfläche den geordneten Stop; ein begonnener P2-Vorgang läuft aus.

[`update_client.py`](../../tools/production_workspace/update_client.py) verwendet
HTTPS-Releases des festen Repositorys. Der installierte PW kann die
Abfrage der Release-, Repository- und Tagmetadaten mit seiner
[Windows-Benutzervariable](PRODUCTION_WORKSPACE.md#optional-rest-access-on-windows)
authentifizieren. Nur dieser gebundene PW-Metadatenpfad lädt den Produktions-REST-Client
und der PW-Fehlerpfad dessen Fehlertyp. PE, PG und sämtliche Downloadanfragen
verwenden den anonymen Opener. Der Client verwendet weder Umgebungsproxys noch Git-Credentials oder
Produktionsremotes. Höchstens vier Seiten à 100
Releases und 4 MiB, zehn Sekunden je Socketoperation, 60 Sekunden Metadatenbudget;
der Abruf muss mit einer Seite unter 100 Einträgen enden. Abbruch, fehlende
Abschlussseite, doppelte Versions- oder Releaseidentitäten und widersprüchliche
App-Einträge verhindern eine verlässliche Auswahl. Ein vollständig gelesener
Katalog darf dagegen Versionslücken haben. PW und PE können von 0.7.140 auf
0.7.200 wechseln, PG von 0.6.140 auf 0.6.200, auch wenn nur 200 vorhanden ist.
Weder die installierte Version noch PW 129 muss im Katalog stehen. Die numerisch
höchste veröffentlichte unterstützte Version entscheidet ohne älteren Fallback.
Öffentliche PW 0.7.130, PE 0.2.66 und die reservierten PG-Versionen bleiben
Fehler. Die vollständige Historienprüfung des Publishers bleibt unverändert.

API-Redirects sind verboten; Assetredirects
gehen höchstens zweimal an den expliziten GitHub-Releaseasset-Host mit festem
Pfadmuster. Die zum festen Kanal gehörenden signierten Metadaten werden vor Nutzdownloads mit `verify_metadata` geprüft.
`VerifiedMetadata` ist keine Installationsfreigabe.

Gemäß [APP-B2-N](https://github.com/venomenon328/picross/issues/612#issuecomment-6863885687)
endet die Prüfung bei gleicher höchster veröffentlichter Version mit dem nativen
Status „Keine neuere Appversion veröffentlicht.“, wenn die signiert authentifizierten
Metadaten einschließlich Release-/Assetmetadatenbindung zu sämtlichen genannten
lokalen Identitätsmerkmalen passen. Die Installation wird vor dieser Meldung erneut
geprüft. Kein Nutzassetdownload, Staging, Helfer oder MSI; Browser und initiales Git
starten anschließend genau einmal. Zustimmung und übriger Zustand bleiben erhalten.
Diese Aussage betrifft das Fehlen einer höheren veröffentlichten Version; sie
behauptet keine bitidentischen lokalen MSI-/EXE-Bytes und keine authentifizierte
lokale Manifestbindung. Der unveränderte `assess_update`-Guard verlangt für sein
kryptografisches `noop` weiterhin die zuvor authentifizierte identische Bindung;
der Kandidatenhash darf dafür nicht als lokale Autorität eingesetzt werden.

Abweichende Source-/Fingerprint-/Produktidentität ergibt einen unterscheidbaren
Warnstatus und den nutzbaren bisherigen Arbeitsweg, keine Same-Version-Installation.
Fehlende oder ungültige Installationsidentität, ältere Version, unvollständiger
Katalog, Signatur-/Root-/Metadatenfehler sowie Offline/404/429/TLS/Timeout bestätigen
keine Kanalfrische. Die vorhandenen Fehler-/Fallbackwege bleiben bestehen. Höhere
Versionen durchlaufen unverändert den vollständigen folgenden Updateweg; kein
weiterer Versuch in derselben Instanz.

Die fünf gebundenen Nutzassets werden streamend in eine neue private flache
Stagingablage unter `.launcher/update-staging/<zufällige Kennung>` geladen.
Für PW und PE gelten maximal 512 MiB zusammen, Sidecars jeweils 8 MiB und
300 Sekunden Downloadbudget. PG folgt [PG-UPDATE-SIZE-A](#pg-update-size-a).
Das sind lokale Ressourcenschutzgrenzen, keine CI-Erfolgsgates. Keine Extraktion.
Links/Reparsepfade, unvollständige Längen und Hashabweichungen werden abgewiesen.
Alle tatsächlichen Bytes durchlaufen danach den vollständigen B1-Vertrag,
erneut unmittelbar vor Übergabe (PW/PE `verify_candidate`, PG `verify_staged`). PG zeigt den
Downloadfortschritt nur für die fünf signiert gebundenen Nutzassets an. Der
Metadatenabruf und die anschließende Verifikation sind eigene Statusphasen.

[`UpdateHelper.cs`](../../tools/production_workspace/packaging/UpdateHelper.cs)
wird als eigenständige x64-.NET-Framework-EXE gebaut und im Ressourceninventar
gebunden. Eine geprüfte Kopie läuft außerhalb des ersetzten Appimages. Die private
Pipe übergibt einen geschlossenen Auftrag, ein geerbtes echtes Prozesshandle,
Instanz-/Benutzer-/Installationsidentität, Manifest-/Asset-/EXEbindungen und Hashes
von Konfiguration, Port und Zustimmung. Der Helfer prüft seinen tatsächlichen
Elternprozess, Benutzer und dessen installierte EXE. Erst READY, anschließend
`Runtime.request_stop()` und vollständiger Request-/P2-Drain; nur dessen bestätigter
Erfolg sendet GO. Danach wartet der Helfer auf das echte Prozessende, einschließlich
Desktop-finally/InstallInterlock. EOF oder unbekannter Ausgang autorisieren nichts.

Alle Kandidaten bleiben mit Schreib-/Löschsperre geöffnet. Vor System-msiexec werden
Hashes und echte MSI-Datenbankidentität erneut geprüft. Feste per-user-Argumente,
keine Shell, Elevation, Kill- oder Rebootaktion. Der bestehende MSI-Guard entscheidet
weiter über parallele Starts, Locks und Fremdbelegung. PG verwendet hier
`/passive` für die native Windows-Installer-Fortschrittsanzeige. PW und PE
verwenden weiterhin `/qn`. Eine installierte Desktop-
Verknüpfung wird beim Upgrade erhalten. Erfolg verlangt MSI-Exit 0, nachgelesene
neue MSI-/EXE-Version und Bytebindung sowie einen tatsächlich authentisierten
Wiederanlauf auf dem unveränderten Port mit demselben `--state`/Browsermodus.
Der Wiederanlauf setzt `PYINSTALLER_RESET_ENVIRONMENT=1` für eine neue eigenständige
Frozen-Instanz, gemäß [PyInstaller-Neustartvertrag](https://pyinstaller.org/en/stable/common-issues-and-pitfalls.html#using-sys-executable-to-spawn-subprocesses-that-outlive-the-application-process-implementing-application-restart).
Reboot-/Fehler-/unbestätigte Zustände erhalten einen sichtbaren manuellen Weg;
keine allgemeine Rollbackgarantie und kein automatischer Wiederholungsdienst.

Pending-/Ergebnisdateien enthalten ausschließlich den kleinen Übergabezustand.
Bestätigt beendete Downloads werden entfernt; eigene Helferreste erst nach seinem
Ende über die exakte gespeicherte Dateiliste. Fremde Dateien blockieren Bereinigung.
Unbestätigte Übergaben werden nie erneut ausgeführt. Temporär nicht entfernbare
Reste bleiben ehrlich als solche erhalten. Keine Checkout-/Cache-/Refwriter.
Die PW-Instanz beendet den laufenden lokalen Abschlussschritt vor der Übergabe.
Der neue Prozess liest offene Operationen mit ihrer ursprünglichen Befugnis.
Ein integrierter Auftrag mit ausstehendem Retirement bleibt erreichbar.
Konfiguration, Repository-/Remote-/Refwahl, Gitcache, Browserprofil, lokaler
Zustand, gespeicherter Port und Produktionsdaten bleiben beim Upgrade erhalten.

Die getrennte Windowsdiagnose verwendet den echten Client mit synthetischen
Signaturen und den gebauten Helfer: MSI-Identität/Negativfälle und echtes
Prozesshandle-Warten mit isoliertem Kindprozess. Diagnoseadapter und C#-Treiber
werden nicht mitgeliefert. Die echte nicht erhöhte Windows-11-Probe und ihre
Abnahme folgen Abschnitt 4. Die erste root-provisionierte updaterfähige Version
wird einmalig manuell installiert, insbesondere nach 0.1.0 oder leerem Trust.

Technische Grundlagen: [Prozess-Wait](https://learn.microsoft.com/en-us/windows/win32/api/synchapi/nf-synchapi-waitforsingleobject),
[per-user MSI-Abfrage](https://learn.microsoft.com/en-us/windows/win32/api/msi/nf-msi-msigetproductinfoexw),
[explizite Handlevererbung](https://docs.python.org/3.13/library/subprocess.html#subprocess.STARTUPINFO).

### APP-UPDATE-TLS-A

Der gemeinsame Client für PG, PE und PW verwendet bei der Suche und bei allen
Downloads einschließlich erlaubter Weiterleitungen unter Windows einen eigenen
OpenSSL-Clientkontext. Die gebundene PW-Metadatenabfrage verwendet ihn auch mit
Benutzertoken. Der Client übernimmt nur X.509-Einträge aus Windows ROOT, die
Serverauthentifizierung erlauben. Er prüft die vom Server gelieferte Kette bis
zur vertrauten Wurzel, Gültigkeit, Einsatzzweck und Hostnamen. Er lädt keine
lokalen Zwischenzertifikate aus CA. Sonst kann OpenSSL bei gleichem Namen und
Schlüssel ein altes lokales Zertifikat vor dem verwendbaren Serverpfad wählen.
Der Transport bricht bei fehlender Wurzel oder unvollständiger Serverkette ab.
Ein lokaler CA-Cache kann eine unvollständige Serverkette damit nicht mehr ergänzen.

Die Auswahl nutzt die vorhandene Python-Laufzeit. Je Kontext fallen die lokale
ROOT-Aufzählung und der Aufbau des OpenSSL-Speichers an. Es gibt keinen zweiten
Abruf, keinen AIA-Nachabruf und keine zusätzliche Online-Sperrprüfung. Wie bisher
prüft OpenSSL die Zertifikate ohne die vollständige native Windows-Kettenengine
und deren dynamische Richtlinien. Außerhalb von Windows gilt der Python-Standard.
Die unabhängigen Signatur-, Produkt-, Versions- und Dateiprüfungen folgen erst
nach erfolgreicher HTTPS-Prüfung. Der gemeinsame Client ändert die Fingerprints
aller drei Apps. Nach erfolgreicher Main-CI können die drei freigegebenen
Publisher getrennt reguläre Versionen bauen. Veröffentlichung und Versionen
je Produkt koordinieren.

Bei einem Zertifikatsfehler zuerst Systemzeit und Windows-Vertrauensspeicher prüfen.
Wenn der alte Client regulär aktualisieren kann, diesen Weg verwenden. Andernfalls
nach regulärer Veröffentlichung eine höhere signierte Version aus dem festen
Releasekanal der jeweiligen App beziehen. Signiertes Manifest und MSI-Bindung
prüfen, die App schließen und das offizielle MSI einmal über die vorhandene
Installation installieren. Nicht deinstallieren, keine ältere Version verwenden.
Nach dem Start Version, Daten, Einstellungen und Updatezustimmung kontrollieren.
Das nächste reguläre Update bei aktivierter Suche über die App prüfen.
Feste Kanäle: [PG](https://github.com/venomenon328/picross/releases), [PE](https://github.com/venomenon328/picross-pe/releases), [PW](https://github.com/venomenon328/picross-pw/releases).


## PE-APP-B · feste zweite Clientidentität

[#691 / PE-APP-B](https://github.com/venomenon328/picross/issues/691#umsetzungsvorbereitung-pe-app-b--startgate-selbstupdate-und-sicherer-wiederanlauf)
verwendet denselben Client, Stage, Verifier und externen C#-Helfer über feste
PW-/PE-Adapter. Ohne Adapter bleibt der PW-Einstieg unverändert. PE hat eigene
0.2.x- und 0.7.x-Tags, Programm-/MSI-/Trustidentität, .updates-Zustand und einen separat
kompilierten Helfer; keine freien Produktparameter aus dem Checkout oder Netz.
PE bestätigt sein natives Fenster über private IPC statt PW-HTTP-Bereitschaft.
Der geschlossene Vertrag steht in [PE §15](PUZZLE_EDITOR.md#15-pe-app-b--startgate-und-sicherer-wiederanlauf).

Gemeinsame Payloadänderungen können nach Mainmerge und erfolgreicher Main-CI
regulär eine neue PW-Version auslösen. Eine Änderung des gemeinsamen Kerns
aktiviert weder PE-Publikation noch PE-Secrets/Environments. Die jeweiligen
Betriebsentscheidungen bleiben produktbezogen.

Vor der Wiederöffnung mutierender Produktion nach dem C-Übergang prüft der Betreiber den tatsächlich installierten PW-Buildcommit und Fingerprint zusammen mit CLI- und Actions-Writerstand. [Koordinierter Writerwechsel](PRODUCTION_ISOLATION.md#c-ausrollen-und-zurücknehmen)
