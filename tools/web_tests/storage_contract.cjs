// Cheap tests of the actual bridge. Synthetic FS callbacks are deliberately not
// presented as IndexedDB/browser evidence; C06-C08 provide those real transitions.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const source = fs.readFileSync(process.argv[2], 'utf8');
const sandbox = {window: new EventTarget(), queueMicrotask};
vm.runInNewContext(source + '\nthis.Storage = PicrossStorage;', sandbox);
const tick = () => new Promise(resolve => setImmediate(resolve));

function setup(persistent = true, language) {
  const label = {}, retry = {}, calls = [];
  const store = new sandbox.Storage(label, retry, language);
  const bridge = {syncfs: (populate, callback) => calls.push({populate, callback})};
  const idb = {reconcile: () => { throw new Error('transaction construction'); }};
  const attached = store.attach(bridge, {is_persistent: () => persistent}, idb);
  return {store, label, retry, calls, bridge, idb, attached};
}
async function confirm(t, error = null) {
  await tick();
  assert.equal(t.calls.length, 1, 'exactly one serial sync is in flight');
  t.calls.shift().callback(error);
  await tick();
}

// Exercise the real shell and button handler, including promises settled after startup.
async function fullscreenContract() {
  const html = fs.readFileSync(require('node:path').join(process.argv[2], '..', 'shell.html'), 'utf8');
  const script = html.split('<script>')[1].split('</script>')[0];
  const handler = html.match(/document\.getElementById\('fullscreen'\)\.onclick = [\s\S]*?\n};/)[0];
  const keys = ['title', 'build', 'guide', 'fullscreen', 'canvas', 'checking', 'loading',
    'progress', 'unavailable', 'failed', 'tab', 'denied', 'ended', 'crash'];
  const words = locale => Object.fromEntries(keys.map(key => [key, locale + ':' + key]));
  const messages = JSON.stringify({de: words('de'), en: words('en')});
  function page() {
    const nodes = {};
    let reject;
    const document = {
      documentElement: {lang: 'de'},
      getElementById: id => nodes[id] ??= {hidden: id === 'fullscreenNotice'},
      body: {requestFullscreen: () => new Promise((_, fail) => { reject = fail; })}
    };
    const shell = vm.runInNewContext(script.replace('@@MESSAGES@@', messages) + '\n' + handler + '\nshell', {document});
    return {shell, nodes, deny: () => reject(Error('private'))};
  }
  const {shell, nodes, deny} = page();
  shell.progress(1, 2);
  const early = nodes.fullscreen.onclick();
  deny();
  await early;
  assert.equal(nodes.message.textContent, 'de:progress');
  shell.language('en');
  assert.equal(nodes.fullscreenNotice.textContent, 'en:unavailable');
  shell.progress(2, 2);
  const late = nodes.fullscreen.onclick();
  shell.ready();
  assert.equal(nodes.message.hidden, true);
  assert.equal(nodes.fullscreenNotice.hidden, true);
  deny();
  await late;
  shell.language('de');
  shell.progress(1, 2);
  assert.equal(nodes.message.hidden, true);
  assert.equal(nodes.fullscreenNotice.textContent, 'de:unavailable');
  shell.error('ended');
  assert.equal(nodes.fullscreenNotice.hidden, true);

  for (const key of ['failed', 'tab', 'denied', 'ended', 'crash']) {
    const p = page();
    const pending = p.nodes.fullscreen.onclick();
    p.shell.error(key);
    p.deny();
    await pending;
    p.shell.progress(2, 2);
    p.shell.ready();
    p.shell.language('en');
    assert.equal(p.nodes.message.hidden, false);
    assert.equal(p.nodes.message.textContent, 'en:' + key);
    assert.equal(p.nodes.fullscreenNotice.hidden, true);
  }
}

