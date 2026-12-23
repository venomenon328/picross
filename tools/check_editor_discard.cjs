// PE01 and UX-PE-BESTAND: exercise the shipped handlers and requests. Browser layout is checked separately.
'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const noop = () => {};
const elements = new Map();
function element(id) {
  return {
    id, value:'', dataset:{}, style:{}, children:[], hidden:true, scrollTop:0, clientHeight:300,
    select:noop, checkValidity:() => true, classList:{add:noop, remove:noop, toggle:noop}, setAttribute:noop, removeAttribute:noop,
    addEventListener(type, fn) { this['on'+type] = fn; },
    parentElement:{}, add:noop, append(...items) {
      this.children.push(...items);
      for (const child of items) if (child?.id?.startsWith('row-')) elements.set(child.id, child);
    },
    replaceChildren(...items) { this.children = items; },
    decode:noop, reset:noop, scrollIntoView:noop, remove:noop, closest:() => null, after:noop,
    focus() { document.activeElement = this; },
    querySelector(selector) { return this.querySelectorAll(selector)[0]; },
    contains(item) { return item === this || this.children.some(c => c?.contains?.(item)); },
    querySelectorAll(selector) {
      if (selector === '[data-unsaved]') return this.children.flatMap(child =>
        child?.dataset?.unsaved ? [child] : child?.querySelectorAll?.(selector) || []);
      return this.children.filter(child => child.id === selector);
    },
    getContext:() => ({fillRect:noop, beginPath:noop, moveTo:noop, lineTo:noop, stroke:noop}),
  };
}
function get(id) {
  if (!elements.has(id)) elements.set(id, element(id));
  return elements.get(id);
}
const document = {
  body:element(), documentElement:element(), getElementById:get, createElement:element,
  createTextNode:noop, querySelector:element, querySelectorAll:() => ['check','apply'].map(get),
};
let plannedFiles = [], conflict = false, promptBody;
let savedText, replaceDraft, planHandle, cancelled;
let key = 'ui.options.back', finishOK = false;
let reconcile = {}, published;
let accept = false, prompts = 0, snapshot = 0, fail = '', job, resolvePrompt;
const calls = [], requests = [];
const entries = ['01','02'].map(id => ({id, name:'Segel '+id, category_id:'sea', visible:true}));
async function fetch(url, options) {
  const route = url.slice('/api/pe/v1/'.length);
  const body = typeof options.body === 'string' && JSON.parse(options.body);
  calls.push(route);
  if (route === fail || (route === 'translations/cancel' && fail === 'translations/plan')) {
    if (route === 'translations/plan') planHandle = body.batch;
    throw Error('offline');
  }
  const ok = data => ({ok:true, json:() => data});
  function start(result) {
    job = {id:'job', state:'done', result};
    return ok({job:job.id});
  }
  switch (route) {
    case 'settings': return ok({theme:'light'});
    case 'status': return ok({job});
    case 'catalog': return ok({snapshot:++snapshot, entries, categories:[{id:'sea',name:'Meer'}]});
    case 'detail': return start({snapshot:body.snapshot, pictures:{reveal:[],background:[],paper:'paper'},
      raster:{text:'0',width:1,height:1,palette:[]},
      detail:{id:body.id, metadata:entries.find(e => e.id === body.id), runtime:{background:{status:'none'}}}});
    case 'image/paper': return {ok:true, blob:noop};
    case 'plan':
      requests.push(body);
      return start({id:body.id,plan:'checked',files:plannedFiles,kind:'metadata',after:[]});
    case 'discard': return ok({discarded:true});
    case 'translations/plan':
      planHandle = body.batch;
      return ok({batch:body.batch, order:['job'], groups:{job:[key]}, prompts:{job:'prompt'}});
    case 'translations/cancel':
      cancelled = body.id;
      return ok({cancelled:true});
    case 'translations/group': return ok({job:'job',prompt:'German'});
    case 'translations/direct':
    case 'translations/stage': {
      const row = {de:{text:'Zurück',variables:[]},status:{missing:true},changed_forms:[''],
        suggestion:'Back',after:{text:'Back',origin:'manual'},resulting_status:{unchecked:true}};
      return ok({job:'job',preview:'preview',changes:{[body.key || key]:row}});
    }
    case 'translations/apply':
    case 'translations/finish':
      if (finishOK && route === 'translations/finish') {
        savedText = 'Back';
        return fetch('/api/pe/v1/translations/open', {});
      }
      if (replaceDraft) savedText = 'Back';
      throw Error('offline');
    case 'translations/open': {
      const rows = {};
      for (let i=0; i<42; i++) rows['puzzle.pz-'+i+'.name'] = {
        de:{kind:'name',text:'Fuchs '+i,variables:[]},status:{missing:true}};
      rows['puzzle.pz-0.info'] = {de:{kind:'info',text:'Fuchs',variables:[]},status:{missing_source:true}};
      rows['puzzle.pz-1.info'] = rows['puzzle.pz-0.info'];
      rows['ui.options.back'] = {de:{kind:'ui',text:'Zurück',variables:[]},status:{missing:true}};
      if (savedText) rows[key].target = {text:savedText,origin:'manual'};
      return ok({locale:'en',forms:['one','other'],rows,retired:[],public:{},revision:savedText ? 'new' : 'base',
        reconcile,counts:{local:0,conflict:0,unresolved:0},legacy:false,settle:false});
    }
    case 'translations/overview': return ok({managed:true,languages:[
      {locale:'fr-FR',installed:false,total:45,translated:0,text_ready:0,missing:45,stale:0,unchecked:0,missing_source:0,own:0},
      {locale:'en',installed:true,total:45,translated:42,text_ready:42,missing:3,stale:0,unchecked:0,missing_source:0,own:2}
    ]});
    case 'translations/implementation':
      return ok({main:'0123456789',preview:'digest',ready:1,total:2,files:{'content/i18n/en.json':'hash'},
        changes:Object.fromEntries(body.keys.map(k => [k,{before:'Alt',after:'Neu'}]))});
    case 'translations/implement':
      published = body;
      return ok({pr:7,head:'head'});
    case 'translations/list': return ok({locales:['en']});
    case 'notes/list': return start({rows:entries});
    case 'notes/preview': return start({plan:'checked',revision:'current'});
    case 'notes/open':
      return start({context:{id:body.id, image:{file:'test.png'}}, asset:'paper'});
    case 'apply':
      if (conflict) return start({status:'conflict', id:body.id});
      return start({status:plannedFiles.length ? 'updated' : 'noop', files:plannedFiles, catalog:{snapshot}});
    case 'upload/background/png':
    case 'upload/reveal/png': {
      const file = options.body;
      if (file.name === 'small.png') return {ok:false, json:() => ({error:'too small'})};
      return start({upload:file.name, asset:file.name, bytes:file.size});
    }
    case 'prompt':
      if (body.plan) { promptBody = body; return ok({text:'bound'}); }
      return new Promise(resolve => { resolvePrompt = () => resolve(ok({text:'obsolete'})); });
    default:
      if (route.startsWith('image/')) return {ok:true, blob:() => route.slice(6)};
      throw Error(route);
  }
}
const context = vm.createContext({
  document, fetch, TextEncoder, crypto:require('node:crypto').webcrypto, window:{addEventListener:noop}, location:{hash:''},
  history:{replaceState:noop}, sessionStorage:{getItem:noop}, setTimeout:setImmediate,
  ResizeObserver:class { observe() {} }, Option:class {},
  URL:{createObjectURL:asset => 'blob:'+asset, revokeObjectURL:noop},
  confirm(question) { context.question = question; prompts++; return accept; },
});
for (const file of ['app.js','translations.js','notes.js']) {
  const source = fs.readFileSync(path.join(__dirname,'puzzle_editor','ui',file),'utf8');
  vm.runInContext(source, context, {filename:file});
}

