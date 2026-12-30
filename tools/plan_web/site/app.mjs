import { pwLine, byName, chapterPools, chapterProgress, chapterReservations, commentDate, puzzleMedia, reportSelection, puzzleFilterStats, openAssessmentCount, groupRows, levels, masterCandidates, matches,
  CommentState, normalizedComment, validComment, validCommentReceipt, IdeaInbox, ideaPage, LiveState, upgradeMessage, modeNames, reservationNeedsRetry, reservationMatches, familiarityNames, familiarityOf, milesLabel, milesOf, planSummary, sizeClass, sizeNames, statusNames } from "./report.mjs";

const views = { kampagne: "Kampagne", bestand: "Bestand", motivideen: "Motivideen" };
const find = (selector) => document.querySelector(selector);
const form = find("#filters");
const dialog = find("#detail");
const dialogBody = find("#dialog-body");
const backgroundDialog = find("#background-detail");
const backgroundBody = find("#background-body");
let detailPuzzleId;
const number = new Intl.NumberFormat("de-DE");
let data, chapterNames, categoryNames, allRows;
const sortByView = { bestand: "name", motivideen: "name" };
let dialogOpener, currentDialog, redrawing = false;
let api, live, session, writing = false, sessionSequence = 0;
const drafts = new Map();
const inbox = new IdeaInbox();
const comments = new CommentState();
const commentDrafts = new Map();
let commentIntent, commentWriting = false, commentFeedback = "";
let projection = "expanded-v2", initialState = true;
let reservationsLoading = true;
let page = 1, searchUsed = false, refreshInFlight;
const ideaStatus = { open: "Offen", accepted: "Übernommen", duplicate: "Doppelung", rejected: "Abgelehnt" };

function renderInbox(reveal) {
  const search = find("#idea-search");
  const rows = inbox.rows || [];
  const result = ideaPage(rows, search.value, page, reveal);
  page = result.page;
  find("#idea-count").textContent = inbox.rows ? String(rows.length) : "";
  find("#idea-search-label").hidden = !searchUsed && rows.length <= 8;
  const list = find("#idea-list");
  list.replaceChildren(...result.rows.map(row => element("li", {}, row.name)));
  list.hidden = !result.rows.length;
  list.scrollTop = 0;
  find("#idea-pages").hidden = result.pages <= 1;
  find("#idea-prev").setAttribute("aria-disabled", String(page <= 1));
  find("#idea-next").setAttribute("aria-disabled", String(page >= result.pages));
  find("#idea-range").textContent = `${result.offset + 1}–${result.offset + result.rows.length} von ${result.total}`;
  const status = find("#inbox-status");
  status.textContent = inbox.message
    ? inbox.message + (inbox.rows ? " Zuletzt gelesener Stand." : "")
    : !rows.length ? "Noch keine offenen Vorschläge." : !result.total ? "Keine passenden Vorschläge." : "";
  status.hidden = !status.textContent;
}
const historyInDialog = [];

function element(tag, attributes = {}, ...items) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(attributes)) node.setAttribute(key, value);
  node.append(...items);
  return node;
}

function button(label, className, action) {
  const node = element("button", { type: "button", class: className }, label);
  node.addEventListener("click", action);
  return node;
}

function badge(text, variant = "") {
  return element("span", { class: `badge ${variant}` }, text);
}

function link(text, href) {
  return element("a", { href }, text);
}

function sourceLink(text, path) {
  return link(text, `${data.snapshot.commitUrl}/${path}`);
}

function empty(message = "Keine Motive für diese Filter.") {
  return element("p", { class: "empty" }, message);
}

function metrics(row) {
  const proposal = row.hint ? "Vorschlag · " : "";
  return `${categoryNames.get(row.category)} · ${proposal}${modeNames[row.mode]} · ${row.width} × ${row.height} · ${number.format(row.width * row.height)} Zellen`;
}

const puzzleMiles = row => milesOf(row, data.campaign);

function statusBadge(row) {
  const status = row.assessment.status;
  return badge(statusNames[status], status === "stale" ? "attention" : status === "assessed" ? "" : "neutral");
}

function openBackground(row, media) {
  if (backgroundDialog.open || detailPuzzleId !== row.id) return;
  const image = element("img", { alt: media.label, width: media.width, height: media.height });
  image.addEventListener("error", () => {
    if (image.isConnected) image.replaceWith(element("p", { role: "status" }, "Hintergrundbild konnte nicht geladen werden."));
  });
  backgroundBody.replaceChildren(image);
  backgroundDialog.dataset.puzzle = row.id;
  find("#background-title").textContent = "Hintergrund · " + row.name;
  backgroundDialog.showModal();
  image.src = media.file;
}

function puzzleImages(row, detail) {
  const media = puzzleMedia(row, detail);
  if (!detail) {
    return element("div", { class: "puzzle-images" }, ...media.map(({ file, label }) =>
      element("img", { src: file, alt: label, loading: "lazy" })));
  }

  const images = element("div", { class: "detail-images" });
  const ratios = media.map(({ width, height }) => width ? width / height : 1);
  const resize = () => {
    images.style.setProperty("--ratio-sum", ratios.reduce((sum, ratio) => sum + ratio, 0));
    images.style.setProperty("--gaps", (media.length - 1) * .65 + "rem");
  };
  media.forEach((source, index) => {
    const { file, label, width, height, zoom } = source;
    const figure = element("figure", {});
    figure.style.setProperty("--ratio", ratios[index]);
    const image = element("img", { alt: "" });
    if (width) {
      image.width = width;
      image.height = height;
    } else {
      image.addEventListener("load", () => {
        ratios[index] = image.naturalWidth / image.naturalHeight;
        figure.style.setProperty("--ratio", ratios[index]);
        resize();
      });
    }
    if (zoom) {
      const enlarge = button("", "background-zoom", () => {
        if (image.complete && image.naturalWidth) openBackground(row, source);
      });
      enlarge.setAttribute("aria-label", "Hintergrund vergrößern");
      enlarge.append(image, element("span", { "aria-hidden": "true" }, "⤢"));
      const failure = element("p", { role: "status", hidden: "" }, "Hintergrundbild konnte nicht geladen werden.");
      enlarge.setAttribute("aria-disabled", "true");
      image.addEventListener("load", () => enlarge.removeAttribute("aria-disabled"));
      image.addEventListener("error", () => {
        enlarge.hidden = true;
        failure.hidden = false;
      });
      figure.append(enlarge, failure);
    } else {
      figure.append(image);
    }
    figure.append(element("figcaption", {}, label));
    images.append(figure);
    image.src = file;
  });
  resize();
  const group = element("div", { class: "detail-media" }, images);
  if (row.background.status !== "selected") {
    const message = row.background.status === "none"
      ? "Kein Hintergrund" : "Kein individuelles Hintergrundbild (Standard)";
    group.append(element("p", { class: "muted" }, message));
  }
  return group;
}

