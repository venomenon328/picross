extends RefCounted
## Explicit v5 -> v6 transaction for an idle guest or account profile of
## precampaign-v1 (ZEIT-GASTMIGRATION-A, extended by ZEIT-HÄRTUNG-B). Never
## invoked by an ordinary profile open or by recovery. Only isolated roots are
## eligible: a native `user://migration-test-<name>` base or the root of the
## explicit time test mode, natively and on the web. Real profiles stay on v5.
const Profile = preload("res://model/account_profile.gd")
const Journal = Profile.Journal
const Store = Profile.Store
const Protocol = Profile.Protocol
const Timed = Profile.Timed
const Recent = Profile.Recent
const Session = Profile.Session
const TimeTest = Profile.TimeTest
const ISOLATED := "\\Auser://migration-test-[a-z0-9-]+\\z"
const DECISIONS := ["discard", "resolve", "restore"]

## Web: the v5 source opened for an upgrade at start was just read from the
## IndexedDB mirror and has no write of this page. Its reopen barrier would
## only persist the same bytes again, so it counts as confirmed. The v6 open
## after the exchange arms its own barrier and confirms only after the real
## IDBFS callback. Never used for a profile that wrote in this page.
class Loaded extends RefCounted:
	func confirm_local(ticket: Dictionary, callback: Callable) -> void:
		callback.call(ticket, true)

## True when root holds a readable, checksummed v5 journal of precampaign-v1.
static func pending(root: String) -> bool:
	var journal := Journal.new(root)
	journal.space = Protocol.PRECAMPAIGN
	return not journal.read_image().is_empty()

## Time test mode only: before a v6 open of root, migrate an existing v5
## journal there. open_v5 opens the given unopened Profile on v5 in that root.
## Returns "" when nothing needed migration, else the migration status. The
## v5 journal stays untouched unless the status is "migrated".
static func upgrade(old: Profile, root: String, open_v5: Callable) -> String:
	if not TimeTest.timed() or not pending(root): return ""
	if not open_v5.call(old, Loaded.new() if OS.has_feature("web") else null):
		return old._blocked if not old._blocked.is_empty() else "unsupported_profile"
	return new().migrate(old)

static func _isolated(p: Profile) -> bool:
	var base := p._profile_base()
	if Protocol.matches(base, ISOLATED): return not OS.has_feature("web")
	return TimeTest.active() and base == TimeTest.base()

static func _expected_root(p: Profile) -> String:
	var base := p._profile_base()
	if p._guest: return base.path_join("guest-spaces/v3").path_join(Protocol.PRECAMPAIGN)
	return base.path_join("accounts").path_join(str(p._context.server).sha256_text()) \
		.path_join(str(p._context.account)).path_join("spaces/v3").path_join(Protocol.PRECAMPAIGN)

func migrate(p: Profile) -> String:
	if p._timed: return "not_v5"
	if p._space != Protocol.PRECAMPAIGN or p._journal == null or (p._adapter != p._journal and not p._adapter is Loaded) \
			or not _isolated(p) or p._root != _expected_root(p) \
			or p._store.root != p._root.path_join("saves") or p._journal.path != p._root.path_join("journal.json"):
		return "unsupported_profile"
	if not p._blocked.is_empty(): return p._blocked
	if not Recent.safe_file(p._journal.path) or not Recent.safe_file(p._journal.path + ".tmp"):
		return "unsafe_path"
	if not p._journal.acquire(): return "locked"
	var result := _locked(p)
	p._journal.release()
	return result

