import { byName, chapterPools, filterRows, groupRows, levels, matches,
  modeNames, sizeClass, sizeNames, statusNames } from "./report.mjs";

const views = { kampagne: "Kampagne", bestand: "Bestand", motivideen: "Motivideen" };
const find = (selector) => document.querySelector(selector);
const form = find("#filters");
const dialog = find("#detail");
const dialogBody = find("#dialog-body");
const number = new Intl.NumberFormat("de-DE");
let data, chapterNames, categoryNames, allRows;
const sortByView = { bestand: "name", motivideen: "name" };
let dialogOpener;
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

function statusBadge(row) {
  const status = row.assessment.status;
  return badge(statusNames[status], status === "stale" ? "attention" : status === "assessed" ? "" : "neutral");
}

function puzzleImages(row, detail) {
  const pair = element("div", { class: detail ? "puzzle-images detail-images" : "puzzle-images" });
  for (const [src, label] of [[row.grid, "Lösungsraster"], [row.preview, "Abschlussbild"]]) {
    const image = element("img", { src, alt: detail ? "" : label, loading: detail ? "eager" : "lazy" });
    if (detail) pair.append(element("figure", {}, image, element("figcaption", {}, label)));
    else pair.append(image);
  }
  return pair;
}

function showDialog(title, body) {
  if (dialog.open) {
    historyInDialog.push({
      title: find("#dialog-title").textContent, body: [...dialogBody.childNodes],
      opener: document.activeElement,
    });
  }
  find("#dialog-title").textContent = title;
  dialogBody.replaceChildren(...body);
  find("#back-detail").hidden = !historyInDialog.length;
  if (!dialog.open) {
    dialogOpener = document.activeElement;
    dialog.showModal();
  }
  dialog.scrollTop = 0;
  find("#close-detail").focus();
}

function showEntry(row) {
  const body = [];
  if (row.preview) body.push(puzzleImages(row, true));
  body.push(element("p", { class: "muted" }, metrics(row)));
  const tags = element("div", { class: "entry-info" }, statusBadge(row));
  if (row.preview) tags.prepend(badge(row.difficulty));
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
  if (review.preferred) body.push(element("p", {}, `${review.status === "stale" ? "Frühere Vormerkung" : "Vormerkung"} · ${chapterNames.get(review.preferred)}`));
  if (row.produced) {
    const other = allRows.get(row.produced.id);
    body.push(element("h3", {}, "Registriertes Rätsel"),
      button(row.produced.name, "link-button", () => showEntry(other)),
      element("p", {}, row.produced.reason));
    if (row.produced.stale) body.push(badge("Verknüpfung erneut prüfen", "attention"));
  }
  const sources = element("div", { class: "entry-info" }, element("code", {}, row.id),
    sourceLink(row.hint ? "Offizielle Motividee" : "Rätselrecord", row.source));
  if (row.definition) sources.append(sourceLink("Definition", row.definition));
  sources.append(sourceLink("Planungsdaten", `tools/plan_web/${row.hint ? "candidates" : "puzzles"}.json`));
  body.push(sources);
  showDialog(row.name, body);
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
    if (row.preview) tags.prepend(badge(row.difficulty));
    if (row.visible === false) tags.append(badge("Ausgeblendet", "neutral"));
    if (row.produced) tags.append(badge(row.produced.stale ? "Verknüpfung erneut prüfen" : "Bereits umgesetzt", row.produced.stale ? "attention" : ""));
    const possible = matches(row);
    if (possible.length) tags.append(badge(possible.length > 1 ? `${possible.length} mögliche Kapitel` : chapterNames.get(possible[0].chapter), "neutral"));
    if (row.assessment.preferred && row.assessment.status === "assessed") tags.append(badge(`Vorgemerkt: ${chapterNames.get(row.assessment.preferred)}`, "neutral"));
    contents.append(tags);
    const article = element("article", { class: row.preview ? "entry" : "entry no-image" });
    if (row.preview) article.append(puzzleImages(row, false));
    article.append(contents);
    list.append(article);
  }
  return list;
}

function showList(title, rows) {
  showDialog(title, [element("p", { class: "muted" }, `${number.format(rows.length)} Motive`), entries(rows)]);
}

