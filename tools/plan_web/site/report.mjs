const commentCalendar = new Intl.DateTimeFormat("de-DE", {
  year: "numeric", month: "2-digit", day: "2-digit",
});

export function pwLine({ name, hint = "", width, height, mode }) {
  const escapes = { "\\": "\\\\", "\t": "\\t", "\r": "\\r", "\n": "\\n" };
  const encode = text => text.replace(/[\\\t\r\n]/g, character => escapes[character]);
  if (typeof name !== "string" || !name.trim() || typeof hint !== "string")
    throw Error("Bitte Motivname und Hinweis prüfen.");
  for (const size of [width, height]) {
    if (size != null && size !== "" && (!Number.isInteger(size) || size < 1 || size > 50))
      throw Error("PW unterstützt nur Maße von 1 bis 50 Zellen.");
  }
  if (!["", "mono", "color"].includes(mode ?? "")) throw Error("Unbekannter Farbmodus.");
  return [encode(name), encode(hint), width, height, mode].join("\t");
}

export function commentDate(timestamp) {
  return commentCalendar.format(new Date(timestamp));
}

export function puzzleMedia(row, detail) {
  const sources = [
    { file: row.grid, label: "Lösungsraster", width: row.width * 8 + 1, height: row.height * 8 + 1 },
    { file: row.preview, label: "Abschlussbild" },
  ];
  if (detail && row.background.status === "selected") {
    sources.push({ ...row.background, label: "Hintergrund", zoom: true });
  }
  return sources;
}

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
export const familiarityNames = { familiar: "Vertraut", rare: "Selten gezeichnet", open: "Offen" };
export const roleNames = {
  start: ["Startpunkt", "Startpunkte"], junction: ["Abzweigung", "Abzweigungen"], way: ["Wegrätsel", "Wegrätsel"],
  goal: ["Ziel", "Ziele"], master: ["Meister", "Meister"],
};

// The report carries the campaign's mile rule. The value of a puzzle is never stored.
export function milesOf(row, rules) {
  return rules.miles[row.difficulty][row.mode];
}

export function milesLabel(value) {
  return `${value} ${Number(value) === 1 ? "Meile" : "Meilen"}`;
}

export function familiarityOf(row) {
  return row.assessment.familiarity ?? "open";
}

export function planSummary({ roles, miles }, { gates }) {
  const named = (role, count) => `${count} ${roleNames[role][count === 1 ? 0 : 1]}`;
  const thresholds = role => [...groupRows(gates[role], gate => gate)]
    .map(([gate, rows]) => `${named(role, rows.length)} ab ${milesLabel(gate)}`);
  return {
    roles: Object.keys(roleNames).map(role => named(role, roles[role])).join(" · "),
    miles: Object.entries(miles).map(([value, count]) => `${count} Rätsel mit ${milesLabel(value)}`).join(" · "),
    gates: ["goal", "master"].flatMap(thresholds).join(" · "),
  };
}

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

