# Production workspace task matrix

Use these IDs to repeat a PW task before and after a change. The [PW contract](PRODUCTION_WORKSPACE.md) owns behavior, the [operator guide](../../tools/production_workspace/README.md) explains operation and [#1227](https://github.com/venomenon328/picross/issues/1227#issuecomment-7817622011) links the dated trials, measurements and proposals. Apply the [approved evaluation method](https://github.com/venomenon328/picross/blob/e6c3b724bd0dcc4c6528b4b6ffea4ecb1b1b4eea/docs/tools/PW_PE_UX.md).

## Repeatable tasks

Use a fresh Windows process profile, local synthetic Git checkout and separate state and browser storage. Serve the actual UI. Replace external reads and writes with controlled responses, keep the same IDs across related states and change the commit on publication. Never submit the copied text. Record setup, substitutions, failures and the exact revision with each run.

| Task | Start and actions | End or check |
| --- | --- | --- |
| T1 Start | No config. Cancel setup, reopen, choose local checkout, save. Stop and start again. | Ready native window and usable empty list. Check saved port, state and release of the instance. |
| T2 Find | Switch A–B–A with edits and A–B–C with delayed responses. Repeat with equal titles, rotated handles, changed bytes, eviction, retry and completion. | Check ID, preview, restored fields, panels and scroll. Compare passive search with explicit adoption. Time first frame and usability with images. Count requests separately from polling per [PW §3](PRODUCTION_WORKSPACE.md#3-interface-and-data-authority). |
| T3 Brief | Empty list. Describe a motif, attach a PNG, try an invalid axis, correct it, copy, reload and reopen the saved text. | Check file binding, preferences and stable ID. Repeat offline before status loads. Compare preview bytes, time click to clipboard entry (<100 ms), require zero backend calls and test manual fallback. Confirm exclusive handoff before starting intake. |
| T4 Compare | Three reveal offers, one finding. Enlarge B, zoom, close, choose B and copy. Compare continue, resume, correction and assessment. | Check ID, phase, retained fields, declarations and clipboard against preview. |
| T5 Return | Switch executor, start a simulated intake, close PW, reopen and copy again. Inject a lost cancellation response, a paused publication and a confirmed successor in separate cases. | Distinguish pending, unknown, published and cleanup. Check safe next action at each boundary. |
| T6 Motif | Published reveal, motif and two parameter options. Edit German copy, change job and revision, cancel transfer, compare, then choose motif and corridor. | Check text protection, exact proposal index and raster order. |
| T7 Raster | Certified offer and review draft. Inspect edge and crop, compare originals, justify exception separately, choose certified raster and enter context. | Verify distinct diagnosis and background orders. |
| T8 Finish | Published raster, three backgrounds. Compare none, standard and a drawing. Load confirmed selection, inspect draft and merge scope, simulate blocked integration and retirement. | Check log, diagnosis, bound continuation, remainder and eventual disappearance. |
| T9 Remove | Explicit remote source. Preview branch, try paste, type exact name, cancel. | No confirmation request. Keep local cleanup separate. |

For each layout compare compact and large viewports in light and dark at the same scale. Check keyboard focus, overflow inside cards as well as page width, scroll distance and manual copy fallback. Count one activation, committed choice or field entry per action. Record scroll, context changes, repeat inputs and errors separately. Time T1 from Save to usable list, T2 from selection to enabled card, T4 from opening B to copy confirmation and T5 from restart to actionable receipt and then to re-copy. Separate external waiting and human reading time.

## Paired rehearsal at 1920 × 1080 or larger

- T3–T5. Save a local W7 name and two paragraphs, reopen, switch back without a prompt and retain the caret. Compare a first Codex order and an inbox receipt. Neither contains English. Wrong ID, ambiguous assignment, stale tab and corrupt draft must leave the original intact. Restart on each side of explicit assignment.
- T6–T7. Select B, inspect the evidence, change the working text and await publication. Compare the successor. Request one field, reject or correct its reply and inspect both saved values. During a lock return to the original receipt. Repeat with no English.
- T8. Choose no background. Require current German approval for copy and local completion. Export privately, interrupt, finish production independently, reopen the original without its branch and repeat the download. Test confirmation and cancellation separately, then preview deletion. Check exported copies separately.

## Reading the inventory

Each row identifies a control or one repeated action across equivalent cards. The task and source column locates its evidence. **UI** means exercised or observed in that task, **S** means source only, including untriggered alternatives explicitly marked S. The [issue](https://github.com/venomenon328/picross/issues/1227) links the PR step record by task. Keep IDs stable when labels change. K means keep, I improve, C combine. Dispositions describe the audit rationale. Use the current entries when repeating a task. Usage frequency is unknown.

Source keys are relative to [the tool](../../tools/production_workspace). D = [desktop.py](../../tools/production_workspace/desktop.py), H = [index.html](../../tools/production_workspace/ui/index.html), A = [app.js](../../tools/production_workspace/ui/app.js), W = [workflow.js](../../tools/production_workspace/ui/workflow.js), CSS = [style.css](../../tools/production_workspace/ui/style.css). Names following a key identify functions, element IDs or switches.

### Launch and setup

| ID | Entry and state → purpose | Task and evidence | Disposition and reason |
| --- | --- | --- | --- |
| L01 | Installed shortcut or portable EXE → enter desktop, report package errors | T1 S desktop_entry.py | K · normal operator entry |
| L02 | Python module or start-production-workspace.cmd → start from source | T1 UI D main, S CMD wrapper | K · reproducible development start |
| L03 | Picross-Start.cmd → locate program checkout, prompt for missing path, prepare private environment, acknowledge failure | T1 S launcher_bootstrap.py find_repository, launcher_header.cmd | K · distinguishes program from data |
| L04 | First run or --setup, --repository → enter existing checkout | T1 UI D setup, S flags | K · explicit data boundary |
| L05 | Ordner wählen … → browse or cancel | T1 S D browse | K · avoids path transcription |
| L06 | Nur lokale Gitstände → inspect without network | T1 UI D setup | K · safe first run |
| L07 | Remote radio and address or --remote → opt into synchronization | T1 S D setup | K · distinct access decision |
| L08 | --ref repeated → narrow branch set | T1 S D arguments | K · limits scope |
| L09 | --state → separate setup, cache and port | T1 UI D arguments | K · isolates work |
| L10 | Einrichtung speichern und starten → validate and persist, dismiss invalid setup | T1 UI D accept, S error | K · validation before work |
| L11 | Abbrechen or setup X → leave without config | T1 UI D setup, S X | K · reversible entry |
| L12 | Im Browser öffnen or second launch → reopen existing service, including browser failure | T1 S D Startup.open, main | K · recover closed tab |
| L13 | Minimize or close tab → keep service running | T1 UI tab, S minimize, D run_gui | K · separates work from view |
| L14 | Assistent beenden or window X → drain and exit, acknowledge outstanding removal result | T1 UI D stop, S X and result | K · protects in-flight writes |
| L15 | Occupied port → retry same address, choose new port or decline | T1 S D tick, --port | K · changing origin isolates drafts |
| L16 | Installed first update choice → activate or decline | T1 S D show_updates | K · explicit consent |
| L17 | Saved update preference → toggle on or off | T1 S D toggle | K · revocable consent |
| L18 | Waiting for update → Ohne Update fortfahren until handoff | T1 S D Startup.skip | K · preserves work access |
| L19 | --headless, --no-browser → supervised start or suppress auto-open | T1 S D run_headless, runtime.py open | K · troubleshooting |
| L20 | --stop or console interrupt → drain matching instance | T1 S D main, run_headless | K · controlled exit |
| L21 | --help, startup or instance errors → inspect options, dismiss and repair | T1 S D arguments, error_dialog | K · recovery instructions |
| L22 | --catalog-svg-self-test → verify packaged renderer | T1 S desktop_entry.py | K · separate technical check |

### Navigation and local preferences

| ID | Entry and state → purpose | Task and evidence | Disposition and reason |
| --- | --- | --- | --- |
| N01 | Darstellung → system, light or dark | T2 UI H theme, A theme, S OS change | K · persists across restart |
| N02 | Git-Quelle → read loading, age, errors or local-only state | T1/T2 UI A sourceStatus, S long search | K · freshness affects authority |
| N03 | Neuere Ergebnisse suchen → search without replacing active inputs, locked while busy | T2 UI A checkSources | K · preserves inspection |
| N04 | Neueren Stand laden → adopt pending list | T2 UI A adopt | K · compare earlier inputs before transfer |
| N05 | Empty list or finished job → start afresh or use first available entry | T1/T8 UI A selectAvailable | K · excludes completed work |
| N06 | Offene Produktionen → switch by job, inspect full title and phase | T2 UI A chooseMotif, S homonyms | K · restore only the exact bound view |
| N07 | Versionen & Quellen → inspect active commit, notes and origin | T2 UI A versionControls | K · explains provenance |
| N08 | Version / Phase → choose revision, resolve ambiguous current job | T2 UI H version, S ambiguity | K · keep inputs by revision |
| N09 | Konkrete Quelle → select source explicitly, unlock eligible removal | T9 UI H jobSource, A open | K · preserve inputs and require explicit removal source |
| N10 | Abschlussnachbereitung → select remaining operation | T8 UI group, S direct selection, A navigationRows | K · preserves cleanup access |
| N11 | Drive settings → expand, enter folder ID and synchronized directory, save | T5 UI H inbox, A inboxSetup | K · separate service setup |
| N12 | Conditional merge preference → see F04 at the final action | T8 A finalMerge | C · one scope at the decision |
| N13 | Active job → read step, metadata, prerequisites and source defects | T2/T7 UI A progress, open, S failed detail | K · progress is informational |
| N14 | Published context → expand briefing and inspect wishes or approved corridor | T4/T6 UI A publishedContext | K · separates wishes from decisions |
| N15 | Multiple parameter summaries → expand individual limits and protected features | T6 UI summaries, S expansion, A parameterSummary | K · options can differ |
| N16 | Technical details → inspect and copy transition data, manually copy on failure | T7 UI A technicalDetails, S failure | K · avoids retyping identifiers |

### Brief and raster wishes

| ID | Entry and state → purpose | Task and evidence | Disposition and reason |
| --- | --- | --- | --- |
| B01 | Neues Motiv → create local draft | T3 UI A newDraft | K · pre-publication work |
| B02 | Motiv description → name subject, save as typed | T3 UI A field, remember | K · identifies draft |
| B03 | Zusätzliche Motivhinweise → refine image order | T3 UI A workflow | K · optional creative input |
| B04 | Referenzbild → choose or replace PNG/JPEG, verify bytes and attach separately | T3 UI A workflow, S invalid file | I · reopened file picker is empty despite retained name |
| B05 | Reopened reference → remove saved association | T3 UI A workflow | K · explicit reset |
| B06 | Gespeicherte Motivtexte → open saved text, copy draft when receipt is active | T3 UI A renderDrafts, S active copy | K · separate from published work |
| B07 | Entwurf verwerfen → Verwerfen rückgängig in the same tab | T3 A renderDrafts | I · restore once before changing drafts |
| B08 | Rastervorgaben → expand optional constraints, also in correction | T3/T4 UI A gridFields | K · supports deferred choice |
| B09 | Breite → enter independent width | T3 UI W axisRequest | K · validates early |
| B10 | Höhe → enter independent height | T3 S W axisRequest | K · partial size valid |
| B11 | Achsengenauigkeit → approximate or exact | T3 UI default, S exact, A gridFields | K · affects trimming |
| B12 | Farbmodus → color, mono, color → accept or decline count restoration | T3 A gridFields | I · mono carries no count |
| B13 | Vordergrundfarben → specify count | T3 UI W colorRequest | K · separate palette wish |
| B14 | Farbzahlvorgabe → set precision independently | T3 UI default, S exact, W colorRequest | K · affects valid counts |
| B15 | Published width → ausdrücklich aufheben or restore | T4 S A removal in gridFields | K · clearing is ambiguous |
| B16 | Published height → revoke or restore | T4 S A gridFields | K · keeps width |
| B17 | Published mode → revoke or restore | T4 S A gridFields | K · distinct from open |
| B18 | Published color count → revoke or restore | T4 S A gridFields | K · preserves other wishes |
| B19 | Neue/zusätzliche Wünsche zur Motivvorlage → specify simplification | T4 UI A workflow, W prompt | I · visible even when omitted on resume |
| B20 | Optionaler Kontextwunsch → expand and specify setting | T7 UI W prompt | K · specific to background order |

### Comparison and dispatch

| ID | Entry and state → purpose | Task and evidence | Disposition and reason |
| --- | --- | --- | --- |
| C01 | Image and raster cards → compare IDs, readiness, instructions and missing checks | T4/T7 UI A assetCard, refreshChoices | K · identifies the exact variant |
| C02 | Failed image → retry after automatic busy waits | T8 UI A assetCard, S busy queue | K · retry individual original |
| C03 | Großansicht öffnen → inspect original on transparency grid | T4/T7 UI A assetCard | K · detail inspection |
| C04 | Zoom → fit or 100/200/400%, pan by scrolling | T4/T7 UI A zoom, S pan | K · scale reveals defects |
| C05 | Schließen or Escape → return to card | T4/T7 UI H large, A close | K · keyboard return |
| C06 | Befund erklären → expand evidence, distinguish non-waivable checks | T4 UI A findingControls, S hard stop | K · supports informed decisions |
| C07 | Abweichung annehmen → note acceptance or withdraw it, inspect inherited decision | T4 UI A findingControls, S published withdrawal | K · immediate eligibility feedback |
| C08 | Umgang mit diesem Befund → edit handling, inspect automatic default | T4 UI default, S editing, A findingControls | K · candidate-specific instruction |
| C09 | Wählen → note reveal, motif, raster or background, change by selecting another | T4/T6–T8 UI A choose | I · action and effect can be screens apart |
| C10 | Korrigieren on card → set basis and focus feedback | T4 UI A assetCard | K · direct route even for blocked drafts |
| C11 | Parameteralternative → choose proposal, or use sole complete one | T6 UI A workflow, S sole, W parameterOptions | K · avoids guessing approval |
| C12 | H-01 → inspect edges, revision and hash, expand existing exception evidence | T7 UI A rasterDiagnosis, CSS card, S evidence | I · clipped binding |
| C13 | Technische frame-Ausnahme erklären → focus and enter reason | T7 UI A frameReason, W diagnosisOrder | K · explicit justification |
| C14 | Gemessener Außenbeschnitt → inspect cells, lower bound and enlarge before image | T7 UI A rasterDiagnosis, assetCard | K · preserves original context |
| C15 | Korridor ändern und Rasterwahl beabsichtigen → request new limit and conditional selection | T7 UI W diagnosisOrder | K · distinct authority |
| O01 | Fortsetzen → prepare due decision on current offer | T4 UI W orderTarget, prompt | I · “senden” precedes a separate copy or binding |
| O02 | Arbeit wieder aufnehmen → prepare outstanding work in current phase | T4 UI W prompt, A startBody | I · retained and transmitted fields differ |
| O03 | Gezielt korrigieren → switch to correction mode | T4 UI via C10, S direct dropdown, A workflow | K · also reaches earlier selections |
| O04 | Korrekturgrundlage list or card → retarget correction by role | T4 UI card, S dropdown, W actionTargets | K · determines phase |
| O05 | Was soll geändert werden? → enter correction | T4 UI W correctionInputs | K · prevents unspecified change |
| O06 | Bild neu bewerten → assess existing bytes, keep creative edits aside | T4 UI A assessmentDraftNotice, W orderIntent | K · different from correction |
| O07 | Bild zur Neubewertung list or card → select eligible open image | T4 UI list, S card, W actionTargets | K · limits scope |
| O08 | Technische Rasterentscheidung → inspect or change diagnosis target | T7 UI via card, S direct mode, A workflow | K · separate from creative choice |
| O09 | Registered job → separate background follow-up and requested change | T8 UI W background_change | K · protects registered delivery |
| O10 | Auftrag ausführen mit → switch ChatGPT/Codex per order phase | T4/T5 UI A executor, W options | K · different transport and authority |
| O11 | Codex-Arbeitswurzel → save optional path | T3 UI A workroot | K · avoids repeated entry |
| O12 | Auftrag ansehen → expand and select read-only prompt | T4 UI A orderControls | K · check before external send |
| O13 | Auftrag kopieren → copy ordinary prompt or use selected text on denial | T3/T4 UI A orderControls | K · manual fallback works |
| O13a | Zurück zur Auswahl → focus the selected card | T4 A orderControls | I · keyboard return |
| O14 | Auftrag starten und kopieren → configure if needed, bind intake then copy | T5 UI A startBody, orderControls | I · confirmation effect needs emphasis before activation |
| O15 | Published backgrounds awaiting preparation → resume missing preparation | T8 S W pendingBackground, A workflow | K · enables recovery without reapproval |

### German motif information

| ID | Entry and state → purpose | Task and evidence | Disposition and reason |
| --- | --- | --- | --- |
| E01 | Motivinformation → read draft, status and differing proposal, read-only after registration | T6/T8 UI A editorialPanel | K · separates proposal and approved text |
| E02 | Belege und Begründung → inspect sources and exception for each version | T6 UI draft, S proposal expansion, A describe | K · supports final review |
| E03 | Text und Belege bearbeiten → expand or restore unsent version | T6 UI A editorialPanel | K · preserves changes across navigation |
| E04 | Spielertext → edit copy | T6 UI A fill | K · blocks dispatch while pending |
| E05 | Art → choose fact, mixed or fiction | T6 UI mixed, S fiction, A fill | K · explains evidence needs |
| E06 | Quelle hinzufügen → add source row | T6 UI A fill | K · multiple claims |
| E07 | Titel → identify evidence | T6 S A input | K · identifies work |
| E08 | Fundstelle → locate evidence | T6 S A input | K · enables verification |
| E09 | Belegte Aussage → map evidence to claim | T6 S A input | K · explains relevance |
| E10 | Quelle entfernen → remove one row | T6 S A fill | K · correct attribution |
| E11 | Begründung → explain length or paragraph exception | T6 S A input | K · documents exception |
| E12 | Vorschlag ins Formular übernehmen → replace editable version or undo once | T6 UI A editorialPanel | I · can overwrite outstanding edits |
| E13 | Eingaben verwerfen → revert to current draft or undo once | T6 A editorialPanel | I · retain evidence and reason |
| E14 | Fassung im Arbeitsbranch speichern → request save, inspect blocked or pending publication | T6 UI conflict, S success, A inboxAction | K · separates save from publication |
| E15 | Compare earlier DE and EN inputs, transfer or discard explicitly | T6 UI A editorialPanel, openTexts | K · cancel retains both versions |
| E16 | Leave with pending text → browser warning | T6 S A beforeunload | K · last protection against loss |

### Intake and recovery

| ID | Entry and state → purpose | Task and evidence | Disposition and reason |
| --- | --- | --- | --- |
| R01 | Open receipt → inspect bound brief, status and Details zur Übernahme | T5 UI A showOrder, S first unpublished brief and edit | K · status independent of Git phase |
| R02 | Auftrag kopieren on receipt → re-copy saved text after restart | T5 UI A orderControls | K · avoids duplicate intake |
| R03 | Automatische Übernahme abbrechen → confirm or decline during scan, staging, edit, stale or blocked state | T5 UI scan, S other states, A changeReceipt | I · lost reply can coexist with old status |
| R03a | Originalbeleg prüfen → resolve unknown status without a new start | T5 A readInbox | I · ignore missing or conflicting receipts |
| R04 | Cancelled first order → reopen recovered draft and reselect file if required | T5 S A recoverDraft | K · prevents repeated briefing |
| R05 | Übernahme fortsetzen → retry same paused operation, including uncertain publication | T5 UI publish, S other pauses, A changeReceipt | K · avoids starting over |
| R06 | Confirmed result without matching source → open import or compare newer tip on GitHub | T5 UI link, S comparison and navigation, A showOrder | K · investigate inconsistent sources |
| R07 | Veröffentlichten Arbeitsstand laden → adopt matching result, confirm or cancel loading with edits retained at origin | T5 UI automatic match, S manual confirmation, A loadResult | K · explicit when edits exist |
| R08 | Bereinigung fortsetzen → retry after confirmed publication | T5 UI A showOrder | K · avoids repeating publication |
| R09 | Done receipt → observe automatic acknowledgement and disappearance | T5 UI A reconcileResult | K · no extra approval |

### Completion and removal

| ID | Entry and state → purpose | Task and evidence | Disposition and reason |
| --- | --- | --- | --- |
| F01 | Schlussauswahl → inspect bound parts, pending vs confirmed background and combination findings | T8 UI A finalOverview, S combination findings | K · verify scope together |
| F02 | Kontextzeichnungen vergleichen & wählen → reopen gallery after choice or inspect bound images | T8 UI A refreshFinalPreview, S bound gallery | K · reconsider before approval |
| F03a | Bewusst keinen Hintergrund wählen → record none | T8 UI W finalAssets | K · explicit omission |
| F03b | Standardhintergrund wählen → request standard | T8 UI W finalAssets | K · distinct from none |
| F04 | Final merge checkbox → switch between draft and conditional integration | T8 UI A finalMerge | K · visible consequence at decision |
| F05 | Git- und GitHub-Zugang → choose CLI or environment token | T8 UI W options, A finalAuth | I · actual default differs from contract |
| F06 | Endabnahme & Integration or Git-Abschluss → copy exact remaining scope | T8 UI A updatePrompt, S Git-only copy, W prompt | K · avoids duplicate acceptance |
| F07 | Local final button → approve visible choice and start draft or conditional integration | T8 UI simulated integration, S draft activation, A localFinal | K · authority differs from copy |
| F08 | Integrationsprotokoll → expand events and scroll while busy, paused or finishing | T8 UI A renderFinal, S long log | K · shows last confirmation |
| F09 | Technische Diagnosedetails → expand halt, inspect missing legacy details | T8 UI A renderFinal, S legacy | K · separates cause and next step |
| F10 | Diagnose kopieren → copy safe diagnostic or select manually | T8 UI A copyDiagnosis, S failure | K · bounded support data |
| F11 | Protokoll kopieren → copy chronological history or select manually | T8 UI A copyFinal, S failure | K · different from diagnosis |
| F12 | Produkt-PR link → inspect confirmed PR | T8 S A finalPR | K · independent verification |
| F13 | Fortsetzen → resume bound final operation, including retirement | T8 UI simulated CI pause, S retirement retry, A resumeFinal | K · preserves scope |
| X01 | Produktion entfernen → preview full remote branch after explicit choice | T9 UI A removalAction, previewRemoval | K · protects against accidental removal |
| X02 | Preview → check revisions, SHA, worktrees, PRs, main, warnings and blockers | T9 UI A previewRemoval, S blocked | K · exposes blast radius |
| X03 | Confirmation field → type exact branch, reject paste and drop | T9 UI A removalConfirmation | K · deliberate action |
| X04 | Schließen / Abbrechen or Escape → cancel preview, locked during transaction | T9 UI A removalClose, S busy lock | K · safe exit |
| X05 | Remote-Branch jetzt entfernen → submit single-use plan and await readback | T9 S A removalPost, showRemovalResult | K · destructive authority stays explicit |
| X06 | Confirmed removal → opt into local ref check | T9 S A showRemovalResult | K · separate local decision |
| X07 | Lokale Bereinigung vorprüfen → recheck local safety and type branch again | T9 S A previewRemoval | K · handles intervening changes |
| X08 | Lokalen Ref jetzt entfernen → confirm only that ref and inspect result | T9 S A showRemovalResult | K · protects worktrees |

## Comparison limits

A source-only branch needs its own observation before claiming a usability gain there. Installed-only prompts, remote operations, external links, successful writes and destructive confirmations have no live transaction evidence here. Recheck new or renamed controls against the desktop commands, static HTML, generated forms and dialogs, prompt routes and visibility rules. Include disabled actions and failure exits. Preserve the distinction between local intent, bound intake and confirmed publication in every comparison.
