import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { pwLine, puzzleMedia, CommentState, validCommentReceipt, validComment, normalizedComment, IdeaInbox, ideaPage, LiveState, chapterPools, chapterProgress, chapterReservations, filterRows, reportSelection, puzzleFilterStats, groupRows, masterCandidates, reservationNeedsRetry, reservationMatches, familiarityOf, milesLabel, milesOf, planSummary, sizeClass, upgradeMessage } from "./site/report.mjs";

const pwIdea = { name: "Singzikade", hint: "Flügel", width: 15, height: 20, mode: "mono" };
assert.equal(pwLine(pwIdea), "Singzikade\tFlügel\t15\t20\tmono");
assert.equal(pwLine({ name: " 星\t\\n ", hint: "a\r\nb\\", width: 1, height: 50, mode: "color" }),
  " 星\\t\\\\n \ta\\r\\nb\\\\\t1\t50\tcolor");
assert.equal(pwLine({ name: "A", height: 20 }), "A\t\t\t20\t");
assert.equal(pwLine({ name: "B", width: 1 }), "B\t\t1\t\t");
assert.equal(pwLine({ name: "C" }), "C\t\t\t\t");
for (const invalid of [{name:" "}, {width:0}, {height:51}, {width:2.5}, {mode:"blue"}])
  assert.throws(() => pwLine({ ...pwIdea, ...invalid }));

const comments = new CommentState();
const objects = new Map([["idee-a", { hint: "A" }]]);
const commentContext = { snapshot_id: "1-1-" + "0".repeat(40), manifest_sha256: "a".repeat(64) };
const row = { subject: { kind: "idea", id: "idee-a" }, text: "🔵", revision: 1,
  comment_id: "00000000-0000-4000-8000-000000000001", created_at: "2026-01-01T10:00:00Z" };
const commentValue = { report: commentContext, data_head: "b".repeat(40), comments: [row] };
const staleRead = comments.begin();
assert.ok(comments.accept(comments.begin(), commentValue, commentContext, objects));
assert.equal(comments.accept(staleRead, { ...commentValue, comments: [] }, commentContext, objects), false);
assert.deepEqual(comments.groups.get("idee-a"), [row]);
for (const invalid of [null, [{}], [row, row], [{ ...row, revision: 2 }]]) {
  assert.equal(comments.accept(comments.begin(), { ...commentValue, comments: invalid }, commentContext, objects), false);
  assert.equal(comments.groups, null);
}
assert.equal(normalizedComment("  cafe\u0301\r\n🔵  "), "café\n🔵");
assert.ok(validComment("🔵".repeat(1000)));
assert.ok(!validComment("🔵".repeat(1001)) && !validComment("\ud800") && !validComment("\0x"));

const receipt = { ...commentValue, api_version: 1, operation_id: row.comment_id, comment_id: row.comment_id,
  outcome: "created", revision: 1, observed_at: row.created_at };
assert.ok(validCommentReceipt(receipt, row.comment_id, row.comment_id, true));
for (const invalid of [{ report: null }, { outcome: "deleted" }, { revision: 2 }, { comments: null }]) {
  assert.ok(!validCommentReceipt({ ...receipt, ...invalid }, row.comment_id, row.comment_id, true));
}

const assessed = { status: "assessed", preferred: "nord", matches: [
  { chapter: "nord", strength: "passend" }, { chapter: "sued", strength: "denkbar" },
] };
const puzzle = { id: "p1", name: "Rätsel", visible: true, mode: "mono", category: "essen",
  width: 21, height: 20, difficulty: "L3", assessment: assessed };
const stale = { ...puzzle, id: "p2", assessment: { ...assessed, status: "stale" } };
const hidden = { ...puzzle, id: "p3", visible: false };
const idea = { ...puzzle, id: "i1", difficulty: null, produced: null };
const made = { ...idea, id: "i2", produced: { id: "p1" } };