function showDialog(title, body, redraw, puzzleId) {
  find("#copy-pw").hidden = true;
  find("#copy-pw").onclick = null;
  find("#pw-status").textContent = "";
  detailPuzzleId = puzzleId;
  dialog.classList.toggle("puzzle-detail", Boolean(puzzleId));
  if (backgroundDialog.open && backgroundDialog.dataset.puzzle !== puzzleId) backgroundDialog.close();
  if (dialog.open && !redrawing) {
    historyInDialog.push({
      redraw: currentDialog,
      opener: document.activeElement,
    });
  }
  currentDialog = redraw;
  find("#dialog-title").textContent = title;
  dialogBody.replaceChildren(...body);
  find("#back-detail").hidden = !historyInDialog.length;
  if (!dialog.open) {
    dialogOpener = document.activeElement;
    dialog.showModal();
  }
  if (!redrawing) {
    dialog.scrollTop = 0;
    find("#close-detail").focus();
  }
}

function showEntry(row) {
  const isIdea = data.candidates.includes(row);
  const body = [];
  if (row.preview) body.push(puzzleImages(row, true));
  body.push(element("p", { class: "muted" }, metrics(row)));
  const tags = element("div", { class: "entry-info" }, statusBadge(row));
  if (row.preview) tags.prepend(badge(row.difficulty), badge(milesLabel(puzzleMiles(row))));
  tags.append(badge(`Bekanntheit: ${familiarityNames[familiarityOf(row)]}`, "neutral"));
  body.push(tags);
  if (row.visible === false) body.push(element("p", {}, "Im Spielkatalog ausgeblendet."));
  if (row.hint) body.push(element("h3", {}, "Zusätzlicher Motivhinweis"), element("p", {}, row.hint));
  const review = row.assessment;
  if (review.note) body.push(element("p", {}, review.note));
  if (review.matches.length) {
    const title = review.status === "stale" ? "Frühere Kapitelbeurteilung" : "Mögliche Kapitel";
    const list = element("ul", { class: "relationships" });
    for (const item of review.matches) {
      list.append(element("li", {}, element("strong", {}, chapterNames.get(item.chapter)),
        ` · ${item.strength} · ${item.reason}`));
    }
    body.push(element("h3", {}, title), list);
  }
  body.push(commentPanel(row));
  if (row.preview) body.push(editor(row.id, row));
  if (row.produced) {
    const other = allRows.get(row.produced.id);
    body.push(element("h3", {}, "Registriertes Rätsel"),
      button(row.produced.name, "link-button", () => showEntry(other)),
      element("p", {}, row.produced.reason));
    if (row.produced.stale) body.push(badge("Verknüpfung erneut prüfen", "attention"));
  }
  const sources = element("div", { class: "entry-info" }, element("code", {}, row.id),
    sourceLink(isIdea ? "Offizielle Motividee" : "Rätselrecord", row.source));
  if (row.definition) sources.append(sourceLink("Definition", row.definition));
  sources.append(sourceLink("Planungsdaten", `tools/plan_web/${isIdea ? "candidates" : "puzzles"}.json`));
  body.push(sources);
  showDialog(row.name, body, () => showEntry(row), row.preview ? row.id : undefined);
  if (isIdea) {
    const copy = find("#copy-pw");
    const status = find("#pw-status");
    copy.hidden = false;
    copy.disabled = false;
    copy.onclick = async function writeIdea() {
      copy.disabled = true;
      status.textContent = "";
      let line;
      try {
        line = pwLine(row);
        await navigator.clipboard.writeText(line);
        if (copy.onclick === writeIdea) status.textContent = "Kopiert";
      } catch (error) {
        if (copy.onclick === writeIdea) status.textContent = line ? "Kopieren fehlgeschlagen. Zwischenablage prüfen." : error.message;
      } finally {
        if (copy.onclick === writeIdea) copy.disabled = false;
      }
    };
  }
}

function entries(rows, ordering = "name") {
  if (!rows.length) return empty();
  const list = element("div", { class: "entry-list" });
  const ordered = byName(rows);
  if (ordering === "size") ordered.sort((a, b) => a.width * a.height - b.width * b.height);
  if (ordering === "level") ordered.sort((a, b) => levels.indexOf(a.difficulty) - levels.indexOf(b.difficulty));
  for (const row of ordered) {
    const contents = element("div", {}, button(row.name, "entry-title", () => showEntry(row)),
      element("p", { class: "meta muted" }, metrics(row)));
    if (row.hint) contents.append(element("p", { class: "hint" }, row.hint));
    const tags = element("p", { class: "entry-info" }, statusBadge(row));
    if (row.preview) tags.prepend(badge(row.difficulty), badge(milesLabel(puzzleMiles(row))));
    if (row.assessment.familiarity) tags.append(badge(familiarityNames[row.assessment.familiarity], "neutral"));
    if (row.visible === false) tags.append(badge("Ausgeblendet", "neutral"));
    if (row.produced) tags.append(badge(row.produced.stale ? "Verknüpfung erneut prüfen" : "Bereits umgesetzt", row.produced.stale ? "attention" : ""));
    const possible = matches(row);
    if (possible.length) tags.append(badge(possible.length > 1 ? `${possible.length} mögliche Kapitel` : chapterNames.get(possible[0].chapter), "neutral"));
    const reservation = live?.rows?.get(row.id);
    if (reservation?.chapter_id) tags.append(badge(reservationLabel(reservation), "neutral"));
    const count = !live?.stale && comments.groups?.get(row.id)?.length;
    if (count) {
      const bubble = button("💬 " + count, "quiet", () => showEntry(row));
      bubble.setAttribute("aria-label", row.name + " · Anmerkungen: " + count);
      tags.append(bubble);
    }
    contents.append(tags);
    const article = element("article", { class: row.preview ? "entry" : "entry no-image" });
    if (row.preview) article.append(puzzleImages(row, false));
    article.append(contents);
    list.append(article);
  }
  return list;
}

function showList(title, source, emptyMessage) {
  const rows = source();
  const body = rows === null ? [empty(reservationsStatus())] : [
    element("p", { class: "muted" }, `${number.format(rows.length)} Motive`),
    rows.length ? entries(rows) : empty(emptyMessage?.()),
  ];
  showDialog(title, body, () => showList(title, source, emptyMessage));
}

function reservationsStatus() {
  if (live?.stale) return "Dieser Bericht ist veraltet.";
  return reservationsLoading ? "Vormerkungen werden geladen …" : "Vormerkungen nicht verfügbar";
}

