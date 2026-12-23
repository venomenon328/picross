/* PE v1. Drafts remain in memory; only the session capability survives refresh. */
'use strict';
const $ = id => document.getElementById(id);
let token = location.hash.slice(1) || sessionStorage.getItem('pe-session') || '';
history.replaceState(null, '', '/');
if (/^[0-9a-f]{64}$/.test(token)) sessionStorage.setItem('pe-session', token);
let translationDirty = false, noteDirty = false;
let listing, current, plan, busy = false, dirty = false, imports = {}, blobs = [], generation = 0;
let pendingRead = null, focusAfter = null, recovering = false, fitGrid = true;
const failedPreviews = new Set();
const pictureCache=new Map(); let importAssets={}, stockState = null, revealSuffix = null;
function message(text, error = false) { $('status').textContent = text; $('status').classList.toggle('error', error); }
function stockBlocked() {
  return recovering || stockState?.publication || (stockState && stockState.applied < stockState.entries.length);
}
function controls(value) {
  busy = value; document.body.classList.toggle('busy', value);
  const locked = !listing || !!pendingRead || !!stockBlocked();
  $('maintenance-main').inert = locked;
  $('stock').inert = !!pendingRead || recovering;
  $('translations').inert = $('notes').inert = value;
  for (const button of document.querySelectorAll('button:not(#translations button):not(#notes button)')) {
    if (['stop','theme'].includes(button.id)) continue;
    button.disabled = value || (button.id === 'check' && failedPreviews.size > 0) ||
      (button.id === 'offer-run' && failedPreviews.has('reveal')) || (locked && ['workspace','notes-toggle','categories','check','apply'].includes(button.id)) ||
      (listing?.migration_required && ['check','apply','categories'].includes(button.id));
  }
  for (const input of $('form').querySelectorAll('input,select,textarea')) input.disabled = value || locked;
  $('stock-auth').disabled = value || recovering;
  $('stock-publish').disabled = value || !!pendingRead || recovering || !!stockState?.publication?.integrated ||
    (!stockState?.publication && (locked || !stockState?.entries.length));
  $('stock-integrated').disabled = value || !!pendingRead || recovering;
  $('stock-update').disabled = value || !!pendingRead || recovering || !!stockState?.publication;
  for (const button of $('stock-entries').querySelectorAll('button')) button.disabled = value || !!stockState?.publication;
}

