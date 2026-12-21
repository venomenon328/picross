# PW and PE · decisions for production and maintenance

This is a proposal for [#1227](https://github.com/venomenon328/picross/issues/1227) under [UX-KONZEPT](https://github.com/venomenon328/picross/issues/1227#issuecomment-7820017997). The owner has set the three goals below. All solutions, contract changes and package cuts await selection. The two apps remain independent.

[Open the German design study](PW_PE_UX_CONCEPT.html) locally after downloading the original. Start with **Proben**. Try the same selection in Atelier and Studio, then PE and Lokalisierung. The top navigation switches exhibits. It does not propose switching applications inside the product. The fictional Wolkenwal, drawings, grid and strings are synthetic. Reload resets the study.

**Recommendation.** Fix the discarded plan first. Then make the scope of each action visible at the point of decision. Give both tools an attached language editor and keep all target languages in one PE workspace. Decide private transfer and public release separately before connecting them. No proposal here authorizes a production, translation or publication.

## Evidence and choices

Apply the [evaluation standard](https://github.com/venomenon328/picross/blob/e6c3b724bd0dcc4c6528b4b6ffea4ecb1b1b4eea/docs/tools/PW_PE_UX.md). PW references below point to [the PW matrix](PW_UX_TASKS.md), [trial at 3e64799e](https://github.com/venomenon328/picross/pull/1231) and [review](https://github.com/venomenon328/picross/pull/1231#issuecomment-7818571174). PE references point to [the PE matrix](PE_UX_TASKS.md), [trial at 42f57153](https://github.com/venomenon328/picross/pull/1234) and [review](https://github.com/venomenon328/picross/pull/1234#issuecomment-7819647887). Against [the concept base](https://github.com/venomenon328/picross/commit/5e54149b9e60530802790cdcc2850fb74231d37e), neither tool directory changed since its trial. Each app contract gained its matrix link. The reset in PW open, the access default in workflow.js, PE notes calling leave with a plan, clean without a detail reload and filter/index grouping still explain the relevant paths. Use the matrices' UI versus source-only distinctions. Prior reviews cover only their audits.

The first column ties each observation or gap to its task. P0 risks a wrong write, P1 protects decisions, work or recovery, P2 removes repeated effort or improves comprehension, P3 can wait for usage evidence. Effort S is local, M spans views or states, L crosses contracts. Frequency in daily work is unknown. Repetition means repeated in the recorded task only. The recommendation column includes the benefit. The next column names the cost or risk and prerequisite. For each row the owner can mark **I** implement, **D** defer or **R** reject in #1227. For fixed goals these choices apply to a solution only. Record an alternative if declining it.

### PW audit options

| Task and problem | Recommendation | Priority, effort · risk / needs | Acceptance | I / D / R |
|---|---|---|---|---|
| PW01 T4 · B stays pressed while resume omits it | Show fields in and out beside the action to avoid a mistaken approval | P1 M · drift / derive both from actual order | B, 17 and Stern match each route before action and on receipt | □ □ □ |
| PW02 T2 · same source clears intent | Ignore identical opens and list losses on real change to save re-entry | P1 M · stale consent / full source identity | Same and cancel retain B and Stern, new bytes inherit neither | □ □ □ |
| PW03 T5 · 503 leaves waiting beside error | Replace obsolete status with one unknown outcome to prevent duplicate work | P1 M · indefinite wait / receipt query | Unknown before poll, one resolved state, no second start | □ □ □ |
| PW04 T8 · fresh env differs from CLI contract | Prefer CLI to match the guide and PE. Alternative is document env, avoiding a changed first run. Default choice **CLI □ env □** | P1 S · unexpected account / owner decision | Fresh profile matches choice, both saved options survive restart without fallback | □ □ □ |
| PW05 T7 · H-01 cuts off SHA | Wrap full hash under its draft for verification | P2 S · taller cards / card CSS | Read all 64 characters at both sizes in both themes | □ □ □ |
| PW06 T4 · copy far below B | Place order adjacent with keyboard return for repeated comparison | P2 M · focus jump / PW01 and layout | From B at most one activation to order, no search scroll, return to B | □ □ □ |
| PW07 T3 · filename survives an empty picker | Separate remembered name, available bytes and chat attachment to avoid a missing file | P2 S · false upload promise / file permissions | Reload exposes all three facts before preview | □ □ □ |
| PW08 T8 · two switches for one preference | Use one labelled scope at final action to remove ambiguity | P3 M · less discoverable earlier / PW01 | Both scopes match preview, copy and local button across reload | □ □ □ |
| PW09 T3/T6 · no undo after local loss or replacement (gap) | Offer one session undo so accidental loss is reversible | P2 M · private residue / exact draft binding | Restore B07, E12 and E13 text and evidence once on same source only, no write | □ □ □ |
| PW10 T3 · mono clears palette count (gap) | Defer optional restore until need is confirmed. Saves retyping on reversal | P3 S · old values / grid validation | Colour 3 → mono without count → offer 3 explicitly, no retyping | □ □ □ |

### PE audit options

| Task and problem | Recommendation | Priority, effort · risk / needs | Acceptance | I / D / R |
|---|---|---|---|---|
| PE01 T5 · discarded “Vor Plan” appears saved twice | Reload confirmed detail on discard to prevent accidental replanning | P0 M · loss of other input / shared exit guard | Cancel keeps name and plan. Confirm leaves zero discarded values in view and next plan | □ □ □ |
| PE02 T4 · missing reveal delta, both uploads still pending after apply | Compare every changed asset and reconcile notices to make review trustworthy | P1 M · false no-op / plan and readback | M3 shows both images and grid, untouched bytes before apply, zero stale notices after | □ □ □ |
| PE03 T8/T9 · waiting suffix looks conflicted, resume promises creation | Show first failure and journal-specific action to avoid duplicate writes | P1 M · false certainty / applied prefix and PR identity | One conflict, three waiting. M5 names existing PR and unknown outcome, exactly one merge | □ □ □ |
| PE04 T3/T4/T7 · hidden or English errors, bad file marks dirty | Localize errors at their field and stage only valid bytes to shorten repair | P2 M · lost diagnostic / job stage and valid input state | Replacement, 1×1 file and reply errors readable at 960×680 without closing. Bad file alone causes no discard | □ □ □ |
| PE05 T2 · BODY focus twice, filtered detail remains | Restore valid focus and label off-list detail to continue series | P2 S · unintended selection / virtual rows | M2 needs no manual refocus or repeated filter, opens correct second ID | □ □ □ |
| PE06 T4/T6 · dark status 2.47:1, distant confirmation | Pair each box with its words and use theme tokens for legibility | P2 S · theme regression / shared styles | Status and secondary labels ≥4.5:1 and boxes adjacent at all four settings | □ □ □ |
| PE07 T7 · source unclear and unchecked arrow despite check | Show baseline, saved and prospective status separately for reliable review | P2 M · premature success / target revision and decision | Public to private transition visible, prospective status tracks review until save | □ □ □ |
| PE08 T2/T5 · ID search fails, notes need reselection | Exact ID lookup and attached editor to avoid homonyms | P2 M · overwritten input / PE01, stable ID | One exact hit, hidden 01 opens directly, cancel preserves work | □ □ □ |
| PE09 T7 · stale preview forces external salvage | Keep old corrections alongside fresh source for deliberate reuse | P1 M · silent rebind / version and protection checks | No retyping, no automatic application, fresh preview and decision | □ □ □ |

### Owner goals and proposed solutions

| Goal and gap | Recommendation and alternative | Priority, effort · risk / needs | Acceptance | I / D / R |
|---|---|---|---|---|
| UX-VIS · both apps, T4 comparison below fold | A Atelier □ for larger concurrent images, or B Studio □ for a stable order column | P2 M · smaller previews / PW06, PE06 | Compare A/B on identical data. Owner judges visual quality, both sizes and themes pass the layout checks below | □ □ □ |
| UX-DEEN · PW T3–8, PE T5–7 lack paired access | Attached parallel editor □ for fast comparison or full-width paired page □ for long copy | P1 L · conflicting copies / D1–D3 below | Reach both fields in one action throughout, survive cancelled switches and restart of saved work, DE can finish alone | □ □ □ |
| UX-LOK · PE T7 filter groups cannot express exceptions | Persistent selection in table □ or separate selection drawer □. Prefer table for count visibility | P1 L · unintended disclosure / PE07, PE09, D4 | Reproduce exact 2 + 1 and recovery trial below with no leaked or silently accepted key | □ □ □ |

### Function accounting

Ranges are inclusive within their own matrix. **Keep** preserves action, meaning, validation and the row's rationale, even where appearance changes. **Change** affects interaction only as indicated. **Decide** isolates the one contradictory default. No action is retired. New capabilities above have no fictitious baseline ID.

| App | Keep | Change | Decide |
|---|---|---|---|
| PW | L01–L22, N01–N03, N05, N07, N10–N11, N13–N16 | N04, N06, N08–N09 (PW02), N12 (PW08) | |
| PW | B01–B03, B05–B06, B08–B11, B13–B18, B20 | B04 (PW07), B07 (PW09), B12 (PW10), B19 (PW01) | |
| PW | C01–C08, C10–C11, C13–C15, O03–O13, O15 | C09 (PW06), C12 (PW05), O01–O02, O14 (PW01) | |
| PW | E02–E11, E14–E16, R01–R02, R04–R09 | E01 (UX-DEEN), E12–E13 (PW09), R03 (PW03) | |
| PW | F01–F02, F03a, F03b, F06–F13, X01–X08 | F04 (PW08) | F05 (PW04) |
| PE | D01–D09, S02–S04, S06 | S01 (UX-VIS), S05 (PE04) | |
| PE | F02–F03, F06–F09, F11, C01–C04 | F01 (PE08), F04–F05 (PE05), F10, F12 (PE02), F13 (PE01), C05 (PE04) | |
| PE | B01–B03, B05, R03–R06, P01–P03 | B04 (PE04), R01–R02 (PE06, UX-VIS) | |
| PE | N02–N03, N05–N15, N17 | N01 (PE01, PE08), N04, N16 (PE06) | |
| PE | L03, L06–L07, L16, L18 | L01, L04–L05, L08–L12, L14–L15 (UX-LOK, UX-DEEN), L02 (PE07), L13 (PE04), L17 (PE09) | |
| PE | Q01–Q02, Q04–Q07, Q09–Q10 | Q03, Q08 (PE03) | |

**Protective routes.** Keep native setup, collision retry or explicit new port, update consent and skip until takeover, reopen tab and orderly stop in each launcher. Closing a tab leaves the service running. PW keeps System, Light and Dark, Drive and order settings. PE keeps its saved theme and Codex folder. Show mode and endpoint in the header with full path on demand. A stale session link still requires confirmation. Incompatible stock leads to migration guidance, never an editor migration.

- PW → Versionen & Quellen → select exact remote → Produktion entfernen → inspect ref, revisions, SHA, worktrees, main and PRs. Block unknown or unsafe results. Type the exact branch (no paste/drop), Escape cancels before execution. Verify remote absence, then separately opt in to local ref preview, recheck and type again. Never remove a checkout. Keep completion remnants accessible via Abschlussnachbereitung → Protokoll → Fortsetzen.
- PE → Bestand → Pflegeliste → Verwerfen → dependency preview including imports → cancel by default or confirm the exact set. PE → Kategorien → delete only empty or explicitly reassign all. PE → Start → Wiederherstellung handles the content journal alone. PE → Texte → Verlauf restores earlier edits or withdraws review. Lokalisierung → Details retains retired texts, key context and independent artwork checks.

## Interaction and visual decisions

Show the motif and stable identity above work, source and freshness beside it, and current phase or stock position underneath. Keep one primary effect near the selection. Place the back path beside the active task, return from detail to its trigger with Escape, and restore list position, filters and active item by ID. A five-step indicator conveys progress only. The stage selector in the study is a test control.

| Visible label | Evidence required | Safe next action |
|---|---|---|
| Eingabe / Vorgemerkt | Field or choice in this tab, including unsent approvals | Compare or revert. Warn before reload or exit |
| Privat gespeichert | Acknowledged persistent draft with owner and revision | Reopen that draft, compare with current source |
| Geprüft | State what passed, e.g. technical plan vs exact human review | Inspect delta. Editing invalidates dependent decisions |
| Lokal übernommen | Actual writer readback, queue position for managed PE | Inspect queue. PW instead distinguishes bound receipt from published working branch |
| Extern bestätigt | Verified branch or PR or main, named separately | Link the evidence and show any pending cleanup |

| Event | Preserve | Action and focus |
|---|---|---|
| Waiting | Active view, edits, operation ID and last confirmation | Show real stage and elapsed time, disable duplicate start. Keep focus on status or current accessible control, announce changes without stealing typing focus |
| Cancel | Intact fields, plans and prior choices until confirmed | Focus safe cancel first. Return to trigger. For sent work request cancellation only in supported phases and await readback |
| Conflict | Old bytes, private drafts, unsent input and journal | Stop dependent writes. Focus first divergence and compare both versions before any new decision |
| Unknown response | Original request, scope and last proven result | Replace obsolete success or waiting text. Focus readback. Never infer rollback or resend |
| Restart | Durable drafts, receipts and journals, no guarantee for tab-only text | Reopen original state. Focus pending recovery first, otherwise next valid item. Verify binding before resuming |

Use labelled buttons, native keyboard controls and a high-contrast offset focus ring. Tab follows reading order. Enter or Space activates the focused choice, arrows move list focus separately. Keep manual select-and-copy fallback and a file picker alongside drop. A check, word or border supplements each colour cue. Put German errors inside the active dialog next to their cause, retain technical detail separately and focus the first invalid field. Reflow long paths and hashes. Never cover an error with a fixed footer.

**A · Atelier.** Serif motif title, sans controls, compact monospace identity, cool green selection, amber problems, quiet dark slate or pale canvas. Three equal images share a horizon. Read choice and action vertically. **B · Studio.** Bold sans title, warm accent, square contact sheet rows and a separate order column. The same names, images, finding, action and executor remain available. B shortens the lateral move to the order but makes shape comparison harder at 960. Continue A into PE with the horizontal pair reserved for image and grid, or for full DE and EN. Preserve artwork colours, aspect and paper across themes. Open proofs, source history, original zoom and diagnostics on demand. Keep a long virtual list scrollable independently so the selected detail stays put. Permit pan only inside magnified originals or grids, vertical scrolling in long forms, text fields and return lists to retain full text and native focus access. No horizontal page scroll at either required size. Check normal and status text at ≥4.5:1.

## Walkthroughs and later comparison

These baselines are single automated Windows runs, including driver work, excluding human reading and external work. Use the same starts, endpoints, fixtures, viewport, 100% scale, theme and substitutions from the linked protocols when testing the products later. Count each activation, committed selection, navigation key or field entry once. Report scroll, extra focus, switches, retries, errors, elapsed and external waits separately. The study demonstrates paths with local state. Neither it nor the prior timings establish any product improvement.

### PW

Keep [PW](PRODUCTION_WORKSPACE.md) authority, including original bytes, snapshot checks and distinct order routes.

| Task and baseline | Proposed path, trade-off and later test |
|---|---|
| T1 save setup to list 1 action / 1 switch, 2279 ms | Retain launcher. Repeat isolated startup, browser reopen and drain. No new setup step |
| T2 job to B 1/0, 31 or 29 ms | Birne → Apfel. Search keeps B, Stern and 17 even on failure. Mark stale and block dispatch. Match job, revision, commit, source and original bindings on reopen. Same source keeps intent even when made explicit for removal. A real switch adds a loss decision. Cancel restores focus and all fields. Confirm resets ordinary intents, never editorial inputs bound to old bytes. Test delayed old images and no inherited approval |
| T3 no timed path | Start local brief, correct width 51, set colour 3, attach reference. Reload shows remembered name and any required re-selection and attachment. Exercise withdrawal per axis and undo within the same tab. No false receipt |
| T4 B to copy 5/0, 125 or 138 ms, page 944→2704 or 929→2288 px | In A, enlarge B → 200% → Escape → mark B → simulate copy. Five actions, no page scroll or app change, C finding visible. Product target ≤5 with real copy. Compare C's permitted handling against blocked prerequisites. Correction A focuses wish and requests a successor only. Reassessment B retains creative input locally and evaluates unchanged bytes only |
| T4 resume from open preview 2/0, 63 ms | Switch mode then copy. Compare before activation against the route table below. Preserve suppressed fields on return. No extra confirmation for ordinary copy |
| T5 restart to receipt 1130 ms, re-copy 348 ms, 1 start + 1 copy / 1 switch | Reopen existing receipt, re-copy exactly once without a new intake. Lost cancel response → unknown → poll. Paused publication permits source check and resume of that receipt only. Confirmed import with cleanup pending → continue cleanup. Compare unmatched successor, explicitly resolve open edits before loading. Test one acknowledgement |
| T6 no timed path | Edit text and evidence, change job and revision, cancel transfer, compare and confirm against fresh content or discard. Keep old input on conflict. Choose M and second of two corridors, verify index 2 before raster request. Extra comparison costs a decision only on changed source |
| T7 no timed path, SHA clipped by about 156/15 px | Inspect D's H-01 and wrapped binding. Focus reason for frame exception. Compare original and crop 7×6→6×6, separate lower limit request 7→6 from exception. Choose certified R and send context in step 4. No silent choice of review draft |
| T8 no timed path | Compare none, standard and H, reopen gallery. Show B/R/H and full DE approval with remaining scope. Draft ends at PR. Conditional integration checks CI before squash and retirement. Missing CI → focus log and safe diagnosis, continue only original scope after fresh checks. Already registered → finish only remaining Git work. Main confirmed with remnant → retry cleanup, then disappear. Test both scopes and PW04 across restart |
| T9 no timed path | Repeat exact typing and cancellation with zero submissions. Test destructive confirmation only against isolated synthetic remote |

| Reveal review with B, changed width 17 and extra wish Stern | Included | Held back and effect |
|---|---|---|
| Codex continue | Step 2, B, 17, Stern | Copy is inert. Sending declares B |
| Codex resume | Step 1, 17 | B, finding decisions and Stern stay local. No approval |
| ChatGPT continue | Step 2, B, 17, Stern | Start binds choice and opens intake before copying. No automatic chat send |
| ChatGPT resume | Step 1, grid change 17 | No B, finding decisions or Stern. Bind intake or re-copy existing receipt, never issue a second start |

Use the same derivation for effect summary and actual payload, including executor changes. Do not construct executable intake text before binding. Show the clipboard fallback even after a successful binding. Changing scope for a new job cannot rewrite a paused one.

### PE

Follow [PE](PUZZLE_EDITOR.md) for all writer, evidence, replay and journal boundaries. Timing pairs below are elapsed / controlled waiting in ms.

| Task and baseline | Proposed path, trade-off and later test |
|---|---|
| T1 M1 1/1, 1980/1980 cold, 681 warm | Keep mode, port collision choice, saved theme, reconnect and drain. Repeat with zero added setup prompts |
| T2 M2 16/0, 1468/1225, two extra focus restores and 120 px page movement | Filter, sort, open 01, rename, recategorize and hide. Check then apply, preserve order and label off-list detail. Focus nearest valid row without opening it. Enter on 02, rename and apply. Target ≤16, no refocusing or repeat filters. Compact pair costs list width |
| T3 no timed path | Create, rename, delete occupied category. Missing replacement → error inside dialog. Select target, confirm, inspect affected IDs, cancel then repeat. Test complete reassignment with one change |
| T4 M3 8/0, 1111/910, editor overflow 2356/1093 px with offers | Compare full paper and grid together at fit. Show palette, zoom, derived clues and numeric input on demand. Invalid cell focuses row and column, no false canvas. Try PNG offer, revert, paste reply and check. Show reveal, background, both profiles, proof and one-ID reset warning, apply and reload. Target ≤8 on matched route. Opening secondary detail may add one action. Keep manual KI link warning about local changes |
| T5 no timed path, discarded value reproduced twice | Execute PE01 below from both exits. Zero reintroduced values. Confirmed discard costs a detail read |
| T6 M4 private DE edit to EN save 12/1, 2751/2443 | Open same hidden ID, compare proposal and evidence, undo or withdraw, review and apply, then edit EN inline. Target zero area changes, ≤12 actions on corresponding route. Replacing the pair still requires its own confirmation. Replace reveal and verify suspension |
| T7 no timed path | Open English before choosing a puzzle. Test first private save, another language, invalid forms, protected replacement and stale preview. Free selection adds choice and full-set confirmation over indexed groups. Require exact keys and no retyping after conflict |
| T8 no timed path | Unrelated update replays 9/9. Preview removal 4/7/8/9 including import copies. Cancel keeps all. Confirm fresh selection, then competing change stops at 1/5. Show 2 as first conflict and 3–5 waiting. Lock edits. Drop 2 and its dependent image/grid only after preview. Rebuild 3/3, retain private drafts |
| T9 M5 lost result to readback 5/2, 3000/942 | Cancel before publish leaves no operation. Failed checks keep PR and queue. After lost merge response restart, show existing PR, confirm continuation, read actual outcome, compare merged bytes then finish. Target ≤5, one merge. If still unknown stay locked |
| T10 no timed path | Interrupt after target replacement. Cancel preserves content journal. Confirm recovery only against bound bytes, restore and reopen. Foreign bytes block. Never infer a publication retry |

**PE01 critical trace.** Start on Segel 01. Enter “Vor Plan”, check, open Motivinformationen or Lokalisierung. Cancel keeps field, uploads and still-valid plan. Confirm invalidates the plan and uploads, drops the entire discarded form including cached values and stale callbacks, then reads catalog and detail afresh for 01. Until readback succeeds show “Stand wird geprüft”, disable planning and do not claim a save. On failure focus retry with stale controls inaccessible. On return show Segel 01. A fresh check must have no rename. Repeat from row change and reload. With raw fields and no plan, preserve tab input by original ID across area changes and label it unsaved. On actual tab exit warn first. Never discard an independent note or translation with a maintenance plan.

## DE and EN at one motif

[Language decisions #1166](https://github.com/venomenon328/picross/issues/1166) and [editorial decisions #1179](https://github.com/venomenon328/picross/issues/1179) apply together. Today's [German review](MOTIF_INFO.md) and [model](I18N_MODEL.md) govern distinct approvals. Today PW supplies German copy, PE maintains registered content, and private PE language drafts are separate. The following cross-app bridge is a proposal. No wire or storage format is introduced here.

**Walk one example.** Keep “DE / EN · Texte” adjacent to the current identity. Use the same comparison throughout, with source, origin, unsaved marker, review status and next action per field. Reopen to the same selection and caret. Provide complete prose and expandable evidence. The German name is distinct from the motif brief.

| Point | German authority and permitted edit | English and restart |
|---|---|---|
| Briefing · local draft W7 | Owner drafts name Wolkenwal and fictional prose separately from creative wishes. No registered key or review yet | Private PW input “Cloud whale” and two paragraphs under the same local draft handle. Save explicitly and reopen W7 in the same profile. No stable-key exchange yet |
| 1 · first bound order | Bind W7 once to the confirmed production ID `pz-wolkenwal` using the matching order and receipt. Compare the first working record, never match names. Missing or ambiguous ID leaves W7 private | Show old text and actual German. Confirm mapping before carrying suggestions. Reopen receipt and private work by ID plus source revision. A different ID starts empty |
| 2 · chosen image B | Current working record leads. Compare subject and image, edit DE prose, kind, exception and claim evidence through PW save, wait for working-branch confirmation. Request a bound correction for a locked name | Private name and note suggestions track independent DE versions. Optional manual job only for this ID. Reopen same work revision and compare any successor |
| 3 and 4 · raster and context | Keep unchanged text, evidence and approvals. An open German correction stays bound to its old source. Compare and confirm transfer or cancel. With a locked source inspect only and resume the original operation | Keep private EN input through switches and no-background choice. Mark unavailable German separately. No EN prerequisite |
| 5 · final | Show complete German name, note, chosen image, category and evidence in the existing final decision. Require current editorial approval even on copy path. Changed German requires a fresh decision. No sixth step | Offer a separate private handoff. Missing, stale, refused or interrupted EN never gates German integration or retirement |
| Registered and on main | PW registered view read-only, then hidden from active list. PE reads `content/puzzles/pz-wolkenwal.json`. Owner edits name through metadata plan and note via private desk, explicit review and pair intake | Reopen PE stock by ID including hidden records. Both attached view and Lokalisierung use exactly `puzzle.pz-wolkenwal.name` and `puzzle.pz-wolkenwal.info` in the same PE draft. PW transfer becomes comparison material only |

German factual and mixed material needs actual title, locator and supported claim per source. Keep exceptions and history internally. Check the real reveal, name, category, full prose, facts and prior proposal. A proposal remains provisional, adoption creates an unreviewed edit. In PE reopen the same private motif desk after restart. Review the exact revision, compare full before/after pairs including evidence, explicitly confirm replacement and apply. Only readback creates a local stock fact. A queue entry still awaits publication. A suspended or missing German text keeps its old pair for inspection and disables target editing and dispatch for that key. Other keys stay usable.

### Contract decisions before implementation

| Choice | Recommended change and cost | Alternative and acceptance | I / D / R |
|---|---|---|---|
| D1 · PW private staging | Permit restart-safe private editorial suggestions outside Git under PW state, keyed by local draft then verified production identity. Requires lifecycle and privacy rules. PW-B remains the sole production authority | Explicit owner-managed private export instead. Test restart before and after mapping, no transfer by title and no EN in production orders | □ □ □ |
| D2 · handoff | Separate owner-initiated export and PE comparison under the existing target model, with source and old target bindings. Retain private original until verified intake. Extra comparison protects parallel work | Manual per-field transfer through the same preview if shared intake is declined. Require cancellation, crash and duplicate-import tests | □ □ □ |
| D3 · public release | Separate reviewed language change with named keys and selected baseline. Prefer dedicated PR for an inspectable diff, accepting another review cycle | Owner can bundle approved rows in another explicit language PR. Verify target and projections, zero queue side effects | □ □ □ |
| D4 · PE selection and replies | Add a checked exact-key selection and coordinated preview across groups. More server state and validation | Stage groups serially in one private review session with final reconciliation. Require identical set, protection and conflict tests | □ □ □ |

**One writer per state.** Before registration PW holds only suggestions for English. After registration the PE service alone writes private translations. Open the public English baseline only when there is no private draft. First save creates a private copy under `catalog-translations/draft-en.json`. An older partial draft wins as a whole, with gaps visible. No merge on open. Share the same pending edit by locale, key and source across both PE entry points. A different pending version opens a comparison. Never edit a hidden second copy. Only saved drafts survive restart. Browser and app exit warn for unsaved work.

**Transfer and conflict examples.**

1. Select the two PW suggestions for the confirmed ID. Compare against freshly extracted registered German, original target or known absence, current private target and incoming text. Show each origin. If old baseline is unknown, require explicit reconciliation. New or corrected work is unchecked. An AI request uses only this motif's eligible German keys, context and hints, never evidence or other marked rows. Return via the same preview and protection as central editing.
2. Rename Wolkenwal to Abendwal. Keep “Cloud whale” stale under the same ID. Recheck German editorial context before using the note again. A new approved German paragraph makes only the note translation stale when the name stays unchanged. A new reveal suspends the German pair until re-reviewed. Retain EN while suspended. Identical reactivated prose can match its original version. Evidence-only changes require German approval but leave unchanged target versions intact.
3. PE has edited “Sky whale” meanwhile. Show it against “Cloud whale” and the common baseline. Do not auto-replace, especially reviewed handwork. A changed revision invalidates the preview. Keep both versions, explicitly choose, preview again, recheck and save. Cancellation writes nothing. After an interrupted import reopen the same private file, compare old/new digests, treat a proven completed intake as done and retry only a proven unchanged one. Unknown bytes stop. No dependency on an already removed PW branch.
4. For release select current, explicitly reviewed rows. Re-read German, public target and intended private versions against fresh main. Resolve concurrent public or private changes per key, preserve unrelated and retired rows, validate the entire result, then propose only authorized deltas in `content/i18n/en.json`. Regenerate affected bundled name resources. Info is built only in the isolated game. Check projection, coverage, fallback, title originals where relevant, and packed bytes before separate authorized integration and readback. Keep earned access and German fallback. No automatic language activation or game display change. No translation enters PE stock replay, German publication or its merge permission.

## Localization without a puzzle

Keep [offline editing](I18N_EDIT.md) and [PE translation ownership](PUZZLE_EDITOR.md#translation-workspace). The current PE request uses filters and an index. Recomputing a filtered group cannot express arbitrary exceptions. D4 changes the selection contract, preserving the existing exchange checks. Keep manual editing available independently of any AI job.

1. Choose or create a target language with its own plural policy, including English. Intersect search across source, key and target with area and review filters. Include names, notes, categories, catalogue, menus and navigation, settings, language choice, web, play, account and sync, help and illustrated titles. Show missing, stale, unchecked, missing German and artwork independently. Inspect retired rows separately. A title review cannot verify its drawing.
2. One checkbox per key, all plural forms together. Select or remove every eligible match across the result, independent of virtualization. Keep exceptions and hidden choices on filter changes. Default bulk selection excludes reviewed work. Permit explicit inclusion with a warning. Show selected among visible matches, selected overall and hidden count. On locale, policy, stock or source change, pause and identify the old set. Cancel the switch or clear active marks explicitly. Never apply old marks to a fresh revision. Keep old corrections for comparison.
3. Before generating anything, show **all** selected keys, including hidden ones, with source, target, context, protection and exclusions. Resolve ineligible choices explicitly. Freeze only the confirmed set on the service, bound to session, stock generation and base, full source and draft revision, locale, policy, exact German versions and each prior target including absence. Reject duplicate, unknown, missing-source or retired keys and stale revisions. Use the actual inventory, never browser-supplied source text. Sort once by stable key. Verify the disjoint union of groups equals the confirmed set before enabling copy.
4. Greedily pack whole rows within the chosen size (1–100, default 10), measuring UTF-8 bytes including template, instructions, context, hints, variables, exact forms and optional glossary. Respect 16 MiB per exchange document and target, the PE 256 KiB POST limit including JSON escaping and wrapper, and the 16 MiB + 1024 byte private envelope. Check actual requests as well as estimates. Reduce group size before translation, stop on a single oversized item. An unexpectedly oversized reply needs smaller reissued groups, never truncation. Limit live jobs to 16. For larger sets, stage validated results in bounded waves under the same frozen revision, invalidate replaced job IDs and reconcile the entire set before one save. Set a reviewed memory bound in D4 and refuse excess before copying.
5. Give each group its own local job ID and reply template. Copy only its prompt, no previous translation, paths, evidence, account data, private decisions or unselected rows. Check free text for private content. Manual transfer only. Collect responses by job regardless of arrival order. Validate each original independently, rejecting duplicate JSON fields, repeated or unknown jobs, wrong locale or version, missing, duplicate or extra keys and invalid strings. Require placeholders exactly once per form, correct selector and complete target form set. Braces in literal names stay literal. Never fill gaps from another answer.
6. Keep invalid returns isolated and all valid siblings staged. Compare full German, prior target, suggestion, corrected result, changed forms, origin and prospective status. A correction invalidates the affected preview and decisions. Rebuild against the original response. Corrected suggestions become manual, identical text keeps provenance. Permit individual or bulk acceptance and rejection, require a decision per row. Bulk acceptance skips protected work. Require separate confirmation per reviewed manual replacement or unchanged stale rebind. Review is an independent action on that exact result.
7. Rebuild previews and verify fresh whole-draft revision, per-key baselines and decision bindings under the service lock. Apply the whole reconciled result privately in one atomic replacement, preserving rejected, unrelated and retired entries. Read back before reporting saved. Any conflict stops the write. Compare retained corrections with fresh source, rebuild selection and decide again. A lost reply requires reopen. Service restart invalidates live jobs, so warn before abandoning unsaved work. Never promise recovery of unsaved tab text across restart.

### Rehearsal

Open **Lokalisierung** directly after reload. Under Englisch → Motivnamen → Fehlt select all three, uncheck Mondfuchs, switch to Menü & Navigation and add Zurück zur Auswahl. Expect one marked in view, three total, two hidden. Check the full selection and confirm size two.

| Group | Only these keys |
|---|---|
| 1 | `puzzle.pz-sonnenrochen.name`, `puzzle.pz-wolkenwal.name` |
| 2 | `ui.options.back` |

No `puzzle.pz-mondfuchs.name`. Use **Fehlerhafte Antwort testen**, retry, edit one result and preview again. Try both bulk decisions and an individual override. Trigger **Quelle geändert**. Saving must be blocked and the correction still visible on reopening Rücklauf. Archive it for comparison before rebuilding. Under Alle → Deutsch fehlt the note is disabled. Under Geprüft edit Nebelmotte and preview. Saving stays disabled until separate confirmation. Repeat from a fresh page with valid responses and see the private result in the paired PE editor. Switch language with pending marks and check the new selection is empty.

**Stale translation.** Reload the study. In PE rename Abendfalke to Nachtfalke, check and apply locally. In Lokalisierung select only Nachtfalke under Englisch → Motivnamen → Veraltet. Load the sample reply. **Alle annehmen** must leave “Evening falcon” open. Individual acceptance needs separate confirmation even with **Geprüft** selected. Change the result to “Night falcon” and preview again. Bulk acceptance now applies. Restore “Evening falcon” and preview again. Confirm that protection returns and rejection preserves **Veraltet**.

**Study boundary.** Only the local controls, in-memory examples, example grouping and displayed decisions are interactive. The two stock examples and final states are independent snapshots. Dialogs summarize secondary routes. The two example locales illustrate switching, the sample plural field uses a separator, and sample prompts and scripted errors illustrate scope and recovery. No real job parser, digest, byte validation, source migration, storage, clipboard write, network, editorial approval, solver or publication runs. The dedicated study controls exercise these states without mutating either app. The written contract decisions above govern future implementation.

## Proposed delivery order

Record selection, dependencies and any declined alternatives per ID in #1227 before ordering product work. Do not silently include a deferred dependency. Re-cut affected items if a prerequisite is rejected.

| Independently reviewable slice | Depends on | Later check |
|---|---|---|
| UX-PE 1 · PE01 | Existing detail readback | T5 cancellation, confirmed discard, late reply, failed read and next plan |
| UX-PW 1 · PW01–PW04 | PW04 choice separately | T2/T4/T5/T8, both executors and fresh/saved profiles |
| UX-PE 2 · PE02–PE04 | PE01 | T3/T4/T7–T10 actual plan, replay, error placement and journal recovery |
| UX-PW 2 · PW05–PW08 | UX-VIS choice, PW01 | T3/T4/T7/T8 compact comparison, original zoom and scope |
| UX-PE 3 · PE05–PE06, PE08 | UX-VIS choice, PE01 | T2/T4/T5/T6 focus, contrast and same-ID routes |
| UX-PW 3 · PW09 and PW10 separately optional | PW02, session retention choice | T3/T6 undo isolation and palette reversal |
| Shared localization 1 · PE07, PE09, D4 | Target revision and policy decisions | T7 exact grouping, byte limits, stale corrections and concurrency |
| UX-PE 4 · UX-LOK | Shared localization 1 | Full selection rehearsal, large waves and protected manual path |
| UX-PW 4 · UX-DEEN production | D1 and existing German gate | Brief through step 5 with and without EN, restart and locked source |
| UX-PE 5 · UX-DEEN stock and intake | PE08, shared editing, D2, PW staging for transfer | T5–T7 same target from both views, parallel change and interrupted transfer |
| Shared localization 2 · D3 | Explicit release choice, checked rows | Concurrent target change, review, projection and fallback outside queue |

Each selected slice needs its own affected contracts, focused test plan and matched product trials. **A-UX-01** is the independent K01–K06 review of this versioned concept and original HTML before concept merge. Visual preference and measure selection belong to the owner. **UX-ABNAHME** repeats each selected task before and after on equivalent setups, explains regressions and missing comparisons, then records the owner's personal walkthrough and remaining disadvantages or explicit waivers. Keep #1227 open through that decision and delivery process.