function currentReservations(chapter) {
  return chapterReservations(chapter.id, data.puzzles, live?.rows);
}

function emptyReservations(chapter) {
  return currentReservations(chapter)?.needsReview ? "Keine gültigen Vormerkungen" : "Noch keine Rätsel vorgemerkt";
}

function reviewNotice() {
  return button("Prüfbedürftige Vormerkungen ansehen", "quiet", () => {
    dialogOpener = find("#orphans button") ?? dialogOpener;
    dialog.close();
  });
}

function showReservedList(chapter, label, predicate = () => true) {
  showList(`${chapter.name} · ${label}`, () => currentReservations(chapter)?.rows.filter(predicate) ?? null,
    () => currentReservations(chapter)?.rows.length ? undefined : emptyReservations(chapter));
}

function listName(keyFor, name) {
  return keyFor === familiarityOf ? `Bekanntheit: ${name}` : name;
}

function milesNames() {
  return new Map(Object.keys(data.targets.miles).map(value => [Number(value), milesLabel(value)]));
}

function groupCharts(chapter) {
  const reservation = currentReservations(chapter);
  const title = `${chapter.name} · Verteilungen der vorgemerkten Rätsel`;
  const body = [element("p", {}, chapter.scope)];
  const redraw = () => groupCharts(chapter);
  if (!reservation) {
    showDialog(title, [...body, empty(reservationsStatus())], redraw);
    return;
  }
  const { rows, needsReview } = reservation;
  body.push(element("p", { class: "muted" }, `${number.format(rows.length)} vorgemerkte Rätsel`));
  if (needsReview) body.push(reviewNotice());
  if (!rows.length) body.push(empty(emptyReservations(chapter)));
  const blocks = element("section", { class: "chart-group" });
  const groups = [
    ["Kategorie", (row) => row.category, categoryNames],
    ["Variante", (row) => row.mode, new Map(Object.entries(modeNames))],
    ["Längste Rasterseite", sizeClass, new Map(Object.entries(sizeNames))],
    ["Schwierigkeit", (row) => row.difficulty, new Map(levels.map((level) => [level, level]))],
    ["Meilen · Vorgemerkt / Planziel", puzzleMiles, milesNames(), data.targets.miles],
    ["Bekanntheit", familiarityOf, new Map(Object.entries(familiarityNames))],
  ];
  for (const [heading, keyFor, labels, targets] of groups) {
    blocks.append(element("h3", {}, heading));
    const counts = groupRows(rows, keyFor);
    const bars = heading === "Kategorie" ? [...labels].filter(([key]) => counts.has(key)) : [...labels];
    for (const [key, label] of bars) {
      const group = counts.get(key) || [];
      const bar = button(element("span", {}, label), "bar-row",
        () => showReservedList(chapter, listName(keyFor, label), row => keyFor(row) === key));
      const target = targets?.[key];
      bar.append(element("meter", { min: "0", max: target ?? Math.max(1, rows.length), value: group.length, "aria-hidden": "true" }),
        element("span", {}, target ? `${group.length} / ${target}` : String(group.length)));
      blocks.append(bar);
    }
  }
  showDialog(title, [...body, blocks], redraw);
}

function chapterCard(chapter, puzzles, ideas, total) {
  const action = (label, className, key, open) => {
    const control = button(label, className, open);
    control.dataset.chapterAction = `${chapter.id}:${key}`;
    return control;
  };
  const pools = chapterPools(chapter.id, puzzles, ideas);
  const currentPools = () => {
    const { puzzles, ideas } = currentSelection();
    return chapterPools(chapter.id, puzzles, ideas);
  };
  const heading = element("h3", {}, action(chapter.name, "chapter-title", "title", () => groupCharts(chapter)));
  const reservation = currentReservations(chapter);
  const main = element("div", { class: "chapter-main" });
  const progress = element("div", { class: "chapter-progress" });
  if (reservation) {
    const count = reservation.rows.length;
    const summary = action(element("strong", {}, `${number.format(count)} / ${number.format(total)}`),
      "count-button reservation-count", "reserved", () => showReservedList(chapter, "Vorgemerkte Rätsel"));
    summary.append("Rätsel vorgemerkt");
    main.append(summary);
    const { gap, fill } = chapterProgress(count, total);
    const message = gap > 0 ? `Noch ${number.format(gap)} bis zum Planziel` : gap === 0
      ? "Planziel erreicht" : `${number.format(-gap)} über dem Planziel`;
    progress.append(element("progress", { value: fill, max: total, "aria-label": "Planziel" }),
      element("p", {}, message));
  } else {
    main.append(element("p", { class: "muted" }, reservationsStatus()));
    progress.append(element("p", {}, `Planziel: ${number.format(total)} Rätsel`));
  }
  main.append(element("img", { class: "chapter-art", src: `./chapter-images/${chapter.id}.png`, alt: "",
    width: 96, height: 96 }));
  const candidates = reservation && masterCandidates(reservation.rows);
  const masters = action("Meisterkandidaten", "master-candidates", "masters", () => showList(`${chapter.name} · Meisterkandidaten`,
    () => { const current = currentReservations(chapter); return current && masterCandidates(current.rows).rows; },
    () => currentReservations(chapter)?.rows.length ? "Noch kein farbiges Rätsel ab L4 vorgemerkt" : emptyReservations(chapter)));
  masters.append(element("strong", {}, candidates ? `${candidates.rows.length} / ${data.targets.master}` : "–"),
    element("small", {}, candidates ? `farbig ab L4, davon L5: ${candidates.top}` : "nicht verfügbar"));
  masters.disabled = !candidates;
  // One key function counts a cell and selects its list.
  const split = (label, className, prefix, keyFor, names, face) => {
    const cells = element("div", { class: `distribution ${className}`, role: "group", "aria-label": label });
    const grouped = groupRows(reservation?.rows ?? [], keyFor);
    for (const [key, name] of names) {
      const count = reservation ? grouped.get(key)?.length ?? 0 : "–";
      const control = action("", "", prefix + key, () => showReservedList(chapter, listName(keyFor, name), row => keyFor(row) === key));
      control.append(...face(name, count, key));
      control.disabled = !reservation;
      cells.append(control);
    }
    return cells;
  };
  const caption = text => element("p", { class: "split-title", "aria-hidden": "true" }, text);
  const splits = [
    split("Schwierigkeit vorgemerkter Rätsel", "", "", row => row.difficulty, levels.map(level => [level, level]),
      (name, count) => [`${name} · ${count}`]),
    caption("Meilen · Vorgemerkt / Planziel"),
    split("Meilen vorgemerkter Rätsel gegen das Planziel", "thirds", "miles-", puzzleMiles, milesNames(),
      (name, count, key) => [element("strong", {}, `${count} / ${data.targets.miles[key]}`), name]),
    caption("Bekanntheit der vorgemerkten Motive"),
    split("Bekanntheit vorgemerkter Rätsel", "thirds", "familiarity-", familiarityOf, Object.entries(familiarityNames),
      (name, count) => [element("strong", {}, String(count)), name]),
  ];
  const distributionLink = action("Verteilungen ansehen", "link-button", "charts", () => groupCharts(chapter));
  const counts = element("div", { class: "chapter-metrics" });
  for (const [key, label, title] of [
    ["passend", "Passend", "Passende fertige Rätsel"],
    ["denkbar", "Denkbar", "Denkbare fertige Rätsel"],
    ["supply", "Motivideen", "Unproduzierte Motivideen"],
  ]) {
    const rows = pools[key];
    const count = action(element("strong", {}, rows === null ? "–" : number.format(rows.length)), "count-button",
      key, () => showList(`${chapter.name} · ${title}`, () => currentPools()[key]));
    count.append(rows === null ? `${label} · nicht verfügbar` : label);
    count.disabled = rows === null;
    counts.append(count);
  }
  if (reservation?.needsReview) {
    progress.append(element("p", { class: "chapter-attention" }, reservation.rows.length
      ? "Vormerkungen prüfen" : "Keine gültigen Vormerkungen · bitte prüfen"));
  }
  return element("article", { class: "chapter" }, heading, main, progress, masters, ...splits, distributionLink, counts);
}