const chapters = new Map([["nord", "Nord"], ["sued", "Süd"]]);
assert.deepEqual(reservationMatches(puzzle, chapters), assessed.matches);
assert.deepEqual(reservationMatches(stale, chapters), assessed.matches);
assert.deepEqual(reservationMatches(stale, new Map([["nord", "Nord"]])), [assessed.matches[0]]);
assert.deepEqual(reservationMatches(hidden, chapters), []);
assert.deepEqual(reservationMatches(null, chapters), []);
for (const status of ["unreviewed", "unresolved", "no_fit"]) {
  assert.deepEqual(reservationMatches({ ...puzzle, assessment: { ...assessed, status } }, chapters), []);
}
assert.deepEqual(chapterPools("nord", [stale], []).passend, []);
assert.equal(puzzleFilterStats([stale]).chapterEligible, 0);

const puzzles = [puzzle, stale, hidden];
const selection = filterRows(puzzles, { chapter: "sued", visibility: "visible", search: "ratsel",
  width: "21", height: "20", size: "medium", mode: "mono", difficulty: "L3", category: "essen", status: "assessed" });
assert.deepEqual(selection, [puzzle]);
assert.equal(filterRows(puzzles, { width: "20", height: "21" }).length, 0);
assert.deepEqual(filterRows(puzzles, { status: "stale" }), [stale]);
assert.deepEqual(filterRows(puzzles, { visibility: "hidden" }), [hidden]);
const ideaFilters = { visibility: "hidden", difficulty: "L5", chapter: "sued", mode: "mono", width: "21" };
assert.deepEqual(filterRows([idea], ideaFilters, { ideas: true }), [idea]);
assert.deepEqual(filterRows([idea], { ...ideaFilters, width: "20" }, { ideas: true }), []);
assert.deepEqual(filterRows([idea], { ...ideaFilters, chapter: "west" }, { ideas: true }), []);
assert.deepEqual(filterRows([puzzle], { difficulty: "L5" }), []);

assert.deepEqual([20, 21, 30, 31].map((width) => sizeClass({ width, height: 10 })), ["small", "medium", "medium", "large"]);
const reservations = new Map([["p1", {chapter_id: "nord", validity: "valid"}], ["p2", {chapter_id: "nord", validity: "needs_review"}]]);
const north = chapterPools("nord", selection, [idea, made]);
const south = chapterPools("sued", selection, [idea, made]);
assert.deepEqual(north.passend, [puzzle]);
assert.deepEqual(south.denkbar, [puzzle]);
assert.deepEqual(chapterReservations("nord", puzzles, reservations), {rows: [puzzle], needsReview: true});
assert.deepEqual(chapterReservations("sued", puzzles, reservations), {rows: [], needsReview: false});
assert.equal(chapterReservations("nord", puzzles, null), null);
assert.deepEqual(north.supply, [idea]);
assert.deepEqual(south.supply, [idea]);
assert.equal(groupRows(selection, (row) => row.category).get("essen").length, 1);

// Comment updates affect the suitability pool and its lists independently of reservations.
const secondPuzzle = { ...puzzle, id: "p4" };
const fixture = { puzzles: [puzzle, secondPuzzle, hidden, stale], candidates: [idea, made] };
const commentFilter = { commented: "on", visibility: "visible", status: "assessed", chapter: "nord" };
let commentGroups = new Map([[puzzle.id, [row]], [hidden.id, [row]], [idea.id, [row]]]);
const current = () => reportSelection(fixture, commentFilter, commentGroups);
const currentNorth = () => {
  const { puzzles: visible, ideas } = current();
  return chapterPools("nord", visible, ideas);
};
const currentLevel = () => currentNorth().passend.filter(p => p.difficulty === "L3");
assert.deepEqual(currentLevel(), [puzzle]);
assert.deepEqual(currentNorth().supply, [idea]);
commentGroups = new Map([[secondPuzzle.id, [row]]]);
assert.deepEqual(currentNorth().passend, [secondPuzzle]);
assert.deepEqual(currentLevel(), [secondPuzzle]);
assert.deepEqual(currentNorth().supply, []);
assert.deepEqual(chapterReservations("nord", fixture.puzzles, reservations).rows, [puzzle]);
commentGroups = new Map();
assert.deepEqual(currentLevel(), []);
commentGroups = null; // Disabled filter while unavailable: no stale filtered pool.
assert.deepEqual(currentLevel(), [puzzle, secondPuzzle]);
assert.deepEqual(chapterReservations("nord", fixture.puzzles, reservations).rows, [puzzle]);