func _inventory(p: Profile, expected: Dictionary) -> String:
	if p._recent.pending: return "pending"
	var marker := p._root.path_join("recent-puzzle.json")
	if not Recent.safe_file(marker) or not Recent.safe_file(marker + ".tmp"): return "unsafe_path"
	if FileAccess.file_exists(marker + ".tmp"): return "temporary"
	var root := p._store.root
	if not Recent.safe_file(root.path_join("probe")) or FileAccess.file_exists(root): return "unsafe_path"
	if not DirAccess.dir_exists_absolute(root): return "" if expected.is_empty() else "missing_primary"
	var directory := DirAccess.open(root)
	if directory == null: return "unreadable"
	directory.include_hidden = true
	if directory.list_dir_begin() != OK: return "unreadable"
	var seen := {}
	var name := directory.get_next()
	while name != "":
		if directory.current_is_dir() or not Recent.safe_file(root.path_join(name)): return "unsafe_path"
		if name.ends_with(".revision-reset.json") or name.ends_with(".revision-reset.tmp"): return "reset"
		if name.ends_with(".tmp"): return "temporary"
		if not expected.has(name): return "untracked"
		if seen.has(name): return "ambiguous_slot"
		seen[name] = true
		name = directory.get_next()
	return "" if seen.size() == expected.size() else "missing_slot"

# A guest has no queue. An account keeps its queue, prepared v3 request,
# receipt, sequence, server revisions, conflicts, abandon order and archived
# receipts exactly. Journal v6 binds every queued snapshot to the current
# raster revision of its sheet, so an old-raster entry has no v6 form.
func _queue(p: Profile, image: Dictionary) -> String:
	if p._guest:
		if image.sequence != 0: return "unsupported_state"
		for field: String in ["entries", "request", "receipt", "abandon", "revisions", "archive"]:
			if not image[field].is_empty(): return "unsupported_state"
		return ""
	for entry: Dictionary in image.entries.values():
		var key := p._store.key_for_definition(entry.id)
		if key.is_empty(): return "unsupported_state"
		if entry.operation in DECISIONS: continue
		if entry.operation != "snapshot" or not image.slots.has(entry.id) \
				or int(entry.value.definition_revision) != int(Profile.Definition.load_fixture(key).revision):
			return "unsupported_state"
	return ""

func _collect(p: Profile, image: Dictionary, roles: Array, expected: Dictionary) -> String:
	# Validate the bytes as read, like an ordinary open: JSON numbers, not the
	# integer values of the open writer's memory.
	var live := p._state
	p._state = image
	var valid := p._valid_image()
	p._state = live
	if not valid: return "invalid_journal"
	if p._store.highs != p._state.highs: return "invalid_ledger"
	if image.reconcile != "" or image.highs.size() != image.slots.size() \
			or (image.slots.is_empty() and image.local != 0 and p._guest):
		return "unsupported_state"
	var error := _queue(p, image)
	if error != "": return error
	var attempts := {}
	for ledger: Dictionary in image.highs.values():
		for uuid: String in ledger.typed:
			if attempts.has(uuid): return "attempt_mismatch"
			attempts[uuid] = true
	var ids: Array = image.slots.keys()
	ids.sort()
	for id: String in ids:
		var key := p._store.key_for_definition(id)
		if key.is_empty(): return "definition"
		var definition := Profile.Definition.load_fixture(key)
		if definition.get("id") != id: return "definition"
		var pair := p._legacy_slot(definition, image)
		if pair.status != "ready": return pair.status
		var primary: Dictionary = pair.primary.data
		var best := Store.best(image.highs[id], p._guest)
		if p._guest:
			if primary.attempt != pair.known or primary.performance.best_stars != best: return "attempt_mismatch"
		# The service can raise an account ledger after this Primary was saved:
		# more typed uses and a higher best. The frozen completion basis stays.
		elif (primary.attempt.completion_uses != null and primary.attempt.completion_uses != pair.known.completion_uses) \
				or primary.performance.best_stars > best:
			return "attempt_mismatch"
		if pair.backup.status != "missing":
			if pair.backup.status != "valid": return "invalid_backup"
			var old: Dictionary = pair.backup.data
			var known: Dictionary = image.highs[id].typed.get(old.attempt.id, {})
			if pair.backup.bytes == pair.primary.bytes: return "identical_slots"
			if known.is_empty() or not Protocol.includes_uses(known.uses, old.attempt.uses) \
					or (old.attempt.completion_uses != null and old.attempt.completion_uses != known.completion_uses) \
					or old.performance.best_stars > primary.performance.best_stars:
				return "backup_mismatch"
			roles.append({"definition":definition, "name":"backup", "file":pair.backup})
		roles.append({"definition":definition, "name":"primary", "file":pair.primary})
		for suffix: String in [".json", ".bak"]:
			if suffix == ".bak" and pair.backup.status == "missing": continue
			var name := p._store.path_for(key, suffix).get_file()
			if expected.has(name): return "ambiguous_slot"
			expected[name] = true
	if roles.size() > Protocol.MAX_INTEGER - int(image.local): return "overflow"
	return _inventory(p, expected)

