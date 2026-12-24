# Campaign map

Document ID: `CAMPAIGN-MAP`. Owns the chapter view, node display, tooltips and
its navigation. Rules: [CAMPAIGN](CAMPAIGN.md). Data and access:
[CAMPAIGN_DATA](CAMPAIGN_DATA.md). Book, capture and motion:
[BOOK_INTEGRATION](BOOK_INTEGRATION.md). Delivery status:
[#935](https://github.com/venomenon328/picross/issues/935). This contract is
approved, not evidence of an implementation.

## Isolated test mode

Start the Windows player with `--picross-campaign-test=reise` or append
`?picross-campaign-test=reise` to the web player URL. Replace `reise` with
1–32 lowercase ASCII letters, digits or hyphens, beginning with a letter
or digit. Reuse the name to continue the test. The guest saves, recent
marker and choices live below `user://campaign-test-reise`. Sign-in is
disabled. A combined time and campaign test request refuses startup.
Without the campaign switch the normal free catalog remains active.

The two [example routes](CAMPAIGN_DATA.md#source-file) exercise branching,
goals with their masters and chapter travel. The second one has the full start
configuration. The bonus thresholds require a larger tour. The book probe
supplies a synthetic eligible tour for the choice and restart check.

## Page and layout

A chapter fills one double page. The regional map is a passive background
drawing without text, state borders or motif spoilers. Nodes, paths, names and numbers are real UI.

- Each chapter has its own arrangement from its data. No layout code depends on
  a chapter ID. Goals sit at the plausible place of their motif on the map.
  Other nodes are arranged for a readable route, not for geographic accuracy.
- Positions refer to the safe area of each page after projection, page margins,
  heading, navigation and footer. No node lies in the fold. A path may cross it.
- Nodes have a hit area of at least 44×44 at UI 100 and 55×55 at UI 125, with
  at least 8×UI between hit areas. This holds for 1280×720 at UI 125.
- At least one third of each page's safe area stays free of nodes and paths for
  the drawing. The map keeps its main decoration there.
- The drawing never reduces the legibility of nodes, paths or text.

### Map image profile

Use one 2112×1148 sRGB PNG at `game/art/campaign/<map>.png` per spread.
Keep a source and rights notice with the file, including author, origin,
permission, edits and the final file digest. The test placeholder is a grid
and compass drawn by the game and needs no external image.

The game fits the image to the width of the centered 2.4:1 node frame,
preserves its aspect ratio and clips at the heading and footer. Measurements
in viewport pixels from the Windows book probe, rounded to the nearest pixel,
give the following working areas.

| Window | UI | Node frame | One page | Hit side |
| --- | --- | --- | --- | --- |
| 1280×720 | 125% | 1029×429 | 452×429 | 55 |
| 1920×1080 | 100% | 1576×657 | 692×657 | 66 |
| 2560×1440 | 100% | 2113×881 | 928×881 | 66 |

Keep essential art within source rows 134–1013. The left 43.9% and right
43.9% of the frame are the page areas. Keep the central 12.2% clear for the
fold. The normalized node position locates the hit square within the page
minus its side length. At the smallest layout the center travels about
397×373 pixels. Allow for node outlines, signs and routes at all three sizes.
The geometry probe checks both layouts and the free fraction on each page.

## Nodes and paths

| State | Display |
| --- | --- |
| Locked | Muted outline; miles stay visible |
| Open, new | Full outline with miles |
| Begun | Existing begun symbol with miles |
| Solved | Small earned picture; miles marked as earned |

Goals and masters have their own outlines, distinguishable without color.
A master lies behind its goal at the end of an arm, joined by one path. Until
the goal is solved, its tooltip names the path as the unmet condition, then the
missing miles.
Miles use small milestone marks, never stars. Solved nodes may show best stars
only in the tooltip. Paths are drawn lines in the established
[drawing style](UI_DRAWING_STYLE.md): firm once their start is solved, faint
before. Arm signs stand at the junction.

The heading shows chapter name, earned and available miles, and the condition
for travelling on. A locked chapter shows its condition instead of node details.

## Tooltip

Every node uses the common [tooltip style](HAND_DRAWN_UI.md) with a picture
area. It opens on hover and on keyboard focus and stays inside the window.

| Line | Content |
| --- | --- |
| Title | Motif name after the first completion, otherwise no name |
| Preview | Question mark when new, the player's own marks when begun, the earned picture when solved |
| Status | New, begun or solved; best stars when solved |
| Dimensions | Width × height |
| Difficulty and miles | Level name and miles |
| Locked | The first unmet condition with progress |

Never show the sheet number, category, puzzle ID or any other hint to an
unsolved motif. A repeated attempt keeps name and earned picture. Load pictures
on demand from the existing catalog profiles and release them with the view.

## Navigation

- The map is the first view of the campaign and opens the chapter of the recent
  puzzle, otherwise the furthest open chapter.
- Page arrows turn between chapters with the existing page motion, including the
  next locked chapter. Later chapters are not reachable by turning.
- The heading group offers map and catalog as a pair. Settings, help and quit
  stay as they are.
- Opening uses the existing book route and barriers. Returning leads to the view
  the puzzle was opened from, with chapter, focus and selection kept.
- A locked node takes focus and shows its tooltip but opens nothing.
- One access check guards map, catalog, resume, repeat and any other route
  before a session is activated.
- After a completion, newly opened nodes are emphasized until the map is left.
- The [jump to a save problem](CATALOG_PRESENTATION.md#ke-d05--fehler-bedienung-und-tooltips)
  opens the catalog at the affected card. Its return leads back to the map.

## Bonus choice

With 330 to 419 stars and the completed world tour, the bonus page offers both
chapters. The choice needs one confirmation and names the second threshold.
From 420 stars both open without a choice.

## Route share

After the own first choice, the tooltip of a junction may show the share of each
arm according to [route statistics](CAMPAIGN.md#71-route-statistics). Without
available numbers the line is absent, without an error message.