const inventory = Array.from({length: 10}, (_, i) => ({
  ...puzzle, id: `eligible-${i}`, difficulty: i === 4 ? "L4" : "L3",
}));
const bookmark = (chapter_id, validity = "valid") => ({chapter_id, validity});
const bookmarks = new Map([
  ...inventory.slice(0, 5).map(({id}) => [id, bookmark("nord")]),
  [inventory[5].id, bookmark("sued")],
  [inventory[6].id, bookmark("nord", "needs_review")],
  [inventory[7].id, bookmark(null, "cleared")],
  [hidden.id, bookmark("nord")],
]);
const full = [...inventory, hidden, inventory[0]];
const northRows = () => chapterReservations("nord", full, bookmarks).rows;
const restoredLevel = () => northRows().filter(row => row.difficulty === "L4");
assert.equal(northRows().length, 5);
assert.deepEqual(restoredLevel(), [inventory[4]]);
const reportInventory = { puzzles: inventory, candidates: [idea] };
let currentBookmarks = bookmarks;
const unreserved = { unreserved: "on" };
const currentUnreserved = () => reportSelection(reportInventory, unreserved, null, currentBookmarks);
const pool = chapter => {
  const { puzzles: visible, ideas } = currentUnreserved();
  return chapterPools(chapter, visible, ideas);
};
const matrixCell = () => groupRows(currentUnreserved().puzzles, row => row.difficulty).get("L3");
assert.deepEqual(currentUnreserved().puzzles, inventory.slice(7));
assert.deepEqual(puzzleFilterStats(currentUnreserved().puzzles),
  {total: 3, chapterEligible: 3, withDifficulty: 3, openAssessments: 0});
assert.deepEqual(matrixCell(), inventory.slice(7));
assert.deepEqual(pool("nord"), {passend: inventory.slice(7), denkbar: [], supply: [idea]});
assert.deepEqual(pool("sued").denkbar, inventory.slice(7));

const combinedFilters = { ...unreserved, ...commentFilter, category: "essen", difficulty: "L3", search: "ratsel" };
const combinedComments = new Map([inventory[0], inventory[7], idea].map(({id}) => [id, [row]]));
const combined = reportSelection(reportInventory, combinedFilters, combinedComments, bookmarks);
assert.deepEqual(combined, { puzzles: [inventory[7]], ideas: [idea] });
assert.equal(puzzleFilterStats(combined.puzzles).total, 1);
assert.equal(northRows().length, 5);

currentBookmarks = null;
assert.equal(currentUnreserved().puzzles, null);
assert.equal(puzzleFilterStats(currentUnreserved().puzzles), null);
assert.deepEqual(pool("nord"), {passend: null, denkbar: null, supply: [idea]});
assert.deepEqual(reportSelection(reportInventory, {}, null, currentBookmarks).puzzles, inventory);

currentBookmarks = new Map(bookmarks).set(inventory[8].id, bookmark("sued"));
assert.deepEqual(matrixCell(), [inventory[7], inventory[9]]);
assert.deepEqual(pool("nord").passend, [inventory[7], inventory[9]]);
assert.deepEqual(pool("sued").denkbar, [inventory[7], inventory[9]]);
currentBookmarks = new Map(currentBookmarks).set(inventory[8].id, bookmark(null, "cleared"));
assert.deepEqual(matrixCell(), inventory.slice(7));
assert.deepEqual(pool("sued").denkbar, inventory.slice(7));

bookmarks.set(inventory[4].id, bookmark("sued"));
assert.deepEqual(restoredLevel(), []);
assert.equal(northRows().length, 4);
assert.deepEqual(chapterReservations("sued", full, bookmarks).rows, inventory.slice(4, 6));
assert.deepEqual(chapterProgress(0, 30), {gap: 30, fill: 0});
assert.deepEqual(chapterProgress(30, 30), {gap: 0, fill: 30});
assert.deepEqual(chapterProgress(32, 30), {gap: -2, fill: 30});

