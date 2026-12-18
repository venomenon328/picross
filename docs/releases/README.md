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
      "target": null,
      "current": {"version": "0.6.0", "build": "0.1.128", "source": "ec91b8d993846063fd00b46e5ecefed14df41cd3", "release": "https://github.com/venomenon328/picross/releases/tag/pg-v0.1.128"}
    },
    "PW": {
      "retrospective": {"first": "0.2.0", "last": "0.6.1", "count": 15},
      "target": null,
      "current": {"version": "0.7.0", "build": "0.1.93", "source": "a7817e1fa6e47a69979d43272d30633524f5da3f", "release": "https://github.com/venomenon328/picross-pw/releases/tag/pw-v0.1.93"}
    },
    "PE": {
      "retrospective": {"first": "0.3.0", "last": "0.6.2", "count": 10},
      "target": null,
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
- Before 1.0, use a minor for a new stage of use, including a major redesign. Use a patch for a smaller editorial cut worth explaining on its own. Routine builds, isolated puzzle additions and internal refactors can accumulate without a new public number. This is a product convention and conveys no API compatibility guarantee.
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
3. With release authority, designate the verified delivery as the official milestone. Use the public label `Product X.Y.Z (Build A.B.C)` in release communication. Record the product version separately from the technical version. A verified existing build can be designated without rebuilding. An in-app label would require a separate implementation. A Windows release says nothing about a live web deployment.
4. In one documentation change per milestone, publish both texts, clear the target and set `current` to an object with exactly four nonempty strings. Use `version` for the product triple, `build` for the actual installer triple, `source` for the full lowercase 40-hex source commit and `release` for the confirmed HTTPS distribution release URL. Preserve this binding in the technical log. For PW and PE read the manifest source, since the distribution tag points to an anchor. Verify both releases before announcing the shared milestone. Record any partial delivery separately until then.
5. Check pair equality, chronological source order, unique increasing versions, links and scope against the integrated changes. Keep `current` null until the first official designation under this convention. Subsequent routine builds do not move it. Never infer the public version from the highest tag or the most recent retrospective.
