/* PE v1. Drafts remain in memory; only the session capability survives refresh. */
'use strict';
const $ = id => document.getElementById(id);
let token = location.hash.slice(1) || sessionStorage.getItem('pe-session') || '';
history.replaceState(null, '', '/');
if (/^[0-9a-f]{64}$/.test(token)) sessionStorage.setItem('pe-session', token);
let translationDirty = false, noteDirty = false;
let listing, current, plan, busy = false, dirty = false, imports = {}, blobs = [], generation = 0;
let pendingRead = null, focusAfter = null;
const pictureCache=new Map(); let importAssets={}, shownPictures={}, stockState = null, revealSuffix = null;
function message(text, error = false) { $('status').textContent = text; $('status').classList.toggle('error', error); }
function controls(value) {
  busy = value; document.body.classList.toggle('busy', value);
  const locked = !!pendingRead;
  $('maintenance-main').inert = $('stock').inert = locked;
  $('translations').inert = $('notes').inert = value;
  for (const button of document.querySelectorAll('button:not(#translations button):not(#notes button)')) {
    if (['stop','theme'].includes(button.id)) continue;
    button.disabled = value || (locked && !['retry-read','recover'].includes(button.id)) ||
      (listing?.migration_required && ['check','apply','categories'].includes(button.id)) ||
      (button.id === 'stock-publish' && !stockState?.entries.length);
  }
  for (const input of $('form').querySelectorAll('input,select,textarea')) input.disabled = value || locked;
  $('stock-auth').disabled = value;
}
async function api(route, body, binaryType) {
  const headers = {'X-PE-Session': token};
  const options = {headers, cache: 'no-store'};
  if (body !== undefined) {
    options.method = 'POST'; headers['Content-Type'] = binaryType || 'application/json';
    options.body = binaryType ? body : JSON.stringify(body);
  }
  const response = await fetch('/api/pe/v1/' + route, options);
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || 'Dienstfehler ' + response.status);
  return data;
}
async function job(route, body, binaryType) {
  const start = await api(route, body, binaryType);
  for (;;) {
    await new Promise(resolve => setTimeout(resolve, 100));
    const state = await api('status');
    $('recovery').hidden = !state.recovery_required;
    const item = state.job;
    if (!item || item.id !== start.job) throw new Error('Die aktive Fachoperation hat gewechselt. Neu laden.');
    message(item.stage + ' · ' + item.elapsed_seconds + ' s');
    if (item.state === 'error') throw new Error(item.error);
    if (item.state === 'done') return item.result;
  }
}
async function perform(fn) {
  if (busy || (pendingRead && fn !== readBack && fn !== recover)) return;
  const trigger = (dirty || plan) && document.activeElement;
  controls(true);
  try { await fn(); } catch (error) { message(error.message, true); }
  finally {
    controls(false);
    if (pendingRead) $('retry-read').focus();
    else if (focusAfter) focusAfter.focus();
    else if (plan && trigger?.disabled === false) trigger.focus({preventScroll:true});
    focusAfter = null;
  }
}
function mark() {
  dirty = true; plan = null; $('preview').hidden = true;
  $('dirty').textContent = 'Ungespeicherte Änderungen'; $('dirty').classList.add('changed');
}
function clean() {
  dirty = false; plan = null; imports = {}; importAssets={}; $('preview').hidden = true;
  $('dirty').textContent = 'Gespeichert'; $('dirty').classList.remove('changed');
}
function clearDetail() {
  generation++;
  current = plan = null;
  imports = {}; importAssets = {}; shownPictures = {}; revealSuffix = null;
  for (const url of blobs) URL.revokeObjectURL(url);
  blobs = []; pictureCache.clear();
  $('form').hidden = $('preview').hidden = $('revision-warning').hidden = true;
  $('empty').hidden = false;
  $('form').reset();
  $('category').replaceChildren();
  $('grid').width = 0;
  clearOffer();
  for (const id of ['title','dimensions','palette','clues','grid-status','background-note',
    'reveal-info','background-info','reveal-pictures','background-pictures',
    'composition-background','plan-summary','plan-files','ai-note']) $(id).replaceChildren();
  $('composition-reveal').removeAttribute('src');
  $('composition').style.backgroundImage = '';
  $('ai-text').hidden = true;
  $('ai-text').value = $('category-name').value = '';
  $('category-confirmed').checked = false;
  $('category-op').value = 'category_create';
  $('category-target').replaceChildren();
  $('category-reassign').replaceChildren();
  $('category-usage').textContent = '';
  renderList(false);
}

