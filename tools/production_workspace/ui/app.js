'use strict';
const $=id=>document.getElementById(id);
const sideNames={left:'links',top:'oben',right:'rechts',bottom:'unten'};
let token=location.hash.slice(1);
try{if(token)sessionStorage.setItem('pw-session',token);else token=sessionStorage.getItem('pw-session')||'';}catch{}
history.replaceState(null,'',location.pathname);
let copyAttempt=0;
let listing=null,pending=null,generation=0,controller=null,urls=[],active=null;
let detail=null,intent={},draft=null,drafts=[];
let inboxState=null, folderDirty=false, starting=false, startUnverified=false;
const inboxUnconfirmedMessage='Empfangsstand unklar. Assistent neu starten und Beleg prüfen.';
try{startUnverified=sessionStorage.getItem('pw-inbox-unconfirmed')==='1';}catch{}
function setStartUnverified(value){
 startUnverified=value;
 try{sessionStorage.setItem('pw-inbox-unconfirmed',value?'1':'0');}catch{}
}
// A stale tab can save its entire pw-briefs list again. Keep invalidation
// separate from that list. Only a server response can validate a tab's view.
const startPrefix='pw-inbox-start:';
let verifiedStarts=new Map();
function startBlocked(order=currentOrder()){
 return startUnverified||staleStart(order?.draft_id||(!order&&draft?.id));
}
function staleStart(id){
 if(!id)return false;
 try{
  const stamp=localStorage.getItem(startPrefix+id);
  return Boolean(stamp&&verifiedStarts.get(id)!==stamp);
 }catch{return true;}
}
function beginStart(id,expected){
 if(staleStart(id))throw Error(inboxUnconfirmedMessage);
 const key=startPrefix+id,stamp=[crypto.randomUUID(),inboxState?.load_id,expected].join(':');
 localStorage.setItem(key,stamp);
 if(localStorage.getItem(key)!==stamp)throw Error(inboxUnconfirmedMessage);
 return stamp;
}
function settleStart(id,stamp){
 // A completed HTTP exchange allows a subsequent poll to confirm even
 // unchanged state (e.g. admission refused). Never clear a peer's stamp.
 const key=startPrefix+id;
 if(localStorage.getItem(key)!==stamp)throw Error(inboxUnconfirmedMessage);
 const settled=stamp.split(':')[0];
 localStorage.setItem(key,settled);
 return settled;
}
function confirmsStart(value,id,stamp){
 if(!value.drafts||!value.bindings||!value.generations)return false;
 const [,load,previous]=stamp.split(':');
 // After a restart the receiver has read the actual file again, even
 // when the request never arrived and the predecessor did not change.
 if(load===undefined||(load&&value.load_id&&load!==value.load_id))return true;
 const job=value.drafts[id],receipt=value.orders.find(o=>o.draft_id===id&&o.puzzle_id===job);
 return receipt?.prompt&&receipt.request_id&&receipt.request_id!==previous||
  value.bindings[job]&&value.generations[job]&&value.generations[job]!==previous;
}
function startSnapshot(){
 const stamps=new Map();
 try{
  const ids=new Set(drafts.map(d=>d.id));
  for(const order of inboxState?.orders||[])if(order.draft_id)ids.add(order.draft_id);
  for(const id of ids){
   const stamp=localStorage.getItem(startPrefix+id);
   if(stamp)stamps.set(id,stamp);
  }
 }catch{stamps.clear();}
 return stamps;
}
globalThis.addEventListener?.('storage',event=>{
 if(event.key?.startsWith(startPrefix)&&startBlocked()&&$('copyOrder'))updatePrompt();
});
function blockInboxPrompt(){
 const button=$('copyOrder'),box=$('orderText');
 if(button)button.disabled=true;
 if(box)box.value='';
 $('orderPreview').hidden=true;$('orderSecondary').hidden=true;
 $('receiptSource').hidden=true;$('receiptDetails').hidden=true;
 $('receiptReason').textContent='';
 $('receiptState').textContent='Ausgang unklar';$('motifStatus').textContent='Ausgang unklar';
 $('orderStatus').textContent=inboxUnconfirmedMessage;
 if($('localFinal'))$('localFinal').disabled=true;
}
let localSelection=null, inboxEpoch=0, viewEdited=0, navSignature=null;
let finalRows=[], finalEpoch=0;
// Transient guard for stale snapshots after the bounded FINAL result history advances.
const knownDone=new Set();
// A confirmed Main registration is not yet a completed FINAL operation.
const registeredReceipts=new Set();
let lastSelection='';
try{lastSelection=sessionStorage.getItem('pw-selection')||'';}catch{}
function rememberSelection(id){
 lastSelection=id;
 try{sessionStorage.setItem('pw-selection',id);}catch{}
}
function selectedId(){return active?.puzzle_id||localSelection;}
function boundFinal(row){
 if(row?.replaceable&&active?.commit===row.replacement_selection?.work&&intent.replaceFinal===row.job)return false;
 const basis=row?.replace_basis;
 return row&&!(basis&&active&&listing?.remote_confirmed&&active.source==='remote'&&
  active.ref==='content/pw/'+row.job&&(active.commit!==basis[1]||listing.completion.main_commit!==basis[0]));
}
function setText(element,text){if(element.textContent!==text)element.textContent=text;}
let remoteExplicit=false,navigationEpoch=0;
let remoteFresh=null;
let assetLoads=new Map(),readyImages=new Set();
try{drafts=JSON.parse(localStorage.getItem('pw-briefs')||'[]');if(!Array.isArray(drafts))drafts=[];drafts=drafts.filter(d=>d&&typeof d.id==='string'&&typeof d.brief==='string').slice(-20);}catch{}
function saveDrafts(){try{localStorage.setItem('pw-briefs',JSON.stringify(drafts));}catch{}}
let savedOptions={};
try{savedOptions=JSON.parse(localStorage.getItem('pw-options')||'{}');}catch{}
const personal=PW.options(savedOptions);
function saveOptions(){
 try{localStorage.setItem('pw-options',JSON.stringify(personal));}catch{}
}
// Tab-only inputs outlive the two independent LRUs. No DOM, source documents,
// confirmation controls or object URLs belong in an input snapshot.
const sessions=new Map(),details=new Map(),pictures=new Map();
const detailLimit=6,pictureLimit=48,byteLimit=64*1024*1024;
let pictureBytes=0,boundView=null,previousPalette=null;
function touch(map,key,value){
 map.delete(key);map.set(key,value);
}
function keepPicture(key,blob){
 if(pictures.has(key)||blob.size>byteLimit)return;
 pictures.set(key,blob);pictureBytes+=blob.size;
 while(pictures.size>pictureLimit||pictureBytes>byteLimit){
  const first=pictures.keys().next().value;
  pictureBytes-=pictures.get(first).size;pictures.delete(first);
 }
}
async function fingerprint(parts){
 const bytes=new TextEncoder().encode(JSON.stringify(parts));
 const hash=await crypto.subtle.digest('SHA-256',bytes);
 return Array.from(new Uint8Array(hash),n=>n.toString(16).padStart(2,'0')).join('');
}
async function bindView(job,value){
 const {puzzle_id,revision,source,branch,commit,record,assets,offers,facts}=value;
 const flow=facts.originals?.record?.raster_flow;
 const [key,choices]=await Promise.all([
  fingerprint([job.ref,job.source,job.binding,job.generation,value]),
  fingerprint([puzzle_id,flow,facts.state,record,assets,offers,facts.candidates,facts.comparison,
   facts.originals,facts.published,facts.composition])
 ]);
 return {key,choices,id:puzzle_id,phase:JSON.stringify([flow,facts.state]),
  label:[source,branch,revision,commit,record?.sha256].join(' · ')};
}
function sourceBinding(value){
 return value===detail&&boundView?boundView.key:JSON.stringify(value);
}
function panels(){
 const groups=new Map();
 for(const el of [...($('view').querySelectorAll?.('details')||[]),$('finalOperations'),$('finalDetails')]){
  const label=el.id||el.querySelector?.('summary')?.textContent;
  if(!groups.has(label))groups.set(label,[]);
  groups.get(label).push(el);
 }
 return groups;
}
function park(){
 if(!detail||!boundView)return;
 const {replaceFinal,acceptSubset,...fields}=intent;
 sessions.set(boundView.key,{...boundView,fields,edited:viewEdited,palette:previousPalette,
  expanded:new Map(Array.from(panels(),([label,els])=>[label,els.map(el=>el.open)])),
  scroll:globalThis.scrollY,log:$('finalText').scrollTop,preview:$('orderText')?.scrollTop});
}
function restoreView(saved){
 if(!saved)return;
 for(const [label,els] of panels()){
  saved.expanded.get(label)?.forEach((open,i)=>{if(els[i])els[i].open=open;});
 }
 if($('orderText'))$('orderText').scrollTop=saved.preview;
 $('finalText').scrollTop=saved.log;
 globalThis.scrollTo?.(0,saved.scroll);
}
function comparisons(view){
 for(const old of sessions.values()){
  if(old.id!==boundView.id||old.key===boundView.key||!old.edited)continue;
  const panel=node('details'),apply=node('button','Vormerkungen übernehmen'),discard=node('button','Alte Vormerkungen verwerfen');
  const same=old.choices===boundView.choices&&detail.assets.length>0&&
   detail.assets.every(a=>a.id&&a.role&&/^[a-f0-9]{64}$/.test(a.location?.sha256));
  panel.append(node('summary','Frühere Vormerkungen vergleichen · '+old.label),
   node('p',JSON.stringify(old.fields,null,2),'noteText'));
  if(!same)panel.append(node('p','Grundlage geändert. Variante, Korridor, Diagnose und Befunde erneut wählen.','validation'));
  if(old.phase!==boundView.phase)panel.append(node('p','Andere Produktionsphase · nur Vergleich.','hint'));
  apply.disabled=old.phase!==boundView.phase;
  apply.onclick=()=>{
   if(apply.disabled||sourceClosed(old.id)||!sessions.has(old.key))return;
   if(currentOrder()||pending||remoteFresh===false){error('Aktuellen Stand laden und offenen Empfang zuerst abschließen.');return;}
   if(!confirm('Geprüfte Vormerkungen einsetzen und die aktuellen Vormerkungen ersetzen?'+
    (same?'':' Nur Texte und Rasterwünsche werden übernommen.')))return;
   const next={};
   for(const name of ['notes','feedback','parameters','context','grid','removeGrid']){
    if(Object.hasOwn(old.fields,name))next[name]=old.fields[name];
   }
   if(same){
    const selected=old.fields.selection;
    const asset=detail.assets.find(a=>a.id===selected);
    const offer=detail.offers.find(o=>o.id===selected);
    if(selected&&!(offer||asset||['none','standard'].includes(selected)))return;
    if(offer?.asset_ids.some(id=>!readyImages.has(id))||asset&&!readyImages.has(selected)){
     error('Vor der Übernahme die gewählte Variante vollständig laden.');return;
    }
    Object.assign(next,old.fields);
   }
   else if(old.fields.action==='rework')next.action='rework';
   intent=JSON.parse(JSON.stringify(next));previousPalette=null;viewEdited++;
   return open(active.id,remoteExplicit);
  };
  discard.onclick=()=>{
   if(confirm('Frühere Vormerkungen für diesen Stand wirklich verwerfen?')){
    sessions.delete(old.key);panel.remove();
   }
  };
  panel.append(apply,discard);view.append(panel);
 }
}
function losses(){
 if(!detail)return [];
 const items=[];
 if(intent.selection)items.push('Variante '+intent.selection);
 if(intent.parameter!=null)items.push('Korridor '+(intent.parameter+1));
 if(Object.keys(intent.findings||{}).length)items.push('Befundentscheidungen und Behandlung');
 for(const [key,label] of Object.entries({notes:'Hinweise',context:'Kontext',parameters:'Wünsche',feedback:'Änderung',frameReason:'Randbegründung'})){
  if(intent[key]?.trim())items.push(label+' „'+intent[key].slice(0,120)+'“');
 }
 if(intent.diagnosis)items.push('Rasterentscheidung '+intent.diagnosis.target);
 for(const [key,label] of Object.entries({width:'Breite',height:'Höhe',colors:'Farbzahl',mode:'Farbmodus',sizeAccuracy:'Maßgenauigkeit',colorAccuracy:'Farbgenauigkeit'})){
  if(intent.removeGrid?.[key])items.push(label+' aufheben');
  else if(intent.grid?.[key])items.push(label+' '+intent.grid[key]);
 }
 return items;
}
function refreshChoices(){
 if(!detail?.facts.candidates)return;
 const targetAction=['rework','assessment'].includes(intent.action);
 const targets=targetAction?new Set(PW.actionTargets(detail,intent.action).map(asset=>asset.id)):null;
 document.querySelectorAll('[data-rework-shortcut]').forEach(button=>{button.hidden=intent.action==='rework';});
 document.querySelectorAll('[data-readiness]').forEach(status=>{
  const card=detail.facts.candidates[status.dataset.readiness];
  const open=card.findings.filter(row=>!row.eligible||!(intent.findings?.[row.binding]?.accepted??(row.decision?.action==='accept'))).length;
  const ready=!card.missing.length&&!open;
  status.dataset.ready=String(ready);
  status.textContent=ready?'Auswahl möglich':card.missing.length?'Prüfung ausstehend':open===1?'1 offener Befund':open+' offene Befunde';
 });
 document.querySelectorAll('button[data-diagnosis]').forEach(button=>{
  const target=button.dataset.target,kind=button.dataset.diagnosis;
  const crop=detail.facts.candidates[target].diagnostics.crop;
  button.disabled=!readyImages.has(target)||(kind==='crop'&&!readyImages.has(crop.before_asset));
  button.setAttribute('aria-pressed',String(intent.action==='raster_diagnosis'&&intent.diagnosis?.target===target&&intent.diagnosis.kind===kind));
 });
 document.querySelectorAll('button[data-candidate]').forEach(button=>{
  const target=button.dataset.candidate;
  button.disabled=!readyImages.has(target)||(targetAction?!targets.has(target):!PW.choiceReady(detail,target,intent));
  button.textContent=intent.action==='assessment'?'Zur Neubewertung wählen':intent.action==='rework'?'Als Korrekturgrundlage wählen':'Wählen';
  const chosen=intent.selection===target;
  if(chosen)button.textContent=intent.action==='resume'?'✓ Nur vorgemerkt':'✓ '+(targetAction?'Grundlage':'Vorgemerkt');
  button.setAttribute('aria-pressed',String(chosen));
 });
}
function hasUnsentCreativeInputs(){
 return ['brief','notes','parameters','context','feedback','inputImage'].some(key=>intent[key]?.trim())||
  Boolean(intent.reference)||Object.values(intent.grid||{}).some(Boolean)||
  Object.values(intent.removeGrid||{}).some(Boolean);
}
function candidateTitle(asset){
 return asset.id+' · '+asset.caption;
}
function candidateName(value,id){
 const asset=value?.assets.find(a=>a.id===id);
 return asset?candidateTitle(asset):({none:'kein Hintergrund',standard:'Standardhintergrund'})[id]||id;
}
function updatePrompt(){
 refreshChoices();
 const statusLine=$('selectionStatus');
 if(statusLine){
  const id=intent.selection;
  statusLine.hidden=!id||!['continue','rework','assessment'].includes(intent.action||'continue');
  const action=({assessment:'Neubewertung',rework:'Korrekturgrundlage'})[intent.action]||'Wahl vorgemerkt';
  statusLine.textContent=statusLine.hidden?'':action+': '+candidateName(detail,id)+'.';
 }
 const box=$('orderText'),button=$('copyOrder'),status=$('orderStatus');
 if(!box||!button)return;
 const order=currentOrder();
 const assessing=order?order.intent==='assessment':intent.action==='assessment';
 $('assessmentDraftNotice').hidden=!assessing||!hasUnsentCreativeInputs();
 $('orderFields').hidden=Boolean(order);
 $('orderExecution').hidden=Boolean(order);
 $('receiptInfo').hidden=!order;
 $('orderEffect').hidden=Boolean(order);
 $('returnChoice').hidden=Boolean(order)||!intent.selection;
 if(startBlocked(order)){blockInboxPrompt();return;}
 if(order){showOrder(order);return;}
 $('orderEffect').textContent='';
 $('orderSecondary').hidden=true;
 $('orderPreview').hidden=false;
 button.hidden=false;
 const route=PW.orderTarget(detail,intent),executor=personal.executors[route.step];
 $('executor').value=executor||'';
 $('executor').disabled=!executor;
 $('workrootField').hidden=executor!=='Codex'||localImageOrder();
 $('executorHint').textContent='';
 const imageOrder=usesInbox(),final=PW.closing(detail,intent)&&!imageOrder;
 const categoryPending=final&&detail?.facts.state!=='registered'&&detail.facts.originals?.record?.category_id===null;
 button.textContent=final?(detail.facts.state==='registered'?'Git-Abschluss: Auftrag kopieren':'Endabnahme & Integration: Auftrag kopieren'):'Auftrag kopieren';
 if(imageOrder)button.textContent='Auftrag starten und kopieren';
 if($('finalScope'))$('finalScope').hidden=!final;
 const local=$('localFinal');
 if(local){
  local.disabled=true;
  local.textContent=intent.replaceFinal?'Neuen Schlussauftrag verbindlich erteilen':detail?.facts.state==='editorially_approved'?
   (personal.merge&&!PW.four(detail)?'Abgenommene Lieferung integrieren und abschließen':'Draft-PR für abgenommene Lieferung vorbereiten'):personal.merge?'Endabnahme erteilen, integrieren und abschließen':'Endabnahme erteilen und Draft-PR vorbereiten';
 }
 try{
  $('orderEffect').textContent=PW.orderEffect(detail,intent,personal);
  if(detail&&pendingNotes.has(sourceBinding(detail)))throw Error('Motivtext zuerst speichern oder Eingaben verwerfen.');
  if(route.error)throw Error(route.error);
  const selected=detail?.offers?.find(o=>o.id===intent.selection);
  if(selected?.asset_ids?.some(id=>!readyImages.has(id))||
     detail?.assets?.some(a=>a.id===intent.selection&&!readyImages.has(a.id)))
   throw Error('Die gewählte Variante zuerst vollständig laden.');
  if((intent.acceptSubset||intent.kind==='raster')&&detail?.facts.comparison?.members.some(id=>!readyImages.has(id)))
   throw Error('Alle Ansichten des Angebots zuerst vollständig laden.');
  if(detail&&remoteFresh===false)throw Error('Remote nicht aktuell bestätigt. Vor dem Auftrag die Quellen erfolgreich aktualisieren.');
  if(final){
   if(categoryPending&&(!$('finalCategory').value||PW.four(detail)&&
      (intent.categoryId!==$('finalCategory').value||!listing.categories.some(c=>c.id===intent.categoryId))))throw Error('Kategorie vor der Endabnahme wählen.');
   if($('approveGerman')&&!$('approveGerman').checked)
    throw Error('Deutschen Text, Bild und Belege prüfen und diese Fassung freigeben.');
   const images=PW.finalAssets(detail,intent);
   if([images.raster,images.reveal,images.background].filter(Boolean).some(a=>!readyImages.has(a.id))){
    throw Error('Die Originalbilder der Schlussauswahl zuerst vollständig laden. Bei einem Bildfehler gezielt erneut laden.');
   }
  }
  if(intent.action==='raster_diagnosis'&&intent.diagnosis){
   if(pending&&!pending.jobs.some(job=>job.puzzle_id===active.puzzle_id&&job.ref===active.ref&&job.commit===active.commit)){
    throw Error('Die Rasterquelle hat sich geändert. Neuen Stand laden und den Befund erneut wählen.');
   }
   const cards=detail.facts.candidates,target=intent.diagnosis.target;
   const before=cards[target]?.diagnostics?.crop?.before_asset;
   if(!readyImages.has(target)||(intent.diagnosis.kind==='crop'&&!readyImages.has(before))){
    throw Error('Die gebundenen Originalbilder zuerst vollständig laden.');
   }
  }
  if(imageOrder){
   if(uncertain.size)throw Error('Zuerst den unklaren Empfang am Originalbeleg prüfen.');
   startBody();box.value='';
   $('orderPreview').hidden=true;
  }else{
   box.value=detail?PW.prompt(detail,intent,personal):PW.firstPrompt(draft,inboxState,intent,personal);
  }
  if(detail&&pending){
   button.disabled=true;status.textContent='Stand veraltet. Neueren Stand laden oder Quelle prüfen.';status.className='validation';return;
  }
  button.disabled=starting||(categoryPending&&!PW.four(detail))||Boolean(intent.replaceFinal);
  if(local)local.disabled=boundFinal(finalRows.find(row=>row.job===selectedId()))||!final||starting||!$('finalAuth').value;
  status.textContent=final?(personal.merge&&!PW.four(detail)?'Auftrag bis main und Produktionsabschluss – nach erfüllten Pflichtgates.':'Auftrag bis Draft-PR – kein Merge.'):'';
  status.className='hint';
 }catch(exc){
  box.value='';
  button.disabled=true;status.textContent=exc.message;status.className='validation';
 }
}
function remember(key,value){
 viewEdited++;
 intent[key]=value;
 if(draft){draft[key]=value;saveDrafts();}
 updatePrompt();
}
function field(parent,label,key,placeholder){
 const wrap=node('label',label),input=node('textarea');
 input.rows=key==='brief'?1:2;input.maxLength=4096;input.placeholder=placeholder||'';input.value=intent[key]||'';
 input.oninput=()=>{remember(key,input.value);if(key==='brief')renderDrafts();};
 wrap.append(input);parent.append(wrap);return input;
}
function spinControl(input,label,minimum,maximum){
 const box=node('div',undefined,'spinControl');
 const arrows=node('div');
 input.setAttribute('role','spinbutton');
 input.setAttribute('aria-valuemax',String(maximum));
 function step(direction){
  if(input.disabled)return;
  input.focus();
  const min=minimum();
  if(input.value&&(!/^\d+$/.test(input.value)||Number(input.value)<min||Number(input.value)>maximum))return;
  const next=input.value?Number(input.value)+direction:min;
  if(next<min||next>maximum)return;
  input.value=String(next);
  input.oninput();
 }
 for(const direction of [1,-1]){
  const button=node('button',direction===1?'▲':'▼');
  button.type='button';button.tabIndex=-1;
  button.setAttribute('aria-label',label+(direction===1?' erhöhen':' verringern'));
  button.onclick=()=>step(direction);
  arrows.append(button);
 }
 input.onkeydown=event=>{
  if(event.key==='ArrowUp'||event.key==='ArrowDown'){
   event.preventDefault();step(event.key==='ArrowUp'?1:-1);
  }
 };
 box.append(input,arrows);
 return {box,arrows};
}
function gridFields(parent){
 const restore=node('button'),skip=node('button','Ohne Farbzahl weiter');
 function forget(){previousPalette=null;restore.hidden=skip.hidden=true;}
 const panel=node('div',undefined,'gridSettings');
 const validators=[];
 const grid={...PW.publishedGrid(detail),...intent.grid};
 restore.hidden=skip.hidden=grid.mode!=='color'||!previousPalette;
 if(previousPalette)restore.textContent=previousPalette.colors+' wieder einsetzen';
 const colorMinimum=()=>grid.mode==='color'||grid.colorAccuracy!=='exact'?2:1;
 function control(group,label,key,choices,placeholder){
  const wrap=node('label',label),input=node(choices?'select':'input');
  if(choices){
   for(const [id,caption] of choices){
    const option=node('option',caption);option.value=id;input.append(option);
   }
  }else{input.type='text';input.inputMode='numeric';input.placeholder=placeholder;}
  input.value=grid[key]||(choices?choices[0][0]:'');
  input[choices?'onchange':'oninput']=()=>{
   grid[key]=input.value;
   if(key==='colors'||key==='colorAccuracy')forget();
   if(key==='mode'){
    palette.hidden=grid.mode==='mono';
    if(palette.hidden){
     previousPalette=/^[2-8]$/.test(colors.value)?{colors:colors.value,colorAccuracy:precision.value}:null;
     delete grid.colors;delete grid.colorAccuracy;colors.value='';precision.value='approx';
    }
    restore.hidden=skip.hidden=grid.mode!=='color'||!previousPalette;
    if(previousPalette)restore.textContent=previousPalette.colors+' wieder einsetzen';
   }
   validate();
   const change={[key]:input.value};
   if(key==='mode'&&grid.mode==='mono')Object.assign(change,{colors:'',colorAccuracy:''});
   remember('grid',{...intent.grid,...change});
  };
  const field=node('div',undefined,'gridField');
  input.id='grid-'+key;wrap.htmlFor=input.id;field.append(wrap);
  if(!choices){
   const minimum=key==='colors'?colorMinimum:()=>1;
   const error=node('p','','validation');error.setAttribute('role','status');
   const {box,arrows}=spinControl(input,label,minimum,key==='colors'?8:50);
   field.append(box,error);
   error.id=input.id+'-error';input.setAttribute('aria-describedby',error.id);
   validators.push(()=>{
    for(const button of arrows.children)button.disabled=input.disabled;
    if(key==='colors')input.placeholder=minimum()+'–8';
    input.setAttribute('aria-valuemin',String(minimum()));
    try{
     PW.gridRequest({[key]:input.value,...(key==='colors'?{mode:grid.mode,colorAccuracy:grid.colorAccuracy}:{})});
     error.textContent='';
    }catch(exc){error.textContent=exc.message;}
    if(input.value&&!error.textContent)input.setAttribute('aria-valuenow',input.value);
    else input.removeAttribute('aria-valuenow');
    input.setAttribute('aria-invalid',String(Boolean(error.textContent)));
   });
  }else field.append(input);
  group.append(field);return input;
 }
 function validate(){for(const check of validators)check();}
 function removal(group,key,label,inputs,onSync){
  if(!detail?.facts.published)return;
  const wrap=node('label',undefined,'removeGrid'),check=node('input');check.type='checkbox';check.checked=intent.removeGrid?.[key]===true;
  function sync(){
   for(const [name,input] of inputs){
    input.disabled=check.checked;
    input.value=check.checked?'':grid[name]||(name==='colorAccuracy'?'approx':'');
   }
   if(onSync)onSync(check.checked);
  }
  check.onchange=()=>{sync();validate();remember('removeGrid',{...intent.removeGrid,[key]:check.checked});};
  wrap.append(check,node('span',` ${label} ausdrücklich aufheben`));group.append(wrap);sync();
 }
 const sizes=node('fieldset'),dims=node('div',undefined,'gridRow');sizes.append(node('legend','Rastergröße in Zellen'),dims);
 const accuracy=[['approx','Ungefähr'],['exact','Exakt']];
 for(const [key,label] of [['width','Breite'],['height','Höhe']]){
  const axis=node('div',undefined,'axisField');dims.append(axis);
  const input=control(axis,label,key,null,'1–50');removal(axis,key,label,[[key,input]]);
 }
 control(dims,'Maßvorgabe','sizeAccuracy',accuracy);
 const help=node('details');
 help.append(node('summary','Randkürzung'),node('p','Ungefähr: Leere Randzeilen und -spalten werden automatisch entfernt. Exakt: Das Maß bleibt erhalten.','hint'));
 sizes.append(help);
 const modes=node('fieldset'),row=node('div',undefined,'gridRow');modes.append(node('legend','Rasterfarben'),row);
 const mode=control(row,'Farbmodus','mode',[['','Offen'],['mono','Monochrom'],['color','Farbig']]);
 const palette=node('div',undefined,'paletteFields');
 const colors=control(palette,'Farbzahl','colors',null,'');
 const precision=control(palette,'Farbvorgabe','colorAccuracy',accuracy);
 restore.onclick=()=>{
  if(!previousPalette||grid.mode!=='color'||colors.value||colors.disabled)return;
  Object.assign(grid,previousPalette);colors.value=grid.colors;precision.value=grid.colorAccuracy;
  remember('grid',{...intent.grid,...previousPalette});forget();validate();colors.focus();
 };
 skip.onclick=()=>{forget();validate();colors.focus();};
 palette.append(restore,skip);
 palette.hidden=grid.mode==='mono';row.append(palette);panel.append(sizes,modes);
 if(detail?.facts.published){
  panel.append(node('p','Leeren allein hebt keine Vorgabe auf.','hint'));
  removal(modes,'mode','Rastermodus',[['mode',mode]],removed=>{palette.hidden=removed||grid.mode==='mono';});
  removal(palette,'colors','Farbzahl',[['colors',colors],['colorAccuracy',precision]]);
 }
 validate();parent.append(panel);
}
const parameterKinds={exact:'exakt',approximate:'ungefähr',open:'offen'};
function parameterConstraint(option,axis){
 if(option.constraints)return option.constraints[axis];
 return {kind:option[axis==='foreground_colors'?'foreground_color_constraint':'size_constraint'],
         target:option[axis],minimum:null,maximum:null};
}
function parameterTarget(c,unit=''){
 return c.kind==='open'?'offen':`${parameterKinds[c.kind]} ${c.target}${unit}`;
}
function parameterSummary(section,option){
 for(const [axis,label] of Object.entries(PW.axes)){
  const c=parameterConstraint(option,axis),unit=axis==='foreground_colors'?'':' Zellen';
  section.append(node('p',`${label}: ${parameterTarget(c,unit)} · Untergrenze: ${c.minimum??'keine'} · Obergrenze: ${c.maximum??'keine'}`));
 }
 const mode=option.imports?.[0].mode??option.mode;
 section.append(node('p',`Modus: ${mode==='color'?'farbig':'monochrom'}`));
 const features=option.derivation?.protected_features;
 if(option.format==='picross-raster-parameters-v2'){
  // v2: import size range, automatic content crop, empty outer lines trimmed on non-exact axes.
  const trimmed=['width','height'].filter(axis=>option.constraints[axis].kind!=='exact').map(axis=>PW.axes[axis]);
  section.append(node('p',`Methoden: ${option.methods.join(', ')} · Zuschnitt automatisch auf den Motivinhalt${option.source_crop?` innerhalb ${option.source_crop.join(', ')}`:''}.`),
                 node('p',`Leere Außenlinien: ${trimmed.length?`immer entfernt (${trimmed.join(', ')}), auch unter die Untergrenze`:'kein Beschnitt (feste Maße)'}.`));
 }else{
  const sides=option.derivation?.empty_edge_crop.map(side=>sideNames[side]);
  section.append(node('p',`Erlaubte Beschnittseiten: ${sides?.join(', ')||'keine'}.`));
 }
 section.append(node('p',`Geschützte Merkmale: ${features?.join('; ')||'keine benannt'}.`));
}
function parameterLabel({option,index}){
 const goals=Object.entries(PW.axes).map(([axis,label])=>`${label} ${parameterTarget(parameterConstraint(option,axis))}`);
 return `Alternative ${index+1} · ${goals.join(' · ')}`;
}
function publishedContext(view,value){
 const p=value.facts.published,section=node('section',undefined,'publishedContext');
 section.append(node('h3','Überlieferte Vorgaben & Motivbriefing'));
 const forMotif=value.facts.candidates&&value.facts.state==='motif_review'&&p.proposed?.length;
 const status=forMotif?'Parametervorschläge zur Motivfreigabe':p.role==='approved'?'Überlieferter freigegebener Parameterkorridor':p.role==='proposed'?'Veröffentlichte Wünsche – Korridor noch nicht freigegeben':'Keine strukturierten Rastervorgaben; siehe Motivbriefing.';
 section.append(node('p',status,'sourceRole'));
 const grid=PW.publishedGrid(value),alternatives=PW.parameterOptions(!forMotif&&p.approved?.length?p.approved:p.proposed);
 if(alternatives.length===1)parameterSummary(section,alternatives[0].option);
 else if(alternatives.length>1){
  for(const entry of alternatives){
   const item=node('details');item.append(node('summary',parameterLabel(entry)));
   parameterSummary(item,entry.option);section.append(item);
  }
 }else if(Object.keys(grid).length){
  const words=[];
  for(const [axis,label] of [['width','Breite'],['height','Höhe']])if(grid[axis])words.push(`${label}: ${grid.sizeAccuracy==='exact'?'exakt':'ungefähr'} ${grid[axis]} Zellen`);
  if(grid.mode)words.push(`Modus: ${grid.mode==='mono'?'monochrom':'farbig'}`);
  if(grid.colors)words.push(`${grid.colorAccuracy==='exact'?'Exakt':'Ungefähr'} ${grid.colors} Vordergrundfarben`);
  section.append(node('p',words.join(' · ')));
 }else if(p.role!=='absent')section.append(node('p','Keine eindeutigen Einzelwerte; vollständige Parameter stehen in den technischen Details.','hint'));
 const briefing=node('details');briefing.append(node('summary','Veröffentlichtes Motivbriefing'),node('div',p.brief.text,'briefText'));
 section.append(briefing);view.append(section);
}
function progress(view,value){
 const n=PW.step(value),list=node('ol',undefined,'steps');list.setAttribute('aria-label','Produktionsschritte');
 const mapped=!value&&inboxState?.drafts?.[draft?.id];
 const flow=mapped?inboxState?.bindings?.[mapped]?.raster_flow:draft?.localStart?'pw-raster/v2':inboxState?.new_flow;
 PW.labels(value,flow).forEach((label,i)=>{const li=node('li');li.append(node('span',String(i+1),'stepNumber'),node('span',label));if(i+1===n)li.setAttribute('aria-current','step');if(i+1<n)li.className='past';list.append(li);});
 view.append(list);
}
function metadata(view,value){
 const m=value?.facts.metadata;
 if(!m)return;
 const words=[];
 if(Number.isInteger(m.width)&&Number.isInteger(m.height))words.push(`${m.width} × ${m.height} Zellen`);
 if(m.mode)words.push(m.mode==='mono'?'Monochrom':'Farbig');
 if(Number.isInteger(m.used_colors))words.push(`${m.used_colors} Vordergrundfarbe${m.used_colors===1?'':'n'}`);
 const raw=typeof m.difficulty==='number'?m.difficulty:m.difficulty?.level;
 const level=typeof raw==='string'&&/^L[1-5]$/.test(raw)?Number(raw.slice(1)):raw;
 if(Number.isInteger(level)&&level>=1&&level<=5)words.push(['','Sehr leicht','Leicht','Mittel','Schwer','Sehr schwer'][level]);
 if(words.length)view.append(node('p',words.join(' · '),'puzzleMetadata'));
}
function workflow(view,value){
 detail=value;
 const n=PW.step(value),order=PW.orderStep(value),panel=node('section',undefined,'nextAction');
 const section=node('div');section.id='orderFields';panel.append(section);
 const contextStart=PW.needsContext(value);
 if(contextStart&&!intent.action)intent.action='resume';
 const heading=contextStart?'Kontextzeichnungen beauftragen oder Hintergrund festlegen':
  PW.closing(value,intent)?(value.facts.state==='registered'?'Git-Abschluss fortsetzen':'Schlussauswahl abnehmen & integrieren'):
  value?.facts.next_step;
 const motifReview=value?.facts.candidates&&value.facts.state==='motif_review';
 if(heading&&heading!=='Motiv beschreiben')section.append(node('h3',heading));
 if(!value)field(section,'Motiv','brief','Zum Beispiel eine Erdbeere').id='motifBrief';
 if(order===1)field(section,'Motivhinweise','notes','Details, Perspektive, Stimmung');
 if(!value){
  const label=node('label','Referenzbild','reference'),input=node('input');input.type='file';input.accept='image/png,image/jpeg';
  const hint=node('p','','hint'),remove=node('button','Referenz aus dem Entwurf entfernen');
  const describe=()=>{
   remove.hidden=!intent.inputImage;
   hint.textContent=intent.inputImage?'Gemerkt: '+intent.inputImage+' · '+
    (intent.reference?intent.reference.bytes+' Byte hier geprüft.':intent.referenceError||'Keine geprüften Bytes. Datei erneut wählen.')+
    ' Im Chat separat anhängen. PW überträgt die Datei nicht.' :'';
   hint.hidden=!intent.inputImage;
  };
  input.onchange=async()=>{
   const file=input.files[0],owner=draft,epoch=generation;
   delete intent.referenceError;
   remember('reference',null);remember('inputImage',file?.name||'');
   describe();if(!file)return;
   try{
    if(file.size>32*1024*1024||!file.size)throw Error('Referenzbild muss zwischen 1 Byte und 32 MiB groß sein.');
    const digest=await crypto.subtle.digest('SHA-256',await file.arrayBuffer());
    if(epoch===generation&&draft===owner&&input.files[0]===file)remember('reference',{name:file.name,bytes:file.size,
     sha256:Array.from(new Uint8Array(digest),b=>b.toString(16).padStart(2,'0')).join('')});
   }catch(exc){if(epoch===generation&&draft===owner&&input.files[0]===file){intent.referenceError=exc.message;updatePrompt();}}
   if(epoch===generation&&draft===owner)describe();
  };
  label.append(input);section.append(label,hint,remove);describe();
  remove.onclick=()=>{input.value='';input.onchange();};
 }
 let parameterChoice;
 if(value){
  const label=node('label','Nächste Aktion'),select=node('select');select.id='nextActionMode';
  const diagnosticStage=(value.facts.comparison||['raster_review','raster_ready'].includes(value.facts.state))&&!value.facts.originals?.record?.selected?.raster;
  const canDecide=diagnosticStage&&Object.values(value.facts.candidates||{}).some(({diagnostics:d})=>
   d&&(d.frame&&!d.frame.exception||d.crop&&PW.cropChanges(d.crop).length));
  const actions=[['continue',contextStart?'Hintergrund festlegen und Schlussauftrag vorbereiten':'Fortsetzen'],
   ['rework','Gezielt korrigieren'],['resume',contextStart?'Kontextzeichnungen beauftragen':'Arbeit wieder aufnehmen']];
  if(PW.actionTargets(value,'assessment').length)
   actions.push(['assessment','Bild neu bewerten']);
  if(canDecide)actions.push(['raster_diagnosis','Technische Rasterentscheidung']);
  if(value.facts.state==='registered')actions.push(['background_change','Separater Hintergrundfolgeauftrag']);
  for(const [id,text] of actions){
   const opt=node('option',text);opt.value=id;select.append(opt);
  }
  select.value=intent.action||'continue';
  if(PW.pendingBackground(value)&&!value.offers.some(o=>o.kind==='background')&&!intent.action){
   intent.action='resume';select.value='resume';
  }
  label.append(select);section.append(label);
  const correction=node('div');correction.hidden=true;field(correction,'Was soll geändert werden?','feedback').id='correctionFeedback';section.append(correction);
  let refreshTargets=()=>{};
  if(value.facts.candidates){
   const base=node('select'),baseLabel=node('label'),baseTitle=node('span');
   refreshTargets=()=>{
    const action=intent.action==='assessment'?'assessment':'rework',targets=PW.actionTargets(value,action);
    baseTitle.textContent=action==='assessment'?'Bild zur Neubewertung':'Korrekturgrundlage';
    const empty=node('option','Bitte wählen');empty.value='';base.replaceChildren(empty);
    for(const asset of targets){const option=node('option',candidateTitle(asset));option.value=asset.id;base.append(option);}
    if(['rework','assessment'].includes(intent.action)&&!targets.some(asset=>asset.id===intent.selection)){
     delete intent.selection;delete intent.kind;
    }
    base.value=intent.selection||'';
   };
   base.id='correctionBase';base.onchange=()=>{intent.selection=base.value;intent.kind=value.assets.find(a=>a.id===base.value)?.role;updatePrompt();};
   baseLabel.append(baseTitle,base);correction.append(baseLabel);refreshTargets();
  }
  if(order===3)gridFields(correction);
  const diagnosis=node('div');diagnosis.hidden=true;
  const diagnosisTarget=node('p',undefined,'hint');diagnosis.append(diagnosisTarget);
  const frameReason=node('div');const reasonInput=field(frameReason,'Warum ist die Randabweichung für dieses Raster akzeptabel?','frameReason');
  reasonInput.id='frameReason';diagnosis.append(frameReason);section.append(diagnosis);
  select.onchange=()=>{
   if(['rework','assessment'].includes(intent.action)&&!['rework','assessment'].includes(select.value)){
    delete intent.selection;delete intent.kind;
   }
   intent.action=select.value;
   if(parameterChoice)parameterChoice.hidden=select.value!=='continue';
   refreshTargets();
   correction.hidden=!['rework','background_change','assessment'].includes(select.value);
   $('correctionFeedback').hidden=select.value==='assessment';
   diagnosis.hidden=select.value!=='raster_diagnosis';
   if(diagnosis.hidden){delete intent.diagnosis;delete intent.frameReason;reasonInput.value='';}
   diagnosisTarget.textContent=intent.diagnosis?`Auftrag für ${candidateName(value,intent.diagnosis.target)} · Endrevision ${intent.diagnosis.revision}`:'Bitte den Beschnitt oder den Randbefund auf der Bildkarte wählen.';
   frameReason.hidden=intent.diagnosis?.kind!=='frame';
   updatePrompt();
  };
 }

 if(order===1||order===2)gridFields(section);
 if(order===2)field(section,'Neue/zusätzliche Wünsche zur Motivvorlage (optional)','parameters','Welche Merkmale sollen bleiben?');
 if(PW.four(value)?n===3:order===4){const d=node('details');d.append(node('summary','Optionaler Kontextwunsch'));field(d,'Kontextwunsch','context');section.append(d);}
 const report=value?.facts.comparison;
 if(report&&!report.offer.ready&&!report.offer.remaining){
  if(report.offer.subset_binding){
   const label=node('label','Diese Teilmenge annehmen · '+report.members.join(', ')),check=node('input');
   check.type='checkbox';
   check.onchange=()=>{intent.acceptSubset=check.checked?report.offer.subset_binding:null;refreshChoices();updatePrompt();};
   label.prepend(check);section.append(label);
  }
  field(section,'Alternativ neues Gesamtlimit für Rasterversuche','newLimit',String(report.limits.raster_candidates+1));
 }
 if(motifReview){
  const alternatives=PW.parameterOptions(value.facts.published?.proposed);
  if(alternatives.length>1){
   parameterChoice=node('div');
   const label=node('label','Parameteralternative'),select=node('select');
   const empty=node('option','Bitte wählen');empty.value='';select.append(empty);
   for(const entry of alternatives){
    const item=node('option',parameterLabel(entry));item.value=String(entry.index);select.append(item);
   }
   const description=node('div',undefined,'hint');description.setAttribute('aria-live','polite');
   select.onchange=()=>{
    intent.parameter=select.value===''?null:Number(select.value);
    const entry=alternatives.find(({index})=>index===intent.parameter);
    description.replaceChildren();
    if(entry)parameterSummary(description,entry.option);
    updatePrompt();
   };
   label.append(select);parameterChoice.append(label,description);section.append(parameterChoice);
   if(intent.parameter!=null){select.value=String(intent.parameter);select.onchange();}
  }
 }
 if(value){
  const selected=node('p','','hint');selected.id='selectionStatus';section.append(selected);
 }
 if(value?.facts.state==='background_review'){
  const none=node('button','Bewusst keinen Hintergrund wählen');none.onclick=()=>choose('none','background',none);none.dataset.choice='none';none.setAttribute('aria-pressed','false');section.append(none);
  if(value.facts.candidates){const standard=node('button','Standardhintergrund wählen');standard.dataset.choice='standard';standard.onclick=()=>choose('standard','background',standard);section.append(standard);}
 }
 if(n===(PW.four(value)?4:5))section.append(node('p',value.facts.background_choice==='none'?'Bestätigt: bewusst kein Hintergrund.':value.facts.background_choice?'Bestätigte Hintergrundwahl: '+candidateName(value,value.facts.background_choice):'Hintergrundentscheidung noch offen.','hint'));
 if(PW.closing(value)){
  const scope=node('div',undefined,'finalScope');scope.id='finalScope';
  const label=node('label'),merge=node('input');merge.type='checkbox';merge.id='finalMerge';merge.checked=personal.merge;
  merge.onchange=()=>{personal.merge=merge.checked;saveOptions();updatePrompt();};
  label.append(merge,node('span',' Nach erfüllten Pflichtgates nach main mergen und Produktion abschließen'));
  const finalRecord=value.facts.originals?.record;
  if(value.facts.state!=='registered'&&finalRecord?.category_id===null){
   const category=node('select');category.id='finalCategory';
   const empty=node('option','Kategorie wählen');empty.value='';category.append(empty);
   for(const c of listing?.categories||[]){const o=node('option',c.name);o.value=c.id;category.append(o);}
   // Explicit owner decision (20.12.2026), bound to the exact open production generation.
   const agreed=value.puzzle_id==='pz-tibetische-gebetsfahnen'&&value.commit==='1e652bc45d3418fedb5f1e4c6e2a738be5f0f61c'?'mythen-fantasie':'';
   category.value=intent.categoryId||(PW.four(value)?'':agreed);
   category.onchange=()=>{intent.categoryId=category.value;if($('approveGerman'))$('approveGerman').checked=false;updatePrompt();};
   const field=node('label','Kategorie für die Endabnahme');field.append(category);scope.append(field,
    node('p',PW.four(value)?'Die Kategorie wird nach der Hintergrundwahl mit dem geprüften Motivtext gebunden.':
     'Fehlende Kategorie ergänzen. Die bisherige Bild- und Rasterauswahl bleibt erhalten. Lokale Endabnahme erforderlich.','hint'));
  }
  if(value.facts.state!=='registered'&&finalRecord?.info&&!(PW.four(value)&&value.facts.state==='editorially_approved')){
   const approval=node('label'),check=node('input');
   check.type='checkbox';check.id='approveGerman';check.onchange=updatePrompt;
   approval.append(check,node('span',' Bild, Name, Kategorie, Text und Belege geprüft · diese deutsche Fassung freigeben'));
   scope.append(approval);
  }
  if(!PW.four(value))scope.append(label);
  if((!PW.four(value)||value.facts.state==='editorially_approved')&&value.facts.state!=='registered'&&value.source==='remote'&&value.branch==='content/pw/'+value.puzzle_id){
   const auth=node('select');auth.id='finalAuth';
   for(const [id,title] of [['env','Windows-Umgebungstoken'],['gh','GitHub-CLI-Anmeldung']]){
    const option=node('option',title);option.value=id;auth.append(option);
   }
   auth.value=personal.auth;
   auth.onchange=()=>{personal.auth=auth.value;saveOptions();updatePrompt();};
   const field=node('label','Git- und GitHub-Zugang');field.append(auth);scope.append(field);
   const run=node('button');run.id='localFinal';run.disabled=true;
   run.onclick=async()=>{
    updatePrompt();if(run.disabled)return;
    const source=active, background=PW.finalAssets(detail,intent).choice;
    starting=true;updatePrompt();
    try{
     await finalAction('start',{jid:source.id,...(detail.facts.originals?.record?.info?{editorial:detail.record.sha256}:{}),snapshot:listing.snapshot,background,
      scope:personal.merge&&!PW.four(detail)?'integrate':'draft',auth:auth.value,findings:JSON.stringify(intent.findings||{}),
      ...(finalRecord?.category_id===null?{category_id:$('finalCategory').value}:{}),
      ...(intent.replaceFinal?{replace:true}:{})});
    }catch(exc){$('error').hidden=false;$('error').textContent=exc.message;}
    finally{starting=false;updatePrompt();}
   };
   scope.append(node('p','Lokale Ausführung · verbindliche Bestätigung von Auswahl und Umfang','hint'),run);
  }
  section.append(scope);
 }
 orderControls(view,panel);
 if(value&&intent.action)$('nextActionMode').onchange();
 document.querySelectorAll('[data-choice]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.choice===intent.selection)));
}
function orderControls(view,panel){
 const receipt=node('div');receipt.id='receiptInfo';
 const heading=node('h3');heading.id='receiptHeading';
 const state=node('p',undefined,'receiptState');state.id='receiptState';state.setAttribute('role','status');
 const info=node('details');info.id='receiptDetails';
 const reason=node('p');reason.id='receiptReason';
 info.append(node('summary','Details zur Übernahme'),reason);receipt.append(heading,state,info);
 const review=node('a');review.id='receiptSource';review.target='_blank';review.rel='noopener noreferrer';receipt.append(review);
 const execution=node('div',undefined,'orderExecution'),executorLabel=node('label','Auftrag ausführen mit:'),executor=node('select');
 execution.id='orderExecution';executor.id='executor';
 for(const name of PW.executors){const option=node('option',name);option.value=name;executor.append(option);}
 executor.onchange=()=>{
  const phase=PW.promptStep(detail,intent);
  if(!phase||!PW.executors.includes(executor.value))return;
  personal.executors[phase]=executor.value;saveOptions();updatePrompt();
 };
 const workrootLabel=node('label','Codex-Arbeitswurzel'),workroot=node('input');
 workrootLabel.id='workrootField';workroot.id='workroot';workroot.placeholder='Optional';
 workroot.value=personal.workroot;
 workroot.oninput=()=>{personal.workroot=workroot.value;saveOptions();updatePrompt();};
 executorLabel.append(executor);workrootLabel.append(workroot);execution.append(executorLabel,workrootLabel);
 const destination=node('p',undefined,'hint');destination.id='executorHint';destination.setAttribute('role','status');
 const actions=node('div',undefined,'orderActions'),copy=node('button','Auftrag kopieren','primary');copy.id='copyOrder';
 const status=node('p',undefined,'hint');status.id='orderStatus';status.setAttribute('role','status');
 const preview=node('details',undefined,'orderPreview');preview.id='orderPreview';preview.append(node('summary','Auftrag ansehen'));
 const text=node('textarea');text.id='orderText';text.rows=10;text.readOnly=true;text.setAttribute('aria-label','Auftragstext');preview.append(text);
 copy.onclick=async()=>{
  updatePrompt();if(copy.disabled||copy.hidden||starting)return;
  let order=currentOrder();
  if(order?.result){await loadResult(order,true);return;}
  if(!order&&usesInbox()){
   if(!localImageOrder()&&!inboxState?.folder){
    $('inbox').open=true;$('inboxFolder').focus();
    status.textContent='Zuerst den privaten Drive-Stammordner speichern. Deine Eingaben bleiben hier erhalten.';return;
   }
   const body=startBody(),epoch=generation;
   if(body.first&&!confirm('Für '+body.first.puzzle_id+' ist kein direkter Auftrag mehr aktiv oder ungeklärt? Nur dann den Empfang starten.'))return;
   const view=$('view');view.inert=true;
   starting=true;copy.disabled=true;setStartUnverified(true);
   try{
    const value=await inboxAction('start',body,false);
    if(epoch!==generation)return;
    order=value.orders.find(o=>o.puzzle_id===value.started);
    if(!order||order.result||!order.request_id||!order.prompt||(active&&order.puzzle_id!==active.puzzle_id)||
       (draft&&order.draft_id!==draft.id))throw Error('Auftragsstatus hat sich geändert. Bitte den aktuellen Stand prüfen.');
    if(draft){
     delete draft.localStart;saveDrafts();
     chooseMotif(order.puzzle_id);
    }
    else{
     const retained=body.action==='assessment'?hasUnsentCreativeInputs():
      body.action==='resume'&&(intent.selection||intent.parameters||intent.findings);
     if(!retained)viewEdited=0;
     updatePrompt();
    }
   }catch(exc){
    // A lost activation reply can already have an authoritative receipt.
    setStartUnverified(true);
    if(epoch===generation){
     starting=false;updatePrompt();await readInbox();
     if($('orderStatus'))$('orderStatus').textContent=startUnverified?inboxUnconfirmedMessage:currentOrder()?
      'Startantwort verloren. Gebundenen Auftrag erneut kopieren.':exc.message;
    }
    return;
   }
   finally{
    starting=false;view.inert=false;
    if(epoch!==generation||currentOrder())updatePrompt();
    else if(startUnverified)updatePrompt();
    else copy.disabled=false;
   }
   $('copyOrder').focus();
  }
  if(startBlocked(order)){blockInboxPrompt();return;}
  const target=$('orderText'),message=$('orderStatus'),shown=$('orderPreview'),epoch=generation;
  const payload=order?order.prompt:target.value,attempt=++copyAttempt;
  const stillSelected=()=>!startBlocked(order)&&attempt===copyAttempt&&epoch===generation&&target===$('orderText')&&target.value===payload&&order?.request_id===currentOrder()?.request_id;
  try{
   await navigator.clipboard.writeText(payload);
   if(stillSelected())message.textContent='Auftrag kopiert.';
  }catch{
   if(!stillSelected())return;
   shown.open=true;target.focus();target.select();message.textContent='Kopieren fehlgeschlagen. Den markierten Auftrag manuell oder erneut kopieren.';
  }
 };
 const secondary=node('div',undefined,'receiptActions');secondary.id='orderSecondary';
 const retry=node('button');retry.id='receiptRetry';retry.onclick=()=>changeReceipt('retry');
 const cancel=node('button','Automatische Übernahme abbrechen');cancel.id='receiptCancel';cancel.onclick=()=>changeReceipt('cancel');
 const explanation=node('p',undefined,'hint');explanation.id='cancelHint';
 secondary.append(retry,cancel,explanation);
 const retained=node('p','Vorgemerkte Wünsche bleiben in dieser Ansicht erhalten. Die Neubewertung betrifft nur das gewählte Bild und seine gebundenen Befundentscheidungen.','hint');
 retained.id='assessmentDraftNotice';retained.setAttribute('role','status');
 const check=node('button','Originalbeleg prüfen','primary');check.id='receiptCheck';check.hidden=true;
 check.onclick=async()=>{check.disabled=true;try{await readInbox();}finally{check.disabled=false;}};
 receipt.append(check);
 const effect=node('p','','orderEffect');effect.id='orderEffect';effect.setAttribute('role','status');
 const back=node('button','Zurück zur Auswahl');back.id='returnChoice';
 back.onclick=()=>Array.from(document.querySelectorAll('[data-choice]')).find(el=>el.dataset.choice===intent.selection)?.focus();
 actions.append(copy,back,status);
 const dispatch=node('div',undefined,'dispatch');
 dispatch.append(receipt,effect,execution,actions,destination,retained,preview,secondary);
 if(detail?.facts.state==='reveal_review')view.append(dispatch);
 else panel.append(dispatch);
 view.append(panel);updatePrompt();
}
function choose(id,kind,button){
 viewEdited++;
 if(intent.action==='raster_diagnosis'||(intent.action==='resume'&&kind==='background'&&PW.four(detail))){
  const mode=$('nextActionMode');mode.value='continue';mode.onchange();
 }
 if(detail?.facts.comparison&&(intent.action||'continue')==='continue'&&intent.selection===id){
  intent.selection=null;intent.kind=null;button.setAttribute('aria-pressed','false');updatePrompt();return;
 }
 if(PW.four(detail)&&kind==='background'&&intent.selection!==id&&$('approveGerman'))$('approveGerman').checked=false;
 intent.selection=id;intent.kind=kind;if($('correctionBase'))$('correctionBase').value=id;
 document.querySelectorAll('[data-choice]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.choice===id)));
 if(button.dataset.choice){button.setAttribute('aria-pressed','true');}
 refreshFinalPreview();const alternatives=$('backgroundOptions');if(alternatives)alternatives.open=false;updatePrompt();
 if(button.dataset.choice&&!$('copyOrder').disabled)$('copyOrder').focus();
}
function parseIdea(line){
 const fields=line.split('\t');
 if(fields.length!==5||/[\r\n]/.test(line))throw Error('Eine Zeile mit fünf durch Tabulatoren getrennten Feldern einfügen.');
 const [name,hint,width,height,mode]=fields;
 const escapes={'\\':'\\',t:'\t',r:'\r',n:'\n'};
 function decode(text){
  return text.replace(/\\(.|$)/gs,(_,key)=>{
   if(!Object.hasOwn(escapes,key))throw Error('Ungültige Maskierung in Motiv oder Hinweis.');
   return escapes[key];
  });
 }
 const brief=decode(name),notes=decode(hint);
 if(!brief.trim())throw Error('Der Motivname fehlt.');
 if(![width,height].every(axis=>/^(?:[1-9]|[1-4]\d|50)?$/.test(axis)))throw Error('Breite und Höhe müssen leer oder ganze Zahlen von 1 bis 50 sein.');
 if(!['','mono','color'].includes(mode))throw Error('Farbmodus muss leer, mono oder color sein.');
 return {brief,notes,grid:{width,height,mode}};
}
function newDraft(id,idea){
 const mapped=id&&inboxState?.drafts?.[id];
 if(mapped&&orderById(mapped)){chooseMotif(mapped);return;}
 rememberSelection('');dispose();active=null;detail=null;$('versions').hidden=true;$('motifStatus').textContent='Lokaler Entwurf';
 draft=drafts.find(d=>d.id===id)||{...idea,id:crypto.randomUUID(),localStart:true,brief:idea?.brief||''};
 if(!drafts.includes(draft)){drafts.push(draft);drafts=drafts.slice(-20);saveDrafts();}
 intent={brief:draft.brief,notes:draft.notes||'',grid:{...draft.grid},inputImage:draft.inputImage};
 $('view').replaceChildren();textTrigger($('view'),'Neues Motiv');progress($('view'),null);workflow($('view'),null);renderDrafts();
 $('jobs').selectedIndex=-1;
}
function renderDrafts(){
 const list=$('draftList');list.replaceChildren();if(!drafts.length)return;
 const label=node('label','Gespeicherten Motivtext als Entwurf öffnen'),select=node('select');
 const empty=node('option','Motivtext wählen …');empty.value='';select.append(empty);
 for(const d of drafts){const option=node('option',(d.brief.trim()||'Unbenannter Motivtext').slice(0,60));option.value=d.id;select.append(option);}
 select.value=draft?.id||'';select.onchange=()=>{if(select.value)newDraft(select.value);select.value=draft?.id||'';};label.append(select);list.append(label);
 if(draft){
  const remove=node('button','Entwurf verwerfen','discard');remove.onclick=()=>{
   if(!allowTextSwitch())return;
   const removed=draft,index=drafts.indexOf(draft);
   drafts.splice(index,1);draft=null;saveDrafts();dispose();intent={};renderDrafts();
   $('view').replaceChildren(node('h2','Entwurf verworfen'),node('p','Bis zum nächsten Wechsel kannst du ihn hier wiederherstellen.'));
   const undo=$('undoDraft'),epoch=generation,binding=JSON.stringify(drafts);
   undo.hidden=false;undo.focus();
   undo.onclick=()=>{
    if(epoch!==generation||draft||active||!undo.onclick)return;
    try{
     if(localStorage.getItem('pw-briefs')!==binding)throw Error();
    }catch{error('Entwürfe geändert oder nicht lesbar. Bitte neu laden.');return;}
    drafts.splice(index,0,removed);saveDrafts();newDraft(removed.id);$('motifBrief').focus();
   };
  };list.append(remove);
 }
}
let ideaRequest=0;
$('pasteIdea').onclick=async()=>{
 const ticket=++ideaRequest,epoch=navigationEpoch,edited=viewEdited;
 const current=()=>ticket===ideaRequest&&epoch===navigationEpoch&&edited===viewEdited;
 const dialog=$('ideaDialog'),input=$('ideaLine'),error=$('ideaError');
 function accept(line){
  if(!current())return;
  let idea;
  try{idea=parseIdea(line);}
  catch(exc){
   error.textContent=exc.message;
   if(!dialog.open)dialog.showModal();
   input.focus();
   return;
  }
  if(dialog.open)dialog.close();
  newDraft(null,idea);
 }
 input.value='';error.textContent='';
 $('cancelIdea').onclick=()=>dialog.close();
 $('acceptIdea').onclick=()=>accept(input.value);
 input.onpaste=event=>{
  // Validate raw text before the textarea normalizes carriage returns.
  event.preventDefault();
  accept(event.clipboardData.getData('text/plain'));
 };
 let line;
 try{line=await navigator.clipboard.readText();}
 catch{
  if(current()){
   dialog.showModal();
   input.focus();
  }
  return;
 }
 accept(line);
};
$('newJob').onclick=()=>newDraft();renderDrafts();
const roleNames={reveal:'Abschlussbilder',motif:'Motivvorlage',raster:'Rasterangebote',raster_draft:'Sichtungsentwürfe',background:'Hintergrundangebote'};
function node(tag,text,cls){const el=document.createElement(tag);if(text!==undefined)el.textContent=text;if(cls)el.className=cls;return el;}
function error(text){$('error').textContent=text;$('error').hidden=!text;}
function pause(ms,signal){return new Promise((resolve,reject)=>{
 const abort=()=>{clearTimeout(timer);reject(signal.reason);};
 const timer=setTimeout(()=>{signal?.removeEventListener('abort',abort);resolve();},ms);
 if(signal?.aborted)abort();else signal?.addEventListener('abort',abort,{once:true});
});}
async function request(path,options={},waitForImageSlot=false){
 for(let attempt=0;;attempt++){
  options.signal?.throwIfAborted();
  const response=await fetch(path,{...options,headers:{...options.headers,'X-Workspace-Session':token},cache:'no-store'});
  if(response.ok)return response;
  let body;try{body=await response.json();}catch{body={error:'Lokaler Dienst nicht erreichbar. Starter erneut öffnen.'};}
  if(options.method==='POST'||response.status!==503||(!waitForImageSlot&&attempt===4))throw Object.assign(new Error(body.error),{code:body.code,httpStatus:response.status});
  await pause(250*2**Math.min(attempt,3),options.signal);
 }
}
// Bound client requests as well as the server's independently held image slots.
let imageLoads=0;
const imageQueue=[];
function drainImages(){
 while(imageLoads<2&&imageQueue.length){
  const task=imageQueue.shift();
  if(task.signal.aborted){task.reject(task.signal.reason);continue;}
  imageLoads++;
  request(task.path,{signal:task.signal},true).then(r=>r.blob()).then(task.resolve,task.reject).finally(()=>{imageLoads--;drainImages();});
 }
}
function imageRequest(path,signal){return new Promise((resolve,reject)=>{imageQueue.push({path,signal,resolve,reject});drainImages();});}
function dispose(){
 park();boundView=null;previousPalette=null;
 $('largeImage').removeAttribute('src');
 leaveTextView();
 navigationEpoch++;$('undoDraft').hidden=true;$('undoDraft').onclick=null;
 $('finalOperations').hidden=true;$('finalSource').hidden=true;$('view').dataset.final='';$('view').inert=false;localSelection=null;viewEdited=0;closeRemoval();generation++;controller?.abort();controller=new AbortController();for(const url of urls)URL.revokeObjectURL(url);urls=[];assetLoads=new Map();readyImages=new Set();$('large').close();}
function sourceStatus(value){
 const age=value.synced_at?new Date(value.synced_at).toLocaleString('de-DE'):'unbekannt';
 const state=value.update?.state;
 if(state==='running')return 'Git-Quellen werden gesucht · '+Math.floor(value.update.elapsed_seconds||0)+' Sekunden';
 const failed=state==='error'||Boolean(value.sync_error);
 if(value.mode==='local')return failed?'Git-Aktualisierung fehlgeschlagen':'Nur lokale Gitstände';
 if(failed)return 'Remote-Aktualisierung fehlgeschlagen · letzter Cache: '+age;
 if(!value.remote_confirmed)return 'Remote nicht aktuell bestätigt · letzter Cache: '+age;
 return 'Remote zuletzt geladen: '+age;
}
function sourceErrors(value){
 return [...new Set([value.update?.error,value.sync_error,...(value.errors||[])].filter(Boolean))].join('\n');
}
function sourceClosed(id){return knownDone.has(id)||registeredReceipts.has(id)||finalRows.some(r=>r.job===id&&r.step==='done')||completedIn(listing,id);}
function visibleMotif(id){return sourceClosed(id)?undefined:listing?.motifs.find(m=>m.puzzle_id===id);}
function currentMotif(){return visibleMotif(selectedId());}
function versionControls(motif,id){
 $('versions').hidden=false;$('version').replaceChildren();
 const empty=node('option','Version bewusst wählen');empty.value='';$('version').append(empty);
 for(const [n,v] of motif.versions.entries()){const option=node('option',`${v.current?'Aktuell · ':''}${v.phase} · ${v.revision}`);option.value=String(n);$('version').append(option);}
 const index=motif.versions.findIndex(v=>v.sources.includes(id));$('version').value=index<0?'':String(index);
 $('jobSource').replaceChildren();
 const bound=listing.jobs.find(j=>j.id===id),placeholder=node('option',bound?`Aktiv: ${bound.source==='local'?'Lokal':'Remote'} · ${bound.commit.slice(0,8)} · Quelle wählen`:'Quelle wählen');placeholder.value='';$('jobSource').append(placeholder);
 const version=motif.versions[index];$('versionOrigin').textContent=version?.source_label||'';
 if(version)for(const jid of version.sources){const job=listing.jobs.find(j=>j.id===jid),option=node('option',`${job.source==='local'?'Lokal':'Remote'} · ${job.ref==='main'?'main':'Produktionsbranch'} · ${job.commit.slice(0,8)}`);option.value=jid;$('jobSource').append(option);}
 $('jobSource').value=remoteExplicit?id||'':'';$('jobSource').disabled=!version;setText($('motifStatus'),currentOrder()?orderStatus(currentOrder()):motif.status);$('versionNotes').textContent=motif.notes.join(' ');
}
function chooseMotif(puzzleId){
 const motif=visibleMotif(puzzleId),order=orderById(puzzleId);
 const final=finalRows.find(row=>row.job===puzzleId&&row.step!=='done');
 if(!motif&&!order&&!final)return;
 if(motif?.current_job)return open(motif.current_job);
 rememberSelection(puzzleId);$('jobs').value=puzzleId;
 $('jobs').title=$('jobs').selectedOptions?.[0]?.title||motif?.label||(order?orderTitle(order):puzzleId);
 dispose();active=null;localSelection=puzzleId;draft=null;detail=null;intent={};remoteExplicit=false;renderDrafts();
 const view=$('view');view.replaceChildren();
 textTrigger(view,motif?.title||(order?orderTitle(order):puzzleId));
 if(motif){
  versionControls(motif,null);
  view.append(node('p','Aktuelle Übergabe nicht eindeutig. Bitte eine Version wählen.','validation'),node('p',motif.notes.join(' '),'hint'));
 }else if(order){
  $('versions').hidden=true;setText($('motifStatus'),orderStatus(order));
  const completed=sourceClosed(puzzleId);
  if(!completed&&order.phase==='reveal'&&!order.work_head)progress(view,null);
  const origin=startBlocked(order)?'Empfangsstand unklar':completed?'In main abgeschlossen · lokale Nachbereitung':order.result?'Veröffentlichung bestätigt':
   order.work_head?'Der gebundene Gitstand ist hier noch nicht geladen.':'Erster Bildauftrag · noch nicht veröffentlicht';
  view.append(node('p',origin,'sourceRole'));
  if(order.brief)view.append(node('h3','Gebundenes Motivbriefing'),node('p',order.brief,'briefText'));
 }
 if(!motif&&!order)$('versions').hidden=true;
 if(order)receiptPanel(view);
 renderFinal();
}
function receiptPanel(view){
 const panel=node('section',undefined,'nextAction'),fields=node('div');
 fields.id='orderFields';panel.append(fields);orderControls(view,panel);
}
function completedIn(source,id){return source?.completion?.confirmed&&source.completion.completed_ids.includes(id);}
function navigationRows(){
 const rows=new Map((listing?.motifs||[]).filter(m=>!sourceClosed(m.puzzle_id)).map(m=>[m.puzzle_id,{id:m.puzzle_id,label:m.label||m.title||m.puzzle_id}]));
 for(const order of inboxState?.orders||[]){
  const id=order.puzzle_id,motif=listing?.motifs?.find(m=>m.puzzle_id===id);
  // Inbox status contains current orders only, including done awaiting acknowledgement.
  const remainder=Boolean(sourceClosed(id));
  const title=motif?.title||orderTitle(order),status=orderStatus(order);
  const short=title.length>40?title.slice(0,39)+'…':title;
  rows.set(id,{id,label:short+' – '+(remainder?'Abschlussrest':status),title:title+' – '+status,remainder});
 }
 for(const row of finalRows){
  const found=rows.get(row.job);
  if(row.step==='done')continue;
  if(!found||row.merge||sourceClosed(row.job)){
   const remainder=Boolean(found?.remainder||row.merge||sourceClosed(row.job)||['retire','retire-note','close-note'].includes(row.step));
   rows.set(row.job,{id:row.job,label:(found?.label||row.job)+' – '+row.label,remainder});
  }
 }
 return [...rows.values()];
}
function renderNavigation(){
 const rows=navigationRows(),signature=JSON.stringify(rows),select=$('jobs');
 if(signature!==navSignature){
  navSignature=signature;select.replaceChildren();
  const rest=node('optgroup');rest.label='Abschlussnachbereitung';
  for(const row of rows){
   const option=node('option',row.label);option.value=row.id;option.title=row.title||row.label;
   (row.remainder?rest:select).append(option);
  }
  if(rows.some(row=>row.remainder))select.append(rest);
  if(!rows.length){const empty=node('option','Keine offenen Produktionen');empty.value='';select.append(empty);select.value='';}
 }
 const selected=rows.find(row=>row.id===selectedId());select.title=selected?.title||selected?.label||'Offene Produktionen';
 if(selected)select.value=selected.id;else if(draft)select.selectedIndex=-1;
 return rows;
}
function selectAvailable(rows,keepId=selectedId()||lastSelection){
 const next=rows.find(r=>r.id===keepId)||rows.find(r=>!r.remainder)||rows[0];
 if(next)return chooseMotif(next.id);
 dispose();active=null;detail=null;intent={};remoteExplicit=false;
 rememberSelection('');$('jobs').value='';$('versions').hidden=true;$('motifStatus').textContent='';
 $('view').replaceChildren(node('h2','Keine offenen Produktionen'),node('p',drafts.length?'Über „Neues Motiv“ beginnen oder einen gespeicherten Motivtext ausdrücklich öffnen.':'Über „Neues Motiv“ beginnen.'));
 renderFinal();
}
function reconcileSelection(rows){
 if(draft||!listing||$('undoDraft').onclick)return false;
 const id=selectedId();
 if(id&&rows.some(r=>r.id===id)&&!(sourceClosed(id)&&(active||!$('versions').hidden)))return false;
 if(!id&&!rows.length)return false;
 selectAvailable(rows,id||lastSelection);
 return true;
}
function adopt(value,loadedJob=null,checked=false){
 if(!draft&&!checked&&detail){
  const next=value.motifs.find(m=>m.puzzle_id===selectedId())?.current_job;
  if(next)return open(next,false,loadedJob?.detail,value);
 }
 installListing(value);
 const rows=renderNavigation();
 if(draft)return;
 if(loadedJob&&visibleMotif(value.jobs.find(j=>j.id===loadedJob.id)?.puzzle_id))return open(loadedJob.id,false,loadedJob.detail);
 return selectAvailable(rows);
}
function installListing(value){
 listing=value;pending=null;
 // Once the adopted catalog itself excludes a job, its transient FINAL guard is redundant.
 if(value.completion?.confirmed)for(const id of value.completion.completed_ids){knownDone.delete(id);registeredReceipts.delete(id);}
 $('load').hidden=true;$('sourceStatus').textContent=sourceStatus(value);error(sourceErrors(value));
 renderNavigation();
}
function assetURL(id,asset,signal){
 if(!assetLoads.has(asset.id)){
  const cache=assetLoads,key=boundView&&JSON.stringify([boundView.key,asset.id,asset.role]);
  const hit=pictures.get(key);
  if(hit)touch(pictures,key,hit);
  const bytes=hit?Promise.resolve(hit):imageRequest('/api/jobs/'+id+'/assets/'+asset.id,signal);
  const promise=bytes.then(blob=>{
   signal.throwIfAborted();
   const url=URL.createObjectURL(blob);urls.push(url);
   return {url,key,blob};
  }).catch(exc=>{cache.delete(asset.id);throw exc;});
  cache.set(asset.id,promise);
 }
 return assetLoads.get(asset.id);
}
function findingControls(parent,value,target){
 const card=value.facts.candidates?.[target];if(!card)return;
 for(const instruction of card.instructions||[])parent.append(node('p','Geltende Vorgabe: '+instruction));
 for(const reason of card.missing)parent.append(node('p',reason,'validation'));
 for(const row of card.findings){
  const group=node('fieldset',undefined,'finding'),info=node('details'),state=node('p',undefined,'findingState');
  const legend=node('legend');legend.append(node('span',row.criterion,'criterion'),node('span',row.description));group.append(legend);
  const facts=node('dl');
  for(const [label,text] of [['Eigenschaft',row.properties],['Kontext',row.context],['Wirkung',row.effect],['Umfang',row.extent],['Geprüft mit',row.method]])facts.append(node('dt',label),node('dd',text));
  info.append(node('summary','Befund erklären'),facts);
  group.append(info,state);parent.append(group);
  if(!row.eligible){state.textContent=row.result+' · Voraussetzung offen';continue;}
  const check=node('input'),label=node('label'),treatment=node('textarea'),textLabel=node('label','Umgang mit diesem Befund');
  check.type='checkbox';treatment.maxLength=4096;treatment.rows=2;
  const stored=row.decision,edit=intent.findings?.[row.binding];
  check.checked=edit?.accepted??(stored?.action==='accept');
  treatment.value=edit?.treatment??stored?.treatment??'';
  const source=stored?.source?'Übernommen von '+stored.source.target:stored?.action==='accept'?'Annahme veröffentlicht':stored?.action==='revoke'?'Widerruf veröffentlicht':'Offen';
  function show(){const changed=intent.findings?.[row.binding];state.textContent=row.result+' · '+source+(changed?(check.checked?' · Annahme vorgemerkt':stored?.action==='accept'?' · Widerruf vorgemerkt':' · offen'):'');}
  group.dataset.finalFinding=row.binding;
  group.refreshFinding=()=>{
   const edit=intent.findings?.[row.binding];
   check.checked=edit?.accepted??(stored?.action==='accept');
   treatment.value=edit?.treatment??stored?.treatment??'';
   show();
  };
  function save(){
   viewEdited++;
   (intent.findings??={})[row.binding]={accepted:check.checked,treatment:treatment.value};
   show();updatePrompt();
  }
  check.onchange=()=>{if(check.checked&&!treatment.value.trim())treatment.value=stored?.treatment||'Unverändert beibehalten';save();};
  treatment.oninput=save;
  treatment.onblur=()=>{if(check.checked&&!treatment.value.trim()){treatment.value=stored?.treatment||'Unverändert beibehalten';save();}};
  label.append(check,node('span',' Abweichung annehmen'));textLabel.append(treatment);group.append(label,textLabel);show();
 }
}
function rasterDiagnosis(parent,value,asset,card){
 const {frame,crop}=card.diagnostics;
 const diagnosticStage=(value.facts.comparison||['raster_review','raster_ready'].includes(value.facts.state))&&!value.facts.originals.record.selected.raster;
 const button=(kind,label)=>{
  const option=node('button',label);option.dataset.diagnosis=kind;option.dataset.target=asset.id;option.disabled=true;
  option.onclick=()=>{
   const mode=$('nextActionMode');
   if(intent.diagnosis?.target!==asset.id||intent.diagnosis?.kind!==kind){delete intent.frameReason;$('frameReason').value='';}
   viewEdited++;
   intent.diagnosis={kind,target:asset.id,sha:card.definition_sha256,revision:card.revision,parameters:crop?.parameters_sha256};
   mode.value='raster_diagnosis';mode.onchange();
   (kind==='frame'?$('frameReason'):$('copyOrder')).focus();
  };parent.append(option);
 };
 if(!card.qualified)parent.append(card.choosable?node('p','Zertifiziert eindeutig lösbar · Urteile folgen nach der Wahl','hint'):
  node('p','Sichtungsentwurf – nicht integrationsbereit','validation'));
 if(frame){
  const detail=node('details',undefined,'finding');
  detail.append(node('summary','H-01 · Randregel: nicht erfüllt'),
    node('p',`Kandidat ${asset.id}, Endrevision ${card.revision}, ${card.width} × ${card.height} Zellen`),
    node('p',['left','right','top','bottom'].map(side=>`${sideNames[side]} ${frame.edges[side]?'belegt':'leer'}`).join(' · ')),
    node('p','Betroffene Achsen: '+frame.axes.map(axis=>PW.axes[axis]).join(', ')),
    node('p','Definitions-SHA-256: '+card.definition_sha256));
  parent.append(detail);
  if(frame.exception){
   const evidence=node('details',undefined,'finding');const e=frame.exception;
   evidence.append(node('summary','Gebundene technische frame-Ausnahme'),
    node('p',`${e.actor} · ${e.timestamp_utc}`),node('p',e.statement),
    node('p',`Beleg ${e.evidence.file} · SHA-256 ${e.evidence.sha256}`));
   parent.append(evidence);
  }else if(diagnosticStage)button('frame','Technische frame-Ausnahme erklären');
 }
 if(crop){
  const comparison=node('details',undefined,'finding');comparison.open=true;
  const d=size=>`${size.width} × ${size.height}`;
  comparison.append(node('summary','Gemessener Außenbeschnitt'),
   node('p',`Vorher ${d(crop.before)} → nachher ${d(crop.after)} Zellen`),
   node('p',Object.entries(crop.removed).filter(([,n])=>n).map(([side,n])=>
    `${sideNames[side]} ${n} ${['left','right'].includes(side)?'Spalte(n)':'Zeile(n)'}`).join(' · ')+` · ${crop.removed_cells} leere Zellen`));
  const limits=Object.keys(crop.changes).map(axis=>{
   const c=crop.constraints[axis];
   return `${PW.axes[axis]}: Ziel ${c.target}, Minimum ${c.minimum}, Maximum ${c.maximum??'offen'}`;
  });
  if(limits.length)comparison.append(node('p',`Alternative ${crop.parameter+1} · ${limits.join(' · ')}`),
    node('p',`Vorschlag · ${PW.cropChanges(crop).join(' · ')} · alle übrigen Werte bleiben gültig.`));
  parent.append(comparison);
  if(diagnosticStage&&limits.length)button('crop','Korridor ändern und Rasterwahl beabsichtigen');
 }
}
function assetCard(value,id,asset,selectable=true,comparisonOf=null){
 const title=comparisonOf?candidateTitle(comparisonOf)+' · '+asset.caption:candidateTitle(asset);
 const current=generation,signal=controller.signal;
 const figure=node('figure',undefined,'card'),canvas=node('div',undefined,'canvas'),status=node('p','Original wird geladen …');
 canvas.dataset.role=asset.role;canvas.append(status);
 const caption=node('figcaption');caption.append(node('h3',title));
 const card=value.facts.candidates?.[asset.id];
 const offered=value.offers.some(o=>o.asset_ids.includes(asset.id));
 const report=value.facts.comparison,entry=report?.candidates[asset.id];
 if(entry){
  const group=report.offer.eligible[asset.id],source=group==='direct'?'Direkt':group?'Vorlage '+group:'Entwurf';
  const cause=report.offer.rejected[asset.id]||report.offer.conflicts[asset.id];
  caption.append(node('p',asset.id+' · '+source+' · Revision '+entry.revision),
   node('p',entry.width+' × '+entry.height+' · '+entry.mode+' · Farben '+entry.colors+' · '+entry.screening));
  if(entry.difficulty)metadata(caption,{facts:{metadata:{difficulty:entry.difficulty}}});
  if(entry.origin.kind==='correction')caption.append(node('p','Korrektur von '+entry.origin.source));
  if(cause)caption.append(node('p',cause,'validation'));
  if(report.members[0]===asset.id)caption.append(node('strong','Empfehlung der Vorauswahl'));
 }
 if(card?.diagnostics)rasterDiagnosis(caption,value,asset,card);
 if(card?.screening){
  // PW-RASTER-B: source and short AI screening per revision; only "Geeignet" can be offered.
  const origin=card.origin||{};
  const source=origin.kind==='direct'?'Direktentwurf aus dem Abschlussbild':origin.kind==='correction'?'Korrektur von '+origin.parent?.id:'Sweep aus der Motivvorlage';
  caption.append(node('p',`${source} · KI-Sichtung: ${card.screening}`,card.screening==='Geeignet'?'hint':'validation'));
 }
 if(card&&offered&&selectable){
  const status=node('p',undefined,'readiness');status.dataset.readiness=asset.id;caption.append(status);
 }
 if(card&&value.facts.state==='reveal_review'&&card.findings.length){
  const review=node('details',undefined,'review');
  review.append(node('summary',card.findings.map(f=>f.criterion+' · '+f.description).join(' · ')));
  findingControls(review,value,asset.id);caption.append(review);
 }else if(selectable||PW.step(value)===(PW.four(value)?4:5)||asset.role!=='background')findingControls(caption,value,asset.id);
 const choices=[];
 if(selectable)for(const offer of value.offers.filter(o=>o.asset_ids.includes(asset.id)&&PW.step(value)<5)){
  if(!card||offer.label!==asset.caption)caption.append(node('p',offer.label));
  const select=node('button','Diese Variante wählen');select.dataset.choice=offer.id;if(value.facts.candidates)select.dataset.candidate=asset.id;select.setAttribute('aria-pressed',String(intent.selection===offer.id));select.disabled=true;select.onclick=()=>choose(offer.id,offer.kind,select);caption.append(select);choices.push(select);
 }
 if(card&&selectable&&(offered||asset.role==='raster_draft')){
  const correction=node('button','Korrigieren');correction.dataset.reworkShortcut='true';
  correction.onclick=()=>{
   const mode=$('nextActionMode');mode.value='rework';mode.onchange();
   choose(asset.id,asset.role==='raster_draft'?'raster':asset.role,correction);
   $('correctionFeedback').focus();
  };caption.append(correction);
 }
 const button=node('button','Großansicht öffnen');button.disabled=true;button.className='enlarge';caption.append(button);
 figure.append(canvas,caption);
 const beforeId=card?.diagnostics?.crop?.before_asset;
 if(beforeId){
  const before=value.assets.find(a=>a.id===beforeId);
  if(before)figure.append(assetCard(value,id,before,false,asset));
 }
 const retry=node('button','Bild erneut laden');retry.hidden=true;caption.append(retry);
 const load=async()=>{
  let picture;
  retry.hidden=true;status.textContent='Original wird geladen …';status.className='';canvas.replaceChildren(status);
  try{
   picture=await assetURL(active.id,asset,signal);
   if(current!==generation)return;
   const {url,key,blob}=picture;
   const img=node('img');img.src=url;img.alt=title;
   if(typeof img.decode==='function')await img.decode();
   if(current!==generation||signal.aborted)return;
   if(key)keepPicture(key,blob);
   canvas.replaceChildren(img);readyImages.add(asset.id);button.disabled=false;choices.forEach(b=>b.disabled=false);
   button.onclick=()=>{$('largeTitle').textContent=title;$('largeImage').dataset.role=asset.role;$('largeImage').src=url;$('largeImage').alt=title;$('zoom').value='fit';zoom();$('large').showModal();};
   updatePrompt();
  }catch(exc){
   if(current===generation&&exc.name!=='AbortError'){
    if(picture&&!readyImages.has(asset.id)){
     const {key,url,blob}=picture;
     if(pictures.delete(key))pictureBytes-=blob.size;
     const index=urls.indexOf(url);
     if(index>=0){URL.revokeObjectURL(url);urls.splice(index,1);}
    }
    readyImages.delete(asset.id);assetLoads.delete(asset.id);status.textContent=exc.message;status.className='error';retry.hidden=false;updatePrompt();
   }
  }
 };retry.onclick=load;load();return figure;
}
const pendingNotes=new Map();
globalThis.addEventListener?.('beforeunload',event=>{
 if(openReply()||[...sessions.values()].some(s=>s.edited)||viewEdited&&detail||textInputs.size||pendingNotes.size||(losses().length&&!currentOrder())){event.preventDefault();event.returnValue='';}
});
function editorialPanel(view,value){
 const note=value.facts.originals?.record?.info;
 if(!note)return;
 const key=sourceBinding(value),panel=node('section',undefined,'motifNote');
 panel.append(node('h3','Motivinformation · Deutsch','sectionTitle'));
 const describe=(parent,copy)=>{
  parent.append(node('p',copy?.text||'Noch kein Text','noteText'));
  if(!copy)return;
  const evidence=node('details');
  evidence.append(node('summary','Belege und Begründung · '+({fact:'Sachtext',mixed:'Gemischt',fiction:'Fiktion'})[copy.kind]));
  for(const item of copy.sources)evidence.append(node('p',[item.title,item.locator,item.claim].join('\n'),'noteText'));
  if(copy.exception)evidence.append(node('p',copy.exception,'noteText'));
  parent.append(evidence);
 };
 describe(panel,note.draft);
 const approved=['registered','editorially_approved'].includes(value.facts.state);
 panel.append(node('p',value.facts.info_error||(approved?'Mit der Endabnahme geprüft.':'Entwurf · Redaktionelle Prüfung mit der Endabnahme offen.'),value.facts.info_error?'validation':'hint'));
 if(note.proposal){
  panel.append(node('h4','Vorschlag zum Vergleich'));
  describe(panel,note.proposal);
 }
 view.append(panel);
 if(value.facts.state==='registered')return;
 if(PW.closing(value))panel.append(node('p','Mit der Endabnahme bestätigst du, dass du Motivbezug, Text und Belege geprüft hast und diese Fassung freigibst.'));
 const form=node('details'),fields=node('div'),message=node('p','','hint');
 form.open=Boolean(pendingNotes.has(key));
 form.append(node('summary','Text und Belege bearbeiten'),fields,message);
 panel.append(form);
 const saved=pendingNotes.get(key);
 const epoch=generation;
 let draft,history;
 const undo=button(form,'Rückgängig',()=>{
  if(!history||generation!==epoch||detail!==value||pendingNotes.get(key)!==history.after)return;
  fill(history.draft);
  if(history.dirty)changed();
  else{pendingNotes.delete(key);invalidate();message.textContent='';updatePrompt();}
  fields.querySelector?.('textarea')?.focus();
 });
 function invalidate(){history=null;undo.hidden=true;}
 invalidate();
 function replace(source,discard){
  const before={draft,dirty:pendingNotes.has(key)};
  fill(source);
  if(discard){pendingNotes.delete(key);message.textContent='';updatePrompt();}
  else changed();
  history={...before,after:pendingNotes.get(key)};undo.hidden=false;
 }
 function changed(){
  invalidate();
  if($('approveGerman'))$('approveGerman').checked=false;
  pendingNotes.set(key,{id:value.puzzle_id,label:boundView?.label||value.commit,draft});
  message.textContent='Ungespeicherte Änderung · Vor dem nächsten Auftrag speichern oder verwerfen.';
  updatePrompt();
 }
 function input(parent,label,obj,name,rows=2){
  const wrap=node('label',label),box=node('textarea');
  box.rows=rows;box.maxLength=16384;box.value=obj[name]??'';
  box.oninput=()=>{obj[name]=name==='exception'&&!box.value?null:box.value;changed();};
  wrap.append(box);parent.append(wrap);
 }
 function button(parent,label,click){
  const control=node('button',label);control.type='button';control.onclick=click;parent.append(control);return control;
 }
 function fill(source){
  draft=structuredClone(source||{kind:'fact',text:'',exception:null,sources:[]});
  fields.replaceChildren();
  input(fields,'Spielertext · Richtwert 50–90 Wörter in ein bis zwei Absätzen',draft,'text',7);
  const wrap=node('label','Art'),kind=node('select');
  for(const [id,title] of Object.entries({fact:'Sachtext',mixed:'Fakten und Fiktion',fiction:'Reine Fiktion'})){
   const option=node('option',title);option.value=id;kind.append(option);
  }
  kind.value=draft.kind;kind.onchange=()=>{draft.kind=kind.value;changed();};
  wrap.append(kind);fields.append(wrap,node('h4','Interne Belege'));
  draft.sources.forEach((source,index)=>{
   const row=node('fieldset');
   input(row,'Titel',source,'title',1);input(row,'Fundstelle',source,'locator');input(row,'Belegte Aussage',source,'claim');
   button(row,'Quelle entfernen',()=>{draft.sources.splice(index,1);fill(draft);changed();});fields.append(row);
  });
  button(fields,'Quelle hinzufügen',()=>{draft.sources.push({title:'',locator:'',claim:''});fill(draft);changed();});
  input(fields,'Begründung bei abweichender Länge oder Absatzzahl',draft,'exception');
 }
 fill(saved?.draft||note.draft);
 if(saved)message.textContent='Ungespeicherte Fassung wiederhergestellt.';
 for(const [origin,old] of pendingNotes){
  if(old.id!==value.puzzle_id||origin===key)continue;
  const compare=node('details');
  compare.append(node('summary','Ältere Eingabe vergleichen · '+old.label));
  describe(compare,old.draft);
  button(compare,'Text und Belege übernehmen',()=>{
   if(pendingNotes.get(origin)===old&&confirm('Geprüfte Eingabe auf den angezeigten Stand übertragen?'))replace(old.draft,false);
  });
  button(compare,'Ältere Eingabe verwerfen',()=>{
   if(confirm('Ältere Eingabe und Belege verwerfen?')){pendingNotes.delete(origin);compare.remove();}
  });
  form.append(compare);
 }
 if(note.proposal)button(form,'Vorschlag ins Formular übernehmen',()=>replace(note.proposal,false));
 button(form,'Eingaben verwerfen',()=>replace(note.draft,true));
 const save=button(form,'Fassung im Arbeitsbranch speichern',async()=>{
  if(pending||remoteFresh===false||currentOrder()){message.textContent='Aktuellen Stand laden und offenen Empfang zuerst abschließen.';return;}
  if(epoch!==generation||detail!==value)return;
  invalidate();const sent=pendingNotes.get(key);
  save.disabled=true;
  try{
   await inboxAction('edit',{puzzle_id:value.puzzle_id,jid:active.id,snapshot:listing.snapshot,expected:value.commit,draft});
   if(pendingNotes.get(key)===sent)pendingNotes.delete(key);
   if(epoch===generation&&detail===value){
    // Saving the text leaves candidate and grid choices unsent.
    const pendingText=pendingNotes.has(key);
    viewEdited=pendingText||losses().length?1:0;
    if(!pendingText)message.textContent='Lokal vorgemerkt. Veröffentlichung und Rücklesen ausstehend.';
    if($('textDialog')?.open){
     $('textFeedback').textContent='Speicherung läuft. Zurück zum ursprünglichen Empfang und veröffentlichten Stand bestätigen.';
     form.inert=true;
    }
    updatePrompt();
   }
  }catch(exc){message.textContent=exc.message;}
  finally{save.disabled=false;}
 });
}

function finalOverview(view,value,id){
 const section=node('section',undefined,'finalOverview');section.append(node('h3',PW.needsContext(value)?'Grundlage der Kontextzeichnungen':'Deine Schlussauswahl','sectionTitle'));
 section.append(node('p','Gewähltes Raster und zugehöriges Abschlussbild. Die Hintergrundwahl wird erst mit dem gesendeten Schlussauftrag bestätigt.','hint'));
 const cards=node('div',undefined,'closingCards');
 const roles=[['raster','Gewähltes Raster'],['reveal','Zugehöriges Abschlussbild']];
 if(value.facts.candidates&&value.facts.originals.record.selected.motif)roles.push(['motif','Gewählte Motivvorlage']);
 for(const [role,label] of roles){
  const slot=node('div');slot.append(node('h4',label));
  const assets=value.assets.filter(a=>a.id===(value.facts.composition?.[role]??value.facts.originals?.record?.selected?.[role])&&a.role===role);
  if(assets.length===1)slot.append(assetCard(value,id,assets[0],false));else slot.append(node('p','Originalbindung fehlt oder ist uneindeutig.','validation'));
  cards.append(slot);
 }
 const background=node('div',undefined,'summaryBackground');background.id='summaryBackground';cards.append(background);
 section.append(cards);findingControls(section,value,'@selection');view.append(section);refreshFinalPreview();
}
function refreshFinalPreview(){
 const slot=$('summaryBackground');if(!slot||!detail||!active)return;
 slot.replaceChildren(node('h4',detail.facts.state==='background_review'?'Vorgemerkter Hintergrund':'Bestätigter Hintergrund'));
 if(PW.needsContext(detail)&&!intent.selection)return;
 try{
  const result=PW.finalAssets(detail,intent);
  if(['none','standard'].includes(result.choice))slot.append(node('p',result.choice==='none'?'Bewusst kein Hintergrund':'Standardhintergrund','noneChoice'));
  else slot.append(assetCard(detail,active.id,result.background,false));
 }catch(exc){slot.append(node('p',exc.message,'validation'));}
}
function technicalDetails(view,value){
 const panel=node('details',undefined,'technicalDetails');panel.id='technicalDetails';panel.append(node('summary','Technische Details & vollständige Übergabedaten'));
 panel.append(node('p',value.facts.verification,'hint'));
 const text=node('textarea');text.readOnly=true;text.rows=14;text.setAttribute('aria-label','Technische Übergabedaten');
 text.value=JSON.stringify({commit:value.commit,source_url:value.source_url,publication:value.publication,record:value.record,facts:value.facts,assets:value.assets,offers:value.offers},null,2);
 const copy=node('button','Übergabedaten kopieren'),status=node('p',undefined,'hint');status.setAttribute('role','status');
 copy.onclick=async()=>{try{await navigator.clipboard.writeText(text.value);status.textContent='Übergabedaten kopiert.';}catch{text.focus();text.select();status.textContent='Bitte die markierten Übergabedaten manuell kopieren.';}};
 panel.append(copy,status,text);view.append(panel);
}
async function open(id,explicit=false,loadedDetail=null,source=listing){
 const job=source?.jobs.find(j=>j.id===id);
 if(!job||sourceClosed(job.puzzle_id)||completedIn(source,job.puzzle_id)||!source.motifs.some(m=>m.puzzle_id===job.puzzle_id))return;
 dispose();draft=null;detail=null;intent={};remoteExplicit=explicit;
 if(source!==listing)installListing(source);
 rememberSelection(job.puzzle_id);renderDrafts();
 const current=generation,signal=controller.signal;
 active=job;renderNavigation();versionControls(currentMotif(),id);
 const view=$('view');
 view.replaceChildren(node('h2',job.title||job.puzzle_id),node('p',job.puzzle_id+' · '+job.revision+' · Originalbindungen und Bilder werden geprüft …'));
 renderFinal();globalThis.scrollTo?.(0,0);
 const live=()=>current===generation&&source===listing&&!sourceClosed(job.puzzle_id);
 // A list handle is useful only inside its own immutable snapshot. A rotated
 // handle always needs a detail read before we compare the full content.
 const lookup=JSON.stringify([source.snapshot,job]);
 const cached=!loadedDetail&&source.snapshot&&details.get(lookup);
 try{
  const value=loadedDetail||cached?.value||await(await request('/api/jobs/'+id,{signal})).json();
  if(!live())return;
  if(value.puzzle_id!==job.puzzle_id||value.commit!==job.commit||value.revision!==job.revision||
    value.source!==job.source||value.branch!==job.ref)
   throw Error('Quellenbindung geändert. Bitte neu suchen.');
  const binding=cached?.binding||await bindView(job,value);
  if(!live())return;
  const saved=sessions.get(binding.key);
  boundView=binding;detail=value;
  if(saved){
   intent={...saved.fields};viewEdited=saved.edited;previousPalette=saved.palette;
  }
  view.replaceChildren();textTrigger(view,value.title);
  view.append(node('span',value.puzzle_id+' · '+value.revision+' · '+(value.source==='remote'?'Remote':'Lokal')+' '+value.commit.slice(0,8),'identity'));
  view.append(node('span',PW.needsContext(value)?'Raster bestätigt · Kontext offen':value.facts.comparison?'Motivabstraktion und Rasterangebote':({brief_ready:'Briefing bereit',reveal_review:'Abschlussbilder zur Wahl',motif_review:'Motivvorlage zur Freigabe',motif_approved:'Rasterproduktion beauftragt',raster_review:'Rasterprüfung offen',raster_ready:'Geprüfte Raster zur Wahl',background_review:'Kontextzeichnungen zur Wahl',content_ready:'Bereit zur Endabnahme',editorially_approved:'Endabnahme liegt vor',registered:'Lokal registriert'})[value.facts.state]||value.facts.state,'badge'));
  if(value.facts.test_only)view.append(node('span','Technische Testdaten','badge'));
  progress(view,value);metadata(view,value);
  const comparing=value.facts.state==='reveal_review';
  if(!comparing&&value.facts.published)publishedContext(view,value);
  // Original pending gates are historical context, not fresh reader failures.
  const points=[];
  for(const blocker of value.facts.blockers){
   const key=blocker.split(':',1)[0];
   if(key==='final_editorial'){
    if(['background_review','content_ready'].includes(value.facts.state))points.push(['Die Endabnahme wird erst mit dem gesendeten Schlussauftrag erteilt.','hint']);
   }else if(key==='background_choice'){
    if(value.facts.state==='background_review')points.push(['Wähle einen Hintergrund oder verzichte ausdrücklich darauf.','hint']);
   }else if(key==='storage'){
    if(!value.source_url)points.push(['Remote-Veröffentlichung noch nicht bestätigt. Originale sichern und Quellen aktualisieren.','validation']);
   }else points.push([blocker,'validation']);
  }
  if(points.length){
   const issues=node('section',undefined,'openPoints');issues.append(node('h3','Noch zu entscheiden oder zu prüfen'));
   for(const [text,style] of points)issues.append(node('p',text,style));view.append(issues);
  }
  const final=PW.closing(value);
  if(final)finalOverview(view,value,id);
  if(!comparing)editorialPanel(view,value);
  const comparison=value.facts.comparison;
  if(comparison){
   const {offer,used,limits,members}=comparison;
   view.append(node('h3',offer.complete?'Sechs Raster zur Wahl':offer.subset_accepted?'Angenommene Teilmenge':members.length?'Teilmenge zur Prüfung':'Noch kein wählbares Angebot'),
    node('p',`Rasterversuche ${used.raster_candidates} von ${limits.raster_candidates} · Fehlend direkt ${offer.missing.direct}, A ${offer.missing.A}, B ${offer.missing.B}`));
   for(const [key,cause] of Object.entries({...offer.template_errors,...offer.conflicts}))
    view.append(node('p',key+' · '+cause,'validation'));
   if(!offer.ready)view.append(node('p',offer.remaining?'Fehlende Raster innerhalb des Budgets nachproduzieren.':'Budget erschöpft. Für weitere Versuche das Gesamtlimit erhöhen.'));
  }
  const sources=value.facts.raster_sources;
  const screeningStage=sources&&PW.step(value)===3&&!value.facts.originals?.record?.selected?.raster;
  const groups=comparison?[['reveal','raster','raster_draft']]:final?(value.facts.state==='background_review'?[['background']]:[]):screeningStage?[['reveal','raster','raster_draft'],['motif']]:[['reveal','motif'],['raster'],['raster_draft']];
  let gallery=view;
  if(value.facts.state==='background_review'){gallery=node('details',undefined,'backgroundOptions');gallery.id='backgroundOptions';gallery.open=true;gallery.append(node('summary','Kontextzeichnungen vergleichen & wählen'));view.append(gallery);}
  const shownComparisons=new Set();
  const comparisonAssets=new Set(Object.values(value.facts.candidates||{}).map(c=>c.diagnostics?.crop?.before_asset));
  for(const roles of groups){
   const assets=value.assets.filter(a=>{
    if(comparison&&a.role==='reveal'&&a.id!==value.facts.originals.record.selected.reveal)return false;
    if(comparison&&comparison.members.length&&a.role!=='reveal'&&!comparison.members.includes(a.id))return false;
    if(!roles.includes(a.role)||comparisonAssets.has(a.id))return false;
    if(!value.facts.candidates&&['reveal','motif'].includes(a.role)){const key=a.role+':'+a.location.sha256;if(shownComparisons.has(key))return false;shownComparisons.add(key);}
    if(a.role==='raster'&&PW.step(value)===3&&value.offers.some(o=>o.kind==='raster')&&!value.offers.some(o=>o.kind==='raster'&&o.asset_ids.includes(a.id)))return false;
    return true;
   });
   if(!assets.length)continue;
   if(!comparing)gallery.append(node('h3',roles.length===3?'Originalabschlussbild & Raster im Vergleich':roles.length===2?'Abschlussbild & Motiv im Vergleich':roleNames[roles[0]],'sectionTitle'));
   if(sources&&!comparing&&roles.length===3)gallery.append(node('p',`Sweep ${sources.sweep} von ${sources.targets.sweep} · Direktentwürfe ${sources.direct} von ${sources.targets.direct} · Korrekturen ${sources.correction}. Angeboten werden nur zertifizierte Raster mit KI-Sichtung „Geeignet“.`,'hint'));
   const cards=node('div',undefined,'cards');gallery.append(cards);for(const asset of assets)cards.append(assetCard(value,id,asset));
  }
  workflow(view,value);
  if(comparing){
   if(value.facts.published)publishedContext(view,value);
   editorialPanel(view,value);
  }
  technicalDetails(view,value);removalAction(view,value);
  comparisons(view);
  renderFinal();restoreView(saved);
  if(source.snapshot){
   touch(details,lookup,{value,binding});
   if(details.size>detailLimit)details.delete(details.keys().next().value);
  }
  sessions.delete(binding.key);
  if(!saved)reconcileResult();
 }catch(exc){
  if(!live()||exc.name==='AbortError')return;
  details.delete(lookup);detail=null;boundView=null;intent={};controller.abort();
  const retry=node('button','Arbeitsstand erneut laden');
  retry.onclick=()=>open(id,explicit);
  view.replaceChildren(node('h2',job.title||job.puzzle_id),node('p',job.puzzle_id+' · '+exc.message,'error'),retry);
  if(currentOrder())receiptPanel(view);
 }
}
function zoom(){const img=$('largeImage'),value=$('zoom').value;img.classList.toggle('zoomed',value!=='fit');if(value==='fit')img.removeAttribute('width');else img.width=img.naturalWidth*Number(value);}
$('largeImage').onload=zoom;$('zoom').onchange=zoom;$('close').onclick=()=>$('large').close();$('jobs').onchange=()=>chooseMotif($('jobs').value);
$('version').onchange=()=>{const version=currentMotif()?.versions[Number($('version').value)];if($('version').value!==''&&version)open(version.sources[0]);};
$('jobSource').onchange=()=>{if($('jobSource').value)open($('jobSource').value,true);};
// Destructive plans live only in this dialog, never in browser storage.
let removalEpoch=0,removalBusy=false;
function closeRemoval(){removalEpoch++;$('removal')?.close();}
async function removalPost(route,body){
 return (await request('/api/removal/'+route,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)})).json();
}
function removalAction(view,value){
 const old=view.querySelector?.('.removalAction');
 if(old)old.remove();
 const area=node('section',undefined,'removalAction'),button=node('button','Produktion entfernen','danger');
 const reason=value.removal_unavailable||(!remoteExplicit?'Zur Entfernung zuerst die konkrete Remotequelle ausdrücklich wählen.':null);
 button.disabled=Boolean(reason);
 button.onclick=()=>previewRemoval({job_id:active.id,snapshot:listing.snapshot});
 area.append(button,node('p',reason||'Entfernt den ganzen Produktionsbranch im Remote. Zunächst werden Ziel und Schutzbedingungen geprüft.','hint'));
 view.append(area);
}
async function previewRemoval(binding){
 closeRemoval();const epoch=removalEpoch,dialog=$('removal'),body=$('removalBody');
 body.replaceChildren(node('h2','Produktion entfernen'),node('p','Ziel, PRs und lokale Sicherheit werden geprüft …'));
 $('removalClose').disabled=false;dialog.showModal();
 try{
  const plan=await removalPost('preview',binding);
  if(epoch!==removalEpoch)return;
  const local=plan.kind==='local';
  body.replaceChildren(node('h2',local?'Lokalen Branchref bereinigen':'Produktion entfernen'));
  body.append(node('p',local?'Die Remoteentfernung ist bereits bestätigt. Dieser zusätzliche Schritt entfernt ausschließlich den lokalen Ref.':'Der gesamte Remote-Branch mit allen aufgeführten Revisionen wird entfernt.'));
  const facts=node('dl',undefined,'removalFacts');
  const rows=[['Repository',plan.repository],['Quelle',local?'Lokaler Branchref nach Remoteentfernung':'Remote'],['Branch',plan.branch],['Voller Ref',plan.ref],['Geprüfte SHA',plan.sha],['Produktion',plan.title+' · '+plan.puzzle_id],['Betroffene Revisionen',plan.revisions.join(', ')],['Lokaler Ref',plan.local.sha||'Nicht vorhanden'],['Worktrees',plan.local.checked_out?`${plan.local.checked_out} mit ausgechecktem Zielbranch`:'Zielbranch in keinem Worktree ausgecheckt'],['Pull Requests',plan.prs.length?plan.prs.map(p=>`#${p.number}: ${p.merged?'gemergt':p.state==='open'?'offen':'geschlossen, nicht gemergt'}`).join('; '):'Keine passenden PRs'],['Auf main',plan.main.revisions.length||plan.main.registered?`Revisionen: ${plan.main.revisions.join(', ')||'keine Authoringstände'} · Katalog: ${plan.main.registered?'vorhanden':'nicht verzeichnet'}`:'Keine Stände dieser Produktion verzeichnet']];
  for(const [label,text] of rows)facts.append(node('dt',label),node('dd',text));
  body.append(facts);
  for(const warning of plan.warnings)body.append(node('p',warning,'validation'));
  if(plan.blockers.length){for(const blocker of plan.blockers)body.append(node('p',blocker,'error'));return;}
  if(!local&&losses().length)body.append(node('p','Bei der Entfernung entfallen: '+losses().join(', '),'validation'));
  body.append(node('p','Maininhalte, Arbeitsdateien und Worktrees bleiben erhalten. Diese Bestätigung gilt drei Minuten.','hint'));
  const label=node('label','Zur Bestätigung den exakten Branchnamen selbst eingeben'),input=node('input');
  input.type='text';input.autocomplete='off';input.spellcheck=false;input.id='removalConfirmation';label.append(input);
  const confirm=node('button',local?'Lokalen Ref jetzt entfernen':'Remote-Branch jetzt entfernen','danger');confirm.disabled=true;
  input.oninput=()=>{confirm.disabled=input.value!==plan.branch;};
  input.onpaste=e=>e.preventDefault();input.ondrop=e=>e.preventDefault();
  body.append(label,confirm);input.focus();
  confirm.onclick=async()=>{
   if(removalBusy||input.value!==plan.branch)return;
   removalBusy=true;confirm.disabled=true;input.disabled=true;$('removalClose').disabled=true;
   if(!local&&plan.external_assets)confirm.textContent='Warte auf den bestätigten Releaseabbau …';
   try{
    const result=await removalPost('confirm',{plan_id:plan.plan_id,job_id:plan.job_id,snapshot:plan.snapshot,confirmation:input.value});
    if(epoch!==removalEpoch)return;
    if(result.listing){
     // The typed confirmation already covered loss of the removed source.
     if(result.removed&&!local&&active?.id===binding.job_id){detail=null;intent={};}
     await adopt(result.listing);
    }
    showRemovalResult(result);
   }catch(exc){showRemovalResult({removed:false,message:exc.message+' Keine weitere Aktion ausgeführt oder bestätigt. Vor einem neuen Versuch Quellen neu prüfen.'});}
   finally{removalBusy=false;$('removalClose').disabled=false;}
  };
 }catch(exc){if(epoch===removalEpoch)body.replaceChildren(node('h2','Entfernung nicht möglich'),node('p',exc.message,'error'));}
}
function showRemovalResult(result){
 const dialog=$('removal'),body=$('removalBody');
 body.replaceChildren(node('h2',result.removed?(result.kind==='local'?'Lokaler Ref entfernt':'Remote-Branch entfernt'):'Entfernung nicht bestätigt'),node('p',result.message,result.removed?'':'error'));
 if(result.branch)body.append(node('p',result.branch,'removalBranch'));
 if(result.cache_error)body.append(node('p',result.cache_error,'error'));
 if(result.receipt_id){
  const label=node('label'),choice=node('input'),button=node('button','Lokale Bereinigung vorprüfen');
  choice.type='checkbox';choice.checked=false;button.disabled=true;
  label.append(choice,node('span',' Optional auch den sicheren lokalen Branchref bereinigen'));
  choice.onchange=()=>{button.disabled=!choice.checked;};
  button.onclick=()=>previewRemoval({receipt_id:result.receipt_id});
  body.append(node('p','Der lokale Branch bleibt zunächst erhalten; offene Lieferungen bleiben in der aktiven Auswahl sichtbar.','hint'),label,button);
 }
 body.append(node('p','Maininhalte und weitere lokale Stände bleiben erhalten. In main registrierte Rätsel sind aus der aktiven Produktion ausgeblendet.','hint'));
 if(!dialog.open)dialog.showModal();
}
$('removalClose').onclick=()=>{if(!removalBusy)closeRemoval();};
$('removal').oncancel=e=>{if(removalBusy)e.preventDefault();else closeRemoval();};
let pollTimer=null,sourceRequest=0;
async function checkSources(value){
 clearTimeout(pollTimer);
 const update=value.update||{state:'done'};
 // The native launcher can open the browser before its initial Git scan starts.
 if(!listing&&!value.snapshot&&update.state==='idle'){
  $('sourceStatus').textContent='Erste Git-Suche wird vorbereitet …';
  pollTimer=setTimeout(pollSources,500);
  return;
 }
 const running=update.state==='running';
 $('refresh').disabled=running;
 if(running){
  $('sourceStatus').textContent=sourceStatus(value);
  pollTimer=setTimeout(pollSources,1000);
  return;
 }
 remoteFresh=update.state==='error'||value.sync_error?false:value.mode==='remote'?value.remote_confirmed===true:null;
 if(!listing&&value.snapshot){adopt(value);}
 else if(listing){
  if(value.snapshot&&value.snapshot!==listing.snapshot)pending=value;
  else if(value.snapshot===listing.snapshot)pending=null;
 }
 $('load').hidden=!pending;
 $('sourceStatus').textContent=sourceStatus(value)+(pending?' · Neuer Stand noch nicht geladen':'');
 error(sourceErrors(value));
 updatePrompt();
}
function sourceRequestFailed(exc){
 $('refresh').disabled=false;
 const last=pending||listing;
 remoteFresh=false;
 $('sourceStatus').textContent=sourceStatus({...last,update:{state:'error'}})+(pending?' · Neuer Stand noch nicht geladen':'');
 error(exc.message);updatePrompt();
}
async function pollSources(){const epoch=++sourceRequest;try{const value=await(await request('/api/jobs')).json();if(epoch===sourceRequest)await checkSources(value);}catch(exc){if(epoch===sourceRequest)sourceRequestFailed(exc);}}
$('refresh').onclick=async()=>{const epoch=++sourceRequest,button=$('refresh');clearTimeout(pollTimer);button.disabled=true;try{const value=await(await request('/api/refresh',{method:'POST'})).json();if(epoch===sourceRequest)await checkSources(value);}catch(exc){if(epoch===sourceRequest)sourceRequestFailed(exc);}};
$('load').onclick=()=>{if(pending)return adopt(pending);};
function theme(value){document.documentElement.dataset.theme=value;try{localStorage.setItem('pw-theme',value);}catch{}}
$('theme').onchange=()=>theme($('theme').value);try{$('theme').value=localStorage.getItem('pw-theme')||'system';}catch{}theme($('theme').value);
$('view').oninput=$('view').onchange=()=>{viewEdited++;};