function campaign(puzzles, ideas, filter) {
  const root = element("div");
  const targets = data.targets;
  const total = targets.regular + targets.master;
  const chapters = data.chapters.filter((chapter) => !filter.chapter || chapter.id === filter.chapter);
  for (const [kind, title] of [["geographic", "Weltreise"], ["bonus", "Bonuskapitel"]]) {
    const group = chapters.filter((chapter) => chapter.kind === kind);
    if (!group.length) continue;
    const grid = element("div", { class: "chapter-grid" });
    for (const chapter of group) grid.append(chapterCard(chapter, puzzles, ideas, total));
    root.append(element("section", { class: "chapter-section" },
      element("div", { class: "section-head" }, element("h2", {}, title),
        element("p", { class: "muted" }, `Plan je Kapitel · ca. ${total} Rätsel (${targets.regular} regulär, ${targets.master} Meister)`)), grid));
  }
  return root;
}

function listView(rows, view) {
  if (rows === null) return empty(reservationsStatus());
  const select = element("select");
  const orders = [["name", "Name"], ["size", "Zellzahl"]];
  if (view === "bestand") orders.push(["level", "Schwierigkeit"]);
  for (const [key, label] of orders) {
    select.append(element("option", { value: key }, label));
  }
  select.value = sortByView[view];
  select.addEventListener("change", () => {
    sortByView[view] = select.value;
    list.replaceChildren(entries(rows, select.value));
  });
  const list = element("div", {}, entries(rows, select.value));
  return element("section", {},
    element("div", { class: "list-head" }, element("p", { class: "muted" }, `${number.format(rows.length)} Treffer`),
      element("label", { class: "sort" }, "Sortieren nach", select)), list);
}

function matrix(rows) {
  if (rows === null) return empty(reservationsStatus());
  if (!rows.length) return empty();
  const table = element("table", { "aria-label": "Kategorie × Schwierigkeit, gefilterte Treffer" });
  const columns = element("tr", {}, element("th", { scope: "col" }, "Kategorie"));
  for (const key of levels) columns.append(element("th", { scope: "col" }, key));
  table.append(element("thead", {}, columns));
  const body = element("tbody");
  const grouped = groupRows(rows, (row) => row.category);
  for (const [category, name] of categoryNames) {
    const byLevel = groupRows(grouped.get(category) ?? [], (row) => row.difficulty);
    const tr = element("tr", {}, element("th", { scope: "row" }, name));
    for (const level of levels) {
      const list = byLevel.get(level) || [];
      const label = `${name} · ${level}`;
      const contents = list.length ? button(String(list.length), "cell", () => showList(label, () =>
        currentSelection().puzzles?.filter(row => row.category === category && row.difficulty === level) ?? null)) : "0";
      if (list.length) contents.setAttribute("aria-label", `${label}: ${list.length} Treffer`);
      tr.append(element("td", {}, contents));
    }
    body.append(tr);
  }
  table.append(body);
  return element("div", { class: "table-scroll", tabindex: "0" }, table);
}

function currentSelection(filter = Object.fromEntries(new FormData(form))) {
  return reportSelection(data, filter, live?.stale ? null : comments.groups, live?.rows);
}

function render() {
  const hash = location.hash.slice(1);
  const view = Object.hasOwn(views, hash) ? hash : "kampagne";
  const inCampaign = view === "kampagne";
  const inIdeas = view === "motivideen";
  find("#chapter-filter-scope").hidden = !inCampaign;
  find("#unreserved-option").hidden = inIdeas;
  find("#unreserved-filter").disabled = inIdeas;
  const toggle = find("#comment-filter");
  toggle.disabled = !comments.groups || live?.stale;
  const filter = Object.fromEntries(new FormData(form));
  const { puzzles, ideas } = currentSelection(filter);
  find("#suggestions").hidden = !inIdeas;
  find("#visibility").hidden = inIdeas;
  find("#difficulty").hidden = inIdeas;
  find("#matrix").hidden = inIdeas;
  document.querySelectorAll(".tabs a").forEach((tab) => tab.hash === `#${view}`
    ? tab.setAttribute("aria-current", "page") : tab.removeAttribute("aria-current"));
  find("#view-title").textContent = views[view];
  const targets = data.targets;
  const puzzleStats = puzzleFilterStats(puzzles);
  const availableIdeas = ideas.filter((row) => !row.produced);
  const stats = view === "kampagne" ? [
    [puzzleStats?.total, "Registrierte Rätsel im Filter"],
    [puzzleStats?.chapterEligible, "Davon kapitelgeeignet"],
    [availableIdeas.length, "Unproduzierte Ideen im Filter"],
    [(targets.regular + targets.master) * data.chapters.length, "Rätsel im Kampagnenplan"],
  ] : inIdeas ? [
    [ideas.length, "Offizielle Ideen im Filter"],
    [availableIdeas.length, "Unproduziert"],
    [ideas.length - availableIdeas.length, "Mit Rätsel verknüpft"],
    [openAssessmentCount(ideas), "Beurteilung offen"],
  ] : [
    [puzzleStats?.total, "Registrierte Rätsel im Filter"],
    [puzzleStats?.chapterEligible, "Mit möglichen Kapiteln"],
    [puzzleStats?.withDifficulty, "Mit Schwierigkeitsstufe"],
    [puzzleStats?.openAssessments, "Beurteilung offen"],
  ];
  find("#summary").replaceChildren(...stats.map(([value, name]) =>
    element("div", { class: "stat" }, element("strong", {}, value === undefined ? "–" : number.format(value)),
      value === undefined ? `${name} · nicht verfügbar` : name)));
  const rows = inIdeas ? ideas : puzzles;
  const focused = document.activeElement?.dataset.chapterAction;
  find("#view-body").replaceChildren(inCampaign ? campaign(puzzles, ideas, filter) : listView(rows, view));
  if (focused && inCampaign) focusChapterAction(focused)?.focus({ preventScroll: true });
  const matrixBody = find("#matrix-body");
  if (inIdeas) matrixBody.replaceChildren();
  else matrixBody.replaceChildren(matrix(puzzles));
}