// Only the user's explicit retry can repeat an unacknowledged discard.
// Once acknowledged, retries are reads of the original target only.
async function readBack() {
  const pending = pendingRead;
  $('retry-read').hidden = true;
  $('read-state').hidden = false;
  $('read-message').textContent = $('dirty').textContent = 'Stand wird geprüft';
  $('read-state').scrollIntoView({block:'nearest'});
  message('Lokaler Bestand wird neu eingelesen.');
  try {
    if (pending.discard) {
      const result = await api('discard', {confirmed:true});
      if (result.discarded !== true) throw new Error('Bestätigung fehlt.');
      pending.discard = false;
      dirty = false;
    }
    if (pending.reload) await load(pending.id);
    else await readCatalog(pending.id);
    pendingRead = null;
    $('read-state').hidden = true;
    if (!current) clean();
    focusAfter = $('list');
    return true;
  } catch (error) {
    clearDetail();
    const reason = pending.discard ? 'Verwerfen nicht bestätigt.' : 'Lokaler Stand konnte nicht geladen werden.';
    $('read-message').textContent = reason;
    $('retry-read').textContent = pending.discard ? 'Verwerfen erneut versuchen' : 'Stand erneut lesen';
    $('retry-read').hidden = false;
    message(error.message, true);
    return false;
  }
}
$('retry-read').onclick = () => perform(readBack);

