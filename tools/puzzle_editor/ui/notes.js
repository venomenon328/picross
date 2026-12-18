'use strict';

function matchesNote(row, query, present, flags) {
  const values = [row.id, row.name, row.category].join(' ').toLocaleLowerCase('de');
  if (!values.includes(query.trim().toLocaleLowerCase('de'))) return false;
  if (row.error) return true;
  if (present && row.present !== (present === 'yes')) return false;
  return flags.every(key => key === 'draft' ? row.local : row[key] || row.language?.[key]);
}

if (typeof document !== 'undefined') (() => {
  const n = id => $('n-' + id);
  const panel = $('notes');
  const kinds = {fact:'Fakt', mixed:'Mischform', fiction:'Fiktion'};
  const labels = {edited:'Entwurf · ungeprüft', proposed:'KI-Vorschlag · ungeprüft', reviewed:'Lokal geprüft'};
  let rows = [], data, preview, imageUrl, changed = false;
  const call = (action, extra = {}) => job('notes/' + action, {id:data.context.id, view:data.view, ...extra});

  function report(text, error = false) {
    n('message').textContent = text;
    n('message').classList.toggle('error', error);
    if (error) n('message').scrollIntoView({block:'nearest'});
  }
  function run(fn) {
    return () => perform(async () => {
      report('Wird geprüft …');
      try { await fn(); }
      catch (e) { report(e.message, true); }
    });
  }
  function status(row) {
    if (row.error) return 'Fehler · ' + row.error;
    const target = row.language;
    return [row.hidden && 'Ausgeblendet', row.conflict && 'Konflikt',
      !row.present ? 'Deutsch fehlt' : row.suspended ? 'Deutsch ausgesetzt' :
        row.queued ? 'Pflegeliste · lokal' : 'Integriert',
      labels[row.local], row.check && 'Prüfbedarf',
      target?.missing && 'Übersetzung fehlt', target?.unchecked && 'Übersetzung ungeprüft',
      target?.stale && 'Übersetzung veraltet', target?.text_ready && 'Übersetzung geprüft'
    ].filter(Boolean).join(' · ');
  }
  function filter() {
    const flags = [...n('filters').querySelectorAll(':checked')].map(e => e.value);
    const matches = rows.filter(r => matchesNote(r, n('query').value, n('present').value, flags));
    n('count').textContent = matches.length + ' von ' + rows.length;
    n('list').replaceChildren(...matches.map(row => {
      const button = document.createElement('button');
      button.textContent = (row.name || '') + ' · ' + row.id;
      const small = document.createElement('small');
      small.textContent = status(row);
      button.append(small);
      button.disabled = !!row.error;
      button.setAttribute('aria-pressed', String(row.id === data?.context.id));
      button.onclick = run(async () => {
        if (!canLeave()) return report('Eingaben erhalten.');
        await open(row.id);
      });
      return button;
    }));
    const row = rows.find(r => r.id === data?.context.id);
    n('translate').disabled = !row?.language || row.language.missing_source;
  }
  for (const id of ['query', 'present', 'filters']) n(id).oninput = filter;
  async function refresh() {
    const locale = n('locale').value || null;
    rows = (await job('notes/list', {locale})).rows;
    filter();
    report(rows.some(r => r.error) ? 'Fehlerhafte Einträge prüfen.' : 'Stand neu gelesen.', rows.some(r => r.error));
  }
  async function languages() {
    const old = n('locale').value;
    const {locales} = await api('translations/list', {});
    n('locale').replaceChildren(...(locales.length ? locales.map(x => new Option(x,x)) : [new Option('Keine Sprache','')]));
    if (locales.includes(old)) n('locale').value = old;
    await refresh();
  }
  n('locale').onchange = run(async () => { rows = []; filter(); await refresh(); });
  n('refresh').onclick = run(async () => {
    if (!canLeave()) return report('Eingaben erhalten.');
    await languages();
    if (data) await open(data.context.id);
  });
  function canLeave() {
    return !noteDirty || confirm('Ungespeicherten deutschen Text, Belege und Antwort verwerfen?');
  }
  function clearDetail() {
    if (imageUrl) URL.revokeObjectURL(imageUrl);
    imageUrl = data = preview = null;
    changed = noteDirty = false;
    n('detail').hidden = true;
    n('empty').hidden = false;
    for (const id of ['raw','prompt','wish']) n(id).value = '';
    n('copy').hidden = n('prompt').hidden = true;
    n('ai').open = false;
  }
  const dialog = $('pair');
  const positions = new Map();
  function leavePair() {
    if (busy || !canLeave()) return false;
    if (!window.detachEnglish()) return false;
    const field = document.activeElement;
    if (data && field?.id && field.selectionStart != null)
      positions.set(data.context.id,[field.id,field.selectionStart,field.selectionEnd,field.scrollTop]);
    clearDetail();
    panel.hidden = true;
    dialog.after(panel);
    dialog.close();
    $('english').hidden = $('pairedName').hidden = $('pair-back').hidden = true;
    $('english').replaceChildren();
    $('texts').focus();
    return true;
  }
  dialog.oncancel = event => { event.preventDefault(); leavePair(); };
  $('pair-back').onclick = leavePair;
  $('de-name').oninput = () => {
    $('name').value = $('de-name').value;
    mark();
  };
  $('name-plan').onclick = () => { if (leavePair()) $('form').requestSubmit(); };
  dialog.addEventListener('focusout', event => {
    const target = event.target;
    if (data && target.id && target.selectionStart != null)
      positions.set(data.context.id,[target.id,target.selectionStart,target.selectionEnd,target.scrollTop]);
  });
  $('texts').onclick = run(async () => {
    if (plan && !await leave()) return;
    if (!current || !canLeave()) return;
    const id = current.detail.id;
    dialog.append(panel);
    panel.hidden = $('english').hidden = $('pairedName').hidden = $('pair-back').hidden = false;
    $('de-name').value = $('name').value;
    dialog.showModal();
    await open(id);
    await window.attachEnglish(id);
    const [target,start,end,scroll] = positions.get(id) || ['n-text',0,0,0];
    const field = $(target) || n('text');
    if (field.selectionStart != null) field.setSelectionRange(start,end);
    field.scrollTop=scroll;
    focusAfter=field;
  });
  window.closeNotes = () => {
    if (!canLeave()) return false;
    focusAfter = $('notes-toggle');
    clearDetail();
    panel.hidden = true;
    $('notes-toggle').textContent = 'Motivinformationen';
    $('notes-toggle').setAttribute('aria-expanded','false');
    $('maintenance').hidden = $('reload').hidden = false;
    renderList(false);
    return true;
  };
  $('notes-toggle').onclick = run(async () => {
    if (!panel.hidden) { if (!window.closeNotes()) report('Eingaben erhalten.'); return; }
    if (plan && !await leave()) return;
    focusAfter = $('notes-toggle');
    $('translations').hidden = true;
    $('workspace').textContent = 'Lokalisierung';
    $('workspace').setAttribute('aria-expanded','false');
    $('maintenance').hidden = $('reload').hidden = true;
    panel.hidden = false;
    $('notes-toggle').textContent = 'Zur Rätselpflege';
    $('notes-toggle').setAttribute('aria-expanded','true');
    rows = []; filter();
    await languages();
    // ID comes from the reopened checkout, never from a title or a filtered row.
    const id = current?.detail.id;
    if (id) {
      await open(id);
      if (dirty) report('Lokaler Stand geladen. Ungespeicherte Eingaben bleiben in der Rätselpflege.');
    }
  });
  n('translate').onclick = run(async () => {
    if (noteDirty) throw new Error('Zuerst Eingaben sichern oder zurücksetzen.');
    await window.openInfoTranslation(n('locale').value, 'puzzle.' + data.context.id + '.info');
  });

  function original(pair) {
    if (!pair) return null;
    const {kind, sources, exception} = pair.internal;
    return {draft:{text:pair.player.row.text, kind, sources, exception},
      context:pair.internal.context, revision:pair.player.revision};
  }
  function card(target, title, event) {
    const item = document.createElement('article');
    const heading = document.createElement('h3');
    heading.textContent = title;
    item.append(heading);
    const d = event?.draft;
    if (!d) item.append('Kein Text');
    else {
      const c = event.context;
      item.append(c.name + ' · ' + c.id + ' · ' + c.category + ' (' + c.category_id + ') · Bild ' +
        c.revision + ' · ' + c.image.file + ' · ' + c.image.bytes + ' Bytes · ' + c.image.sha256 +
        '\n\n' + kinds[d.kind] + '\n' + d.text + '\n\nAbweichung: ' + (d.exception ?? '—'));
      for (const s of d.sources) item.append('\n\n' + s.title + '\n' + s.locator + '\n' + s.claim);
      if (event.revision) item.append('\n\nPrüfung: ' + event.revision);
    }
    target.append(item);
  }
  function source(values = {}) {
    const group = document.createElement('fieldset');
    for (const [key,label] of Object.entries({title:'Titel', locator:'Fundstelle', claim:'Belegte Aussage'})) {
      const wrap = document.createElement('label');
      const field = document.createElement('textarea');
      field.name = key; field.rows = 2; field.value = values[key] || '';
      wrap.append(label, field);
      group.append(wrap);
    }
    const remove = document.createElement('button');
    remove.textContent = 'Beleg entfernen';
    remove.onclick = () => { group.remove(); markChanged(); };
    group.append(remove);
    n('sources').append(group);
  }
  function draft() {
    const sources = [...n('sources').children].map(group =>
      Object.fromEntries([...group.querySelectorAll('textarea')].map(f => [f.name, f.value])));
    return {text:n('text').value, kind:n('kind').value, exception:n('exception').value || null, sources};
  }
  function update() {
    noteDirty = changed || !!n('raw').value || !!n('wish').value;
    const text = n('text').value.trim();
    const words = text ? text.split(/\s+/u).length : 0;
    const paragraphs = text ? text.split(/\n[ \t]*\n+/).length : 0;
    n('counts').textContent = words + ' Wörter · ' + paragraphs + ' Absätze' +
      (words < 50 || words > 90 || paragraphs > 2 ? ' · Begründung erforderlich' : '');
    n('state').textContent = changed ? 'Ungespeichert' : '';
    for (const id of ['review','preview','request','reply']) n(id).disabled = changed;
    n('plan').hidden = !preview;
  }
  function markChanged() { changed = true; preview = null; update(); }
  n('form').oninput = markChanged;
  n('add').onclick = () => { source(); markChanged(); };
  n('raw').oninput = n('wish').oninput = update;
  function show(value) {
    data = value;
    const {context:c, current:event, saved, status:state} = data;
    const proposal = event?.status === 'proposed';
    const old = original(saved);
    const d = event?.draft || old?.draft;
    n('empty').hidden = true; n('detail').hidden = false;
    n('name').textContent = c.name;
    n('context').textContent = c.id + ' · ' + c.category + ' (' + c.category_id + ') · Bild ' + c.revision;
    n('ref').textContent = c.image.file + ' · ' + c.image.bytes + ' Bytes · SHA-256 ' + c.image.sha256;
    n('originals').open = proposal || state === 'conflict' || !dialog.open;
    n('compare').replaceChildren();
    card(n('compare'), 'Im Bestand', old);
    if (proposal) {
      card(n('compare'), 'Vor dem Vorschlag', data.prior || old);
      card(n('compare'), 'Vorschlag · ungeprüft', event);
    } else if (event?.draft && (state === 'conflict' || event.revision !== old?.revision || !event.revision)) {
      card(n('compare'), labels[event.status], event);
    }
    n('title').textContent = state === 'conflict' ? 'Kontext geändert · am aktuellen Bild neu prüfen' :
      proposal ? 'Vorschlag bearbeiten' : event?.revision && event.revision === old?.revision ?
      'Fassung im Bestand' : labels[event?.status] || 'Deutsche Fassung';
    n('text').value = d?.text || ''; n('kind').value = d?.kind || 'fact';
    n('exception').value = d?.exception || '';
    n('sources').replaceChildren();
    for (const s of d?.sources || []) source(s);
    n('save').textContent = proposal ? 'Als ungeprüften Entwurf übernehmen' : 'Entwurf lokal speichern';
    n('discard').hidden = !proposal && event?.status !== 'edited' && !data.can_withdraw;
    n('discard').textContent = proposal ? 'Vorschlag verwerfen' : data.can_withdraw ? 'Lokale Prüfung zurücknehmen' : 'Letzte Bearbeitung zurücknehmen';
    n('review').hidden = state !== 'edited';
    n('preview').hidden = state !== 'reviewed';
    n('ai').hidden = proposal;
    preview = null; changed = false; update(); filter();
  }
  async function open(id) {
    const value = await job('notes/open', {id});
    if (value.context.id !== id) throw new Error('Das geladene Motiv passt nicht zur Auswahl.');
    const response = await fetch('/api/pe/v1/image/' + value.asset, {headers:{'X-PE-Session':token},cache:'no-store'});
    if (!response.ok) throw new Error('Bild konnte nicht geladen werden. Motiv neu öffnen.');
    const url = URL.createObjectURL(await response.blob());
    clearDetail(); imageUrl = url;
    n('image').src = n('download').href = url;
    n('download').download = value.context.image.file.split('/').pop();
    await n('image').decode();
    show(value); report('Motiv geladen.');
  }
  async function change(action, extra) {
    const result = await call(action, extra);
    show(result);
    if (!dialog.open) await refresh();
    report('Lokal gespeichert. Die Übernahme in den Bestand erfolgt separat.');
  }
  n('save').onclick = run(() => change(data.current?.status === 'proposed' ? 'accept' : 'edit', {draft:draft()}));
  n('reset').onclick = run(async () => { if (canLeave()) await open(data.context.id); });
  n('discard').onclick = run(async () => {
    if (confirm(data.can_withdraw ? 'Prüfung zurücknehmen und Entwurf erneut bearbeiten?' :
        'Aktuellen Entwurf oder Vorschlag samt Eingaben verwerfen und vorherige Fassung wiederherstellen?'))
      await change('discard');
  });
  n('request').onclick = run(async () => {
    if (n('raw').value) throw new Error('Vorliegende Antwort zuerst bearbeiten oder leeren.');
    preview = null; update();
    n('prompt').value = (await call('request', {wish:n('wish').value})).prompt;
    n('prompt').hidden = n('copy').hidden = false;
    report('Auftrag und aktuelles Bild manuell übergeben.');
  });
  n('copy').onclick = run(async () => {
    n('prompt').select(); await navigator.clipboard.writeText(n('prompt').value); report('Auftrag kopiert.');
  });
  n('reply').onclick = run(async () => {
    await change('reply', {raw:n('raw').value});
    n('raw').value = n('wish').value = n('prompt').value = '';
    n('prompt').hidden = n('copy').hidden = true;
    update(); n('compare').scrollIntoView();
  });
  n('review').onclick = run(async () => {
    if (confirm('Genau diese Fassung am aktuellen Bild, alle Aussagen, Belege und Abweichungen geprüft?'))
      await change('review', {revision:data.revision});
    else report('Weiterhin ungeprüft.');
  });
  n('preview').onclick = run(async () => {
    const p = await call('preview');
    if (p.identical) return report('Bereits identisch übernommen. Keine Änderung.');
    preview = p;
    n('delta').replaceChildren();
    card(n('delta'), 'Vorher', original(p.before));
    card(n('delta'), 'Nachher', original(p.after));
    n('replace').checked = false;
    n('replace').parentElement.hidden = !p.before;
    update(); report('Beide Fassungen vergleichen.'); n('plan').scrollIntoView();
  });
  n('apply').onclick = run(async () => {
    const {plan, previous, revision} = preview;
    if (previous && !n('replace').checked) {
      report('Ersetzen ausdrücklich bestätigen.', true);
      focusAfter = n('replace');
      return;
    }
    if (noteDirty) throw new Error('Offene Eingaben zuerst sichern oder zurücksetzen.');
    if (dialog.open && !window.mayCloseEnglish()) return report('Übernahme abgebrochen. Eingaben erhalten.');
    await call('apply', {plan, previous, revision});
    const id = data.context.id;
    clearDetail();
    renderStock((await api('status')).stock);
    if (!dialog.open) await refresh();
    await open(id);
    if (dialog.open) await window.attachEnglish(id);
    report('Übernommen und neu gelesen. Übersetzungen bei Bedarf neu öffnen.');
  });
})();