function focusChapterAction(key) {
  return key && find(`[data-chapter-action="${CSS.escape(key)}"]:not(:disabled)`);
}

function metadata() {
  const snapshot = data.snapshot;
  const date = new Intl.DateTimeFormat("de-DE", { dateStyle: "medium", timeStyle: "short", timeZone: "Europe/Berlin" });
  const target = (data.targets.regular + data.targets.master) * data.chapters.length;
  const plan = planSummary(data.targets, data.campaign);
  find("#source").append(
    link(`Quellcommit ${snapshot.commit.slice(0, 10)}`, snapshot.sourceUrl),
    element("span", {}, `Erzeugt am ${date.format(new Date(snapshot.generatedAt))} (Berlin)`),
    snapshot.runUrl ? link("GitHub-Lauf", snapshot.runUrl) : element("span", {}, "Lokaler Lauf"),
    snapshot.baseUrl ? link("Bereitstellungsziel", snapshot.baseUrl) : "",
    element("details", {}, element("summary", {}, "Quellen und Zählweise"),
      element("p", {}, `Kapitelreihenfolge offen. Planungswerte: ${target} Rätsel, davon ${data.targets.master * data.chapters.length} Meister, bis zu ${number.format(target * 3)} Sterne.`),
      element("p", {}, `Plan je Kapitel: ${plan.roles}. Meilen: ${plan.miles}.`),
      element("p", {}, `Nötige Meilen im Kapitel, zusätzlich zum gelösten Weg dorthin: ${plan.gates}.`),
      element("p", {}, "Meilen ergeben sich aus Schwierigkeitsstufe und Variante eines Rätsels. Motivideen haben keine Meilen. Bekanntheit ist eine redaktionelle Einschätzung; „Offen“ heißt noch nicht eingeschätzt."),
      element("p", {}, "Meisterkandidaten sind gültig vorgemerkte farbige Rätsel ab L4. Die Zahl weist keinem Rätsel eine Rolle zu."),
      element("p", {}, "Eignungspools können dasselbe Motiv enthalten. Die Gesamtsumme zählt jede Rätsel-ID einmal. Vorgemerkte fertige Rätsel werden kapitelweise unabhängig von den Filtern gezählt."),
      element("p", {}, sourceLink("Kampagnenregeln", "docs/game/CAMPAIGN.md"), " · ", sourceLink("Kategorien", "content/categories.json"), " · ", sourceLink("Motivideen", "docs/production/MOTIF_IDEAS.md"),
        " · ", sourceLink("Kapitelplanung", "tools/plan_web/chapters.json"))));
}

function selectOptions(name, values) {
  const select = form.elements.namedItem(name);
  for (const [value, label] of values) select.append(element("option", { value }, label));
}

async function start() {
  const status = find("#load-status");
  try {
    const response = await fetch("./report.json");
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    data = await response.json();
    if (data.format !== "picross-plan-web-report-v6") throw new Error("Unbekanntes Berichtsformat");
    categoryNames = new Map(data.categories.map(({ id, name }) => [id, name]));
    chapterNames = new Map(data.chapters.map(({ id, name }) => [id, name]));
    allRows = new Map([...data.puzzles, ...data.candidates].map((row) => [row.id, row]));
    selectOptions("chapter", chapterNames);
    selectOptions("category", categoryNames);
    selectOptions("status", Object.entries(statusNames));
    form.addEventListener("submit", (event) => event.preventDefault());
    form.addEventListener("input", renderCurrentView);
    form.addEventListener("reset", () => setTimeout(renderCurrentView, 0));
    window.addEventListener("hashchange", renderCurrentView);
    find("#close-detail").addEventListener("click", () => dialog.close());
    find("#back-detail").addEventListener("click", () => {
      const previous = historyInDialog.pop();
      redrawDialog(previous.redraw);
      find("#back-detail").hidden = !historyInDialog.length;
      find("#close-detail").focus();
    });
    find("#close-background").addEventListener("click", () => backgroundDialog.close());
    backgroundDialog.addEventListener("cancel", (event) => {
      event.preventDefault();
      backgroundDialog.close();
    });
    backgroundDialog.addEventListener("close", () => {
      if (backgroundDialog.open) return;
      backgroundBody.replaceChildren();
      if (dialog.open) {
        const zoom = find(".background-zoom:not([hidden])");
        const target = detailPuzzleId === backgroundDialog.dataset.puzzle && zoom
          ? zoom : find("#close-detail");
        target.focus({ preventScroll: true });
      }
    });
    dialog.addEventListener("close", () => {
      if (backgroundDialog.open) backgroundDialog.close();
      detailPuzzleId = undefined;
      historyInDialog.length = 0;
      currentDialog = null;
      if (dialogOpener?.isConnected) dialogOpener.focus();
      else (focusChapterAction(dialogOpener?.dataset.chapterAction) ||
        Array.from(document.querySelectorAll(".entry-title")).find(b => b.textContent === dialogOpener?.textContent) ||
        find(".tabs [aria-current]"))?.focus();
    });
    metadata();
    render();
    status.hidden = true;
    find("#report").hidden = false;
    await startOperations();
  } catch (error) {
    status.textContent = `Die Auswertung konnte nicht geladen werden. ${error.message}`;
    status.setAttribute("role", "alert");
  }
}

start();

function redrawDialog(draw = currentDialog) {
  if (!dialog.open || !draw) return;
  redrawing = true;
  const focused = document.activeElement;
  const editing = focused?.id === "comment-text";
  const scrollTop = dialog.scrollTop;
  const selection = editing && [focused.selectionStart, focused.selectionEnd];
  try { draw(); } finally { redrawing = false; }
  dialog.scrollTop = scrollTop;
  if (editing && find("#comment-text")) {
    find("#comment-text").focus({ preventScroll: true });
    find("#comment-text").setSelectionRange(...selection);
  }
}