function groupCharts(chapter, rows) {
  const blocks = element("section", { class: "chart-group" });
  const groups = [
    ["Kategorie", (row) => row.category, categoryNames],
    ["Variante", (row) => row.mode, new Map(Object.entries(modeNames))],
    ["Längste Rasterseite", sizeClass, new Map(Object.entries(sizeNames))],
    ["Schwierigkeit", (row) => row.difficulty, new Map(levels.map((level) => [level, level]))],
  ];
  for (const [heading, keyFor, labels] of groups) {
    blocks.append(element("h3", {}, heading));
    const counts = groupRows(rows, keyFor);
    const bars = heading === "Kategorie" ? [...labels].filter(([key]) => counts.has(key)) : [...labels];
    for (const [key, label] of bars) {
      const group = counts.get(key) || [];
      const bar = button(element("span", {}, label), "bar-row", () => showList(`${chapter.name} · ${label}`, group));
      bar.append(element("meter", { min: "0", max: rows.length, value: group.length, "aria-hidden": "true" }), element("span", {}, String(group.length)));
      blocks.append(bar);
    }
  }
  showDialog(`${chapter.name} · Verteilungen`, [element("p", {}, chapter.scope), element("p", { class: "muted" }, `${rows.length} fertige Rätsel im gefilterten Eignungspool`),
    rows.length ? blocks : empty()]);
}

function chapterCard(chapter, pools) {
  const ready = [...pools.passend, ...pools.denkbar];
  const heading = element("h3", {}, button(chapter.name, "chapter-title",
    () => groupCharts(chapter, ready)));
  const counts = element("div", { class: "chapter-metrics" });
  for (const [key, label, title] of [
    ["passend", "Passend", "Passende fertige Rätsel"],
    ["denkbar", "Denkbar", "Denkbare fertige Rätsel"],
    ["supply", "Motivideen", "Unproduzierte Motivideen"],
  ]) {
    const rows = pools[key];
    const count = button(element("strong", {}, String(rows.length)), "count-button", () => showList(`${chapter.name} · ${title}`, rows));
    count.append(label);
    counts.append(count);
  }
  const distribution = element("div", { class: "distribution", "aria-label": "Schwierigkeit fertiger Rätsel" });
  const grouped = groupRows(ready, (row) => row.difficulty);
  for (const key of levels) {
    const rows = grouped.get(key) || [];
    distribution.append(button(`${key} · ${rows.length}`, "", () => showList(`${chapter.name} · ${key}`, rows)));
  }
  const total = data.targets.regular + data.targets.master;
  const gap = Math.max(0, total - pools.reserved.length);
  const foot = element("div", { class: "chapter-foot" },
    button(`Vorgemerkt: ${pools.reserved.length}`, "link-button", () => showList(`${chapter.name} · Vorgemerkte fertige Rätsel`, pools.reserved)),
    element("span", { class: "muted" }, `${gap} bis zum Planziel`),
    button("Verteilungen", "link-button", () => groupCharts(chapter, ready)));
  return element("article", { class: "chapter" }, heading, counts, distribution, foot);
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
    for (const chapter of group) grid.append(chapterCard(chapter, chapterPools(chapter.id, puzzles, ideas, data.puzzles)));
    root.append(element("section", { class: "chapter-section" },
      element("div", { class: "section-head" }, element("h2", {}, title),
        element("p", { class: "muted" }, `Plan je Kapitel · ca. ${total} Rätsel (${targets.regular} regulär, ${targets.master} Meister)`)), grid));
  }
  return root;
}

function listView(rows, view) {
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
      const contents = list.length ? button(String(list.length), "cell", () => showList(label, list)) : "0";
      if (list.length) contents.setAttribute("aria-label", `${label}: ${list.length} Treffer`);
      tr.append(element("td", {}, contents));
    }
    body.append(tr);
  }
  table.append(body);
  return element("div", { class: "table-scroll", tabindex: "0" }, table);
}

