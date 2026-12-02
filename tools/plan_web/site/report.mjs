export const levels = ["L1", "L2", "L3", "L4", "L5", "unknown"];

export const statusNames = {
  assessed: "Beurteilt",
  unresolved: "Ungeklärt",
  no_fit: "Kein passendes Kapitel",
  unreviewed: "Noch nicht beurteilt",
  stale: "Erneut zu prüfen",
};

export const sizeNames = { small: "Bis 20", medium: "21–30", large: "Über 30" };
export const modeNames = { mono: "Monochrom", color: "Farbig" };
export const levelName = (level) => level === "unknown" || !level ? "Unbekannt" : level;

export function sizeClass({ width, height }) {
  const edge = Math.max(width, height);
  if (edge <= 20) return "small";
  return edge <= 30 ? "medium" : "large";
}

function normalize(text) {
  return text.toLocaleLowerCase("de").normalize("NFD").replace(/\p{Diacritic}/gu, "").replaceAll("ß", "ss");
}

export function matches(row) {
  return row.assessment.status === "assessed" ? row.assessment.matches : [];
}

export function filterRows(rows, filter, { ideas = false } = {}) {
  const query = normalize((filter.search || "").trim());
  return rows.filter((row) => {
    const level = row.difficulty ?? "unknown";
    return (ideas || !filter.visibility || filter.visibility === "all" || row.visible === (filter.visibility === "visible"))
      && (!query || normalize([row.name, row.id, row.hint].filter(Boolean).join(" ")).includes(query))
      && (!filter.category || row.category === filter.category)
      && (!filter.mode || row.mode === filter.mode)
      && (!filter.size || sizeClass(row) === filter.size)
      && (!filter.width || row.width === Number(filter.width))
      && (!filter.height || row.height === Number(filter.height))
      && (!filter.difficulty || level === filter.difficulty || (ideas && filter.includeUnknown && level === "unknown"))
      && (!filter.chapter || matches(row).some((item) => item.chapter === filter.chapter))
      && (!filter.status || row.assessment.status === filter.status);
  });
}

export function chapterPools(chapter, puzzles, ideas, fullInventory) {
  const strength = (row) => matches(row).find((item) => item.chapter === chapter)?.strength;
  return {
    passend: puzzles.filter((row) => strength(row) === "passend"),
    denkbar: puzzles.filter((row) => strength(row) === "denkbar"),
    supply: ideas.filter((row) => !row.produced && strength(row)),
    reserved: fullInventory.filter((row) =>
      row.visible && row.assessment.status === "assessed" && row.assessment.preferred === chapter),
  };
}

export function groupRows(rows, getKey) {
  const groups = new Map();
  for (const row of rows) {
    const key = getKey(row);
    if (!groups.has(key)) groups.set(key, []);
    groups.get(key).push(row);
  }
  return groups;
}

export function byName(rows) {
  return rows.toSorted((a, b) => a.name.localeCompare(b.name, "de") || a.id.localeCompare(b.id));
}
