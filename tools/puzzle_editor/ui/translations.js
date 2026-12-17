/* All durable data and decisions belong to the authenticated PE service. */
'use strict';
(() => {
  const panel = $('translations');
  const field = name => $('tr-' + name);
  const call = (action, body) => api('translations/' + action, body);
  const origin = {manual: 'Handarbeit', ai: 'KI'};
  const imageBinding = {missing: 'Bindung fehlt', stale: 'Bindung veraltet', current: 'Bindung aktuell'};
  const files = {missing: 'Datei fehlt', invalid: 'Datei ungültig', verified: 'Datei geprüft',
    manifest_missing: 'Verzeichnis fehlt', manifest_invalid: 'Verzeichnis ungültig',
    unregistered: 'Keine Bildquelle'};
  function artwork(status) {
    if (!status.image) return '—';
    const describeFile = item => files[item.file] +
      (item.wording && !item.matches ? ' („' + item.wording + '“)' : '');
    return ['DE ' + describeFile(status.german), imageBinding[status.image], describeFile(status.artwork),
      status.ready ? 'Vollständig' : 'Offen'].join(' · ');
  }
  const flags = ['missing', 'stale', 'unchecked'];
  let draft, selection, preview, groups = [], decisions = [], corrections = [];

  function node(tag, text, cls) {
    const item = document.createElement(tag);
    if (text !== undefined) item.textContent = text;
    if (cls) item.className = cls;
    return item;
  }

  function report(text, error = false) {
    field('message').textContent = text;
    field('message').classList.toggle('error', error);
    if (error) field('message').scrollIntoView({block: 'nearest'});
  }

  function run(action, invalidField) {
    return () => perform(async () => {
      report('');
      try { await action(); }
      catch (error) {
        const hint = [
          [/placeholder/, 'Jeden Platzhalter genau einmal verwenden.'],
          [/^locale: unexpected/, 'Antwort gehört zu einer anderen Sprache.'],
          [/^locale:/, 'Zielsprache prüfen, z. B. en oder fr-CA. Deutsch ist die Quelle.'],
          [/^job:/, 'Antwort gehört zu einem anderen Auftrag.'],
          [/wrong version/, 'Quellversion stimmt nicht.'],
          [/expected object|literal text/, 'Text und Mehrzahlformen mit der Vorlage vergleichen.'],
          [/duplicate|missing|unexpected fields/, 'Schlüssel, Felder und Mehrzahlformen auf Vollständigkeit und Duplikate prüfen.'],
          [/nonblank/, 'Alle Texte und Formen vollständig ausfüllen.'],
          [/^\$/, 'Nur das vollständige Antwortobjekt ohne Markdown einfügen.']
        ].find(([pattern]) => pattern.test(error.message));
        if (invalidField) {
          report('Antwort konnte nicht geprüft werden.', true);
          fieldError(invalidField, hint?.[1] || 'Vollständige JSON-Antwort mit der Auftragsvorlage vergleichen.', error.message);
        } else report((hint ? hint[1] + ' ' : '') + error.message, true);
      }
    });
  }

  function button(label, action, invalidField) {
    const item = node('button', label);
    item.onclick = run(action, invalidField);
    return item;
  }

  function checkbox(label, cls = 'check') {
    const box = node('input');
    box.type = 'checkbox';
    const wrap = node('label', undefined, cls);
    wrap.append(box, label);
    return {box, wrap};
  }

  function variants(text) {
    return typeof text === 'string' ? {'': text} : text || {};
  }

  function display(text) {
    return Object.entries(variants(text)).map(([k, v]) => k ? k + ' · ' + v : v).join('\n') || '—';
  }

  function status(row) {
    if (row.status.missing_source) return row.target ? 'Deutsch fehlt · Veraltet' : 'Deutsch fehlt';
    if (row.status.missing) return 'Fehlend';
    return [row.status.stale && 'Veraltet', row.status.unchecked ? 'Ungeprüft' : 'Geprüft',
      origin[row.target?.origin]].filter(Boolean).join(' · ');
  }

  function describe(de) {
    return [de.context, de.location, de.hint,
      'Variablen · ' + (de.variables.map(v => '{' + v + '}').join(', ') || 'keine'),
      'Formen · ' + (de.plural ? de.plural + ' → ' + draft.forms.join(', ') : 'Einzeltext')].join('\n');
  }

  function filters() {
    const result = {area: field('area').value || null, size: Number(field('size').value),
      include_reviewed: field('reviewed').checked};
    for (const name of flags) if (field(name).checked) result[name] = true;
    return result;
  }

  function render() {
    const f = filters();
    const rows = field('rows'), eligible = [];
    rows.replaceChildren();
    for (const key of Object.keys(draft.rows).sort()) {
      const row = draft.rows[key];
      const matches = ['puzzle.name', 'puzzle.info'].includes(f.area)
        ? row.de.kind === f.area.slice(7) : !f.area || key.startsWith(f.area + '.');
      if (!matches || flags.some(k => f[k] && !row.status[k])) continue;
      if (!row.status.missing_source && (!row.status.text_ready || f.include_reviewed)) eligible.push(key);
      const tr = node('tr');
      const de = node('td'), details = node('details');
      details.append(node('summary', key), node('p', describe(row.de)));
      if (row.de.kind === 'info' || row.de.kind === 'name')
        de.append(node('div', row.de.kind === 'info' ? 'Motivinformation' : 'Motivname', 'muted'));
      de.append(node('strong', display(row.de.text), 'tr-text'), details);
      const edit = node('td');
      const start = button('Bearbeiten', () => direct(key, row));
      start.setAttribute('aria-label', 'Bearbeiten · ' + key);
      start.disabled = row.status.missing_source;
      edit.append(start);
      tr.append(de, node('td', display(row.target?.text), 'tr-text'), node('td', status(row)),
        node('td', artwork(row.status)), edit);
      rows.append(tr);
    }
    field('count').textContent = rows.childElementCount + ' von ' + Object.keys(draft.rows).length + ' Texten';
    groups = [];
    field('group').replaceChildren();
    for (let i = 0; i < eligible.length; i += f.size) {
      const keys = eligible.slice(i, i + f.size);
      field('group').add(new Option((groups.length + 1) + ' · ' + keys.length + ' Texte', groups.length));
      groups.push(keys);
    }
    showGroup();
  }

  function showGroup() {
    const keys = groups[field('group').selectedIndex];
    field('keys').textContent = keys ? keys.join(' · ') : 'Keine passenden Texte für einen Auftrag.';
    field('build').disabled = !keys;
  }

  function resetWork() {
    selection = preview = null;
    decisions = [];
    corrections = [];
    field('work').hidden = true;
    field('input').replaceChildren();
    field('preview').replaceChildren();
    field('save').hidden = true;
    updateDirty();
  }

  function updateDirty() {
    translationDirty = !field('work').hidden || !!field('glossary').value || !!field('locale').value;
  }

  function mayReplace() {
    return field('work').hidden || confirm('Laufende Bearbeitung einschließlich Eingaben und Vorschau verwerfen?');
  }

  function showDraft(data) {
    draft = data;
    resetWork();
    field('content').hidden = false;
    field('language').textContent = data.locale + ' · ' + data.forms.join(', ');
    field('local').value = data.locale;
    field('retired').hidden = !data.retired.length;
    const retired = field('retired').querySelector('div');
    retired.replaceChildren();
    for (const row of data.retired) retired.append(node('p', row.key + ' · ' + origin[row.origin] +
      '\n' + display(row.text), 'tr-text'));
    render();
  }

  async function languages() {
    const {locales} = await call('list', {});
    field('local').replaceChildren(...locales.map(code => new Option(code, code)));
    field('open').disabled = !locales.length;
    if (!locales.length) field('new').open = true;
    if (draft) field('local').value = draft.locale;
  }

  window.openInfoTranslation = async (locale, key) => {
    if (!mayReplace()) return;
    await languages();
    const data = await call('open', {locale});
    const row = data.rows[key];
    if (!row || row.status.missing_source) throw new Error('Deutsche Quelle fehlt oder ist ausgesetzt.');
    field('area').value = 'puzzle.info';
    for (const name of flags) field(name).checked = false;
    showDraft(data);
    window.closeNotes();
    panel.hidden = false;
    $('maintenance').hidden = $('reload').hidden = true;
    $('workspace').textContent = 'Zur Rätselpflege';
    $('workspace').setAttribute('aria-expanded', 'true');
    direct(key, row);
  };

  $('workspace').onclick = run(async () => {
    if (!$('notes').hidden && !window.closeNotes()) return;
    if (panel.hidden && plan && !await leave()) return;
    focusAfter = $('workspace');
    panel.hidden = !panel.hidden;
    $('maintenance').hidden = $('reload').hidden = !panel.hidden;
    $('workspace').textContent = panel.hidden ? 'Übersetzungen' : 'Zur Rätselpflege';
    $('workspace').setAttribute('aria-expanded', String(!panel.hidden));
    if (panel.hidden) renderList(false);
    else {
      await languages();
      if (draft && field('work').hidden && field('local').value)
        showDraft(await call('open', {locale:draft.locale}));
      if (!field('work').hidden) report('Bearbeitung erhalten. Beim Speichern wird der Stand erneut geprüft.');
    }
  });

  field('open').onclick = run(async () => {
    if (!mayReplace()) return;
    showDraft(await call('open', {locale: field('local').value}));
    report('Quelle und Entwurf neu gelesen.');
  });
  field('create').onclick = run(async () => {
    if (!mayReplace()) return;
    const forms = [...field('forms').querySelectorAll('input:checked')].map(box => box.value);
    const data = await call('create', {locale: field('locale').value, forms});
    field('locale').value = '';
    if (![...field('local').options].some(option => option.value === data.locale))
      field('local').add(new Option(data.locale, data.locale));
    field('open').disabled = false;
    field('new').open = false;
    showDraft(data);
    report('Lokaler Entwurf angelegt.');
  });
  field('locale').oninput = field('glossary').oninput = updateDirty;
  field('filters').onchange = field('reviewed').onchange = field('size').onchange = render;
  field('group').onchange = showGroup;
  field('cancel').onclick = () => { if (mayReplace()) { resetWork(); report('Bearbeitung verworfen.'); } };

  function start(title) {
    resetWork();
    field('work').hidden = false;
    field('heading').textContent = title;
    updateDirty();
    field('work').scrollIntoView({block: 'start'});
    return field('input');
  }

  function invalidate() {
    preview = null;
    decisions = [];
    corrections = [];
    field('preview').replaceChildren();
    field('save').hidden = true;
    report('Eingabe geändert. Bitte neue Vorschau erstellen.');
  }

  function inputs(container, label, de, text, changed) {
    const fields = {};
    for (const form of de.plural ? draft.forms : ['']) {
      const wrap = node('label', label + (form ? ' · ' + form : ''));
      const input = node('textarea');
      input.value = variants(text)[form] ?? '';
      input.rows = de.kind === 'info' ? 8 : 2;
      input.oninput = changed;
      fields[form] = input;
      wrap.append(input);
      container.append(wrap);
    }
    return () => de.plural ? Object.fromEntries(Object.entries(fields).map(([k, v]) => [k, v.value])) : fields[''].value;
  }

  function binding() {
    return {locale: draft.locale, revision: draft.revision};
  }

  function direct(key, row) {
    if (!mayReplace()) return;
    const area = start(key + ' · ' + status(row));
    area.append(node('p', display(row.de.text), 'tr-text'), node('p', describe(row.de), 'tr-text muted'));
    const read = inputs(area, 'Zieltext', row.de, row.target?.text, invalidate);
    area.append(button('Vorschau erstellen', async () => {
      showPreview(await call('direct', {...binding(), key, text: read()}));
    }));
  }

  field('build').onclick = run(async () => {
    if (!mayReplace()) return;
    const index = field('group').selectedIndex;
    const data = await call('group', {...binding(), filters: filters(), index, glossary: field('glossary').value || null});
    const area = start('KI-Auftrag · ' + draft.locale + ' · Gruppe ' + (index + 1));
    selection = data.job;
    const prompt = node('textarea');
    prompt.readOnly = true;
    prompt.rows = 5;
    prompt.value = data.prompt;
    prompt.setAttribute('aria-label', 'Auftrag');
    const reply = node('textarea');
    reply.id = 'tr-reply';
    reply.rows = 6;
    reply.spellcheck = false;
    reply.oninput = invalidate;
    const label = node('label', 'Antwort einfügen');
    label.append(reply);
    area.append(prompt, button('Auftrag kopieren', async () => {
      try { await navigator.clipboard.writeText(data.prompt); report('Auftrag kopiert.'); }
      catch { report('Kopieren gesperrt. Auftrag im oberen Feld markieren und mit Strg+C kopieren.', true); }
    }), label, button('Antwort prüfen', async () => {
      clearError(reply);
      showPreview(await call('reply', {job: selection, raw: reply.value}));
    }, reply));
  });

  function comparison(row) {
    const table = node('table'), header = node('tr');
    for (const name of ['Form', 'Bisher', 'Vorschlag', 'Ergebnis']) header.append(node('th', name));
    table.append(header);
    const values = [row.target?.text, row.suggestion, row.after.text].map(variants);
    for (const form of new Set(values.flatMap(item => Object.keys(item)))) {
      const tr = node('tr');
      const changed = row.changed_forms.includes(form);
      tr.append(node('td', (form || 'Text') + (changed ? ' · geändert' : ' · gleich')));
      values.forEach((value, i) => tr.append(node('td', value[form] ?? '—', changed && i === 2 ? 'changed tr-text' : 'tr-text')));
      table.append(tr);
    }
    return table;
  }

  function showPreview(data) {
    selection = data.job;
    preview = data.preview;
    decisions = [];
    corrections = [];
    const area = field('preview');
    area.replaceChildren(node('h3', 'Vorschau · ' + draft.locale));
    const revise = button('Korrekturen erneut prüfen', async () => {
      const edits = Object.fromEntries(corrections.map(read => read()));
      showPreview(await call('revise', {job: selection, preview, edits}));
    });
    revise.hidden = true;
    function edited() {
      field('save').hidden = true;
      revise.hidden = false;
      report('Korrekturen vor dem Speichern erneut prüfen. Entscheidungen danach neu treffen.');
    }
    for (const [key, row] of Object.entries(data.changes)) {
      const card = node('article');
      card.append(node('strong', key + ' · ' + display(row.de.text), 'tr-text'), node('p', describe(row.de), 'muted tr-text'),
        comparison(row), node('p', status(row) + ' → ' + origin[row.after.origin] +
          ' · ' + (row.resulting_status.unchecked ? 'Ungeprüft' : 'Geprüft') +
          (row.resulting_status.image ? ' · ' + artwork(row.resulting_status) : '')));
      const correction = node('details');
      correction.append(node('summary', 'Korrigieren'));
      const read = inputs(correction, 'Korrektur', row.de, row.after.text, edited);
      corrections.push(() => [key, read()]);
      const line = node('div', undefined, 'tr-line');
      const action = node('select');
      action.setAttribute('aria-label', 'Entscheidung · ' + key);
      action.append(new Option('Entscheiden …', ''), new Option('Annehmen', 'yes'), new Option('Verwerfen', 'no'));
      const review = checkbox('Als geprüft markieren');
      const protect = checkbox(row.changed_forms.length ?
        'Geprüfte Handarbeit ersetzen' : 'Unveränderten Text an die neue Quelle binden', 'check tr-protect');
      action.onchange = () => {
        review.wrap.hidden = action.value !== 'yes';
        protect.wrap.hidden = !row.protected || action.value !== 'yes';
        review.box.checked = protect.box.checked = false;
      };
      action.onchange();
      line.append(action, review.wrap, protect.wrap);
      card.append(correction, line);
      area.append(card);
      decisions.push(() => {
        if (!action.value) throw new Error(key + ' · Bitte annehmen oder verwerfen.');
        return [key, action.value === 'no' ? null : {confirm: protect.box.checked, review: review.box.checked}];
      });
    }
    area.append(revise);
    field('save').hidden = false;
    area.scrollIntoView({block: 'start'});
    report('Vorschau vollständig. Änderungen ansehen und je Zeile entscheiden.');
  }

  field('save').onclick = run(async () => {
    const choices = Object.fromEntries(decisions.map(read => read()));
    const result = await call('apply', {job: selection, preview, choices});
    showDraft(result);
    report('Entscheidungen gespeichert · ' + Object.values(choices).filter(Boolean).length + ' angenommen.');
    field('message').scrollIntoView({block: 'nearest'});
  });
})();