// Miles come from level and mode, familiarity from the assessment. Each count is its own list.
const same = value => ({ mono: value, color: value });
const rules = { gates: { goal: [16, 16, 16], master: [22, 22, 22] },
  miles: { L1: same(1), L2: { mono: 1, color: 2 }, L3: same(2), L4: same(3), L5: same(3) } };
const rated = ["L1", "L2", "L3", "L4", "L5"].flatMap(difficulty => ["mono", "color"].map((mode, i) => ({
  ...puzzle, id: difficulty + mode, difficulty, mode,
  assessment: { ...assessed, familiarity: [null, "familiar"][i] } })));
rated[9].assessment.familiarity = "rare";
assert.deepEqual(rated.map(row => milesOf(row, rules)), [1, 1, 1, 2, 2, 2, 3, 3, 3, 3]);
const rateable = new Map(rated.slice(0, 9).map(({ id }) => [id, bookmark("nord")]).concat([["L5color", bookmark("sued")]]));
const subset = (chapter, keyFor, key) => (groupRows(chapterReservations(chapter, rated, rateable).rows, keyFor).get(key) ?? [])
  .map(row => row.id);
assert.deepEqual(subset("nord", row => milesOf(row, rules), 1), ["L1mono", "L1color", "L2mono"]);
assert.deepEqual(subset("nord", row => milesOf(row, rules), 3), ["L4mono", "L4color", "L5mono"]);
assert.deepEqual(subset("nord", familiarityOf, "open"), ["L1mono", "L2mono", "L3mono", "L4mono", "L5mono"]);
assert.deepEqual(subset("nord", familiarityOf, "rare"), []);
assert.deepEqual(subset("sued", familiarityOf, "rare"), ["L5color"]);
// Master candidates: valid reservations of this chapter in color from L4, with their L5 share.
const candidatesOf = chapter => {
  const { rows, top } = masterCandidates(chapterReservations(chapter, rated, rateable).rows);
  return [rows.map(row => row.id), top];
};
assert.deepEqual(candidatesOf("nord"), [["L4color"], 0]);
assert.deepEqual(candidatesOf("sued"), [["L5color"], 1]);
for (const lost of [bookmark("nord", "needs_review"), bookmark(null, "cleared")]) {
  rateable.set("L4color", lost);
  assert.deepEqual(candidatesOf("nord"), [[], 0]);
}
assert.deepEqual([1, "1", 2].map(milesLabel), ["1 Meile", "1 Meile", "2 Meilen"]);
assert.deepEqual(planSummary({ roles: { start: 4, junction: 2, way: 16, goal: 3, master: 3 }, miles: { 1: 11, 2: 12, 3: 5 } }, rules), {
  roles: "4 Startpunkte · 2 Abzweigungen · 16 Wegrätsel · 3 Ziele · 3 Meister",
  miles: "11 Rätsel mit 1 Meile · 12 Rätsel mit 2 Meilen · 5 Rätsel mit 3 Meilen",
  gates: "3 Ziele ab 16 Meilen · 3 Meister ab 22 Meilen",
});

const unconfirmed = reservationNeedsRetry(false, {code: "write_unconfirmed", retryable: true});
assert.equal(unconfirmed, true);
assert.equal(reservationNeedsRetry(false, {code: "rate_limited", retryable: true}), true);
assert.equal(reservationNeedsRetry(false, new DOMException("Timeout", "TimeoutError")), true);
for (const code of ["service_unavailable", "editing_required", "csrf_rejected", "report_unavailable"]) {
  const error = {code, retryable: false};
  assert.equal(reservationNeedsRetry(unconfirmed, error), true, code);
  assert.equal(reservationNeedsRetry(false, error), false, code);
}
for (const code of ["report_conflict", "revision_conflict", "operation_conflict", "write_conflict", "chapter_not_eligible"]) {
  assert.equal(reservationNeedsRetry(unconfirmed, {code, retryable: false}), false, code);
}

