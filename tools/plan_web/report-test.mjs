import assert from "node:assert/strict";
import { chapterPools, filterRows, groupRows, sizeClass } from "./site/report.mjs";

const assessed = { status: "assessed", preferred: "nord", matches: [
  { chapter: "nord", strength: "passend" }, { chapter: "sued", strength: "denkbar" },
] };
const puzzle = { id: "p1", name: "Rätsel", visible: true, mode: "mono", category: "essen",
  width: 21, height: 20, difficulty: "L3", assessment: assessed };
const stale = { ...puzzle, id: "p2", assessment: { ...assessed, status: "stale" } };
const hidden = { ...puzzle, id: "p3", visible: false };
const idea = { ...puzzle, id: "i1", difficulty: null, produced: null };
const made = { ...idea, id: "i2", produced: { id: "p1" } };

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
const north = chapterPools("nord", selection, [idea, made], puzzles);
const south = chapterPools("sued", selection, [idea, made], puzzles);
assert.deepEqual(north.passend, [puzzle]);
assert.deepEqual(south.denkbar, [puzzle]);
assert.deepEqual(north.reserved, [puzzle]);
assert.equal(south.reserved.length, 0);
assert.deepEqual(north.supply, [idea]);
assert.deepEqual(south.supply, [idea]);
assert.equal(groupRows(selection, (row) => row.category).get("essen").length, 1);