require('node:test')('discard reloads the local detail before another plan', async () => {
  await new Promise(setImmediate); // initial catalog
  const click = id => get(id).onclick();
  async function check() {
    get('form').onsubmit({preventDefault:noop});
    await new Promise(setImmediate); // allow the job poll to start
    await new Promise(setImmediate);
  }
  await vm.runInContext("perform(() => select('01'))", context);
  for (const [toggle,panel] of [['notes-toggle','notes'],['workspace','translations']]) {
    get('name').value = 'Vor Plan';
    get('form').oninput({target:get('name')});
    calls.length = prompts = 0;
    await click(toggle);
    assert.equal(get(panel).hidden, false);
    await click(toggle);
    assert.equal(prompts, 0);
    assert(!calls.includes('detail') && !calls.includes('discard'));
    await check();
    assert.equal(requests.at(-1).metadata.name, 'Vor Plan');
    accept = false;
    calls.length = 0;
    await click(toggle);
    assert.equal(prompts, 1);
    assert.equal(get(panel).hidden, true);
    assert.equal(get('preview').hidden, false);
    assert.equal(get('name').value, 'Vor Plan');
    assert.deepEqual(calls, []);

    accept = true;
    const old = snapshot;
    await click(toggle);
    assert.equal(prompts, 2);
    assert.equal(get(panel).hidden, false);
    await click(toggle);
    await check();
    assert.equal(requests.at(-1).metadata, null, toggle+' reintroduced the discarded name');
    assert.equal(requests.at(-1).id, '01');
    assert.equal(requests.at(-1).snapshot, old+1);
    assert.equal(get('name').value, 'Segel 01');
    await click('cancel-plan');
  }
  const late = click('ai-build');
  get('name').value = 'Discard';
  await check();
  calls.length = 0;
  fail = 'catalog';
  await click('workspace');
  assert.equal(document.activeElement, get('retry-read'));
  assert(get('check').disabled && get('apply').disabled && get('preview').hidden);
  assert.notEqual(get('dirty').textContent, 'Gespeichert');
  await check();
  await click('apply');
  assert.deepEqual(calls, ['discard','catalog']);
  fail = '';
  await click('retry-read');
  assert.equal(calls.filter(r => r === 'discard').length, 1);
  get('visible').checked = false;
  await check();
  assert.deepEqual(requests.at(-1).metadata, {visible:false});
  await click('row-02');
  resolvePrompt();
  await late;
  assert.equal(get('name').value, 'Segel 02');
  assert(get('ai-text').hidden);
});

