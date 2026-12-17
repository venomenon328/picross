// PE01: exercise the shipped handlers and requests. Browser layout is checked separately.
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
    classList:{add:noop, remove:noop, toggle:noop}, setAttribute:noop, removeAttribute:noop,
    addEventListener(type, fn) { this['on'+type] = fn; },
    add:noop, append(child) { if (child?.id?.startsWith('row-')) elements.set(child.id, child); },
    replaceChildren:noop, reset:noop, scrollIntoView:noop,
    focus() { document.activeElement = this; },
    querySelector:() => null, querySelectorAll:() => [],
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
let accept = false, prompts = 0, snapshot = 0, fail = '', job, resolvePrompt;
const calls = [], requests = [];
const entries = ['01','02'].map(id => ({id, name:'Segel '+id, category_id:'sea', visible:true}));
async function fetch(url, options) {
  const route = url.slice('/api/pe/v1/'.length);
  const body = options.body && JSON.parse(options.body);
  calls.push(route);
  if (route === fail) throw Error('offline');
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
      return start({id:body.id,plan:'checked',files:[],kind:'metadata',after:[]});
    case 'discard': return ok({discarded:true});
    case 'translations/list': return ok({locales:[]});
    case 'notes/list': return start({rows:[]});
    case 'prompt': return new Promise(resolve => { resolvePrompt = () => resolve(ok({text:'obsolete'})); });
    default: throw Error(route);
  }
}
const context = vm.createContext({
  document, fetch, window:{addEventListener:noop}, location:{hash:''},
  history:{replaceState:noop}, sessionStorage:{getItem:noop}, setTimeout:setImmediate,
  ResizeObserver:class { observe() {} }, Option:class {},
  URL:{createObjectURL:() => 'blob:test', revokeObjectURL:noop},
  confirm() { prompts++; return accept; },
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
