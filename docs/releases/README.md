# Product versions and release notes

This is the editorial source for product milestones in [#1246](https://github.com/venomenon328/picross/issues/1246). The [update contract](../tools/PRODUCTION_UPDATES.md) owns installable versions, signatures, channels and recovery. No tool reads this page as permission to publish.

| Product | For users | For maintainers |
| --- | --- | --- |
| PG · Picross | [Spiel](PG.md) | [Technik](PG-TECH.md) |
| PW · Produktionsassistent | [Werkstatt](PW.md) | [Technik](PW-TECH.md) |
| PE · Bestandseditor | [Editor](PE.md) | [Technik](PE-TECH.md) |

## Machine-readable policy

Read the single JSON block as UTF-8. Keys are closed. Product keys select the file pair above. The approved ranges below govern the initial numbering of the retrospective entries. The targets are outside those ranges.

```json
{
  "schema": "picross-product-versions/v1",
  "number": "MAJOR.MINOR.PATCH",
  "increments": {
    "major": "owner-approved stable generation or subsequent incompatible generation",
    "minor": "coherent product milestone",
    "patch": "selected improvement, content collection or fix within a milestone",
    "build": "no product version increment"
  },
  "products": {
    "PG": {
      "retrospective": {"first": "0.1.0", "last": "0.5.9", "count": 30},
      "target": {"version": "0.6.2", "state": "planned", "issue": 1423},
      "current": {"version": "0.6.0", "build": "0.1.128", "source": "ec91b8d993846063fd00b46e5ecefed14df41cd3", "release": "https://github.com/venomenon328/picross/releases/tag/pg-v0.1.128"}
    },
    "PW": {
      "retrospective": {"first": "0.2.0", "last": "0.6.1", "count": 15},
      "target": {"version": "0.7.2", "state": "planned", "issue": 1423},
      "current": {"version": "0.7.0", "build": "0.1.93", "source": "a7817e1fa6e47a69979d43272d30633524f5da3f", "release": "https://github.com/venomenon328/picross-pw/releases/tag/pw-v0.1.93"}
    },
    "PE": {
      "retrospective": {"first": "0.3.0", "last": "0.6.2", "count": 10},
      "target": {"version": "0.7.2", "state": "planned", "issue": 1423},
      "current": {"version": "0.7.0", "build": "0.2.67", "source": "a7817e1fa6e47a69979d43272d30633524f5da3f", "release": "https://github.com/venomenon328/picross-pe/releases/tag/pe-v0.2.67"}
    }
  }
}
```

## Retrospective boundaries

Preserve the original cuts in chronological source order. Each row gives the number of cuts per minor line, starting at patch zero. Freeze the resulting pairs after the initial editorial review. A planned target is an approved number only. It grants no release authority.

| Product | Minor lines in order | Cuts per line | First cut of the last line |
| --- | --- | --- | --- |
| PG | 0.1–0.5 | 1, 6, 8, 5, 10 | Ein eigener Windows-Startbildschirm |
| PW | 0.2–0.6 | 3, 5, 2, 3, 2 | Korrekturen vergleichen |
| PE | 0.3–0.6 | 3, 2, 2, 3 | Änderungen sammeln und veröffentlichen |

## Choosing a number

- Compare decimal triples numerically within one product, without leading zeroes. Increase the selected field by one and reset lower fields to zero. Retrospectives begin at the first number recorded for that product. They deliberately avoid reusing published installer numbers for that product.
- Before 1.0, use a minor for a new stage of use, including a major redesign. Use a patch for a smaller editorial cut worth explaining on its own. Routine builds, isolated puzzle additions and internal refactors can accumulate without a new public number. This is a product convention and conveys no API compatibility guarantee. Assess content with the [content rules](#assessing-content-and-builds).
- Use the immutable key `product + version`. Never recycle a published number. Reserve 1.0.0 for an explicit decision on the stable product. PW and PE share one milestone by decision. Each keeps its own history, approval and subsequent cadence. The authoring format, Godot version, save schema and difficulty method have independent numbers.

## Record format

- Each product has two German Markdown logs. Join records by the exact heading `## X.Y.Z`, newest first. The next line after the blank is `Status · YYYY-MM-DD · Title`. The two lines must match across both files. Use one paragraph per audience. Only the technical file adds a source line with full commit URLs, oldest to newest, ending at the cut. The first entry starts at project inception for that product. Each subsequent cut covers selected changes since the previous cut, exclusive. One change may affect two products.
- `Rekonstruktion` means an editorial number applied to integrated source. The date is the UTC commit date of the cut. No tag, release date, download, test result or acceptance is implied. Never feed these numbers into an installer or retroactively create artifacts. Historical implementation details apply only to their cut.
- `Veröffentlicht` requires a confirmed official release. Use its UTC publication date and add the actual build reference to the technical entry. Keep pending copy above the numbered entries under `## Ausblick`. Never count it or list it as available. On promotion replace the outlook with the dated pair and review the next outlook separately.
- Write the user text for the person playing, producing or editing. Lead with the task, visible benefit or changed action. Mention limitations, lost compatibility or required action in plain German. Avoid internal codes, claims of speed without measurement and promises about planned features.
- Write the technical text for maintenance. Name affected components, the behavioral delta and relevant data, compatibility or rollout boundaries. Link the integrated changes. Distinguish tests from implementation and avoid copying review transcripts.

## Promoting a build

1. A target is null or an object with a version string, state (`proposed` or `planned`) and positive issue number. Confirm scope and owner approval before promotion. For [PG](https://github.com/venomenon328/picross/issues/1176) include the accepted navigation change and review the full delta since the last cut. For the inaugural public notes also recap the language choice, motif texts and catalog improvements since the previous public build. Identify recap items separately from the delta. For [PW and PE](https://github.com/venomenon328/picross/issues/1227) wait for the agreed changes and the joint UX acceptance. A design study or a single fix is insufficient.
2. Select the actual approved source and its matching build. Use the existing [PG](../operations/WINDOWS_GAME_APP.md), [PW and PE](../tools/PRODUCTION_UPDATES.md) processes. Keep the start anchors, numeric build lines, build tags and reservations intact. Do not predict a patch number. A draft, an unresolved inventory conflict or an unverified source cannot qualify. Resolve it through the authorized recovery path first.
3. With release authority, designate the verified delivery as the official milestone. Use the public label `Product X.Y.Z (Build A.B.C)` in release communication, optionally with the derived [four-part label](#four-part-product-label). Record the product version separately from the technical version. A verified existing build can be designated without rebuilding. An in-app label would require a separate implementation. A Windows release says nothing about a live web deployment.
4. In one documentation change per milestone, publish both texts, clear the target and set `current` to an object with exactly four nonempty strings. Use `version` for the product triple, `build` for the actual installer triple, `source` for the full lowercase 40-hex source commit and `release` for the confirmed HTTPS distribution release URL. Preserve this binding in the technical log. For PW and PE read the manifest source, since the distribution tag points to an anchor. Verify both releases before announcing the shared milestone. Record any partial delivery separately until then.
5. Check pair equality, chronological source order, unique increasing versions, links and scope against the integrated changes. Keep `current` null until the first official designation under this convention. Subsequent routine builds do not move it. Never infer the public version from the highest tag or the most recent retrospective.

## Four-part product label

Decided in [#1423](https://github.com/venomenon328/picross/issues/1423). The label `MAJOR.MINOR.PATCH.BUILD` names one product version together with one actual build in a single readable form. It is derived for communication and planning only. It is no identity, no fifth register key and no installable version.

**Derivation.** For one product, take:

1. the product triple `MAJOR.MINOR.PATCH` in effect for that build: the latest version officially designated for this product at or before this build. Routine builds after a designation inherit it until the next designation;
2. the actually bound technical build `A.B.C` of the same product: a published, non-draft release whose manifest source and version are verified under the [update contract](../tools/PRODUCTION_UPDATES.md).

The label is `MAJOR.MINOR.PATCH.C`. The fourth field is numerically the third field of that build and nothing else. Example: PE product 0.7.0 and build 0.7.80 give `0.7.0.80`. This names product 0.7.0 and the concrete build 0.7.80.

**Counting.**
- The fourth field is no counter of its own. It advances only when the product's existing publisher issues a new build for a changed payload. An identical payload creates no build, and a retry of the same candidate counts nothing.
- Product major, minor and patch steps never reset it. A product step resets only the lower product fields, as in [Choosing a number](#choosing-a-number).
- PG, PE and PW count separately, each in its own build line.
- Reserved and historical gaps and line changes stay as they are, for example PE 0.2.66, PG 0.1.129 and the never-issued PG 0.6.130. No new numbering claim follows from them.
- The technical major and minor may differ from the product's. PG product 0.6.0 with its bound build 0.1.128 is `0.6.0.128`. This form applies under this convention only and only to that bound build.

**Status.**

| Case | Communication |
| --- | --- |
| Product version designated and build verified | `X.Y.Z.C`, for example "Picross 0.6.0.128" |
| Planned target, or product assignment not yet designated | Product triple with `geplant` or `nicht bestätigt`. A computed four-part value is a preview only and never a delivery. |
| Reconstruction or other version without a bound real build | Three-part only. Never invent a fourth number. |
| Draft, incomplete, unverified or rejected build | No label. Never infer a delivery from the highest tag. |

**Separation from technical identity.**
- MSI/EXE version, tags, signed manifest, product and upgrade codes, installer, update comparison, release inventory, channel and fingerprints keep their existing three-part or current format.
- Never pass a four-part value to a publisher or installer as a version argument, or to an updater as a comparison value. Numeric comparisons stay on the three-part technical version of one product.
- The JSON register keeps its closed keys, its three-part `number` field and the meaning of `target` and `current`. `current.build` stays the officially designated milestone build. Later routine builds do not move it. For current build communication, read the product version here and the verified build from its release, and derive the label from both.
- `product + MAJOR.MINOR.PATCH` stays the key of the paired logs and the register. The label applies to future communication and planning. Existing headings, dates, commit and release bindings and reconstructions stay unchanged. No retagging, republishing, version migration or bridge installation.
- An in-app label, an automated release title or a technical four-part installer or manifest contract is not part of this convention.

**Examples** (public release metadata on 2026-12-21, main `2e274981228499f103280a348feac36822aeb492`):

| Case | Product | Build | Label |
| --- | --- | --- | --- |
| Current builds under the designated milestones (register `current`: PE and PW 0.7.0 per [#1227](https://github.com/venomenon328/picross/issues/1227), PG 0.6.0) | PE 0.7.0 · PW 0.7.0 · PG 0.6.0 | 0.7.80 · 0.7.114 · 0.6.135 | `0.7.0.80` · `0.7.0.114` · `0.6.0.135` until a later version is designated |
| Ordinary next build of a confirmed product | PE 0.7.0 | 0.7.81, only if actually published | `0.7.0.81` |
| Hypothetical patch, minor, major | PE 0.7.1 · 0.8.0 · 1.0.0 | 0.7.82 · 0.7.83 · 0.7.84 | `0.7.1.82` · `0.8.0.83` · `1.0.0.84`, each only after an explicit product decision and a verified assigned build. This is no commitment. |
| Same fingerprint or identical retry | unchanged | no new build | unchanged label |
| Open target | PG 0.6.2 planned | none designated | `0.6.2 (geplant)` |
| Historical reconstruction | PG 0.5.9 | none | `0.5.9` |
| Different technical line | PG 0.6.0 | 0.1.128 | `0.6.0.128` |
| Product step without build reset | PE 0.7.0 → 0.7.1 | 0.7.81 → 0.7.82 | `0.7.0.81` → `0.7.1.82`, never `0.7.1.0` |
| Incomplete or invalid build | any | PG 0.1.129 (permanent draft), an unverified or rejected candidate | no label |
| Separate product counting | PE 0.7.0 · PW 0.7.0 | 0.7.80 · 0.7.114 on the same source | different fourth fields, never aligned |

## Assessing content and builds

- **Build:** routine changes, single puzzles (including single motif revisions) and purely technical work without notable gain in use raise none of the three product fields. Changed payloads still pass through the technical build count.
- **Patch:** a coherent improvement that users, producers or editors can recognize, a substantial fix or a larger coherent puzzle integration or revision can justify its own editorial cut. Justify scope, significance, affected product area and the actually delivered or integrated state. There is no mechanical threshold and no patch per puzzle, file, PR or build. Bundle small changes. Evidence larger content amounts by unique registered puzzle IDs, their share of the stock and the actual quality and extent of revisions. Single image files never count as single puzzles.
- **Minor:** pure puzzle integration and pure puzzle revision never raise the minor, however large. A new stage of use, an independent feature package or a substantial rebuild can justify a minor regardless of content.
- **Major:** a separate decision. Never infer it from build count or content amount.
- With more than one patch step, each step needs its own editorial cut with an actually delivered state. Never backdate or invent a release.

## Decided targets

The owner [decided](https://github.com/venomenon328/picross/issues/1423#issuecomment-7927059551) the patch levels from the [assessment](https://github.com/venomenon328/picross/issues/1423#issuecomment-7926308133). Each target is an approved number with two cuts. It is no release, no build designation and no `current` change. Promotion, release notes and any designation of a build need their own authority.

| Product | Target | Cuts and the delivered state each one ended with |
| --- | --- | --- |
| PG | 0.6.2 (register target) | 0.6.1 stock revision, ended at build 0.6.134 · 0.6.2 languages, solution replay and collection, ended at build 0.6.135 |
| PE | 0.7.2 (register target) | 0.7.1 language management, ended at build 0.7.76 · 0.7.2 palette editing, ended at build 0.7.78 |
| PW | 0.7.2 (register target) | 0.7.1 fixes after the atelier start, ended at build 0.7.104 · 0.7.2 rasters and palettes, ended at build 0.7.113 |

All three targets are entered in the register as `planned` with issue 1423. For PE and PW, `current` stays the 0.7.0 milestone from [#1227](https://github.com/venomenon328/picross/issues/1227) with builds 0.2.67 and 0.1.93, recorded in [#1272](https://github.com/venomenon328/picross/pull/1272).