function updateOperations(message) {
  find("#comment-status").textContent = [commentFeedback, comments.message].filter(Boolean).join(" ");
  if (commentIntent && !commentWriting) {
    find("#comment-status").append(" ", button("Anmerkung öffnen", "link-button", () => showEntry(commentIntent.row)));
  }
  if (message) find("#live-status").textContent = message;
  find("#access").hidden = !api || Boolean(session?.editing);
  find("#logout").hidden = !session?.editing;
  find("#refresh").hidden = !api;
  find("#latest").hidden = !live?.stale;
  const orphans = find("#orphans");
  orphans.replaceChildren();
  for (const row of live?.rows?.values() || []) {
    if (row.validity === "needs_review") {
      const draw = () => showDialog(row.puzzle_id, [editor(row.puzzle_id, allRows.get(row.puzzle_id))], draw);
      orphans.append(button("Vormerkung prüfen · " + row.puzzle_id, "quiet", draw));
    }
  }
  renderCurrentView();
}

function renderCurrentView() {
  render();
  redrawDialog();
}

function reservationLabel(row) {
  return row.validity === "needs_review" ? "Vormerkung prüfen · " + (row.chapter_name || row.chapter_id)
    : "Bereits für " + row.chapter_name + " vorgemerkt";
}

async function request(path, method = "GET", body, csrf = false) {
  const headers = {};
  if ((path === "state" && method === "GET") || (path === "ideas" && method === "POST") ||
      (path.startsWith("reservations/") && method === "PUT") || path === "comments" || path.startsWith("comments/")) {
    headers["X-Plan-Web-Projection"] = projection;
  }
  if (body !== undefined) {
    headers["Content-Type"] = "application/json";
    headers["X-Plan-Web-Request"] = "1";
    if (csrf && session?.csrf_token) headers["X-CSRF-Token"] = session.csrf_token;
  }
  const response = await fetch(new URL(path, api), {
    method, headers, body: body === undefined ? undefined : JSON.stringify(body),
    cache: "no-store", credentials: "same-origin", redirect: "error", signal: AbortSignal.timeout(60000),
  });
  const result = await response.json();
  if (!response.ok) throw Object.assign(new Error(result.error?.message || "Dienst nicht verfügbar."), result.error, { status: response.status });
  return result;
}

function writeStateUnavailable(error) {
  return typeof error.code !== "string" || ["write_unconfirmed", "rate_limited", "upstream_unavailable",
    "service_unavailable", "data_invalid", "capacity_exceeded",
    "report_unavailable", "report_incompatible"].includes(error.code);
}

async function refreshSession() {
  const sequence = ++sessionSequence;
  try {
    const value = await request("session");
    if (sequence === sessionSequence) session = value;
  } catch {
    if (sequence === sessionSequence) session = null;
  }
}

async function readIdeas(ticket) {
  try {
    inbox.accept(ticket, await request("ideas"));
  } catch (error) {
    inbox.unavailable(ticket, error.code === "method_not_allowed" ? upgradeMessage : "Vorschläge nicht verfügbar.");
  }
  renderInbox();
}

function applyState(sequence, ticket, value) {
  inbox.accept(ticket, value);
  renderInbox();
  if (sequence !== live.sequence) return;
  reservationsLoading = false;
  if (!Array.isArray(value.reservations) || !value.observed_at) {
    if (value.report?.snapshot_id !== live.context.snapshot_id ||
        value.report?.manifest_sha256 !== live.context.manifest_sha256) live.stale = true;
    if (value.entry) {
      const row = value.entry;
      live.revisions.set(row.puzzle_id, Math.max(live.revisions.get(row.puzzle_id) || 0, row.revision));
    }
    live.rows = null;
    updateOperations(upgradeMessage);
  } else if (live.accept(sequence, value)) {
    updateOperations("Vormerkungen gelesen · " + new Date(value.observed_at).toLocaleString("de-DE"));
  } else {
    updateOperations(live.stale ? "Dieser Bericht ist veraltet." : "Datenstand unklar. Bitte aktualisieren.");
  }
}

async function refreshState(afterConflict = false) {
  if (writing && !afterConflict) return;
  const ticket = inbox.begin();
  if (!live || live.stale) return readIdeas(ticket);
  const sequence = live.begin(), commentTicket = comments.begin();
  if (!live.rows && !reservationsLoading) {
    reservationsLoading = true;
    updateOperations("Vormerkungen werden geladen …");
  }
  const first = initialState;
  initialState = false;
  try {
    let value;
    try {
      value = await request("state");
    } catch (error) {
      const older = error.status === 400 && error.code === "invalid_request";
      const migration = error.status === 503 && error.code === "comments_not_initialized";
      if (!first || (!older && !migration)) throw error;
      projection = "expanded-v1";
      comments.unavailable(commentTicket, migration ? "Die Datenmigration für Anmerkungen steht aus." : upgradeMessage);
      value = await request("state");
    }
    if (projection === "expanded-v2" && !commentWriting) {
      comments.accept(commentTicket, value, live.context, allRows);
    }
    applyState(sequence, ticket, value);
  } catch (error) {
    if (projection === "expanded-v2") comments.unavailable(commentTicket, "Anmerkungen nicht verfügbar.");
    if (sequence !== live.sequence) return;
    reservationsLoading = false;
    live.rows = null;
    updateOperations("Aktuelle Vormerkungen nicht verfügbar.");
    if (["report_unavailable", "report_incompatible"].includes(error.code)) {
      if (ticket >= inbox.applied) await readIdeas(ticket);
    } else {
      inbox.unavailable(ticket, "Vorschläge nicht verfügbar.");
      renderInbox();
    }
  }
}

