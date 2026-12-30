'use strict';
// Execute the actual UI against the real loopback service with a tiny DOM stand-in.
// This checks routing/loading/cancellation, not browser rendering or Windows interaction.
const assert = require('node:assert/strict');
const {readFileSync} = require('node:fs');
const {createHash} = require('node:crypto');
const vm = require('node:vm');
const [origin, token, expectedHashesJson, mode = 'late', action] = process.argv.slice(2);
const expectedHashes = JSON.parse(expectedHashesJson);
class Element {
  constructor(tag) { this.tag = tag; this.children = []; this.dataset = {}; this.classList = {toggle(){}}; }
  append(...children) { this.children.push(...children); }
  before() {}
  replaceChildren(...children) { this.children = children; }
  setAttribute() {}
  removeAttribute() {}
  close() { this.open=false; }
  showModal() { this.open=true; }
  focus() {}
  showModal() { this.open=true; }
  select() {}
}
const stored = new Map();
if(mode==='parameters')stored.set('pw-options',JSON.stringify({
  workroot:'E:/Synthetic',merge:false,executors:{1:'ChatGPT',2:'malformed',3:'ChatGPT'}
}));
if(mode==='inbox-resume')stored.set('pw-options',JSON.stringify({
  executors:{1:'ChatGPT',2:'ChatGPT'}
}));
const inboxSession=new Map();
if(mode==='inbox-unconfirmed'){
  const scenario=JSON.parse(action);
  stored.set('pw-briefs',JSON.stringify([{id:scenario.body.draft_id,localStart:true,brief:'Fuchs'}]));
  for(const [key,value] of scenario.storage||[])stored.set(key,value);
  if(scenario.recovered)inboxSession.set('pw-inbox-unconfirmed','1');
}
let copied, starts=0;
function makeDocument() {
 const elements = new Map();
 return {
  documentElement: new Element('html'),
  getElementById(id) {
    const view=elements.get('view');
    const match=view&&descendants(view).find(el=>el.id===id);
    if(match)return match;
    if (!elements.has(id)) elements.set(id, new Element(id));
    return elements.get(id);
  },
  querySelectorAll(selector) {
    const [,tag,attribute]=selector.match(/^(\w*)\[data-([\w-]+)\]$/);
    const key=attribute.replace(/-([a-z])/g,(_,letter)=>letter.toUpperCase());
    return descendants(this.getElementById('view')).filter(el=>(!tag||el.tag===tag)&&Object.hasOwn(el.dataset,key));
  },
  createElement: tag => new Element(tag)
 };
}
const document=makeDocument();
const descendants = el => [el, ...el.children.flatMap(descendants)];
const cards = () => descendants(document.getElementById('view')).filter(el => el.tag === 'figure');
const delay = ms => new Promise(resolve => setTimeout(resolve, ms));
async function until(test, timeout = 10000) {
  const end = Date.now() + timeout;
  while (!test()) { assert(Date.now() < end, 'UI loading deadline'); await delay(10); }
}
let active = 0, peak = 0, retries = 0, forceFailure = false, failOnce = mode === 'late', oldJob;
let aborted = 0, metadataBusy = 0, imageBusy = 0;
let holdDetail=false,releaseDetail=null,initialIdle=mode==='published';
const fetched = [], hashes = [];
const context = vm.createContext({
  document, confirm:()=>true, location: {hash: '#' + token, pathname: '/'}, history: {replaceState(){}},
  sessionStorage: mode==='inbox-unconfirmed'?{setItem(k,v){inboxSession.set(k,v);},getItem(k){return inboxSession.get(k);}}:{setItem(){}, getItem(){}},
  localStorage: {setItem(key,value){stored.set(key,value);}, getItem(key){return stored.get(key);}},
  navigator: {clipboard:{async writeText(value){copied=value;}}},
  AbortController, TextEncoder, setTimeout, clearTimeout,
  crypto: require('node:crypto').webcrypto,
  URL: {createObjectURL() { return 'blob:test-' + hashes.length; }, revokeObjectURL(){}},
  fetch: async (path, options) => {
    if(path.startsWith('/api/removal/')||path.startsWith('/api/inbox/'))options={...options,headers:{...options.headers,Origin:origin}};
    if(initialIdle&&path==='/api/jobs'){
      initialIdle=false;
      return {ok:true,json:async()=>({snapshot:null,update:{state:'idle'}})};
    }
    if(['inbox','inbox-unconfirmed'].includes(mode)&&path==='/api/jobs')return new Promise(()=>{});
    if(path==='/api/inbox/start')starts++;
    if(mode==='inbox'&&path==='/api/inbox/start'){
      const response=await fetch(origin+path,options);
      assert.equal(response.status,200);
      if(starts===1)throw Error('Test: Aktivierungsantwort verloren');
      return response;
    }
    if (!path.includes('/assets/')) {
      const delayed=holdDetail&&path.startsWith('/api/jobs/');
      if(delayed)holdDetail=false;
      const response = await fetch(origin + path, delayed?{...options,signal:undefined}:options);
      if(delayed)await new Promise(resolve=>{releaseDetail=resolve;});
      if (response.status === 503) metadataBusy++;
      return response;
    }
    fetched.push(path);
    if (forceFailure) return new Response('{"error":"temporary failure"}', {status: 400});
    if (failOnce) { failOnce = false; retries++; return new Response('{"error":"busy"}', {status: 503}); }
    active++; peak = Math.max(peak, active);
    try {
      // Cover both immediate transport abort and a response that arrives too late.
      const response = await fetch(origin + path, mode === 'abort' ? options : {...options, signal: undefined});
      if (response.status === 503) imageBusy++;
      const bytes = await response.arrayBuffer();
      if (response.ok) hashes.push(createHash('sha256').update(Buffer.from(bytes)).digest('hex'));
      return new Response(bytes, {status: response.status});
    } catch (error) {
      if (error.name === 'AbortError') aborted++;
      throw error;
    } finally { active--; }
  }
});
const run = code => vm.runInContext(code, context);
function raster(value){
 const [target,before]=value.assets;
 target.role='raster_draft';
 value.source_url='https://github.com/test/test/tree/'+value.commit;
 value.record.file='content/authoring/'+value.puzzle_id+'/'+value.revision+'/record.json';
 value.offers=[];
 Object.assign(value.facts,{state:'raster_review',authoring_version:'0.8.0',blockers:[],candidates:{}});
 value.facts.originals.record.selected={};
 value.facts.candidates[target.id]={revision:'r03',definition_sha256:'a'.repeat(64),findings:[],missing:[],
  diagnostics:{crop:{before_asset:before.id,parameters_sha256:'b'.repeat(64),parameter:0,
   before:{width:18,height:20},after:{width:17,height:20},removed:{left:1},removed_cells:20,
   changes:{width:{previous:18,proposed:17}},constraints:{width:{minimum:18,target:20}}}}};
}

async function checkOpenInputs(source,sample){
 const doc=makeDocument(),get=doc.getElementById.bind(doc),dialog=get('textDialog');
 const events={},calls=[];
 let accept=false,questions=0;
 const job=source.jobs.find(j=>j.revision===sample.revision);
 const jobs=['a','b'].map(id=>({...job,id,puzzle_id:'pz-'+id}));
 const list={...source,jobs,motifs:jobs.map(j=>({...source.motifs[0],puzzle_id:j.puzzle_id,
  current_job:j.id,versions:[{sources:[j.id],revision:j.revision}]}))};
 const values=jobs.map(j=>({...structuredClone(sample),puzzle_id:j.puzzle_id}));
 raster(values[0]);
 const ui=vm.createContext({...context,document:doc,list,structuredClone,
  addEventListener:(name,fn)=>events[name]=fn,confirm:()=>{questions++;return accept;},
  setTimeout:()=>({unref(){}}),fetch:async(path,options)=>{
   if(path.includes('/assets/'))return new Response('png');
   if(path.startsWith('/api/jobs/'))return {ok:true,json:async()=>structuredClone(values[path.endsWith('/a')?0:1])};
   if(path!=='/api/private-texts')return new Promise(()=>{});
   const body=JSON.parse(options.body);calls.push(body);
   const id='pz-b',saved={id,digest:'original',fields:{name:{de:'Baum',text:'Tree'}}};
   const data={find:{id,key:'private-b',saved,source:{name:'Baum'}},prompt:{prompt:'Auftrag B',job:'job-b'},reply:{text:'Tree'}};
   return {ok:true,json:async()=>data[body.action]};
  }});
 const read=code=>vm.runInContext(code,ui);
 const protectedTab=()=>{
  let prevented=false;
  events.beforeunload({preventDefault(){prevented=true;}});
  return prevented;
 };
 for(const file of ['workflow.js','app.js'])read(readFileSync(__dirname+'/ui/'+file,'utf8'));
 read('installListing(list)');
 const visit=async id=>{
  await read('open("'+id+'")');
  await until(()=>read('readyImages.size===3'));
 };
 await visit('a');
 assert(!protectedTab());
 const crop=()=>doc.querySelectorAll('button[data-diagnosis]')[0];
 assert(!crop().disabled);crop().onclick();
 const prompt=get('orderText').value;
 assert.match(prompt,/Korridorneufreigabe/);
 await visit('b');assert(protectedTab());
 await visit('a');assert.equal(get('orderText').value,prompt);
 assert.equal(get('nextActionMode').value,'raster_diagnosis');
 await visit('b');
 values[0].assets[0].location.sha256='f'.repeat(64);
 read("installListing({...list,snapshot:'changed'})");
 await visit('a');
 assert.equal(read('intent.diagnosis'),undefined);
 const nodes=descendants(get('view'));
 assert(nodes.some(el=>el.textContent?.includes('"kind": "crop"')));
 assert.equal(questions,0);
 const discard=nodes.find(el=>el.textContent==='Alte Vormerkungen verwerfen');
 discard.onclick();assert(protectedTab());
 const panel=nodes.find(el=>el.tag==='details'&&el.children.includes(discard));
 panel.remove=()=>{panel.removed=true;};
 accept=true;discard.onclick();assert(panel.removed&&!protectedTab());
 await visit('b');

 // Only this isolated dialog needs descendant selectors and input focus hooks.
 function interactive(el){
  el.querySelectorAll=selector=>descendants(el).slice(1).filter(child=>
   selector==='[data-reply]'?child.dataset.reply:selector==='.'+child.className||selector.split(',').includes(child.tag));
  el.querySelector=selector=>el.querySelectorAll(selector)[0];
  el.prepend=child=>el.children.unshift(child);
  el.addEventListener=()=>{};
  el.isConnected=true;
  return el;
 }
 doc.createElement=tag=>interactive(new Element(tag));
 interactive(dialog);interactive(get('view'));
 doc.getElementById=id=>descendants(dialog).find(el=>el.id===id)||get(id);
 const click=label=>descendants(dialog).find(el=>el.textContent===label).onclick();
 await read('openTexts()');
 await click('KI-Auftrag · Name');
 const replies=()=>dialog.querySelectorAll('[data-reply]');
 replies()[0].value='{"name":"Tree"}';replies()[0].oninput();assert(protectedTab());
 await click('Antwort prüfen');
 replies()[1].value='My tree';replies()[1].oninput();
 assert.equal(calls[2].data.job,'job-b');
 read("showFinal([{job:'pz-b',step:'done'}])");
 await until(()=>read("detail?.puzzle_id==='pz-a'"));
 assert(dialog.open&&protectedTab());
 assert.deepEqual(replies().map(el=>el.value),['{"name":"Tree"}','My tree']);
 assert(replies().every(el=>el.readOnly));
 assert(dialog.querySelector('.textColumns').querySelectorAll('button').every(el=>el.disabled));
 assert(descendants(dialog).some(el=>el.value==='Auftrag B'));
 assert.equal(read('textInputs.size'),0);
 assert.deepEqual(calls.map(c=>c.action),['find','prompt','reply']);
 assert(calls.every(c=>c.view.jid==='b'));
 accept=false;await click('Zurück');assert(dialog.open&&protectedTab());
 accept=true;await click('Zurück');assert(!dialog.open&&!protectedTab());
}