# A detached v6 reader uses the normal validators without changing the open
# writer's mode, digest, confirmations or session ownership.
func _reader(p: Profile, state: Dictionary) -> Profile:
	var target := Profile.new()
	target._guest = p._guest
	target._timed = true
	target._space = p._space
	target._context = p._context
	target._root = p._root
	target._store = p._store
	target._recent = p._recent
	target._journal = Journal.new(p._root)
	target._journal.space = p._space
	target._journal.timed = true
	target._state = state
	target._blocked = ""
	return target

func _archives(target: Profile) -> Timed:
	return Timed.new(target._root, target)

func _prepare(files: Timed, definition: Dictionary, file: Dictionary, generation: int) -> Dictionary:
	var session := Session.new(definition)
	Store.apply(file.data, session)
	session._profile_binding = files._profile._session_binding
	if not session.bind_time(files._profile.time_profile(), session.legacy_origin()):
		return {"error": ERR_INVALID_DATA}
	# Restore semantics compare the frozen help and best of this exact role.
	var reference := files._expected(session, generation, file.bytes, true)
	return files._prepare_reference(session, reference)

func _verify(target: Profile, expected: Dictionary) -> String:
	if not target._valid_image(): return "invalid_target"
	var files := Timed.new(target._root, target)
	for id: String in target._state.slots:
		var slot: Dictionary = target._state.slots[id]
		var key := target._store.key_for_definition(id)
		if files._pairs(key, slot.primary, slot.backup).is_empty(): return "pair_changed"
	return _inventory(target, expected)

func _locked(p: Profile) -> String:
	var source := p._legacy_source()
	if source.status != "ready": return source.status
	var digest := p._journal.digest
	var roles := []
	var expected := {}
	var error := _collect(p, source.image, roles, expected)
	if error != "": return error
	var state: Dictionary = Journal.normalize_integers(source.image.duplicate(true))
	var target := _reader(p, state)
	var files := _archives(target)
	var previous := {}
	for id: String in state.slots:
		previous[id] = int(state.slots[id].local)
		state.slots[id].backup = null
	for role: Dictionary in roles:
		var slot: Dictionary = state.slots[role.definition.id]
		state.local += 1
		var prepared := _prepare(files, role.definition, role.file, state.local)
		if prepared.error != OK: return "archive_error"
		slot[role.name] = prepared.reference
		slot.local = state.local
	# A server revision confirmed the old Primary generation. The same bytes
	# now carry their new generation. Queue entries keep their own numbers.
	for id: String in state.revisions:
		var revision: Dictionary = state.revisions[id]
		if previous.has(id) and int(revision.confirmed_local) == previous[id]:
			revision.confirmed_local = int(state.slots[id].local)
	error = _verify(target, expected)
	if error != "": return error
	source = p._legacy_source()
	if source.status != "ready": return source.status
	var reported := _exchange(p._journal, state, digest)
	# Even a lost response must never let this v5 instance publish on v6.
	p._blocked = "blocked.journal"
	if not reported and OS.get_name() == "Windows":
		var publisher := Recent.windows_publisher()
		if publisher == null or not publisher.fence(): return "exchange_unknown"
	var actual := target._journal.read_image()
	if actual == state and _verify(target, expected) == "":
		return "migrated"
	if FileAccess.get_sha256(p._journal.path) == digest:
		return "exchange_failed"
	return "exchange_unknown"

func _exchange(journal: Journal, state: Dictionary, digest: String) -> bool:
	return journal._publish_migration(state, digest)