function clearError(field) {
  field.removeAttribute('aria-invalid');
  field.removeAttribute('aria-errormessage');
  $(field.id + '-error')?.remove();
}
function fieldError(field, hint, diagnostic) {
  clearError(field);
  const alert = document.createElement('div');
  alert.id = field.id + '-error';
  alert.className = 'field-error';
  alert.setAttribute('role','alert');
  alert.textContent = hint;
  if (diagnostic) {
    const details = document.createElement('details'), title = document.createElement('summary');
    title.textContent = 'Technische Diagnose';
    details.append(title, diagnostic);
    alert.append(details);
  }
  (field.closest('label') || field).after(alert);
  field.setAttribute('aria-invalid','true');
  field.setAttribute('aria-errormessage',alert.id);
  field.addEventListener('input', () => clearError(field), {once:true});
  focusAfter = field;
  field.scrollIntoView({block:'center'});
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
  if (!response.ok) throw Object.assign(new Error(data.error || 'Dienstfehler ' + response.status), {rejected: route === 'apply'});
  return data;
}
async function job(route, body, binaryType) {
  const start = await api(route, body, binaryType);
  for (;;) {
    await new Promise(resolve => setTimeout(resolve, 100));
    const state = await api('status');
    recovering = state.recovery_required;
    $('recovery').hidden = !recovering;
    const item = state.job;
    if (!item || item.id !== start.job) throw new Error('Die aktive Fachoperation hat gewechselt. Neu laden.');
    message(item.stage + ' · ' + item.elapsed_seconds + ' s');
    if (item.state === 'error') throw new Error(item.error);
    if (item.state === 'done') return item.result;
  }
}
async function perform(fn) {
  if (busy || (pendingRead && fn !== readBack && fn !== recover)) return;
  const trigger = document.activeElement;
  controls(true);
  try { await fn(); } catch (error) { message(error.message, true); }
  finally {
    controls(false);
    if (recovering) $('recover').focus();
    else if (pendingRead) $('retry-read').focus();
    else if (focusAfter) focusAfter.focus();
    else if (trigger?.isConnected && !trigger.disabled) trigger.focus({preventScroll:true});
    focusAfter = null;
  }
}
function mark() {
  $('palette-error').hidden = true;
  invalidatePrompt();
  dirty = true; plan = null; $('preview').hidden = true;
  $('dirty').textContent = 'Ungespeicherte Änderungen'; $('dirty').classList.add('changed');
}
function clean() {
  failedPreviews.clear();
  dirty = false; plan = null; imports = {}; importAssets={}; $('preview').hidden = true;
  $('dirty').textContent = 'Gespeichert'; $('dirty').classList.remove('changed');
}
function clearDetail() {
  failedPreviews.clear();
  generation++;
  current = plan = null;
  colors = []; paletteEdited = false;
  imports = {}; importAssets = {}; revealSuffix = null;
  for (const url of blobs) URL.revokeObjectURL(url);
  blobs = []; pictureCache.clear();
  $('form').hidden = $('preview').hidden = $('revision-warning').hidden = true;
  $('empty').hidden = false;
  $('form').reset();
  $('category').replaceChildren();
  $('grid').width = 0;
  clearOffer();
  for (const id of ['title','identity','dimensions','palette','clues','grid-status','background-note',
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
    if (pending.uncertain) message('Stand neu gelesen. Ausgang der Übernahme bitte anhand von Bestand und Pflegeliste prüfen.', true);
    if (!stockBlocked()) focusList();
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
  const unsaved = window.pendingEnglish?.() || [];
  if (unsaved.length && id !== current?.detail.id && !confirm('Ungespeichert · '+unsaved.join(', ')+'. Im Tab behalten und wechseln?')) return;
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
  if (status.job?.state === 'running') throw new Error('Vorgang läuft. Danach Stand erneut lesen.');
  recovering = status.recovery_required;
  $('recovery').hidden = !recovering;
  renderStock(status.stock);
  if (status.recovery_required) {
    const warning = 'Recovery erforderlich. Noch keine neue Bearbeitung möglich.';
    if (pendingRead) throw new Error(warning);
    message(warning, true);
    return;
  }
  if (stockBlocked()) {
    clearDetail();
    message(status.stock.publication ? 'Veröffentlichung offen. Vor der Bearbeitung fortsetzen.' : 'Pflegeliste blockiert. Ersten offenen Eintrag prüfen.', true);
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
function focusList() {
  const list = $('list');
  const index = visibleRows.findIndex(row => row.id === focusId);
  focusAfter = index < 0 ? $('search') : list;
  if (index < 0) return;
  if (index*ROW_HEIGHT < list.scrollTop) list.scrollTop=index*ROW_HEIGHT;
  if ((index+1)*ROW_HEIGHT > list.scrollTop+list.clientHeight) list.scrollTop=(index+1)*ROW_HEIGHT-list.clientHeight;
  renderList(false);
}
function renderList(rebuild = true) {
  if (!listing) return;
  const cats = new Map(listing.categories.map(cat => [cat.id, cat.name]));
  if (rebuild) {
    const previous = visibleRows.findIndex(row => row.id === focusId);
    const query = $('search').value.trim().toLocaleLowerCase('de');
    const exact = listing.entries.find(row => row.id.toLocaleLowerCase('de') === query);
    visibleRows = listing.entries.filter(row =>
      (exact ? row === exact : row.name.toLocaleLowerCase('de').includes(query)) &&
      (!$('filter').value || row.category_id === $('filter').value) &&
      (!$('visibility').value || row.visible === ($('visibility').value === 'shown')));
    const collator = new Intl.Collator('de', {sensitivity: 'base', numeric: true});
    visibleRows.sort((a,b) => {
      const category = $('sort').value === 'category' ? collator.compare(cats.get(a.category_id), cats.get(b.category_id)) : 0;
      return category || collator.compare(a.name,b.name) * ($('sort').value === 'za' ? -1 : 1) || a.id.localeCompare(b.id);
    });
    if (!visibleRows.some(row => row.id === focusId)) {
      const nearest = Math.min(Math.max(0, previous), visibleRows.length-1);
      focusId = visibleRows.find(row => row.id === current?.detail.id)?.id || visibleRows[nearest]?.id;
    }
    $('outside').hidden = !current || visibleRows.some(row => row.id === current.detail.id);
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
  $('identity').textContent = id;
  for (const field of $('form').querySelectorAll('[aria-invalid]')) clearError(field);
  $('form').parentElement.scrollTop = 0;
  $('source-version').hidden=!result.source_migration_required;
  $('empty').hidden = true; $('form').hidden = false;
  const row = result.detail.metadata;
  $('title').textContent = row.name; $('name').value = row.name;
  options($('category'), listing.categories); $('category').value = row.category_id;
  $('visible').checked = row.visible;
  $('background').value = result.detail.runtime.background.status;
  $('background-note').textContent = $('background').value === 'legacy' ? 'Bisherige Kategoriezeichnung. Eine erste ausdrückliche Standardzuordnung ist eine eigene Entscheidung.' : '';
  $('raster').value = result.raster.text; $('profile').value = 'line';
  clearOffer(); invalidatePrompt();
  $('reveal-file').value = ''; $('background-file').value = ''; $('reveal-info').textContent = ''; $('background-info').textContent = '';
  resetPalette();
  await showPictures('reveal', result.pictures.reveal); await showPictures('background', result.pictures.background);
  $('composition').style.backgroundImage = 'url(' + await picture(result.pictures.paper) + ')';
  compose();
  fitGrid = true;
  grid(); clean(); renderList(); message('Detail und aktuelle Quellen geprüft. Änderungen erst nach Prüfen und Übernehmen.');
}
// IDs in the textarea always refer to this ordered target palette.
let colors = [], paletteEdited = false, promptVersion = 0;
const validRGB = value => /^#[0-9a-f]{6}$/i.test(value);

function invalidatePrompt() {
  promptVersion++;
  $('ai-text').hidden = true;
  $('ai-text').value = $('ai-note').textContent = '';
}
function paletteEdit() {
  paletteEdited = true;
  mark();
  clearOffer();
  $('offer-run').hidden = true;
  grid();
}
function resetPalette() {
  colors = [...current.raster.palette].sort((a,b) => a.id - b.id).map(c => '#' + c.color.toLowerCase());
  paletteEdited = false;
  $('palette-error').hidden = true;
  $('offer-run').hidden = false;
  renderPalette();
}
function renderPalette() {
  $('palette').replaceChildren();
  $('add-color').hidden = colors.length >= 8;
  colors.forEach((rgb, index) => {
    const id = index + 1;
    const row = document.createElement('div');
    const label = document.createElement('label');
    const picker = document.createElement('input'), hex = document.createElement('input');
    picker.type = 'color';
    picker.setAttribute('aria-label', 'Farbwähler ID ' + id);
    if (validRGB(rgb)) picker.value = rgb;
    hex.id = 'hex-' + id;
    hex.value = rgb;
    hex.spellcheck = false;
    hex.placeholder = '#rrggbb';
    hex.setAttribute('aria-label', 'Hexwert ID ' + id);
    label.append('ID ' + id, picker);
    picker.oninput = () => {
      colors[index] = hex.value = picker.value;
      paletteEdit();
    };
    hex.oninput = () => {
      colors[index] = hex.value;
      if (validRGB(hex.value)) picker.value = hex.value;
      paletteEdit();
    };
    const count = document.createElement('span');
    count.id = 'count-' + id;
    row.append(label, hex, count);
    if (colors.length > 1) {
      const replacement = document.createElement('select'), remove = document.createElement('button');
      replacement.setAttribute('aria-label', 'Ersatz für ID ' + id);
      replacement.add(new Option('Ersatz wählen', ''));
      replacement.add(new Option('0 · leeren', '0'));
      colors.forEach((_, i) => {
        if (i !== index) replacement.add(new Option('ID ' + (i+1), String(i+1)));
      });
      remove.type = 'button';
      remove.textContent = 'Entfernen';
      remove.setAttribute('aria-label', 'ID ' + id + ' entfernen');
      remove.onclick = () => {
        const matrix = grid();
        if (!matrix) return $('raster').focus();
        if (!replacement.value && matrix.some(line => line.includes(id))) {
          message('ID ' + id + ' ist belegt. Ersatz wählen oder ausdrücklich leeren.', true);
          return replacement.focus();
        }
        const target = Number(replacement.value);
        const mapped = matrix.map(line => line.map(old => {
          const value = old === id ? target : old;
          return value > id ? value - 1 : value;
        }).join(' '));
        colors.splice(index, 1);
        $('raster').value = mapped.join('\n');
        renderPalette();
        paletteEdit();
        $('raster').focus();
      };
      row.append(replacement, remove);
    }
    $('palette').append(row);
  });
}
$('add-color').onclick = () => {
  if (colors.length >= 8) return;
  colors.push('#000000');
  renderPalette();
  paletteEdit();
  $('hex-' + colors.length).focus();
};
$('palette-reset').onclick = () => {
  if (!confirm('Palette und gesamten Rastertext auf den gespeicherten Stand zurücksetzen?')) return;
  $('raster').value = current.raster.text;
  resetPalette();
  clearOffer();
  mark();
  grid();
};

function clues(line) {
  const result = []; let prev = 0;
  for (const color of line) { if (color) { if (prev === color) result.at(-1).length++; else result.push({color, length: 1}); } prev = color; }
  return result;
}
function grid() {
  if (!current) return;
  try {
    const bad = colors.findIndex(value => !validRGB(value));
    if (bad >= 0) throw new Error('ID ' + (bad+1) + ' · opaken Hexwert #rrggbb eingeben.');
    if (new TextEncoder().encode($('raster').value).length > 65536) throw new Error('Rastertext über 64 KiB.');
    const lines = $('raster').value.replace(/\r\n/g, '\n').replace(/\n$/, '').split('\n');
    const matrix = lines.map((line, y) => {
      const tokens = line.trim().split(/\s+/);
      if (!line.trim() || y >= 50) throw new Error(`Zeile ${y + 1}, Spalte 1: leere Zeile oder mehr als 50 Zeilen`);
      return tokens.map((token, x) => {
        if (!/^[0-9]+$/.test(token) || Number(token) > colors.length || x >= 50) throw new Error(`Zeile ${y + 1}, Spalte ${x + 1}: ungültige ID „${token.slice(0, 12)}“ oder mehr als 50 Zellen`);
        return Number(token);
      });
    });
    matrix.forEach((row, y) => { if (row.length !== matrix[0].length) throw new Error(`Zeile ${y + 1}, Spalte ${Math.min(row.length, matrix[0].length) + 1}: abweichende Zeilenbreite`); });
    const ids = matrix.flat();
    colors.forEach((_, i) => {
      $('count-' + (i+1)).textContent = ids.filter(value => value === i+1).length + ' Zellen';
    });
    $('dimensions').textContent = '· ' + matrix[0].length + ' × ' + matrix.length;
    const rows = matrix.map(clues), cols = matrix[0].map((_, x) => clues(matrix.map(row => row[x])));
    $('clues').textContent = JSON.stringify({rows, columns: cols}, null, 2);
    drawGrid(matrix);
    $('grid-status').classList.remove('error');
    $('grid-status').textContent = paletteEdited
      ? 'Entwurf · Textstruktur gültig. Farbabstände und geänderte Logik werden beim Prüfen ausgewertet.'
      : 'Textstruktur gültig. Deduktion und Rating erfolgen erst beim Prüfen.';
    return matrix;
  } catch (error) {
    colors.forEach((_, i) => { $('count-' + (i+1)).textContent = '—'; });
    $('dimensions').textContent = '· ungültig'; $('grid-status').textContent = error.message; $('grid-status').classList.add('error'); $('clues').textContent = ''; $('grid').width = 0; }
}
async function upload(kind, file) {
  if (!current) throw new Error('Zuerst ein Rätsel auswählen.');
  const suffix = file.name.split('.').at(-1).toLowerCase();
  if (!['png', 'svg'].includes(suffix) || (kind === 'background' && suffix !== 'png')) throw new Error('PNG / begrenztes SVG erwartet; Hintergrund nur PNG.');
  if (!file.size || file.size > 32 * 1024 * 1024) throw new Error('Datei muss 1 Byte bis 32 MiB groß sein.');
  // A submitted upload invalidates a checked plan, even if validation fails.
  plan = null; $('preview').hidden = true;
  invalidatePrompt();
  const result = await job('upload/' + kind + '/' + suffix, file, suffix === 'png' ? 'image/png' : 'image/svg+xml');
  // Validation replaced the old binding on the service. Only a visible
  // replacement can become the next plan input.
  mark();
  delete imports[kind];
  delete importAssets[kind];
  if (kind === 'reveal') { revealSuffix = null; clearOffer(); }
  else { $('background').value = 'selected'; $('background-note').textContent = ''; }
  const info = $(kind + '-info'), pictures = $(kind + '-pictures');
  info.textContent = '';
  pictures.replaceChildren();
  compose();
  try {
    await showPictures(kind, [result.asset]);
    await pictures.querySelector('img').decode();
  } catch (error) {
    failedPreviews.add(kind);
    pictures.replaceChildren();
    compose();
    info.textContent = file.name + ' · Vorschau fehlt. Datei erneut auswählen oder Änderungen verwerfen.';
    message('Prüfen gesperrt. Bildvorschau fehlt.', true);
    fieldError($(kind + '-file'), 'Datei geprüft, aber das Bild konnte nicht angezeigt werden.', error.message);
    return;
  }
  failedPreviews.delete(kind);
  imports[kind] = result.upload;
  importAssets[kind] = result.asset;
  if (kind === 'reveal') revealSuffix = suffix;
  else backgroundNote();
  info.textContent = file.name + ' · ' + result.bytes + ' Bytes · geprüft, noch nicht übernommen';
  message('Originaldatei geprüft. Vorschau vor dem Speichern kontrollieren.');
}
function request(matrix) {
  if (failedPreviews.size) throw new Error('Fehlende Bildvorschau zuerst durch erneute Dateiauswahl laden.');
  const old = current.detail.metadata;
  const metadata = {};
  if ($('name').value !== old.name) metadata.name = $('name').value;
  if ($('category').value !== old.category_id) metadata.category_id = $('category').value;
  if ($('visible').checked !== old.visible) metadata.visible = $('visible').checked;
  const bg = $('background').value;
  const backgroundChanged = bg !== current.detail.runtime.background.status || (bg === 'selected' && !!imports.background);
  if (backgroundChanged && bg === 'legacy') throw new Error('Für Rückkehr die ausdrückliche Standardpräferenz wählen.');
  if (paletteEdited) {
    if (Object.keys(metadata).length || backgroundChanged || imports.reveal || imports.background)
      throw new Error('Palette und Raster separat von Namen, Kategorie, Sichtbarkeit und Bildern prüfen. Andere Änderungen zuerst zurücknehmen.');
    if (matrix.length !== current.raster.height || matrix[0].length !== current.raster.width)
      throw new Error('Für Palettenpflege die gespeicherten Maße beibehalten. Größenänderungen separat übernehmen.');
    const unused = colors.findIndex((_, i) => !matrix.some(line => line.includes(i+1)));
    if (unused >= 0) throw new Error('ID ' + (unused+1) + ' im Raster zuweisen oder entfernen.');
    return {snapshot: current.snapshot, id: current.detail.id, profile: $('profile').value,
      record_sha256: current.record_sha256, definition_sha256: current.definition_sha256,
      colors: colors.map(value => value.toLowerCase()), matrix};
  }
  const rasterChanged = $('raster').value !== current.raster.text;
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
  backgroundNote();
}
function backgroundNote() {
  $('background-note').textContent = imports.background && $('background').value !== 'selected'
    ? 'Import abgewählt. Er wird nicht übernommen.' : 'Vorschau der gewählten Einstellung.';
}
// Runtime references are relative to game/. Only actual writer targets count,
// including a replacement whose old and new runtime paths are identical.
function imageDelta(files, before, after) {
  return [before, after].some(path => path && files.includes('game/' + path));
}
function paletteComparison(result) {
  const box = $('plan-summary'), after = result.after;
  const note = document.createElement('p');
  note.textContent = after.save === 'restart'
    ? 'Deduktion und Neubewertung geprüft. Zuordnung alt → neu: ' +
      after.assignments.map(a => a.from + ' → ' + (a.to.join(', ') || 'unbenutzt')).join(' · ')
    : 'Spielstand, Hinweise und Bewertung bleiben erhalten.';
  const pair = p => p.ids.join('/') + ' · D ' + p.D;
  const panels = document.createElement('div');
  panels.className = 'palette-comparison';
  for (const [title, view] of [['Vorher', result.before], ['Nachher', after]]) {
    const data = view.definition, report = view.assessment;
    const panel = document.createElement('article'), heading = document.createElement('h3');
    const mode = data.palette.length === 1 ? 'Mono' : 'Farbig';
    heading.textContent = title + ' · ' + mode + ' · Revision ' + data.revision;
    panel.append(heading);
    const inks = new Map();
    for (const color of data.palette) {
      const line = document.createElement('div'), chip = document.createElement('i');
      line.className = 'swatch';
      const rgb = '#' + color.color;
      inks.set(color.id, rgb);
      chip.style.backgroundColor = rgb;
      const used = report.used.find(item => item.id === 'c' + color.id);
      line.append(chip, color.id + ' (' + color.symbol + ') · ' + rgb + ' · ' + (used?.cells || 0) + ' Zellen');
      panel.append(line);
    }
    panel.append('0 · leer · ' + report.empty_cells + ' Zellen');
    const paper = document.createElement('div'), canvas = document.createElement('canvas');
    paper.className = 'palette-paper';
    paper.tabIndex = 0;
    paper.style.backgroundImage = $('composition').style.backgroundImage;
    const left = Math.max(...data.rows.map(line => line.length));
    const top = Math.max(...data.columns.map(line => line.length));
    canvas.width = (left + data.width) * 18;
    canvas.height = (top + data.height) * 18;
    canvas.setAttribute('aria-label', title + ' auf Spielpapier mit Hinweisen');
    const ctx = canvas.getContext('2d');
    ctx.font = 'bold 11px sans-serif';
    ctx.textAlign = 'center';
    ctx.strokeStyle = '#34261544';
    data.solution.forEach((line, y) => line.forEach((id, x) => {
      const px = (x + left)*18, py = (y + top)*18;
      if (id) {
        ctx.fillStyle = inks.get(id);
        ctx.fillRect(px, py, 18, 18);
      }
      ctx.strokeRect(px, py, 18, 18);
    }));
    [data.rows, data.columns].forEach((lines, vertical) => lines.forEach((line, i) => {
      line.forEach((clue, j) => {
        const offset = j - line.length;
        ctx.fillStyle = inks.get(clue.color);
        ctx.fillText(clue.length, (left + (vertical ? i : offset))*18 + 9, (top + (vertical ? offset : i))*18 + 13);
      });
    }));
    paper.append(canvas);
    panel.append(paper);
    for (const [label, pairs] of [['Negativ', report.negative_pairs], ['Warnung', report.warning_pairs]]) {
      if (!pairs.length) continue;
      const alert = document.createElement('p');
      alert.className = 'banner';
      alert.textContent = label + ' · ' + pairs.map(pair).join(', ') + ' · Abstand erhöhen';
      panel.append(alert);
    }
    const pairs = document.createElement('details'), summary = document.createElement('summary');
    summary.textContent = report.pairs.length + ' gemessene Farbpaare';
    pairs.append(summary, report.pairs.map(pair).join(' · ') || 'Nur eine Farbe');
    panel.append(pairs);
    panels.append(panel);
  }
  const cells = document.createElement('details'), summary = document.createElement('summary');
  summary.textContent = after.affected_cells.length + ' betroffene Zellen (Zeile/Spalte)';
  cells.append(summary, after.affected_cells.map(cell => cell.join('/')).join(', '));
  const review = document.createElement('p');
  review.textContent = 'Sichtprüfung offen · Motiv und kleine Hinweiszahlen auf Papier prüfen. Plan ' + result.plan_hash;
  box.append(note, panels, cells, review);
}
function preview(result) {
  if (!result?.plan || !Array.isArray(result.files)) throw new Error('Bestätigung der Prüfung fehlt. Bitte erneut prüfen.');
  plan = null; $('preview').hidden = true;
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
  if (result.kind === 'palette' || result.kind === 'palette-raster') {
    paletteComparison(result);
  } else if (result.kind === 'metadata') {
    for (const change of result.after) {
      if (change.kind === 'category') row('Kategorie ' + change.id, change.before?.name, change.after?.name);
      else { row('Rätsel ' + change.id, change.before?.name, change.after?.name); metadata(change.before, change.after); }
    }
  } else {
    metadata(result.before.metadata, result.after.metadata);
    const {before, after, files} = result;
    if (imageDelta(files, before.reveal, after.reveal)) {
      row('Abschlussbild', before.reveal, 'Neues Bild · ' + after.reveal);
    }
    const a = before.background, b = after.background;
    const replaced = imageDelta(files, a.asset?.file, b.asset?.file);
    if (a.status !== b.status || replaced) {
      row('Hintergrund', background(a.status), background(b.status) + (replaced && b.asset ? ' · neues Bild' : ''));
    }
    if (result.logic_changed) {
      const dimensions = value => value.width + ' × ' + value.height + ' · Revision ' + value.revision;
      row('Raster', dimensions(result.before.definition), dimensions(result.after.definition));
      const rating = result.quality?.checked?.rating?.result;
      const text = document.createElement('p');
      text.textContent = 'Deduktionsnachweis vollständig geprüft. Schwierigkeit: ' + (['', 'Sehr leicht', 'Leicht', 'Mittel', 'Schwer', 'Sehr schwer'][rating?.level] || 'geprüft') + '.';
      $('plan-summary').append(text);
    }
  }
  if (table.children.length > 1) $('plan-summary').append(table);
  $('plan-files').textContent = result.files.join('\n') || 'No-op: keine Dateiänderung.';
  $('revision-warning').hidden = !result.logic_changed;
  plan = result; $('preview').hidden = false;
  focusAfter = $('preview');
  $('preview').scrollIntoView({block: 'start'});
  message(result.files.length ? 'Plan geprüft · zehn Minuten gültig. Erst „Lokal übernehmen“ speichert.' : 'Plan geprüft · keine Änderungen.');
}
const filterList = () => { $('list').scrollTop=0; renderList(); };
$('search').oninput = filterList; $('filter').onchange = filterList; $('visibility').onchange = filterList; $('sort').onchange = filterList;
$('form').addEventListener('input', event => {
  const field = event.target;
  if (field.type === 'file' || field.closest('#palette')) return;
  if (field.id === 'zoom') { fitGrid = false; grid(); return; }
  mark();
  if (field.id === 'raster') { grid(); markOffer(); }
});
$('form').addEventListener('change', event => {
  if (event.target.closest('#palette') || event.target.type === 'file' || event.target.id === 'zoom') return;
  mark();
  if (['category','background'].includes(event.target.id)) perform(backgroundPreview);
});
$('form').onsubmit = event => {
  event.preventDefault();
  return perform(async () => {
    if (!$('name').value.trim()) return fieldError($('name'), 'Bitte einen Namen eingeben.');
    const matrix = grid();
    if (!matrix) {
      $('raster-tools').open = true;
      const bad = colors.findIndex(value => !validRGB(value));
      focusAfter = bad < 0 ? $('raster') : $('hex-' + (bad+1));
      $('grid-status').scrollIntoView({block:'center'});
      return;
    }
    plan = null; $('preview').hidden = true;
    invalidatePrompt();
    $('palette-error').hidden = true;
    try {
      preview(await job('plan', request(matrix)));
    } catch (error) {
      if (!paletteEdited) throw error;
      $('raster-tools').open = true;
      const reason = /Stale palette source|catalog changed|Selected projection differs/i.test(error.message)
        ? 'Ausgangsstand geändert. Entwurf vor dem Neuladen sichern.' : error.message;
      $('palette-error').hidden = false;
      $('palette-error').textContent = current.detail.id + ' · Prüfung fehlgeschlagen. ' + reason;
      focusAfter = $('palette-error');
      message('Palettenentwurf erhalten. Eingaben und Ausgangsstand prüfen.', true);
    }
  });
};
for (const kind of ['reveal', 'background']) {
  const field = $(kind + '-file');
  const stage = file => perform(async () => {
    clearError(field);
    try {
      await upload(kind, file);
      focusAfter = field;
    } catch (error) {
      const hint = kind === 'reveal'
        ? 'Abschlussbild prüfen. PNG oder SVG bis 32 MiB mit mindestens zwei Pixeln je Rasterzelle und Achse wählen.'
        : 'Hintergrund prüfen. Transparentes PNG bis 32 MiB mit 2304 × 576 oder 2304 × 768 Pixeln wählen.';
      message('Import nicht bestätigt. Bitte die Datei prüfen.', true);
      fieldError(field, hint, error.message);
    }
  });
  field.onchange = () => {
    const file = field.files[0];
    field.value = '';
    if (file) return stage(file);
  };
  const drop = document.querySelector('[data-kind="' + kind + '"]');
  drop.ondragover = event => { event.preventDefault(); drop.classList.add('over'); };
  drop.ondragleave = () => drop.classList.remove('over');
  drop.ondrop = event => {
    event.preventDefault(); drop.classList.remove('over');
    const file = event.dataTransfer.files[0];
    if (file) return stage(file);
  };
}
$('discard').onclick = $('cancel-plan').onclick = () => perform(() => leave(current?.detail.id, true));
$('apply').onclick = () => perform(async () => {
  if (!plan) throw new Error('Plan fehlt.');
  const prepared = plan, id = current?.detail.id;
  plan = null; $('preview').hidden = true;
  invalidatePrompt();
  let result;
  try {
    result = await job('apply', {plan: prepared.plan, id: prepared.id});
    if (result?.status === 'conflict' && result.id === prepared.id) {
      message('Konflikt · Ausgangsdaten geändert. Entwurf erhalten. Vor dem Neuladen Eingaben sichern.', true);
      return;
    }
    const expected = prepared.files.length ? 'updated' : 'noop';
    if (result?.status !== expected || !result.catalog?.snapshot ||
        JSON.stringify(result.files) !== JSON.stringify(prepared.files)) throw new Error('Quittung fehlt oder weicht ab.');
  } catch (error) {
    if (error.rejected) throw error;
    // Do not offer a second write when the outcome is unknown.
    pendingRead = {id, reload:true, uncertain:true};
    clearDetail();
    $('read-state').hidden = $('retry-read').hidden = false;
    $('read-message').textContent = 'Übernahme nicht bestätigt. Lokalen Stand und Pflegeliste prüfen.';
    $('retry-read').textContent = 'Stand erneut lesen';
    message(error.message, true);
    return;
  }
  // Reopen the current ID even for a category change. Its effective background,
  // image handles, grid and next plan must all use the same local snapshot.
  pendingRead = {id, reload:true};
  clearDetail();
  if (!await readBack() || stockBlocked()) return;
  if (result.status === 'noop') message('Unverändert. Keine Dateien geschrieben, kein neuer Pflegeeintrag.');
  else message(stockState ? 'Lokal übernommen · ' + stockState.entries.length + ' unveröffentlichte Änderungen.'
    : 'Lokal in den Checkout übernommen. Veröffentlichung erfolgt separat.');
});
$('reload').onclick = () => perform(() => leave(current?.detail.id, true));
async function recover() {
  if (!confirm('Inhaltsjournal prüfen und nur die gebundenen alten Dateien wiederherstellen? Die Veröffentlichung wird dadurch nicht fortgesetzt.')) return;
  await job('recover', {confirmed: true});
  if (pendingRead) {
    if (!pendingRead.discard) await readBack();
  } else { clean(); await load(); }
}
$('recover').onclick = () => perform(recover);
$('stop').onclick = async () => {
  if (!confirm((dirty || plan || translationDirty || noteDirty ? 'Ungespeicherte Änderungen gehen verloren. '+(window.pendingEnglish?.() || []).join(', ')+' ' : '') + 'Editor geordnet beenden? Bereits laufende Fachoperationen werden abgeschlossen.')) return;
  try { await api('stop', {confirmed: true}); message('Editor beendet neue Arbeit und wartet auf laufende Fachoperationen.'); } catch (error) { message(error.message, true); }
};
$('categories').onclick = () => perform(async () => {
  if (!await leave(current?.detail.id, true)) return;
  focusAfter = $('category-op');
  for (const field of $('category-dialog').querySelectorAll('[aria-invalid]')) clearError(field);
  options($('category-target'), listing.categories); options($('category-reassign'), listing.categories, 'Keine Neuzuordnung (nur leere Kategorie)');
  $('category-confirmed').checked = false; categoryUsage(); $('category-dialog').showModal();
});
function categoryUsage() {
  const id = $('category-target').value;
  $('category-usage').textContent = (listing?.entries.filter(row => row.category_id === id).length || 0) + ' Rätsel in dieser Kategorie. Eine Löschung ordnet alle gemeinsam neu zu.';
}
$('category-op').onchange = $('category-target').onchange = () => {
  for (const field of $('category-dialog').querySelectorAll('[aria-invalid]')) clearError(field);
  categoryUsage();
};
$('category-dialog').onclose = () => { if (!busy) $('categories').focus(); };
$('category-dialog').oncancel = event => { if (busy) event.preventDefault(); };
$('category-close').onclick = () => $('category-dialog').close();
$('category-check').onclick = () => perform(async () => {
  const op = $('category-op').value, operation = {op};
  if (op !== 'category_create') operation.id = $('category-target').value;
  if (op !== 'category_delete') operation.name = $('category-name').value;
  else {
    if (listing.entries.some(row => row.category_id === operation.id) &&
        (!$('category-reassign').value || $('category-reassign').value === operation.id))
      return fieldError($('category-reassign'), 'Diese Kategorie ist belegt. Wähle eine andere Kategorie für alle zugehörigen Rätsel.');
    if (!$('category-confirmed').checked) return fieldError($('category-confirmed'), 'Bitte Neuzuordnung und Löschung bestätigen.');
    if ($('category-reassign').value) operation.reassign_to = $('category-reassign').value;
  }
  try {
    const result = await job('plan', {snapshot: listing.snapshot, id: null, metadata: [operation], text: null, profile: null, reveal: null, background: null});
    preview(result); $('category-dialog').close();
  } catch (error) {
    fieldError($(op === 'category_delete' ? 'category-reassign' : 'category-name'), 'Kategorie konnte nicht geprüft werden. Eingaben kontrollieren.', error.message);
  }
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
  if (stockState && !stockBlocked() && !stockState.entries.length) {
    try { const result = await job('stock/update', {}); await load(); translationReport(result.translations); message('Bestand auf dem aktuellen main-Stand.'); }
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
  const view = $('grid-view');
  if (fitGrid && view.clientWidth && view.clientHeight) {
    const size = Math.floor(Math.min((view.clientWidth-2)/matrix[0].length, (view.clientHeight-2)/matrix.length));
    $('zoom').value = Math.max(1, Math.min(64, size));
    view.scrollTop = view.scrollLeft = 0;
  }
  const canvas=$('grid'), cell=Number($('zoom').value), inks=new Map(colors.map((rgb,i)=>[i+1,rgb]));
  canvas.width=matrix[0].length*cell+1; canvas.height=matrix.length*cell+1;
  const ctx=canvas.getContext('2d');
  matrix.forEach((row,y)=>row.forEach((value,x)=>{ ctx.fillStyle=inks.get(value)||'#faf6ec'; ctx.fillRect(x*cell,y*cell,cell,cell); }));
  for(let x=0;x<=matrix[0].length;x++) {ctx.strokeStyle=x%5===0?'#4d514b':'#9c9b91';ctx.beginPath();ctx.moveTo(x*cell+.5,0);ctx.lineTo(x*cell+.5,canvas.height);ctx.stroke();}
  for(let y=0;y<=matrix.length;y++) {ctx.strokeStyle=y%5===0?'#4d514b':'#9c9b91';ctx.beginPath();ctx.moveTo(0,y*cell+.5);ctx.lineTo(canvas.width,y*cell+.5);ctx.stroke();}
}
$('fit').onclick = () => {
  fitGrid = true;
  grid();
  document.querySelector('.visuals').scrollIntoView({block:'nearest'});
};
new ResizeObserver(() => { if (fitGrid) grid(); }).observe($('grid-view'));
function compose() {
  const reveal=$('reveal-pictures').querySelector('img');
  if(reveal) { $('composition-reveal').src=reveal.src; $('composition-reveal').hidden=false; }
  else { $('composition-reveal').hidden = true; $('composition-reveal').removeAttribute('src'); }
  const target=$('composition-background'); target.replaceChildren();
  const pictures=[...$('background-pictures').querySelectorAll('img')];
  target.classList.toggle('category',pictures.length===2);
  for(const original of pictures) {const img=document.createElement('img');img.src=original.src;img.alt='';target.append(img);}
}

function publicationStatus(op) {
  const phase = {
    commit:'Commit vorbereitet. Bestätigung fehlt. Auftrag und Bestand erneut prüfen.',
    ref:'Commit bestätigt. Branch prüfen und die Zuordnung zum PR klären.',
    pr:'Branch bestätigt. Zuerst nach dem zugehörigen PR suchen.',
    ci:'Phase CI · Merge-Ausgang ungeklärt. Zuerst PR und Merge-Status lesen, bei offenem PR die Checks prüfen.',
    merged:'Merge bestätigt. Integrierte Dateien prüfen und den lokalen Abschluss fortsetzen.'
  };
  if (op.integrated) return ['PR #' + op.pr, op.branch, 'Lokaler Abschluss bestätigt, noch nicht beendet. „Lokalen Abschluss fortsetzen“ wählen.'].join(' · ');
  const pr = Number.isSafeInteger(op.pr) && op.pr > 0 ? 'PR #' + op.pr : 'Keine bestätigte PR-Nummer';
  return [pr, op.branch, phase[op.step] || 'Phase unklar. Vorgang prüfen.'].filter(Boolean).join(' · ');
}

function renderStock(stock) {
  stockState = stock;
  $('stock').hidden = !stock;
  if (!stock) return;
  $('footer').textContent = 'Speichern übernimmt die Änderung in den eigenen PE-Bestand. „Änderungen veröffentlichen“ bringt alle gespeicherten Änderungen per PR und Merge ins Spiel.';
  $('stock-base').textContent = 'Stand main ' + stock.base.slice(0, 7);
  $('stock-auth').value = stock.auth;
  const count = stock.entries.length;
  const blocked = stock.applied < count;
  $('stock-title').textContent = stock.publication ? 'Veröffentlichung offen' : blocked
    ? 'Angehalten · ' + stock.applied + ' von ' + count + ' angewendet'
    : count ? count + (count === 1 ? ' unveröffentlichte Änderung' : ' unveröffentlichte Änderungen') : 'PE-Bestand';
  $('stock-publish').textContent = stock.publication ? 'Veröffentlichung fortsetzen' : 'Änderungen veröffentlichen';
  // PE-LOKALABSCHLUSS-A: only a journal in phase CI with a confirmed PR can be checked against main.
  $('stock-integrated').hidden = !(stock.publication?.step === 'ci' && stock.publication.pr);
  $('stock-integrated').textContent = stock.publication?.integrated ? 'Lokalen Abschluss fortsetzen' : 'Übernahme auf main prüfen';
  if (blocked) $('stock-details').open = true;
  $('stock-summary').textContent = count ? 'Änderungen anzeigen' : 'Keine unveröffentlichten Änderungen';
  const list = $('stock-entries'); list.replaceChildren();
  stock.entries.forEach((row, index) => {
    const item = document.createElement('li'), text = document.createElement('span'), drop = document.createElement('button');
    const first = index === stock.applied;
    const state = first ? 'Blockiert · zuerst prüfen' : index > stock.applied ? 'Wartet · ungeprüft' : 'Angewendet';
    text.textContent = (index + 1) + '. ' + row.summary + ' · ' + state;
    item.classList.toggle('conflict', first);
    if (first) { item.tabIndex = -1; focusAfter = item; }
    drop.disabled = !!stock.publication;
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
      dialog.onclose = () => { if (!busy) drop.focus(); };
      $('drop-cancel').onclick = () => dialog.close();
      $('drop-confirm').textContent = affected.length === 1 ? 'Eintrag verwerfen' : affected.length + ' Einträge verwerfen';
      $('drop-confirm').onclick = () => perform(async () => {
        dialog.close();
        await stockTask('stock/drop', {name: row.name, selection}, 'Auswahl verworfen. Bestand neu aufgebaut.');
      });
      dialog.showModal();
      dialog.scrollTop = 0;
      focusAfter = $('drop-cancel');
    });
    item.append(text, drop); list.append(item);
  });
  if (stock.publication) {
    $('stock-last').textContent = publicationStatus(stock.publication);
    focusAfter = $('stock-publish');
  }
  else if (stock.last) {
    const other = stock.last.integrated;
    $('stock-last').replaceChildren(document.createTextNode(other ? 'Anderweitig integriert: ' : 'Zuletzt veröffentlicht: '));
    const link = document.createElement('a'); link.href = 'https://github.com/venomenon328/picross/pull/' + stock.last.pr; link.target = '_blank'; link.rel = 'noopener';
    link.textContent = 'PR #' + stock.last.pr;
    $('stock-last').append(link, document.createTextNode((other ? ' ohne Merge geschlossen · geprüft auf main ' + other.main.slice(0, 7) : '') +
      ' · ' + (stock.last.finished || '').replace('T', ' ').slice(0, 16) + ' UTC'));
  } else $('stock-last').textContent = '';
}
/* One line per locale after a confirmed refresh: reconciled, integrated, kept, conflict or error. */
function translationReport(report) {
  const area = $('stock-translations'), rows = Object.entries(report || {});
  area.hidden = !rows.length;
  area.replaceChildren();
  if (!rows.length) return;
  const title = document.createElement('strong'), list = document.createElement('ul');
  title.textContent = 'Übersetzungen abgeglichen';
  list.append(...rows.map(([locale, row]) => {
    const li = document.createElement('li');
    const parts = row.status === 'error' ? ['Fehler · privater Stand unverändert erhalten · ' + row.error] : [
      row.status === 'legacy' && 'älterer Entwurf, unter Lokalisierung abgleichen',
      row.cleared && row.cleared + ' erledigt',
      row.integrated && row.integrated + ' integriert',
      row.local && row.local + ' lokal behalten',
      row.conflict && row.conflict + ' im Konflikt',
      row.unresolved && row.unresolved + ' ungeklärt',
      row.open.length && 'wartet auf PR ' + row.open.map(n => '#' + n).join(', '),
      row.released.length && 'PR ' + row.released.map(n => '#' + n).join(', ') + ' beendet, übrige Änderungen wieder wählbar'
    ].filter(Boolean);
    li.textContent = locale + ' · ' + (parts.join(' · ') || 'nichts offen');
    li.classList.toggle('conflict', row.status === 'error' || !!row.conflict || !!row.unresolved);
    return li;
  }));
  area.append(title, list);
}
async function stockTask(route, body, done) {
  if (!await leave()) return;
  const id = current?.detail.id;
  let result, failure;
  try { result = await job(route, body); }
  catch (error) { failure = error; }
  pendingRead = {id, reload:true};
  clearDetail();
  if (!await readBack()) return;
  if (failure) throw failure;
  if (route === 'stock/update') translationReport(result.translations);
  if (route === 'stock/publish' && (result?.status !== 'merged' || !result.merge ||
      !result.pr || stockState?.publication || stockState?.last?.pr !== result.pr ||
      stockState.last.merge !== result.merge || stockState.entries.length))
    throw new Error('Veröffentlichung nicht bestätigt. Stand neu einlesen.');
  if (!stockBlocked()) message(done);
}
$('stock-integrated').onclick = () => perform(async () => {
  if (!stockState?.publication) return;
  const {preview} = await job('stock/integrated/check', {auth: $('stock-auth').value});
  await load();
  const dialog = $('integrated-dialog');
  $('integrated-source').textContent = (preview.resume ? 'Bestätigter Abschluss wird fortgesetzt. ' : '') +
    'Ursprungs-PR #' + preview.pr + ' (' + preview.branch + ', ohne Merge geschlossen) · geprüfter main-Stand ' + preview.main;
  $('integrated-list').replaceChildren(...preview.entries.map(entry => {
    const li = document.createElement('li');
    li.textContent = [entry.id, entry.summary, entry.integrated ? 'auf main nachgewiesen' : 'nicht nachgewiesen',
      entry.imports && 'inkl. Importkopie', ...entry.reasons].filter(Boolean).join(' · ');
    li.classList.toggle('conflict', !entry.integrated);
    return li;
  }));
  $('integrated-warning').hidden = preview.complete;
  $('integrated-imports').hidden = !preview.complete || !preview.imports;
  $('integrated-effect').hidden = $('integrated-confirm').hidden = !preview.complete;
  dialog.onclose = () => { if (!busy) $('stock-integrated').focus(); };
  $('integrated-cancel').onclick = () => dialog.close();
  $('integrated-confirm').onclick = () => perform(async () => {
    dialog.close();
    await stockTask('stock/integrated/complete', {auth: $('stock-auth').value, selection: preview.selection},
      'Veröffentlichung lokal abgeschlossen. Anderweitig integriert, Bestand auf main ' + preview.main.slice(0, 7) + '.');
  });
  dialog.showModal();
  dialog.scrollTop = 0;
  focusAfter = $('integrated-cancel');
});
$('stock-update').onclick = () => perform(() => stockTask('stock/update', {}, 'Bestand auf dem aktuellen main-Stand. Unveröffentlichte Änderungen wurden erneut angewendet.'));
$('stock-publish').onclick = () => perform(async () => {
  const count = stockState?.entries.length || 0, op = stockState?.publication;
  if (recovering || (!op && (!count || stockBlocked()))) return;
  const question = op
    ? publicationStatus(op) + '\n\nNur diese Veröffentlichung fortsetzen?' +
      (op.step === 'merged' ? '' : ' Ist sie noch offen, kann der PE nach erfolgreichen Prüfungen in main mergen.')
    : count + (count === 1 ? ' Änderung' : ' Änderungen') +
      ' veröffentlichen? Der PE legt einen PR an, wartet auf die CI und mergt danach in main. Das kann einige Minuten dauern.\n\n' +
      stockState.entries.map(entry => entry.summary).join('\n');
  if (!confirm(question)) return;
  await stockTask('stock/publish', {auth: $('stock-auth').value}, 'Veröffentlicht und gemergt. Die Änderungen sind auf main.');
});

/* PE-PFLEGE-C: certified raster suggestions from the reveal image, without a model. */
let offers = [];
function clearOffer() {
  offers = []; $('offer-list').replaceChildren(); $('offer-reset').hidden = true;
}
function markOffer() {
  const text = $('raster').value;
  [...$('offer-list').children].forEach((card, index) => {
    const active = offers[index]?.text === text;
    card.classList.toggle('active', active);
    card.setAttribute('aria-pressed', String(active));
  });
  $('offer-reset').hidden = paletteEdited || !current || text === current.raster.text;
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
    const card = document.createElement('button'); card.type = 'button'; card.className = 'offer-card'; card.setAttribute('aria-pressed', 'false');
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
$('ai-target').onchange = $('ai-wish').oninput = invalidatePrompt;
$('ai-build').onclick = async () => {
  invalidatePrompt();
  const selected = generation, version = promptVersion;
  try {
    if (paletteEdited && !plan) throw new Error('Palettenentwurf zuerst prüfen.');
    if (!current) throw new Error('Zuerst ein Rätsel auswählen.');
    const row = current.detail.runtime, background = row.background.status === 'selected' ? row.background.asset.file : null;
    const puzzle = {name: current.detail.metadata.name, category: listing.categories.find(c => c.id === current.detail.metadata.category_id)?.name || current.detail.metadata.category_id,
      reveal: row.reveal, background, palette: colors.map((rgb, i) => ({id: i+1, color: rgb.slice(1).toLowerCase()})), raster: $('raster').value};
    const result = await api('prompt', {id: current.detail.id, snapshot: current.snapshot, target: $('ai-target').value, wish: $('ai-wish').value, puzzle,
      ...(paletteEdited ? {plan: plan.plan} : {})});
    if (selected !== generation || version !== promptVersion) return;
    $('ai-text').value = result.text; $('ai-text').hidden = false;
    let copied = true;
    try { await navigator.clipboard.writeText(result.text); } catch { copied = false; }
    if (selected !== generation || version !== promptVersion) return;
    if (!copied) $('ai-text').select();
    $('ai-note').textContent = (copied ? 'Prompt kopiert. ' : 'Prompt markiert; mit Strg+C kopieren. ') +
      (result.local ? 'Achtung: Dieses Rätsel hat unveröffentlichte Änderungen; die Dateilinks zeigen den Stand auf main.' : '');
    message(copied ? 'Prompt in die Zwischenablage kopiert.' : 'Prompt erstellt.');
  } catch (error) { if (selected === generation && version === promptVersion) message(error.message, true); }
};