async function checkSwitches(source,sample){
 const doc=makeDocument(),get=id=>doc.getElementById(id);
 const requests=[],delays=new Map(),revoked=[];
 let answer=false,questions=0,serial=0,changed=false,fail=false;
 const template=source.jobs.find(j=>j.revision===sample.revision);
 const jobs=Array.from({length:9},(_,i)=>({...template,id:'j'+i,puzzle_id:'pz-test-'+i}));
 const list={...source,jobs,motifs:jobs.map(j=>({...source.motifs[0],puzzle_id:j.puzzle_id,
  current_job:j.id,versions:[{sources:[j.id],revision:j.revision}]}))};
 const ui=vm.createContext({...context,document:doc,list,structuredClone,
  confirm:()=>{questions++;return answer;},setTimeout:()=>({unref(){}}),
  URL:{createObjectURL:()=> 'blob:'+ ++serial,revokeObjectURL:url=>revoked.push(url)},
  fetch:async path=>{
   if(!path.startsWith('/api/jobs/'))return new Promise(()=>{});
   requests.push(path);
   const id=path.split('/')[3];
   if(path.includes('/assets/'))return new Response('png');
   if(delays.has(id))await delays.get(id).promise;
   if(fail)return new Response('{"error":"Testfehler"}',{status:400});
   const job=jobs.find(j=>j.id===id);
   const value={...structuredClone(sample),puzzle_id:job.puzzle_id,commit:job.commit};
   if(id==='j1'){
    Object.assign(value.facts.originals.record,{raster_flow:'pw-raster/v2',state:'reveal_review',selected:{}});
    value.facts.candidates={};
    for(const asset of value.assets){
     value.facts.candidates[asset.id]={missing:[],findings:[],choosable:true};
    }
    for(const offer of value.offers)offer.id=offer.asset_ids[0];
   }
   if(changed)value.assets[0].location.sha256='f'.repeat(64);
   if(changed===2)value.offers.pop();
   return {ok:true,json:async()=>value};
  }});
 const read=code=>vm.runInContext(code,ui);
 for(const file of ['workflow.js','app.js'])read(readFileSync(__dirname+'/ui/'+file,'utf8'));
 read('installListing(list)');
 const visit=async i=>{
  await read('chooseMotif("pz-test-'+i+'")');
  await until(()=>read('readyImages.size===3'));
 };
 const nodes=()=>descendants(get('view'));
 const button=label=>nodes().find(el=>el.textContent===label);
 await visit(0);
 read("remember('feedback','Nur A');remember('grid',{width:'',height:'22'});remember('removeGrid',{width:true})");
 nodes().find(el=>el.dataset.choice==='A0').onclick();
 await visit(1);
 assert.equal(read('intent.feedback'),undefined);
 get('nextActionMode').value='rework';get('nextActionMode').onchange();
 get('correctionFeedback').value='Nur B';get('correctionFeedback').oninput();
 nodes().find(el=>el.dataset.choice==='asset-1').onclick();
 const count=requests.length;
 await visit(0);
 assert.equal(requests.length,count);assert.equal(questions,0);
 assert.equal(get('correctionFeedback').value,'Nur A');
 assert.equal(get('grid-width').disabled,true);
 assert.equal(get('grid-height').value,'22');
 assert.equal(read('intent.selection'),'A0');
 assert.equal(revoked.length,6);
 await visit(1);
 assert.equal(get('nextActionMode').value,'rework');
 assert.equal(get('correctionBase').value,'asset-1');
 assert.equal(get('correctionFeedback').value,'Nur B');
 assert.equal(requests.length,count);
 for(const i of [2,3,4]){
  let release;
  const promise=new Promise(resolve=>{release=resolve;});
  delays.set('j'+i,{promise,release});
 }
 const pending=[2,3,4].map(i=>read('open("j'+i+'")'));
 assert.equal(read('detail'),null);
 assert(nodes().some(el=>el.textContent?.includes('pz-test-4')));
 delays.get('j4').release();await pending[2];
 delays.get('j3').release();await pending[1];
 fail=true;delays.get('j2').release();await pending[0];
 assert.equal(read('detail.puzzle_id'),'pz-test-4');
 await read('open("j5")');assert(button('Arbeitsstand erneut laden'));
 fail=false;await button('Arbeitsstand erneut laden').onclick();
 for(const i of [6,7,8,2,3])await visit(i);
 assert.equal(read('details.size'),6);
 const before=requests.length;await visit(0);
 assert.equal(requests.length,before+1);
 assert.equal(read('intent.feedback'),'Nur A');
 const rotated=structuredClone(list);
 rotated.jobs[0].id=rotated.motifs[0].current_job=rotated.motifs[0].versions[0].sources[0]='rotated';
 jobs.push(rotated.jobs[0]);ui.rotated=rotated;
 await read("checkSources({...rotated,snapshot:'rotate'})");
 assert.equal(read('active.id'),'j0');
 assert.equal(read('detail.puzzle_id'),'pz-test-0');
 await get('load').onclick();
 assert.equal(read('active.id'),'rotated');
 assert.equal(read('intent.selection'),'A0');
 rotated.jobs[0].commit='d'.repeat(40);
 await read("adopt({...rotated,snapshot:'next'})");
 await until(()=>read('readyImages.size===3'));
 assert.equal(read('intent.selection'),undefined);
 answer=true;await button('Vormerkungen übernehmen').onclick();
 assert.equal(read('intent.selection'),'A0');
 answer=false;questions=0;changed=true;
 await read("adopt({...rotated,snapshot:'bytes'})");
 assert.equal(read('intent.selection'),undefined);assert.equal(get('correctionFeedback').value,'');
 const transfer=button('Vormerkungen übernehmen');
 transfer.onclick();assert.equal(questions,1);assert.equal(get('correctionFeedback').value,'');
 answer=true;await transfer.onclick();
 assert.equal(get('correctionFeedback').value,'Nur A');assert.equal(read('intent.selection'),undefined);
 changed=2;await read("adopt({...rotated,snapshot:'set'})");
 assert.equal(read('intent.feedback'),undefined);
 await until(()=>read('readyImages.size===3'));
 const current=read('urls.slice()');
 read('for(let i=0;i<60;i++)keepPicture(i,{size:1})');
 assert.equal(read('pictures.size'),48);
 read("keepPicture('big',{size:byteLimit});keepPicture('over',{size:byteLimit+1})");
 assert.equal(read('pictures.size'),1);
 assert(current.every(url=>!revoked.includes(url)));
 read("showFinal([{job:'pz-test-0',step:'done'}])");
 assert(current.every(url=>revoked.includes(url)));
 assert.notEqual(read('selectedId()'),'pz-test-0');
}

async function checkEditorialTransfer() {
  const view=new Element('div'), calls=[];
  let confirmed=false, prompts=0;
  const ui=vm.createContext({...context,document:makeDocument(),view,structuredClone,
    fetch:()=>new Promise(()=>{}),setTimeout:()=>({unref(){}}),
    confirm:()=>{prompts++;return confirmed;},
    send:(action,body)=>calls.push({action,...body})});
  const read=code=>vm.runInContext(code,ui);
  for(const file of ['workflow.js','app.js'])read(readFileSync(__dirname+'/ui/'+file,'utf8'));
  read('inboxAction=send;updatePrompt=()=>{}');
  function show(commit,key='pz-note'){
    const draft={kind:'fact',text:commit,sources:[{title:'Quelle',locator:'S. 1',claim:commit}],exception:null};
    ui.value={puzzle_id:key,commit,facts:{state:'reveal_review',originals:{record:{info:{draft}}}}};
    view.replaceChildren();
    read('active={id:value.puzzle_id};listing={snapshot:value.commit};detail=value;editorialPanel(view,value)');
  }
  const field=label=>descendants(view).find(el=>el.tag==='label'&&el.textContent.startsWith(label)).children[0];
  const click=text=>descendants(view).find(el=>el.tag==='button'&&el.textContent===text).onclick();
  const save=()=>click('Fassung im Arbeitsbranch speichern');
  show('A');
  field('Spielertext').value='Entwurf A';field('Spielertext').oninput();
  show('B');
  assert.equal(field('Spielertext').value,'B');
  click('Text und Belege übernehmen');
  assert.equal(prompts,1);assert.equal(calls.length,0);
  assert.equal(field('Spielertext').value,'B');
  confirmed=true;click('Text und Belege übernehmen');
  field('Belegte Aussage').value='Nachtrag A';field('Belegte Aussage').oninput();
  show('B','pz-other');show('B');
  assert.equal(field('Spielertext').value,'Entwurf A');
  assert.equal(field('Belegte Aussage').value,'Nachtrag A');
  await save();
  assert.equal(prompts,2);assert.equal(calls.length,1);
  assert.equal(calls[0].action,'edit');assert.equal(calls[0].expected,'B');
  assert.equal(calls[0].draft.text,'Entwurf A');
  assert.equal(calls[0].draft.sources[0].claim,'Nachtrag A');
  show('A');assert.equal(field('Spielertext').value,'Entwurf A');
  show('B');field('Belegte Aussage').value='A';field('Belegte Aussage').oninput();
  click('Eingaben verwerfen');
  click('Rückgängig');
  assert.equal(field('Belegte Aussage').value,'A');
  assert.equal(descendants(view).find(el=>el.textContent==='Rückgängig').hidden,true);
  click('Eingaben verwerfen');
  field('Spielertext').value='Neu auf B';field('Spielertext').oninput();
  await save();
  assert.equal(prompts,2);assert.equal(calls[1].draft.sources[0].claim,'B');
}

async function checkEditorialPublication(source,value) {
  for(const edited of [true,false]){
    const doc=makeDocument(),get=id=>doc.getElementById(id),calls=[],questions=[];
    const ui=vm.createContext({...context,document:doc,structuredClone,source,value,
      fetch:()=>new Promise(()=>{}),setTimeout:()=>({unref(){}}),
      confirm:text=>{questions.push(text);return questions.length===2;}});
    const read=code=>vm.runInContext(code,ui);
    for(const file of ['workflow.js','app.js'])read(readFileSync(__dirname+'/ui/'+file,'utf8'));
    const id=value.puzzle_id,head='c'.repeat(40);
    const job={...source.jobs.find(j=>j.commit===value.commit),id:'new',source:'remote',ref:'content/pw/'+id,commit:head};
    const next={...source,snapshot:'new',remote_confirmed:true,jobs:[job],motifs:[{...source.motifs[0],current_job:job.id}]};
    const order={puzzle_id:id,request_id:'edit',phase:'info',step:'edit',brief:'Apfel'};
    const state={orders:[order],drafts:{}};
    read('installListing(source)');
    await read('open(source.jobs.find(j=>j.commit===value.commit).id,false,value)');
    ui.fetch=async(path,options)=>{
      calls.push(path);
      const data={'/api/inbox/edit':state,'/api/jobs':next,'/api/jobs/new':{...value,commit:head,source:job.source,branch:job.ref},
        '/api/inbox/acknowledge':{...state,orders:[]}};
      if(path==='/api/inbox/edit')order.edit=JSON.parse(options.body).draft;
      return {ok:true,json:async()=>data[path]};
    };
    if(edited)read("remember('selection','B');remember('grid',{width:'17'});remember('parameters','Stern')");
    const fields=descendants(get('view'));
    const text=fields.find(el=>el.tag==='label'&&el.textContent?.startsWith('Spielertext')).children[0];
    text.value='Neuer Text';text.oninput();get('view').oninput();
    await fields.find(el=>el.textContent==='Fassung im Arbeitsbranch speichern').onclick();
    assert.equal(order.edit.text,'Neuer Text');
    assert.equal(read('pendingNotes.size'),0);
    ui.done={...state,orders:[{...order,step:'done',result:{head}}]};
    read('showInbox(done)');
    if(edited){
      assert.deepEqual(calls,['/api/inbox/edit']);
      await get('copyOrder').onclick();
      for(const loss of ['Variante B','Breite 17','Stern'])assert.ok(questions[0].includes(loss));
      assert.equal(read('intent.selection+intent.grid.width+intent.parameters'),'B17Stern');
      assert.deepEqual(calls,['/api/inbox/edit']);
      await get('copyOrder').onclick();
    }
    await until(()=>!read('loadingResult'));
    assert.equal(questions.length,edited?2:0);
    assert.equal(read('detail.commit'),head);
    assert.deepEqual(calls,['/api/inbox/edit','/api/jobs','/api/jobs/new','/api/inbox/acknowledge']);
  }
}

function checkMotifHeader(view,title){
  const header=view.children[0];
  assert.equal(header.className,'jobTitle');
  assert.deepEqual(descendants(view).filter(el=>el.tag==='h2').map(el=>el.textContent),[title]);
  assert.equal(header.children[0].tag,'h2');
  assert.equal(header.children[1].id,'texts');
}