async function leave(id = current?.detail.id, reload = false) {
  const discard = !!(dirty || plan);
  if (!discard && !reload) return true;
  const changes = plan ? 'Geprüften Plan samt Eingaben und zugehörigen Importen' : 'Ungespeicherte Eingaben und Importe';
  if (discard && !confirm(changes + ' in der Rätselpflege verwerfen?')) return false;
  pendingRead = {id, discard, reload};
  controls(true);
  clearDetail();
  return readBack();
}
function choose(id) {
  if (busy || pendingRead) return;
  focusId = id;
  $('list').focus();
  renderList(false);
  return perform(() => dirty || plan ? leave(id) : select(id));
}
function options(select, categories, first) {
  select.replaceChildren();
  if (first !== undefined) select.add(new Option(first, ''));
  for (const cat of categories) select.add(new Option(cat.name, cat.id));
}
async function load(selected = current?.detail.id) {
  const settings = await api('settings'); setTheme(settings.theme);
  $('codex-work-root').value = settings.codex_work_root;
  const status = await api('status');
  $('checkout').textContent = status.checkout; $('origin').textContent = status.origin;
  $('recovery').hidden = !status.recovery_required;
  renderStock(status.stock);
  if (status.recovery_required) {
    const warning = 'Recovery erforderlich. Noch keine neue Bearbeitung möglich.';
    if (pendingRead) throw new Error(warning);
    message(warning, true);
    return;
  }
  await readCatalog(selected);
}
async function readCatalog(selected) {
  const filter = $('filter').value, scroll = $('list').scrollTop;
  listing = await api('catalog');
  options($('filter'), listing.categories, 'Alle Kategorien');
  if (listing.categories.some(row => row.id === filter)) $('filter').value = filter;
  $('migration').hidden = !listing.migration_required;
  current = null; $('form').hidden = true; $('empty').hidden = false;
  $('list').scrollTop = scroll; renderList(); message('Aktuelle Metadaten geladen. Quellenbindung beim Öffnen.');
  if (selected && listing.entries.some(row => row.id === selected)) await select(selected);
  else if (selected) message('Das gewählte Rätsel ist nicht mehr im lokalen Bestand. Bitte neu auswählen.', true);
}
const ROW_HEIGHT = 64, BUFFER = 4;
let visibleRows = [], focusId = null;
function renderList(rebuild = true) {
  if (!listing) return;
  const cats = new Map(listing.categories.map(cat => [cat.id, cat.name]));
  if (rebuild) {
    const query = $('search').value.toLocaleLowerCase('de');
    visibleRows = listing.entries.filter(row => row.name.toLocaleLowerCase('de').includes(query) && (!$('filter').value || row.category_id === $('filter').value) && (!$('visibility').value || row.visible === ($('visibility').value === 'shown')));
    const collator = new Intl.Collator('de', {sensitivity: 'base', numeric: true});
    visibleRows.sort((a,b) => {
      const category = $('sort').value === 'category' ? collator.compare(cats.get(a.category_id), cats.get(b.category_id)) : 0;
      return category || collator.compare(a.name,b.name) * ($('sort').value === 'za' ? -1 : 1) || a.id.localeCompare(b.id);
    });
    if (!visibleRows.some(row => row.id === focusId)) focusId = visibleRows.find(row => row.id === current?.detail.id)?.id || visibleRows[0]?.id;
  }
  $('count').textContent = visibleRows.length + ' / ' + listing.entries.length;
  const list = $('list'), space = $('list-space');
  space.style.height = visibleRows.length * ROW_HEIGHT + 'px';
  const start = Math.max(0, Math.floor(list.scrollTop/ROW_HEIGHT)-BUFFER);
  const end = Math.min(visibleRows.length, Math.ceil((list.scrollTop+list.clientHeight)/ROW_HEIGHT)+BUFFER);
  space.replaceChildren();
  for (let i=start;i<end;i++) {
    const row = visibleRows[i], item = document.createElement('div');
    item.className = 'entry'; item.dataset.id = row.id; item.id = 'row-'+row.id;
    item.setAttribute('role','option'); item.setAttribute('aria-selected',String(current?.detail.id === row.id));
    item.setAttribute('aria-posinset',i+1); item.setAttribute('aria-setsize',visibleRows.length);
    item.classList.toggle('active',current?.detail.id === row.id); item.classList.toggle('focused',focusId === row.id);
    item.style.top = i*ROW_HEIGHT+'px';
    const title = document.createElement('strong'); title.textContent = row.name;
    const category = document.createElement('small'); category.textContent = cats.get(row.category_id) + (row.visible ? '' : ' · ausgeblendet');
    item.classList.toggle('hidden-puzzle', !row.visible);
    item.append(title,category);
    item.onclick = () => choose(row.id);
    space.append(item);
  }
  if (document.getElementById('row-'+focusId)) list.setAttribute('aria-activedescendant','row-'+focusId);
  else list.removeAttribute('aria-activedescendant');
}
$('list').onscroll = () => renderList(false);
$('list').onkeydown = event => {
  if (busy || pendingRead) return;
  const moves = {ArrowDown:1,ArrowUp:-1,PageDown:Math.max(1,Math.floor($('list').clientHeight/ROW_HEIGHT)),PageUp:-Math.max(1,Math.floor($('list').clientHeight/ROW_HEIGHT))};
  let index = visibleRows.findIndex(row => row.id === focusId);
  if (event.key in moves || event.key === 'Home' || event.key === 'End') {
    event.preventDefault();
    index = event.key === 'Home' ? 0 : event.key === 'End' ? visibleRows.length-1 : Math.max(0,Math.min(visibleRows.length-1,index+moves[event.key]));
    focusId = visibleRows[index]?.id;
    const list = $('list');
    if (index*ROW_HEIGHT < list.scrollTop) list.scrollTop=index*ROW_HEIGHT;
    if ((index+1)*ROW_HEIGHT > list.scrollTop+list.clientHeight) list.scrollTop=(index+1)*ROW_HEIGHT-list.clientHeight;
    renderList(false);
  } else if ((event.key === 'Enter' || event.key === ' ') && focusId) {
    event.preventDefault(); choose(focusId);
  }
};
new ResizeObserver(() => renderList(false)).observe($('list'));
async function picture(asset) {
  if(pictureCache.has(asset)) return pictureCache.get(asset);
  const response = await fetch('/api/pe/v1/image/' + asset, {headers: {'X-PE-Session': token}, cache: 'no-store'});
  if (!response.ok) { const data = await response.json(); throw new Error(data.error); }
  const url = URL.createObjectURL(await response.blob()); blobs.push(url); pictureCache.set(asset,url); return url;
}
async function showPictures(kind, assets) {
  shownPictures[kind]=[...assets];
  const target = $(kind + '-pictures'); target.replaceChildren();
  if (!assets.length) { target.textContent = 'Kein Hintergrund wirksam'; compose(); return; }
  for (const asset of assets) {
    const image = document.createElement('img'); image.alt = kind === 'reveal' ? 'Aktuelles Abschlussbild' : 'Wirksamer Hintergrund';
    image.src = await picture(asset); target.append(image);
  }
  compose();
}
async function select(id) {
  const selected = ++generation;
  const result = await job('detail', {id, snapshot: listing.snapshot});
  if (selected !== generation) return;
  if (result.detail.id !== id || !result.snapshot || result.snapshot !== listing.snapshot) throw new Error('Detail passt nicht zum Katalog.');
  for (const url of blobs) URL.revokeObjectURL(url); blobs = []; pictureCache.clear();
  current = result;
  $('source-version').hidden=!result.source_migration_required;
  $('empty').hidden = true; $('form').hidden = false;
  const row = result.detail.metadata;
  $('title').textContent = row.name; $('name').value = row.name;
  options($('category'), listing.categories); $('category').value = row.category_id;
  $('visible').checked = row.visible;
  $('background').value = result.detail.runtime.background.status;
  $('background-note').textContent = $('background').value === 'legacy' ? 'Bisherige Kategoriezeichnung. Eine erste ausdrückliche Standardzuordnung ist eine eigene Entscheidung.' : '';
  $('raster').value = result.raster.text; $('profile').value = 'line';
  clearOffer(); $('ai-text').hidden = true; $('ai-note').textContent = '';
  $('reveal-file').value = ''; $('background-file').value = ''; $('reveal-info').textContent = ''; $('background-info').textContent = '';
  $('palette').replaceChildren();
  const empty = document.createElement('span'); empty.className = 'swatch'; empty.textContent = '0 · leer'; $('palette').append(empty);
  for (const color of result.raster.palette) {
    const span = document.createElement('span'); span.className = 'swatch';
    const swatch = document.createElement('i'); swatch.style.backgroundColor = '#' + color.color;
    span.append(swatch, document.createTextNode(color.id + ' · ' + (color.name || color.color || color.hex || ''))); $('palette').append(span);
  }
  await showPictures('reveal', result.pictures.reveal); await showPictures('background', result.pictures.background);
  $('composition').style.backgroundImage = 'url(' + await picture(result.pictures.paper) + ')';
  compose();
  $('zoom').value=Math.max(4,Math.min(48,Math.floor(Math.min(($('grid-view').clientWidth-8)/result.raster.width,290/result.raster.height))));
  grid(); clean(); renderList(); message('Detail und aktuelle Quellen geprüft. Änderungen erst nach Prüfen und Übernehmen.');
}
function clues(line) {
  const result = []; let prev = 0;
  for (const color of line) { if (color) { if (prev === color) result.at(-1).length++; else result.push({color, length: 1}); } prev = color; }
  return result;
}
function grid() {
  if (!current) return;
  try {
    const allowed = new Set([0, ...current.raster.palette.map(row => row.id)]);
    const lines = $('raster').value.replace(/\r\n/g, '\n').replace(/\n$/, '').split('\n');
    const matrix = lines.map((line, y) => {
      const tokens = line.trim().split(/\s+/);
      if (!line.trim() || y >= 50) throw new Error(`Zeile ${y + 1}, Spalte 1: leere Zeile oder mehr als 50 Zeilen`);
      return tokens.map((token, x) => {
        if (!/^[0-9]+$/.test(token) || !allowed.has(Number(token)) || x >= 50) throw new Error(`Zeile ${y + 1}, Spalte ${x + 1}: ungültige Palette-ID oder mehr als 50 Zellen`);
        return Number(token);
      });
    });
    matrix.forEach((row, y) => { if (row.length !== matrix[0].length) throw new Error(`Zeile ${y + 1}, Spalte ${Math.min(row.length, matrix[0].length) + 1}: abweichende Zeilenbreite`); });
    $('dimensions').textContent = '· ' + matrix[0].length + ' × ' + matrix.length;
    const rows = matrix.map(clues), cols = matrix[0].map((_, x) => clues(matrix.map(row => row[x])));
    $('clues').textContent = JSON.stringify({rows, columns: cols}, null, 2);
    drawGrid(matrix);
    $('grid-status').classList.remove('error');
    $('grid-status').textContent = 'Textstruktur gültig. Deduktion und Rating erfolgen erst beim Prüfen.';
  } catch (error) { $('grid-status').textContent = error.message; $('grid-status').classList.add('error'); $('clues').textContent = ''; $('grid').width = 0; }
}
async function upload(kind, file) {
  if (!current) throw new Error('Zuerst ein Rätsel auswählen.');
  const suffix = file.name.split('.').at(-1).toLowerCase();
  if (!['png', 'svg'].includes(suffix) || (kind === 'background' && suffix !== 'png')) throw new Error('PNG / begrenztes SVG erwartet; Hintergrund nur PNG.');
  if (!file.size || file.size > 32 * 1024 * 1024) throw new Error('Datei muss 1 Byte bis 32 MiB groß sein.');
  const result = await job('upload/' + kind + '/' + suffix, file, suffix === 'png' ? 'image/png' : 'image/svg+xml');
  imports[kind] = result.upload; importAssets[kind]=result.asset; mark();
  if (kind === 'reveal') { revealSuffix = suffix; clearOffer(); }
  await showPictures(kind, [result.asset]);
  $(kind + '-info').textContent = file.name + ' · ' + result.bytes + ' Bytes · geprüft, noch nicht übernommen';
  if (kind === 'background') $('background').value = 'selected';
  compose(); message('Originaldatei gepr\u00fcft. Vorschau vor dem Speichern kontrollieren.');
}
function request() {
  const old = current.detail.metadata;
  const metadata = {};
  if ($('name').value !== old.name) metadata.name = $('name').value;
  if ($('category').value !== old.category_id) metadata.category_id = $('category').value;
  if ($('visible').checked !== old.visible) metadata.visible = $('visible').checked;
  const bg = $('background').value;
  const backgroundChanged = bg !== current.detail.runtime.background.status || !!imports.background;
  if (backgroundChanged && bg === 'legacy') throw new Error('Für Rückkehr die ausdrückliche Standardpräferenz wählen.');
  const rasterChanged = $('raster').value !== current.raster.text;
  const imageChanged = !!imports.reveal || backgroundChanged;
  return {snapshot: current.snapshot, id: current.detail.id, metadata: Object.keys(metadata).length ? metadata : null,
    text: rasterChanged ? $('raster').value : null, profile: $('profile').value,
    reveal: imports.reveal ? {upload: imports.reveal} : null,
    background: backgroundChanged ? {status: bg, upload: bg === 'selected' ? imports.background || null : null} : null};
}
async function backgroundPreview() {
  if (!current) return;
  const status = $('background').value;
  if (status === 'standard' || status === 'legacy') {
    const result = await api('standard/' + $('category').value);
    await showPictures('background', result.assets);
  } else if (status === 'none') await showPictures('background', []);
  else if (imports.background) await showPictures('background',[importAssets.background]);
  else if (current.detail.runtime.background.status === 'selected') await showPictures('background', current.pictures.background);
  else if (!imports.background) { $('background-pictures').replaceChildren(); $('background-pictures').textContent = 'Vorbereitete Datei auswählen'; }
  compose();
  $('background-note').textContent = 'Vorschau der gewählten Einstellung; noch nicht übernommen.';
}
function preview(result) {
  plan = result; $('preview').hidden = false;
  $('plan-summary').replaceChildren();
  const p = document.createElement('p'); p.textContent = (result.id || 'Kategorien / Runtimeprojektion') + ' · ' + result.files.length + ' geänderte Dateien';
  $('plan-summary').append(p);
  const table = document.createElement('table');
  const header = document.createElement('tr');
  for (const text of ['Feld', 'Vorher', 'Nachher']) { const cell = document.createElement('th'); cell.textContent = text; header.append(cell); }
  table.append(header);
  const row = (label, before, after) => { const tr = document.createElement('tr'); for (const text of [label, before ?? '—', after ?? '—']) { const td = document.createElement('td'); td.textContent = String(text); tr.append(td); } table.append(tr); };
  const category = id => listing.categories.find(item => item.id === id)?.name || id;
  const shown = value => value === undefined ? undefined : value ? 'Sichtbar' : 'Ausgeblendet';
  const metadata = (before, after) => {
    if (before?.name !== after?.name) row('Name', before?.name, after?.name);
    if (before?.category_id !== after?.category_id) row('Kategorie', category(before?.category_id), category(after?.category_id));
    if (before?.visible !== after?.visible) row('Im Spielkatalog', shown(before?.visible), shown(after?.visible));
  };
  const background = value => ({legacy: 'Standard (ohne eigene Zuordnung)', standard: 'Standard der Kategorie', selected: 'Eigenes Bild', none: 'Kein Hintergrund'}[value]);
  if (result.kind === 'metadata') {
    for (const change of result.after) {
      if (change.kind === 'category') row('Kategorie ' + change.id, change.before?.name, change.after?.name);
      else { row('Rätsel', change.before?.name || change.id, change.after?.name || change.id); metadata(change.before, change.after); }
    }
  } else {
    metadata(result.before.metadata, result.after.metadata);
    if (JSON.stringify(result.before.reveal) !== JSON.stringify(result.after.reveal)) row('Abschlussbild', 'Bisheriges Bild', 'Geprüfter Import / aktuelle Bindung');
    if (JSON.stringify(result.before.background) !== JSON.stringify(result.after.background)) row('Hintergrund', background(result.before.runtime.background.status), background(result.after.runtime.background.status));
    if (result.kind === 'raster') {
      const dimensions = value => value.width + ' × ' + value.height + ' · Revision ' + value.revision;
      row('Raster', dimensions(result.before.definition), dimensions(result.after.definition));
      const rating = result.quality?.checked?.rating?.result;
      const text = document.createElement('p');
      text.textContent = result.logic_changed ? 'Deduktionsnachweis vollständig geprüft. Schwierigkeit: ' + (['', 'Sehr leicht', 'Leicht', 'Mittel', 'Schwer', 'Sehr schwer'][rating?.level] || 'geprüft') + '.' : 'Gleiche Rasterlogik: keine neue Revision und kein Spielstandneustart.';
      $('plan-summary').append(text);
    }
  }
  $('plan-summary').append(table);
  $('plan-files').textContent = result.files.join('\n') || 'No-op: keine Dateiänderung.';
  $('revision-warning').hidden = !result.logic_changed;
  $('preview').scrollIntoView({block: 'start'});
  message('Echter Plan erfolgreich geprüft. Übernehmen ist ein eigener Schritt (zehn Minuten gültig).');
}
const filterList = () => { $('list').scrollTop=0; renderList(); };
$('search').oninput = filterList; $('filter').onchange = filterList; $('visibility').onchange = filterList; $('sort').onchange = filterList;
$('form').addEventListener('input', event => { if(event.target.id === 'zoom') { grid(); return; } mark(); if (event.target.id === 'raster') { grid(); markOffer(); } });
$('form').addEventListener('change', event => { if(event.target.id === 'zoom') return; mark(); if (event.target.id === 'category' || event.target.id === 'background') perform(backgroundPreview); });
$('form').onsubmit = event => { event.preventDefault(); perform(async () => preview(await job('plan', request()))); };
for (const kind of ['reveal', 'background']) {
  $(kind + '-file').onchange = event => { const file = event.target.files[0]; if (file) perform(() => upload(kind, file)); };
  const drop = document.querySelector('[data-kind="' + kind + '"]');
  drop.ondragover = event => { event.preventDefault(); drop.classList.add('over'); };
  drop.ondragleave = () => drop.classList.remove('over');
  drop.ondrop = event => { event.preventDefault(); drop.classList.remove('over'); const file = event.dataTransfer.files[0]; if (file) perform(() => upload(kind, file)); };
}
$('discard').onclick = $('cancel-plan').onclick = () => perform(() => leave(current?.detail.id, true));
$('apply').onclick = () => perform(async () => {
  if (!plan) throw new Error('Plan fehlt.');
  const id = plan.id, kind = plan.kind;
  const result = await job('apply', {plan: plan.plan, id});
  const prepared = plan;
  listing = result.catalog;
  const filter=$('filter').value; options($('filter'),listing.categories,'Alle Kategorien');
  if(listing.categories.some(row=>row.id===filter)) $('filter').value=filter;
  $('migration').hidden=!listing.migration_required;
  if(current) {
    const metadata=listing.entries.find(row=>row.id===current.detail.id);
    current.detail.metadata=metadata;
    if(result.runtime) current.detail.runtime=result.runtime;
    else Object.assign(current.detail.runtime,{name:metadata.name,category_id:metadata.category_id,visible:metadata.visible});
    current.snapshot=listing.snapshot;
    $('title').textContent=metadata.name; $('name').value=metadata.name;
    options($('category'),listing.categories); $('category').value=metadata.category_id;
    $('visible').checked=metadata.visible;
    if(prepared.kind==='raster') {
      const def=prepared.after.definition;
      current.raster={...current.raster,...def,text:def.solution.map(row=>row.join(' ')).join('\n')};
      $('raster').value=current.raster.text; grid();
    }
    $('background').value=current.detail.runtime.background.status;
    current.pictures={...current.pictures,...shownPictures};
  }
  clearOffer(); clean(); renderList();
  const state = await api('status'); renderStock(state.stock);
  message(state.stock ? 'Gespeichert. Die Änderung steht in der Liste unveröffentlichter Änderungen.' : 'Writer bestätigt: ' + result.status + '. Aktuellen Bestand neu gelesen. Git / Build / Veröffentlichung bleiben extern.');
});
$('reload').onclick = () => perform(() => leave(current?.detail.id, true));
async function recover() {
  if (!confirm('Bestehendes Journal prüfen und ausschließlich den gebundenen gültigen Altstand wiederherstellen?')) return;
  await job('recover', {confirmed: true});
  if (pendingRead) {
    if (!pendingRead.discard) await readBack();
  } else { clean(); await load(); }
}
$('recover').onclick = () => perform(recover);
$('stop').onclick = async () => {
  if (!confirm((dirty || plan || translationDirty || noteDirty ? 'Ungespeicherte Änderungen gehen verloren. ' : '') + 'Editor geordnet beenden? Bereits laufende Fachoperationen werden abgeschlossen.')) return;
  try { await api('stop', {confirmed: true}); message('Editor beendet neue Arbeit und wartet auf laufende Fachoperationen.'); } catch (error) { message(error.message, true); }
};
$('categories').onclick = () => perform(async () => {
  if (!await leave(current?.detail.id, true)) return;
  focusAfter = $('category-op');
  options($('category-target'), listing.categories); options($('category-reassign'), listing.categories, 'Keine Neuzuordnung (nur leere Kategorie)');
  $('category-confirmed').checked = false; categoryUsage(); $('category-dialog').showModal();
});
function categoryUsage() {
  const id = $('category-target').value;
  $('category-usage').textContent = (listing?.entries.filter(row => row.category_id === id).length || 0) + ' Rätsel in dieser Kategorie. Eine Löschung ordnet alle gemeinsam neu zu.';
}
$('category-target').onchange = categoryUsage;
$('category-close').onclick = () => $('category-dialog').close();
$('category-check').onclick = () => perform(async () => {
  const op = $('category-op').value, operation = {op};
  if (op !== 'category_create') operation.id = $('category-target').value;
  if (op !== 'category_delete') operation.name = $('category-name').value;
  else {
    if (!$('category-confirmed').checked) throw new Error('Löschung / vollständige Neuzuordnung ausdrücklich bestätigen.');
    if ($('category-reassign').value) operation.reassign_to = $('category-reassign').value;
  }
  const result = await job('plan', {snapshot: listing.snapshot, id: null, metadata: [operation], text: null, profile: null, reveal: null, background: null});
  $('category-dialog').close(); preview(result);
});
window.addEventListener('beforeunload', event => { if (dirty || plan || translationDirty || noteDirty) { event.preventDefault(); event.returnValue = ''; } });
window.addEventListener('hashchange', () => {
  const fresh = location.hash.slice(1);
  history.replaceState(null, '', '/');
  if (!/^[0-9a-f]{64}$/.test(fresh) || fresh === token) return;
  if (busy || (dirty || plan || translationDirty || noteDirty) && !confirm('Neue Editorsitzung öffnen und ungespeicherte Änderungen verwerfen?')) return;
  token = fresh; sessionStorage.setItem('pe-session', token); translationDirty = false; clean(); location.reload();
});
perform(async () => {
  await load();
  // Without unpublished changes the own stock follows main automatically.
  if (stockState && !stockState.entries.length && !stockState.publication) {
    try { await job('stock/update', {}); await load(); message('Bestand auf dem aktuellen main-Stand.'); }
    catch (error) { message('Aktualisieren nicht möglich: ' + error.message + ' Bearbeiten bleibt möglich.', true); }
  }
});

