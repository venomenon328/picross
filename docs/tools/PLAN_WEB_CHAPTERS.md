# PLAN-WEB chapter overview

Scope: presentation and read-only selection in the planning website's **Kampagne**
view and the shared unreserved puzzle filter. [PLAN-WEB](PLAN_WEB.md) owns
report sources and publication. [PLAN-WEB-WRITES](PLAN_WEB_WRITES.md) owns
reservation state and mutation.

## CHAPTER-01 · Shared reservation basis

For each chapter, derive one current set from the full report inventory and the
successfully read reservation state: visible integrated puzzles whose
`ReservationView.validity` is `valid` and whose `chapter_id` is this chapter.
Use puzzle IDs once. Use that same set for:

- the prominent reservation count and progress towards the planning target;
- all five L1–L5 counts, the three mile counts and the three familiarity counts;
- the master candidates and their L5 share;
- the category, variant, longest-side, difficulty, mile and familiarity distributions;
- every list opened from these counts, distributions or existing chapter-title
  distribution entry points.

Normal content filters, including the comment-only filter, do not restrict this
set or its lists. The chapter filter still chooses which chapter cards are shown.
An absent, loading, failed, unconfirmed or incompatible live state is not an
empty set. Never infer current reservations from retired snapshot preferences.

Passend and Denkbar apply chapter suitability to the shared filtered inventory.
A puzzle may occur in multiple suitability pools, including when reserved
elsewhere and the unreserved filter is off. Motivideen retain their own
applicable filters and never enter reservation, difficulty or master totals.

Explain the distinction once near the relevant filters, for example:
**„Vormerkungszahlen, Fortschritt und Verteilungen zeigen alle gültigen
Vormerkungen unabhängig von den Filtern.“**
Do not rely only on a footer, tooltip or color.

## CHAPTER-02 · Card hierarchy and navigation

| Position | Required presentation |
| --- | --- |
| Heading | Full-width chapter name, with room for two lines and natural wrapping. |
| Main row, left | The strongest number: `N / target`, labelled **„Rätsel vorgemerkt“**. |
| Main row, right | The chapter illustration, readable at a compact size; roughly 80–100 CSS px is a starting point, not a fixed layout gate. |
| Progress | A slim bar and concise planning-gap or over-target text. |
| Master candidates | One control **„Meisterkandidaten n / 3“** with the L5 share below. The denominator is `targets.master`. |
| Difficulty | Five consistently placed L1–L5 controls, clearly based on the reserved puzzles. |
| Miles | Three controls for one, two and three miles, each `N / target` from `targets.miles`. |
| Familiarity | Three controls **Vertraut**, **Selten gezeichnet** and **Offen** (`familiarity` is null). |
| Distributions | A visible **„Verteilungen ansehen“** control. |
| Suitability | Smaller but directly visible, clickable **Passend**, **Denkbar** and **Motivideen** counts. |

Clicking the main count opens all reserved puzzles of that chapter. A difficulty,
mile, familiarity or master candidate control opens exactly its subset. The distribution dialog is titled
**„<Kapitel> · Verteilungen der vorgemerkten Rätsel“** and shows its current count.
Each category, variant, size, difficulty, mile or familiarity row opens exactly
its corresponding reserved subset. Mile rows also show their target. Preserve the existing detail images and dialog navigation.

