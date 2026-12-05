/* The only persistence backend is Godot's IDBFS /userfs mount. */
class PicrossStorage {
  constructor(label, retry) {
    this.label = label;
    this.retry = retry;
    this.ready = false;
    this.accountJobs = new Map();
    this.pending = false;
    this.error = '';
    this.localErrors = {};
    this.syncError = '';
    this.generation = 0;
    this.saved = 0;
    this.running = false;
    this.viewPending = false;
    this.preferenceGeneration = 0;
    this.preferenceSaved = 0;
    this.preferenceRunning = false;
    this.preferenceError = '';
    this.clueFontGeneration = 0;
    this.clueFontSaved = 0;
    this.clueFontRunning = false;
    this.clueFontWriteError = '';
    this.clueFontFlushError = '';
    this.recentGeneration = 0;
    this.recentSaved = 0;
    this.recentRunning = false;
    this.recentError = '';
    retry.onclick = () => { if (window.picrossLifecycle) window.picrossLifecycle(); this.recentRetry(); this.clueFontRetry(); this.changed(); };
  }
  attach(fs, godotFS, idbfs) {
    if (!godotFS.is_persistent()) return false;
    this.fs = fs;
    // The pinned IDBFS glue does not catch transaction-construction errors in
    // reconcile's asynchronous caller. Return them through the same callback.
    const reconcile = idbfs.reconcile.bind(idbfs);
    idbfs.reconcile = (source, destination, callback) => {
      try { reconcile(source, destination, callback); }
      catch (error) { callback(error); }
    };
    // Serialize explicit and engine-triggered syncs, retaining their real callbacks.
    const original = fs.syncfs.bind(fs);
    let tail = Promise.resolve();
    fs.syncfs = (populate, callback) => {
      tail = tail.then(() => new Promise(resolve => {
        try { original(populate, error => { try { callback(error); } finally { resolve(); } }); }
        catch (error) { try { callback(error); } finally { resolve(); } }
      }));
    };
    this.ready = true;
    this.changed(); // A real transaction, not merely the capability check.
    return true;
  }
  // The Godot client polls a single-use ticket. An engine-initiated sync or
  // another profile's callback cannot complete this operation.
  accountSync(ticket) {
    if (!this.ready || this.accountJobs.has(ticket)) return false;
    this.accountJobs.set(ticket, 'pending');
    this.fs.syncfs(false, error => {
      if (this.accountJobs.get(ticket) === 'pending')
        this.accountJobs.set(ticket, error ? 'failed' : 'saved');
    });
    return true;
  }
  get accountPending() {
    return Array.from(this.accountJobs.values()).some(state => state !== 'saved');
  }
  accountResult(ticket) {
    const result = this.accountJobs.get(ticket) || 'missing';
    if (result !== 'pending') this.accountJobs.delete(ticket);
    return result;
  }
  viewChanged() { this.viewPending = true; this.pending = true; this.render(); }
  get preferencePending() { return this.preferenceSaved !== this.preferenceGeneration; }
  get recentPending() { return this.recentSaved !== this.recentGeneration; }
  recentChanged() {
    this.recentGeneration++;
    this.render();
    queueMicrotask(() => this.recentSync());
  }
  recentRetry() { if (this.recentPending) this.recentSync(); }
  recentSync() {
    if (!this.ready || this.recentRunning || !this.recentPending) return;
    this.recentRunning = true;
    const generation = this.recentGeneration;
    this.fs.syncfs(false, error => {
      this.recentRunning = false;
      this.recentError = error ? 'Fortsetzen-Merker nicht im Browser gespeichert. Erneut versuchen.' : '';
      if (!error) this.recentSaved = generation;
      this.render();
      if (!error && this.recentPending) this.recentSync();
    });
  }
  preferenceChanged() {
    this.preferenceGeneration++;
    queueMicrotask(() => this.preferenceSync());
  }
  preferenceRetry() { if (this.preferencePending || this.preferenceError) this.preferenceSync(); }
  preferenceSync() {
    if (!this.ready || this.preferenceRunning || !this.preferencePending) return;
    this.preferenceRunning = true;
    const generation = this.preferenceGeneration;
    this.fs.syncfs(false, error => {
      this.preferenceRunning = false;
      this.preferenceError = error ? 'Sortierung konnte nicht im Browser gespeichert werden. Erneut versuchen.' : '';
      if (!error) {
        this.preferenceSaved = generation;
        if (this.preferencePending) this.preferenceSync();
      }
    });
  }
  get clueFontPending() { return this.clueFontSaved !== this.clueFontGeneration; }
  get clueFontError() { return this.clueFontWriteError || this.clueFontFlushError; }
  clueFontWriteFailed() {
    this.clueFontWriteError = 'Hinweiseinstellungen konnten nicht gespeichert werden.';
    this.render();
  }
  clueFontChanged() {
    this.clueFontGeneration++;
    this.clueFontWriteError = '';
    this.clueFontFlushError = '';
    this.render();
    queueMicrotask(() => this.clueFontSync());
  }
  clueFontRetry() { if (this.clueFontPending) this.clueFontSync(); }
  clueFontSync() {
    if (!this.ready || this.clueFontRunning || !this.clueFontPending) return;
    this.clueFontRunning = true;
    const generation = this.clueFontGeneration;
    this.fs.syncfs(false, error => {
      this.clueFontRunning = false;
      if (!error) this.clueFontSaved = generation;
      if (generation === this.clueFontGeneration)
        this.clueFontFlushError = error ? 'Hinweiseinstellungen konnten nicht im Browser gespeichert werden.' : '';
      this.render();
      if (generation !== this.clueFontGeneration) this.clueFontSync();
    });
  }
  finished(slot, error) {
    if (error) this.localErrors[slot] = error;
    else delete this.localErrors[slot];
    this.changed();
  }
  changed() {
    this.generation++;
    this.viewPending = false;
    this.pending = true;
    this.render();
    // Run after the synchronous Godot file transaction has finished.
    queueMicrotask(() => this.sync());
  }
  sync() {
    if (!this.ready || this.running) return;
    this.running = true;
    const generation = this.generation;
    this.fs.syncfs(false, error => {
      this.running = false;
      if (error) {
        this.syncError = 'Browserspeicher fehlgeschlagen. Nicht schließen; Speichern erneut versuchen.';
        this.pending = true;
      } else {
        this.saved = generation;
        this.syncError = '';
        this.pending = this.saved !== this.generation || this.viewPending;
      }
      this.render();
      if (!error && this.saved !== this.generation) this.sync();
    });
  }
  render() {
    this.error = this.syncError || Object.values(this.localErrors)[0] || '';
    this.label.textContent = this.error || this.recentError || this.clueFontError || (this.pending || this.recentPending || this.clueFontPending ? 'Speichern läuft …' : 'Im Browser gespeichert');
    this.retry.hidden = !(this.error || this.recentError || this.clueFontError);
  }
}