const report = { snapshot_id: "one", manifest_sha256: "manifest" };
const live = new LiveState(report);
const old = live.begin();
const fresh = live.begin();
const state = revision => ({report, reservations: [{puzzle_id: "p1", revision}]});
assert.equal(live.accept(fresh, state(2)), true);
assert.equal(live.accept(old, state(1)), false);
assert.equal(live.rows.get("p1").revision, 2);
assert.equal(live.accept(live.begin(), state(1)), false);
assert.equal(live.rows, null);
assert.equal(live.accept(live.begin(), {...state(3), report: {...report, snapshot_id: "two"}}), false);
assert.equal(live.stale, true);
assert.equal(live.accept(live.begin(), state(2)), false);

const inbox = new IdeaInbox();
const names = Array.from({length: 19}, (_, i) => ({entry_id: String(i), name: "Motiv " + i}));
names[18].name = "<Tasse> Ähre";
const observed = rows => ({data_head: "b", observed_at: "now", open_ideas: rows});
const beforeWrite = inbox.begin();
const duringWrite = inbox.begin();
assert.equal(inbox.accept(duringWrite, observed([])), true);
assert.equal(inbox.confirm(observed(names)), true);
for (const ticket of [beforeWrite, duringWrite]) {
  assert.equal(inbox.accept(ticket, observed([])), false);
  inbox.unavailable(ticket, "offline");
}
assert.equal(inbox.rows, names);
assert.equal(inbox.message, "");
assert.equal(inbox.head, "b");
assert.equal(inbox.accept(inbox.begin(), {data_head: "other"}), false);
assert.equal(inbox.rows, names);
assert.equal(inbox.head, "b");
const beforeFailure = inbox.begin();
const duringFailure = inbox.begin();
inbox.invalidate("offline");
for (const ticket of [beforeFailure, duringFailure]) {
  assert.equal(inbox.accept(ticket, observed([])), false);
  inbox.unavailable(ticket, upgradeMessage);
}
assert.equal(inbox.rows, names);
assert.equal(inbox.head, "b");
assert.equal(inbox.message, "offline");
assert.equal(inbox.accept(inbox.begin(), {...observed([]), data_head: "c"}), true);
assert.equal(inbox.message, "");
assert.equal(inbox.head, "c");

const request = inbox.begin(), newer = inbox.begin();
inbox.accept(newer, observed([]));
assert.equal(inbox.accept(request, observed(names)), false);
for (const count of [0, 1, 8, 9, 19]) {
  const page = ideaPage(names.slice(0, count), "", 1);
  assert.equal(page.rows.length, Math.min(8, count));
  assert.equal(page.pages, Math.ceil(count / 8));
}
assert.deepEqual(ideaPage(names, "ahre", 3).rows, [names[18]]);
assert.equal(ideaPage(names, "unbekannt", 2).page, 1);
assert.deepEqual(ideaPage(names, "", 1, "18").rows, names.slice(16));
assert.equal(ideaPage(names.slice(0, 9), "", 3).page, 2);

const mediaRow = { width: 20, height: 10, grid: "grid.png", preview: "reveal.png",
  background: { status: "selected", file: "background.png", width: 2304, height: 768 } };
assert.deepEqual(puzzleMedia(mediaRow, false).map(image => image.file), ["grid.png", "reveal.png"]);
assert.deepEqual(puzzleMedia(mediaRow, true).map(image => image.file), ["grid.png", "reveal.png", "background.png"]);
for (const status of ["none", "standard"]) {
  assert.equal(puzzleMedia({ ...mediaRow, background: { status } }, true).length, 2);
}
const reportModule = new URL("./site/report.mjs", import.meta.url).href;
for (const [TZ, expected] of [["America/Los_Angeles", "03.12.2026"], ["Europe/Berlin", "04.12.2026"]]) {
  const script = 'import { commentDate } from ' + JSON.stringify(reportModule)
    + '; console.log(commentDate("2026-12-03T23:30:45Z"))';
  assert.equal(execFileSync(process.execPath, ["--input-type=module", "-e", script],
    { env: { ...process.env, TZ }, encoding: "utf8" }).trim(), expected);
}
