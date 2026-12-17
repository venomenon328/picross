/* The only persistence backend is Godot's IDBFS /userfs mount. */
class PicrossStorage {
  static EXIT_TIMEOUT = 'Beenden nicht möglich. Sicherung ausstehend. Erneut versuchen.';
  constructor(label, retry, language) {
    this.language = language;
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
    this.languageGeneration = 0;
    this.languageSaved = 0;
    this.languageRunning = false;
    this.languageWriteError = '';
    this.languageFlushError = '';
    this.motionGeneration = 0;
    this.motionSaved = 0;
    this.motionRunning = false;
    this.motionWriteError = false;
    this.motionFlushError = false;
    this.recentGeneration = 0;
    this.recentSaved = 0;
    this.recentRunning = false;
    this.recentError = '';
    this.cancelGuestExit = event => {
      if (event.key === 'Escape') this.guestExitCancelled = true;
    };
    retry.onclick = () => {
      if (window.picrossLifecycle) window.picrossLifecycle('retry');
      this.recentRetry();
      this.clueFontRetry();
      this.languageRetry();
      this.motionRetry();
      this.changed();
    };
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
    this.render();
    this.fs.syncfs(false, error => {
      if (this.accountJobs.get(ticket) === 'pending')
        this.accountJobs.set(ticket, error ? 'failed' : 'saved');
    });
    return true;
  }
  guestStatus(message, failed) {
    this.guestMessage = message;
    this.guestFailed = failed;
    this.render();
  }
  get accountPending() {
    return this.guestFailed || Array.from(this.accountJobs.values()).some(state => state !== 'saved');
  }
  accountResult(ticket) {
    const result = this.accountJobs.get(ticket) || 'missing';
    if (result !== 'pending' && this.accountJobs.delete(ticket)) this.render();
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
  get languagePending() { return this.languageSaved !== this.languageGeneration; }
  get languageError() { return this.languageWriteError || this.languageFlushError; }
  languageWriteFailed(message) {
    // Invalidate any earlier callback even though no new file can be flushed.
    this.languageGeneration++;
    this.languageWriteError = message;
    this.languageFlushError = '';
    this.render();
  }
  languageChanged() {
    this.languageGeneration++;
    this.languageWriteError = '';
    this.languageFlushError = '';
    this.render();
    queueMicrotask(() => this.languageRetry());
    return this.languageGeneration;
  }
  languageRetry() {
    if (!this.ready || this.languageRunning || this.languageWriteError || !this.languagePending) return;
    this.languageRunning = true;
    const generation = this.languageGeneration;
    this.languageFlushError = '';
    this.render();
    this.fs.syncfs(false, error => {
      this.languageRunning = false;
      if (generation !== this.languageGeneration) {
        this.languageRetry();
        return;
      }
      if (!error) this.languageSaved = generation;
      this.languageFlushError = error ? 'Sprache konnte nicht im Browser gespeichert werden.' : '';
      this.render();
    });
  }
  get motionPending() { return this.motionSaved !== this.motionGeneration; }
  motionChanged(written) {
    // Even a failed replacement supersedes the previous callback.
    this.motionGeneration++;
    this.motionWriteError = !written;
    this.motionFlushError = false;
    this.render();
    if (written) queueMicrotask(() => this.motionRetry());
  }
  motionRetry() {
    if (!this.ready || this.motionRunning || this.motionWriteError || !this.motionPending) return;
    this.motionRunning = true;
    const generation = this.motionGeneration;
    this.motionFlushError = false;
    this.render();
    this.fs.syncfs(false, error => {
      this.motionRunning = false;
      if (generation !== this.motionGeneration) {
        this.motionRetry();
        return;
      }
      this.motionFlushError = Boolean(error);
      if (!error) this.motionSaved = generation;
      this.render();
    });
  }
  get exitPending() {
    return this.pending || this.preferencePending || this.clueFontPending || this.languagePending || this.motionPending;
  }
  get exitError() {
    return this.error || this.preferenceError || this.clueFontError || this.languageError ||
      (this.motionWriteError || this.motionFlushError ? 'motion' : '');
  }
  watchGuestExit(active) {
    this.guestExitCancelled = false;
    if (active) window.addEventListener('keydown', this.cancelGuestExit, true);
    else window.removeEventListener('keydown', this.cancelGuestExit, true);
  }
  exitStatus(timedOut, guest = '') {
    if (this.guestExitCancelled || this.exitError || (guest && !['pending', 'confirmed'].includes(guest))) return 'failed';
    // The guest may have completed while a background tab's timer was suspended.
    if (this.exitPending || guest === 'pending' || (guest && timedOut)) {
      if (!timedOut) return 'waiting';
      const message = PicrossStorage.EXIT_TIMEOUT;
      if (this.languagePending) this.languageFlushError = message;
      else this.syncError = message;
      this.render();
      return 'failed';
    }
    if (guest === 'confirmed' && this.guestMessage) this.guestStatus('', false);
    // A marker alone is best effort. Recheck all mandatory writes while waiting.
    return this.recentPending && !this.recentError && !timedOut ? 'waiting' : 'ready';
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
  setLabels(pending, saved, retry, clueWrite, clueFlush, language, failed, browser, recent, exit, locale, motionWrite, motionFlush) {
    if (this.ready && this.language) this.language(locale);
    this.labels = {pending, saved, clueWrite, clueFlush, language, failed, browser, recent, exit, motionWrite, motionFlush};
    this.retry.textContent = retry;
    this.render();
  }
  render() {
    this.error = this.syncError || Object.values(this.localErrors)[0] || '';
    // Attach starts a transaction before the book supplies its first labels.
    if (this.language && !this.labels) return;
    const labels = this.labels || {};
    // Keep diagnostic causes private. Late confirmations use the live language.
    const message = (this.exitError === PicrossStorage.EXIT_TIMEOUT && labels.exit) ||
      (this.syncError && (labels.browser || this.syncError)) ||
      (this.error && (labels.failed || 'Speicherfehler. Bitte erneut speichern.')) ||
      (this.recentError && (labels.recent || this.recentError)) ||
      (this.clueFontWriteError && labels.clueWrite) ||
      (this.clueFontFlushError && labels.clueFlush) || this.clueFontError ||
      (this.languageError && labels.language) || this.languageError ||
      (this.motionWriteError && labels.motionWrite) || (this.motionFlushError && labels.motionFlush);
    const busy = this.accountJobs.size || this.pending || this.recentPending || this.clueFontPending ||
      this.languagePending || this.motionPending;
    this.label.textContent = message || this.guestMessage || (busy ? labels.pending || 'Speichern läuft …' : labels.saved || 'Im Browser gespeichert');
    this.retry.hidden = !message && !this.guestFailed;
  }
}
