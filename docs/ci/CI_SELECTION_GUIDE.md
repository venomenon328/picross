# Selecting Package CI checks

Use this worksheet to write and review the [branch plan](CI_WORKFLOW_V2.md#package-plan). It maps risks to available checks. The [runner](../../tools/ci_modular.py) owns selection and execution. Group contracts own assertions and allowed gaps.

## Decide from the event

1. List changed guarantees from the actual diff. Trace callers, generated outputs, shared fixtures and readers. Include removal of a guard even if no replacement file exists. For each guarantee name the cheapest check that can fail on the suspected defect.
2. Take the union of the rows below. Keep the whole group for any unique required assertion. Collapse duplicates, including the Player supplied by export. Record the reason in `purpose`, deliberate gaps, consequences and separate evidence in `omitted`. Record test lifecycle and core changes independently. A declaration does not execute a test.
3. Derive the build separately. Inspect both old and new paths and modes, including deletions and moves across boundaries. Apply [build-free changes](CI_WORKFLOW_V2.md#build-free-changes) to the entire diff. Recheck the actual parts and their results against the event. An unresolved dependency stays visible and covered conservatively until resolved.

| Route and source | Smallest execution and enforced constraints | What remains to decide |
| --- | --- | --- |
| PR · `load_plan`, `validate_package` | Fresh plan at H, identical in M. B → M drives obligations. Resolution request subtree changes force `tools.plan_web.data`. Special maintenance and first integration have closed rules. | Other official planning edits also require the data module by policy. Path maps do not automatically select runtime coverage. Review each shared consumer. |
| Main push · `load_plan` | Before → pushed checkout, no inherited modules or evidence. Missing/zero before falls back to head, empty diff builds. | A green push cannot establish PR feature coverage. |
| Package dispatch · [workflow](../../.github/workflows/ci-modular.yml) | Exact comma-separated modules or none, explicit Windows build even for none. Separate attachment route reads the requested job file without the matrix. | Branch evidence only. Attachment delivery tests no behavior. |
| Manual [diagnosis](CI_A_SELECTION.md) | Dispatch diff plus explicit scope, use auto for the path baseline. Selected native and production groups use their respective inputs below. Inspect expanded selection including exports. | No Package gate. For a specific nonbrowser group prefer explicit Package selection. |
| [Chromium](CI_B_BROWSER_GROUPS.md) | Only explicit browser scope. Regular start needs regular web, catalog/input/completion/persistence add a synthetic test export for the affected interaction. Short/all combine those cases. Export compatibility adds a second revision to regular and test builds in its own profile. | Omit for offline logic. Node cannot prove IndexedDB restart or a real close. No automatic Windows request from browser scope alone. |
| [Book lifecycle](../../tools/book_lifecycle.py) | Explicit local diagnosis for real-time navigation, capture or save races with isolated fixtures and its own reader. | Omit for component assertions. Timing and actual desktop input need separate evidence where relevant. |

## No stock tests

Owner decision of 2026-12-23, [#1432 LIEFERSTAND](https://github.com/venomenon328/picross/issues/1432#lieferstand). No automated test requires or checks that the current languages, translations, catalog or chapters are complete or correct.

- Adding, renaming or removing a language, text, puzzle, category, idea or chapter must not turn a test red. Test loaders, fallbacks, plural rules, filters and access rules with small synthetic data.
- Building the real product and validating a single delivery when it is published are not tests and stay. They add no comparison across the whole stock.
- LIEFERSTAND removes the existing checks that break this rule. Until then the tables below describe what still runs. Do not extend those checks or add new ones.

## Minimum parts

Each row names the smallest selectable unit for its risk. Skip a voluntary row only when its guarantee is unaffected or the package justifies another proof. The omission column identifies the boundary and the risk left outside that proof. Rows use these build and input conventions.

- **D** keeps the diff decision. A tool code change itself normally builds. **W** forces one regular Windows player across the plan. **E** supplies that player from the verified native export, suppressing the separate player job. Add web or fixture exports where shown.
- All verify parts incur checkout and binding. **F** uses bounded cases, possibly real code, fixed resources or configuration. **N**, **T**, **P** and **R** identify additional accesses in the [data ledger](#data-ledger). Count the regular player inputs once per required player, independently of module inputs.
- Source locations apply to every row in the corresponding table. Look up the exact module or group key. Use [execution_parts and execute](../../tools/ci_modular.py) for orchestration.

| Derived part | Trigger and guarantee | Omission and limit | Build and inputs |
| --- | --- | --- | --- |
| `docs` | Every ordinary run. Plan and result regressions, docs, Ruff and [growth](../../tools/ci_growth.py) | Mandatory. No gameplay or general tool discovery | D, F and metadata, first integration delta if applicable |
| `source` | No modules and no build. Rebind the selected checkout and check cleanliness | Replaced by real parts when present. No feature assertion | No build, binding only |
| `player` | Required by diff, explicit build, forcing module or player evidence on isolated tests. [Stage Windows deliverable](../../tools/build_main_player.py) and check import and motif resources | Only exempt diff without force, or E. Ordinary build lacks the external full PCK audit and Windows launch | W, R |
| `ci-required` | Every ordinary run. Require successful core and selected verification matrix | Mandatory. Cannot detect an omitted risk in a valid plan | No build or content inspection, workflow results |

### Tools and services

[ToolGroup file map and case accounting](../../tools/ci_tools.py) covers the aggregate and its nine groups. Data and server run separately.

| Module | Trigger and guarantee | Omit when narrower or unrelated, residual gap | Build and inputs |
| --- | --- | --- | --- |
| `tools` | Need every Python tool group, e.g. discovery across all suites | Prefer named groups for local changes. Cross-suite interactions remain untested. Cannot combine with contained groups, data stays separate | D, union including T, optional H preview P |
| `tools.plan_web.data` | Official planning or resolution data, references and complete bound preview | Generator-only fixtures miss real broken references. No inbox revision or live write proof | D, P plus F |
| `tools.plan_web.generator` | Report model, rendering, publication readers and JS | Data-only uses the bound preview. Renderer corner cases remain | D, F |
| `tools.plan_web.writes` | Write API, atomic resolution and concurrency | Read-only report leaves races and rollback untested | D, F, local DB and mock remote |
| `tools.pw.remote` | Remote state, requests, original validation | Local-only change leaves remote retries and corrupted replies untested | D, F, synthetic API and git |
| `tools.pw.workspace` | Inbox, removal, launcher, deliveries, sheet or workspace transport | Pure remote reader leaves local recovery and UI wiring untested | D, F, temporary jobs |
| `tools.pw.publication` | Work or FINAL commit, worktree and lease behavior | Read-only changes leave stale publication races untested | D, F, isolated git histories |
| `tools.editor` | Stock editing, prompt or translation exchange | Projection alone misses editor round trips. No installed desktop proof | D, F plus public translation and title resources in editor cases |
| `tools.updates` | Installer payload, trust, launcher and signed updates | Ordinary game feature leaves channel, packaging and rollback risks outside scope | D, F, repository method and packaging inputs and mocked releases |
| `tools.production` | Top-level catalog tools, JS background loader, translation extraction and projection | Pure UI behavior can use native evidence if projection is unchanged. Stale bundles can escape | D, F and T |
| `tools.ci` | Selection, result readers, publisher or storage bridge | Small core already checks plan basics. Missing independent reader negatives or callback errors can escape | D, F, offline files, git and Node |
| `sync.server` | [Service boundary](../../server/save_sync/test_integration.py), account separation, concurrency, restart and restore, three real Godot clients syncing attempt time | Client-only logic leaves real HTTP and database behavior untested | D, service image and isolated PostgreSQL, pinned Godot toolchain, F |

### Domain and runtime

Use [production ownership](../../tools/production_contract.py) with [integrations](../../tools/production_ci.py), and [native coverage](../../tools/native_contract.py) with the [native harness](../../tools/p1_product.py) and [reader](../../tools/native_results.py).

| Module | Trigger and guarantee | Omission boundary and residual risk | Build and inputs |
| --- | --- | --- | --- |
| `production.solver` | Deduction, verification, rating or analysis | Metadata-only leaves changed inference and score drift unchecked | D, F, synthetic recalculation |
| `production.images` | Import, image pairs, repair, raster or profile generation | Registration alone misses pixel and conversion defects | D, F, generated images |
| `production.adapter` | Package builder, derivation and ZA-1 transfer | Pure analysis leaves malformed handoffs untested | D, F, isolated registration |
| `production.catalog` | Record schema, categories, revisions, transaction and recovery | Single inert delivery uses delta checks. Those miss general recovery and budget failures | D, F, synthetic stock |
| `preflight` | [Engine/template smoke](../../tools/p1_preflight.py) or toolchain change | Ordinary export exercises tools but can miss smoke-specific failures | W, F smoke project and export |
| `native.core` | Rules, save recovery, journal, language defaults, gestures or startup | Pure packaging misses logic and persistence errors | W, N |
| `native.history` | Cross-process cell, redo, recent or account journal continuity | In-process checks miss disk divergence after restart | W, N, paired processes |
| `native.catalog` | Other, shared or uncertain [catalog risks](#catalog-risks), including background and restart | Domain tests miss real control state, pixels and session binding | W, N, synthetic registration |
| `native.catalog.pages` | List, filters, sort, layout, navigation or recent panel in isolation | Omit for information-only changes. No empty/error, full card lifecycle or restart proof | W, N, 54 synthetic entries and reimport |
| `native.catalog.information` | Help, preferences, language, account, guest binding, return or quit in isolation | Omit for list-only changes. No spread, filter or restart proof | W, N, synthetic slots through quit |
| `native.completion` | Finish commit, transition, abort, image switch and restart | Card preview misses transition timing and reset errors | W, N, EA import and profile |
| `native.adapters` | Play registered RP6 or ZA-1 content, protect foreign saves and packed output | Producer tests miss runtime and synthetic pack integration | W, N plus separate synthetic Windows/PCK |
| `native.graphics` | Layout, pointer, fonts, motion, pixel and performance probes | Logic checks miss clipping and drawing defects | W, N, requested web review adds R at H |
| `native.export` | Regular Windows pack contents, resource inclusion or exclusion | Ordinary build suffices for delivery alone. It can overlook absent profiles or leaked test files | E, N then R and external audit |
| `delivery` | [Web build](../../tools/build_web_player.py) and [local SSH/HTTP](../../tools/web_tests/ssh_reference.py) delivery | Offline shell tests miss bad deployed layout or headers. No live or browser proof | W plus regular web R |

## Catalog risks

Only `pages` and `information` have individual modules. Choose both only after excluding every other row, including shared consumers such as cards, reset, empty and invalid catalogs. This duplicates fixture setup and language bundle access on two runners. Any other row or unclear impact calls for `native.catalog` alone for this area. Add independent risks from other areas. With no catalog risk omit all three. Phase names alone are never plan values. Without evidence, a PR runs `native.catalog` as [two internal halves](CI_C_NATIVE_GROUPS.md#catalog-halves-ci-kat-a) on two runners; this shortens the wait, not the coverage, and needs one extra runner setup. Never write the halves into a plan. The right column identifies what a narrower substitute can miss. Follow [run and fixture](../../tools/kat2_product.py), [probe dispatch](../../game/tests/kat2_probe.gd) and [native group contract](CI_C_NATIVE_GROUPS.md).

| Phase | Change or risk to exercise | Gap if dropped |
| --- | --- | --- |
| `background-contract` | [Background data and visits](../../game/tests/background_tests.gd), headless marker | Export can contain correct files but restore the wrong visit state |
| `regular` | Category navigation, open, play and save transitions | Incorrect session or missing on-disk input to restart |
| `restart` | Reopen regular saves in another process, reset transient filters, retain language and redo | In-memory undo misses lost disk state |
| `pages` | Bundled labels, card layout, spread handoff, sorting, scrollbars, filter rules and navigation, recent panel | Wrong target or stale count across pages despite correct predicate |
| `empty` | Valid zero entries, no fake session, reachable navigation | Empty collection shown as corruption |
| `invalid` | Broken category reference and error handling | Corruption silently shown as empty |
| `adapter` | Register synthetic puzzle and extra category, expose both | Valid output hidden in UI |
| `information` | Language, help, settings, titles, display, account and deferred guest binding, return, save and quit | Lost pending state, wrong translation, blocked return or damaged saves |
| `kb` | Compact buttons, title glyphs and geometry across scales | Clipped or inaccessible controls |
| `kk` | Card status, earned artwork, pointer recovery, reset and foreign slots | Spoilers or wrong slot overwritten |
| `ke` | Metadata, difficulty, tooltip, hit areas, width boundary and own progress | Wrong badge or disclosure at resize |
| `at` | Transparent reveal composition | Correct image bytes but incorrect rendered pixels |

Keep regular → restart on one save directory. Other modes isolate saves. Each mode gets a verified copy of the imported fixture project. Pages (54 synthetic entries), adapter and at reimport their changes. Keep registration, quit-byte checks, pixel originals, ordered checkpoints, positive assertions and shared producer/reader validation together. A heartbeat measures activity only.

## Data ledger

These are source paths and frequencies for a successful ordinary run. Times, cache hits, physical reads and CPU shares are unknown without instrumentation. Count logical passes separately from operating system I/O. Toolchain downloads, dependency setup and fixed resource hashes repeat per applicable job. Archive caches do not reuse results. Smaller inputs below describe sufficiency for a claim, without changing today's gates.

| Access and owner | Frequency, purpose and growth | Minimum defensible input and risk |
| --- | --- | --- |
| [Checkout](../../.github/workflows/ci-modular.yml), [plan inventory](../../tools/ci_plan.py) and growth | One depth-two checkout per docs and verify job, including tracked assets. Plan resolution once in docs and twice per verify (plan and run). Tree metadata for growth in docs plus outgoing history. Bytes scale with checkout, paths with tree size. | Need full event identity and path/mode inventory to catch hidden changes. Metadata alone cannot validate blobs. Narrow materialization would need every actual consumer, including docs links and fixtures. |
| [First integration](../../tools/ci_production_plan.py) | Per plan resolution, compare old/new registry and reread new for ordering, inspect new record, definition, categories and applicable reveal bytes. Check expected asset paths and modes. | Both registry versions detect unrelated row changes. One ID and dependencies suffice for the record. Path checks alone cannot establish image quality. |
| F · [tool suites](../../tools/ci_tools.py) and production | Per selected suite discover files, load selected cases. Repeated temporary repositories, images, transactions and solver work scale with fixture count. [Editor](../../tools/test_puzzle_editor.py) also copies public English text, category and UI resources into isolated cases with an empty registry for public exchange. | Fixed adverse cases suffice for algorithms. Public dictionaries grow with text, use small targets for parser tests. Fixtures cannot certify the published projection. |
| N · [native setup](../../tools/p1_product.py) | Per group, [copy](../../tools/product_fixtures.py) bundled translations but skip the source registry, content trees, backgrounds and catalog art. Install six fixtures and empty DE/EN motif info. Only regular export reads the source registry for the visible count before restoration, in addition to the background inventory, restoration (compare and copy) and motif projection. | The external PCK check needs an independent count for the full delivery. Fixture setup does not check production JSON syntax. Name bundles still grow with stock. Preserve language defaults and explicit bundled-resource cases. |
| T · [preview tests](../../tools/test_i18n_preview.py) | In tools.production or tools, IntegratedEnglish lazily shares one immutable [extraction](../../tools/i18n_sources.py) per unchanged checkout and class run. Each caller gets a deep copy. The shell alone needs none. [project](../../tools/i18n_preview.py) still decodes public English and generates bytes and reports for comparison. | Full name and version equality needs every current record once to catch stale or missing overrides while allowing German additions ahead of translation. Keep mutation cases isolated and title artwork checks live. No solving or puzzle image scans. |
| P · [report](../../tools/plan_web/__main__.py) | Once at tested checkout, additionally at distinct H for requested review, or H for requested aggregate preview. Archive source directories. [Model](../../tools/plan_web/model.py) reads all records, definitions, UI100 previews and selected backgrounds, renders grids, joins ideas and chapters. [Reader](../../tools/plan_web/publication.py) validates outputs and hashes. | Complete report requires all references and actual images to expose a single broken link or missing resource. A resolution delta could test order syntax and affected references alone but cannot prove a complete preview. No puzzle recertification. |
| R · regular game staging | Once per Windows or regular web output. Copy game including runtime assets, or restore real data, profiles and backgrounds over fixtures in native export. Import and pack scale with asset volume. | First establish build obligation. Complete delivery needs all included files. A smoke fixture misses missing real assets. Authoring history and solver replay add no pack guarantee. |
| R · [motif projection](../../tools/i18n_info.py) | Once per regular build, strict named-record extraction over registry and all records, categories and English target, stage DE/EN and compare packed bytes. [Web shell](../../tools/i18n_web.py) also reads the target for settings. | A single stale note can violate complete projection. For shell logic use only settings and release inputs. A registry alone lacks source context for note eligibility. |
| R · [background inventory](../../tools/background_import.py) | Separate pass per regular build over registry and every record, compare decisions, read selected PNGs and available notices, check directory membership, bind staged sources before and after import and check imported images. | Skipping unselected records can hide a projection mismatch. Share validated immutable source reads with motif processing if bindings survive. Keep independent post-import checks for altered bytes and extra files. |
| R · external pack inspection | Native export and regular web verify packed resources against expected inventory, including per-ID reveal and both catalog profiles. Additional web review at H repeats regular web work. Technical web variants use fixture copies and info. | A sampled ID cannot establish pack completeness. Inspect output independently of producer claims. No inference about solution uniqueness or a real Windows launch. |

For isolated Python tests, verify the [closed paths and companions](CI_WORKFLOW_V2.md#build-free-changes) and trace imports and packaging before treating a new file as test-only. Keep build helpers outside those paths. Select every affected suite, for example `tools.pw.workspace` plus `production.adapter` for inbox and registration tests. Without an override this skips the player, engine cache, R passes and download. The unchanged export loses its incidental check. Use Package dispatch for a fresh build. Mixing tests with server, planning or puzzle data restores the build.

For example, a regular server edit with docs can stay build-free. Adding a puzzle file to that mix falls outside both closed exceptions. A move from game code to Markdown still includes the removed code. Even an executable-bit change on a guide defeats the regular-mode exemption. An unknown path builds but supplies no automatic feature coverage.

For a model change test representative old, new and malformed fixtures first. For a migration compare affected records and dependencies, use ID sets or registry projections for global uniqueness. Read every record only for an all-record assertion such as successful decoding of every migrated row. Recompute domain results only for affected inputs where stored evidence cannot establish the required claim. An unknown dependency prevents narrowing that claim.
