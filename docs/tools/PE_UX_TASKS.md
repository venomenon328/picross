# Puzzle editor task matrix

Use these IDs to repeat maintenance tasks before and after a change. The [PE contract](PUZZLE_EDITOR.md) defines behavior and the [operator guide](../../tools/puzzle_editor/README.md) explains the steps. [Issue #1227](https://github.com/venomenon328/picross/issues/1227#issuecomment-7818718816) links the dated trial, timings, evidence and proposals. Apply the [approved evaluation method](https://github.com/venomenon328/picross/blob/e6c3b724bd0dcc4c6528b4b6ffea4ecb1b1b4eea/docs/tools/PW_PE_UX.md).

## Repeatable tasks

Use separate Windows process, PE state and browser profiles. Run the native launcher, loopback service, worker and real browser. Prepare an empty checkout and a local Git remote with similar names, two categories, registered PNGs, a valid grid and a reviewed English name. Substitute authentication, GitHub, CI, update and model effects at the boundary. Keep one stable ID through T2, T5–T8 and a second through T2–T4. Use a separate interrupted checkout for T10.

| Task | Start and actions | End or check |
| --- | --- | --- |
| T1 Start | No state. Start own stock. Repeat with saved preferences. In developer mode occupy the port, open an empty list, close the tab, reopen and exit. | Usable list, correct mode, port and theme. Check service lifetime and restart. |
| T2 Series | Search by ID then name, filter, reverse sort, navigate by keyboard. Rename, move and hide the first match, edit the second. Cancel a switch, discard a plan and reload. | Compare focus, filter, scroll, selection, record and queue before and after each decision. |
| T3 Categories | Create and rename. Delete an occupied category with and without a replacement. Cancel, repeat and apply. | Verify affected IDs, category identity and complete reassignment. |
| T4 Assets | Compare stock and imports. Copy scoped requests. Try invalid input, file selection and drop, switch backgrounds and categories. Zoom, break and repair a cell, try an offer, reset and paste a return. | Check preview, file list, revision warning, original bytes and saved state after reload. |
| T5 Switch | Move from maintenance to notes, translation and back with raw fields, checked plans and saved changes. Reload and restart at dirty and saved boundaries. | Track actual ID, tab values, persisted drafts and misleading saved indicators. |
| T6 Notes | Find hidden ID, add evidence, save, request and correct a suggestion. Undo, review, withdraw, review and apply. Replace the image, inspect suspension and re-review. | Compare local history, approved pair, queue and source available to translation. |
| T7 Languages | Open Lokalisierung without a puzzle. Run the [exact selection and stale trials](PW_PE_UX_CONCEPT.md#rehearsal). Compare public English and private work, add a language and use both editing paths. Break a reply, protect a row, change source during preview and remove a required source. | Compare old, proposed and saved text. Check the private draft, restart and unchanged queue. |
| T8 Replay | Refresh a nonempty queue against an unrelated change, then against a competing record. Preview category and file dependencies. Cancel and confirm separately. | Check applied prefix, import copies, remaining entries and independent drafts. |
| T9 Publish | Cancel, confirm against failed checks, then lose the simulated merge reply. Restart with the same state and resume. | Compare operation journal, remote outcome, merge count, stock and queue. |
| T10 Recover | Interrupt a content write after a target replacement. Open, cancel recovery, confirm and reopen. | Check journal retention on cancel and bound old bytes after recovery. |

Count each field entry, selection, activation, navigation key and confirmation once. Log explicit refocusing, scroll distances, repeated work, failures and workspace changes separately. Measure from Start to an interactive list, search to second apply, file selection to checked grid, German edit to saved translation and lost response to confirmed publication. Record environment, timing boundaries, internal waits and external delays separately. Compare the same selection in compact light and large dark views, then vary theme at fixed size.

## Paired rehearsal at 1920 × 1080 or larger

- T5–T6. From a hidden ID open both columns once. Edit, cancel leaving, undo or withdraw, compare evidence, approve, replace, read back and save English. Count M4 actions and area switches. Test parallel edits and caret restoration from both entry points.
- T7. Rename Wolkenwal to Abendwal and compare Cloud whale. Change one paragraph, then only its evidence. Replace the reveal, verify suspension and identical reactivation. Compare Sky whale with the incoming proposal, distinguish absent and unknown bases, interrupt before and after the write and reopen twice. Test malformed, oversized, foreign and stale inputs.
- T7 release. In isolated managed stock select reviewed keys only. Race main and the private revision. Compare all remaining bytes, name projection and both packed info resources on Windows and Web. Check missing and stale fallback independently. Keep the maintenance queue and public files unchanged.

## Reading the inventory

Each row names an entry point, state and purpose. Repeated controls share an ID where they perform the same action. Task numbers locate the PR protocol. **UI** means exercised or observed in that task. **S** marks source-only paths, including alternatives within a UI row. **Keep** and **Improve** are options for evaluation. Frequency is unknown. A rare safeguard still needs an accessible path.

Source keys refer to [desktop.py](../../tools/puzzle_editor/desktop.py) (D), [index.html](../../tools/puzzle_editor/ui/index.html) (H), [app.js](../../tools/puzzle_editor/ui/app.js) (A), [notes.js](../../tools/puzzle_editor/ui/notes.js) (N), [translations.js](../../tools/puzzle_editor/ui/translations.js) (L) and [style.css](../../tools/puzzle_editor/ui/style.css) (C). Names identify handlers or element IDs. For state checks use [service](../../tools/puzzle_editor/server.py), [stock](../../tools/puzzle_editor/stock.py) and [publication](../../tools/puzzle_editor/publication.py).

### Launch and session

| ID | Entry, state and purpose | Task and evidence | Disposition and reason |
| --- | --- | --- | --- |
| D01 | Start with state to set up or reopen the read-only stock path | T1 UI D start, poll | Keep the distinction from a chosen checkout |
| D02 | Developer path field and folder chooser select another root before start | T1 UI D entry via initial path, S select | Keep for isolated diagnosis |
| D03 | Enter port or use zero. Accept a free port on collision or decline | T1 UI D port_entry, start. S decline and invalid range | Keep explicit control of the endpoint |
| D04 | Start service, watch setup, busy or error text and disabled controls | T1 UI D start, poll. S second-instance refusal | Keep progress and exclusive ownership |
| D05 | Browser öffnen reconnects while service runs. Close tab independently | T1 UI D open | Keep a route back without restarting |
| D06 | Geordnet beenden or window close asks before draining an active service | T1 UI D close. S title-bar gesture, cancel and failed drain | Keep protection for outstanding writes |
| D07 | Installed first run enables or declines update checks | T1 S D choose_updates | Keep explicit consent |
| D08 | Toggle saved preference before helper takeover | T1 S D update_toggle | Keep consent reversible |
| D09 | Skip this check while waiting. Handoff locks skip and selection, restart reports result | T1 S D skip_update, refresh_update_controls | Keep a safe route past a slow check |
| S01 | Header shows checkout and endpoint, theme button persists light or dark | T1/T4 UI H checkout, A setTheme | Improve cramped endpoint and contrast in dark mode |
| S02 | Neu laden rereads stock after a discard decision. Browser refresh guards dirty work | T2/T5 UI A reload, beforeunload | Keep explicit protection at both boundaries |
| S03 | Fresh session link in an open tab can replace a stale session after confirmation | T5 S A hashchange | Keep protection against unintended replacement |
| S04 | Beenden warns about unsaved fields and stops new work while draining | T5/T9 UI A stop | Keep separate from tab close |
| S05 | Job stage, elapsed time and error text explain a locked operation. Theme and stop remain available | T4/T8/T9 UI A job, controls | Improve error visibility when scrolled or modal |
| S06 | Incompatible catalog links to migration guidance and blocks changes. Old detail can limit asset work | T1/T4 S H migration, source-version, A controls | Keep incompatible data out of normal writes |

### Find and change

| ID | Entry, state and purpose | Task and evidence | Disposition and reason |
| --- | --- | --- | --- |
| F01 | Search name and read match count, including zero matches | T2 UI A renderList | Improve disambiguation when only an ID is known |
| F02 | Filter by category and visible, hidden or all | T2 UI H filter, visibility | Keep hidden entries retrievable |
| F03 | Sort by name in either direction or category then name | T2 UI H sort | Keep ordering independent of content |
| F04 | Scroll virtual rows and click to load detail, including hidden puzzles | T2 UI A renderList, select | Improve distinction between filtered-out detail and list focus |
| F05 | Arrows, Page Up/Down, Home/End move focus. Enter or Space opens | T2 UI A list.onkeydown. S Page Down | Improve focus recovery after save or discard |
| F06 | Change name on selected record | T2 UI H name | Keep direct text entry |
| F07 | Assign category and refresh effective background | T2/T4 UI A backgroundPreview | Keep visible consequences of assignment |
| F08 | Toggle catalog visibility, retaining identity | T2 UI H visible. S re-enable | Keep reversible hiding |
| F09 | Switch rows or reload with edits. Cancel keeps fields, confirm allows replacement | T2 UI A leave, reload. S dirty row click | Keep explicit choice before loss |
| F10 | Prüfen builds a temporary plan and before/after comparison | T2/T4 UI A preview | Improve coverage of actual image changes in mixed plans |
| F11 | Expand affected paths and read proof, difficulty or reset warning when applicable | T4 UI H plan-files, revision-warning | Keep reviewable scope before writing |
| F12 | Apply the checked plan and inspect resulting selection and queue | T2–T4 UI A apply. S expiry | Improve contradictory post-save labels |
| F13 | Discard fields or cancel a preview with confirmation | T2/T5 UI A discard, cancel-plan, leave | Improve consistency across workspace exits |
| C01 | Open separate category dialog, close or Escape | T3 UI A categories, category-close | Keep category scope separate |
| C02 | Choose create and enter display name | T3 UI H category-op, category-name | Keep generated identity out of manual entry |
| C03 | Choose existing category and rename by stable target | T3 UI H category-target | Keep assignments intact |
| C04 | Choose deletion, inspect count and select replacement when occupied | T3 UI A categoryUsage, H category-reassign. S empty deletion | Keep full reassignment visible |
| C05 | Confirm deletion, check action, cancel plan or apply via F12 | T3 UI A category-check | Improve feedback inside the modal when input is incomplete |

### Images, grid and exchange

| ID | Entry, state and purpose | Task and evidence | Disposition and reason |
| --- | --- | --- | --- |
| B01 | Inspect current reveal, effective background and composition on paper | T4 UI A select, compose | Keep distinct asset and composite views |
| B02 | Choose reveal PNG or SVG, or drop file to preview | T4 UI A upload, reveal-file. S SVG | Keep direct import and unchanged bytes |
| B03 | Choose or drop a background PNG for individual use | T4 UI A upload via drop. S file picker and 768 profile | Keep a path independent of category |
| B04 | Reject bad input, inspect diagnosis and retry | T4 UI A upload. S suffix, byte limits and drag leave | Improve actionable feedback for invalid dimensions |
| B05 | Choose standard, custom or none, then change category | T4 UI A backgroundPreview. S legacy and missing custom file | Keep explicit suppression distinct from fallback |
| R01 | Inspect palette and grid, scroll and change zoom, fit to available space | T4 UI A drawGrid, zoom, fit | Improve simultaneous comparison on narrow screens |
| R02 | Expand raster text, edit or paste. Check dimensions and invalid cell position | T4 UI A grid | Improve dark status contrast while keeping immediate feedback |
| R03 | Expand derived row and column clues | T4 UI A clues, H clues | Keep optional verification out of the default view |
| R04 | Choose line or paired proof profile for plan | T4 UI H profile default, S paired | Keep explicit choice of stronger analysis |
| R05 | Calculate local offers from current or imported PNG | T4 UI A offer-run. S SVG refusal and no results | Keep verified alternatives without external work |
| R06 | Select a candidate thumbnail, inspect active text and revert to original grid | T4 UI A takeOffer, offer-reset | Keep trial changes reversible before F10 |
| P01 | Open KI-Auftrag, edit and save work folder or correct invalid path | T4 UI A codex-work-root-save | Keep explicit saved destination independent of stock |
| P02 | Choose reveal, background or grid and enter wish | T4 UI H ai-target, ai-wish | Keep scope narrow and task-specific |
| P03 | Generate and copy, check unpublished warning and bound links, return via B02/B03/R02 | T4 UI A ai-build. S manual copy fallback and missing selection | Keep explicit exchange and source warning |

### Motif information

| ID | Entry, state and purpose | Task and evidence | Disposition and reason |
| --- | --- | --- | --- |
| N01 | Toggle Motivinformationen and return to maintenance. Resolve a pending plan or dirty notes | T5 UI N notes-toggle, closeNotes | Improve handling of a discarded plan and the current ID |
| N02 | Choose target language or reload languages and notes | T6 UI N refresh, languages. S no languages, changing locale | Keep target status tied to current sources |
| N03 | Search name, category or ID and inspect count | T6 UI N matchesNote by ID. S other queries | Keep deterministic lookup for similar names |
| N04 | Filter German presence, draft, check, conflict, missing, unchecked and stale target together | T6 UI H n-present, n-filters visible. S combinations | Improve checkbox proximity to each label |
| N05 | Select result, read status, identity, current image and comparison cards | T6 UI N filter, open, show. S disabled faulty row | Keep suspended and hidden contexts legible |
| N06 | Download displayed image for manual handoff | T6 UI N n-download | Keep local pixels available when main differs |
| N07 | Edit German prose, kind and exception. Observe counts and disabled actions | T6 UI N update, draft. S mixed and fiction | Keep editorial checks near the text |
| N08 | Add or remove evidence, edit title, locator and claim | T6 UI N source, n-add | Keep per-claim support editable |
| N09 | Save private draft, or reset fields after confirmation | T5/T6 UI N change, n-save, n-reset | Keep restart safety separate from stock intake |
| N10 | Expand proposal panel, enter wish, create task and copy it | T6 UI N n-ai, n-request, n-copy | Keep image transfer and model use deliberate |
| N11 | Paste reply and compare proposal with predecessor and stock | T6 UI N n-reply, card. S malformed note reply | Keep proposal provenance visible |
| N12 | Correct and accept proposal into unreviewed draft, or reject it | T6 UI N n-save, n-discard | Keep acceptance separate from review |
| N13 | Undo last edit or withdraw local approval | T6 UI N n-discard | Keep predecessor available after mistakes |
| N14 | Confirm exact text, image and evidence for review. Recheck changed context | T6 UI N n-review, show. S decline review | Keep approval bound to the displayed revision |
| N15 | Preview intake and compare old and new pairs | T6 UI N n-preview. S identical result | Keep source-only changes inspectable |
| N16 | Confirm replacement if required, apply and inspect local queue | T6 UI N n-replace, n-apply | Improve placement of required confirmation |
| N17 | Jump to matching translation when source is active and edits saved | T5/T6 UI N n-translate, L openInfoTranslation. S dirty refusal | Keep precise handoff by key |

### Translations

| ID | Entry, state and purpose | Task and evidence | Disposition and reason |
| --- | --- | --- | --- |
| L01 | Open **Lokalisierung** without a puzzle, switch areas, return to tab input | T5/T7 workspace | Keep pending work visible |
| L02 | Choose language and refresh. Cancel, then clear marks explicitly | T7 tr-open | Distinguish public and private origin, prevent cross-revision marks |
| L03 | Create locale with own plural policy | T7 tr-create | Preserve the policy |
| L04 | Switch areas including menu and navigation | T7 tr-area | Preserve hidden marks and exceptions |
| L05 | Search key, German and target, intersect review filters | T7 tr-search, tr-state | Count matching, hidden and total marks |
| L06 | Expand context and inspect title files | T7 render, artwork | Separate text and artwork checks |
| L07 | Inspect retired entries | T7 tr-retired | Prevent accidental reuse |
| L08 | Edit all forms manually | T7 direct | Block missing or suspended German |
| L09 | Preview manual changes | T7 comparison | Compare public, private, suggestion and result |
| L10 | Mark all results, clear, make exceptions, include reviewed by warning | T7 tr-all, tr-none, tr-reviewed | Include off-page matches |
| L11 | Inspect full selection, exclusions, glossary and size | T7 tr-build | Confirm exact union before prompts |
| L12 | Copy individual prompts, deny clipboard | T7 exchange | Keep manual copy available |
| L13 | Paste mixed replies, retry errors and split oversized groups | T7 tr-reply | Preserve valid siblings |
| L14 | Correct and recheck | T7 review | Invalidate affected decisions |
| L15 | Accept or reject individually and together, set review separately | T7 review | Prospective status follows actual decision |
| L16 | Confirm manual replacement or unchanged stale rebind | T7 tr-protect | Bulk acceptance skips protected work |
| L17 | Save all waves together, conflict, reopen, compare and reuse | T7 tr-save, tr-archive | One private replacement or no conflict write |
| L18 | Cancel work or switch language, decline abandonment | T7 tr-cancel, mayReplace | Preserve input on cancellation |

### Stock and recovery

| ID | Entry, state and purpose | Task and evidence | Disposition and reason |
| --- | --- | --- | --- |
| Q01 | Expand unpublished entries and compare count, base and individual changes | T8 UI A renderStock | Keep the local queue distinct from main |
| Q02 | Refresh manually with open entries, automatically on clean start | T1/T8 UI A stockTask, stock-update. S offline failure | Keep replay tied to fresh input |
| Q03 | Inspect blocked replay, identify first conflict and pending suffix | T8 UI A renderStock, service plan | Improve distinction between conflict and untried entries |
| Q04 | Preview Verwerfen on an entry, review dependencies and import copies | T8 UI A drop.onclick | Keep impact visible before irreversible removal |
| Q05 | Cancel or Escape from preview, or confirm exact set and rebuild | T8 UI A drop-cancel, drop-confirm. S selection changed meanwhile | Keep safe default and revalidation |
| Q06 | Choose CLI or environment authentication for publication | T9 UI H stock-auth, service publish. S real authentication | Keep credential choice outside content |
| Q07 | Publish nonempty queue or cancel before starting. Empty queue disables action, an open journal blocks new plans | T1/T9 UI A stock-publish. S service plan during publication | Keep explicit integration consent |
| Q08 | Inspect failed checks or interrupted PR and resume via publication after restart | T9 UI A stock-last, publication wait_ci. S automatic conflict retry | Improve explanation of readback versus a new attempt |
| Q09 | Follow last successful PR link and inspect finish time | T9 UI A renderStock. S external navigation | Keep a verifiable completion reference |
| Q10 | Pending content journal blocks editing. Cancel or confirm bound recovery | T10 UI A recover, service recover route. S foreign-byte refusal | Keep recovery separate from publication retry |

## Limits for reuse

Source-only alternatives describe paths to revisit when changing them. They give no evidence of installed updates, real account access, native picker ergonomics, external navigation, unusual media and expired bindings, or recovery with foreign bytes. Repeat those paths before relying on them. The synthetic workload cannot establish everyday frequency, large-catalog timing or personal acceptance. Keep the private desk, translation draft, applied queue, publication journal and confirmed remote state separate in every comparison.