async function checkReceiptCompletion() {
  // PW-FINAL-UI-A-B01: actual UI and request/inboxAction paths, only transport
  // responses are synthetic. Each ordering has a fresh DOM and no live writes.
  for(const scenario of ['receipt-first','final-first','external','other-selection','draft','late-get']){
    const doc=makeDocument(),get=id=>doc.getElementById(id);
    const motif=id=>({puzzle_id:id,title:id,label:id,current_job:null,versions:[],notes:[],status:'Offen'});
    const oldSnapshot={snapshot:'bound-old',mode:'remote',remote_confirmed:true,synced_at:'2026-12-04T11:00:00Z',
      completion:{confirmed:true,completed_ids:[],main_commit:'a'.repeat(40)},jobs:[],motifs:['pz-a','pz-b'].map(motif),errors:[]};
    const found={...oldSnapshot,snapshot:'found-new',motifs:[motif('pz-c')],
      completion:{...oldSnapshot.completion,completed_ids:['pz-a'],main_commit:'b'.repeat(40)}};
    const receipt={puzzle_id:'pz-a',request_id:'receipt-a',step:'done',phase:'background',
      result:{head:'c'.repeat(40)},brief:'A',prompt:'Gebundener Auftrag'};
    const state={folder:null,drafts:{},orders:[receipt]};
    const close={job:'pz-a',step:'close-note',label:'Abschlussmitteilung offen',merge:'b'.repeat(40),resume:true,events:[['now','Eigenes Protokoll']]};
    const finished={...close,step:'done',label:'Produktion abgeschlossen',resume:false};
    const storage={getItem(){},setItem(){}};
    const isolated=vm.createContext({...context,document:doc,localStorage:storage,sessionStorage:storage,
      setTimeout:()=>({unref(){}}),clearTimeout(){},fetch:()=>new Promise(()=>{}),oldSnapshot,found,state,close,finished});
    const read=code=>vm.runInContext(code,isolated);
    for(const file of ['workflow.js','app.js'])read(readFileSync(__dirname+'/ui/'+file,'utf8'));
    read("adopt(oldSnapshot);showInbox(state,false);chooseMotif('pz-a')");
    if(scenario!=='external')read('showFinal([close])');
    if(scenario!=='external')await read('checkSources(found)');
    const calls=[];let releaseGet,releaseAck;
    const response=value=>({ok:true,json:async()=>value});
    isolated.fetch=async(path,options)=>{
      calls.push(path);
      if(path==='/api/jobs'){
        if(scenario==='late-get')return new Promise(resolve=>{releaseGet=()=>resolve(response(found));});
        return response(found);
      }
      assert.equal(path,'/api/inbox/acknowledge','no extra mutation');
      assert.equal(options.method,'POST');
      assert.deepEqual(JSON.parse(options.body),{request_id:'receipt-a',puzzle_id:'pz-a'});
      return new Promise(resolve=>{releaseAck=()=>resolve(response({...state,orders:[]}));});
    };
    const work=read('loadResult(currentOrder(),false)');
    if(scenario==='late-get'){
      await until(()=>Boolean(releaseGet));
      read("newDraft();remember('brief','Ungesendeter Entwurf')");
      const draftGeneration=read('generation'),draftView=get('view').children;
      releaseGet();await work;
      assert.deepEqual(calls,['/api/jobs']);
      assert.equal(read('generation'),draftGeneration);
      assert.equal(get('view').children,draftView);
      assert.equal(read('intent.brief'),'Ungesendeter Entwurf');
      assert.equal(read('listing.snapshot'),'bound-old');assert.equal(read('pending.snapshot'),'found-new');
      continue;
    }
    await until(()=>Boolean(releaseAck));
    let keptGeneration,keptView;
    if(scenario==='final-first'){
      read('showFinal([finished])');
      assert.equal(read('selectedId()'),'pz-a','unacknowledged Inbox remains');
      assert.equal(read("navigationRows().find(r=>r.id==='pz-a').remainder"),true);
    }else if(scenario==='other-selection'){
      read("chooseMotif('pz-b');intent.notes='Eigene Eingabe';viewEdited++");
      keptGeneration=read('generation');keptView=get('view').children;
    }else if(scenario==='draft'){
      read("newDraft();remember('brief','Ungesendeter Entwurf')");
      keptGeneration=read('generation');keptView=get('view').children;
    }
    releaseAck();await work;
    assert.deepEqual(calls,['/api/jobs','/api/inbox/acknowledge']);
    assert.equal(read('listing.snapshot'),'bound-old',scenario+' must not adopt a discovered snapshot');
    assert.equal(read('pending.snapshot'),'found-new');
    assert.equal(get('load').hidden,false);
    assert.equal(read('orderById("pz-a")'),undefined);
    if(scenario==='receipt-first'){
      assert.equal(read('selectedId()'),'pz-a','open FINAL remainder stays selected');
      assert.equal(read("navigationRows().find(r=>r.id==='pz-a').remainder"),true);
      assert.equal(get('resumeFinal').hidden,false);
      assert(!descendants(get('view')).some(e=>e.id==='receiptInfo'),'acknowledged receipt controls disappear');
    }
    if(scenario!=='external')read('showFinal([finished])');
    if(scenario==='draft'){
      assert.equal(read('intent.brief'),'Ungesendeter Entwurf');
      assert.equal(read('selectedId()'),null);
    }else{
      assert.equal(read('selectedId()'),'pz-b',scenario+' selects from the still bound list');
      assert.equal(get('jobs').value,'pz-b');
      checkMotifHeader(get('view'),'pz-b');
      assert.equal(get('finalOperations').hidden,true);
      assert.equal(get('finalText').textContent,'');
      assert.equal(get('resumeFinal').hidden,true);
    }
    assert.equal(read("navigationRows().some(r=>r.id==='pz-a')"),false);
    assert.equal(read('listing.snapshot'),'bound-old');
    assert.equal(read('pending.snapshot'),'found-new');
    assert.equal(get('load').hidden,false);
    if(scenario==='other-selection'||scenario==='draft'){
      assert.equal(read('generation'),keptGeneration);
      assert.equal(get('view').children,keptView);
      if(scenario==='other-selection')assert.equal(read('intent.notes'),'Eigene Eingabe');
    }else{
      get('load').onclick();
      assert.equal(read('listing.snapshot'),'found-new','explicit adoption remains available');
      assert.equal(read('selectedId()'),'pz-c');
    }
    read('dispose()');
  }
}
(async () => {
  run(readFileSync(__dirname + '/ui/workflow.js', 'utf8'));
  run(readFileSync(__dirname + '/ui/app.js', 'utf8'));
  // A poll updates the selected log in place and never copies a different job.
  run("localSelection='pz-check';showFinal([{job:'pz-other',label:'Fremd'},{job:'pz-check',label:'CI läuft',events:[['12:00','Eigener Schritt']]}])");
  const journal=document.getElementById('finalOperations'),log=document.getElementById('finalText');
  journal.open=true;log.scrollTop=13;await document.getElementById('copyFinal').onclick();
  assert.equal(copied,'12:00  Eigener Schritt');
  run("finalRows[1].label='Produktion abgeschlossen';renderFinal()");
  assert.equal(document.getElementById('motifStatus').textContent,'Produktion abgeschlossen');
  assert.equal(journal.open,true);assert.equal(log.scrollTop,13);
  run("localSelection='pz-other';renderFinal()");assert.equal(log.textContent,'Fremd');assert.equal(journal.open,false);
  run("localSelection='pz-check';finalRows[1].diagnosis={id:'a',phase:'CI-Abfrage',confirmed:'Produkt-PR gebunden',next:'Prüfen'};renderFinal()");
  const diag=document.getElementById('finalDetails');
  assert.equal(diag.hidden,false);diag.open=true;run('renderFinal()');assert.equal(diag.open,true);
  await document.getElementById('copyDiagnosis').onclick();
  assert.equal(copied,document.getElementById('finalDiagnosis').textContent);
  assert.deepEqual(JSON.parse(copied),{id:'a',phase:'CI-Abfrage',confirmed:'Produkt-PR gebunden',next:'Prüfen'});
  run("localSelection='pz-other';finalRows[0].resume=true;finalRows[0].message='Alter Halt';renderFinal()");
  assert.equal(diag.hidden,true);assert.equal(diag.open,false);
  assert.match(document.getElementById('finalFailure').textContent,/früheren Fehler/);
  assert.equal(document.getElementById('finalDiagnosis').textContent,'');
  run("localSelection=null;showFinal([])");copied='';
  if(mode==='inbox-unconfirmed'){
    const scenario=JSON.parse(action),get=id=>document.getElementById(id);
    context.body=scenario.body;const job=scenario.body.first.puzzle_id;
    await until(()=>run('inboxState?.folder'));
    run("listing={snapshot:'snapshot',jobs:[],motifs:[],errors:[]}");
    if(scenario.replace||scenario.recovered){
      run("chooseMotif(body.first.puzzle_id)");
    }else{
      run("newDraft(body.draft_id);personal.executors[1]='ChatGPT';updatePrompt()");
    }
    function otherTab(){
      const session=new Map(),writes=[],requests=[];
      const tab=vm.createContext({...context,document:makeDocument(),
        sessionStorage:{getItem:k=>session.get(k),setItem:(k,v)=>session.set(k,v)},
        navigator:{clipboard:{async writeText(text){writes.push(text);}}},
        fetch:path=>{requests.push(path);return new Promise(()=>{});}});
      const evaluate=code=>vm.runInContext(code,tab);
      for(const file of ['workflow.js','app.js'])evaluate(readFileSync(__dirname+'/ui/'+file,'utf8'));
      evaluate("listing={snapshot:'snapshot',jobs:[],motifs:[],errors:[]};newDraft(body.draft_id);personal.executors[1]='Codex';updatePrompt()");
      assert.equal(evaluate('draft.id'),scenario.body.draft_id);
      const element=id=>tab.document.getElementById(id);
      return {tab,evaluate,writes,requests,element,click:()=>element('copyOrder').onclick()};
    }
    const early=otherTab();
    if(scenario.offline){
      if(!scenario.restarted){
        early.tab.fetch=context.fetch;
        await early.evaluate('readInbox()');
        early.tab.fetch=async()=>{throw Error('offline');};
        await assert.rejects(early.evaluate("inboxAction('start',body,false)"),/offline/);
      }
      early.tab.fetch=context.fetch;
      await early.evaluate('readInbox()');
      await early.click();
      assert.equal(early.writes.length,scenario.restarted?1:0);
      if(scenario.restarted)assert(early.writes[0].includes(job));
      assert.equal(starts,0);
      console.log(JSON.stringify([...stored]));return;
    }
    if(scenario.recovered){
      await early.click();
      assert.deepEqual(early.writes,[]);
      early.tab.fetch=context.fetch;
      await early.evaluate('readInbox()');
      assert.equal(early.evaluate('currentOrder().request_id'),scenario.recovered);
      await early.click();
      assert.deepEqual(early.writes,[get('orderText').value]);
      assert.equal(run('currentOrder().request_id'),scenario.recovered);
      assert.equal(inboxSession.get('pw-inbox-unconfirmed'),'0');
      const text=get('orderText').value;
      assert(text.includes(scenario.recovered));
      await get('copyOrder').onclick();
      assert.equal(copied,text);assert.equal(starts,0);
      console.log(JSON.stringify(copied));return;
    }
    let release;
    const predecessor=run('JSON.stringify(inboxState)');
    early.tab.fetch=()=>new Promise(resolve=>{release=resolve;});
    const oldPoll=early.evaluate('readInbox()');
    if(scenario.replace){
      early.tab.state=JSON.parse(predecessor);
      early.evaluate('showInbox(state)');
      assert.equal(early.evaluate('currentOrder().request_id'),scenario.body.expected);
      await assert.rejects(run("inboxAction('start',body,false)"),e=>e.code==='inbox_unconfirmed');
    }else await get('copyOrder').onclick();
    assert.equal(starts,1);
    release(new Response(predecessor));
    await oldPoll;
    for(const peer of [early,otherTab()]){
      const {tab,evaluate,click,element,writes,requests}=peer;
      const count=requests.length;
      await click();
      assert.deepEqual(writes,[],'no stale receipt or local first packet before status');
      assert.equal(element('orderText').value,'');
      assert.equal(requests.length,count);
      tab.fetch=async()=>new Response(predecessor);
      await evaluate('readInbox()');
      await click();
      assert.deepEqual(writes,[]);
      tab.fetch=async path=>{requests.push(path);throw Error('offline');};
      await evaluate('readInbox()');
      await click();
      assert.deepEqual(writes,[]);
      assert.equal(element('orderText').value,'');
      evaluate("newDraft();remember('brief','Neu');personal.executors[1]='Codex';updatePrompt()");
      const preview=element('orderText').value;
      assert(preview.includes('Startdaten:'));
      const beforeCopy=requests.length;
      const copy=click();
      assert.equal(requests.length,beforeCopy);
      assert.deepEqual(writes,[preview]);
      await copy;
      evaluate('newDraft(body.draft_id)');
      tab.fetch=context.fetch;
      await evaluate('readInbox()');
      await click();
      assert.deepEqual(writes,[preview]);
      assert.equal(element('orderText').value,'');
    }
    const response=await fetch(origin+'/api/inbox/status',{headers:{'X-Workspace-Session':token}});
    assert.equal(response.status,409);
    const problem=await response.json();
    assert.equal(problem.code,'inbox_unconfirmed');assert(!Object.hasOwn(problem,'orders'));
    for(let i=0;i<2;i++)await run('readInbox()');
    assert.equal(run('startUnverified'),true);
    assert.equal(inboxSession.get('pw-inbox-unconfirmed'),'1');
    assert.equal(get('orderText').value,'');
    assert.equal(get('copyOrder').disabled,true);
    assert.match(get('orderStatus').textContent,/Empfangsstand unklar/);
    await get('copyOrder').onclick();
    assert.equal(copied,'');
    run("personal.executors[1]='Codex';updatePrompt()");
    await get('copyOrder').onclick();
    assert.equal(get('orderText').value,'');
    assert.equal(copied,'');assert.equal(starts,1);
    // Even another local draft cannot use an unconfirmed whole-inbox snapshot.
    run("newDraft();remember('brief','Anderes Motiv');updatePrompt()");
    await get('copyOrder').onclick();
    assert.equal(get('orderText').value,'');assert.equal(copied,'');assert.equal(starts,1);
    const reopened=vm.createContext({...context,document:makeDocument(),fetch:()=>new Promise(()=>{})});
    const reload=code=>vm.runInContext(code,reopened);
    for(const file of ['workflow.js','app.js'])reload(readFileSync(__dirname+'/ui/'+file,'utf8'));
    reload("newDraft();remember('brief','Anderes Motiv');personal.executors[1]='Codex';updatePrompt()");
    const reloadCopy=reopened.document.getElementById('copyOrder');
    assert.equal(reloadCopy.disabled,true);
    await reloadCopy.onclick();assert.equal(copied,'');
    console.log(JSON.stringify({blocked:job,storage:[...stored]}));return;
  }
  if(mode==='inbox-resume'){
    const get=id=>document.getElementById(id);
    await until(()=>run('inboxState?.folder&&readyImages.has("one")&&detail')&&get('copyOrder').onclick);
    if(action==='copy-bound'){
      const original=run('currentOrder().prompt');
      const request=run('currentOrder().request_id');
      assert.equal(get('orderText').value,original);
      run("personal.executors[2]='Codex';personal.workroot='E:/Changed';intent.parameters='Ungesendeter Wunsch';updatePrompt()");
      await get('copyOrder').onclick();assert.equal(copied,original);
      assert.equal(get('orderText').value,original);
      assert.equal(run('currentOrder().request_id'),request);
      assert.equal(starts,0,'stored re-copy never activates another request');
      console.log(JSON.stringify(copied));return;
    }
    await until(()=>run('!currentOrder()'));
    const modeSelect=get('nextActionMode');
    if(action!=='assessment'&&run('detail.facts.state')==='reveal_review'){
      const choice=descendants(get('view')).find(el=>el.dataset.choice==='one');
      assert.equal(choice.disabled,false);
      choice.onclick();
      const wishes=descendants(get('view')).find(el=>el.textContent?.startsWith('Neue/zusätzliche Wünsche zur Motivvorlage'));
      wishes.children[0].value='Kontur für die Motivvorlage erhalten';wishes.children[0].oninput();
    }
    modeSelect.value=['continue','assessment'].includes(action)?action:'resume';modeSelect.onchange();
    if(action==='assessment'){
      await until(()=>run('readyImages.has("existing")'));
      const reveal=run('detail.facts.state')==='reveal_review';
      const setAction=value=>{modeSelect.value=value;modeSelect.onchange();};
      const setExecutor=value=>{get('executor').value=value;get('executor').onchange();};
      const field=label=>descendants(get('view')).find(el=>el.tag==='label'&&el.textContent===label)?.children[0];
      const target=get('correctionBase');
      const feedback=get('correctionFeedback');
      const width=get('grid-width');
      const removeHeight=descendants(get('view')).find(el=>el.children.some(child=>
        child.textContent===' Höhe ausdrücklich aufheben')).children[0];
      setAction('rework');
      feedback.value='Ungesendeter Korrekturwunsch';feedback.oninput();
      if(reveal)setAction('continue');
      const wishes=field('Neue/zusätzliche Wünsche zur Motivvorlage (optional)');
      if(reveal){wishes.value='Kelch erhalten';wishes.oninput();}
      width.value='20';width.oninput();
      removeHeight.checked=true;removeHeight.onchange();

      function selectAssessment(){
        setAction('assessment');
        assert(target.children.some(option=>option.value==='existing'));
        if(!reveal)assert(!target.children.some(option=>option.value==='one'));
        target.value='existing';target.onchange();
      }
      selectAssessment();
      const draft=run('JSON.stringify(intent)');
      setExecutor('Codex');
      const prompt=get('orderText').value;
      assert.match(prompt,new RegExp('unveränderte Angebot '+(reveal?'reveal':'motif')+'/existing'));
      assert.match(prompt,/Weg: lokal nach docs\/tools\/PRODUCTION_GIT_WORKSPACE/);
      assert.doesNotMatch(prompt,/Kelch erhalten|Ungesendeter Korrekturwunsch|Breite:|Höhe:|Ich wähle|Ich gebe|Endabnahme|Squash-Merge/);
      assert.equal(get('assessmentDraftNotice').hidden,false);
      await get('copyOrder').onclick();
      assert.equal(copied,prompt);
      setExecutor('ChatGPT');
      assert.equal(run('JSON.stringify(intent)'),draft);
      setAction('rework');
      assert.equal(feedback.value,'Ungesendeter Korrekturwunsch');
      if(reveal)assert.equal(wishes.value,'Kelch erhalten');
      assert.equal(width.value,'20');
      assert.equal(removeHeight.checked,true);
      assert.equal(get('assessmentDraftNotice').hidden,true);
      selectAssessment();
      assert.equal(run('startBody().candidate'),'existing');
      assert.equal(run('startBody().action'),'assessment');
      assert.deepEqual(JSON.parse(run('JSON.stringify(startBody().inputs)')),
        {brief:'',notes:'',parameters:'',context:'',feedback:'',reference:'',grid:[]});
    }
    assert.equal(get('executor').value,'ChatGPT');
    assert.equal(get('copyOrder').textContent,'Auftrag starten und kopieren');
    assert.equal(get('orderText').value,'','no executable producer text before activation');
    assert.equal(get('copyOrder').disabled,false,get('orderStatus').textContent);
    await get('copyOrder').onclick();
    assert.equal(get('orderStatus').textContent,'Auftrag kopiert.');
    if(action==='assessment'){
      assert.doesNotMatch(copied,/Kelch erhalten|Ungesendeter Korrekturwunsch|Breite:|Höhe:/);
      assert.equal(get('assessmentDraftNotice').hidden,false);
      assert(run('viewEdited>0'),'unsent drafts still prevent automatic replacement with the assessment successor');
      assert.equal(run('intent.grid.width'),'20');
      assert.equal(run('intent.removeGrid.height'),true);
    }
    const binding=JSON.parse(copied.split('Auftragsbindung: ')[1].split('\n')[0]);
    const drive=JSON.parse(copied.split('Drive-Eingang: ')[1].split('\n')[0]);
    assert.equal(binding.request_id,run('currentOrder().request_id'));
    assert.equal(binding.puzzle_id,run('currentOrder().puzzle_id'));
    assert.deepEqual(drive,{root_id:'fixture',child:binding.puzzle_id});
    assert.equal(get('copyOrder').textContent,'Auftrag kopieren');
    assert.equal(copied,get('orderText').value,'bound preview and copy are identical');
    const request=run('currentOrder().request_id');
    await get('copyOrder').onclick();
    assert.equal(run('currentOrder().request_id'),request,'re-copy retains the activated request');
    console.log(JSON.stringify(copied));return;
  }
  if(mode==='inbox'){
    await until(()=>run('inboxState?.folder'));
    if(action==='copy-bound'){
      const get=id=>document.getElementById(id);
      run("listing={snapshot:'snapshot',jobs:[],motifs:[],errors:[]};showInbox(inboxState);chooseMotif(inboxState.orders.find(o=>o.draft_id).puzzle_id)");
      const original=run('currentOrder().prompt'),request=run('currentOrder().request_id');
      run("personal.executors[1]='Codex';personal.workroot='E:/Changed';intent.brief='Ungesendeter Text';updatePrompt()");
      assert.equal(get('orderText').value,original);
      await get('copyOrder').onclick();assert.equal(copied,original);
      assert.equal(run('currentOrder().request_id'),request);
      assert.equal(starts,0,'restart and changed settings preserve the saved text without activation');
      console.log(JSON.stringify(copied));return;
    }
    run("listing={snapshot:'snapshot',jobs:[],motifs:[],errors:[]};newDraft();remember('brief','Fuchs');personal.executors[1]='ChatGPT';updatePrompt()");
    const get=id=>document.getElementById(id);
    assert.equal(starts,0);
    assert.equal(get('orderText').value,'');
    get('executor').value='Codex';get('executor').onchange();
    const reference=descendants(get('view')).find(el=>el.type==='file');
    let finishReference;
    reference.files=[{name:'referenz.png',size:4,arrayBuffer:()=>new Promise(resolve=>{finishReference=resolve;})}];
    const reading=reference.onchange();
    await until(()=>Boolean(finishReference));
    assert.equal(get('copyOrder').disabled,true,'Codex also waits for the complete reference binding');
    assert.equal(get('orderText').value,'');
    finishReference(new Uint8Array([1,2,3,4]).buffer);await reading;
    assert.equal(get('copyOrder').disabled,false,get('orderStatus').textContent);
    const boundReference=run('intent.reference');
    assert.equal(boundReference.bytes,4);assert.equal(boundReference.name,'referenz.png');
    await get('copyOrder').onclick();
    assert.equal(copied,get('orderText').value);
    const packet=JSON.parse(copied.split('Startdaten: ').pop().split('\n')[0]);
    assert.equal(packet.draft_id,run('draft.id'));
    assert.equal(packet.binding.raster_flow,'pw-raster/v2');
    assert.deepEqual(packet.binding.limits,{raster_candidates:20,repair_rounds:5,image_corrections:4});
    assert.equal(run('Object.keys(inboxState.drafts).length'),0);
    assert(copied.includes(boundReference.sha256));assert.match(copied,/"bytes":4/);
    {
      const previous=context.fetch,clipboard=context.navigator.clipboard,requests=[];
      context.fetch=path=>{requests.push(path);throw Error('offline');};
      run("globalThis.savedInbox=inboxState;inboxState=null;listing=null;draft.orderCode='PW-'+'a'.repeat(24);updatePrompt()");
      const preview=get('orderText').value;
      assert(preview.includes('V2_1.md')&&preview.endsWith('PW-'+'a'.repeat(24)));
      copied='';
      const click=get('copyOrder').onclick();
      assert.equal(copied,preview,'clipboard entered before yielding');
      await click;
      let complete;
      context.navigator.clipboard={writeText:()=>new Promise(resolve=>{complete=resolve;})};
      const late=get('copyOrder').onclick();
      run("remember('brief','Anderer Titel')");
      complete();await late;
      assert.notEqual(get('orderStatus').textContent,'Auftrag kopiert.');
      assert(get('orderText').value.includes(packet.puzzle_id));
      context.navigator.clipboard=undefined;
      await get('copyOrder').onclick();
      assert(get('orderPreview').open);
      assert.match(get('orderStatus').textContent,/manuell/);
      run("delete draft.localStart;updatePrompt()");
      assert(get('copyOrder').disabled);
      for(const flow of [undefined,'pw-raster/v1','pw-raster/v2']){
        context.old={limits:{raster_candidates:4,repair_rounds:1,image_corrections:3},...(flow?{raster_flow:flow}:{})};
        run("inboxState={orders:[],drafts:{[draft.id]:'pz-old'},bindings:{'pz-old':old}};updatePrompt()");
        assert(get('orderText').value.includes(JSON.stringify(context.old)));
        assert(get('orderText').value.includes(flow==='pw-raster/v2'?'V2_1.md':'SCHRITT_1.md'));
        run("inboxState.bindings={};updatePrompt()");
        assert(get('copyOrder').disabled);
      }
      assert.deepEqual(requests,[]);
      context.navigator.clipboard=clipboard;context.fetch=previous;
      run("listing={snapshot:'snapshot',jobs:[],motifs:[],errors:[]};inboxState=savedInbox;draft.localStart=true;delete draft.orderCode;remember('brief','Fuchs')");
    }
    reference.files=[{name:'zu-gross.png',size:33*1024*1024}];await reference.onchange();
    assert.equal(get('copyOrder').disabled,true,'reference errors block Codex without dropping the attachment');
    assert.match(get('orderStatus').textContent,/Referenz|32 MiB/);
    reference.files=[];await reference.onchange();
    get('executor').value='ChatGPT';get('executor').onchange();
    assert.equal(starts,0);assert.equal(get('orderText').value,'');
    await Promise.all([get('copyOrder').onclick(),get('copyOrder').onclick()]);
    assert.equal(starts,1);
    assert.match(get('orderStatus').textContent,/verloren/);
    context.navigator.clipboard.writeText=async()=>{throw Error('Clipboard');};
    await get('copyOrder').onclick();
    assert.match(get('orderStatus').textContent,/Kopieren fehlgeschlagen/);
    const saved=get('orderText').value;
    assert(saved.includes(packet.puzzle_id));
    context.navigator.clipboard.writeText=async text=>{copied=text;};
    await get('copyOrder').onclick();
    assert.equal(copied,saved);
    assert.equal(starts,1,'re-copy uses persisted bytes without activating again');
    run("personal.executors[1]='Codex';personal.workroot='E:/Unsent';updatePrompt()");
    assert.equal(get('orderText').value,saved,'unsent settings cannot reformulate a bound receipt');
    assert.equal(get('orderExecution').hidden,true);
    await get('copyOrder').onclick();
    assert.equal(copied,saved);assert.equal(starts,1);
    assert.equal(get('jobs').value,packet.puzzle_id);
    const first=run('currentOrder().puzzle_id');
    const originalId=run('currentOrder().request_id');
    const reloadStore=new Map();
    const reloaded=vm.createContext({...context,document,fetch:()=>new Promise(()=>{}),localStorage:{getItem:k=>reloadStore.get(k),setItem:(k,v)=>reloadStore.set(k,v)}});
    const reload=code=>vm.runInContext(code,reloaded);
    for(const file of ['workflow.js','app.js'])reload(readFileSync(__dirname+'/ui/'+file,'utf8'));
    reloaded.state=JSON.parse(run('JSON.stringify(inboxState)'));
    reload("listing={snapshot:'snapshot',jobs:[],motifs:[],errors:[]};showInbox(state)");
    assert.equal(reload('selectedId()'),first);
    checkMotifHeader(get('view'),'Fuchs');
    assert(descendants(get('view')).some(el=>el.className==='briefText'));
    assert.equal(reload('currentOrder().request_id'),originalId);
    assert.equal(get('orderText').value,saved);
    const other={...reloaded.state.orders[0],puzzle_id:'pz-zweiter',request_id:'other',inputs:{brief:'Zweiter'}};
    reloaded.state={...reloaded.state,orders:[other,...reloaded.state.orders]};
    const panel=get('orderText');reload('showInbox(state)');
    assert.equal(get('orderText'),panel);
    reload("chooseMotif('pz-zweiter')");
    assert.equal(reload('selectedId()'),other.puzzle_id);
    checkMotifHeader(get('view'),'Zweiter');
    const title='Zweiter mit sehr langem Titel für die Versionsauswahl';
    reloaded.motif={puzzle_id:'pz-offen',title,label:title,versions:[],notes:[],current_job:null};
    reload("listing.motifs=[motif];chooseMotif(motif.puzzle_id)");
    assert.equal(reload('selectedId()'),reloaded.motif.puzzle_id);
    checkMotifHeader(get('view'),title);
    assert.equal(reload('currentOrder()'),undefined);
    assert.match(get('view').children[1].textContent,/nicht eindeutig/);
    reload('listing.motifs=[]');
    reload('chooseMotif(state.orders[1].puzzle_id)');assert.equal(get('orderText').value,saved);
    assert.equal(descendants(get('view')).filter(e=>e.id==='copyOrder').length,1);
    reloaded.confirm=()=>true;
    const original=reloaded.state,requests=[];
    reloaded.fetch=async path=>{
      requests.push(path);
      return new Response('{"error":"Antwort verloren"}',{status:503});
    };
    const generation='11111111-1111-4111-8111-111111111111';
    for(const action of ['receiptCancel','receiptRetry']){
      const state={...original,generations:{[first]:generation},
        orders:original.orders.map(o=>({...o,paused:true}))};
      reloaded.state=state;
      reload('showInbox(state)');
      await get(action).onclick();
      for(const step of ['scan','done']){
        reloaded.conflict={...state,generations:{[first]:'22222222-2222-4222-8222-222222222222'},
          orders:state.orders.map(o=>o.puzzle_id===first?{...o,step,result:step==='done'?{head:'b'.repeat(40)}:null}:o)};
        reload('showInbox(conflict)');
        assert.match(get('receiptState').textContent,/unklar/);
        assert.equal(get('copyOrder').hidden,true);
        assert.equal(get('orderText').value,'');
        assert.equal(reload('currentOrder().request_id'),originalId);
        assert.equal(reload('currentOrder().result'),state.orders.find(o=>o.puzzle_id===first).result);
      }
      reload('showInbox(state)');
      assert.equal(get('receiptCheck').hidden,true);
    }
    assert.deepEqual(requests,['/api/inbox/cancel','/api/inbox/retry']);
    reloaded.state=original;reload('showInbox(state)');
    await get('receiptCancel').onclick();
    assert.match(get('receiptState').textContent,/unklar/);
    assert.equal(get('copyOrder').hidden,true);
    reload("showInbox({...state,orders:[]});showInbox({...state,orders:state.orders.map(o=>({...o,request_id:'foreign'}))})");
    assert.equal(reload('currentOrder().request_id'),originalId);
    assert.equal(get('receiptCheck').hidden,false);
    reload('showInbox(state)');
    assert.equal(get('receiptCheck').hidden,true);
    let releasePoll;
    reloaded.fetch=()=>new Promise(resolve=>{releasePoll=resolve;});
    const late=reload('pollInbox()');
    reloaded.fetch=context.fetch;reloaded.confirm=()=>true;
    await get('receiptCancel').onclick();
    assert.equal(reload('draft.brief'),'Fuchs','restore the editable briefing without browser storage');
    releasePoll(new Response(JSON.stringify(reloaded.state)));
    await late;
    assert.equal(reload('currentOrder()'),undefined,'a pre-cancel status response cannot restore the receipt');
    get('executor').value='Codex';get('executor').onchange();
    assert(get('orderText').value.includes(first));
    assert.doesNotMatch(get('orderText').value,/Korrekturverbrauch klären|externe Originale/);
    assert.equal(starts,1);
    get('executor').value='ChatGPT';get('executor').onchange();
    await get('copyOrder').onclick();
    assert.equal(reload('selectedId()'),first);
    assert.notEqual(reload('currentOrder().request_id'),originalId);
    assert.equal(copied,get('orderText').value);
    const expired=await fetch(origin+'/api/inbox/cancel',{method:'POST',headers:{
      Origin:origin,'X-Workspace-Session':token,'Content-Type':'application/json'
    },body:JSON.stringify({puzzle_id:first,request_id:originalId})});
    assert(!expired.ok,'the old binding cannot cancel the new receipt');
    const live=reload('currentOrder()');
    reloaded.done={...live,result:{head:'b'.repeat(40)},step:'done'};
    reloaded.remote={remote_confirmed:true,jobs:[{id:'row',source:'remote',ref:'content/pw/'+first,puzzle_id:first,commit:'b'.repeat(40)}],
      motifs:[{puzzle_id:first,current_job:'row'}]};
    assert.equal(reload('resultJob(remote,done).id'),'row');
    assert.equal(reload("resultJob(remote,{...done,puzzle_id:'pz-fremd'})"),undefined);
    assert.equal(reload("resultJob(remote,{...done,result:{head:'c'.repeat(40)}})"),undefined);
    assert.equal(reload('resultJob({...remote,remote_confirmed:false},done)'),null);
    reloaded.remote.jobs[0].commit='c'.repeat(40);
    assert.equal(reload('resultJob(remote,done)'),undefined);
    reloaded.remote.jobs[0].receipt_ancestor=reloaded.done.result.head;
    assert.equal(reload('resultJob(remote,done).commit'),'c'.repeat(40));
    reloaded.fetch=()=>new Promise(resolve=>{releasePoll=resolve;});
    reload('showInbox({...inboxState,orders:[done]})');
    reload("newDraft();remember('brief','Ungesendeter Motivtext')");
    const kept=reload('generation');
    releasePoll(new Response(JSON.stringify(reloaded.remote)));
    await delay(20);
    assert.equal(reload('generation'),kept);
    assert.equal(reload('intent.brief'),'Ungesendeter Motivtext');
    reload("listing.completion={confirmed:true,completed_ids:[done.puzzle_id]}");
    assert.equal(reload('navigationRows()[0].remainder'),true);
    console.log(JSON.stringify(copied));return;
  }
  await until(()=>run('listing!==null'));
  // Pointerless synthetic legacy inputs now require a deliberate version choice.
  if(mode==='published')await run('open(listing.jobs.find(j=>j.revision==="r01").id)');
  else if(run('detail===null'))await run('open(listing.jobs[0].id)');
  if(mode==='parameters'){
    const get=id=>document.getElementById(id);
    const fields=()=>descendants(get('view'));
    const selector=()=>fields().find(el=>el.tag==='label'&&el.textContent==='Parameteralternative')?.children[0];
    const chooseMotif=()=>fields().find(el=>el.dataset.choice==='motif-a');
    const ready=()=>until(()=>chooseMotif()?.disabled===false);
    const prompt=()=>get('orderText').value;
    const executor=name=>{get('executor').value=name;get('executor').onchange();};
    const words=el=>descendants(el).map(child=>child.textContent||'').join('\n');
    async function search(){
      await get('refresh').onclick();
      await until(()=>get('load').hidden===false);
    }
    const adopt=()=>get('load').onclick();
    await until(()=>fields().some(el=>el.dataset.choice==='motif-b'&&!el.disabled));
    const multi=run('JSON.stringify(detail.facts.originals.record)');
    const offer=JSON.parse(multi);
    const motifs=offer.assets.filter(a=>a.role==='motif');
    assert.deepEqual(motifs.map(a=>a.id),['motif-a','motif-b','motif-c']);
    assert.equal(new Set(motifs.map(a=>a.file.sha256)).size,3);
    assert.equal(offer.selected.motif,null);
    assert.deepEqual(offer.parameters.approved,[]);
    assert.equal(offer.parameters.proposed.length,1);
    assert.equal(offer.parameters.proposed[0].format,'picross-raster-parameters-v2');
    assert.equal(chooseMotif().disabled,true);
    assert.match(words(get('view')),/Offene Ecke bei motif-a/);
    assert.match(words(get('view')),/Offene Ecke bei motif-c/);
    assert.equal(get('copyOrder').disabled,true);
    fields().find(el=>el.dataset.choice==='motif-b').onclick();
    for(const name of ['Codex','ChatGPT']){
      executor(name);
      await get('copyOrder').onclick();
      assert.equal(copied,prompt());
      assert.match(copied,/Motivvorlage motif-b und parameters\.proposed, Eintrag 1 .*per Raster-Sweep/);
      assert.ok(copied.includes('/blob/'+run('detail.commit')+'/'));
      assert.equal(run('JSON.stringify(detail.facts.originals.record)'),multi);
    }
    await search();
    assert.match(prompt(),/Motivvorlage motif-b/);
    await adopt();
    await ready();
    assert.equal(run('intent.selection'),undefined);
    assert.equal(get('executor').value,'ChatGPT');
    assert.equal(get('workrootField').hidden,true);
    assert.equal(JSON.parse(stored.get('pw-options')).merge,false);
    executor('Codex');
    assert.equal(get('copyOrder').disabled,true,'executor cannot replace motif choice');
    assert.equal(get('workrootField').hidden,false);
    assert.equal(get('workroot').value,'E:/Synthetic');
    executor('ChatGPT');
    assert.equal(selector(),undefined,'one option with two imports has no select');
    assert.match(get('orderStatus').textContent,/Motivvorlage wählen/);
    const record=run('JSON.stringify(detail.facts.originals.record)');
    chooseMotif().onclick();
    assert.equal(run('intent.parameter'),undefined);
    await get('copyOrder').onclick();
    assert.equal(copied,prompt());
    assert.match(copied,/blob\/[a-f0-9]{40}\/content\/authoring\/pz-current\/current\/record\.json/);
    assert.match(copied,/Motivvorlage motif-a.*parameters\.proposed.*Eintrag 1/);
    const chat=copied, beforeSwitch=run('JSON.stringify(intent)'), requestCount=fetched.length;
    executor('Codex');
    assert.match(prompt(),/Lokale Codex-Arbeitswurzel: E:\/Synthetic/);
    await get('copyOrder').onclick();
    assert.equal(copied,prompt());
    executor('ChatGPT');
    assert.equal(prompt(),chat);
    assert.equal(run('JSON.stringify(intent)'),beforeSwitch);
    assert.equal(fetched.length,requestCount);
    assert.doesNotMatch(copied,/actual_crop|protected_features|\bimports\b/);
    assert.equal(run('JSON.stringify(detail.facts.originals.record)'),record);
    const original=get('technicalDetails');
    assert(!original.open);
    await descendants(original).find(el=>el.textContent==='Übergabedaten kopieren').onclick();
    assert.equal(JSON.parse(copied).facts.originals.record.parameters.proposed[0].imports.length,2);
    assert.match(words(get('view')),/Breite: ungefähr 20 Zellen · Untergrenze: 18 · Obergrenze: 21/);
    assert.match(words(get('view')),/Erlaubte Beschnittseiten: links, rechts/);
    const mode=get('nextActionMode');
    mode.value='rework';mode.onchange();
    assert.equal(get('executor').value,'Codex','motif correction uses target step 2');
    const correction=get('correctionBase');correction.value='motif-a';correction.onchange();
    const feedback=get('correctionFeedback');feedback.value='Kontur {A} ergänzen';feedback.oninput();
    assert.match(prompt(),/Kontur \{A\} ergänzen/);
    assert.match(prompt(),/Korrektur von motif-a ·/);
    assert.match(get('selectionStatus').textContent,/Korrekturgrundlage: motif-a ·/);
    assert.match(correction.children.find(option=>option.value==='motif-a').textContent,/^motif-a · /);
    await until(()=>run('readyImages.has("reveal-a")'));
    correction.value='reveal-a';correction.onchange();
    assert.equal(get('executor').value,'ChatGPT','reveal correction uses step 1 preference from motif_review');
    assert.equal(get('workrootField').hidden,true);
    assert.equal(prompt(),'','image correction is bound only by start');
    assert.equal(get('copyOrder').disabled,false,get('orderStatus').textContent);
    let body=run('startBody()');
    assert.equal(body.candidate,'reveal-a');assert.equal(body.action,'rework');
    assert.equal(body.inputs.feedback,'Kontur {A} ergänzen');
    const intentBefore=run('JSON.stringify(intent)');
    executor('Codex');
    assert.equal(run('JSON.stringify(intent)'),intentBefore);
    assert.equal(run('personal.executors[2]'),'Codex','target phase switch does not rewrite source-phase preference');
    assert.match(prompt(),/Schritt 1/);assert.match(prompt(),/reveal-a/);
    assert.doesNotMatch(prompt(),/PW_REMOTE|PW_IMPORT|Draft-PR|Endabnahme/);
    await get('copyOrder').onclick();assert.equal(copied,prompt());
    executor('ChatGPT');
    correction.value='motif-a';correction.onchange();
    assert.equal(get('executor').value,'Codex');
    executor('ChatGPT');
    assert.equal(prompt(),'','creative order becomes copyable after successful activation');
    assert.equal(get('copyOrder').textContent,'Auftrag starten und kopieren');
    assert.equal(feedback.value,'Kontur {A} ergänzen');
    assert.doesNotMatch(prompt(),/gebe Motivvorlage/);
    mode.value='assessment';mode.onchange();
    assert.deepEqual(get('correctionBase').children.map(option=>option.value),['','motif-a']);
    assert.equal(get('correctionFeedback').hidden,true);
    assert.equal(get('copyOrder').disabled,false,get('orderStatus').textContent);
    body=run('startBody()');
    assert.equal(body.candidate,'motif-a');assert.equal(body.action,'assessment');
    assert.equal(body.inputs.feedback,'');
    executor('Codex');
    assert.equal(get('copyOrder').disabled,false,get('orderStatus').textContent);
    assert.match(prompt(),/neu (?:sichten und )?bewerten|Neubewertung/);
    assert.match(prompt(),/motif-a/);
    assert.doesNotMatch(prompt(),/Kontur \{A\} ergänzen|PW_REMOTE|PW_IMPORT|Draft-PR|Endabnahme|gebe Motivvorlage/);
    await get('copyOrder').onclick();assert.equal(copied,prompt());
    run("intent.selection='reveal-a';intent.kind='reveal';updatePrompt()");
    assert.equal(get('copyOrder').disabled,true,'a selected previous reveal is no assessment target');
    assert.match(get('orderStatus').textContent,/offen|Neubewertung|bewerten|Bild/);
    correction.value='motif-a';correction.onchange();
    assert.equal(get('copyOrder').disabled,false,get('orderStatus').textContent);
    run(`
     const probe=node('div');probe.id='assessmentProbe';$('view').append(probe);
     for(const [target,id] of [['reveal-a','foreign'],['motif-a','current']]){
      detail.facts.candidates[target].findings.push({id,criterion:'synthetic',binding:id,eligible:true,
       description:'Synthetic assessment scope',result:'Warnung',decision:null});
      findingControls(probe,detail,target);
     }
    `);
    const findingGroups=descendants(get('assessmentProbe')).filter(el=>el.tag==='fieldset');
    const checks=findingGroups.map(group=>descendants(group).find(el=>el.type==='checkbox'));
    const treatments=findingGroups.map(group=>descendants(group).find(el=>el.tag==='textarea'));
    checks[0].checked=true;checks[0].onchange();
    assert.equal(get('copyOrder').disabled,true,'assessment cannot declare a finding on the selected earlier reveal');
    assert.match(get('orderStatus').textContent,/Neubewertung|Befund|gehört|andere/);
    executor('ChatGPT');
    assert.equal(get('copyOrder').disabled,true,'Inbox and Codex enforce the same assessment scope');
    checks[0].checked=false;checks[0].onchange();
    checks[1].checked=true;checks[1].onchange();
    treatments[1].value='Aktuelle Kontur bewusst behalten';treatments[1].oninput();
    assert.equal(get('copyOrder').disabled,false,get('orderStatus').textContent);
    const assessmentFindings=JSON.parse(run('startBody().findings'));
    assert.deepEqual(assessmentFindings,{current:{accepted:true,treatment:'Aktuelle Kontur bewusst behalten'}});
    assert.equal(run('intent.findings.foreign.accepted'),false,'unchanged foreign controls remain in the UI');
    executor('Codex');
    assert.match(prompt(),/Aktuelle Kontur bewusst behalten/);assert.doesNotMatch(prompt(),/"Befund":"foreign"/);
    run("detail.facts.candidates['reveal-a'].findings.pop();detail.facts.candidates['motif-a'].findings.pop();delete intent.findings;$('assessmentProbe').replaceChildren();updatePrompt()");
    executor('ChatGPT');
    mode.value='resume';mode.onchange();
    assert.equal(get('executor').value,'ChatGPT');
    assert.equal(get('copyOrder').textContent,'Auftrag starten und kopieren');
    assert.equal(prompt(),'','the ChatGPT resume prompt requires a bound order');
    executor('Codex');
    assert.match(prompt(),/offene Arbeit.*Schritt 2.*fortsetzen/);
    assert.doesNotMatch(prompt(),/gebe Motivvorlage/);
    executor('ChatGPT');
    mode.value='continue';mode.onchange();
    assert.equal(get('copyOrder').disabled,true,'a correction basis is never a motif approval');
    executor('Codex');
    chooseMotif().onclick();
    await search();
    assert.match(prompt(),/parameters\.proposed.*Eintrag 1/);
    await adopt();
    await ready();
    assert.equal(run('intent.selection'),undefined);
    assert.equal(get('copyOrder').disabled,true);
    chooseMotif().onclick();
    assert.equal(get('copyOrder').disabled,true,'multiple options require deliberate choice');
    const select=selector();
    assert.equal(select.children[0].value,'');
    assert.match(select.children[1].textContent,/Alternative 1.*Breite ungefähr 20/);
    assert.match(select.children[2].textContent,/Alternative 2.*Breite exakt 19/);
    function selectOption(index){
      select.value=String(index);select.onchange();
      return words(fields().find(el=>el.children.some(child=>child.children.includes(select))).children[1]);
    }
    const first=selectOption(0);
    assert.match(first,/Höhe: offen · Untergrenze: 18 · Obergrenze: 26/);
    assert.match(first,/Erlaubte Beschnittseiten: links, rechts/);
    assert.match(first,/Kontur A/);
    assert.doesNotMatch(first,/Silhouette B/);
    const second=selectOption(1);
    assert.match(second,/Vordergrundfarben: offen · Untergrenze: 2 · Obergrenze: 3/);
    assert.match(second,/Erlaubte Beschnittseiten: keine/);
    assert.match(second,/Silhouette B/);
    assert.doesNotMatch(second,/Kontur A/);
    assert.match(prompt(),/parameters\.proposed.*Eintrag 2/);
    const oldPrompt=prompt();
    executor('ChatGPT');
    assert.equal(run('intent.parameter'),1);
    assert.match(prompt(),/parameters\.proposed.*Eintrag 2/);
    executor('Codex');
    assert.equal(prompt(),oldPrompt);
    await search();
    assert.equal(prompt(),oldPrompt,'passive search keeps choice and fixed source');
    run('details.clear();pictures.clear();pictureBytes=0');
    holdDetail=true;releaseDetail=null;
    const stale=run('open(active.id)');
    await until(()=>releaseDetail!==null);
    await adopt();
    await ready();
    releaseDetail();await stale;
    assert.notEqual(run('detail.commit'),oldPrompt.match(/blob\/([a-f0-9]{40})/)[1]);
    assert.equal(run('intent.selection'),undefined);
    assert.equal(run('intent.parameter'),undefined);
    assert.equal(get('copyOrder').disabled,true);
    assert.match(selector().children[1].textContent,/Alternative 1.*Breite exakt 19/);
    chooseMotif().onclick();
    assert.equal(get('copyOrder').disabled,true,'reordering never transfers old parameter choice');
    await search();await adopt();
    await until(()=>run('detail?.facts.originals.record.parameters.proposed.length===0&&readyImages.has("motif-a")'));
    assert.equal(chooseMotif(),undefined,'a motif without parameters is a correction draft');
    assert.equal(selector(),undefined);
    assert.equal(get('copyOrder').disabled,true);
    assert.match(words(get('view')),/Parametervorschlag für die Motivwahl fehlt/);
    const draftMode=get('nextActionMode');draftMode.value='rework';draftMode.onchange();
    assert(get('correctionBase').children.some(option=>option.value==='motif-a'),'draft remains available for correction');
    run('dispose()');
    const reopened=vm.createContext({...context,bound:run('detail'),fetch:()=>new Promise(()=>{})});
    const read=code=>vm.runInContext(code,reopened);
    read(readFileSync(__dirname+'/ui/workflow.js','utf8'));
    read(readFileSync(__dirname+'/ui/app.js','utf8'));
    read('$("view").replaceChildren();workflow($("view"),bound)');
    assert.equal(JSON.parse(stored.get('pw-options')).merge,false);
    assert.equal(get('executor').value,'Codex');
    assert.equal(get('workroot').value,'E:/Synthetic');
    get('nextActionMode').value='rework';get('nextActionMode').onchange();
    get('correctionBase').value='motif-a';get('correctionBase').onchange();
    assert.equal(get('executor').value,'ChatGPT');
    assert.equal(get('workrootField').hidden,true);
    return;
  }
  if(mode==='removal'){
    await until(()=>run('detail!==null'));
    const target=run('listing.jobs.find(j=>j.source==="remote"&&j.ref==="content/pw/pz-workspace-test")');
    assert.equal(document.getElementById('jobs').children.length,1,'one motif despite source/ref/revision duplicates');
    assert.equal(run('currentMotif().versions.length'),2);
    assert.equal(run('currentMotif().versions[0].source_label'),'Remote');
    await assert.rejects(run('removalPost("preview",{job_id:active.puzzle_id,snapshot:listing.snapshot})'));
    await run(`open(${JSON.stringify(target.id)})`);
    const removeButton=()=>descendants(document.getElementById('view')).findLast(e=>e.textContent==='Produktion entfernen');
    assert.equal(removeButton().disabled,true,'automatic remote opening is no explicit removal source');
    run('intent.feedback="unsent old source"');
    document.getElementById('jobSource').value=target.id;
    document.getElementById('jobSource').onchange();
    await until(()=>run('detail!==null&&remoteExplicit'));
    assert.equal(run('intent.feedback'),'unsent old source','explicit same source preserves inputs');
    assert.equal(removeButton().disabled,false);
    await run('previewRemoval({job_id:active.id,snapshot:listing.snapshot})');
    const nodes=()=>descendants(document.getElementById('removalBody'));
    assert(nodes().some(e=>e.textContent==='r01, r02'));
    assert(nodes().some(e=>e.textContent?.includes('unsent old source')));
    assert(nodes().some(e=>e.textContent==='refs/heads/content/pw/pz-workspace-test'));
    const input=nodes().find(e=>e.id==='removalConfirmation');
    const button=nodes().find(e=>e.textContent==='Remote-Branch jetzt entfernen');
    assert.equal(button.disabled,true);
    input.value='main';input.oninput();assert.equal(button.disabled,true);
    input.value=target.ref;input.oninput();assert.equal(button.disabled,false);
    await button.onclick();
    assert(nodes().some(e=>e.textContent==='Remote-Branch entfernt'));
    assert.equal(run('intent.feedback'),undefined);
    const optional=nodes().find(e=>e.type==='checkbox');assert.equal(optional.checked,false);
    assert(nodes().find(e=>e.textContent==='Lokale Bereinigung vorprüfen').disabled);
    assert(nodes().some(e=>e.textContent?.includes('offene Lieferungen bleiben in der aktiven Auswahl sichtbar')));
    assert(nodes().some(e=>e.textContent?.includes('In main registrierte Rätsel sind aus der aktiven Produktion ausgeblendet')));
    assert(!run('listing.jobs.some(j=>j.source==="local")'),'local remainder is diagnostic only');
    assert(!run('listing.jobs.some(j=>j.source==="remote"&&j.ref==="content/pw/pz-workspace-test")'));
    console.log('P2 controller: exact branch/revisions, typed confirmation, real HTTP deletion, local remainder and default-off cleanup passed. No browser-rendering claim.');
    return;
  }
  if(mode==='published'){
    await until(()=>run('detail!==null'));
    const sample=structuredClone(run('detail'));
    await checkOpenInputs(run('listing'),sample);
    await checkSwitches(run('listing'),sample);
    sample.assets=[];
    sample.facts.originals.record.info={draft:{text:'Alt',kind:'fact',sources:[]}};
    await checkEditorialPublication(run('listing'),sample);
    const first=run('active.id'),second=run('listing.jobs.find(j=>j.revision==="r02").id');
    assert.equal(document.getElementById('jobs').children.length,1);
    const labels=document.getElementById('jobs').children.map(el=>el.textContent);
    assert.equal(new Set(labels).size,1);
    assert.equal(run('currentMotif().versions.length'),2);
    assert(document.getElementById('version').children.some(e=>e.textContent.includes('r02')));
    assert(!readFileSync(__dirname+'/ui/index.html','utf8').includes('id="jobList"'));
    const fields=()=>descendants(document.getElementById('view'));
    const input=label=>{
      const wrap=fields().find(el=>el.tag==='label'&&el.textContent===label);
      return wrap.htmlFor?document.getElementById(wrap.htmlFor):descendants(wrap).find(el=>['input','select','textarea'].includes(el.tag));
    };
    const originals=()=>fields().filter(el=>el.tag==='details'&&el.children.some(c=>['Technische Details & vollständige Übergabedaten','Veröffentlichtes Motivbriefing'].includes(c.textContent)));
    assert.equal(originals().length,2);assert(originals().every(el=>!el.open),'originals start closed');
    originals()[0].open=true;assert(!originals()[1].open,'independent disclosure');
    assert.equal(input('Breite').value,'18');
    assert.equal(input('Höhe').value,'18');
    assert(!fields().some(el=>el.textContent==='Zellen'),'unit only in legend');
    assert(fields().some(el=>el.tag==='legend'&&el.textContent==='Rastergröße in Zellen'));
    assert(fields().some(el=>el.tag==='legend'&&el.textContent==='Rasterfarben'));
    const removal=label=>fields().find(el=>el.tag==='label'&&el.children.some(c=>c.textContent===` ${label} ausdrücklich aufheben`)).children[0];
    removal('Breite').checked=true;removal('Breite').onchange();
    assert.equal(input('Breite').disabled,true);assert.equal(input('Breite').value,'');
    assert.equal(input('Höhe').value,'18');assert.equal(input('Höhe').disabled,false);
    assert(run('intent.removeGrid.width'));assert.equal(run('PW.publishedGrid(detail).width'),'18');
    removal('Breite').checked=false;removal('Breite').onchange();
    assert.equal(input('Breite').value,'18');
    removal('Höhe').checked=true;removal('Höhe').onchange();
    assert.equal(input('Höhe').value,'');assert.equal(input('Breite').value,'18');
    removal('Höhe').checked=false;removal('Höhe').onchange();
    assert(fields().some(el=>el.tag==='div'&&el.textContent?.includes('<script>')),'brief is a text node');
    assert(!fields().some(el=>el.tag==='script'),'no active package markup');
    run("intent.findings={first:{accepted:true,treatment:'Eigener Text'}}");
    input('Breite').value='21';input('Breite').oninput();
    assert.equal(run('intent.grid.width'),'21');
    await document.getElementById('refresh').onclick();
    await until(()=>document.getElementById('load').hidden===false);
    assert.equal(input('Breite').value,'21','refresh retains active intent');
    assert.equal(run('intent.findings.first.treatment'),'Eigener Text');
    await document.getElementById('load').onclick();
    await until(()=>run('detail!==null'));
    assert.equal(input('Breite').value,'27','explicit snapshot load opens current handoff and resets intent');
    assert.equal(run('intent.findings'),undefined);
    assert(originals().every(el=>!el.open),'reload closes both originals');
    run('details.clear();pictures.clear();pictureBytes=0');
    holdDetail=true;
    const stale=run('open(listing.jobs[0].id)');
    await until(()=>releaseDetail!==null);
    await run('open(listing.jobs.find(j=>j.revision==="r02").id)');
    assert.equal(input('Breite').value,'27');
    assert(originals().every(el=>!el.open),'revision switch closes both originals');
    releaseDetail();await stale;
    assert.equal(input('Breite').value,'27','late old detail cannot replace source values');
    context.originalInbox=run('inboxState');
    run("inboxState={orders:[],drafts:{},new_flow:'pw-raster/v2',bindings:{}};newDraft()");input('Motiv').value='Local draft';input('Motiv').oninput();
    const enter=(name,value)=>{const el=input(name);el.value=value;el.oninput();};
    const select=(name,value)=>{const el=input(name);el.value=value;el.onchange();};
    const blocked=()=>document.getElementById('copyOrder').disabled;
    const spin=(name,key)=>input(name).onkeydown({key,preventDefault(){}});
    assert.equal(input('Breite').value,'');
    assert.equal(input('Höhe').value,'');
    assert.equal(input('Maßvorgabe').value,'approx');
    assert.equal(input('Farbvorgabe').value,'approx');
    spin('Höhe','ArrowDown');assert.equal(input('Höhe').value,'1');
    enter('Höhe','51');assert(blocked());
    enter('Höhe','');enter('Breite','abc');assert(blocked());
    enter('Breite','50');spin('Breite','ArrowUp');assert.equal(input('Breite').value,'50');
    enter('Breite','33');
    enter('Farbzahl','1');assert(blocked());
    select('Farbvorgabe','exact');assert(!blocked());
    select('Farbmodus','color');assert(blocked());
    enter('Farbzahl','');spin('Farbzahl','ArrowUp');assert.equal(input('Farbzahl').value,'2');
    select('Maßvorgabe','exact');assert(!blocked());
    const mode=input('Farbmodus'),count=input('Farbzahl');
    mode.value='color';mode.onchange();count.value='3';count.oninput();
    mode.value='mono';mode.onchange();
    assert.equal(count.value,'');
    assert.doesNotMatch(document.getElementById('orderText').value,/Vordergrundfarben/);
    mode.value='color';mode.onchange();
    assert.equal(count.value,'');
    fields().find(el=>el.textContent==='3 wieder einsetzen').onclick();
    assert.equal(count.value,'3');
    assert.equal(input('Farbvorgabe').value,'exact');
    assert(!blocked());
    const beforeReopen=document.getElementById('orderText').value;
    assert.match(beforeReopen,/Breite: exakt 33 Zellen/);
    run('inboxState.bindings=null;updatePrompt()');assert(!blocked());
    assert.equal(document.getElementById('orderText').value,beforeReopen);
    run('inboxState.bindings={};updatePrompt()');
    const draftId=run('draft.id');
    await run('open(listing.jobs[0].id)');
    assert.equal(input('Breite').value,'21','bound edit survives the local draft without taking its width');
    assert.equal(run('intent.findings.first.treatment'),'Eigener Text');
    run(`newDraft(${JSON.stringify(draftId)})`);assert.equal(input('Breite').value,'33');
    descendants(document.getElementById('draftList')).find(el=>el.textContent==='Entwurf verwerfen').onclick();
    assert.equal(run('drafts.length'),0);
    document.getElementById('undoDraft').onclick();
    assert.equal(input('Breite').value,'33');
    assert.equal(input('Höhe').value,'');
    assert.equal(input('Farbzahl').value,'3');
    assert.equal(document.getElementById('orderText').value,beforeReopen);
    assert.equal(run('drafts.length'),1);
    assert.equal(document.getElementById('undoDraft').onclick,null);
    const {pwLine}=await import('../plan_web/site/report.mjs');
    const beforeIdeas=stored.get('pw-briefs'),options=stored.get('pw-options');
    const originalId=run('draft.id'),startCount=starts;
    const previousFetch=context.fetch;
    context.fetch=(path,options)=>{
      assert(!path.startsWith('/api/inbox/'),'no binding or order request');
      return previousFetch(path,options);
    };
    for(const bad of ['',' \t\t\t\t','x\t\t0\t\t','x\t\t\t51\t','x\t\t1.5\t\t','x\t\t\t\tblue',
                      'x\t\t\t','x\t\t\t\t\t','x\t\t\t\t\n','x\\q\t\t\t\t','x\tbad\\\t\t\t']){
      context.navigator.clipboard.readText=async()=>bad;
      await document.getElementById('pasteIdea').onclick();
      assert(document.getElementById('ideaDialog').open);
      assert(document.getElementById('ideaError').textContent);
      document.getElementById('cancelIdea').onclick();
      assert.equal(run('draft.id'),originalId);
      assert.equal(stored.get('pw-briefs'),beforeIdeas);
    }
    for(const [name,hint,width,height,mode] of [
      ['Singzikade','Flügel',15,20,'mono'],[' 星\t\\n ','a\r\nb\\',1,50,'color'],
      ['A','',null,20,''],['B','',1,null,''],['C','',null,null,'']
    ]){
      const line=pwLine({name,hint,width,height,mode});
      context.navigator.clipboard.readText=async()=>line;
      await document.getElementById('pasteIdea').onclick();
      const saved=JSON.parse(stored.get('pw-briefs'));
      assert.equal(saved.length,2);
      assert.deepEqual(saved[0],JSON.parse(beforeIdeas)[0]);
      const idea=saved[1];
      assert.notEqual(idea.id,originalId);
      assert.deepEqual(idea,{id:idea.id,localStart:true,brief:name,notes:hint,grid:{width:String(width??''),height:String(height??''),mode}});
      run('newDraft('+JSON.stringify(idea.id)+')');
      assert.equal(input('Motiv').value,name);
      await document.getElementById('copyOrder').onclick();
      assert.equal(copied,document.getElementById('orderText').value);
      assert(copied.includes(idea.id));
      assert.equal(input('Motivhinweise').value,hint);
      assert.equal(input('Maßvorgabe').value,'approx');
      assert.equal(input('Farbzahl').value,'');
      assert.equal(stored.get('pw-options'),options);
      assert.equal(starts,startCount);
      descendants(document.getElementById('draftList')).find(el=>el.textContent==='Entwurf verwerfen').onclick();
      run('newDraft('+JSON.stringify(originalId)+')');
    }
    context.fetch=previousFetch;
    run('inboxState=originalInbox');
    descendants(document.getElementById('draftList')).find(el=>el.textContent==='Entwurf verwerfen').onclick();
    await run('chooseMotif(listing.motifs[0].puzzle_id)');
    assert.equal(run('drafts.length'),0);
    assert.equal(input('Breite').value,'27');
    run('detail.facts.published={...detail.facts.published,proposed:{free:"Original survives"},approved:[]}');
    const ambiguous=new Element('section');context.ambiguous=ambiguous;
    run('publishedContext(ambiguous,detail)');
    assert(descendants(ambiguous).filter(el=>el.tag==='details').every(el=>!el.open),'free forms never auto-open');
    assert(descendants(ambiguous).some(el=>el.textContent?.includes('Keine eindeutigen Einzelwerte')));
    const corridor={format:'picross-raster-parameters-v1',constraints:{
      width:{kind:'approximate',target:20,minimum:null,maximum:null},
      height:{kind:'open',target:null,minimum:null,maximum:null},
      foreground_colors:{kind:'exact',target:2,minimum:null,maximum:null}},
      imports:[{width:20,height:25,mode:'color',foreground_colors:2,method:'area',fit:'contain',actual_crop:[0,0,80,100]}],
      derivation:{cell_edits:true,empty_edge_crop:['left','top'],protected_features:['TEST ONLY outline']}};
    run(`detail.facts.published={...detail.facts.published,approved:[${JSON.stringify(corridor)}],proposed:[]}`);
    assert.equal(run('JSON.stringify(PW.publishedGrid(detail))'),'{}','rich corridor never becomes false exact prefill');
    const rich=new Element('section');context.rich=rich;run('publishedContext(rich,detail)');
    const words=descendants(rich).map(el=>el.textContent||'').join('\n');
    assert(words.includes('Breite: ungefähr 20')&&words.includes('Höhe: offen')&&words.includes('Vordergrundfarben: exakt 2'));
    assert(words.includes('TEST ONLY outline'),'protected features stay visible');
    run('technicalDetails(rich,detail)');
    assert(descendants(rich).some(el=>el.tag==='textarea'&&el.value?.includes('actual_crop')),'complete parameter originals survive in copyable technical details');
    // #1054: a v2 size range shows automatic crop and trimming instead of crop sides.
    const range={format:'picross-raster-parameters-v2',constraints:corridor.constraints,mode:'color',
      methods:['area'],source_crop:null,derivation:{cell_edits:true,protected_features:['TEST ONLY outline']}};
    run(`detail.facts.published={...detail.facts.published,approved:[${JSON.stringify(range)}],proposed:[]}`);
    assert.equal(run(`PW.parameterOptions([${JSON.stringify(range)}]).length`),1,'complete v2 options are selectable');
    assert.equal(run(`PW.parameterOptions([${JSON.stringify({...range,methods:[]})}]).length`),0);
    const ranged=new Element('section');context.ranged=ranged;run('publishedContext(ranged,detail)');
    const rangeWords=descendants(ranged).map(el=>el.textContent||'').join('\n');
    assert(rangeWords.includes('Breite: ungefähr 20')&&rangeWords.includes('Modus: farbig'));
    assert(rangeWords.includes('Zuschnitt automatisch auf den Motivinhalt')&&
      rangeWords.includes('immer entfernt (Breite, Höhe), auch unter die Untergrenze'));
    assert(!rangeWords.includes('Erlaubte Beschnittseiten'));

    // Completion snapshots exercise controller adoption around real detail reads.
    const base=run('JSON.parse(JSON.stringify(listing))');
    const done=base.jobs.find(j=>j.revision==='r01'),remaining=base.jobs.find(j=>j.revision==='r02');
    const completion={confirmed:true,main_commit:'c'.repeat(40),hidden_count:2,
      completed_ids:[done.puzzle_id],note:'Registrierte Rätsel sind ausgeblendet.'};
    const nextId='pz-next-open';
    const next={...base,snapshot:'pw-done-next-id',jobs:[{...remaining,puzzle_id:nextId}],
      motifs:[{...base.motifs[0],puzzle_id:nextId,title:'Nächste offene Produktion',label:nextId,current_job:null}],
      completion};
    await run(`open(${JSON.stringify(done.id)})`);
    await until(()=>cards().length===3&&cards().every(c=>descendants(c).some(el=>el.tag==='img')));
    input('Breite').value='24';input('Breite').oninput();
    const keptView=document.getElementById('view').children,keptGeneration=run('generation');
    const keptImages=cards().map(c=>descendants(c).find(el=>el.tag==='img').src);
    context.completionSnapshot=next;
    await run('checkSources(completionSnapshot)');
    assert.equal(run('active.id'),done.id,'passive completed-list refresh retains the bound source');
    assert.equal(run('generation'),keptGeneration,'passive refresh never disposes active images');
    assert.equal(document.getElementById('view').children,keptView);
    assert.deepEqual(cards().map(c=>descendants(c).find(el=>el.tag==='img').src),keptImages);
    assert.equal(input('Breite').value,'24','unsent input survives filtered refresh');
    assert.equal(document.getElementById('load').hidden,false);
    document.getElementById('load').onclick();
    assert.equal(document.getElementById('jobs').value,nextId);
    assert.equal(run('active'),null);
    assert(fields().some(el=>el.textContent==='Nächste offene Produktion'));
    assert.equal(document.getElementById('sourceStatus').textContent,run('sourceStatus(completionSnapshot)'));
    assert.doesNotMatch(document.getElementById('sourceStatus').textContent,/Registriert|registriert|pz-|Produktion/);

    context.completionSnapshot=base;run('adopt(completionSnapshot)');
    await run(`open(${JSON.stringify(done.id)})`);
    const offline={...base,mode:'remote',remote_confirmed:false,synced_at:'2026-11-14T12:00:00Z',
      sync_error:'Offline test',completion:{confirmed:false,completed_ids:[],note:'Veralteter Listenstand'},
      update:{state:'error',error:'Offline test'}};
    context.completionSnapshot=offline;await run('checkSources(completionSnapshot)');
    assert.equal(document.getElementById('copyOrder').disabled,true,'offline observation blocks a fresh cloud follow-up');
    assert.equal(run('active.id'),done.id);
    assert.equal(document.getElementById('load').hidden,true,'failed refresh retains the existing snapshot');
    assert(document.getElementById('orderStatus').textContent.includes('Remote nicht aktuell bestätigt'));
    assert(document.getElementById('sourceStatus').textContent.includes('letzter Cache'));
    assert.doesNotMatch(document.getElementById('sourceStatus').textContent,/Offline test|Veralteter Listenstand/);
    assert.match(document.getElementById('error').textContent,/Offline test/);

    run('newDraft()');input('Motiv').value='Keep this local brief';input('Motiv').oninput();
    input('Breite').value='33';input('Breite').oninput();
    const keptDraft=run('draft.id');
    const draftView=document.getElementById('view').children,draftGeneration=run('generation');
    const reference=fields().find(el=>el.type==='file'),bytes=Uint8Array.of(1,2,3);
    reference.files=[{name:'local-reference.png',size:bytes.length,arrayBuffer:async()=>bytes.buffer}];
    await reference.onchange();
    assert.equal(run('draft.reference.sha256'),createHash('sha256').update(bytes).digest('hex'));
    const keptDraftStorage=stored.get('pw-briefs');
    const empty={...base,snapshot:'pw-done-empty',jobs:[],motifs:[],completion:{...completion,completed_ids:[done.puzzle_id]}};
    context.completionSnapshot=empty;await run('checkSources(completionSnapshot)');document.getElementById('load').onclick();
    assert.equal(run('draft.id'),keptDraft,'an active local draft survives explicit adoption');
    assert.equal(input('Motiv').value,'Keep this local brief');
    assert.equal(input('Breite').value,'33');
    assert.equal(document.getElementById('view').children,draftView,'snapshot adoption preserves the entire active draft form');
    assert.equal(run('generation'),draftGeneration);
    assert.equal(run('intent.inputImage'),'local-reference.png','selected local reference stays bound to the untouched form');
    assert.equal(document.getElementById('jobs').children[0].textContent,'Keine offenen Produktionen');
    assert.equal(stored.get('pw-briefs'),keptDraftStorage);

    context.completionSnapshot=base;run('adopt(completionSnapshot)');
    await run(`open(${JSON.stringify(done.id)})`);
    run('details.clear();pictures.clear();pictureBytes=0');
    holdDetail=true;releaseDetail=null;
    const lateCompleted=run('open(active.id)');await until(()=>releaseDetail!==null);
    context.completionSnapshot=empty;await run('checkSources(completionSnapshot)');document.getElementById('load').onclick();
    releaseDetail();await lateCompleted;
    assert.equal(run('active'),null);assert.equal(run('detail'),null);assert.equal(run('draft'),null);
    assert.equal(document.getElementById('jobs').value,'');
    assert.equal(document.getElementById('versions').hidden,true);
    assert(fields().some(el=>el.textContent==='Keine offenen Produktionen'));
    assert.equal(cards().length,0,'late completed detail cannot resurrect the removed view');
    assert.equal(stored.get('pw-briefs'),keptDraftStorage,'saved drafts survive completion of all published work');
    assert.equal(run('drafts.length'),1);
    assert.equal(document.getElementById('sourceStatus').textContent,run('sourceStatus(completionSnapshot)'));
    assert.doesNotMatch(document.getElementById('sourceStatus').textContent,/registriert|pz-|Produktion/);
    run('adopt(completionSnapshot)');
    assert.equal(run('draft'),null,'empty adoption never resurrects a saved text');
    assert.equal(run('drafts.length'),1,'stored text remains explicitly reachable');
    // PW-FINAL-UI-A: status and navigation use the actual controller with synthetic rows.
    const remote={...base,mode:'remote',remote_confirmed:true,synced_at:'2026-12-04T11:40:34Z',
      sync_error:null,completion:{confirmed:true,completed_ids:['pz-registered'],note:'Katalognotiz pz-registered'},errors:[]};
    const syntheticMotif=id=>({...base.motifs[0],puzzle_id:id,title:id,label:id,current_job:null,versions:[],notes:[]});
    const bound={...remote,snapshot:'ui-bound',jobs:[],motifs:['pz-finished','pz-open','pz-registered'].map(syntheticMotif)};
    context.uiBound=bound;
    run("showFinal([{job:'pz-finished',step:'done',label:'not a localized status'}]);lastSelection='pz-finished';adopt(uiBound)");
    assert.equal(run('selectedId()'),'pz-open','saved completed ID is not reopened');
    const exact='Remote zuletzt geladen: '+new Date(remote.synced_at).toLocaleString('de-DE');
    assert.equal(document.getElementById('sourceStatus').textContent,exact);
    context.uiStatus={...bound,update:{state:'running',elapsed_seconds:3}};
    await run('checkSources(uiStatus)');
    assert.equal(document.getElementById('sourceStatus').textContent,'Git-Quellen werden gesucht · 3 Sekunden');
    context.uiStatus={...bound,update:{state:'done'}};
    await run('checkSources(uiStatus)');
    assert.equal(document.getElementById('sourceStatus').textContent,exact,'same snapshot refresh ends search');
    assert.equal(run("sourceStatus({...uiBound,mode:'local'})"),'Nur lokale Gitstände');
    context.uiStatus={...bound,snapshot:'ui-pending',motifs:[syntheticMotif('pz-new')]};
    await run('checkSources(uiStatus)');
    assert.equal(document.getElementById('sourceStatus').textContent,exact+' · Neuer Stand noch nicht geladen');
    const mixed=[
      {job:'pz-finished',step:'done',label:'history',merge:'a'},
      {job:'pz-draft',step:'draft',label:'draft',resume:false},
      {job:'pz-running',step:'ci',label:'running',running:true},
      {job:'pz-retire',step:'retire',label:'retire',merge:'a',resume:true,events:[['now','retire']]},
      {job:'pz-retire-note',step:'retire-note',label:'retire-note',merge:'a'},
      {job:'pz-close-note',step:'close-note',label:'close-note',merge:'a'}];
    context.uiMixed=mixed;
    const generationBefore=run('generation');
    run('showFinal(uiMixed)');
    assert.equal(run('generation'),generationBefore,'other completion preserves selected view');
    assert.equal(run("navigationRows().map(r=>r.id).join(',')"),'pz-open,pz-draft,pz-running,pz-retire,pz-retire-note,pz-close-note');
    assert.equal(run("navigationRows().filter(r=>r.remainder).map(r=>r.id).join(',')"),'pz-retire,pz-retire-note,pz-close-note');
    context.uiInbox={orders:[{puzzle_id:'pz-finished',request_id:'ui-receipt',step:'cleanup',paused:true,result:{head:'b'}}],drafts:{},folder:null};
    run('showInbox(uiInbox,false)');
    assert.equal(run("navigationRows().find(r=>r.id==='pz-finished').remainder"),true);
    run("showFinal([...uiMixed,{job:'pz-open',step:'done',label:'closed'}])");
    assert.equal(run('selectedId()'),'pz-draft');
    assert.equal(run('listing.snapshot'),'ui-bound');
    assert.equal(run('pending.snapshot'),'ui-pending');
    run("showFinal([...uiMixed,{job:'pz-open',step:'ci',label:'late',resume:true}])");
    assert.equal(run("navigationRows().some(r=>r.id==='pz-open')"),false,'late FINAL cannot revive known completion');
    assert.equal(run('selectedId()'),'pz-draft');
    run("chooseMotif('pz-retire')");
    assert.equal(document.getElementById('resumeFinal').hidden,false);
    run("showFinal(uiMixed.map(r=>({...r,step:'done',resume:false})))");
    assert.equal(run('selectedId()'),'pz-finished','remaining real inbox work stays reachable');
    assert.equal(document.getElementById('resumeFinal').hidden,true);
    run("showFinal([{job:'pz-finished',step:'done',label:'history'}])");
    assert.equal(run("navigationRows().some(r=>r.id==='pz-open')"),false,'evicted done history cannot revive adopted stale motif');
    run('showInbox({...uiInbox,orders:[]},false)');
    assert.equal(run('selectedId()'),null);
    assert.equal(document.getElementById('jobs').value,'');
    assert.equal(document.getElementById('finalOperations').hidden,true);
    assert.equal(document.getElementById('finalText').textContent,'');
    assert.equal(document.getElementById('load').hidden,false);
    assert.equal(run('listing.snapshot'),'ui-bound','last receipt removal never adopts pending source');
    assert.equal(run('drafts.length'),1);
    run('dispose()');
    await checkReceiptCompletion();
    await checkEditorialTransfer();
    console.log('PW-FINAL-UI-A-B01: both receipt/FINAL orderings, external completion, unrelated selection, draft and stale source response passed.');
    console.log('PW-FINAL-UI-A: source status, closed/active/remainder navigation, draft, pending snapshot and last receipt passed.');
    console.log('PW-DONE controller: bound inputs, passive refresh, explicit next/empty adoption, offline status, late detail and separate stored drafts passed.');
    return;
  }
  await until(() => cards().length === 6 && active === 2);
  if (mode === 'abort') {
    // Hold the real server readers through two job switches and transport cancellation.
    async function readerCheckpoint(action) {
      const response = await fetch(origin + '/_fixture/image-readers/' + action, {
        method: 'POST', headers: {'X-Workspace-Session': token},
      });
      assert.equal(response.status, 204, 'fixture reader checkpoint: ' + action);
    }
    await readerCheckpoint('hold');
    const second = run('listing.jobs[1].id');
    await run('open(listing.jobs[1].id)');
    await until(() => fetched.some(path => path.includes('/' + second + '/')));
    await delay(200);
    const started = Date.now();
    await run('open(listing.jobs[0].id)');
    const thirdOpenSeconds = (Date.now() - started) / 1000;
    assert.equal(cards().length, 6, 'third job opens without manual navigation');
    await document.getElementById('refresh').onclick();
    await until(() => document.getElementById('load').hidden === false);
    assert(!document.getElementById('load').hidden, 'metadata refresh remains available');
    await until(() => aborted >= 2 && imageBusy > 4);
    await readerCheckpoint('release');
    await until(() => cards().length === 6 && cards().every(c => descendants(c).some(el => el.tag === 'img')), 30000);
    assert.equal(metadataBusy, 0, 'aborted images never exhaust metadata capacity');
    assert(aborted >= 2, 'fetch really honours AbortSignal');
    assert(imageBusy > 4, 'automatic recovery outlasts the previous four-retry limit');
    assert(peak <= 2, 'bounded client image load');
    assert.equal(hashes.length, 6, 'all six current cards recover automatically');
    assert(new Set(hashes).size === 6 && hashes.every(hash => expectedHashes.includes(hash)), 'exact original PNG bytes');
    assert.equal(run('urls.length'), 6, 'no stale image URLs rendered');
    assert(cards().every(c => descendants(c).find(el => el.textContent === 'Großansicht öffnen').disabled === false));
    console.log(JSON.stringify({probe: 'real transport abort, two job switches, readers held through retries',
      third_open_seconds: thirdOpenSeconds, metadata_503: metadataBusy, image_503: imageBusy,
      aborted_fetches: aborted, client_image_peak: peak, exact_current_originals: hashes.length}));
    run('dispose()');
    return;
  }
  oldJob = run('active.id');
  // Real metadata access while slow images occupy the two image slots.
  await document.getElementById('refresh').onclick();
  await until(() => document.getElementById('load').hidden === false);
    assert(!document.getElementById('load').hidden);
  await until(() => cards().length === 6 && cards().every(c => descendants(c).some(el => el.tag === 'img')));
  assert.equal(peak, 2);
  assert.equal(retries, 1);
  assert.equal(hashes.length, 6);
  assert(new Set(hashes).size === 6 && hashes.every(hash => expectedHashes.includes(hash)), 'exact original PNG bytes');
  assert(cards().every(c => descendants(c).find(el => el.textContent === 'Großansicht öffnen').disabled === false));

  // A failed card offers its own retry without reopening the complete job.
    run('details.clear();pictures.clear();pictureBytes=0');
  forceFailure = true;
  await run('open(active.id)');
  await until(() => cards().every(c => descendants(c).some(el => el.textContent === 'Bild erneut laden' && el.hidden === false)));
  forceFailure = false;
  const retry = descendants(cards()[0]).find(el => el.textContent === 'Bild erneut laden');
  retry.onclick();
  await until(() => descendants(cards()[0]).some(el => el.tag === 'img'));
  assert(retry.hidden);

    run('details.clear();pictures.clear();pictureBytes=0');
  await run('open(active.id)');
  await until(() => active === 2);
  const start = fetched.length;
  await run('open(listing.jobs[1].id)');
  const newJob = run('active.id');
  assert.notEqual(newJob, oldJob);
  await until(() => cards().every(c => descendants(c).some(el => el.tag === 'img')));
  assert(fetched.slice(start).every(path => path.includes('/' + newJob + '/')), 'old queued images never start');
  assert.equal(run('active.revision'), 'r02');

  // Replacing the list with an empty snapshot also invalidates in-flight renders.
    run('details.clear();pictures.clear();pictureBytes=0');
  await run('open(active.id)');
  await until(() => active === 2);
  run('adopt({...listing,jobs:[],motifs:[]})');
  await until(() => active === 0);
  await delay(30);
  assert.equal(cards().length, 0);
  assert(descendants(document.getElementById('view')).some(el => el.textContent === 'Keine offenen Produktionen'));
  console.log('PW-A-B01: six exact originals, peak=2, automatic 503 retry, card retry, metadata and stale/empty-view guards passed');
})().catch(error => { console.error(error); process.exitCode = 1; });
