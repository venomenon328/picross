# Technical contract for final images

Document ID: `reveal-technical`
Status: `active`
Updated: 2026-11-17 · DOCS-696 / [#696](https://github.com/venomenon328/picross/issues/696)

## 1. Scope and current path

- Design, motif protection and the transparency image standard: only [REVEAL](images/REVEAL.md).
- Image review and single verdicts: [Quality §3.1](PUZZLE_QUALITY.md#31-abschlussbildphase).
- Production, selection, revision and completion: [Authoring](authoring/PUZZLE_AUTHORING.md).
- Current integration, sources and recovery: [RI](PUZZLE_INTEGRATION.md) and [ZA-1](ZA1_ADAPTER.md).
- Targeted image change and current editor forms: [PE §13](../tools/PUZZLE_EDITOR.md#13-pe-edit2-gezielte-pflege-statt-vollbestandsprüfung).

This contract adds alpha preservation, image sources and change invariants to the image norm. It defines no second integration path and no new image approvals. Historical introduction packages are not current orders.

## 2. Binding image standard

The design requirements are fully in [REVEAL RV-01–RV-05](images/REVEAL.md). The technical chain MUST keep alpha from the actually approved PNG, or an allowed existing SVG, through export, integration, import and display. No JPEG or opaque intermediate stage, no runtime cut-out and no global white or colour filter.

The completion view loads the chosen original. After the session releases it, the catalog card gets a bound PNG from the same source.

New and started puzzles show only allowed own player data. No early reveal preview and no new preload. Question mark, own fill thumbnail, spoiler and recovery limits and the existing completion transition stay. The paper background is not covered by a new substitute surface.

### Profile choice and catalog derivation · #735

The Windows measurement on the synthetic catalog covers the native preset geometries up to 3840 × 2160, both UI factors, the 2560 × 1440 desktop at 96 DPI and two free canvas sizes. In the stacked layout, the image width is at most card minimum + 8 × UI minus both inner margins. A wider free area leads, given enough space, to the side layout and more columns. The targeted free canvas measurements check this layout path without a browser run.

**Generator.** `picross-catalog-reveal-1` creates, per ID and from the same validated original bytes, the profiles `catalog-ui100-v1` (264 × 112) and `catalog-ui125-v1` (329 × 140), named `game/art/catalog/<id>-ui100.png` and `-ui125.png`.
- Per axis, the whole natural drawing area is fitted proportionally, rounding up. For PNG the factor is at most one. For SVG, fractional source sizes and the original viewBox count too.
- Pillow 12.3.0 decodes the original samples. An effective gAMA is converted for display gamma 2.2 as libpng does. Alpha stays linear. No ICC or EXIF transformation.
- Lanczos runs only when downscaling, in premultiplied RGBa. Small PNGs keep their RGBA samples.
- resvg_py 0.5.0 rasterizes the validated SVG at 96 DPI with its own target viewport and system fonts disabled.
- Pillow writes RGBA8 without metadata, compression level 9 and no encoder optimization. Each file is at most 256 KiB.
- Changes to this procedure need a new generator version.

In the single record, `reveal.catalog` holds exactly `generator,source_width,source_height,profiles`. Its two ordered entries each bind `profile,asset,width,height`; the profiles' asset refs bind the PNG bytes. Runtime v9 projects the sizes, the hash from `reveal.asset.sha256` and the same profiles with game-relative paths into `catalog_reveal`.

## 3. Pure image revision: identity and historical bindings

A pure image revision replaces the approved final image and the current image binding it needs. It is not a raster update.

| Area | Invariant |
| --- | --- |
| Puzzle | Definition and raster identity, matrix, clues, palette and runtime raster revision stay. No new solver, proof or difficulty run just because of the image change. |
| Findability | ID, key, save slot, category, visibility and catalog slot stay. Resolve the active resource path through the current writer; an allowed PNG↔SVG change follows PE. |
| Progress | Saves, redo, completion state and recent markers stay valid; no reset, migration or downgrade. |
| Metadata | Difficulty, rating and added data and their bindings stay; a new image is no new catalog entry. |
| Actual decisions | The current image choice and the needed usage grounds stay concretely bound to the chosen bytes. Never rewrite old evidence that actually exists to a new image hash; keeping or rebuilding it is no prerequisite of current production. |
| New image version | A new image revision in the single record with an actual decision and current identity and byte binding. Origin, rights and the notices actually needed stay. |

The current editor checks the selected new image bytes and the relevant current bindings per PE §13. The explicit owner choice creates no new origin notice and no fictitious production approval; existing real rights and licence information stays. Technical validation does not replace a motif judgment.

A joint approval of several images is allowed when every ID, file, image revision and hash is named unambiguously. A specification, a preview without file binding or an earlier selection is no approval of new bytes. Changes renew only the evidence that actually depends on them, per Authoring.

## 4. Shared technical contract

The first registration uses the current `picross-integration-input-v1` per RI/ZA-1. The single record's `reveal` field binds image revision, original asset, natural size and both catalog profiles; the projection derives `source_sha256` from the original asset. Identity and definition are bound together; production archives and producer or rulebook allowlists are no new integration prerequisite. Raster, reveal, background and metadata maintenance stay separate operations.

Allowed prepared PNGs and bounded local SVGs are imported byte-identical; variable sizes and aspect ratios are allowed. PNG↔SVG changes the managed path in single record, notice and runtime and removes only the own displaced live file in the shared journal. Existing original production or definition evidence must not create a new retention duty; the current state follows [PW-B](../tools/PW_B_CONTRACT.md).

Recovery checks the journal generation actually responsible and all bound target bytes before removing own data. A current image plan does not depend on an earlier production package. Missing cleaned-up work files do not justify rebuilding a completed production.

## 5. Old forms still bound

Historical meaning of older evidence that actually exists. These forms are no extra current reader, writer or recovery inputs and are never relabelled into new generations.

- Reveal v3: exactly `format,id,record_revision,origin,binding,current,record_hash`. Sub-forms, counters, limits and the manual notice layout: [PE §8.1–8.2](https://github.com/venomenon328/picross/blob/6fe91a08a4d073547df43c6aebbe8ead4c45ae0f/docs/PUZZLE_EDITOR.md#81-gemeinsame-typen-und-aktive-quellen).
- `origin`: an immutable non-recursive old reveal v1/v2 record or a valid source-free production anchor. The current outer `binding` and the display decision stay separate.
- Regular historical AT adoption: reveal request v2, reveal plan v5, reveal journal v6 per [SD_CATALOG](https://github.com/venomenon328/picross/blob/62401382f58adc2e3d303b19c1ecb1f1dc8a5040/docs/SD_CATALOG.md#pe-a2--geschlossene-v8-quellen-pläne-und-journale), with an actual `picross-reveal-approval-v1`.
- `authority={kind,approval,binding}` with `kind=production` keeps the actual adoption state. A later raster rebind changes the outer binding, not the image revision or the original decision bytes.
- A full historical check validates the definition and originals bound there per their own format. That is no mandatory rebuild for current targeted image maintenance.

## 6. Introduction history

AT-A/AT-B, the synthetic evidence inventories of the time and the later HP-I1c and PW-PERF additions are available at the [predecessor state](https://github.com/venomenon328/picross/blob/6fe91a08a4d073547df43c6aebbe8ead4c45ae0f/docs/REVEAL_TRANSPARENCY.md). The several identical RI-ONE updates are merged into §1/§4. Running orders and actual acceptances are in the respective issue or PR; this reference does not reopen historical gates.
