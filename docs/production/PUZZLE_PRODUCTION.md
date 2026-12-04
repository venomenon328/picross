# Puzzle production: technical raster and proof contract

## 1. Scope

- **Status:** active technical contract for import, discrete logic data, certification and bounded repair.
- **Operational procedure:** [Authoring](authoring/PUZZLE_AUTHORING.md).
- **Design:** [image norms](images/README.md); criteria and exceptions in [Quality](PUZZLE_QUALITY.md).
- **Current integration:** [RI-ONE](PUZZLE_INTEGRATION_SINGLE_PATH.md), [RI](PUZZLE_INTEGRATION.md), [ZA-1](ZA1_ADAPTER.md).
- **Fixed raster correction:** [FIXED_RASTER](FIXED_RASTER.md).
- **Difficulty:** [SD2 integration](../difficulty/SD2_INTEGRATION.md).
- **Commands and file forms:** [tool guide](../../tools/puzzle_production/README.md).

A technical success is no content approval. New production jobs use the authoring path; historical RP pilot orders are not run again.

## 2. Binding decisions

| ID | Decision |
| --- | --- |
| RP-D01 | Production happens outside the regular game. Approved content and solo play need no AI or online connection at runtime. |
| RP-D02 | AI/API limit per [product definition §3.4](../project/PRODUCT_DEFINITION.md#34-inhaltsproduktion). |
| RP-D03 | The handover between AI work and tools uses files that actually exist and traceable briefings. Codex may run the deterministic local tools. |
| RP-D04 | Program logic creates the exact cell values and edge clues. A generated image with a visible grid is not yet a validated puzzle record. |
| RP-D05 | The first sufficient certification profile is full line logic from a completely unknown raster. Extra start cells and necessary hypothetical continuation with backtracking are excluded. |
| RP-D06 | #139/B-D01 adds the independently checkable profiles `paired-lines-mono` / `paired-lines-color` v1 per the [paired-line contract](PAIRED_LINES.md). B-D02 binds necessary paired-line logic as R4/L5 under difficulty 0.2. Further rules need their own contract. |
| RP-D07 | Logical validity, motif quality, difficulty, editing effort and editorial approval are recorded separately. A technical success replaces no motif or game acceptance. |
| RP-D08 | The generator may search, discard and change draft variants. Every final state meant for approval needs new evidence from the unknown raster, bound to exactly that state. |
| RP-D09 | Motif protection, change budget and search budget limit automatic repairs. Finding no usable candidate is a regular result; the limits are never loosened to force a success. |

## 3. AI work and image preparation

### 3.1 File-based procedure

The creative order, approvals and briefing duties are only in [Authoring](authoring/PUZZLE_AUTHORING.md). The technical import processes the actually saved output like an ordinary illustration. No provider adapters, prompt queues, automatic ChatGPT browser flows or own model hosting. Check the actual capabilities of the ChatGPT/Codex environment at execution time; missing image output must never be replaced by claimed assets or a hidden API integration.

A briefing records at least the main motif, important features, target size, mono/colour mode, the desired detail reduction and the allowed deviation. Diagnosis images and reports can be exported for another ChatGPT/Codex round; the return is again a file, and the logic checker gets no motif knowledge. No own model training is needed or commissioned.

Only currently needed inputs, offers, chosen results, short current checks and real usage grounds per [PW-B](../tools/PW_B_CONTRACT.md) stay in a running job. No production proof, prompt/seed/normalization/generator archive or correction history. Temporary work data ends once the current result exists.

### 3.2 Motif fidelity and raster variants

Motif identity and allowed simplification follow [MOTIF](images/MOTIF.md) and [RASTER](images/RASTER.md). An import briefing distinguishes `vorlagentreu` (faithful to the template) and an explicitly approved `freie Motivübertragung` (free motif transfer); the working mode never changes silently. Concrete raster and crop variants must be covered by the approved parameter corridor.

- **Formats:** PNG and JPEG. Decoding, orientation, transparency/background and colour space are normalized unambiguously and versioned; a normalized intermediate image prevents dependence on invisible display differences. Damaged or unsupported files get a clear error. Each tool documents its resource limits for image size and variant count.
- **Size:** target width and height are explicit; never distort the aspect ratio unnoticed.
- **Variants:** crop, background handling, area/threshold or contour variant and a limited palette reduction yield several traceable candidates. Simple classic procedures form the baseline; a quality gain of AI stylization over them is examined, not assumed. All candidates use exact discrete cell values without antialiasing in-between values. Background/empty is its own value, never confused with a light puzzle colour.

The tool may recommend another format or stronger simplification. Successful conversion of every image at every raster size is not promised. Current parameters and open blockers are in the one current record; failures need no permanent report.

## 4. Shared data and check contract

The internal production format stays separate from the Godot P1 resource format; an export adapter translates approved states into the game format. The production tools decide neither the final game engine, product language nor operating system matrix.

| Object | Minimum content and invariant |
| --- | --- |
| Motif source | Current safe file reference, valid briefing/parameters and actual usage grounds; no normalization or intermediate image chain. |
| Raster draft | Stable ID/revision, width/height, cell matrix with empty value and stable colour IDs, palette, source reference and protection information. |
| Puzzle definition | Size, complete ordered edge clues with length/colour, rule version and reference to the exact raster draft. The clues must be reproducibly derivable from this raster. |
| Logic input | Only size, clues, colour and gap rules and initial full cell domains. No solution matrix, images, motif names or given cells. |
| Proof | Rule profile and format version, hash of the relevant logic data, ordered deduction sequence with checkable premises and conclusions, and final status. |
| Current quality state | Short bound technical findings, motif comparison, a matching difficulty, open blockers and actual single verdicts in the current record. |
| Integration input | Selected final data and current quality and decision bindings per RI-ONE; no production archives. |

RP-1 defines serializable schemas and interfaces for logic input, result and proof, with the raster/clue references, error states, canonical hashing and profile identifiers they need. Additions for further production stages follow in the responsible package. Bounded searches may need seeds, masks and counters during the operation. Once the current result exists, only the current budget use still needed stays; no attempt list or retroactive documentation duty. File/matrix/clue consistency and the complete independently checked current proof stay binding.

### 4.1 RP-1 technical details

RP-1 uses Python 3.11+ with only the standard library, as a separate local tool under `tools/puzzle_production/`. The full versioned wire, hash and CLI contract is in the [tool guide](../../tools/puzzle_production/README.md).
- `picross-logic-v1` carries size, ordered length/colour clues, the empty value, the stable foreground ID `ink`, `mono-gap-v1` with mandatory gap 1 and a full broadcast start domain for every cell. No solution, asset or motif fields and no pre-filled cells.
- `picross-proof-v1` binds the logic hash and the exact profile `full-line-mono` version 1, ordered line and domain changes and the final status with final domains or contradiction reference.
- Canonical JSON UTF-8 bytes with sorted keys, without whitespace, BOM or final newline, are bound with SHA-256; measurement data stays outside.

The solver uses cell automaton reachability; the independently implemented checker uses a block interval DAG with its own interval compatibility. They share only contract and validation, data types, the domain convention, budgets and hashing. Complete final rasters are also checked directly against the clues; fixpoint and contradiction get their own status check. Only a successfully checked complete status is output as certified.

### 4.2 RP-2 technical details

RP-2 extends the same Python/standard-library core. `picross-logic-v2`, `picross-proof-v2`, `color-gap-v1` and `full-line-color` version 1 together bind ordered length/colour clues, full start domains and partial colour exclusions.
- Supported: 1..8 stable foreground IDs plus empty, and 1..100 per axis. The palette is normalized lexicographically; semantic IDs stay.
- The old mono formats and profiles and their hash meaning stay checkable; an unchanged RP-1 proof created before the extension is a test fixture. ID grammar, canonical domains, file limits and the full wire contract are in the [guide](../../tools/puzzle_production/README.md).
- Cell automaton and the independently implemented block interval DAG treat colours together. Every domain loss is stored and propagated at crossings; progress needs no singleton. The maximum step count is width·height·K for K foreground colours, derived from monotonically removable values.
- 2 MiB input, 8 MiB mono / 64 MiB colour proof and cooperative work and time budgets are justified and checked at their limits. Complete final rasters are also checked by direct run extraction, including touching colour changes. No second check core, game adapter, image import or search profile.

### 4.3 Image algorithms and historical RP-3 bundles

The current result helper current_tools uses the same image and logic algorithms without an archive writer. It persists the current definition, proof, rating and preview; no original, normalization or manifest copy. The old bundle forms below are explicit temporary operation forms, not an admission or retention duty for current jobs.

Image commands use the separate isolated dependency Pillow 12.3.0; the logic core stays standard library.
- `picross-image-design-v1` binds source, origin/usage grounds, briefing, faithful or free working mode, target size, oriented crop, explicit fit, background/alpha, mono/colour palette and at most eight area/contour variants.
- PNG/JPEG are decoded strictly, EXIF including mirroring is applied and ICC is transformed to sRGB. Untagged RGB/grey images count explicitly as sRGB. Original bytes and the normalized RGBA PNG are kept separately.
- 32 MiB file size, 8 million decoded pixels and 8192 per source axis limit the import. The final matrix holds only stable palette IDs and empty; complete clues come only from run extraction.
- `picross-image-candidate-v1` binds normalization hash, draft, variant, tool and codec versions, matrix and logic hash; times are no identity. `picross-image-manifest-v1` carries actual file hashes and separate technical, motif and editorial statuses. A static offline HTML page shows the full comparison including the raster at real cell resolution.

`picross-p1-export-v1` / adapter `rp3-p1-square-mono-1` rebuilds the bound source and matrix, derives clues again, checks the stored proof independently and compares the proven final domains with the matrix; only a complete certificate allows export. P1 gets empty 0 and consecutive palette IDs 1..N, explicit in the manifest; the first registered content was F-04. Non-square or non-mono candidates and local SVG reveals are rejected by this first adapter; production still supports colours, rectangles and 100×100. Details and limits: [guide](../../tools/puzzle_production/README.md), [real example](../../examples/rp3/README.md), [test mapping](https://github.com/venomenon328/picross/blob/37f500d5e6599a6c8ff85c8ca8edb4d190474c5f/docs/RP3_VERIFICATION.md).

### 4.4 Bounded repair and historical RP-5 bundles

`picross-repair-plan-v1`, `picross-repair-v1` and the own repair manifest bind the unchanged checked import, colour semantics, boolean protection mask, fixed search configuration and seed, actual proposals and parent changes, all candidates and the final matrix. Never relabelled as an unchanged RP-3 import. The [package contract](../../examples/rp5/README.md) documents exact hash, counter and resource limits and abort and replay rules; see also the [test mapping](https://github.com/venomenon328/picross/blob/37f500d5e6599a6c8ff85c8ca8edb4d190474c5f/docs/RP5_VERIFICATION.md).

- Single local changes, Manhattan priority around originally open cells, SHA-256 tie order and a bounded frontier are enough for the package. Partial colour domain losses, open cells and change distance stay separate features.
- Protection and distance are checked before every rating; duplicates, reversals and discarded variants use up cumulative proposals.
- One shared search budget covers import rebuild and all solve and check operations; the fresh final check has its own time/line budget set in advance. Cooperative limits are not hard OS limits. An aborted final check grants no approval, even if a later replay could confirm the stored proof.
- Every matrix and its clues are rebuilt, and every written proof is checked independently from the unknown raster. Only a completely checked final proof with identical singleton final domains allows logical approval.

The v1 P1 adapter explicitly rejects repair manifests; RP-5 itself delivered no new target profile, and the additive RP-6 v2 adapter is defined below. Manual raster corrections are imported as a new input file/revision and need a new complete check.

## 5. Deduction proof

### 5.1 First profile: full line logic

Every cell starts with all values possible in its colour mode. For a line, all assignments matching its complete clues and the already safely narrowed cell domains are considered. A value may be excluded exactly when no such assignment supports it at that position. Singleton domains determine their cell. Changed domains propagate to crossing lines. Full iteration ends with a solved raster, a proven contradiction or a fixpoint.

Line evaluation must also find partially forced values while the whole line still has several possible assignments. Mere leftmost/rightmost placement is no substitute without proof of completeness. The check core must not use full assignment lists as its scaling default; dynamic programming or an equivalent complete state analysis is intended. Small independent assignment enumerations are useful as a test oracle.

Not allowed in this profile: hypothetical raster continuation, probing, backtracking, or conclusions from the known image, a suspected symmetry or the mere promise of a unique solution. A deterministic execution order alone does not mean a solver works without such trial steps.

### 5.2 Colours and limits

Same-colour adjacent clue blocks need at least one empty cell between them; different colours may touch or be separated by empty cells. Colours are solved together, not as independent mono channels. A safe exclusion such as "only blue or empty" is progress even though no cell is final yet. That is why the contract was domain-capable already in RP-1; RP-2 implements and checks the multi-colour cases on the same basis.

The first supported range covers positive rectangular sizes up to and including 100 per axis; small edge cases and 1×N/N×1 belong to the domain check. The first colour extension proves at least the four foreground colours already used in P1, plus empty. The tool states a concrete higher palette limit explicitly; unlimited colours are not promised. The later product target beyond 100×100 is unaffected.

### 5.3 Separate results

| Status | Meaning |
| --- | --- |
| Fully proven | All cells were determined only by allowed steps and meet the edge clues; the independent checker confirmed the proof including the final status. |
| Incomplete fixpoint | Full line iteration cannot narrow any further domain. This proves neither ambiguity nor that guessing is needed with other profiles. |
| Contradiction | At least one line has no allowed assignment under the secured premises, or a domain is empty. |
| Aborted/not finished | Time or resource limit or abort; neither uniqueness nor invalidity is proven. |
| Invalid input/error | Format, parameters or internal flow are faulty. Never output as a logical property of the puzzle. |

Existence, uniqueness and profile proof are separate statements. A clue set correctly derived from the draft already has the draft as a solution. A correct complete deduction proof determines every cell necessarily and so also proves uniqueness. A general extra SAT or search solver is optional in this phase, not mandatory. If used for diagnosis, its mode and result stay separate; it never replaces the profile proof. Ambiguity may be reported as established only with matching evidence, such as two different valid solutions.

### 5.4 Independent proof check

The checker rebuilds the domains from the unknown start, binds the proof to the logic data actually checked and checks every conclusion on its own. Calling the same derivation routine and comparing its log is no independent proof check. Shared format and input validation may be used; the justification of a conclusion must be independent of the result and internal flags of the producing solver. The concrete independent procedure is justified in the RP-1 PR and secured with deliberately corrupted proofs.

The proof describes the line reference, the previous state or reconstructible premises and the newly excluded values. Every exclusion must follow from the line conditions; no unjustified start assumptions. The checker also confirms the claimed final status:
- On full completion, all domains must be unique and all clues met.
- At an incomplete fixpoint, undetermined cells remain, and a complete independent check of all lines confirms that no further domain can be narrowed.
- A claimed contradiction needs an independently confirmed reason from the checked premises.
- A correctly checked partial trace alone confirms neither fixpoint nor completion. An abort stays labelled as such even if the steps up to then are correct.

On full completion, the match with the intended raster is checked separately afterwards. Changed logic data invalidates an old proof; pure asset changes get a new manifest state and a new mapping and motif check.

A pure image revision never rewrites earlier image, package or integration bindings and needs no new logic, proof or difficulty run; the invariants are in the [reveal technique](REVEAL_TRANSPARENCY.md#3-pure-image-revision-identity-and-historical-bindings). The historical AT-A/AT-B introduction is documented in [AT-A-T01](https://github.com/venomenon328/picross/blob/6fe91a08a4d073547df43c6aebbe8ead4c45ae0f/docs/AT_A_VERIFICATION.md) and PR #263.

### 5.5 Separate uniqueness diagnosis (#139, package A)

The additive diagnosis examines only validated logic inputs v1/v2, without target matrix, motif knowledge or pre-filled cells. Its internally branching complete domain search creates no deduction steps. Existing profiles, proof and logic hashes, import/repair/ZA-1 certification and production approvals stay unchanged.

| Result | Requirement |
| --- | --- |
| `unique` | Exactly one independently checked solution witness and full exhaustion of all search branches. |
| `no_solution` | Full exhaustion without a solution. |
| `multiple` | Two different final matrices, independently checked against the same clues; the search ends then. |
| `unknown` | No final verdict, even after a solution was found. |

Invalid input and technical errors stay separate error states.

A new diagnosis directory binds exact input bytes and checked solution files by SHA-256 and byte count to `picross-uniqueness-v1`, with tool version, method, cumulative budgets, actual counters and end reason. The necessary check of the written witnesses belongs to the search budget. `check-diagnosis` checks file bindings and witnesses independently by direct run extraction; it replays no search tree and confirms neither uniqueness nor unsolvability from one witness alone. Completeness argument, order, formats, limits and CLI are in the [tool guide](../../tools/puzzle_production/README.md).

The diagnosis replaces neither the production manifest nor the complete deduction proof; `certified` is always false. `unique` with a previous `stalled` allows no production approval or new difficulty level. The confirmed B/C rules follow below; diagnosis A stays separate from them.

### 5.6 Paired-line profile and proven technique need (#139 B/C)

The [full contract](PAIRED_LINES.md) defines the rule, independent derivation, proof v3, order and cumulative resources. Any two parallel lines are considered together; each crossing line supplies the exact relation of values at both crossings. Only values outside the complete projection of all compatible line pairs are removed. No hypothetical raster continuation, no target values and no uniqueness premise.

New profiles are chosen explicitly. Old logic and proof bytes and default calls stay unchanged. New import and repair versions bind profile, budgets, an own line baseline proof and an assessment file. Final matrix, original aborts, motif protection and human approvals keep their effect. A strong fixpoint exhausts all single and all unordered paired lines; running out of time or work is an abort. A contradiction is proven without applying an empty projection.

`picross-difficulty-0.2` adds R4 within L1–L5. Only a separately file-bound, independently confirmed `full-line-* / stalled` and a complete checked pair proof of the same logic justify R4, L5 and „linienübergreifend / besonders hoher logischer Anspruch“. Using the solver alone is not enough. R0–R3 criteria and old 0.1 ratings stay. What is instrumented is R4 necessity, not a full R0–R3 analyzer and no human calibration. Incomplete proofs get no approval through a high number.

`assess` reports diagnosis, deduction, technique need and scope separately. A `unique` taken over from A stays explicitly a reported search verdict: the witness checker replays no exhaustive search. Two checked different witnesses confirm ambiguity; a complete deduction proves uniqueness itself. Authoring 0.5.0 and ZA-1 v4 bind the new profiles explicitly; old snapshots or old export formats cannot legitimize them through loosened flags.

## 6. Revision and motif protection

A draft chosen for repair is the unchanged comparison reference.
- Protected cells and areas apply hard, including, if needed, important empty spaces such as the inside of a handle.
- The change budget limits, for every rated candidate, the number of cell values changed against the reference. Separate cumulative limits apply to search steps, candidates and computing time; temporarily reverting resets none of these search budgets.
- Parameters and protection mask are set before the run; the concrete operation may hold them temporarily. No historical repair log afterwards.

At first, single cell changes and a few traceable local shape changes are enough. The regular [C path](FIXED_RASTER.md) adds explicitly approved fixed cell corrections and empty outer crops of direct RP-3 imports, even for already solved logic. Original import design and final geometry stay separate. Open or approximate final values do not become exact through concrete import starts. Protected empty spaces may be neither changed nor cropped; every removed cell must already be empty in the unchanged original. Other new sizes, crops or stylizations are a new draft order with a new reference, not a hidden repair step. The complete clues are derived anew for every rated candidate. The final proof starts from the unknown raster; old partial proofs and caches may be reused only for demonstrably identical inputs.

The rating considers logical progress, deviation from the draft and measured effort features. It must never override protection limits with a better score. Fewer unknown cells are a search signal, not a promise of success; improvement need not be monotonic with every single change. An abort or finding no acceptable candidate is reported normally. A before/after view shows all changes. Every manual raster change also needs a new check before logical approval is possible.

## 7. Quality verdict and difficulty

- Editorial single verdicts, check times, review drafts and exceptions: [Quality](PUZZLE_QUALITY.md).
- Image identity and discrete design: [image norms](images/README.md).
- Active method choice and valid old bindings: [SD2 integration](../difficulty/SD2_INTEGRATION.md).
- Retention and production closure: [Authoring step 5](authoring/PUZZLE_AUTHORING_STEP_5.md#9-produktionsabschluss-und-bereinigung).

These sources own their rules; technical certification replaces neither the editorial verdict nor the actual approval. The real catalog is no growing CI corpus. The package choice follows [CI v2](../ci/CI_WORKFLOW_V2.md).

## Origin

RP-D10 to RP-D12 were the completed introduction and pilot plan and are not current production duties. The full [predecessor with delivery chronology](https://github.com/venomenon328/picross/blob/6fe91a08a4d073547df43c6aebbe8ead4c45ae0f/docs/PUZZLE_PRODUCTION.md) is kept. The size authority is the [product definition](../project/PRODUCT_DEFINITION.md); the technical admissibility of a stress test extends no product limit.
