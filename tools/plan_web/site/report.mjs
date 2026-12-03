export const levels = ["L1", "L2", "L3", "L4", "L5"];

export const statusNames = {
  assessed: "Beurteilt",
  unresolved: "Ungeklärt",
  no_fit: "Kein passendes Kapitel",
  unreviewed: "Noch nicht beurteilt",
  stale: "Erneut zu prüfen",
};

export const sizeNames = { small: "Bis 20", medium: "21–30", large: "Über 30" };
export const modeNames = { mono: "Monochrom", color: "Farbig" };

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
    return (ideas || !filter.visibility || filter.visibility === "all" || row.visible === (filter.visibility === "visible"))
      && (!query || normalize([row.name, row.id, row.hint].filter(Boolean).join(" ")).includes(query))
      && (!filter.category || row.category === filter.category)
      && (!filter.mode || row.mode === filter.mode)
      && (!filter.size || sizeClass(row) === filter.size)
      && (!filter.width || row.width === Number(filter.width))
      && (!filter.height || row.height === Number(filter.height))
      && (ideas || !filter.difficulty || row.difficulty === filter.difficulty)
      && (!filter.chapter || matches(row).some((item) => item.chapter === filter.chapter))
      && (!filter.status || row.assessment.status === filter.status);
  });
}

export function chapterPools(chapter, puzzles, ideas, fullInventory, reservations) {
  const strength = (row) => matches(row).find((item) => item.chapter === chapter)?.strength;
  return {
    passend: puzzles.filter((row) => strength(row) === "passend"),
    denkbar: puzzles.filter((row) => strength(row) === "denkbar"),
    supply: ideas.filter((row) => !row.produced && strength(row)),
    reserved: fullInventory.filter((row) =>
      reservations?.get(row.id)?.validity === "valid" && reservations.get(row.id).chapter_id === chapter),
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

export function reservationNeedsRetry(pending, error) {
  // A conflict from the writer can resolve a pending attempt. An error
  // before recovery (for example failed authorization) cannot resolve it.
  const resolved = ["report_conflict", "revision_conflict", "operation_conflict",
    "write_conflict", "chapter_not_eligible"].includes(error.code);
  return !resolved && (typeof error.code !== "string" || Boolean(error.retryable) || pending);
}

export const upgradeMessage = "Bitte den Planungsdienst aktualisieren.";

export class IdeaInbox {
  sequence = 0;
  applied = 0;
  rows = null;
  head = null;
  message = "Vorschläge werden geladen …";

  begin() { return ++this.sequence; }

  unavailable(ticket, message) {
    if (ticket < this.applied) return;
    this.applied = ticket;
    this.message = message;
  }

  invalidate(message) {
    // A read started before the uncertain outcome can still show the old head.
    this.unavailable(this.begin(), message);
  }

  accept(ticket, value) {
    if (ticket < this.applied) return false;
    if (!Array.isArray(value.open_ideas) || !value.data_head || !value.observed_at) {
      this.unavailable(ticket, upgradeMessage);
      return false;
    }
    this.applied = ticket;
    this.rows = value.open_ideas;
    this.head = value.data_head;
    this.message = "";
    return true;
  }

  confirm(value) {
    // Even reads started *during* the write may have observed its parent.
    return this.accept(this.begin(), value);
  }
}

const pageSize = 8;
export function ideaPage(rows, query, page, reveal) {
  const term = normalize(query.trim());
  const filtered = term ? rows.filter(row => normalize(row.name).includes(term)) : rows;
  const index = reveal ? filtered.findIndex(row => row.entry_id === reveal) : -1;
  const pages = Math.ceil(filtered.length / pageSize);
  page = index < 0 ? Math.max(1, Math.min(page, pages)) : Math.floor(index / pageSize) + 1;
  const offset = (page - 1) * pageSize;
  return { rows: filtered.slice(offset, offset + pageSize), page, pages, total: filtered.length, offset };
}

export class LiveState {
  constructor(context) {
    this.context = context;
    this.head = null;
    this.sequence = 0;
    this.rows = null;
    this.revisions = new Map();
    this.stale = false;
  }

  begin() { return ++this.sequence; }

  accept(sequence, state) {
    if (sequence !== this.sequence || this.stale) return false;
    if (state.report.snapshot_id !== this.context.snapshot_id ||
        state.report.manifest_sha256 !== this.context.manifest_sha256) {
      this.stale = true;
      this.rows = null;
      return false;
    }
    const rows = new Map(state.reservations.map(row => [row.puzzle_id, row]));
    for (const [id, revision] of this.revisions) {
      if (!rows.has(id) || rows.get(id).revision < revision) {
        this.rows = null;
        return false;
      }
    }
    this.rows = rows;
    this.head = state.data_head;
    this.revisions = new Map([...rows].map(([id, row]) => [id, row.revision]));
    return true;
  }
}
