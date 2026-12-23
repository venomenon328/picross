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
  const marks = new Set(), views = new Map(), choices = new Map(), edits = new Map();
  const limit = 256 * 1024;
  const bytes = value => new TextEncoder().encode(JSON.stringify(value));
  let draft, session, manual, archive, matches = [], page = 0, reviewPage = 0, uncertain = false;

  let pendingPlan;
  const activeId = () => pendingPlan || session?.batch || manual?.job;

  async function send(action, body) {
    const raw = bytes(body);
    if (raw.length <= limit) return call(action, body);
    const digest = new Uint8Array(await crypto.subtle.digest('SHA-256', raw));
    const sha256 = [...digest].map(n => n.toString(16).padStart(2, '0')).join('');
    const {upload} = await call('begin', {action, batch:body.batch || null, bytes:raw.length, sha256});
    try {
      // Chunk the original JSON string without splitting UTF-16 surrogate pairs.
      const source = JSON.stringify(body);
      for (let i = 0, index = 0; i < source.length; index++) {
        let end = Math.min(i + 60000, source.length);
        if (/[\uD800-\uDBFF]/.test(source[end-1])) end--;
        const piece = {upload, index, text:source.slice(i,end)};
        if (bytes(piece).length > limit) throw new Error('Teil zu groß.');
        await call('chunk', piece);
        i = end;
      }
    } catch (error) {
      await call('forget', {upload}).catch(() => {});
      throw error;
    }
    return call('complete', {upload});
  }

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

  function requireReadback(detail = '') {
    report('Stand unklar. Bitte ' + draft.locale + ' zum Vergleich neu öffnen.' + detail, true);
    focusAfter = field('open');
  }

  function run(action, invalidField) {
    return () => perform(async () => {
      if (uncertain && action !== reopen && action !== workspace) return requireReadback();
      report('');
      try { await action(); }
      catch (error) {
        if (uncertain) return requireReadback(' ' + error.message);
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
          report('Eingabe konnte nicht geprüft werden.', true);
          fieldError(invalidField, hint?.[1] || error.message, error.message);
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

  const syncNames = {local:'Eigene Änderung', conflict:'Konflikt mit main', unresolved:'Herkunft unbekannt'};
  const change = (data, key) => data?.reconcile?.[key];
  const syncLabel = (data, key) => syncNames[change(data,key)?.status] || '';
  const openSync = entry => entry && (entry.status === 'conflict' || entry.status === 'unresolved');

  function describe(de) {
    return [de.context, de.location, de.hint,
      'Variablen · ' + (de.variables.map(v => '{' + v + '}').join(', ') || 'keine'),
      'Formen · ' + (de.plural ? de.plural + ' → ' + draft.forms.join(', ') : 'Einzeltext')].join('\n');
  }

  function eligible(row) {
    return !row.status.missing_source && (!row.target || row.status.unchecked || field('reviewed').checked);
  }

  function count() {
    const visible = matches.filter(k => marks.has(k)).length;
    field('total').textContent = visible + ' sichtbar · ' + (marks.size-visible) + ' verdeckt · ' + marks.size + ' gesamt';
    field('build').disabled = field('clear').disabled = !marks.size;
    const selected = field('state').value === 'selected';
    field('show').disabled = !marks.size && !selected;
    field('show').textContent = selected ? 'Weitere Texte suchen' : 'Ganze Prompt-Liste';
    field('none').disabled = !visible;
    field('all').disabled = !matches.some(k => eligible(draft.rows[k]) && !marks.has(k));
    updateDirty();
  }

  function pages(area, total, index, jump) {
    area.replaceChildren();
    if (total <= 40) return;
    const prev = button('Vorherige', () => jump(index-1));
    const next = button('Nächste', () => jump(index+1));
    prev.disabled = !index;
    next.disabled = (index+1)*40 >= total;
    area.append(prev, node('span', (index+1) + ' / ' + Math.ceil(total/40)), next);
  }

  function render(index = 0) {
    const query = field('search').value.toLowerCase().trim();
    const area = field('area').value, filter = field('state').value;
    matches = Object.keys(draft.rows).sort().filter(key => {
      const {de,target,status:s} = draft.rows[key];
      const scoped = area === 'nav' ? key === 'ui.options.back' || key.includes('.nav.') :
        ['puzzle.name','puzzle.info'].includes(area) ? de.kind === area.slice(7) :
        !area || key.startsWith(area + '.');
      return scoped && flags.every(k => !field(k).checked || s[k]) &&
        (!filter || (filter === 'selected' ? marks.has(key) : filter === 'art' ? s.image && !s.ready :
          filter === 'conflict' ? openSync(change(draft,key)) : filter === 'own' ? change(draft,key)?.status === 'local' :
          s[filter])) &&
        (!query || [key,display(de.text),display(target?.text)].some(v => v.toLowerCase().includes(query)));
    });
    page = Math.min(index, Math.max(Math.ceil(matches.length/40)-1,0));
    pages(field('pages'), matches.length, page, n => { render(n); focusAfter = field('rows').querySelector('button:enabled') || field('search'); });
    const rows = field('rows');
    rows.replaceChildren();
    for (const key of matches.slice(page*40,page*40+40)) {
      const row = draft.rows[key], tr = node('tr'), cell = node('td');
      const box = node('input');
      box.type = 'checkbox';
      box.setAttribute('aria-label','Markieren · ' + key);
      box.checked = marks.has(key);
      box.disabled = !box.checked && !eligible(row);
      box.onchange = () => {
        if (box.checked) marks.add(key); else marks.delete(key);
        if (filter === 'selected') render(page);
        else { box.disabled = !box.checked && !eligible(row); count(); }
      };
      cell.append(box);
      const de = node('td'), details = node('details');
      details.append(node('summary',key),node('p',describe(row.de)));
      de.append(node('strong',display(row.de.text),'tr-text'),details);
      const action = node('td'), start = button('Bearbeiten', () => direct(key));
      start.setAttribute('aria-label','Bearbeiten · ' + key);
      start.disabled = row.status.missing_source;
      action.append(start);
      const open = draft.locale==='en' && pending.get(key);
      tr.append(cell,de,node('td',display(open ? open.text : row.target?.text),'tr-text'),
        node('td',[open ? 'Ungespeichert · '+status(row) : status(row), syncLabel(draft,key)].filter(Boolean).join(' · ')),
        node('td',artwork(row.status)),action);
      rows.append(tr);
    }
    field('count').textContent = matches.length + ' von ' + Object.keys(draft.rows).length + ' Texten';
    count();
  }

  // One pending value per EN key. Keep the source and old target for reconciliation.
  const pending = new Map(), caret = new Map();
  let activePair;
  const pairJobs = new Set(), downloads = [];
  function releasePair() {
    for (const job of pairJobs) call('cancel',{id:job}).catch(()=>{});
    pairJobs.clear();
    downloads.splice(0).forEach(url=>URL.revokeObjectURL(url));
  }
  function mayCloseEnglish(scope = $('english'), keep = null) {
    return ![...scope.querySelectorAll('[data-unsaved]')].some(el =>
      !keep?.contains(el) && (el.value || el.dataset.unsaved === 'correction')) ||
      confirm('Offene KI-Antwort oder Korrektur EN verwerfen?');
  }
  window.mayCloseEnglish = mayCloseEnglish;
  const pairKey = key => /^puzzle\.[^.]+\.(name|info)$/.test(key);
  const same = (a,b) => JSON.stringify(a) === JSON.stringify(b);
  const conflicts = (item,row) => item && (!same(item.row.de,row.de) || !same(item.row.target,row.target));
  function remember(key,row,text) {
    pending.set(key,{row,text});
    updateDirty();
  }
  window.pendingEnglish = () => [...pending.keys()];
  window.detachEnglish = () => {
    if (!mayCloseEnglish()) return false;
    releasePair(); activePair = null;
    return true;
  };
  window.attachEnglish = async id => {
    const area = $('english');
    releasePair();
    area.replaceChildren(node('p','Englisch wird geladen …'));
    try {
      if (uncertain) throw Error('Speicherstand unklar. In Lokalisierung zuerst '+draft.locale+' neu öffnen.');
      activePair = await call('open',{locale:'en'});
      drawEnglish(id);
    } catch (e) {
      area.replaceChildren(node('p',e.message,'error'));
    }
  };

  function drawEnglish(id) {
    releasePair();
    const data = activePair, area = $('english');
    const info = node('p',data.private ? 'Privater Entwurf · gespeichert' : 'Öffentlich · noch kein privater Entwurf','badge');
    const result = node('div');
    result.setAttribute('role','status');
    const bind = {locale:'en',revision:data.revision};
    const keys = ['puzzle.'+id+'.name','puzzle.'+id+'.info'];
    const selected = new Set();
    function action(label,fn,field) {
      const control = node('button',label);
      control.type='button';
      control.onclick = () => perform(async () => {
        if (activePair !== data) return;
        try { await fn(); }
        catch (e) {
          const message = 'Bitte prüfen · '+e.message;
          if (field) fieldError(field,message,e.message);
          else { result.replaceChildren(node('p',message,'error')); result.scrollIntoView({block:'nearest'}); }
        }
      });
      return control;
    }
    const reopen = action('Neu vergleichen',()=>mayCloseEnglish() && window.attachEnglish(id));
    area.replaceChildren(node('h2','Englisch'),info,reopen);
    for (const key of keys) {
      const row = data.rows[key], kind = row.de.kind, name = kind === 'name' ? 'Name' : 'Information';
      const box = node('section'), label = node('label',[name,status(row),syncLabel(data,key)].filter(Boolean).join(' · '));
      const input = node('textarea'), state = node('strong'), tools = node('div',undefined,'tr-line');
      const detail = node('details'), reviewArea = node('div');
      input.id='en-'+kind; input.rows=kind==='name'?1:7; input.lang='en';
      const item = pending.get(key);
      const old = row.target?.text || '';
      input.value = item?.text ?? old;
      input.readOnly = row.status.missing_source || !!conflicts(item,row);
      state.textContent = item ? 'Ungespeichert' : '';
      input.onblur = () => caret.set(key,[input.selectionStart,input.selectionEnd,input.scrollTop]);
      if (caret.has(key)) {
        const [start,end,scroll] = caret.get(key);
        input.setSelectionRange(start,end); input.scrollTop=scroll;
      }
      const manualHere = () => draft?.locale==='en' && manual?.key===key;
      if (manualHere() && draft.revision!==data.revision) {
        input.readOnly=true;
        tools.append('Geänderten Stand zuerst in Lokalisierung vergleichen.');
      }
      let previous = input.value;
      input.oninput = () => {
        if (!mayCloseEnglish(reviewArea)) {
          input.value = previous;
          return;
        }
        previous = input.value;
        if (job) {
          pairJobs.delete(job);
          call('cancel',{id:job}).catch(()=>{});
          job=null;
        }
        result.replaceChildren();
        remember(key,row,input.value);
        if (manualHere() && draft.revision===data.revision) {
          manual.input.value=input.value;
          manual.input.oninput();
        }
        state.textContent='Ungespeichert';
        reviewArea.replaceChildren();
      };
      label.append(input);
      detail.append(node('summary','Quelle und Fassungen'),node('p',key+' · '+data.revision.slice(0,10)),
        node('p','Deutsch im Bestand · '+display(row.de.text),'tr-text'),
        node('p','Öffentlich · '+display(data.public[key]?.text),'tr-text'),
        node('p','Eigene Änderung · '+(change(data,key) ? display(change(data,key).local.text) : '—'),'tr-text'));
      if (openSync(change(data,key)))
        tools.append(node('p','Abgleich offen · unter Lokalisierung entscheiden. Kein Sprach-PR für diesen Text.','tr-text'));
      box.append(label,state,tools,reviewArea,detail); area.append(box);
      if (row.status.missing_source) {
        tools.append('Gesperrt · Deutsch zuerst prüfen und übernehmen.');
        continue;
      }
      if (conflicts(item,row)) {
        tools.append(node('p','Konflikt · Bisher DE · '+item.row.de.text+'\nJetzt DE · '+row.de.text+
          '\nGespeichert EN · '+display(old),'tr-text'));
        tools.append(action('Eingabe neu prüfen',()=>{ if (mayCloseEnglish()) { remember(key,row,item.text);drawEnglish(id); } }),
          action('Gespeicherten Text verwenden',()=>{ if (mayCloseEnglish()) { pending.delete(key);updateDirty();drawEnglish(id); } }));
        continue;
      }
      const guard = () => {
        if (uncertain || (draft?.locale==='en' && !field('work').hidden &&
            (!manualHere() || views.size || draft.revision!==data.revision)))
          throw Error('Offene Vorschau oder Sammelpflege in Lokalisierung zuerst abschließen.');
      };
      let job;
      const cancel = async () => {
        if (job) {
          await call('cancel',{id:job});
          pairJobs.delete(job);
        }
        job=null; reviewArea.replaceChildren();
      };
      function preview(view) {
        const change = view.changes[key];
        const check = checkbox('Genau diese Fassung geprüft'), protect = checkbox('Ersetzung oder Neubindung bestätigen');
        const text = node('p','Gespeichert · '+display(old)+'\nVorschlag · '+change.after.text+' · '+origin[change.after.origin],'tr-text');
        protect.wrap.hidden=!change.protected;
        const correction=node('textarea');
        correction.id='correction-'+kind;
        if (change.after.text !== input.value) correction.dataset.unsaved='correction';
        correction.value=change.after.text;correction.rows=input.rows;
        correction.setAttribute('aria-label','Korrektur · '+name);
        const revise=action('Korrektur erneut prüfen',async()=>{
          preview(await send('revise',{job,preview:view.preview,edits:{[key]:correction.value}}));
        },correction);
        const save=action('Annehmen und privat speichern',async()=>{
          guard();
          if (!mayCloseEnglish($('english'),reviewArea)) return;
          if (change.protected && !protect.box.checked) throw Error('Ersetzung einzeln bestätigen.');
          const choices={[key]:{confirm:protect.box.checked,review:check.box.checked}};
          remember(key,row,change.after.text);
          try {
            activePair=await call('apply',{job,preview:view.preview,choices});
          } catch(e) {
            activePair=null;
            area.replaceChildren(node('p','Speicherung unklar · '+e.message,'error'));
            const reread=node('button','Stand neu lesen');
            reread.onclick=()=>perform(()=>window.attachEnglish(id));area.append(reread);
            return;
          }
          pending.delete(key);
          field('implementation').replaceChildren();
          if (manualHere()) { await release();resetWork(); }
          if (draft?.locale==='en' && !marks.size && field('work').hidden) showDraft(activePair);
          updateDirty();drawEnglish(id);
          focusAfter=$('en-'+kind);
        });
        save.className='primary';
        correction.oninput=()=>{correction.dataset.unsaved='correction';save.disabled=true;revise.hidden=false;};
        revise.hidden=true;
        const correct=node('details');
        correct.append(node('summary','Korrigieren'),correction,revise);
        reviewArea.replaceChildren(text,correct,check.wrap,protect.wrap,save,action('Ablehnen',cancel));
        focusAfter=change.protected?protect.box:save;
      }
      tools.append(action('Vorschau',async()=>{
        guard();if(!mayCloseEnglish(reviewArea))return;await cancel();
        const view=await send('direct',{...bind,key,text:input.value});job=view.job;pairJobs.add(job);preview(view);
      },input),action('KI-Auftrag',async()=>{
        guard();
        if (!mayCloseEnglish(reviewArea)) return;
        if (row.target&&!row.status.unchecked&&!confirm('Geprüften Text neu übersetzen lassen?'))return;
        await cancel();
        const group=await call('group',{...bind,filters:{key,include_reviewed:true},index:0,glossary:null});
        job=group.job;pairJobs.add(job);
        const raw=node('textarea'), prompt=node('textarea');
        prompt.readOnly=true;prompt.value=group.prompt;prompt.rows=4;
        raw.id='reply-'+kind;
        raw.dataset.unsaved='true';
        raw.setAttribute('aria-label','JSON-Antwort · '+name);
        raw.placeholder='Vollständige JSON-Antwort';
        reviewArea.replaceChildren(prompt,action('Auftrag kopieren',()=>navigator.clipboard.writeText(group.prompt)),
          raw,action('Antwort vergleichen',async()=>preview(await call('reply',{job,raw:raw.value})),raw),action('Abbrechen',cancel));
      }));
      if (item) tools.append(action('Eingabe verwerfen',async()=>{
        if (!mayCloseEnglish() || !confirm(name+' EN verwerfen?')) return;
        await cancel();pending.delete(key);
        if (manualHere()) { await release();resetWork(); }
        updateDirty();drawEnglish(id);
      }));
      if (row.status.text_ready && change(data,key)?.eligible) {
        const pick=checkbox('Für Sprach-PR');
        pick.box.onchange=()=>{if(pick.box.checked)selected.add(key);else selected.delete(key);result.replaceChildren();};
        tools.append(pick.wrap);
      }
    }
    const file=node('input'); file.type='file';file.accept='.json';
    const upload=node('label','Private PW-Übergabe');upload.append(file);
    const receive=action('Eingang vergleichen',async()=>{
      if (!file.files.length||file.files[0].size>192*1024)throw Error('Eine Übergabe bis 192 KiB auswählen.');
      const raw=new TextDecoder('utf-8',{fatal:true,ignoreBOM:true}).decode(await file.files[0].arrayBuffer());
      const request={id,raw,revision:data.revision};
      const response=await call('intake',request);
      if (response.received) return receipt(response);
      const choices={},checks=[];
      result.replaceChildren(node('h3',response.retry?'Unterbrochen · Ausgang unverändert':'Eingang prüfen'));
      for(const [key,row] of Object.entries(response.comparison)){
        const incoming=row.incoming, old=incoming.base;
        const compare=row.compare;
        const card=node('article'), accept=node('select');
        accept.append(new Option('Entscheiden …',''),new Option('Behalten','keep'),new Option('Übernehmen','take'));
        accept.options[2].disabled=row.status.missing_source;
        const agree=checkbox('Abweichung oder unbekannte Basis geklärt'), replace=checkbox('Geschützten Text einzeln ersetzen');
        agree.wrap.hidden=!compare;replace.wrap.hidden=!row.protected;
        card.append(node('h3',key+' · '+status(row)),node('p',[
          'DE damals · '+incoming.de,'DE heute · '+display(row.de.text)+(row.stale?' · geändert oder ausgesetzt':''),
          'EN damals · '+(old==='unknown'?'Unbekannt':old?origin[old.origin]+' · '+old.text:'Nachweislich leer'),
          'Öffentlich · '+(row.public?origin[row.public.origin]+' · '+row.public.text:'—'),
          'Wirksam · '+(row.target?origin[row.target.origin]+' · '+row.target.text:'—')+(syncLabel(data,key)?' · '+syncLabel(data,key):''),
          'Eingang · '+origin[incoming.origin]+' · ungeprüft · '+incoming.text].join('\n'),'tr-text'),
          accept,agree.wrap,replace.wrap);
        checks.push(()=>{
          if (!accept.value) throw Error('Jedes Feld entscheiden.');
          if (accept.value==='take'&&pending.has(key)) throw Error('Offene Eingabe zuerst klären · '+key);
          choices[key]=accept.value==='take'?{confirm:replace.box.checked,compare:agree.box.checked}:null;
        });
        result.append(card);
      }
      result.append(action('Einmal privat übernehmen',async()=>{
        checks.forEach(check=>check());
        if (draft?.locale==='en'&&!field('work').hidden) throw Error('Lokalisierung zuerst abschließen.');
        if (!mayCloseEnglish()) return;
        const answer=await call('receive',{...request,preview:response.preview,choices});
        await window.attachEnglish(id);receipt(answer);
      }),action('Abbrechen',()=>result.replaceChildren()));
      result.scrollIntoView();
    });
    function receipt(answer) {
      const proof=node('textarea');proof.readOnly=true;proof.value=answer.received;
      $('en-result').replaceChildren(node('p','Eingang bestätigt · für PW kopieren'+(answer.current?'':' · inzwischen geändert')),proof);
      proof.select();
    }
    const releaseButton=action('Sprach-PR prüfen',async()=>{
      const keys=[...selected];
      if (noteDirty||dirty) throw Error('Deutsche Eingaben zuerst klären.');
      if (!keys.length||keys.some(k=>pending.has(k))) throw Error('Gespeicherte geprüfte Texte auswählen.');
      const packet={keys,revision:data.revision};
      const report=await call('release',packet);
      result.replaceChildren(node('h3','Nur Vorschau · main '+report.main),
        node('pre',JSON.stringify(report,null,2)),action('Deltas erneut prüfen und ausgeben',async()=>{
          if (noteDirty||dirty||keys.some(k=>pending.has(k))) throw Error('Eingaben geändert. Neu vergleichen.');
          const verified=await call('candidate',{...packet,preview:report.preview});
          result.replaceChildren(node('h3','Geprüfte Vorschau · keine Veröffentlichung'));
          for (const [path,content] of Object.entries(verified.contents)) {
            const link=node('a',path+' · '+verified.files[path].sha256);
            link.href=URL.createObjectURL(new Blob([content],{type:'application/json'}));
            downloads.push(link.href);
            link.download=path.split('/').pop();result.append(link);
          }
        }));
      result.scrollIntoView();
    });
    file.onchange=()=>result.replaceChildren();
    result.id='en-result';
    area.append(upload,receive,releaseButton,result);
  }

  function updateDirty() {
    translationDirty = pending.size > 0 || !field('work').hidden || marks.size > 0 || !!archive || !!field('locale').value;
  }
  function mayReplace() {
    if (!draft || (field('work').hidden && !marks.size)) return true;
    return confirm(draft.locale + ' · ' + draft.forms.join(', ') + ' · Stand ' + draft.revision.slice(0,8) +
      ' · ' + marks.size + ' Markierungen leeren und aktuelle Bearbeitung beenden? ' +
      'Zieltexte zum Vergleich im Tab behalten. Offene Antworten, Glossar und Entscheidungen gehen verloren.');
  }
  window.addEventListener('pagehide', event => {
    const id = activeId();
    if (event.persisted || !id) return;
    fetch('/api/pe/v1/translations/cancel', {method:'POST',keepalive:true,
      headers:{'X-PE-Session':token,'Content-Type':'application/json'},body:JSON.stringify({id})}).catch(() => {});
  });

  function resetWork() {
    session = manual = null;
    views.clear(); edits.clear(); choices.clear();
    reviewPage = 0;
    field('work').hidden = field('save').hidden = true;
    field('browser').hidden = false;
    field('input').replaceChildren();
    field('preview').replaceChildren();
    updateDirty();
  }
  async function release() {
    const id = activeId();
    if (id) await call('cancel',{id});
    pendingPlan = null;
  }
  function keep() {
    const texts = new Map();
    if (manual && !views.size) texts.set(manual.key, manual.read());
    for (const view of views.values()) for (const [k,r] of Object.entries(view.changes))
      texts.set(k, edits.get(k) ?? r.after.text);
    if (texts.size) {
      if (archive && !confirm('Vorherigen Vergleich durch diese Eingaben ersetzen?')) return false;
      archive = {locale:draft.locale, revision:draft.revision, rows:draft.rows, texts};
    }
    return true;
  }
  function compare() {
    const area = field('archive');
    area.hidden = !archive;
    if (!archive) return;
    const body = area.querySelector('div');
    body.replaceChildren(node('p',archive.locale + ' · Stand ' + archive.revision.slice(0,8) + ' · Nur in diesem Tab.'));
    for (const [k,text] of archive.texts) {
      const old = archive.rows[k], fresh = draft.rows[k];
      const card = node('article');
      card.append(node('strong',k),node('p','Bisher · ' + display(old.de.text) + ' → ' + display(old.target?.text),'tr-text'),
        node('p','Jetzt · ' + display(fresh?.de.text) + ' → ' + display(fresh?.target?.text),'tr-text'),
        node('p','Frühere Eingabe · ' + display(text),'tr-text'));
      if (draft.locale === archive.locale && fresh && !fresh.status.missing_source)
        card.append(button('Als neue Einzelpflege verwenden',() => direct(k,text)));
      body.append(card);
    }
    body.append(button('Vergleich entfernen',() => {
      if (confirm('Frühere Eingaben verwerfen?')) { archive = null; body.replaceChildren(); compare(); updateDirty(); }
    }));
  }
  let syncPage = 0;
  function variantText(row, absent) {
    if (row === 'unknown') return 'Unbekannt · älterer Entwurf ohne Verlauf';
    if (!row) return absent;
    return origin[row.origin] + ' · ' + (row.review ? 'mit Prüfung' : 'ohne Prüfung') + '\n' + display(row.text);
  }
  function syncPanel() {
    const area = field('sync'), body = field('sync-body');
    const open = Object.keys(draft.reconcile).filter(k => openSync(draft.reconcile[k])).sort();
    area.hidden = !open.length && !draft.settle && !draft.legacy && !draft.counts.local;
    field('sync-title').textContent = 'Abgleich mit main · ' + open.length + ' offen · ' +
      draft.counts.local + ' eigene Änderungen' + (draft.legacy ? ' · älterer Entwurf' : '');
    body.replaceChildren();
    if (draft.legacy) body.append(node('p','Älterer Entwurf ohne Änderungsverlauf. Gleiche und fehlende Zeilen folgen main. ' +
      'Abweichende Zeilen bleiben ungeklärt, bis du sie einzeln entscheidest. Die Originaldatei bleibt bis zum bestätigten Speichern unverändert.'));
    if (draft.settle) {
      body.append(node('p','Erledigte Änderungen sind noch im privaten Stand vermerkt. „Abgleich speichern“ entfernt sie dauerhaft, damit spätere main-Änderungen gelten.'),
        button('Abgleich speichern', settle));
    }
    syncPage = Math.min(syncPage, Math.max(Math.ceil(open.length/40)-1, 0));
    const pager = node('div',undefined,'tr-line');
    pages(pager, open.length, syncPage, n => { syncPage = n; syncPanel(); });
    body.append(pager);
    for (const key of open.slice(syncPage*40, syncPage*40+40)) {
      const entry = draft.reconcile[key], row = draft.rows[key], card = node('article');
      card.append(node('strong', key + ' · ' + draft.locale + ' · ' + syncNames[entry.status]),
        node('p','Deutsch · ' + (row ? display(row.de.text) + (row.status.missing_source ? ' · ausgesetzt' : '') : 'entfallen'),'tr-text'),
        node('p','Ausgang · ' + variantText(entry.baseline,'Nachweislich fehlend'),'tr-text'),
        node('p','Lokal · ' + variantText(entry.local,'—'),'tr-text'),
        node('p','Aktuell öffentlich · ' + variantText(entry.public,'Fehlt in main'),'tr-text'));
      const keepLocal = button('Lokal behalten', () => decide(key,'local'));
      keepLocal.setAttribute('aria-label','Lokal behalten · ' + key);
      const takePublic = button(entry.public ? 'Öffentlich übernehmen' : 'Lokale Zeile verwerfen', () => decide(key,'public'));
      takePublic.setAttribute('aria-label','Öffentlich übernehmen · ' + key);
      const line = node('div',undefined,'tr-line');
      line.append(takePublic, keepLocal);
      if (row && !row.status.missing_source) line.append(button('Lokal behalten und bearbeiten', async () => {
        if (await decide(key,'local')) await direct(key);
      }));
      card.append(line);
      body.append(card);
    }
  }
  async function confirmed(action, body, success) {
    if (!field('work').hidden || marks.size) throw new Error('Offene Bearbeitung und Markierungen zuerst abschließen.');
    let result;
    try { result = await call(action, body); }
    catch (error) {
      // A lost or refused write is never replayed. Reopen and compare first.
      uncertain = field('content').inert = true;
      report('Nicht bestätigt. Zum Vergleich ' + draft.locale + ' neu öffnen. ' + error.message, true);
      focusAfter = field('open');
      return null;
    }
    showDraft(result);
    report(success);
    return result;
  }
  async function decide(key, choice) {
    if (draft.locale === 'en' && pending.has(key)) throw new Error('Offene Eingabe zu ' + key + ' zuerst klären.');
    const entry = draft.reconcile[key];
    const question = choice === 'public' ? (entry.public ? 'Aktuelle öffentliche Fassung übernehmen und die lokale Änderung entfernen?' :
      'Lokale Zeile verwerfen? In main fehlt dieser Text.') :
      'Lokale Fassung behalten? Die angezeigte öffentliche Fassung wird ihre neue Basis.';
    if (!confirm(key + ' · ' + draft.locale + '\n' + question)) return null;
    return confirmed('decide', {...binding(), key, choice}, key + ' entschieden. Nur dieser Text wurde geändert.');
  }
  async function settle() {
    if (!confirm(draft.locale + ' · Abgleich dauerhaft im privaten Stand speichern?')) return;
    await confirmed('settle', binding(), 'Abgleich gespeichert.');
  }

  function showDraft(data) {
    uncertain = field('content').inert = false;
    draft = data;
    field('implementation').replaceChildren();
    if (overview) {
      const current = overview.languages.find(r => r.locale === data.locale);
      const states = Object.values(data.rows).map(row => row.status);
      const count = key => states.filter(s => s[key]).length;
      const stats = {locale:data.locale, private:data.private, installed:current?.installed || false,
        total:states.length, translated:states.filter(s => !s.missing_source && !s.missing && !s.stale).length,
        stale:count('stale'), unchecked:count('unchecked'), text_ready:count('text_ready'),
        missing_source:count('missing_source'), missing:count('missing'), legacy:data.legacy,
        own:Object.values(data.reconcile).filter(e => !e.blocked).length,
        published:Object.values(data.reconcile).filter(e => e.blocked === 'published').length, ...data.counts};
      if (current) overview.languages[overview.languages.indexOf(current)] = stats;
      else overview.languages.push(stats);
      renderManager();
    }
    field('manager').open = false;
    marks.clear();
    resetWork();
    field('reviewed').checked = false;
    field('content').hidden = false;
    field('language').textContent = data.locale + ' · ' + data.forms.join(', ') +
      (data.private ? ' · Privater Entwurf' : ' · Öffentlich · noch kein Entwurf');
    field('local').value = data.locale;
    field('retired').hidden = !data.retired.length;
    const retired = field('retired').querySelector('div');
    retired.replaceChildren();
    for (const row of data.retired) retired.append(node('p', row.key + ' · ' + origin[row.origin] +
      '\n' + display(row.text), 'tr-text'));
    compare();
    syncPanel();
    render();
  }

  const names = {en:'Englisch · en-GB', 'en-US':'Englisch · en-US', 'es-ES':'Spanisch · es-ES', 'fr-FR':'Französisch · fr-FR'};
  let overview;
  function renderManager() {
    const container = field('languages');
    container.replaceChildren();
    for (const row of overview.languages) {
      const code = row.locale, card = node('article');
      const open = button(names[code] || code, async () => {
        field('local').value = code;
        await reopen();
      });
      card.append(open);
      if (row.error) card.append(node('p',row.error,'error'));
      else {
        const progress = node('progress');
        progress.max = row.total || 1;
        progress.value = row.translated;
        progress.setAttribute('aria-label','Übersetzt · ' + code);
        const state = row.installed ? 'Implementiert' : row.text_ready === row.total ? 'Bereit' :
          row.private ? 'In Arbeit' : 'Angelegt';
        card.append(node('strong',state + (row.private && row.installed ? ' · lokaler Entwurf' : '')),
          progress, node('span',row.translated + ' / ' + row.total + ' übersetzt · ' + row.text_ready + ' geprüft'),
          node('small',row.missing + ' fehlen · ' + row.stale + ' veraltet · ' + row.unchecked +
            ' ungeprüft · ' + row.missing_source + ' ohne Deutsch'),
          node('small',(row.own || 0) + ' eigene geprüfte Änderungen' +
            (row.published ? ' · ' + row.published + ' im PR' : '') + ' · ' + ((row.conflict || 0) + (row.unresolved || 0)) +
            ' Abgleich offen' + (row.legacy ? ' · älterer Entwurf' : '')));
        const install = button(row.installed ? 'Implementierung aktualisieren' : 'Implementieren', () => implement(code));
        install.disabled = !overview.managed || !['own','local','conflict','unresolved'].some(k => row[k]);
        card.append(install);
        if (install.disabled) card.append(node('small',overview.managed ?
          'Noch keine eigene Änderung gespeichert.' :
          'Sprach-PR nur im eigenen PE-Bestand.'));
      }
      container.append(card);
    }
  }

  // Why a saved change cannot enter a language PR. The service checks the same rule again.
  const blockedNames = {conflict:'Konflikt mit main zuerst entscheiden', unresolved:'Herkunft unbekannt · zuerst entscheiden',
    retired:'Text entfallen', missing_source:'Deutsch fehlt oder ist ausgesetzt', stale:'Übersetzung veraltet', unchecked:'Noch nicht geprüft'};
  const blockedText = entry => entry.blocked === 'published' ? 'im PR #' + entry.pr : blockedNames[entry.blocked];
  const prLink = number => {
    const link = node('a','PR #' + number + ' auf GitHub prüfen');
    link.href = 'https://github.com/venomenon328/picross/pull/' + number;
    link.target = '_blank'; link.rel = 'noopener noreferrer';
    return link;
  };

  async function implement(locale) {
    if (!field('work').hidden || (locale === 'en' && pending.size))
      throw Error('Bitte die offene Bearbeitung zuerst abschließen.');
    const area = field('implementation');
    area.replaceChildren();
    const data = await call('open',{locale});
    const keys = Object.keys(data.reconcile).sort(), chosen = new Set();
    const open = keys.filter(k => !data.reconcile[k].blocked);
    const list = node('div'), pager = node('div',undefined,'tr-line'), total = node('strong'), result = node('div');
    result.id = 'tr-publication';
    let index = 0;
    const compare = button('Auswahl mit main vergleichen', () => preview());
    function changed() {
      // Any other selection needs its own preview and confirmation.
      result.replaceChildren();
      total.textContent = chosen.size + ' von ' + open.length + ' ausgewählt';
      compare.disabled = !chosen.size;
    }
    function draw() {
      pages(pager,keys.length,index,n => { index = n; draw(); });
      list.replaceChildren(...keys.slice(index*40,index*40+40).map(key => {
        const entry = data.reconcile[key], card = node('article'), pick = checkbox(key);
        pick.box.checked = chosen.has(key);
        pick.box.disabled = !!entry.blocked;
        pick.box.onchange = () => {
          if (pick.box.checked) chosen.add(key); else chosen.delete(key);
          changed();
        };
        card.append(pick.wrap);
        if (entry.blocked) card.append(node('strong',blockedText(entry)));
        card.append(node('p','Vorher in main · ' + variantText(entry.public,'Fehlt in main'),'tr-text'),
          node('p','Nachher · ' + variantText(entry.local,'—'),'tr-text'));
        return card;
      }));
    }
    async function preview() {
      result.replaceChildren();
      const packet = {locale,revision:data.revision,keys:[...chosen].sort()};
      if (!packet.keys.length) return;
      report('Vergleiche Auswahl mit main …');
      const view = await send('implementation',packet);
      report('');
      const details = node('details');
      details.open = true;
      details.append(node('summary',packet.keys.length + (packet.keys.length === 1 ? ' Textänderung' : ' Textänderungen') + ' veröffentlichen'));
      for (const [key,change] of Object.entries(view.changes))
        details.append(node('p',key + '\n' + display(change.before) + ' → ' + display(change.after),'tr-text'));
      const sendPR = button('Entwurfs-PR auf GitHub erstellen', async () => {
        if (!confirm(locale + ' · Genau ' + packet.keys.length + ' ausgewählte Änderungen auf GitHub hochladen und einen Entwurfs-PR eröffnen?')) return;
        report('Erstelle Sprach-PR …');
        let answer;
        try { answer = await send('implement',{...packet,preview:view.preview,auth:$('stock-auth').value}); }
        catch (error) {
          result.replaceChildren();
          const now = await call('open',{locale}).catch(() => null);
          if (now && now.revision !== data.revision) {
            await implement(locale);
            throw Error('PR nicht bestätigt, der Stand hat sich seit der Vorschau geändert. Auswahl neu treffen und vergleichen.');
          }
          throw Error('PR nicht bestätigt. Dieselbe Auswahl erneut vergleichen, ein schon angelegter PR wird dann fortgesetzt. ' + error.message);
        }
        const fresh = await call('open',{locale});
        if (draft?.locale === locale && !marks.size) showDraft(fresh);
        else await languages();
        area.replaceChildren(node('strong','PR #' + answer.pr + ' erstellt · Integration offen'),prLink(answer.pr));
        field('manager').open = true;
        report('Nach dem Merge den PE-Bestand aktualisieren. Deine Änderungen bleiben bis dahin im Entwurf.');
      });
      result.append(node('h3','Vorschau auf main ' + view.main.slice(0,8)),
        node('p','Nur diese Auswahl ersetzt Texte in main, alle übrigen Zeilen bleiben unverändert. Danach sind ' +
          view.ready + ' von ' + view.total + ' Texten geprüft. Für übrige Texte gilt der deutsche Rückfall.'),
        details,node('p',Object.keys(view.files).join(' · ')),sendPR);
      result.scrollIntoView({block:'nearest'});
    }
    const all = button('Alle auswählen', () => { open.forEach(k => chosen.add(k)); draw(); changed(); });
    const none = button('Keine auswählen', () => { chosen.clear(); draw(); changed(); });
    all.disabled = none.disabled = !open.length;
    const line = node('div',undefined,'tr-line');
    line.append(all,none,total,compare,button('Abbrechen',() => area.replaceChildren()));
    area.append(node('h3',(names[locale] || locale) + ' · Änderungen für einen Sprach-PR auswählen'),
      node('p','Nicht gewählte Änderungen bleiben unverändert in deinem Entwurf.'),line,pager,list,result);
    draw(); changed();
    area.scrollIntoView({block:'nearest'});
  }

  field('refresh').onclick = run(languages);
  async function languages() {
    field('implementation').replaceChildren();
    overview = await call('overview', {});
    const locales = overview.languages.map(row => row.locale);
    renderManager();
    field('local').replaceChildren(...locales.map(code => new Option(names[code] || code, code)));
    field('open').disabled = !locales.length;
    if (!locales.length) field('new').open = true;
    if (draft) field('local').value = draft.locale;
  }

  window.openInfoTranslation = async (locale, key) => {
    if (uncertain) throw new Error('Zuerst in Lokalisierung ' + draft.locale + ' neu öffnen.');
    if (!mayReplace() || !keep()) { if (draft) field('local').value=draft.locale; return; }
    await languages();
    const data = await call('open', {locale});
    const row = data.rows[key];
    if (!row || row.status.missing_source) throw new Error('Deutsche Quelle fehlt oder ist ausgesetzt.');
    await release();
    field('area').value = 'puzzle.info';
    for (const name of flags) field(name).checked = false;
    showDraft(data);
    window.closeNotes();
    panel.hidden = false;
    $('maintenance').hidden = $('reload').hidden = true;
    $('workspace').textContent = 'Zur Rätselpflege';
    $('workspace').setAttribute('aria-expanded', 'true');
    await direct(key);
  };

  $('workspace').onclick = run(workspace);
  async function workspace() {
    if (!$('notes').hidden && !window.closeNotes()) return;
    if (panel.hidden && plan && !await leave()) return;
    focusAfter = $('workspace');
    panel.hidden = !panel.hidden;
    $('maintenance').hidden = $('reload').hidden = !panel.hidden;
    $('workspace').textContent = panel.hidden ? 'Lokalisierung' : 'Zur Rätselpflege';
    $('workspace').setAttribute('aria-expanded', String(!panel.hidden));
    if (panel.hidden) renderList(false);
    else {
      await languages();
      if (uncertain) return requireReadback();
      if (pendingPlan) await release();
      if (!draft || !field('local').value) return;
      const fresh = await call('open', {locale:draft.locale});
      if (!marks.size && field('work').hidden) showDraft(fresh);
      else if (fresh.revision !== draft.revision) {
        if (mayReplace() && keep()) {
          showDraft(fresh);
          field('archive').open = !!archive;
          report('Stand gewechselt. Bitte neu auswählen.');
        } else {
          uncertain = field('content').inert = field('save').disabled = true;
          report('Alter Stand zum Vergleich erhalten. Zum Weiterarbeiten neu öffnen.',true);
        }
      } else report('Bearbeitung erhalten. Beim Speichern wird der Stand erneut geprüft.');
    }
  }

  field('open').onclick = run(reopen);
  async function reopen() {
    if (uncertain && field('local').value !== draft.locale) {
      field('local').value = draft.locale;
      return requireReadback();
    }
    if (!mayReplace()) { if (draft) field('local').value=draft.locale; return; }
    const fresh = await call('open', {locale:field('local').value});
    if (!keep()) { if (uncertain) requireReadback(); return; }
    await release();
    showDraft(fresh);
    field('archive').open = !!archive;
    report('Quelle und Entwurf neu gelesen.');
  }
  field('create').onclick = run(async () => {
    if (!mayReplace() || !keep()) { if (draft) field('local').value=draft.locale; return; }
    const forms = [...field('forms').querySelectorAll('input:checked')].map(box => box.value);
    const data = await call('create', {locale: field('locale').value, forms});
    await release();
    field('locale').value = '';
    if (![...field('local').options].some(option => option.value === data.locale))
      field('local').add(new Option(data.locale, data.locale));
    field('open').disabled = false;
    field('new').open = false;
    showDraft(data);
    report('Lokaler Entwurf angelegt.');
  });
  field('locale').oninput = updateDirty;
  field('filters').onchange = event => { if (event.target !== field('search')) render(); };
  field('search').oninput = () => render();
  field('reviewed').onchange = () => {
    const box = field('reviewed');
    if (box.checked && !confirm('Auch geprüfte Texte für die KI-Auswahl freigeben? Handarbeit bleibt bei der Übernahme geschützt.')) box.checked = false;
    if (!box.checked) {
      const protectedKeys = [...marks].filter(k => draft.rows[k].target && !draft.rows[k].status.unchecked);
      if (protectedKeys.length && !confirm(protectedKeys.length + ' geprüfte Markierungen entfernen, auch verdeckte?')) box.checked = true;
      else protectedKeys.forEach(k => marks.delete(k));
    }
    render(page);
  };
  field('show').onclick = () => {
    field('area').value = field('search').value = '';
    flags.forEach(k => { field(k).checked = false; });
    field('state').value = field('state').value === 'selected' ? '' : 'selected';
    render();
  };
  field('clear').onclick = () => {
    if (confirm('Alle ' + marks.size + ' Texte aus der Prompt-Liste entfernen?')) {
      marks.clear();
      if (field('state').value === 'selected') field('state').value = '';
      render();
    }
  };
  field('all').onclick = () => { matches.forEach(k => { if (eligible(draft.rows[k])) marks.add(k); }); render(page); };
  field('none').onclick = () => { matches.forEach(k => marks.delete(k)); render(page); };
  field('cancel').onclick = run(async () => {
    if ((manual || session || field('glossary')?.value) && !confirm('Auftrag und offene Eingaben verwerfen?')) return;
    await release();
    if (manual && draft.locale==='en') pending.delete(manual.key);
    resetWork();
    render(page);
    focusAfter = marks.size ? field('build') : field('search');
  });
  function start(title) {
    resetWork();
    field('work').hidden = false;
    field('browser').hidden = true;
    field('heading').textContent = title;
    field('heading').tabIndex = -1;
    focusAfter = field('heading');
    updateDirty();
    return field('input');
  }

  function inputs(container, label, de, text, changed) {
    const fields = {};
    for (const form of de.plural ? draft.forms : ['']) {
      const wrap = node('label', label + (form ? ' · ' + form : ''));
      const input = node('textarea');
      input.value = variants(text)[form] ?? '';
      input.rows = de.kind === 'info' ? 8 : 2;
      input.id = 'tr-text-' + (++inputId);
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

  let inputId = 0;
  async function direct(key, text) {
    if ((!field('work').hidden || marks.size) && (!mayReplace() || !keep())) return;
    await release();
    marks.clear();
    const row = draft.rows[key];
    const area = start(key + ' · ' + status(row));
    area.append(node('p', display(row.de.text), 'tr-text'), node('p', describe(row.de), 'tr-text muted'));
    const paired = draft.locale==='en' && pairKey(key);
    const open = paired && pending.get(key);
    if (paired && text!=null) remember(key,row,text);
    if (conflicts(open,row) && text==null) {
      area.append(node('p','Konflikt · Frühere Quelle · '+open.row.de.text+'\nEingabe · '+open.text+
        '\nJetzt gespeichert · '+display(row.target?.text),'tr-text'),
        button('Eingabe neu prüfen',()=>{remember(key,row,open.text);resetWork();return direct(key);}),
        button('Gespeicherten Text verwenden',()=>{pending.delete(key);resetWork();return direct(key);}));
      return;
    }
    const read = inputs(area, 'Zieltext', row.de, text ?? open?.text ?? row.target?.text, () => {
      if (paired) remember(key,row,read());
      views.clear(); edits.clear(); choices.clear();
      field('preview').replaceChildren();
      field('save').hidden = true;
    });
    const input = area.querySelector('textarea');
    manual = {key, read, input};
    focusAfter = input;
    area.append(button('Vorschau erstellen', async () => {
      await release();
      const data = await send('direct', {...binding(), key, text:read()});
      manual.job = data.job;
      choices.clear(); edits.clear(); views.clear();
      views.set(data.job,data);
      review();
    },input));
  }

  field('build').onclick = run(() => {
    const area = start('Auswahl prüfen · ' + marks.size + ' Texte · ' + draft.locale);
    const visible = new Set(matches);
    const keys = [...marks].sort();
    const blocked = keys.filter(k => !eligible(draft.rows[k]) || (draft.locale==='en' && pending.has(k)));
    const excluded = matches.filter(k => !marks.has(k));
    const details = node('details');
    details.append(node('summary',excluded.length + ' Treffer ausgeschlossen'),
      node('p',excluded.map(k => k + ' · ' + status(draft.rows[k])).join('\n'),'tr-text'));
    area.append(details);
    for (const k of keys) {
      const r = draft.rows[k], card = node('article');
      card.append(node('strong',k + (visible.has(k) ? '' : ' · verdeckt')),
        node('p',display(r.de.text) + '\n→ ' + display(r.target?.text),'tr-text'),
        node('p',describe(r.de),'tr-text muted'),node('p',status(r) +
          (r.target && !r.status.unchecked && r.target.origin === 'manual' ? ' · Handarbeit geschützt' : '') +
          (r.status.stale ? ' · Unveränderte Neubindung geschützt' : '')));
      area.append(card);
    }
    if (blocked.length) throw new Error('Zuerst abwählen · ' + blocked.join(', '));
    area.append(node('p','Nur deutsche Texte und Übersetzungshinweise werden kopiert. Glossar vorab auf private Angaben prüfen.'));
    const line = node('div',undefined,'tr-line');
    const size = node('input'), glossary = node('textarea');
    size.id='tr-size'; size.type='number'; size.min=1; size.max=150;
    const everyShort = keys.every(k => ['name','category'].includes(draft.rows[k].de.kind));
    size.value = keys.some(k => k.endsWith('.info')) ? 15 :
      keys.some(k => k.startsWith('ui.help.')) ? 30 : everyShort ? 100 : 50;
    area.append(node('p','Richtwerte je Auftrag · 15 Infotexte, 30 Hilfetexte, 50 UI-Texte oder 100 kurze Namen. Maximal 150, bei langen Texten automatisch weniger.'));
    glossary.id='tr-glossary'; glossary.rows=2;
    for (const [label,control] of [['Texte je Gruppe',size],['Glossar (optional)',glossary]]) {
      const wrap = node('label',label);
      wrap.append(control); line.append(wrap);
    }
    const build = button('Bestätigen und aufteilen',async () => {
      if (!size.value || !size.checkValidity()) return fieldError(size,'Ganze Zahl zwischen 1 und 150 eingeben.');
      if (pendingPlan) await release();
      pendingPlan = crypto.randomUUID().replaceAll('-', '');
      try {
        const result = await send('plan',{...binding(),batch:pendingPlan,keys,size:Number(size.value),
          include_reviewed:field('reviewed').checked,glossary:glossary.value || null});
        if (result.batch !== pendingPlan) throw new Error('Falsche Auftragskennung.');
        exchange(result);
        pendingPlan = null;
      } catch (error) {
        // Keep the handle if cancellation also fails, for retry, reopen or pagehide.
        await release();
        throw error;
      }
    },glossary);
    build.className='primary';
    line.append(build);
    area.append(line);
  });

  function exchange(result) {
    const pendingText = field('reply')?.value || '';
    const union = Object.values(result.groups).flat();
    if (new Set(union).size !== marks.size || union.length !== marks.size || union.some(k => !marks.has(k))) {
      throw new Error('Auswahl stimmt nicht mit den Gruppen überein.');
    }
    session = result;
    field('heading').textContent = 'Manueller Austausch · ' + draft.locale + ' · ' + marks.size + ' Texte';
    const area = field('input'), prompt = node('textarea'), reply = node('textarea');
    const line = node('div',undefined,'tr-line'), group = node('select');
    const jobs = result.order;
    group.id='tr-group';
    prompt.readOnly=true; prompt.rows=4;
    prompt.setAttribute('aria-label','Auftrag');
    reply.value = pendingText;
    reply.id='tr-reply'; reply.rows=5; reply.spellcheck=false;
    const label = node('label','Aktive Gruppe'), returns = node('label','Antworten einfügen · je ein JSON-Objekt, getrennt durch eine eigene Zeile mit ---');
    label.append(group); returns.append(reply);
    const pending = node('strong');
    const activeKeys = node('p',undefined,'muted');
    const copy = button('Auftrag kopieren',async () => {
      try { await navigator.clipboard.writeText(prompt.value); report('Auftrag kopiert.'); }
      catch { prompt.select(); focusAfter = prompt; report('Kopieren gesperrt. Markierten Auftrag mit Strg+C kopieren.',true); }
    });
    const split = button('Kleiner aufteilen',async () => {
      if (!confirm('Nur diese Gruppe mit neuen Kennungen anfordern? Alte Antworten dafür sind ungültig.')) return;
      exchange(await call('split',{batch:session.batch,job:group.value}));
    });
    const more = button('Nächste Gruppen',async () => exchange(await call('wave',{batch:session.batch})));
    group.onchange = () => {
      prompt.value = session.prompts[group.value] || '';
      activeKeys.textContent = result.groups[group.value]?.join(' · ') || '';
    };
    function refresh() {
      const active = jobs.filter(id => session.prompts[id] && !views.has(id));
      pending.textContent = views.size + ' / ' + jobs.length + ' geprüft';
      group.replaceChildren(...active.map(id => new Option((jobs.indexOf(id)+1) + ' · ' + result.groups[id].length + ' Texte · ' + result.groups[id][0], id)));
      group.onchange();
      more.hidden = !!active.length || views.size === jobs.length;
      label.hidden = prompt.hidden = copy.hidden = split.hidden = !active.length;
    }
    const submit = button('Antworten prüfen',async () => {
      clearError(reply);
      const failures = [], errors = [];
      const originals = reply.value.split(/\r?\n---\r?\n/);
      let received = 0;
      for (const raw of originals) {
        report('Prüfe Antwort ' + (++received) + ' von ' + originals.length + ' …');
        try {
          const job = JSON.parse(raw)?.job;
          if (!Object.hasOwn(session.prompts,job) || views.has(job)) throw new Error('Falsche, doppelte oder ersetzte Auftragskennung.');
          const body = {batch:session.batch,job,raw};
          if (bytes(body).length > limit) {
            group.value = job;
            throw new Error('Gruppe ' + (jobs.indexOf(job)+1) + ' zu groß. Kleiner aufteilen und neu anfordern.');
          }
          views.set(job,await call('stage',body));
        } catch (error) {
          failures.push(raw);
          errors.push(error instanceof SyntaxError ? 'Ungültiges JSON.' : error.message);
        }
      }
      reply.value = failures.join('\n---\n');
      refresh(); review();
      if (errors.length && failures.length) {
        try {
          const id = JSON.parse(failures[0]).job;
          if (Object.hasOwn(session.prompts,id) && !views.has(id)) { group.value = id; group.onchange(); }
        } catch { /* Keep malformed input for repair. */ }
      }
      if (errors.length) throw new Error(errors.join('\n'));
      report('Gültige Antworten im Tab vorgemerkt. Noch nichts gespeichert.');
      if (!more.hidden) focusAfter=more;
      else if (!copy.hidden) focusAfter=group;
    },reply);
    submit.className='primary';
    area.replaceChildren(line,activeKeys,prompt,returns,submit);
    line.append(label,copy,split,pending,more);
    refresh();
    focusAfter = group;
  }

  function comparison(key,row) {
    const table = node('table'), header = node('tr');
    for (const name of ['Form', 'Öffentlich', 'Eigene Änderung', 'Vorschlag · ' + origin[row.proposed_origin], 'Ergebnis']) header.append(node('th', name));
    table.append(header);
    const values = [draft.public[key]?.text, change(draft,key)?.local.text, row.suggestion, row.after.text].map(variants);
    for (const form of new Set(values.flatMap(item => Object.keys(item)))) {
      const tr = node('tr');
      const changed = row.changed_forms.includes(form);
      tr.append(node('td', (form || 'Text') + (changed ? ' · geändert' : ' · gleich')));
      values.forEach((value, i) => tr.append(node('td', value[form] ?? '—', changed && i === 3 ? 'changed tr-text' : 'tr-text')));
      table.append(tr);
    }
    return table;
  }

  function review() {
    const area = field('preview');
    const entries = [...views.values()].flatMap(view => Object.entries(view.changes).map(([k,r]) => [k,r,view]));
    if (!entries.length) return;
    const bar = node('div',undefined,'tr-line tr-bulk'), progress = node('strong');
    area.replaceChildren(bar);
    function ready() {
      const open = entries.filter(([k,r]) => !choices.has(k) ||
        (r.protected && choices.get(k) && !choices.get(k).confirm));
      progress.textContent = open.length + ' von ' + entries.length + ' offen';
      field('save').hidden = false;
      field('save').disabled = !!(uncertain || edits.size || open.length ||
        (session && entries.length !== marks.size));
      accept.disabled = reject.disabled = !!edits.size;
      revise.hidden = !edits.size;
    }
    function bulk(yes) {
      for (const [k,r] of entries) {
        if (!yes) choices.set(k,null);
        else if (!r.protected && !choices.get(k)) choices.set(k,{confirm:false,review:false});
      }
      review();
    }
    const accept = button('Alle annehmen',() => bulk(true));
    const reject = button('Alle verwerfen',() => bulk(false));
    const revise = button('Korrekturen erneut prüfen',async () => {
      for (const [job,view] of views) {
        const keys = Object.keys(view.changes);
        if (!keys.some(k => edits.has(k))) continue;
        const values = Object.fromEntries(keys.map(k => [k, edits.get(k) ?? view.changes[k].after.text]));
        const body = {job,preview:view.preview,edits:values};
        try {
          const fresh = session ? await send('correct',{...body,batch:session.batch}) : await send('revise',body);
          views.set(job,fresh);
          keys.forEach(k => edits.delete(k));
        } catch (error) {
          const key = keys.find(k => edits.has(k) && error.message.includes(k)) || keys.find(k => edits.has(k));
          reviewPage = Math.floor(entries.findIndex(([k]) => k === key)/40);
          review();
          const input = [...area.querySelectorAll('textarea')].find(t => t.dataset.key === key);
          fieldError(input,'Korrektur prüfen · ' + key,error.message);
          return;
        }
      }
      review();
    });
    bar.append(progress,accept,reject,revise);
    const pager = node('div',undefined,'tr-line');
    pages(pager,entries.length,reviewPage,n => { reviewPage=n; review(); });
    area.append(pager);
    for (const [key,row] of entries.slice(reviewPage*40,reviewPage*40+40)) {
      const card = node('article');
      card.append(node('h3',display(row.de.text),'tr-text'),node('code',key),
        node('p',describe(row.de),'muted tr-text'),comparison(key,row));
      const correction = node('details');
      correction.append(node('summary','Korrigieren'));
      correction.open = edits.has(key);
      const line = node('div',undefined,'tr-line'), outcome = node('strong');
      const action = node('select');
      action.setAttribute('aria-label','Entscheidung · ' + key);
      action.append(new Option('Entscheiden …',''),new Option('Annehmen','yes'),new Option('Verwerfen','no'));
      const check = checkbox('Als geprüft markieren');
      const protect = checkbox(row.changed_forms.length ?
        'Geprüfte Handarbeit ersetzen' : 'Unveränderten Text an die neue Quelle binden','check tr-protect');
      function reflect() {
        const choice = choices.get(key);
        action.disabled = edits.has(key);
        action.value = choice ? 'yes' : choice === null ? 'no' : '';
        check.wrap.hidden = !choice;
        protect.wrap.hidden = !row.protected || !choice;
        check.box.checked = !!choice?.review;
        protect.box.checked = !!choice?.confirm;
        const result = origin[row.after.origin] + ' · ' +
          (choice?.review || !row.resulting_status.unchecked ? 'Geprüft' : 'Ungeprüft');
        outcome.textContent = edits.has(key) ? 'Korrektur erneut prüfen' : choice === null ?
          'Bleibt · ' + status(row) : status(row) + ' → ' + result +
          (row.protected && !choice?.confirm ? ' · Geschützt' : '') +
          (row.resulting_status.image ? ' · Bild · ' + artwork(row.resulting_status) : '');
      }
      action.onchange = () => {
        if (!action.value) choices.delete(key);
        else choices.set(key,action.value === 'yes' ? {confirm:false,review:false} : null);
        reflect(); ready();
      };
      check.box.onchange = protect.box.onchange = () => {
        choices.set(key,{confirm:protect.box.checked,review:check.box.checked});
        reflect(); ready();
      };
      const read = inputs(correction,'Korrektur',row.de,edits.get(key) ?? row.after.text,() => {
        edits.set(key,read());
        if (manual && draft.locale==='en' && pairKey(key)) {
          manual.input.value=read();
          remember(key,draft.rows[key],read());
        }
        choices.delete(key);
        reflect(); ready();
      });
      for (const input of correction.querySelectorAll('textarea')) input.dataset.key = key;
      if (archive?.locale === draft.locale && archive.texts.has(key))
        correction.append(button('Frühere Eingabe einsetzen',() => {
          edits.set(key,archive.texts.get(key)); choices.delete(key); review();
        }));
      reflect();
      line.append(outcome,action,check.wrap,protect.wrap);
      card.append(correction,line);
      area.append(card);
    }
    ready();
    focusAfter = edits.size ? revise : accept;
    area.scrollIntoView({block:'start'});
  }

  field('save').onclick = run(async () => {
    if (uncertain || field('save').disabled) return;
    const answers = {};
    for (const [job,view] of views) {
      answers[job] = {preview:view.preview,choices:Object.fromEntries(Object.keys(view.changes).map(k => [k,choices.get(k)]))};
    }
    const accepted = [...choices.values()].filter(Boolean).length;
    report('Prüfe vollständigen Sprachstand …');
    try {
      const result = session ? await send('finish',{batch:session.batch,answers}) :
        await call('apply',{job:manual.job,...answers[manual.job]});
      // A batch never owns pending edits. They were entered after selection.
      if (!session && draft.locale==='en' && choices.get(manual.key)) pending.delete(manual.key);
      showDraft(result);
      report(accepted + ' angenommen · ' + (result.private ? 'Privater Entwurf gelesen.' : 'Öffentliche Fassung unverändert.'));
      focusAfter = field('search');
    } catch (error) {
      uncertain = field('content').inert = field('save').disabled = true;
      report('Speichern nicht bestätigt. Zum Vergleich neu öffnen. ' + error.message,true);
      focusAfter = field('open');
    }
  });
})();