function setTheme(theme) {
  document.documentElement.dataset.theme = theme;
  $('theme').setAttribute('aria-pressed',String(theme === 'dark'));
  $('theme').textContent = theme === 'dark' ? 'Hell' : 'Dunkel';
}
$('theme').onclick = async () => {
  try { const result = await api('settings',{theme: document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark'}); setTheme(result.theme); }
  catch(error) { message(error.message,true); }
};
function drawGrid(matrix) {
  const canvas=$('grid'), cell=Number($('zoom').value), colors=new Map(current.raster.palette.map(c=>[c.id,'#'+c.color]));
  canvas.width=matrix[0].length*cell+1; canvas.height=matrix.length*cell+1;
  const ctx=canvas.getContext('2d');
  matrix.forEach((row,y)=>row.forEach((value,x)=>{ ctx.fillStyle=colors.get(value)||'#faf6ec'; ctx.fillRect(x*cell,y*cell,cell,cell); }));
  for(let x=0;x<=matrix[0].length;x++) {ctx.strokeStyle=x%5===0?'#4d514b':'#9c9b91';ctx.beginPath();ctx.moveTo(x*cell+.5,0);ctx.lineTo(x*cell+.5,canvas.height);ctx.stroke();}
  for(let y=0;y<=matrix.length;y++) {ctx.strokeStyle=y%5===0?'#4d514b':'#9c9b91';ctx.beginPath();ctx.moveTo(0,y*cell+.5);ctx.lineTo(canvas.width,y*cell+.5);ctx.stroke();}
}
$('fit').onclick = () => {
  if(!current) return;
  const rows=$('raster').value.trim().split('\n'), width=rows[0].trim().split(/\s+/).length;
  $('zoom').value=Math.max(4,Math.min(48,Math.floor(Math.min(($('grid-view').clientWidth-8)/width,290/rows.length))));grid();
};
function compose() {
  const reveal=$('reveal-pictures').querySelector('img');
  if(reveal) { $('composition-reveal').src=reveal.src; $('composition-reveal').hidden=false; }
  else $('composition-reveal').hidden=true;
  const target=$('composition-background'); target.replaceChildren();
  const pictures=[...$('background-pictures').querySelectorAll('img')];
  target.classList.toggle('category',pictures.length===2);
  for(const original of pictures) {const img=document.createElement('img');img.src=original.src;img.alt='';target.append(img);}
}

function renderStock(stock) {
  stockState = stock;
  $('stock').hidden = !stock;
  if (!stock) return;
  $('footer').textContent = 'Speichern übernimmt die Änderung in den eigenen PE-Bestand. „Änderungen veröffentlichen“ bringt alle gespeicherten Änderungen per PR und Merge ins Spiel.';
  $('stock-base').textContent = 'Stand main ' + stock.base.slice(0, 7);
  $('stock-auth').value = stock.auth;
  const count = stock.entries.length;
  $('stock-title').textContent = count ? count + (count === 1 ? ' unveröffentlichte Änderung' : ' unveröffentlichte Änderungen') : 'PE-Bestand · alles veröffentlicht';
  $('stock-summary').textContent = count ? 'Änderungen anzeigen' : 'Keine unveröffentlichten Änderungen';
  $('stock-publish').disabled = busy || !count;
  const list = $('stock-entries'); list.replaceChildren();
  stock.entries.forEach((row, index) => {
    const item = document.createElement('li'), text = document.createElement('span'), drop = document.createElement('button');
    const open = index >= stock.applied;
    text.textContent = row.summary + (open ? ' · nicht angewendet (Konflikt)' : '');
    item.classList.toggle('conflict', open);
    drop.type = 'button'; drop.textContent = 'Verwerfen';
    drop.onclick = () => perform(async () => {
      const {selection, affected} = await api('stock/drop/preview', {name: row.name});
      const dialog = $('drop-dialog');
      $('drop-list').replaceChildren(...affected.map(entry => {
        const li = document.createElement('li');
        li.textContent = [entry.id, entry.summary, entry.imports && 'inkl. Importkopie'].filter(Boolean).join(' · ');
        return li;
      }));
      $('drop-imports').hidden = !affected.some(entry => entry.imports);
      $('drop-cancel').onclick = () => dialog.close();
      $('drop-confirm').textContent = affected.length === 1 ? 'Eintrag verwerfen' : affected.length + ' Einträge verwerfen';
      $('drop-confirm').onclick = () => perform(async () => {
        dialog.close();
        if (!await leave()) return;
        try {
          await job('stock/drop', {name: row.name, selection});
        } catch (error) {
          renderStock((await api('status')).stock);
          throw error;
        }
        await load();
        message('Auswahl verworfen. Bestand neu aufgebaut.');
      });
      dialog.showModal();
      dialog.scrollTop = 0;
      requestAnimationFrame(() => $('drop-cancel').focus({preventScroll:true}));
    });
    item.append(text, drop); list.append(item);
  });
  if (stock.publication) $('stock-last').textContent = 'Unterbrochene Veröffentlichung' + (stock.publication.pr ? ' · PR #' + stock.publication.pr : '') + '. „Änderungen veröffentlichen“ setzt sie fort.';
  else if (stock.last) {
    $('stock-last').replaceChildren(document.createTextNode('Zuletzt veröffentlicht: '));
    const link = document.createElement('a'); link.href = 'https://github.com/venomenon328/picross/pull/' + stock.last.pr; link.target = '_blank'; link.rel = 'noopener';
    link.textContent = 'PR #' + stock.last.pr; $('stock-last').append(link, document.createTextNode(' · ' + (stock.last.finished || '').replace('T', ' ').slice(0, 16) + ' UTC'));
  } else $('stock-last').textContent = '';
}
async function stockTask(route, body, done) {
  if (!await leave()) return;
  try { await job(route, body); }
  catch (error) { try { await load(); } catch {} throw error; }
  await load(); message(done);
}
$('stock-update').onclick = () => perform(() => stockTask('stock/update', {}, 'Bestand auf dem aktuellen main-Stand. Unveröffentlichte Änderungen wurden erneut angewendet.'));
$('stock-publish').onclick = () => perform(async () => {
  const count = stockState?.entries.length || 0;
  if (!count) return;
  if (!confirm(count + (count === 1 ? ' Änderung' : ' Änderungen') + ' veröffentlichen? Der PE legt einen PR an, wartet auf die CI und mergt danach in main. Das kann einige Minuten dauern.')) return;
  await stockTask('stock/publish', {auth: $('stock-auth').value}, 'Veröffentlicht und gemergt. Die Änderungen sind auf main.');
});

/* PE-PFLEGE-C: certified raster suggestions from the reveal image, without a model. */
let offers = [];
function clearOffer() {
  offers = []; $('offer-list').replaceChildren(); $('offer-reset').hidden = true;
}
function markOffer() {
  const text = $('raster').value;
  [...$('offer-list').children].forEach((card, index) => card.classList.toggle('active', offers[index]?.text === text));
  $('offer-reset').hidden = !current || text === current.raster.text;
}
function thumbnail(text) {
  const matrix = text.split('\n').map(line => line.split(' ').map(Number));
  const colors = new Map(current.raster.palette.map(c => [c.id, '#' + c.color]));
  const cell = Math.max(2, Math.floor(240 / Math.max(matrix[0].length, matrix.length)));
  const canvas = document.createElement('canvas');
  canvas.width = matrix[0].length * cell; canvas.height = matrix.length * cell;
  const ctx = canvas.getContext('2d');
  matrix.forEach((row, y) => row.forEach((value, x) => { ctx.fillStyle = colors.get(value) || '#faf6ec'; ctx.fillRect(x * cell, y * cell, cell, cell); }));
  return canvas;
}
function takeOffer(index) {
  $('raster').value = offers[index].text; mark(); grid(); markOffer();
  message('Vorschlag „' + offers[index].label + '“ eingesetzt. Mit „Prüfen“ wird er bewiesen und bewertet; erst „Übernehmen“ speichert ihn.');
}
$('offer-run').onclick = () => perform(async () => {
  if (!current) throw new Error('Zuerst ein Rätsel auswählen.');
  if (imports.reveal && revealSuffix !== 'png') throw new Error('Rastervorschläge brauchen ein PNG-Abschlussbild. Das importierte SVG kann nicht gerastert werden.');
  const result = await job('raster/offer', {id: current.detail.id, snapshot: current.snapshot, upload: imports.reveal || null});
  offers = result.candidates; $('offer-list').replaceChildren();
  offers.forEach((offer, index) => {
    const card = document.createElement('button'); card.type = 'button'; card.className = 'offer-card'; card.setAttribute('role', 'listitem');
    const caption = document.createElement('span'); caption.textContent = offer.label;
    card.append(thumbnail(offer.text), caption); card.onclick = () => takeOffer(index);
    $('offer-list').append(card);
  });
  markOffer();
  const source = result.source === 'import' ? 'dem neuen Abschlussbild' : 'dem aktuellen Abschlussbild';
  message(offers.length ? offers.length + ' geprüfte Vorschläge aus ' + source + ' (' + result.seconds + ' s). Einen anklicken, um ihn einzusetzen.'
    : 'Kein eindeutig lösbarer neuer Vorschlag aus ' + source + ' gefunden. Das Raster bleibt unverändert.');
});
$('offer-reset').onclick = () => { $('raster').value = current.raster.text; mark(); grid(); markOffer(); message('Bisheriges Raster wiederhergestellt.'); };

/* PE-PFLEGE-D: lean maintenance prompt; the result comes back through the normal imports. */
$('codex-work-root-save').onclick = async () => {
  const field = $('codex-work-root'), button = $('codex-work-root-save');
  button.disabled = true; field.disabled = true;
  try {
    const result = await api('settings', {codex_work_root: field.value});
    field.value = result.codex_work_root;
    $('ai-text').hidden = true; $('ai-note').textContent = '';
    message('Lokaler Arbeitsordner gespeichert.');
  } catch(error) { message(error.message, true); }
  finally { field.disabled = false; button.disabled = busy; }
};
$('ai-build').onclick = async () => {
  const selected = generation;
  try {
    if (!current) throw new Error('Zuerst ein Rätsel auswählen.');
    const row = current.detail.runtime, background = row.background.status === 'selected' ? row.background.asset.file : null;
    const puzzle = {name: current.detail.metadata.name, category: listing.categories.find(c => c.id === current.detail.metadata.category_id)?.name || current.detail.metadata.category_id,
      reveal: row.reveal, background, palette: current.raster.palette.map(c => ({id: c.id, color: c.color})), raster: $('raster').value};
    const result = await api('prompt', {id: current.detail.id, snapshot: current.snapshot, target: $('ai-target').value, wish: $('ai-wish').value, puzzle});
    if (selected !== generation) return;
    $('ai-text').value = result.text; $('ai-text').hidden = false;
    let copied = true;
    try { await navigator.clipboard.writeText(result.text); } catch { copied = false; }
    if (selected !== generation) return;
    if (!copied) $('ai-text').select();
    $('ai-note').textContent = (copied ? 'Prompt kopiert. ' : 'Prompt markiert; mit Strg+C kopieren. ') +
      (result.local ? 'Achtung: Dieses Rätsel hat unveröffentlichte Änderungen; die Dateilinks zeigen den Stand auf main.' : '');
    message(copied ? 'Prompt in die Zwischenablage kopiert.' : 'Prompt erstellt.');
  } catch (error) { if (selected === generation) message(error.message, true); }
};