const test = require('node:test');
const run = source => vm.runInContext(source, context);
const click = id => get(id).onclick();

test('exact ID, nearest remaining row and hidden notes use separate identities', async () => {
  get('search').value = '01';
  get('search').oninput();
  assert.equal(get('count').textContent, '1 / 2');
  await click('row-01');
  get('search').value = '';
  get('visibility').value = 'shown';
  get('visibility').onchange();
  entries[0].visible = false;
  await run('perform(() => leave("01", true))');
  assert.equal(get('outside').hidden, false);
  assert.equal(document.activeElement, get('list'));
  assert.equal(run('focusId'), '02');
  await click('notes-toggle');
  assert.match(get('n-context').textContent, /01/);
  get('n-text').value = 'Entwurf';
  get('n-form').oninput();
  accept = false;
  await click('workspace');
  assert.equal(get('notes').hidden, false);
  assert.equal(get('n-text').value, 'Entwurf');
  accept = true;
  await click('notes-toggle');
  get('search').value = '01';
  get('search').oninput();
  await run('perform(() => leave("01", true))');
  assert.equal(document.activeElement, get('search'));
});

test('palette edits invalidate plans and prompts, conflicts retain the draft', async () => {
  await run('perform(() => select("02"))');
  run(`current.raster = {text:'1 2 0', width:3, height:1, palette:[{id:1,color:'000000'},{id:2,color:'ffffff'}]};
       current.record_sha256='record'; current.definition_sha256='definition'; resetPalette()`);
  const check = () => get('form').onsubmit({preventDefault:noop});
  const rows = () => get('palette').children;
  get('raster').value = '1 2 0';
  const hex = rows()[0].children[1];
  hex.value = '#1122AA';
  hex.oninput();
  await check();
  assert.deepEqual(requests.at(-1).colors, ['#1122aa','#ffffff']);
  assert.equal(requests.at(-1).record_sha256, 'record');
  await click('ai-build');
  assert.equal(promptBody.plan, 'checked');
  assert.equal(promptBody.puzzle.palette[0].color, '1122aa');
  await click('add-color');
  assert.equal(run('plan'), null);
  assert(get('ai-text').hidden);
  const old = requests.length;
  await check();
  assert.equal(requests.length, old);
  get('raster').value = '3 2 1';
  await check();
  assert.deepEqual(requests.at(-1).matrix, [[3,2,1]]);
  const row = rows()[1].children;
  row[4].onclick();
  assert.equal(rows().length, 3);
  row[3].value = '1';
  row[4].onclick();
  assert.equal(get('raster').value, '2 1 1');
  assert.equal(run('plan'), null);
  await check();
  assert.deepEqual(requests.at(-1).matrix, [[2,1,1]]);
  conflict = true;
  await click('apply');
  conflict = false;
  assert.equal(get('raster').value, '2 1 1');
  assert.equal(run('plan'), null);
  await check();
  accept = false;
  await click('cancel-plan');
  assert.equal(run('plan.plan'), 'checked');
  accept = true;
  await click('cancel-plan');
  assert.equal(run('paletteEdited'), false);
  assert.equal(get('raster').value, '0');
});