// Former recommendations remain available for provisional reservations, not suitability totals.
export function reservationMatches(row, chapters) {
  if (!row?.visible || !["assessed", "stale"].includes(row.assessment.status)) return [];
  return row.assessment.matches.filter(item => chapters.has(item.chapter) &&
    ["passend", "denkbar"].includes(item.strength));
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

// Recompute the visible selection from the full report, never a previously filtered subset.
export function reportSelection(data, filter, commentGroups, reservations = null) {
  const acceptsComment = row => !filter.commented || !commentGroups || commentGroups.has(row.id);
  const acceptsReservation = row => {
    if (!filter.unreserved) return true;
    const entry = reservations.get(row.id);
    return !entry || entry.validity === "cleared";
  };
  return {
    puzzles: filter.unreserved && !reservations ? null
      : filterRows(data.puzzles, filter).filter(acceptsComment).filter(acceptsReservation),
    ideas: filterRows(data.candidates, filter, { ideas: true }).filter(acceptsComment),
  };
}

export function openAssessmentCount(rows) {
  return rows.filter(row => ["unreviewed", "unresolved", "stale"].includes(row.assessment.status)).length;
}

export function puzzleFilterStats(puzzles) {
  if (puzzles === null) return null;
  return {
    total: puzzles.length,
    chapterEligible: puzzles.filter(row => matches(row).length).length,
    withDifficulty: puzzles.filter(row => row.difficulty).length,
    openAssessments: openAssessmentCount(puzzles),
  };
}

export function chapterReservations(chapter, fullInventory, reservations) {
  if (!reservations) return null;
  const rows = new Map();
  for (const row of fullInventory) {
    const reservation = reservations.get(row.id);
    if (row.visible && reservation?.validity === "valid" && reservation.chapter_id === chapter) {
      rows.set(row.id, row);
    }
  }
  return {
    rows: [...rows.values()],
    needsReview: [...reservations.values()].some(entry =>
      entry.validity === "needs_review" && entry.chapter_id === chapter),
  };
}

// Chapter reservations that could become a master: in color and at least L4 (CAMPAIGN §2.1).
export function masterCandidates(rows) {
  const found = rows.filter(row => row.mode === "color" && ["L4", "L5"].includes(row.difficulty));
  return { rows: found, top: found.filter(row => row.difficulty === "L5").length };
}

export function chapterProgress(count, target) {
  return { gap: target - count, fill: Math.min(count, target) };
}

export function chapterPools(chapter, puzzles, ideas) {
  const strength = (row) => matches(row).find((item) => item.chapter === chapter)?.strength;
  return {
    passend: puzzles?.filter((row) => strength(row) === "passend") ?? null,
    denkbar: puzzles?.filter((row) => strength(row) === "denkbar") ?? null,
    supply: ideas.filter((row) => !row.produced && strength(row)),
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

export function normalizedComment(text) {
  return text.replace(/\r\n?/g, "\n").normalize("NFC").replace(/^\p{White_Space}+|\p{White_Space}+$/gu, "");
}

export function validComment(text) {
  const size = [...normalizedComment(text)].length;
  return size > 0 && size <= 1000 && !/[\p{Cs}\p{Cc}]/u.test(text.replace(/[\n\r\t]/g, ""));
}

const uuid = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/;
const exact = (obj, keys) => obj && typeof obj === "object" &&
  Object.keys(obj).length === keys.length && keys.every(key => Object.hasOwn(obj, key));

function utcTime(value) {
  if (typeof value !== "string" || !/^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$/.test(value)) return false;
  const date = new Date(value);
  return Number.isFinite(date.getTime()) && date.toISOString().replace(".000Z", "Z") === value;
}

function validCommentList(rows, objects) {
  if (!Array.isArray(rows)) return false;
  const seen = new Set();
  return rows.every(row => {
    if (!exact(row, ["comment_id", "subject", "created_at", "revision", "text"]) ||
        typeof row.comment_id !== "string" || !uuid.test(row.comment_id) || seen.has(row.comment_id) ||
        row.revision !== 1 || !utcTime(row.created_at) || !exact(row.subject, ["id", "kind"]) ||
        typeof row.subject.id !== "string" || !["idea", "puzzle"].includes(row.subject.kind) ||
        typeof row.text !== "string" || !validComment(row.text) || normalizedComment(row.text) !== row.text) return false;
    if (objects && (!objects.has(row.subject.id) ||
        row.subject.kind !== (objects.get(row.subject.id).hint ? "idea" : "puzzle"))) return false;
    seen.add(row.comment_id);
    return true;
  });
}

export function validCommentReceipt(value, operation, id, adding) {
  if (!exact(value, ["api_version", "operation_id", "comment_id", "revision", "outcome",
      "data_head", "report", "observed_at", "comments"]) ||
      value.api_version !== 1 || value.operation_id !== operation || value.comment_id !== id ||
      !/^[0-9a-f]{40}$/.test(value.data_head) || !utcTime(value.observed_at) ||
      !exact(value.report, ["snapshot_id", "manifest_sha256"]) ||
      !/^[1-9]\d*-[1-9]\d*-[0-9a-f]{40}$/.test(value.report.snapshot_id) ||
      !/^[0-9a-f]{64}$/.test(value.report.manifest_sha256) || !validCommentList(value.comments)) return false;
  const active = adding && value.outcome !== "already_deleted";
  const allowed = adding ? ["created", "replayed", "already_deleted"] : ["deleted", "replayed", "already_deleted"];
  return allowed.includes(value.outcome) && value.revision === (active ? 1 : 2) &&
    (active || !value.comments.some(row => row.comment_id === id));
}

export class CommentState {
  sequence = 0;
  groups = null;
  message = "Anmerkungen werden geladen …";

  begin() { return ++this.sequence; }

  unavailable(ticket, message) {
    if (ticket === this.sequence) {
      this.groups = null;
      this.message = message;
    }
  }

  accept(ticket, value, context, objects) {
    if (ticket !== this.sequence) return false;
    this.unavailable(ticket, "Anmerkungen nicht verfügbar.");
    if (!validCommentList(value.comments, objects) || !/^[0-9a-f]{40}$/.test(value.data_head) ||
        value.report?.snapshot_id !== context.snapshot_id ||
        value.report?.manifest_sha256 !== context.manifest_sha256) return false;
    const groups = new Map();
    for (const row of value.comments) {
      if (!groups.has(row.subject.id)) groups.set(row.subject.id, []);
      groups.get(row.subject.id).push(row);
    }
    this.groups = groups;
    this.message = "";
    return true;
  }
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
