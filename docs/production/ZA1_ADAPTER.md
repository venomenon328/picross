# ZA-1: current integration input and creative preparation

A directory handed over on its own needs the full domain input check. In a bound PW order, the domain core creates manifest and files directly from the checked record. The source, authority, target and transaction checks apply to both inputs.

The local PW handover also contains `pw-source.json` with job, work commit and record hash. Plan and register receive the managed job worktree through `--pw-worktree` and compare the actual delivery bytes with its selected projection. The commands for this handover are in [Authoring step 5](authoring/PUZZLE_AUTHORING_STEP_5.md#8-abgenommenes-ergebnis-ins-spiel-integrieren). The standalone commands below apply to external inputs.

## Scope and sources

- **Status:** active contract for the closed current integration manifest, its check and the CLI.
- **Domain limit:** [RI-ONE](PUZZLE_INTEGRATION_SINGLE_PATH.md); [RI](PUZZLE_INTEGRATION.md) owns the current content and transaction forms.
- **Image design:** [image type norms](images/README.md); background profiles and capability only in the [background contract](PUZZLE_BACKGROUNDS.md#hg31-two-closed-image-profiles).
- **Contract history:** [package decision #660](https://github.com/venomenon328/picross/issues/660#umsetzungsvorbereitung-ri-one). Earlier export, registration and receipt generations and their admission matrices are superseded; historical originals stay in Git and are no integration input.

## Input and limits

A directory contains `manifest.json` and the current files it references. The manifest has exactly:

| Field | Current content |
| --- | --- |
| `format` | `picross-integration-input-v1` |
| `entry` | `id,key,save_slot,definition,reveal,visible,mode,category_id` per RI |
| `metadata` | `id,name,category_id`, matching the entry |
| `definition` | Ref to the final definition, matrix, clues and palette |
| `reveal` | `asset,notice,rights`: ref, ref, rights object |
| `background` | `status` selected/none/standard; `image` with the same image form, or null |
| `difficulty` | Ref to the currently checked rating per SD catalog |
| `proof` | Ref to the complete matching logic proof |
| `quality` | `review` as ref and `exceptions` as list |
| `approval` | `actor,timestamp_utc,statement,selection_sha256,evidence,checks` |
| `test_only` | real boolean; true must never enter the product catalog |

Plan and registration with `test_only: true` require a synthetic target catalog with the fixture marker `content/.picross-test-catalog`. For Git targets, the exact marker must be bound in the target HEAD; a marker only in the working tree grants no admission there. Synthetic fixtures without Git use the same marker bytes from their own target directory.

**Refs and limits.** A ref holds exactly `file,bytes,sha256`: a safe relative file path, the positive actual length and SHA-256. No links or aliases, path traversal, device paths or hidden source resolution. Limits: definition 2 MiB, manifest 1 MiB, proof 64 MiB, one image 32 MiB, text evidence 64 KiB. UTF-8 and closed JSON forms apply. Export copies only referenced files and fully checks the written input.

**Consistency.**
- Definition and mode must match: mono has exactly one used foreground colour, color two to eight. The distinct occupied cell values count; an unused palette entry does not. Contradictions stop export, planning and first registration before any write.
- The palette holds exactly the colours used; clues and solution matrix are consistent. The final reveal address and name match entry and metadata.
- An independent verifier confirms full deduction and exactly the final raster. Use existing valid evidence; no new search production just for origin admission.

## Rights, image quality and the actual decision

`rights` holds exactly `author,usage_basis,source,changes` as non-empty texts; the current notice contains this needed information. The reveal PNG/SVG is checked against the applicable size, alpha, safety and image rules. A selected background must match a profile allowed by the [background contract](PUZZLE_BACKGROUNDS.md#hg31-two-closed-image-profiles) and the target capability; `none` and `standard` carry no artificial texture. The actual choice or the actual waiver must follow from the decision.

**`quality.review`** holds JSON with `actor,timestamp_utc,statement,criteria`. `criteria` carries exactly Q-R04, Q-H01 and Q-H02; each finding has `result=fulfilled|borderline|failed`, a boolean `accepted` and a non-empty `reason`.
- A borderline case needs an actual explicit acceptance. A negative editorial verdict stays negative and needs its actual explicit acceptance. Unchecked stays blocked.
- The integrator computes the edge rule and the technical palette distances freshly. Negative findings need exactly their explicitly documented exceptions: `criterion=frame` or `palette:<id1>:<id2>`, plus `actor,timestamp_utc,statement,evidence`. No blanket force approval.

**`approval.checks`** carries exactly `reveal,motif,raster,palette,hint_legibility,background,final_content,integration`, each true as a documented actual acceptance. `evidence` binds the real decision text. `selection_sha256` is the canonical hash of the full manifest without `approval`. Existing valid decisions may be taken over; a technical hash, invented text or silence is no human approval. New creative bytes need a matching actual decision. The technical limits alone do not replace a direct image review per the [image type norms](images/README.md).

## PW-FIND: decisions up to integration

The v3 finalizer delivers `picross-integration-input-v2`; the older v1 input keeps its closed review contract. In v2, `quality.review` holds the four chosen parts (`components`), parameters, briefing, instructions still in force (`instructions`), concrete `findings` and the actual final statement. The technical exception also binds `definition_sha256`. The check compares the selected product bytes with the manifest.

Finalizer, export and integration keep all still relevant finding acceptances and handling instructions from every production phase. In the v2 input, the full chosen finding scope is checked. Verdict, actual acceptance and handling stay separate and bound to the chosen content. [Quality §6.1](PUZZLE_QUALITY.md#61-pw-find--befundentscheidungen-in-allen-phasen) defines their domain effect. A finding that is accepted and covered must not block again; other technical prerequisites, rights, content bindings and the actual final acceptance stay.

The data belongs to the current integration input. It becomes neither a second runtime authority nor a new permanent production file. Required product and rights evidence and technical exceptions stay; normal completion and cleanup follow [RI-ONE §5](PUZZLE_INTEGRATION_SINGLE_PATH.md#5-completion-and-production-closure). A handling instruction is no automatic order for a later game or editor change.

## Call and output

```text
python -m tools.puzzle_production.authoring_builder prepare-integration --input <final-input> --output-dir <new-input>
python -m tools.puzzle_production.target_adapter inspect --input <input>
python -m tools.puzzle_production.target_adapter export --input <input> --output-dir <new-export>
python -m tools.puzzle_production.target_adapter verify-export --input <export>
python -m tools.puzzle_production.target_adapter plan --input <input> --checkout <checkout>
python -m tools.puzzle_production.target_adapter register --input <input> --checkout <checkout>
python -m tools.puzzle_production.target_adapter recover-registration --checkout <checkout>
```

`prepare-integration` and `export` are the same current checked handover, not creative production and not a converter for old ZIPs. The commissioned producer assembles the final input from the existing valid payload and decisions. Separate inspect/verify calls are available for targeted diagnosis; they are no redundant routine duty before a register that checks everything anyway. A fresh read-only plan stays useful before authorized writing; register plans again itself. API: `catalog_integration.integrate(input, checkout, apply=False|True)`. An occupied ID with different content is a concrete conflict; use the own raster or image maintenance per PE.

## Creative tools and domain quality

The procedures for direct import, fixed motif-faithful correction, manual derivation, accepted pixel template and paired profiles stay creative tools. Current preparation checks allowed masks and budgets during the concrete operation, and complete current final proofs. Production evidence or historical work files are no new admission. These tool-specific work forms are no alternative catalog exporters and no origin allowlist of the integrator. Authorizations must not lift independent hard content gates. A paired profile alone proves neither R4 necessity nor a difficulty label.

New regular production follows [Authoring](authoring/PUZZLE_AUTHORING.md), [PW-B](../tools/PW_B_CONTRACT.md), the [fixed raster correction](FIXED_RASTER.md) and the commissioned phase. Do not re-produce existing valid images or proofs. Image format and correction authority from current main stay. Old WIP is no compatibility target and is never converted automatically.

## PW-RETIRE: closing the current production

After a confirmed main merge, check the full commit and a freshly updated origin/main. The closure compares single record, selected originals and runtime row in the bound main tree. The matching work bytes come from the own confirmed work ref.

```text
python -m tools.puzzle_production.target_adapter retire-production --checkout <checkout> --integrated-commit <main-SHA> --puzzle-id <pz-ID>
```

**No new closure notice.** Current PE-EDIT2 backgrounds have no mandatory `.txt` at the background stem. `retire-production` checks the selected live image, source and runtime state and the actual bytes belonging to it against confirmed `main`; an existing historical background `.txt` is checked byte-identical, and so is its absence. No artificial text file, retroactive origin statement or extra closure formality. The reveal notice still required and rights or licence texts that actually exist stay protected. This compatibility principle lifts no foreign-work, main, byte or recovery guards.

The pointer goes only if it points exactly to a selected completed revision; new or open work and foreign bytes stay. Unknown files inside selected work block before deletion. A partial removal is reported honestly and can be repeated against the same main anchor; a full repetition is a write-free no-op. No new historical permanent file.

Standalone current image or raster changes use the targeted editor. Their selected completed work files can be cleaned up through the same selected closure path after actual main evidence; existing current rights and images stay. The old `retire-reveal-production` and `retire-background-production` receipt paths are superseded.

## Catalog profiles for final images

The first integration prepares two profiles from the chosen original. The registration journal binds seven targets, nine with a chosen background. An occupied identical entry ends as a no-op before the derivation. Recovery uses the already bound write sides and checks foreign bytes before every change.

## First registration with editorial approval

PW v5 emits `picross-integration-input-v3`, extending v2 with `editorial` (note, decision, binding). The digest covers the PW-B note and actual final decision together. The v3 review also requires `final` with the original decision `binding`, `motif_bytes`, `motif_rights`, `crop_protection` and `background_bytes` (original before preparation). Use null for absent rights, protection or background. For standalone intake, reconstruct the PW final scope from this review, the delivered selection and the complete note. Recompute the same final binding as PW and compare it with both the decision and the review. Reject incomplete evidence. Check the approval evidence, metadata and reveal bytes. The selection digest includes editorial. Build both sections with `motif_info.package` against the final ID, name, category and label, revision 1 and registered reveal reference. Check the 128 KiB v2 record before applying the existing journal. Completion binds info_context and info_digest. On interruption recover the same journal, then check delivery and read back. A replay cannot replace a subsequent correction. Keep registry v9 free of both sections. German source discovery needs no translation.

Only the outstanding pz-eiffelturm generation (legacy_source and pinned reveal in authoring_info) retains live v1 registration. Historical evidence and isolated fixtures keep their original contracts. Stop on any other missing pair. Confirm the transition with the owner before merge.