test('plan rows follow exact writer files and background modes', () => {
  function rows(files, reveal='art/a.png', status='selected') {
    const before = {reveal:'art/a.png',background:{status:'selected',asset:{file:'art/b.png'}}};
    const after = {reveal,background:{status,asset:status==='selected' ? before.background.asset : null}};
    context.result = {plan:'checked',kind:'images',before,after,files};
    run('preview(result)');
    return get('plan-summary').children.at(-1).children.slice(1).map(tr => tr.children[0].textContent);
  }
  assert.deepEqual(rows(['game/art/a.png']), ['Abschlussbild']);
  assert.deepEqual(rows(['game/art/b.png']), ['Hintergrund']);
  assert.deepEqual(rows(['game/elsewhere/a.png','game/art/a-ui100.png']), []);
  assert.deepEqual(rows(['game/art/a.svg'], 'art/a.svg'), ['Abschlussbild']);
  assert.deepEqual(rows(['game/art/a.png','game/art/b.png']), ['Abschlussbild','Hintergrund']);
  assert.deepEqual(rows([], 'art/a.png','none'), ['Hintergrund']);
  assert.deepEqual(rows([]), []);
});

test('rejected file stays clean, noop clears notices, uncertain apply only retries reads', async () => {
  await run('perform(() => select("02"))');
  const field = get('reveal-file');
  field.type = 'file';
  field.files = [{name:'small.png',size:24}];
  get('form').oninput({target:field});
  get('form').onchange({target:field});
  await field.onchange();
  assert.equal(run('dirty'), false);
  assert.equal(document.activeElement, field);
  get('reveal-info').textContent = get('background-info').textContent = 'Import';
  await get('form').onsubmit({preventDefault:noop});
  await click('apply');
  assert.match(get('status').textContent, /Unverändert/);
  for (const kind of ['reveal','background']) assert.equal(get(kind+'-info').textContent, '');
  plannedFiles = ['content/puzzles/02.json'];
  await get('form').onsubmit({preventDefault:noop});
  calls.length = 0;
  await click('apply');
  assert.match(get('status').textContent, /Lokal/);
  assert.deepEqual(calls.filter(route => ['apply','catalog','detail'].includes(route)), ['apply','catalog','detail']);
  assert.equal(get('identity').textContent, '02');
  await get('form').onsubmit({preventDefault:noop});
  calls.length = 0;
  fail = 'apply';
  await click('apply');
  assert.equal(document.activeElement, get('retry-read'));
  fail = '';
  await click('retry-read');
  assert.equal(calls.filter(route => route === 'apply').length,1);
  assert.match(get('status').textContent, /prüfen/);
});

async function importFile(kind, name) {
  const field = get(kind+'-file');
  field.files = [{name, size:100}];
  await field.onchange();
}
const submit = () => get('form').onsubmit({preventDefault:noop});

test('replacement reactivates the displayed background until deselected again', async () => {
  await run('perform(() => select("02"))');
  const field = get('background');
  await importFile('background','A.png');
  async function deselect() {
    field.value = 'none';
    await run('backgroundPreview()');
    assert.match(get('background-note').textContent, /abgewählt/);
  }
  await deselect();
  await importFile('background','B.png');
  await submit();
  assert.equal(field.value,'selected');
  assert.equal(get('composition-background').children[0].src,'blob:B.png');
  assert.match(get('background-info').textContent,/B\.png/);
  assert.equal(requests.at(-1).background.upload,'B.png');
  assert.doesNotMatch(get('background-note').textContent,/abgewählt/);
  await deselect();
  await submit();
  assert.equal(requests.at(-1).background,null);
});