function currentOrder(){
 return orderById(selectedId());
}
function orderById(id){return inboxState?.orders?.find(order=>order.puzzle_id===id);}
function localImageOrder(){
 const route=PW.orderTarget(detail,intent);
 return route.four===true&&route.inbox&&personal.executors[route.step]==='Codex';
}
function usesInbox(){
 const route=PW.orderTarget(detail,intent);
 return !route.error&&route.inbox&&(personal.executors[route.step]==='ChatGPT'||localImageOrder());
}
function startBody(){
 if(!listing||pending)throw Error('Zuerst den aktuellen Quellenstand laden.');
 const route=PW.orderTarget(detail,intent);
 if(route.error)throw Error(route.error);
 if(!route.inbox)throw Error('Diese Handlung verwendet den regulären Folgeauftrag.');
 if(detail&&intent.action==='rework'&&!intent.feedback?.trim())throw Error('Bitte die gewünschte Korrektur beschreiben.');
 const projected=PW.orderIntent(detail,intent),action=projected.action||'continue',candidate=projected.selection||'';
 if(action==='continue'&&detail?.facts.blockers?.length)throw Error('Auftragsweite Voraussetzung offen: '+detail.facts.blockers[0]);
 if(!detail&&!intent.brief?.trim()&&!intent.reference)throw Error('Bitte zuerst dein Motiv beschreiben.');
 if(detail&&action==='continue'&&['reveal_review','raster_review','raster_ready'].includes(detail.facts.state)&&!candidate)
  throw Error('Bitte die gewünschte Variante wählen. Ein ausstehendes Angebot über „Arbeit wieder aufnehmen“ fortsetzen.');
 if(candidate&&!readyImages.has(candidate))throw Error('Die gewählte Variante zuerst vollständig laden.');
 if(detail&&action==='continue'&&candidate&&!PW.choiceReady(detail,candidate,intent))throw Error('Offene Voraussetzungen für '+candidate+'.');
 if(action!=='assessment'&&intent.inputImage&&!intent.reference)throw Error(intent.referenceError||'Die Referenzdatei für die Byteprüfung auswählen.');
 const job=active?.puzzle_id||inboxState?.drafts?.[draft?.id];
 const inputs=PW.inboxInputs(detail,intent,action==='rework'?'correction':action);

 const first=draft?{first:PW.firstOrder(draft,inboxState)}:{};
 return {...first,...(localImageOrder()?{transport:'local'}:{}),snapshot:listing.snapshot,jid:active?.id||'',draft_id:draft?.id||'',candidate,action,inputs,
  findings:JSON.stringify(PW.inboxFindings(detail,intent)),expected:currentOrder()?.request_id||inboxState?.generations?.[job]||''};
}
function orderTitle(order){
 return order?.inputs?.brief?.trim().split('\n')[0]||order?.brief?.trim().split('\n')[0]||order?.puzzle_id||'';
}
// The status endpoint returns the whole inbox. While a response is missing,
// accept only the original receipt or its confirmed cancellation generation.
const uncertain=new Map();
function readbackMatches(original,state,action){
 const rows=state.orders.filter(r=>r.puzzle_id===original.puzzle_id||r.request_id===original.request_id);
 const previous=inboxState.generations?.[original.puzzle_id],next=state.generations?.[original.puzzle_id];
 if(!rows.length){
  return action==='cancel'&&typeof next==='string'&&/^[a-f0-9]{8}-[a-f0-9]{4}-4[a-f0-9]{3}-[89ab][a-f0-9]{3}-[a-f0-9]{12}$/.test(next)&&
   next!==previous&&next!==original.request_id;
 }
 // The receiver rotates the generation only when removing the order.
 if(next!==previous)return false;
 const [row]=rows;
 if(rows.length!==1||!['request_id','puzzle_id','phase','intent','prompt','draft_id','work_head','inputs','edit']
   .every(key=>JSON.stringify(row[key])===JSON.stringify(original[key])))return false;
 if(!['edit','scan','stage','build','publish','cleanup','done','blocked','stale'].includes(row.step))return false;
 if(original.result&&row.result?.head!==original.result.head)return false;
 const stages=['scan','stage','build','publish','cleanup','done'];
 if(stages.includes(row.step)&&stages.indexOf(row.step)<stages.indexOf(original.step))return false;
 return ['cleanup','done'].includes(row.step)?/^[a-f0-9]{40}$/.test(row.result?.head):!row.result;
}
function orderStatus(order){
 if(startBlocked(order)||uncertain.has(order.request_id))return 'Ausgang unklar';
 if(order.step==='cleanup')return order.paused?'Veröffentlicht · Bereinigung offen':'Veröffentlicht · Eingang wird bereinigt';
 if(order.result)return 'Veröffentlichung bestätigt';
 if(order.step==='blocked')return 'Lieferung gesperrt';
 if(order.step==='stale')return 'Produktionsstand geändert';
 if(order.paused)return 'Übernahme unterbrochen';
 return ({edit:'Motivtext wird gespeichert',scan:'Wartet auf Bilder',stage:'Dateien werden geprüft',build:'Übernahme läuft',publish:'Veröffentlichung läuft'})[order.step]||'Empfang prüfen';
}
function showOrder(order){
 if(startBlocked(order)){blockInboxPrompt();return;}
 const unknown=uncertain.has(order.request_id);
 const phase={info:'Motivtext',reveal:'Abschlussbilder',motif:'Motivvorlage',background:'Kontextzeichnungen'}[order.phase]||'Bildauftrag';
 const action={offer:'Angebot',assessment:'Neubewertung',correction:'Korrektur'}[order.intent]||'Auftrag';
 setText($('receiptHeading'),phase+' · '+action);
 setText($('receiptState'),orderStatus(order));setText($('motifStatus'),orderStatus(order));
 $('receiptDetails').hidden=unknown||!order.status;setText($('receiptReason'),order.edit&&!order.result
  ?[order.status,'Gesicherte Eingabe · '+order.edit.kind,order.edit.text,...order.edit.sources.flatMap(s=>[s.title,s.locator,s.claim]),order.edit.exception].filter(Boolean).join('\n')
  :order.status||'');
 const check=$('receiptCheck');check.hidden=!unknown;
 if(unknown){
  $('receiptReason').textContent='';$('receiptSource').hidden=true;
  $('orderPreview').hidden=$('copyOrder').hidden=$('orderSecondary').hidden=true;
  $('orderStatus').textContent='';$('orderText').value='';
  $('executorHint').textContent='Antwort fehlt oder widerspricht dem Auftrag. Originalbeleg prüfen. Keinen neuen Auftrag starten.';
  return;
 }
 const cancel=['edit','scan','stage','stale','blocked'].includes(order.step);
 const retry=order.paused&&['edit','scan','stage','build','publish','cleanup'].includes(order.step);
 const source=pending||listing,match=order.result&&resultJob(source,order);
 const loaded=detail&&match&&active?.id===match.id;
 const review=$('receiptSource');
 review.hidden=!order.result||Boolean(match)||completedIn(source,order.puzzle_id);
 if(!review.hidden){
  const tip=source?.sources?.find(s=>s.source==='remote'&&s.ref==='content/pw/'+order.puzzle_id)?.commit;
  const compare=source?.remote_confirmed&&tip&&tip!==order.result.head;
  review.href='https://github.com/venomenon328/picross/'+(compare?'compare/'+order.result.head+'...'+tip:'commit/'+order.result.head);
  setText(review,compare?'Import und aktuellen Arbeitsstand auf GitHub vergleichen':'Bestätigten Import auf GitHub ansehen');
 }
 const copy=$('copyOrder');copy.hidden=Boolean(order.result&&loaded||order.phase==='info'&&!order.result);
 copy.disabled=starting||busyReceipt===order.request_id;
 setText(copy,order.result?'Veröffentlichten Arbeitsstand laden':'Auftrag kopieren');
 const preview=$('orderPreview');preview.hidden=Boolean(order.result||order.phase==='info');
 if($('orderText').value!==order.prompt)$('orderText').value=order.prompt||'';
 setText($('executorHint'),order.phase==='info'&&!order.result?'Die bisherige Fassung bleibt bis zur bestätigten Veröffentlichung gültig.':order.result?(loaded?'Der bestätigte Gitstand ist geöffnet.':'Quellen aktualisieren. Bleibt die Zuordnung offen, den bestätigten Import prüfen und den Produktionsbranch mit der zuständigen Person klären.'):
  order.paused?(['build','publish'].includes(order.step)?'Die Veröffentlichung ist bereits begonnen. Prüfe die Quelle und setze dieselbe Übernahme fort.':'Prüfe die Details zur Übernahme.'):order.local?'Privater lokaler Eingang · Codex':'Gespeichert für ChatGPT.');
 $('orderSecondary').hidden=!cancel&&!retry;
 const recovery=$('receiptRetry');recovery.hidden=!retry;recovery.disabled=copy.disabled;
 setText(recovery,order.result?'Bereinigung fortsetzen':'Übernahme fortsetzen');
 recovery.className=copy.hidden?'primary':'';
 const stop=$('receiptCancel');stop.hidden=!cancel;stop.disabled=copy.disabled;
 $('cancelHint').hidden=!cancel;
 setText($('cancelHint'),'Ein Abbruch beendet den Empfang in PW. Chat, Originale und Gitstand bleiben erhalten. Anschließend kannst du Vorgaben oder Ausführungsweg ändern.');
}
let busyReceipt=null;
function receiptBinding(order){return {request_id:order.request_id,puzzle_id:order.puzzle_id};}
async function changeReceipt(action){
 const order=currentOrder();if(startBlocked(order)||!order||busyReceipt||uncertain.has(order.request_id))return;
 const name=currentMotif()?.title||orderTitle(order);
 if(action==='cancel'&&!confirm('Automatische Übernahme für „'+name+'“ abbrechen? Der bisherige Auftrag wird nicht mehr angenommen. Ein laufender Chat läuft weiter. Originale und veröffentlichte Stände bleiben erhalten.'))return;
 if(action==='cancel'&&!order.work_head&&order.draft_id)saveReceiptDraft(order,order.draft_id);
 const epoch=generation;
 busyReceipt=order.request_id;showOrder(order);
 try{
  await inboxAction(action,receiptBinding(order));
  if(epoch===generation&&action==='retry')setText($('orderStatus'),'Fortsetzung angefordert.');
  if(epoch===generation&&action==='cancel'&&detail)$('executor').focus();
 }catch{
  uncertain.set(order.request_id,{order,action});renderNavigation();
  if(epoch===generation){showOrder(order);$('receiptCheck').focus();}
 }
 finally{busyReceipt=null;if(currentOrder()&&$('copyOrder'))showOrder(currentOrder());}
}
function saveReceiptDraft(order,id){
 if(drafts.some(d=>d.id===id))return;
 const input=order.inputs||{},grid={},notes=[input.notes];
 for(const line of input.grid||[]){
  const axis=line.match(/^(Breite|Höhe): (exakt|ungefähr) (\d+) Zellen\.$/);
  const colors=line.match(/^Farbzahl: (exakt|ungefähr) (eine|\d+) Vordergrundfarben?\.$/);
  if(axis){
   grid[axis[1]==='Breite'?'width':'height']=axis[3];grid.sizeAccuracy=axis[2]==='exakt'?'exact':'approx';
  }else if(colors){
   grid.colors=colors[2]==='eine'?'1':colors[2];grid.colorAccuracy=colors[1]==='exakt'?'exact':'approx';
  }else if(line==='Rastermodus: monochrom.'||line==='Rastermodus: farbig.')grid.mode=line.includes('monochrom')?'mono':'color';
  else notes.push(line);
 }
 drafts.push({id,brief:input.brief||order.brief||'',notes:notes.filter(Boolean).join('\n'),grid,inputImage:input.reference?.name||''});
 drafts=drafts.slice(-20);saveDrafts();
}
function recoverDraft(order){
 const id=order.draft_id||Object.keys(inboxState.drafts||{}).find(key=>inboxState.drafts[key]===order.puzzle_id);
 if(!id)return false;
 saveReceiptDraft(order,id);
 newDraft(id);$('motifBrief').focus();
 setText($('orderStatus'),'Übernahme beendet. Vor einem neuen Auftrag vorhandene Originale und verbrauchte Korrekturen prüfen.');
 return true;
}
async function inboxAction(action,body,navigate=true){
 if(startUnverified&&action!=='start')throw Error(inboxUnconfirmedMessage);
 if(inboxEpoch%2)throw Error('Die aktuelle Empfangsaktion wird noch abgeschlossen.');
 const id=action==='start'&&body.first?.draft_id;
 const stamp=id&&beginStart(id,body.expected);
 ++inboxEpoch;
 try{
  const response=await request('/api/inbox/'+action,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
  const value=await response.json();
  if(['cancel','retry'].includes(action)&&!readbackMatches(orderById(body.puzzle_id),value,action))
   throw Error('Empfangsbeleg nicht bestätigt.');
  if(id){
   const receipt=value.orders?.find(o=>o.draft_id===id&&o.puzzle_id===body.first.puzzle_id);
   if(!receipt?.request_id||!receipt.prompt||value.started!==receipt.puzzle_id||
      value.drafts?.[id]!==receipt.puzzle_id)throw Error(inboxUnconfirmedMessage);
   verifiedStarts.set(id,settleStart(id,stamp));
  }
  if(action==='start')setStartUnverified(false);
  showInbox(value,navigate);return value;
 }catch(exc){
  if(id&&exc.httpStatus&&exc.code!=='inbox_unconfirmed')settleStart(id,stamp);
  if(exc.code==='inbox_unconfirmed'){setStartUnverified(true);updatePrompt();}
  throw exc;
 }finally{++inboxEpoch;}
}
function showInbox(value,navigate=true,stamps=null){
 const previous=currentOrder(),previousInbox=inboxState;
 const unresolved=previous&&uncertain.has(previous.request_id);
 for(const {order,action} of uncertain.values()){
  if(!readbackMatches(order,value,action))return;
 }
 uncertain.clear();
 if(stamps)verifiedStarts=stamps;
 if(!folderDirty){
  $('inboxFolder').value=value.folder?.id||'';
  $('inboxDirectory').value=value.folder?.directory||'';
 }
 inboxState=value;
 const rows=renderNavigation(),order=currentOrder();
 if(!navigate){
  if(selectedId()&&sourceClosed(selectedId())&&!reconcileSelection(rows)&&previous&&!order&&localSelection){
   // Only the FINAL remainder remains: remove the acknowledged receipt controls.
   chooseMotif(localSelection);
  }
  return;
 }
 if(draft&&orderById(value.drafts?.[draft.id])&&!starting){
  delete draft.localStart;saveDrafts();
  chooseMotif(value.drafts[draft.id]);
 }
 else if(previous&&!order&&localSelection&&!sourceClosed(localSelection)){
  if(currentMotif())chooseMotif(localSelection);
  else if(previous.result||!recoverDraft(previous))selectAvailable(rows);
 }else if(reconcileSelection(rows)){
  // The last real remainder disappeared; keep the currently adopted Git snapshot.
 }else if(unresolved||draft&&previousInbox!==value||JSON.stringify(previous)!==JSON.stringify(order)){
  if(order&&localSelection&&!currentMotif()&&previous?.request_id!==order.request_id){
   chooseMotif(localSelection);return;
  }
  if($('copyOrder'))updatePrompt();
  if(!order&&currentMotif())setText($('motifStatus'),currentMotif().status);
 }
 reconcileResult();
}
let loadingResult=null;
function resultJob(source,order){
 if(!source?.remote_confirmed||source.update?.state==='error')return null;
 const motif=source.motifs.find(m=>m.puzzle_id===order.puzzle_id);
 return source.jobs.find(j=>j.id===motif?.current_job&&j.source==='remote'&&j.ref==='content/pw/'+order.puzzle_id&&j.puzzle_id===order.puzzle_id&&
  (j.commit===order.result.head||j.receipt_ancestor===order.result.head));
}
function reconcileResult(){
 if(startBlocked()||uncertain.size)return;
 const order=currentOrder();
 const background=inboxState?.orders.find(other=>other!==order&&other.step==='done'&&
  (completedIn(listing,other.puzzle_id)||resultJob(listing,other)));
 if(background&&!startBlocked(background)&&!(inboxEpoch%2)){
  inboxAction('acknowledge',receiptBinding(background)).catch(exc=>setText($('inboxMessage'),exc.message));
 }
 if(!order?.result||draft||busyReceipt)return;
 const loaded=detail&&active?.id===resultJob(pending||listing,order)?.id;
 if(loaded?order.step==='done':!viewEdited&&!remoteExplicit&&(!active||detail))loadResult(order,false);
}
async function loadResult(order,explicit){
 if(startBlocked(order)||loadingResult===order.request_id)return;
 const epoch=generation,edits=viewEdited,sourceEpoch=sourceRequest;
 const stillHere=()=>currentOrder()?.request_id===order.request_id&&currentOrder().result?.head===order.result.head&&
  !startBlocked(order)&&!uncertain.has(order.request_id)&&generation===epoch&&viewEdited===edits&&sourceRequest===sourceEpoch;
 loadingResult=order.request_id;
 try{
  if(explicit&&viewEdited&&!confirm('Veröffentlichten Stand laden? Vormerkungen bleiben am bisherigen Stand im Tab. '+losses().join(', ')))return;
  const source=await(await request('/api/jobs')).json();if(!stillHere())return;
  if(source.remote_confirmed&&source.update?.state!=='error'&&completedIn(source,order.puzzle_id)){
   // Main registration permits the existing acknowledgement, not adoption of
   // another Git snapshot. Retain FINAL/Inbox remainders independently.
   if(listing&&source.snapshot&&source.snapshot!==listing.snapshot)await checkSources(source);
   if(!stillHere())return;
   if(order.step==='done'){
    registeredReceipts.add(order.puzzle_id);
    await inboxAction('acknowledge',receiptBinding(order),false);
   }
   return;
  }
  const job=sourceClosed(order.puzzle_id)?null:resultJob(source,order);
  if(job){
   if(!detail||listing?.snapshot!==source.snapshot||active?.id!==job.id||active?.commit!==job.commit){
    const loaded=await(await request('/api/jobs/'+job.id)).json();
    if(!stillHere())return;
    if(loaded.puzzle_id!==order.puzzle_id||loaded.commit!==job.commit||loaded.revision!==job.revision)throw Error('Quellenstand inzwischen geändert. Arbeitsstand erneut laden.');
    const expectedGeneration=generation+1;
    await adopt(source,{id:job.id,detail:loaded},true);
    if(generation!==expectedGeneration||sourceRequest!==sourceEpoch||startBlocked(order)||uncertain.has(order.request_id))return;
   }
   if(!detail||currentOrder()?.request_id!==order.request_id||active?.id!==job.id||active.commit!==job.commit)return;
  }else{
   if(explicit)await $('refresh').onclick();
   if(stillHere())setText($('orderStatus'),'Der passende Remote-Stand ist noch nicht verfügbar. Arbeitsstand erneut laden.');
   return;
  }
  if(order.step==='done')await inboxAction('acknowledge',receiptBinding(order));
 }catch(exc){if(stillHere()&&$('orderStatus'))setText($('orderStatus'),exc.message);}
 finally{if(loadingResult===order.request_id)loadingResult=null;}
}
$('inboxFolder').oninput=$('inboxDirectory').oninput=()=>{folderDirty=true;};
$('inboxSetup').onclick=async()=>{
 try{
  await inboxAction('configure',{folder_id:$('inboxFolder').value.trim(),directory:$('inboxDirectory').value.trim()});
  folderDirty=false;showInbox(inboxState);$('inboxMessage').textContent='Drive-Stammordner gespeichert.';
 }catch(exc){$('inboxMessage').textContent=exc.message;}
};
let inboxRead=0;
async function readInbox(){
 const read=++inboxRead,epoch=inboxEpoch,stamps=startSnapshot();
 const current=()=>read===inboxRead&&epoch===inboxEpoch&&epoch%2===0;
 try{
  const value=await (await request('/api/inbox/status')).json();
  if(current()){
   if(!Array.isArray(value.orders))throw Error('Empfangsstatus unvollständig. Erneut prüfen.');
   // Polls begun before admission or while the predecessor is still
   // visible cannot confirm this attempt, even if they arrive after a 409.
   const verifying=startBlocked();
   const confirmed=new Map([...stamps].filter(([id,stamp])=>confirmsStart(value,id,stamp)));
   setStartUnverified(false);
   if(uncertain.size||JSON.stringify(value)!==JSON.stringify(inboxState))showInbox(value,true,confirmed);
   else{verifiedStarts=confirmed;reconcileResult();}
   if(verifying){$('inboxMessage').textContent='';renderNavigation();updatePrompt();}
  }
 }catch(exc){
  if(!current())return;
  if(exc.code==='inbox_unconfirmed')setStartUnverified(true);
  if(startUnverified){renderNavigation();updatePrompt();}
  $('inboxMessage').textContent=startUnverified?inboxUnconfirmedMessage:exc.message;
 }
}
async function pollInbox(){
 await readInbox();
 const timer=setTimeout(pollInbox,3000);
 timer.unref?.();
}
function renderFinal(){
 const row=finalRows.find(item=>item.job===selectedId());
 const panel=$('finalOperations'),source=$('finalSource');
 panel.hidden=!row;source.hidden=!row||!active;
 $('view').dataset.final=boundFinal(row)?'bound':'';
 const gallery=$('backgroundOptions')?.querySelector?.('summary');
 if(gallery)setText(gallery,boundFinal(row)?'Gebundene Kontextzeichnungen ansehen':'Kontextzeichnungen vergleichen & wählen');
 const details=$('finalDetails'),failure=$('finalFailure'),diagnosis=$('finalDiagnosis');
 const detail=row?.diagnosis;
 if(panel.dataset.job!==row?.job||!detail)details.open=false;
 details.hidden=!detail;
 setText(diagnosis,detail?JSON.stringify(detail,null,2):'');
 const explanation=detail?'Letzte Bestätigung: '+detail.confirmed+'. '+detail.next:
  row?.resume&&row.message?'Für diesen früheren Fehler wurden keine Details gespeichert.':'';
 failure.hidden=!explanation;setText(failure,explanation);
 if(!row){
  panel.open=false;panel.dataset.job='';$('resumeFinal').hidden=true;$('replaceFinal').hidden=true;$('finalPR').hidden=true;
  setText($('finalText'),'');setText($('finalSummary'),'');setText(source,'');
  return;
 }
 if(!active&&!currentMotif()&&!orderById(row.job))setText($('motifStatus'),row.label);
 if(panel.dataset.job!==row.job){panel.open=false;panel.dataset.job=row.job;$('finalText').scrollTop=0;}
 const scope=row.merge?'main bestätigt · nur Nachbereitung':row.scope==='draft'?'Bis Draft-PR':row.scope==='integrate'?'Integration nach Pflichtgates':'';
 setText(source,['Gebundene Quellenansicht',scope,row.label,'Siehe Integrationsprotokoll.'].filter(Boolean).join(' · '));
 setText($('finalSummary'),['Integrationsprotokoll',scope,row.message||row.label].filter(Boolean).join(' · '));
 if(detail&&panel.dataset.halt!==JSON.stringify(detail)){
  panel.open=true;
  if(document.activeElement===document.body)$('finalSummary').focus();
 }
 panel.dataset.halt=detail?JSON.stringify(detail):'';
 const lines=(row.events||[]).map(([time,message])=>time+'  '+message);
 if(!lines.length)lines.push(row.label);
 if(row.merge)lines.push('Bestätigter Maincommit '+row.merge);
 if(row.pr)lines.push('Produkt-PR #'+row.pr);
 const log=$('finalText'),position=log.scrollTop;
 setText(log,lines.join('\n'));log.scrollTop=position;
 const link=$('finalPR');link.hidden=!row.pr;
 if(row.pr){link.href='https://github.com/venomenon328/picross/pull/'+row.pr;setText(link,'Produkt-PR #'+row.pr);}
 $('resumeFinal').hidden=!row.resume;
 $('resumeFinal').textContent=row.resume_category==='mythen-fantasie'?'Fortsetzen · Mythen & Fantasie':'Fortsetzen';
 $('replaceFinal').hidden=!row.replaceable||!active||!detail||!listing?.remote_confirmed||
  active.commit!==row.replacement_selection?.work;
 $('replaceFinal').textContent=intent.replaceFinal===row.job?'Neue Endentscheidung abbrechen':'Schlussauftrag neu erteilen';
}
function showFinal(rows){
 // A late pre-completion FINAL response must not reintroduce a completed ID.
 for(const row of [...finalRows,...rows])if(row.step==='done')knownDone.add(row.job);
 finalRows=rows.filter(row=>row.step==='done'||!knownDone.has(row.job));
 if(listing&&reconcileSelection(renderNavigation()))return;
 renderFinal();
}
$('copyDiagnosis').onclick=async()=>{
 const detail=finalRows.find(row=>row.job===selectedId())?.diagnosis;
 if(!detail)return;
 try{await navigator.clipboard.writeText(JSON.stringify(detail,null,2));}
 catch{error('Kopieren fehlgeschlagen. Diagnosetext markieren und kopieren.');}
};
$('copyFinal').onclick=async()=>{
 try{await navigator.clipboard.writeText($('finalText').textContent);}
 catch{error('Kopieren fehlgeschlagen. Protokolltext markieren und kopieren.');}
};
$('replaceFinal').onclick=()=>{
 const row=finalRows.find(r=>r.job===selectedId());
 if(!row?.replaceable||active?.commit!==row.replacement_selection?.work)return;
 if(intent.replaceFinal===row.job){delete intent.replaceFinal;renderFinal();updatePrompt();return;}
 const previous=row.replacement_selection;
 viewEdited++;
 intent.replaceFinal=row.job;intent.action='continue';intent.selection=previous.background;intent.kind='background';
 intent.findings={...previous.findings};
 document.querySelectorAll('[data-final-finding]').forEach(group=>group.refreshFinding?.());
 document.querySelectorAll('[data-choice]').forEach(button=>button.setAttribute('aria-pressed',String(button.dataset.choice===intent.selection)));
 if(previous.category_id&&$('finalCategory'))$('finalCategory').value=previous.category_id;
 if($('approveGerman'))$('approveGerman').checked=false;
 renderFinal();refreshFinalPreview();updatePrompt();
};
$('resumeFinal').onclick=async()=>{
 const job=selectedId();
 try{await finalAction('resume',{job});}catch(exc){error(exc.message);}
};
async function finalAction(action,body){
 ++finalEpoch;
 const result=await request('/api/final/'+action,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
 const rows=await result.json();++finalEpoch;showFinal(rows);
}
async function pollFinal(){
 const epoch=finalEpoch;
 try{
  const rows=await (await request('/api/final/status')).json();
  if(epoch===finalEpoch)showFinal(rows);
 }catch(exc){error(exc.message);}
 const timer=setTimeout(pollFinal,3000);timer.unref?.();
}
// Private copy never enters intent, the production clipboard or the diagnostic log.
const textInputs = new Map(), textFocus = new Map();
function textCall(action,key=null,expected=null,view=null,data=null){
 return request('/api/private-texts',{method:'POST',headers:{'Content-Type':'application/json'},
  body:JSON.stringify({action,key,expected,view,data})}).then(r=>r.json());
}
function textAction(parent,label,fn,cls){
 const b=node('button',label,cls);
 b.type='button';
 b.onclick=async()=>{
  b.disabled=true;
  try{await fn();}
  catch(e){if(!b.inert&&b.isConnected){$('textFeedback').textContent=e.message;$('textFeedback').focus();}}
  finally{if(!b.inert)b.disabled=false;}
 };
 parent.append(b);
 return b;
}
function textTrigger(view,title){
 const header=node('div',undefined,'jobTitle');
 header.append(node('h2',title));
 textAction(header,'DE / EN · Texte',()=>openTexts()).id='texts';
 view.append(header);
}
function downloadText(packet){
 const a=node('a');
 a.href=URL.createObjectURL(new Blob([JSON.stringify(packet)],{type:'application/json'}));
 a.download=packet.id+'-'+packet.transfer+'.json';
 a.click();setTimeout(()=>URL.revokeObjectURL(a.href),30000);
}
function openReply(){
 const dialog=$('textDialog');
 return dialog?.open&&[...dialog.querySelectorAll('[data-reply]')].some(el=>el.value);
}
function leaveTextView(){
 const dialog=$('textDialog');
 if(!dialog?.open)return;
 if(!openReply()){dialog.close();return;}
 // Reconciliation may retire the source completely. Keep the original job
 // and its answers selectable, without exposing actions on a stale binding.
 const columns=dialog.querySelector('.textColumns');
 for(const field of columns.querySelectorAll('textarea'))field.readOnly=true;
 for(const control of columns.querySelectorAll('button,input,select'))control.inert=control.disabled=true;
 $('textFeedback').textContent='Arbeitsstand gewechselt. Offene KI-Eingaben hier kopieren oder mit „Zurück“ verwerfen.';
}
function openTextDialog(title){
 const dialog=$('textDialog');
 const heading=node('h2',title),bar=node('div',undefined,'dialogbar'),feedback=node('p','','hint');
 feedback.id='textFeedback';feedback.tabIndex=-1;feedback.setAttribute('role','status');
 function back(){
  if(!openReply()||confirm('Offene KI-Antwort und Korrektur verwerfen?'))dialog.close();
 }
 dialog.oncancel=e=>{e.preventDefault();back();};
 bar.append(heading);textAction(bar,'Zurück',back);
 dialog.replaceChildren(bar,feedback);
 if(!dialog.open)dialog.showModal();
 return dialog;
}
async function textLibrary(){
 const dialog=openTextDialog('Private Texte · nur in diesem Profil');
 const {rows}=await textCall('list');
 dialog.append(node('p','Exportkopien bleiben separat im Downloadordner. Dort nach bestätigtem Eingang selbst löschen.'));
 if(!rows.length)dialog.append(node('p','Noch keine gespeicherten Texte.'));
 for(const row of rows){
  const title=(row.id||'W7 · '+row.key.slice(0,8))+' · '+(row.name||'Ohne Namen');
  if(row.error)dialog.append(node('p',title+' · Defekt, Original gesperrt.','validation'));
  else textAction(dialog,title+(row.pending?' · Übergabe offen':''),()=>openTexts(row.key));
 }
}
async function openTexts(archive=null){
 const epoch=generation, value=archive?null:detail, local=archive?null:draft;
 const order=archive?null:currentOrder();
 const view=value?{jid:active.id,snapshot:listing.snapshot,commit:value.commit}:null;
 const key=archive||local?.id||order?.draft_id;
 const dialog=openTextDialog('DE / EN · Texte');
 const feedback=$('textFeedback');
 const columns=node('div',undefined,'textColumns'), de=node('div'), en=node('div');
 columns.append(de,en);dialog.append(columns);
 const record=value?.facts.originals?.record;
 const name=record?.title||value?.title;
 const note=value&&$('view').querySelector('.motifNote');
 if(value){
  de.append(node('h3','Deutsch · '+value.puzzle_id),node('h2',name),node('p','Kategorie · '+(record?.category_id||'noch offen')));
  const reveal=record?.selected?.reveal||intent.selection;
  const asset=value.assets.find(a=>a.id===reveal);
  if(asset){
   const image=node('img');image.alt='Abschlussbild · '+reveal;
   const picture=node('details'),caption=node('summary','Originalbild prüfen · '+reveal);
   picture.className='textPicture';picture.append(caption,image);picture.open=true;de.append(picture);
   assetURL(active.id,asset,controller.signal).then(({url})=>{
    if(epoch===generation&&image.isConnected)image.src=url;
   }).catch(()=>image.alt='Bild nicht verfügbar');
  }
  if(value.facts.state!=='registered'){
   textAction(de,'Gebundene Namenskorrektur vorbereiten',()=>{
    const title=prompt('Gewünschter deutscher Name für '+value.puzzle_id,name);
    if(!title?.trim()||title===name)return;
    const out=node('textarea');out.readOnly=true;out.rows=5;
    out.value='Namenskorrektur für '+value.puzzle_id+' auf '+value.commit+' · '+value.record.file+
     '\nDeutscher Name '+JSON.stringify(name)+' → '+JSON.stringify(title)+
     '. Aktuelle Bindung prüfen, nur über zulässige Korrektur ändern. Motivtext und Endabnahme danach neu prüfen.';
    de.append(out);out.focus();out.select();
   }).disabled=!!(order||pending||remoteFresh===false);
  }
  if(note){
   const slot=node('div');note.replaceWith(slot);de.append(note);
   const form=note.querySelector('details:has(textarea)');
   if(form)form.open=true;
   if(form&&(order||pending||remoteFresh===false||record.state==='registered'))form.inert=true;
   dialog.onclose=()=>{if(form)form.inert=false;slot.replaceWith(note);dialog.onclose=null;};
  }else de.append(node('p','Kein gebundener deutscher Redaktionstext.'));
 }
 if(!view&&!key){feedback.textContent='Quelle noch nicht bestätigt. Ursprünglichen Vorgang fortsetzen.';return;}
 let result;
 try{result=await textCall(view?'find':'open',key,null,view);}
 catch(error){
  feedback.textContent='Englisch nicht verfügbar · '+error.message+' Deutsch bleibt unabhängig.';
  return;
 }
 if(!feedback.isConnected||epoch!==generation||!dialog.open)return;
 const {saved,source,id,mapping}=result;
 const handle=result.key, expected=saved?.digest||null;
 const locked=result.locked||!!order||!!saved?.pending||!!(archive&&saved?.id)||!!(value&&(pending||remoteFresh===false));
 const identity=id||saved?.id||handle;
 const context=value?JSON.stringify([identity,sourceBinding(value)]):handle;
 const input=textInputs.get(context);
 const origin={identity,handle,label:boundView&&value?boundView.label:handle};
 if(locked)feedback.textContent=order?'Gesperrt · zurück zum ursprünglichen Empfang.':saved?.pending?'Übergabe offen · Original geschützt.':'Nur Lesen · zur Bearbeitung den aktuellen Bestand öffnen.';
 const call=(action,data)=>textCall(action,handle,expected,view,data);
 const state={texts:{},de:{},ai:{...input?.ai},confirm:null};
 const fields={},chosen={},dirty=new Set(input?.dirty);
 const identify=id||saved?.id||'W7 · '+handle.slice(0,8);
 if(value)de.append(node('p','Arbeitsstand · '+value.commit,'hint'));
 dialog.querySelector('h2').textContent='DE / EN · '+identify;
 if(!value)de.append(node('h3',saved?.id?'Deutsch · letzter Quellstand':'Deutsch · privater Entwurf'),node('p','Vom kreativen Briefing getrennt.'));
 en.append(node('h3','Englisch · optional'),node('p',locked?'Nur Lesen · Original erhalten':saved?'Privat gespeichert · ungeprüft':'Privater Vorschlag · noch nicht gespeichert'));
 const changed=kind=>{
  dirty.add(kind);textInputs.set(context,{...state,dirty,expected,origin});
  feedback.textContent='Ungespeichert · '+[...dirty].join(', ')+' · Nur gespeicherte Texte bleiben nach Neustart erhalten.';
 };
 let conflict=false;
 function box(parent,title,kind,text,disabled,edit){
  const wrap=node('label',title),el=node('textarea');
  el.rows=kind==='name'?1:8;el.value=text;el.readOnly=disabled;
  el.oninput=()=>{edit(el.value);changed(title);};
  wrap.append(el);parent.append(wrap);return el;
 }
 for(const [kind,label] of [['name','Name'],['info','Information']]){
  const old=saved?.fields[kind];
  const german=source?.[kind]??input?.de[kind]??old?.de??'';
  state.de[kind]=german;
  state.texts[kind]=input?.texts[kind]??old?.text??'';
  if(!value)box(de,label+' DE',kind,german,locked,t=>state.de[kind]=t);
  const missing=value&&!german, stale=old?.text&&old.de!==german;
  const status=missing?'Gesperrt · deutsche Quelle fehlt oder Vorschlag offen':stale?'Veraltet · vergleichen':
   !state.texts[kind]?'Fehlt · ergänzen':input?'Ungespeichert':(old?.origin==='ai'?'KI':'Handarbeit')+' · ungeprüft';
  const field=fields[kind]=box(en,label+' EN · '+status,kind,state.texts[kind],locked||missing,t=>{
   state.texts[kind]=t;delete state.ai[kind];
  });
  field.lang='en';
  if(old)en.append(node('p','Zielbasis · '+(old.base==='unknown'?'unbekannt':old.base?.text||'nachweislich leer'),'hint'));
  if(stale||mapping||input&&(input.expected!==expected||input.de[kind]!==german)){
   conflict=true;
   en.append(node('p','Bisher DE · '+(input?.de[kind]||old?.de||'—')+'\nGespeichert EN · '+(old?.text||'—'),'noteText'));
   if(input&&!locked&&!missing)textAction(en,'Gespeicherten Wert einsetzen',()=>{field.value=old?.text||'';field.oninput();});
  }
  if(locked||!id||missing)continue;
  if(saved?.id){
   const line=node('div',undefined,'actions'),wrap=node('label','Zur Übergabe');
   const pick=chosen[kind]=node('input');pick.type='checkbox';pick.disabled=!old?.text||stale;
   wrap.prepend(pick);line.append(wrap);en.append(line);
   textAction(line,'KI-Auftrag · '+label,async()=>{
    if(stale||dirty.size)throw Error('Zuerst vergleichen und privat speichern.');
    const job=await call('prompt',{kind});
    if(epoch!==generation||!feedback.isConnected||!dialog.open)return;
    const area=node('div');en.append(area);
    const out=box(area,'Nur diesen Auftrag kopieren',kind,job.prompt,true);out.rows=4;
    textAction(area,'Kopieren',()=>navigator.clipboard.writeText(job.prompt));
    const raw=box(area,'JSON-Antwort',kind,'',false,()=>{});
    raw.dataset.reply='true';raw.oninput=()=>feedback.textContent='Offene KI-Antwort · nur in diesem Fenster';
    textAction(area,'Antwort prüfen',async()=>{
     const {text}=await call('reply',{kind,job:job.job,raw:raw.value});
     if(epoch!==generation||!area.isConnected||!dialog.open)return;
     const corrected=box(area,'Vorschlag · ungeprüft',kind,text,false,()=>{});
     corrected.dataset.reply='true';corrected.oninput=()=>feedback.textContent='Korrektur offen';
     textAction(area,'Ins Formular übernehmen',()=>{
      field.value=corrected.value;field.oninput();
      if(text===field.value)state.ai[kind]=job.job;
      area.remove();field.focus();
     });
    });
    textAction(area,'Ablehnen',()=>area.remove());
   });
  }
 }
 for(const [other,old] of textInputs){
  if(other===context||old.origin.identity!==identity&&old.origin.handle!==handle)continue;
  const compare=node('details');
  compare.append(node('summary','Offene Texte vergleichen · '+old.origin.label),
   node('p',JSON.stringify({de:old.de,en:old.texts},null,2),'noteText'));
  if(!locked)textAction(compare,'Englische Texte übernehmen',()=>{
   if(!confirm('Geprüfte englische Texte in diese Fassung übernehmen?'))return;
   for(const [kind,field] of Object.entries(fields)){
    if(!field.readOnly){field.value=old.texts[kind];field.oninput();}
   }
  });
  textAction(compare,'Frühere Texte verwerfen',()=>{
   if(confirm('Frühere ungespeicherte Texte verwerfen?')){textInputs.delete(other);compare.remove();}
  });
  en.append(compare);
 }
 if(!locked){
  if(mapping)en.append(node('p','Zuordnung prüfen · '+handle+' → '+id+' · '+view.commit+' · '+(result.receipt?.request||'Auftragskennung im Briefing'),'noteText'));
  if(id&&!saved?.id)en.append(node('p','Für einen KI-Auftrag oder Export zuerst am bestätigten Motiv speichern.','hint'));
  textAction(en,mapping?'Zuordnung und Übertragung bestätigen':'Privat speichern',async()=>{
   if(en.querySelector('[data-reply]'))throw Error('KI-Antwort zuerst übernehmen oder ablehnen.');
   if(epoch!==generation||value&&(pending||remoteFresh===false||currentOrder()))throw Error('Stand neu prüfen.');
   if(conflict||Object.keys(state.de).some(k=>saved?.fields[k].text&&saved.fields[k].de!==state.de[k])){
    if(!confirm('Gezeigte Fassungen verglichen und Übertragung auf '+identify+' bestätigen?'))return;
    state.confirm=identity;
   }
   for(const [kind,field] of Object.entries(fields)){
    for(const input of [field,...(!value?[de.querySelectorAll('textarea')[kind==='name'?0:1]]:[])]){
     const text=input.value,limit=kind==='name'?128:16384;
     if(text&&(!text.trim()||[...text].length>limit||kind==='name'&&/[\t\n]/.test(text))){
      input.setAttribute('aria-invalid','true');input.focus();
      input.addEventListener('input',()=>input.removeAttribute('aria-invalid'),{once:true});
      feedback.textContent=(kind==='name'?'Einzeiliger Name':'Information')+' · höchstens '+limit+' Zeichen, nicht nur Leerraum.';
      return;
     }
    }
   }
   columns.inert=true;
   const submitted=textInputs.get(context);
   try{
    const reply=await call('save',state);
    if(textInputs.get(context)===submitted)textInputs.delete(context);
    if(epoch!==generation||!feedback.isConnected||!dialog.open)return;
    if(local){local.orderCode=reply.code;saveDrafts();updatePrompt();}
    dialog.onclose?.();await openTexts(archive);
   }catch(error){
    if(error.message.includes('Entwurf geändert')){
     if(epoch!==generation||!feedback.isConnected||!dialog.open)return;
     textInputs.set(context,{...state,dirty,expected,origin});
     dialog.onclose?.();await openTexts(archive);
     $('textFeedback').textContent='Parallel geändert. Eingabe und gespeicherten Stand vergleichen.';
    }else throw error;
   }finally{columns.inert=false;}
  },'primary');
  if(saved?.id)textAction(en,'Auswahl exportieren',async()=>{
   if(dirty.size||en.querySelector('[data-reply]'))throw Error('Zuerst privat speichern.');
   const result=await call('export',Object.keys(chosen).filter(k=>chosen[k].checked));
   downloadText(result.saved.pending);dialog.close();
  });
 }
 if(saved?.pending){
  const packet=saved.pending;
  en.append(node('p','Übergabe offen · '+packet.transfer+' · Exportkopien getrennt löschen.'));
  textAction(en,'Erneut herunterladen',()=>downloadText(packet));
  for(const [action,label] of [['received','Eingang bestätigen'],['abort','Übergabe abbrechen']]){
   textAction(en,label,async()=>{
    if(action==='received'&&prompt('Vollständige PE-Eingangsbestätigung einfügen')!==packet.digest)throw Error('Bestätigung stimmt nicht.');
    if(action==='abort'&&!confirm('Übergabe abbrechen? Exportkopien separat löschen.'))return;
    await call(action,packet.digest);dialog.close();
   });
  }
 }else if(archive&&saved){
  textAction(en,'Privates Original löschen',async()=>{
   if(input||dirty.size)throw Error('Offene Eingaben zuerst klären und gespeichertes Original neu öffnen.');
   if(!confirm(identify+' · Beide angezeigten Fassungen endgültig löschen? Exportkopien bleiben separat.'))return;
   await call('delete',handle);textInputs.delete(context);dialog.close();
  });
 }
 if(input)textAction(en,'Offene Eingabe verwerfen',()=>{
  if(confirm('Offene Eingabe für '+identify+' verwerfen?')){textInputs.delete(context);dialog.close();}
 });
 const inputs=[...columns.querySelectorAll('textarea,input,select')];
 inputs.forEach((element,i)=>element.addEventListener('focusout',()=>{
  textFocus.set(context,[i,element.selectionStart,element.selectionEnd,element.scrollTop]);
 }));
 const [index,start,end,scroll]=textFocus.get(context)||[inputs.indexOf(fields.name)];
 const target=inputs[index];
 target?.focus({preventScroll:true});
 if(target?.selectionStart!=null&&start!=null){target.setSelectionRange(start,end);target.scrollTop=scroll;}
}

function allowTextSwitch(){
 const items=[...(textInputs.get(draft?.id)?.dirty||[])];
 return !items.length||confirm('Ungespeichert · '+items.join(', ')+'. Im Tab behalten und Entwurf verwerfen?');
}
if($('privateLibrary'))$('privateLibrary').onclick=()=>textLibrary().catch(e=>error(e.message));
// Read both local status views before opening a saved selection from Git.
Promise.all([pollFinal(),pollInbox()]).finally(pollSources);