(async () => {
  await fullscreenContract();
  let t = setup(false);
  assert.equal(t.attached, false);
  assert.equal(t.store.ready, false);
  assert.equal(t.calls.length, 0);
  console.log('PASS unavailable persistent backend');

  t = setup(); await tick();
  assert.equal(t.store.pending, true);
  assert.equal(t.store.saved, 0);
  t.store.changed(); t.store.changed();
  await confirm(t);
  assert.equal(t.store.pending, true, 'old callback cannot confirm newer changes');
  await confirm(t);
  assert.equal(t.store.pending, false);
  assert.equal(t.store.saved, t.store.generation);
  t.store.viewChanged(); t.store.sync();
  await confirm(t);
  assert.equal(t.store.pending, true, 'view still awaits the real lifecycle flush');
  t.store.changed(); await confirm(t);
  assert.equal(t.store.pending, false);
  console.log('PASS generations and unacknowledged view');

  t = setup();
  t.store.setLabels('Saving', 'Saved', 'Retry', '', '', '', 'Local failure', 'Browser failure', 'Marker failure', 'Exit pending');
  await confirm(t, new Error('quota'));
  assert.equal(t.label.textContent, 'Browser failure');
  assert.equal(t.store.pending, true);
  assert.ok(t.store.error); assert.equal(t.retry.hidden, false);
  assert.equal(t.store.saved, 0, 'failed write cannot advance durable generation');
  t.retry.onclick(); await confirm(t);
  assert.equal(t.store.error, ''); assert.equal(t.store.pending, false);
  console.log('PASS failed transaction and explicit retry');

  t = setup(); await confirm(t);
  t.store.finished('foreign', 'invalid revision'); await confirm(t);
  t.store.finished('own', ''); await confirm(t);
  assert.ok(!t.label.textContent.includes('invalid revision'));
  t.store.setLabels('Saving', 'Saved', 'Retry', '', '', '', 'Local failure', 'Browser failure', 'Marker failure', 'Exit pending');
  assert.equal(t.label.textContent, 'Local failure');
  assert.equal(t.store.error, 'invalid revision', 'unrelated success cannot clear another slot error');
  assert.equal(t.retry.hidden, false);
  let thrown;
  t.idb.reconcile({}, {}, error => { thrown = error.message; });
  assert.equal(thrown, 'transaction construction');
  console.log('PASS slot-error isolation and thrown IDB construction');

  t = setup(); await confirm(t);
  t.store.changed(); await tick();
  t.store.preferenceChanged(); t.store.preferenceChanged(); await tick();
  assert.equal(t.calls.length, 1, 'preference shares the serialized engine queue');
  await confirm(t, new Error('save quota'));
  await confirm(t, new Error('preference quota'));
  assert.ok(t.store.error); assert.ok(t.store.preferenceError);
  t.store.preferenceRetry(); await tick();
  t.store.preferenceChanged();
  await confirm(t);
  assert.equal(t.store.preferencePending, true, 'newest preference still needs its callback');
  await confirm(t);
  assert.equal(t.store.preferencePending, false);
  assert.equal(t.store.preferenceError, '');
  assert.ok(t.store.error, 'preference success cannot acknowledge failed puzzle saves');
  assert.equal(t.store.pending, true);
  t.retry.onclick(); await confirm(t);
  assert.equal(t.store.pending, false);
  console.log('PASS isolated preference error, latest change and retry');

  t = setup(); await confirm(t);
  t.store.clueFontChanged(); await tick();
  t.store.setLabels('Saving', 'Saved', 'Retry', 'Write failed', 'Flush failed', 'Language failed');
  assert.equal(t.label.textContent, 'Saving');
  assert.equal(t.retry.textContent, 'Retry');
  t.store.clueFontChanged(); t.store.clueFontChanged();
  await confirm(t, Error('superseded write'));
  assert.equal(t.store.clueFontError, '');
  assert.equal(t.store.clueFontPending, true, 'the latest pair is still pending');
  assert.notEqual(t.label.textContent, 'Im Browser gespeichert');
  await confirm(t, Error('current write'));
  assert.ok(t.store.clueFontError);
  assert.equal(t.store.clueFontSaved, 0);
  assert.equal(t.label.textContent, 'Flush failed');
  t.store.setLabels('Saving', 'Saved', 'Retry', 'Write failed', 'New error', 'Language failed');
  assert.equal(t.label.textContent, 'New error');
  t.store.clueFontRetry(); await tick();
  t.store.clueFontChanged();
  await confirm(t);
  assert.equal(t.store.clueFontPending, true, 'stale success cannot confirm the current pair');
  await confirm(t);
  assert.equal(t.store.clueFontSaved, 4);
  assert.equal(t.label.textContent, 'Saved');
  assert.equal(t.store.clueFontPending, false);
  assert.equal(t.store.clueFontError, '');
  t.store.clueFontChanged(); await tick();
  t.store.clueFontWriteFailed();
  await confirm(t);
  assert.ok(t.store.clueFontError, 'an earlier flush cannot hide a local write failure');
  t.store.clueFontChanged(); await tick();
  await confirm(t);
  assert.equal(t.store.clueFontError, '');
  assert.equal(t.store.clueFontPending, false);
  assert.equal(t.store.preferenceSaved, 0, 'font acknowledgement is independent of sorting');
  console.log('PASS latest clue font, stale callbacks and retry');

  t = setup(); await confirm(t);
  const s = t.store;
  const changes = [];
  const live = setup(true, locale => changes.push(locale));
  const labels = locale => live.store.setLabels(locale + ' pending', locale + ' saved', locale + ' retry',
    '', '', locale + ' failed', '', locale + ' browser', '', '', locale);
  labels('de');
  live.store.languageChanged();
  await tick();
  labels('en');
  assert.equal(live.label.textContent, 'en pending');
  await confirm(live);
  await confirm(live, Error('private'));
  assert.equal(live.label.textContent, 'en failed');
  labels('de');
  assert.equal(live.label.textContent, 'de failed');
  assert.equal(live.retry.textContent, 'de retry');
  assert.equal(live.calls.length, 0);
  live.retry.onclick();
  labels('en');
  await confirm(live);
  await confirm(live);
  assert.equal(live.label.textContent, 'en saved');
  assert.deepEqual(changes, ['de','en','de','en']);
  assert.equal(s.languageChanged(), 1);
  await tick();
  s.clueFontChanged(); s.changed(); s.languageChanged();
  assert.equal(s.exitStatus(false), 'waiting');
  await confirm(t, Error('superseded'));
  assert.equal(s.languageError, '');
  assert.equal(s.languageSaved, 0);
  await confirm(t, Error('font'));
  await confirm(t, Error('slot'));
  await confirm(t);
  assert.equal(s.languageSaved, 2);
  assert.ok(s.clueFontError && s.error, 'language success preserves other failures');
  assert.equal(s.exitStatus(false), 'failed');
  t.retry.onclick(); await confirm(t); await confirm(t);
  assert.equal(s.exitStatus(false), 'ready');

  s.languageChanged(); await tick();
  s.languageWriteFailed('local failure');
  await confirm(t);
  assert.equal(s.languageSaved, 2, 'old flush cannot acknowledge a failed write');
  assert.equal(s.languageError, 'local failure');
  assert.equal(t.label.textContent, s.languageError);
  s.languageRetry(); await tick();
  assert.equal(t.calls.length, 0, 'local failure needs a new file first');
  s.languageChanged(); await tick();
  const latest = s.languageChanged();
  await confirm(t);
  assert.equal(s.languagePending, true, 'old success cannot confirm a newer choice');
  assert.notEqual(t.label.textContent, 'Im Browser gespeichert');
  await confirm(t, Error('quota'));
  assert.ok(s.languageError && !t.retry.hidden);
  assert.equal(s.exitStatus(false), 'failed');
  assert.equal(s.error, '');
  t.retry.onclick();
  assert.equal(s.exitStatus(false), 'waiting');
  await confirm(t);
  assert.equal(s.languageSaved, latest);
  assert.equal(s.exitStatus(false), 'waiting', 'slot callback still required');
  await confirm(t);
  assert.equal(s.exitStatus(false), 'ready');
  s.languageChanged();
  assert.equal(s.exitStatus(true), 'failed');
  assert.ok(s.languageError && !s.error, 'timeout is separate from slot errors');
  await confirm(t);
  assert.equal(s.exitStatus(false), 'ready');
  console.log('PASS language generations, isolated errors, retry and exit');

  t = setup(); await confirm(t);
  t.store.finished('foreign', 'broken slot'); await confirm(t);
  t.store.recentChanged(); await tick();
  t.store.recentChanged(); t.store.changed();
  await confirm(t, new Error('marker quota'));
  assert.equal(t.store.recentSaved, 0);
  assert.equal(t.store.recentPending, true);
  await confirm(t);
  assert.ok(t.store.recentError, 'slot callback cannot acknowledge the marker');
  assert.equal(t.store.error, 'broken slot');
  t.store.preferenceChanged(); await confirm(t);
  assert.ok(t.store.recentError, 'preference callback cannot clear marker failure');
  t.store.recentRetry(); await tick();
  t.store.recentChanged();
  await confirm(t);
  assert.equal(t.store.recentSaved, 2);
  assert.equal(t.store.recentPending, true, 'old callback cannot confirm newer marker');
  assert.notEqual(t.label.textContent, 'Im Browser gespeichert');
  await confirm(t);
  assert.equal(t.store.recentSaved, 3);
  assert.equal(t.store.recentPending, false);
  assert.equal(t.store.recentError, '');
  assert.equal(t.store.error, 'broken slot', 'marker success cannot mask a save error');
  // Exercise the real serialized wrapper's synchronous-start exception path.
  const broken = new sandbox.Storage({}, {});
  let throws = false, callback;
  broken.attach({syncfs: (_, done) => { if (throws) throw Error('start'); callback = done; }},
                {is_persistent: () => true}, {reconcile() {}});
  await tick(); callback(null); await tick(); throws = true;
  broken.recentChanged(); await tick(); await tick();
  assert.ok(broken.recentError); assert.equal(broken.recentSaved, 0);
  assert.equal(broken.error, '');
  throws = false; broken.recentRetry(); await tick();
  assert.equal(broken.recentPending, true);
  callback(null); await tick();
  assert.equal(broken.recentPending, false);
  console.log('PASS recent callback ownership, isolation and retry');
  t = setup(); await confirm(t);
  for (const ticket of ['A/save/1','B/request/1','A/receipt/2']) assert.ok(t.store.accountSync(ticket));
  assert.equal(t.store.accountSync('A/save/1'), false);
  assert.match(t.label.textContent, /läuft/);
  await confirm(t);
  assert.equal(t.store.accountResult('A/save/1'), 'saved');
  assert.equal(t.store.accountResult('B/request/1'), 'pending');
  await confirm(t, Error('quota'));
  assert.equal(t.store.accountResult('B/request/1'), 'failed');
  assert.equal(t.store.accountResult('A/receipt/2'), 'pending');
  assert.ok(t.store.accountSync('B/request/retry-2'));
  await confirm(t); await confirm(t);
  assert.equal(t.store.accountResult('A/save/1'), 'missing');
  assert.equal(t.store.accountResult('A/receipt/2'), 'saved');
  assert.equal(t.store.accountResult('B/request/retry-2'), 'saved');
  assert.match(t.label.textContent, /gespeichert/);
  t.store.guestStatus('guest failure', true);
  assert.equal(t.label.textContent, 'guest failure');
  assert.ok(t.store.accountPending && !t.retry.hidden);
  let reason;
  sandbox.window.picrossLifecycle = action => { reason = action; };
  t.retry.onclick();
  assert.equal(reason, 'retry');
  await confirm(t);
  assert.equal(t.label.textContent, 'guest failure', 'engine flush cannot clear guest failure');
  t.store.guestStatus('blocked inventory', false);
  assert.ok(t.retry.hidden && !t.store.accountPending);
  assert.equal(t.label.textContent, 'blocked inventory');
  console.log('PASS account persistence ticket ownership and retry');

  t = setup(); await confirm(t);
  assert.equal(t.store.exitStatus(false, 'pending'), 'waiting', 'guest still owns the exit gate');
  assert.equal(t.store.exitStatus(false, 'failed'), 'failed');
  assert.equal(t.store.exitStatus(false, 'confirmed'), 'ready');
  assert.equal(t.store.exitStatus(true, 'pending'), 'failed');
  assert.ok(!t.retry.hidden && t.label.textContent.includes('Beenden'));
  t.retry.onclick(); await confirm(t);
  assert.equal(t.store.exitStatus(false, 'pending'), 'waiting', 'ordinary sync cannot release a guest');
  assert.equal(t.store.exitStatus(false, 'confirmed'), 'ready');
  t.store.watchGuestExit(true);
  sandbox.window.dispatchEvent(Object.assign(new Event('keydown'), {key: 'Escape'}));
  assert.equal(t.store.exitStatus(false, 'confirmed'), 'failed', 'late reply cannot undo cancellation');
  t.store.watchGuestExit(false);
  assert.equal(t.store.exitStatus(false, 'confirmed'), 'ready');
  assert.equal(t.store.exitStatus(true, 'confirmed'), 'failed', 'no late exit after deadline');
  console.log('PASS guest exit waits for profile confirmation, cancellation and timeout');
})().catch(error => { console.error(error); process.exitCode = 1; });
