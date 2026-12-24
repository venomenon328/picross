# Campaign data

Document ID: `CAMPAIGN-DATA`. Owns the form of the campaign data, its checks,
the derived access model and the local record of choices. Rules and numbers:
[CAMPAIGN](CAMPAIGN.md). Presentation: [CAMPAIGN_MAP](CAMPAIGN_MAP.md). Delivery
status: [#935](https://github.com/venomenon328/picross/issues/935). This contract
is approved, not evidence of an implementation.

## Source file

`game/data/campaign.json` is the only source. The game reads it directly and
there is no second projection. While this file has an empty chapter list,
the explicit [campaign test mode](CAMPAIGN_MAP.md#isolated-test-mode) uses
two synthetic routes in `game/data/campaign-example.json`. They bind visible
puzzles for play and have their own example names. The validator checks
their layout, references and draft miles. They have no planning chapter IDs.
An invalid campaign file never falls back to the examples. UTF-8, LF, at most 2 MiB, closed objects, no
duplicate keys. Unknown fields or values are errors.

| Object | Exact fields |
| --- | --- |
| File | `format` = `picross-campaign-v1`, `chapters` array in travel order, geographic before bonus |
| Chapter | `id` (the [planning chapter ID](../../tools/plan_web/chapters.json)), `kind` = `geographic` or `bonus`, `status` = `draft` or `released`, `map` (map resource key or null while draft), `nodes`, `junctions` |
| Node | `puzzle` (registered ID), `role` = `start`, `junction`, `way`, `goal` or `master`, `miles` 1–3, `gate` 0–90, `after` array of puzzle IDs, `at` |
| Position `at` | `side` = `left` or `right`, `x` and `y` from 0 to 1 within the safe area of that page |
| Junction | `id` (`[a-z][a-z0-9-]{0,47}`, unique in the file, permanent), `puzzle`, `arms` with two or three rows |
| Arm | `id` (same grammar, unique in the junction), `entry` puzzle ID, `sign` = `familiar`, `rare` or null |

Chapter names and signs are UI texts of the [translation model](../tools/I18N_MODEL.md),
not part of this file. Titles of motifs never appear in it.

## Checks

One Python validator and the game loader enforce the same form. The game
rejects an invalid file as a whole with a visible error and never guesses.

1. Every puzzle is registered, visible and used once in the whole file.
2. `after` names nodes of the same chapter, is empty exactly for `start`, and
   contains no cycle. A `master` has exactly one predecessor, and it is a
   `goal`. A `goal` has at most one successor, and it is a `master`. A `master`
   has no successor.
3. Solving every accessible non-master node repeatedly opens every node of the
   chapter, all goals and masters included. Because access only grows, this
   excludes dead ends for every order of play.
4. Each `junction` node has exactly one junction row. Every arm entry has
   exactly this junction as its predecessor and all its successors are arms.
5. `goal` and `master` have a gate above 0. Other roles have gate 0.
6. A chapter has at least one start, one junction and one goal.
7. Positions keep the minimum distance of the map contract.
8. For `draft`, `miles` equals the value derived from the current rating.
9. `released` requires a map. All released chapters of one kind form an
   unbroken prefix of that kind.

Deviations from the start configuration in CAMPAIGN are reported, not rejected.
The Python validator also reports every goal without a master and every master
that is not in color or is rated below L4.
The regular campaign uses only `released` chapters. Drafts appear solely in the
isolated campaign test mode. Until the activation package, the regular player
shows no campaign at all.

### Released chapters

Compared with the base commit, a `released` chapter keeps its ID, status and
order. Its nodes, junctions and arms are never removed and keep puzzle, role and
entry. `miles` may only rise, a `gate` may only fall, `after` may only gain
entries. Positions, map and signs may change. Every solved state then keeps at
least its former access. New nodes are allowed.

After the campaign start, another geographic chapter needs its own owner
decision: it moves the end of the world tour and could otherwise withdraw bonus
access.

## Access model

A pure model derives everything from the campaign data, the set of ever solved
puzzles, the best stars and the recorded choices. It reads no files and stores
nothing. "Ever solved" is the lasting performance, not the current attempt.

| Result | Content |
| --- | --- |
| Chapter | open or locked with reason, miles earned and available, solved, stars, goal reached |
| Node | `locked`, `open` or `solved`, plus the first unmet condition: `chapter`, `path` or `miles` with current and required value |
| Tour | world tour completed, all solved, all stars, state of the bonus choice |

A profile without confirmed local slots yields no result instead of an empty
one. A blocked slot counts as unsolved and never locks a puzzle that would be
accessible without it.

## Recorded choices

One file per profile and progress space, beside the recent marker:
`campaign-choices.json`, at most 16 KiB.

| Field | Content |
| --- | --- |
| `format` | `picross-campaign-choices/v1` |
| `progress_space` | The space of the profile |
| `junctions` | Object: junction ID to arm ID |
| `bonus` | Chosen first bonus chapter ID or null |

- Record an arm when the first of its junction's entry puzzles has a locally
  confirmed first completion. Record the bonus chapter on the player's explicit
  choice. A recorded value never changes.
- If a junction has no record and **exactly one** of its arm entries is solved,
  record that arm. This covers a new device, a lost file and a failed write.
  With several solved entries and no record the choice stays unknown.
- Write atomically with the publication rules of the recent marker. On the web
  the write needs its own confirmed IDBFS ticket. A failure never blocks play
  and is retried at the next start or completion.
- An unreadable file counts as absent. Before the first new write, keep it once
  as `campaign-choices.invalid`.
- Unknown junctions or arms are kept and ignored.
- The file is local. It is not part of progress synchronization. Two devices of
  one account may record different first choices or bonus chapters. Access uses
  the solved state, so neither device loses a chapter.