for (const kind of ['reveal','background']) test(kind+' blocks an unseen replacement until a fresh preview', async () => {
  await run('perform(() => select("02"))');
  get('name').value = 'Entwurf';
  await importFile(kind,'A.png');
  await importFile(kind,'small.png');
  await submit();
  assert.equal(requests.at(-1)[kind].upload,'A.png');
  const count = requests.length;
  fail = 'image/C.png';
  try { await importFile(kind,'C.png'); } finally { fail = ''; }
  await submit();
  assert.equal(requests.length,count);
  assert(get('preview').hidden && get('check').disabled);
  assert.doesNotMatch(get(kind+'-info').textContent,/A\.png/);
  if (kind === 'reveal') assert(get('composition-reveal').hidden);
  else assert.equal(get('composition-background').children.length,0);
  await importFile(kind,'C.png');
  assert(!get('check').disabled);
  await submit();
  assert.equal(requests.at(-1)[kind].upload,'C.png');
  assert.equal(requests.at(-1).metadata.name,'Entwurf');
});

test('blocked prefix, waiting suffix and journal-specific confirmation', async () => {
  context.stock = {base:'abcdefg',applied:1,entries:Array.from({length:5}, (_,i) => ({summary:String(i)}))};
  run('renderStock(stock); controls(false)');
  const states = get('stock-entries').children.map(li => li.children[0].textContent);
  assert.equal(states.filter(text => text.includes('Blockiert')).length,1);
  assert.equal(states.filter(text => text.includes('Wartet')).length,3);
  assert.equal(get('maintenance-main').inert,true);
  context.stock.publication = {step:'ci',pr:42};
  run('renderStock(stock); controls(false)');
  accept = false;
  await click('stock-publish');
  assert.match(context.question,/PR #42.*CI.*ungeklärt/);
  assert.doesNotMatch(context.question,/legt einen PR an/);
  assert.doesNotMatch(run('publicationStatus({step:"pr"})'), /PR #/);
  assert.match(run('publicationStatus({step:"merged"})'), /Merge bestätigt/);
});

test('localization keeps exceptions and off-page marks when filters change', async () => {
  await click('tr-refresh');
  assert.equal(findControl(get('tr-languages'),'Implementieren').disabled,true);
  assert.equal(findControl(get('tr-languages'),'Implementierung aktualisieren').disabled,false);
  get('tr-retired').querySelector = () => element();
  get('tr-area').value = 'puzzle.name';
  await click('tr-open');
  assert.equal(get('tr-rows').children.length,40);
  await click('tr-all');
  const box = get('tr-rows').children[0].children[0].children[0];
  box.checked = false;
  box.onchange();
  get('tr-area').value = 'nav';
  get('tr-filters').onchange({target:get('tr-area')});
  await click('tr-all');
  assert.equal(get('tr-total').textContent,'1 sichtbar · 41 verdeckt · 42 gesamt');
  await click('tr-show');
  assert.equal(get('tr-total').textContent,'42 sichtbar · 0 verdeckt · 42 gesamt');
  await click('tr-show');
  get('tr-area').value = 'nav';
  get('tr-filters').onchange({target:get('tr-area')});
  await click('tr-none');
  get('tr-area').value = 'puzzle.name';
  get('tr-filters').onchange({target:get('tr-area')});
  assert.equal(get('tr-total').textContent,'41 sichtbar · 0 verdeckt · 41 gesamt');
  assert.equal(get('tr-rows').children[0].children[0].children[0].checked,false);
});

test('only chosen changes reach the preview, and another choice discards it', async () => {
  const entry = blocked => ({status:'local',public:null,baseline:null,blocked,pr:blocked && 7,
    local:{origin:'manual',review:'r',text:{one:'Eins',other:'Viele'}}});
  reconcile = {'ui.a':entry(null),'ui.b':entry(null),'ui.c':entry('published'),'ui.d':entry('stale')};
  const area = get('tr-implementation'), find = name => findControl(area,name);
  const boxes = () => area.children[4].children.map(card => card.children[0].children[0]);
  const count = route => calls.filter(r => r === 'translations/'+route).length;
  try {
    await findControl(get('tr-languages'),'Implementierung aktualisieren').onclick();
    assert.deepEqual(boxes().map(b => [!!b.checked,b.disabled]),[[false,false],[false,false],[false,true],[false,true]]);
    assert.ok(find('im PR #7') && find('Übersetzung veraltet'));
    assert.match(area.children[4].children[0].children[2].textContent,/one · Eins\nother · Viele/);
    const compare = find('Auswahl mit main vergleichen'), before = count('implementation');
    assert.equal(compare.disabled,true);
    await compare.onclick();
    assert.equal(count('implementation'),before);
    await find('Alle auswählen').onclick();
    assert.equal(boxes().filter(b => b.checked).length,2);
    await compare.onclick();
    assert.ok(find('Entwurfs-PR auf GitHub erstellen'));
    boxes()[1].checked = false;
    boxes()[1].onchange();
    assert.equal(find('Entwurfs-PR auf GitHub erstellen'),undefined);
    await compare.onclick();
    accept = true;
    await find('Entwurfs-PR auf GitHub erstellen').onclick();
    assert.deepEqual([published.keys,published.preview],[['ui.a'],'digest']);
    assert.ok(find('PR #7 erstellt · Integration offen'));
  } finally { reconcile = {}; }
  context.report = {en:{status:'settled',cleared:1,integrated:1,local:2,conflict:0,unresolved:0,open:[],released:[]},
    'fr-FR':{status:'error',error:'gesperrt'}};
  run('translationReport(report)');
  const lines = get('stock-translations').children[1].children.map(li => li.textContent);
  assert.equal(lines[0],'en · 1 erledigt · 1 integriert · 2 lokal behalten');
  assert.match(lines[1],/^fr-FR · Fehler .*gesperrt$/);
});

function findControl(root, name) {
  if (root.textContent === name || root.id === name) return root;
  for (const child of root.children || []) {
    const found = findControl(child, name);
    if (found) return found;
  }
}
const input = name => findControl(get('tr-input'), name);

async function openNavigation() {
  accept = true;
  get('tr-area').value = 'nav';
  get('tr-local').value = 'en';
  get('tr-retired').querySelector = () => element();
  get('tr-archive').querySelector = () => get('comparison');
  await click('tr-open');
}

test('paired name and localization share one open value while missing info stays locked', async () => {
  await openNavigation();
  get('tr-area').value = 'puzzle.name';
  get('tr-filters').onchange({target:get('tr-area')});
  await context.window.attachEnglish('pz-0');
  const pair = () => findControl(get('english'),'en-name');
  assert.equal(findControl(get('english'),'en-info').readOnly,true);
  pair().value = 'Cloud whale';
  pair().oninput();
  assert.ok(context.window.detachEnglish());
  const area = get('tr-input'), original = area.querySelector;
  area.querySelector = selector => selector === 'textarea' ? input('label').children[0] : original.call(area,selector);
  try {
    await findControl(get('tr-rows'),'Bearbeiten').onclick();
  } finally { area.querySelector = original; }
  const field = input('label').children[0];
  assert.equal(field.value,'Cloud whale');
  field.value = 'Sky whale';
  field.oninput();
  await context.window.attachEnglish('pz-0');
  assert.equal(pair().value,'Sky whale');
  pair().value = 'Whale';
  pair().oninput();
  assert.equal(field.value,'Whale');
  assert.ok(context.window.detachEnglish());
  await click('tr-cancel');
  assert.equal(context.window.pendingEnglish().length,0);
});

test('successful batch preserves newer paired input and an unrelated name across switches', async () => {
  key = 'puzzle.pz-0.name';
  await openNavigation();
  get('tr-area').value = 'puzzle.name';
  get('tr-search').value = key;
  get('tr-search').oninput();
  await click('tr-all');
  await click('tr-build');
  await input('Bestätigen und aufteilen').onclick();
  input('tr-reply').value = '{"job":"job"}';
  await input('Antworten prüfen').onclick();
  await findControl(get('tr-preview'),'Alle annehmen').onclick();
  get('translations').hidden = false;
  await click('workspace');
  for (const id of ['pz-0','pz-1']) {
    await context.window.attachEnglish(id);
    const field = findControl(get('english'),'en-name');
    field.value = 'New '+id;
    field.oninput();
    assert.ok(context.window.detachEnglish());
  }
  await click('workspace');
  finishOK = true;
  await click('tr-save');
  finishOK = false;
  assert.equal(savedText,'Back');
  await click('workspace');
  for (const id of ['pz-0','pz-1']) {
    await context.window.attachEnglish(id);
    const field = findControl(get('english'),'en-name');
    assert.equal(field.value,'New '+id);
    assert.equal(field.readOnly,id==='pz-0');
    await findControl(get('english'),id==='pz-0'?'Gespeicherten Text verwenden':'Eingabe verwerfen').onclick();
    assert.equal(findControl(get('english'),'en-name').value,id==='pz-0'?'Back':'');
    assert.ok(context.window.detachEnglish());
  }
  savedText = undefined;
  key = 'ui.options.back';
  get('tr-search').value = '';
});

test('paired correction and unprocessed reply survive a cancelled change and German refresh guard', async () => {
  await openNavigation();
  const ui = context.window, area = get('english');
  await run("perform(() => select('01'))");
  await click('notes-toggle');
  get('pair').open = true;
  await click('n-preview');
  assert.ok(calls.includes('notes/preview'));
  await ui.attachEnglish('pz-0');
  const field = findControl(area,'en-name');
  field.value = 'Original';
  field.oninput();
  for (const [action,id] of [['Vorschau','correction-name'],['KI-Auftrag','reply-name']]) {
    await findControl(area,action).onclick();
    const open = findControl(area,id);
    open.value = 'Keep this';
    open.oninput?.();
    accept = false;
    const before = prompts;
    field.value = 'Edited';
    field.oninput();
    assert.equal(prompts,before+1);
    assert.equal(field.value,'Original');
    await click('n-apply');
    assert.equal(prompts,before+2);
    assert.ok(!calls.includes('notes/apply'));
    assert.match(get('n-message').textContent,/Eingaben erhalten/);
    assert.equal(findControl(area,id),open);
    assert.equal(open.value,'Keep this');
    accept = true;
    field.value = 'Original';
    field.oninput();
    assert.equal(findControl(area,id),undefined);
  }
  assert.ok(ui.detachEnglish());
  await ui.attachEnglish('pz-0');
  await findControl(area,'Eingabe verwerfen').onclick();
  assert.ok(ui.detachEnglish());
  get('pair').open = false;
  await click('notes-toggle');
});

test('lost plan can be cancelled by its original handle', async () => {
  await openNavigation();
  await click('tr-all');
  await click('tr-build');
  fail = 'translations/plan';
  await input('Bestätigen und aufteilen').onclick();
  fail = '';
  await click('tr-cancel');
  assert.match(planHandle, /^[a-f0-9]{32}$/);
  assert.equal(cancelled, planHandle);
});

for (const action of ['apply','finish']) for (const written of [false,true]) {
  test('lost '+action+' locks editing until readback, replacement '+written, async () => {
    replaceDraft = written;
    savedText = undefined;
    await openNavigation();
    if (action === 'finish') {
      await click('tr-all');
      await click('tr-build');
      await input('Bestätigen und aufteilen').onclick();
      input('tr-reply').value = '{"job":"job"}';
      await input('Antworten prüfen').onclick();
    } else {
      await findControl(get('tr-rows'),'Bearbeiten').onclick();
      input('label').children[0].value = 'Back';
      await input('Vorschau erstellen').onclick();
    }
    await findControl(get('tr-preview'),'Alle annehmen').onclick();
    const start = calls.length;
    await click('tr-save');
    fail = 'translations/open';
    await click('tr-cancel');
    await click('tr-build');
    await click('tr-open');
    get('translations').hidden = false;
    await click('workspace');
    await click('workspace');
    await click('tr-save');
    assert.equal(get('tr-content').inert,true);
    assert.match(get('tr-message').textContent,/neu öffnen/);
    assert.ok(calls.slice(start).includes('translations/open'));
    assert.deepEqual(calls.slice(start).filter(r => /\/(plan|direct|apply|finish)$/.test(r)),['translations/'+action]);
    fail = '';
    await click('tr-open');
    assert.equal(get('tr-content').inert,false);
    const card = get('comparison').children[1];
    assert.ok(card.children[2].textContent.endsWith(written ? 'Back' : '—'));
    assert.match(card.children[3].textContent,/Back/);
  });
}