function commentPanel(row) {
  const box = element("section", { class: "comment-panel" }, element("h3", {}, "Anmerkungen"));
  const available = comments.groups && !live?.stale;
  const rows = available ? comments.groups.get(row.id) || [] : [];
  if (!available) box.append(element("p", {}, live?.stale ? "Dieser Bericht ist veraltet." : comments.message));
  else if (!rows.length) box.append(element("p", {}, "Noch keine Anmerkungen."));
  for (const entry of rows) {
    const time = element("time", { datetime: entry.created_at }, commentDate(entry.created_at));
    const remove = button("Löschen", "quiet", () => {
      if (!window.confirm("Diese Anmerkung löschen?\n\n" + entry.text)) return;
      commentIntent = { row, path: "comments/" + entry.comment_id, method: "DELETE",
        body: { operation_id: crypto.randomUUID(), expected_revision: 1, report_context: live.context } };
      sendComment();
    });
    remove.disabled = Boolean(commentIntent);
    box.append(element("article", {}, time, element("p", { class: "comment-text" }, entry.text), remove));
  }
  if (commentIntent?.row.id === row.id) {
    if (!commentWriting) box.append(button("Speicherung erneut prüfen", "quiet", sendComment));
    box.append(element("p", { role: "status" }, commentFeedback));
  }
  if (!available && !commentDrafts.has(row.id)) return box;
  const input = element("textarea", { id: "comment-text", rows: "3" });
  input.value = commentDrafts.get(row.id) || "";
  const count = element("output", { for: input.id });
  const add = button("Anmerkung hinzufügen", "quiet", () => {
    if (!validComment(input.value) || commentIntent || !available) return;
    commentIntent = { row, path: "comments", method: "POST", body: { operation_id: crypto.randomUUID(),
      report_context: live.context, subject: { kind: row.hint ? "idea" : "puzzle", id: row.id },
      text: normalizedComment(input.value) } };
    sendComment();
  });
  const updateCount = () => {
    count.textContent = [...normalizedComment(input.value)].length + " / 1000";
    add.disabled = !available || Boolean(commentIntent) || !validComment(input.value);
  };
  input.readOnly = Boolean(commentIntent?.row.id === row.id && commentIntent.method === "POST");
  input.oninput = () => {
    commentDrafts.set(row.id, input.value);
    updateCount();
  };
  updateCount();
  box.append(element("label", {}, "Neue Anmerkung", input), count, add);
  return box;
}

async function sendComment() {
  if (commentWriting || !commentIntent || projection !== "expanded-v2") return;
  const intent = commentIntent;
  commentWriting = true;
  comments.begin();
  refreshInFlight = null;
  commentFeedback = "Anmerkung wird gespeichert …";
  updateOperations();
  try {
    const value = await request(intent.path, intent.method, intent.body);
    const adding = intent.method === "POST";
    const expectedId = adding ? intent.body.operation_id : intent.path.split("/")[1];
    if (!validCommentReceipt(value, intent.body.operation_id, expectedId, adding)) throw new Error("Ungültige Quittung.");
    const current = value.report?.snapshot_id === live.context.snapshot_id &&
      value.report?.manifest_sha256 === live.context.manifest_sha256;
    if (current && !comments.accept(comments.begin(), value, live.context, allRows)) throw new Error("Ungültige Anmerkungsliste.");
    if (!current) {
      live.stale = true;
      live.rows = null;
      comments.unavailable(comments.begin(), "Dieser Bericht ist veraltet.");
    }
    if (adding) commentDrafts.delete(intent.row.id);
    commentIntent = null;
    commentFeedback = value.revision === 2 ? "Anmerkung gelöscht." : "Anmerkung gespeichert.";
  } catch (error) {
    const unclear = writeStateUnavailable(error) || reservationNeedsRetry(Boolean(intent.unconfirmed), error);
    intent.unconfirmed = unclear;
    commentFeedback = unclear ? "Speicherung unbestätigt · " + intent.row.name + "." : error.message;
    comments.unavailable(comments.begin(), "Bitte Planungsdaten aktualisieren.");
    if (!unclear) commentIntent = null;
    if (error.code === "report_conflict") { live.stale = true; live.rows = null; }
  } finally {
    commentWriting = false;
    refreshInFlight = null;
    updateOperations();
    if (dialog.open) (find("#comment-text") || find("#close-detail")).focus();
  }
}

function editor(id, row) {
  const box = element("section", { class: "reservation" }, element("h3", {}, "Vormerkung"));
  if (!live?.rows) {
    if (drafts.get(id)?.message) box.append(element("p", {role: "status"}, drafts.get(id).message));
    box.append(element("p", {}, live?.stale ? "Bericht veraltet." : "Aktueller Stand nicht verfügbar."));
    return box;
  }
  const entry = live.rows.get(id);
  const revision = entry?.revision || 0;
  box.append(element("p", {}, entry?.chapter_id ? reservationLabel(entry) : "Keine Vormerkung."));
  const options = reservationMatches(row, chapterNames);
  const draft = drafts.get(id);
  if (!options.length && !entry?.chapter_id && !draft?.retry) return box;
  const select = element("select", { "aria-label": "Gewünschte Vormerkung" });
  select.append(element("option", { value: "" }, "Keine Vormerkung"));
  const provisional = row?.assessment.status === "stale";
  if (provisional && options.length) box.append(element("p", {},
    "Frühere Empfehlungen sind auswählbar. Eine solche Vormerkung bleibt bis zur erneuten Beurteilung prüfbedürftig."));
  for (const item of options) select.append(element("option", { value: item.chapter },
    `${chapterNames.get(item.chapter)} · ${item.strength}${provisional ? " · erneut prüfen" : ""}`));
  if (entry?.chapter_id && !options.some(item => item.chapter === entry.chapter_id)) {
    select.append(element("option", { value: entry.chapter_id, disabled: true },
      `${entry.chapter_name || entry.chapter_id} · nicht mehr auswählbar`));
  }
  select.value = draft ? (draft.chapter_id || "") : (entry?.chapter_id || "");
  select.onchange = () => {
    drafts.set(id, { chapter_id: select.value || null, expected_revision: revision });
    redrawDialog();
  };
  box.append(select);
  if (!session?.editing) box.append(element("p", {}, "Zum Speichern Bearbeiten freischalten."));
  const save = button(draft?.retry ? "Speicherung erneut prüfen" : "Vormerkung speichern", "quiet", async () => {
    if (writing || !session?.editing || !live?.rows) return;
    const intent = drafts.get(id) || { chapter_id: select.value || null, expected_revision: revision };
    intent.payload ??= {
      operation_id: crypto.randomUUID(), expected_revision: intent.expected_revision,
      report: live.context, chapter_id: intent.chapter_id,
    };
    drafts.set(id, intent);
    writing = true;
    refreshInFlight = null;
    const sequence = live.begin();
    const ticket = inbox.begin();
    intent.message = "Wird gespeichert …";
    redrawDialog();
    try {
      const value = await request("reservations/" + id, "PUT", intent.payload, true);
      applyState(sequence, ticket, value);
      drafts.delete(id);
      find("#action-status").textContent = value.entry.revision > value.applied_revision
        ? "Gespeichert. Inzwischen liegt eine Folgeänderung vor."
        : value.entry.validity === "needs_review" ? "Vormerkung gespeichert · erneut prüfen." : "Vormerkung gespeichert.";
    } catch (error) {
      intent.retry = reservationNeedsRetry(Boolean(intent.retry), error);
      intent.message = intent.retry ? "Speicherung unbestätigt. " + (error.message || "") : error.message;
      if (["editing_required", "csrf_rejected"].includes(error.code)) await refreshSession();
      if (error.code === "report_conflict") { live.stale = true; live.rows = null; }
      if (error.code !== "rate_limited" && writeStateUnavailable(error)) {
        reservationsLoading = false;
        live.rows = null;
        updateOperations("Aktuelle Vormerkungen nicht verfügbar. Bitte Planungsdaten aktualisieren.");
      }
      if (!intent.retry) delete intent.payload;
      if (["report_conflict", "revision_conflict", "operation_conflict", "write_conflict"].includes(error.code)) {
        await refreshState(true);
      }
    } finally {
      writing = false;
      refreshInFlight = null;
      updateOperations(live.stale ? "Dieser Bericht ist veraltet." : null);
    }
  });
  const changed = draft && draft.expected_revision !== revision;
  save.disabled = writing || !session?.editing || (changed && !draft.retry) ||
    (!draft?.retry && (select.value || null) === (entry?.chapter_id || null));
  select.disabled = writing || Boolean(draft?.retry);
  box.append(save);
  if (draft?.message) box.append(element("p", { role: "status" }, draft.message));
  if (changed && !draft.retry) box.append(element("p", {}, "Zwischenzeitlich geändert. Bitte Auswahl erneut bestätigen."),
    button("Aktuellen Stand übernehmen", "quiet", () => { drafts.delete(id); redrawDialog(); }));
  return box;
}

