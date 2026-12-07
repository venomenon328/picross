# PLAN-WEB chapter overview

Scope: presentation and read-only selection in the planning website's **Kampagne**
view. [PLAN-WEB](PLAN_WEB.md) owns report sources and publication;
[PLAN-WEB-WRITES](PLAN_WEB_WRITES.md) owns reservation state and mutation.
This is the approved target for [PLAN-WEB-I-A / #1092](https://github.com/venomenon328/picross/issues/1092#plan-web-i-a),
not evidence of implementation or acceptance. The issue owns delivery and checks.

## CHAPTER-01 · Shared reservation basis

For each chapter, derive one current set from the full report inventory and the
successfully read reservation state: visible integrated puzzles whose
`ReservationView.validity` is `valid` and whose `chapter_id` is this chapter.
Use puzzle IDs once. Use that same set for:

- the prominent reservation count and progress towards the planning target;
- all five L1–L5 counts;
- the category, variant, longest-side and difficulty distributions;
- every list opened from these counts, distributions or existing chapter-title
  distribution entry points.

Normal content filters, including the comment-only filter, do not restrict this
set or its lists. The chapter filter still chooses which chapter cards are shown.
An absent, loading, failed, unconfirmed or incompatible live state is not an
empty set. Never infer current reservations from retired snapshot preferences.

Passend and Denkbar retain their suitability meanings and normal content
filters. A puzzle may occur in multiple suitability pools, including when
reserved elsewhere. Motivideen retain their own applicable filters and never
enter reservation, difficulty or master totals. The global inventory summary
and category-by-difficulty matrix keep their existing inventory basis.

Explain the distinction once near the relevant filters, for example:
**„Filter für passende und denkbare Rätsel sowie Motivideen.
Vormerkungen werden vollständig angezeigt.“**
Do not rely only on a footer, tooltip or color.

## CHAPTER-02 · Card hierarchy and navigation

| Position | Required presentation |
| --- | --- |
| Heading | Full-width chapter name, with room for two lines and natural wrapping. |
| Main row, left | The strongest number: `N / target`, labelled **„Rätsel vorgemerkt“**. |
| Main row, right | The chapter illustration, readable at a compact size; roughly 80–100 CSS px is a starting point, not a fixed layout gate. |
| Progress | A slim bar and concise planning-gap or over-target text. |
| Difficulty | Five consistently placed L1–L5 controls, clearly based on the reserved puzzles. |
| Distributions | A visible **„Verteilungen ansehen“** control. |
| Suitability | Smaller but directly visible, clickable **Passend**, **Denkbar** and **Motivideen** counts. |

Clicking the main count opens all reserved puzzles of that chapter. A difficulty
control opens exactly its subset. The distribution dialog is titled
**„<Kapitel> · Verteilungen der vorgemerkten Rätsel“** and shows its current count.
Each category, variant, size or difficulty row opens exactly its corresponding
reserved subset. Preserve the existing detail images and dialog navigation.

Derive the target from `targets.regular + targets.master`; do not hardcode a
new quota. Keep **Planziel** visible as the meaning of the denominator/bar.
For a positive gap, show **„Noch N bis zum Planziel“**; at equality
**„Planziel erreicht“**; above it **„N über dem Planziel“**. Preserve the real
numerator, e.g. 32 / 30; cap only the graphical bar. This is planning progress,
not a campaign-completion percentage. Do not derive master assignments from
L4/L5 or create difficulty/category warnings without defined targets.

Keep comparable card widths: four columns when space permits, then fewer
columns down to one without clipping. Geographic and bonus cards use the same
scale; two bonus cards do not stretch merely to fill the whole row. Align
corresponding content within a row while allowing long names. Keep readable
text, keyboard focus and clear individual hit targets. Do not turn a card with
multiple actions into a competing whole-card click target.

The existing chapter array order remains the display order. No new chapter
sort selector or automatic reordering belongs to this change.

## CHAPTER-03 · Unreserved suitability filter

Add **„Nur noch nicht vorgemerkte Rätsel“**, initially off, at the chapter
overview with its suitability-pool scope apparent. It is a public read-only
filter and does not require editing permission.

It affects only the campaign's Passend/Denkbar counts and their lists, combined
with the normal content filters. It does not affect ideas, the complete reserved
set, the target, reservation distributions, global inventory statistics or the
inventory matrix. It is neither shown nor applied in Bestand or Motivideen.
Leaving Kampagne or resetting filters turns this option off.

Evaluate it only against a successfully read, report-compatible current state:

| Reservation state for an otherwise suitable puzzle | Included when enabled |
| --- | --- |
| No reservation entry | Yes |
| `validity=cleared` | Yes |
| `validity=valid`, in this or another chapter | No |
| `validity=needs_review` | No; it remains a reservation requiring attention |
| Current state unavailable | Unknown; do not produce a filtered count or result list |

In particular, `validity != valid` is not the eligibility rule.
A failed state read is not proof that entries are absent.

If state becomes unavailable while enabled, retain the checked choice and
identify Passend/Denkbar as unavailable; show neither zero nor unfiltered
replacement results. Allow the user to switch the option off to read the
static suitability pools. Reapply the same enabled choice after a fresh valid
state. Motivideen and other static content remain usable.

After a confirmed reservation, remove the puzzle from all applicable pools
under this filter. After a confirmed clearing, include it again where the
normal filters and suitability match. Filtering itself performs no mutation,
additional GitHub read, report rebuild or model call.

## CHAPTER-04 · State and refresh

Use the existing state sequencing, report binding and refresh lifecycle from
[PLAN-WEB-WRITES](PLAN_WEB_WRITES.md#vormerken-eines-rätsels).
Recompute from current sources on redraw, including open dialogs and dialog
history; do not retain a stale captured subset after editing or a fresh read.

| State | Reservation presentation |
| --- | --- |
| Loaded, no reservations for the chapter | Real zero count and five zeros; dialog: **„Noch keine Rätsel vorgemerkt“**. |
| Loaded, only reservations needing review for the chapter | Zero valid reservations; **„Keine gültigen Vormerkungen“** and the existing attention path. |
| Loading | A loading state; no asserted current count or gap. |
| Failed read or unconfirmed write outcome without reliable readback | **„Vormerkungen nicht verfügbar“** or the existing precise status; no current zero counts or gap. |
| Incompatible report | Existing stale-report guidance; no mixing new state with an old report. |
| `needs_review` | Existing separate attention/removal path; excluded from valid chapter totals, not deleted or treated as freely unreserved. |

A definitively rejected write follows the existing error/refresh contract;
its rejection alone does not invalidate a previously valid compatible read
state. An authorization error is not an unconfirmed mutation.

Update source and destination chapter counts, difficulty and distribution
subsets and the optional unreserved pools together after confirmed set/move/
clear operations. Preserve the existing protection against delayed reads
overwriting a newer accepted state. Returning from a detail or re-opening a
distribution must resolve the current source again.

## CHAPTER-05 · Illustrations

Provide one thematically appropriate illustration for each of the 17 current
chapter IDs. Use a consistent colored-pencil style with fine graphite contours,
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
| `west-mitteleuropa` | Narrow-gabled half-timbered house |
| `suedeuropa` | Olive branch with a few fruits |
| `osteuropa` | Painted Easter egg |
| `nordafrika` | Date palm with a hint of sandy ground |
| `afrika-suedlich-sahara` | Baobab |
| `west-zentralasien` | Yurt |
| `suedasien-himalaya` | Mountain peak with a short line of prayer flags |
| `suedostasien-festland` | Curved temple gable |
| `suedostasien-inselwelten` | Outrigger boat |
| `ostasien` | Origami crane |
| `ozeanien-pazifik` | Silver fern |
| `nordamerika` | Bison |
| `mittelamerika-karibik` | Stepped Maya pyramid |
| `suedamerika` | Toucan on a short branch |
| `fantasy` | Small curled-up dragon |
| `science-fiction-alienwelten` | Small spacecraft |

Keep the necessary delivery assets and compact origin/usage notes as product
sources. The illustration step uses the available image-generation tooling
during the separately commissioned implementation. No images are generated by
the website or its build. Avoid storing production experiments or review
captures as permanent product assets.

## CHAPTER-06 · Asset and rollout boundary

Bind illustration resources to stable chapter IDs outside the editorial
chapter objects and their `chapter_basis` hashes. A picture-only change must
not stale puzzle or idea assessments, alter reservation validity or modify
runtime puzzle assets.

Use one dedicated, narrowly validated chapter-image path class in the report
bundle. The implementation documents its exact source/delivery paths and keeps
these consistent across generator, browser references, manifest, archive
validation, activator and static proxy allowlist. Every new report contains
exactly one illustration for each report chapter, from the same bound source
commit; reject missing, duplicate, foreign or extra chapter images. Do not
disguise chapter artwork as `pz-…` puzzle resources or open arbitrary files.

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
owns acceptance I-A-C01–C09, implementation tests I-A-T01–T04, the later live
gate I-A-L01 and the work-branch/PR binding. The package includes the unreserved
filter (proposal A). Chapter sorting (proposal B) is excluded.

This contract changes the chapter overview, its dependent dialogs and the
needed illustration delivery. It does not change campaign assignments, game
progress, editorial assessments, authentication, mutation concurrency, other
view layouts or the Godot catalog. A source or documentation check proves no
new UI behavior.
