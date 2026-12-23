# Campaign map

Document ID: `CAMPAIGN-MAP`. Owns the chapter view, node display, tooltips and
its navigation. Rules: [CAMPAIGN](CAMPAIGN.md). Data and access:
[CAMPAIGN_DATA](CAMPAIGN_DATA.md). Book, capture and motion:
[BOOK_INTEGRATION](BOOK_INTEGRATION.md). Delivery status:
[#935](https://github.com/venomenon328/picross/issues/935). This contract is
approved, not evidence of an implementation.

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

## Nodes and paths

| State | Display |
| --- | --- |
| Locked | Muted outline; miles stay visible |
| Open, new | Full outline with miles |
| Begun | Existing begun symbol with miles |
| Solved | Small earned picture; miles marked as earned |

Goals and masters have their own outlines, distinguishable without color.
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

## Bonus choice

With 330 to 419 stars and the completed world tour, the bonus page offers both
chapters. The choice needs one confirmation and names the second threshold.
From 420 stars both open without a choice.

## Route share

After the own first choice, the tooltip of a junction may show the share of each
arm according to [route statistics](CAMPAIGN.md#71-route-statistics). Without
available numbers the line is absent, without an error message.