async function startOperations() {
  const base = data.snapshot.baseUrl && new URL(data.snapshot.baseUrl);
  if (!base || base.origin !== location.origin) {
    reservationsLoading = false;
    comments.unavailable(comments.begin(), "In der statischen Vorschau sind Anmerkungen nicht verfügbar.");
    inbox.unavailable(inbox.begin(), "Vorschläge nicht verfügbar.");
    renderInbox();
    updateOperations("Statische Vorschau · Aktuelle Vormerkungen nicht verfügbar.");
    return;
  }
  api = new URL("api/v1/", base);
  find("#latest").href = base.href;
  find("#intake").hidden = false;
  const feedback = find("#action-status");
  find("#unlock").onsubmit = async event => {
    event.preventDefault();
    const form = event.target;
    const body = { code: form.elements.code.value, remember: form.elements.remember.checked };
    form.elements.code.value = "";
    ++sessionSequence;
    try {
      session = await request("unlock", "POST", body);
      feedback.textContent = "Bearbeitungsmodus aktiv.";
      find("#access").open = false;
    } catch (error) { feedback.textContent = error.message; }
    await refreshSession();
    updateOperations();
  };
  find("#logout").onclick = async () => {
    ++sessionSequence;
    try {
      session = await request("logout", "POST", {}, true);
      feedback.textContent = "Bearbeitungsmodus beendet.";
    } catch (error) { feedback.textContent = error.message; }
    await refreshSession();
    updateOperations();
  };
  const search = find("#idea-search");
  search.oninput = () => { searchUsed = true; page = 1; renderInbox(); };
  for (const [selector, delta] of [["#idea-prev", -1], ["#idea-next", 1]]) {
    find(selector).onclick = event => {
      if (event.currentTarget.getAttribute("aria-disabled") === "true") return;
      page += delta;
      renderInbox();
    };
  }
  const form = find("#idea");
  let pending, receipt, submitting = false;
  try { pending = JSON.parse(sessionStorage.getItem("plan-web-pending-idea")); } catch {}
  if (pending) {
    form.elements.name.value = pending.name;
    find("#intake").open = true;
  }
  const showReceipt = entry => {
    find("#receipt-info").textContent = entry.entry_id + " · " + ideaStatus[entry.status];
    find("#receipt-details").hidden = false;
  };
  form.onsubmit = async event => {
    event.preventDefault();
    if (submitting) return;
    const name = form.elements.name.value;
    if (pending?.name !== name) pending = { request_id: crypto.randomUUID(), name };
    try { sessionStorage.setItem("plan-web-pending-idea", JSON.stringify(pending)); } catch {}
    const submit = form.querySelector("button");
    submitting = submit.disabled = true;
    form.elements.name.disabled = true;
    const message = find("#receipt");
    message.textContent = "Vorschlag wird gespeichert …";
    try {
      const result = await request("ideas", "POST", pending);
      if (result.entry?.entry_id !== pending.request_id || !Object.hasOwn(ideaStatus, result.entry.status)) {
        throw new Error("Speicherung unbestätigt.");
      }
      receipt = result.entry.entry_id;
      find("#receipt-details").open = false;
      showReceipt(result.entry);
      const open = result.entry.status === "open";
      message.textContent = open ? "Vorschlag gespeichert." : "Bereits bearbeitet · " + ideaStatus[result.entry.status] + ".";
      const expanded = inbox.confirm(result);
      refreshInFlight = null;
      if (expanded && open) search.value = "";
      renderInbox(expanded && open ? receipt : null);
      pending = null;
      form.reset();
      try { sessionStorage.removeItem("plan-web-pending-idea"); } catch {}
    } catch (error) {
      message.textContent = error.message + " · Erneut senden möglich.";
      if (writeStateUnavailable(error)) {
        inbox.invalidate("Vorschläge nicht verfügbar.");
        refreshInFlight = null;
        renderInbox();
      }
    } finally { submitting = submit.disabled = false; form.elements.name.disabled = false; }
  };
  find("#receipt-refresh").onclick = async () => {
    const id = receipt;
    try {
      const { entry } = await request("ideas/" + id);
      if (receipt === id) showReceipt(entry);
    } catch (error) { if (receipt === id) find("#receipt-info").textContent = id + " · " + error.message; }
  };
  try {
    const manifest = await fetch("./manifest.json");
    if (!manifest.ok) throw new Error();
    const bytes = await manifest.arrayBuffer();
    const digest = new Uint8Array(await crypto.subtle.digest("SHA-256", bytes));
    const hash = Array.from(digest, b => b.toString(16).padStart(2, "0")).join("");
    const id = location.pathname.match(/\/snapshots\/([1-9][0-9]*-[1-9][0-9]*-[0-9a-f]{40})\/(?:index\.html)?$/)?.[1];
    if (!id) throw new Error();
    live = new LiveState({ snapshot_id: id, manifest_sha256: hash });
  } catch {
    reservationsLoading = false;
    comments.unavailable(comments.begin(), "Berichtskontext nicht verfügbar.");
    updateOperations("Berichtskontext nicht verfügbar.");
  }
  const refresh = () => {
    if (refreshInFlight) return refreshInFlight;
    const work = Promise.all([refreshSession(), refreshState()]).then(() => updateOperations());
    refreshInFlight = work;
    return work.finally(() => { if (refreshInFlight === work) refreshInFlight = null; });
  };
  find("#refresh").onclick = refresh;
  window.addEventListener("focus", refresh);
  await refresh();
}