function render() {
  const hash = location.hash.slice(1);
  const view = Object.hasOwn(views, hash) ? hash : "kampagne";
  const filter = Object.fromEntries(new FormData(form));
  const puzzles = filterRows(data.puzzles, filter);
  const ideas = filterRows(data.candidates, filter, { ideas: true });
  const inIdeas = view === "motivideen";
  find("#visibility").hidden = inIdeas;
  find("#difficulty").hidden = inIdeas;
  find("#matrix").hidden = inIdeas;
  document.querySelectorAll(".tabs a").forEach((tab) => tab.hash === `#${view}`
    ? tab.setAttribute("aria-current", "page") : tab.removeAttribute("aria-current"));
  find("#view-title").textContent = views[view];
  const targets = data.targets;
  const eligible = puzzles.filter((row) => matches(row).length);
  const missing = (rows) => rows.filter((row) => ["unreviewed", "unresolved", "stale"].includes(row.assessment.status)).length;
  const availableIdeas = ideas.filter((row) => !row.produced);
  const stats = view === "kampagne" ? [
    [puzzles.length, "Registrierte Rätsel im Filter"],
    [eligible.length, "Davon kapitelgeeignet"],
    [availableIdeas.length, "Unproduzierte Ideen im Filter"],
    [(targets.regular + targets.master) * data.chapters.length, "Rätsel im Kampagnenplan"],
  ] : inIdeas ? [
    [ideas.length, "Offizielle Ideen im Filter"],
    [availableIdeas.length, "Unproduziert"],
    [ideas.length - availableIdeas.length, "Mit Rätsel verknüpft"],
    [missing(ideas), "Beurteilung offen"],
  ] : [
    [puzzles.length, "Registrierte Rätsel im Filter"],
    [eligible.length, "Mit möglichen Kapiteln"],
    [puzzles.filter((row) => row.difficulty).length, "Mit Schwierigkeitsstufe"],
    [missing(puzzles), "Beurteilung offen"],
  ];
  find("#summary").replaceChildren(...stats.map(([value, name]) =>
    element("div", { class: "stat" }, element("strong", {}, number.format(value)), name)));
  const rows = inIdeas ? ideas : puzzles;
  find("#view-body").replaceChildren(view === "kampagne" ? campaign(puzzles, ideas, filter) : listView(rows, view));
  const matrixBody = find("#matrix-body");
  if (inIdeas) matrixBody.replaceChildren();
  else matrixBody.replaceChildren(matrix(puzzles));
}

function metadata() {
  const snapshot = data.snapshot;
  const date = new Intl.DateTimeFormat("de-DE", { dateStyle: "medium", timeStyle: "short", timeZone: "Europe/Berlin" });
  const target = (data.targets.regular + data.targets.master) * data.chapters.length;
  const groups = data.targets.groups.map((group) => `${group.count} ${group.kind === "master" ? "Meister" : "regulär"} ${group.stars ? `ab ${group.stars} Kapitelsternen` : "sofort"}`);
  find("#source").append(
    link(`Quellcommit ${snapshot.commit.slice(0, 10)}`, snapshot.sourceUrl),
    element("span", {}, `Erzeugt am ${date.format(new Date(snapshot.generatedAt))} (Berlin)`),
    snapshot.runUrl ? link("GitHub-Lauf", snapshot.runUrl) : element("span", {}, "Lokaler Lauf"),
    snapshot.baseUrl ? link("Bereitstellungsziel", snapshot.baseUrl) : "",
    element("details", {}, element("summary", {}, "Quellen und Zählweise"),
      element("p", {}, `Kapitelreihenfolge offen. Planungswerte: ${target} Rätsel, davon ${data.targets.master * data.chapters.length} Meister, bis zu ${number.format(target * 3)} Sterne. ${groups.join(" · ")}.`),
      element("p", {}, "Eignungspools können dasselbe Motiv enthalten. Die Gesamtsumme zählt jede Rätsel-ID einmal. Vorgemerkte fertige Rätsel werden kapitelweise unabhängig von den Filtern gezählt."),
      element("p", {}, sourceLink("Kategorien", "content/categories.json"), " · ", sourceLink("Motivideen", "docs/production/MOTIF_IDEAS.md"),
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
    if (data.format !== "picross-plan-web-report-v2") throw new Error("Unbekanntes Berichtsformat");
    categoryNames = new Map(data.categories.map(({ id, name }) => [id, name]));
    chapterNames = new Map(data.chapters.map(({ id, name }) => [id, name]));
    allRows = new Map([...data.puzzles, ...data.candidates].map((row) => [row.id, row]));
    selectOptions("chapter", chapterNames);
    selectOptions("category", categoryNames);
    selectOptions("status", Object.entries(statusNames));
    form.addEventListener("submit", (event) => event.preventDefault());
    form.addEventListener("input", render);
    form.addEventListener("reset", () => setTimeout(render, 0));
    window.addEventListener("hashchange", render);
    find("#close-detail").addEventListener("click", () => dialog.close());
    find("#back-detail").addEventListener("click", () => {
      const previous = historyInDialog.pop();
      find("#dialog-title").textContent = previous.title;
      dialogBody.replaceChildren(...previous.body);
      find("#back-detail").hidden = !historyInDialog.length;
      previous.opener.focus();
    });
    dialog.addEventListener("close", () => {
      historyInDialog.length = 0;
      dialogOpener?.focus();
    });
    metadata();
    render();
    status.hidden = true;
    find("#report").hidden = false;
  } catch (error) {
    status.textContent = `Die Auswertung konnte nicht geladen werden. ${error.message}`;
    status.setAttribute("role", "alert");
  }
}

start();