Derive the target from `targets.regular + targets.master`; do not hardcode a
new quota. [Miles and familiarity](PLAN_WEB.md#planungsziele-meilen-und-bekanntheit-kamp-p)
follow the planning contract. Keep **Planziel** visible as the meaning of the denominator/bar.
For a positive gap, show **„Noch N bis zum Planziel“**; at equality
**„Planziel erreicht“**; above it **„N über dem Planziel“**. Preserve the real
numerator, e.g. 30 / 28; cap only the graphical bar. This is planning progress,
not a campaign-completion percentage.

**Master candidates** are the chapter's valid reservations in color from L4, the
[expected master form](../game/CAMPAIGN.md#21-route-network). This count is the
only exception to deriving anything about masters from L4/L5. It assigns no role
and marks no puzzle as a master. Without a current reservation state it shows no
number and stays disabled. Do not otherwise derive master assignments from
L4/L5 or create difficulty, category or familiarity warnings without defined targets.

Keep comparable card widths: four columns when space permits, then fewer
columns down to one without clipping. Geographic and bonus cards use the same
scale; two bonus cards do not stretch merely to fill the whole row. Align
corresponding content within a row while allowing long names. Keep readable
text, keyboard focus and clear individual hit targets. Do not turn a card with
multiple actions into a competing whole-card click target.

The existing chapter array order remains the display order. No new chapter
sort selector or automatic reordering belongs to this change.

<a id="chapter-03--unreserved-suitability-filter"></a>

## CHAPTER-03 · Unreserved puzzle filter

**„Nur noch nicht vorgemerkte Rätsel“** is a regular checkbox in the filter form
in Kampagne and Bestand. It starts off, combines with the other puzzle filters
and needs no editing permission. Kampagne and Bestand share the setting.
Motivideen hides and ignores the checkbox. Returning restores the choice unless
the user resets the filters, which clears it in every view.

Apply it once to the integrated puzzles. Campaign Passend/Denkbar counts and
lists, the inventory list and sorting, puzzle filter statistics and the
category-by-difficulty matrix with its cell lists all use the same selection.
Count each puzzle only once in the inventory, even if it suits multiple chapters.
The full chapter reservation basis, planning targets and ideas are independent.

| Reservation in compatible current state | Included when enabled |
| --- | --- |
| No reservation entry | Yes |
| `validity=cleared` | Yes |
| `validity=valid`, in any chapter | No |
| `validity=needs_review` | No |

A missing, loading, failed, unconfirmed or incompatible current state makes
the filtered puzzle results unavailable, including counts, statistics and open
lists. Keep the choice checked. Turning it off restores static puzzle results.
A fresh compatible state reapplies the same choice. Filtering makes no API
request.

## CHAPTER-04 · State and refresh

Use the existing state sequencing, report binding and refresh lifecycle from
[PLAN-WEB-WRITES](PLAN_WEB_WRITES.md#vormerken-eines-rätsels).
Recompute from current sources on redraw, including open dialogs and dialog
history; do not retain a stale captured subset after editing or a fresh read.

| State | Reservation presentation |
| --- | --- |
| Loaded, no reservations for the chapter | Real zero count and zeros in every split; dialog: **„Noch keine Rätsel vorgemerkt“**. |
| Loaded, only reservations needing review for the chapter | Zero valid reservations; **„Keine gültigen Vormerkungen“** and the existing attention path. |
| Loading | A loading state; no asserted current count or gap. |
| Failed read or unconfirmed write outcome without reliable readback | **„Vormerkungen nicht verfügbar“** or the existing precise status; no current zero counts or gap. |
| Incompatible report | Existing stale-report guidance; no mixing new state with an old report. |
| `needs_review` | Separate attention/removal path, including intentionally stored provisional reservations for previous recommendations; excluded from valid chapter totals, not deleted or treated as freely unreserved. |

A definitively rejected write follows the existing error/refresh contract;
its rejection alone does not invalidate a previously valid compatible read
state. An authorization error is not an unconfirmed mutation.

After confirmed set, move or clear operations or a fresh compatible read,
update the chapter reservation aggregates and the shared filtered inventory.
Preserve the protection against delayed reads overwriting a newer accepted
state. Returning from a detail or re-opening a list resolves the current
selection or reservation subset again.

## CHAPTER-05 · Illustrations

Provide one thematically appropriate illustration for each current chapter ID.
Use a consistent colored-pencil style with fine graphite contours,
light hatching, a transparent background and comparable visual weight. One
recognizable main motif per image should remain clear at the displayed size.
Place it next to the main number, below the full-width title; keep it separate
from text and charts. Numbers and labels remain real UI elements.

The following motifs are the approved starting selection. Drawing composition
and restrained color choices are implementation details within these motifs;
they do not commission puzzle production or redefine a chapter's geography.

| Stable chapter ID | Motif |
| --- | --- |
| `nordeuropa` | Lighthouse on a rocky coast |
| `westeuropa` | Dutch tower windmill with a gallery |
| `mitteleuropa` | Black Forest cuckoo clock |
| `suedeuropa` | Olive branch with a few fruits |
| `osteuropa` | Painted Easter egg |
| `nordafrika` | Date palm with a hint of sandy ground |
| `afrika-suedlich-sahara` | Baobab |
| `west-zentralasien` | Yurt |
| `suedasien-himalaya` | Mountain peak with a short line of prayer flags |
| `suedostasien-festland` | Curved temple gable |
| `suedostasien-inselwelten` | Outrigger boat |
| `japan` | Red torii |
| `china-korea-mongolei` | Five-storey pagoda |
| `ozeanien-pazifik` | Silver fern |
| `nordamerika` | Bison |
| `mittelamerika-karibik` | Stepped Maya pyramid |
| `suedamerika` | Toucan on a short branch |
| `fantasy` | Small curled-up dragon |
| `science-fiction-alienwelten` | Small spacecraft |

The [source and usage note](PLAN_WEB_CHAPTER_ART.md) records the illustration
origins and prompts. The build copies the bound product images.

## CHAPTER-06 · Asset and rollout boundary

Bind illustration resources to stable chapter IDs outside the editorial
chapter objects and their `chapter_basis` hashes. A picture-only change must
not stale puzzle or idea assessments, alter reservation validity or modify
runtime puzzle assets.

The generator takes exactly one regular 256 × 256 RGBA PNG per chapter from
`tools/plan_web/chapter-images/<chapter-id>.png` at the bound source commit.
Report formats from `picross-plan-web-report-v5` on reference the relative path
`chapter-images/<chapter-id>.png` by stable chapter ID. The unchanged bundle
manifest binds those paths and bytes by length and SHA-256. The generator and
validator reject missing, duplicate, foreign or extra chapter images. The ZIP
reader and static proxy allow this dedicated path class. Each image is limited
to 1 MiB.

Preserve previously valid v1/v2/v3/v4 snapshots without chapter artwork.
The operational service imports the same snapshot validator as the activator:
prove that it can read a new illustrated active report as well as the supported
old reports. No new reservation API, data branch format or migration is needed
for the display/filter change.

Before the first live illustrated snapshot, update the operator-managed
service/activator and the actual host's limited static-path configuration.
Only then activate and check the new report/resources/state. The implementation
provides the matching [operations instructions](../../server/plan_web/README.md).
Actual live changes require their separate order; isolated compatibility
checks belong to the implementation package.

## CHAPTER-07 · Scope and acceptance ownership

[PLAN-WEB-I-A](https://github.com/venomenon328/picross/issues/1092#plan-web-i-a)
owns the chapter overview and illustration delivery.
[PLAN-WEB-I-FILTER](https://github.com/venomenon328/picross/issues/1095#plan-web-i-filter)
owns the shared filter across Kampagne and Bestand and supersedes the
campaign-only part of I-A-C04. The existing chapter order remains binding.
