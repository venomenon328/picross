extends RefCounted
## Explicit v5 -> v6 transaction for an idle guest or account profile of
## precampaign-v1 (ZEIT-GASTMIGRATION-A, extended by ZEIT-HÄRTUNG-B). The book
## upgrades the selected profile before opening v6. Recovery never migrates.
## ZEIT-BESTAND-B: every profile that v5 opens migrates. A sheet whose files
## prove nothing on the current raster migrates without references; its files
## stay as they are and the v6 open settles it alone (time_settle.gd). Only
## the exchange changes the profile. Slot files are never written here.
const Profile = preload("res://model/account_profile.gd")
const Journal = Profile.Journal
const Store = Profile.Store
const Protocol = Profile.Protocol
const Timed = Profile.Timed
const Recent = Profile.Recent
const Session = Profile.Session
const TimeTest = Profile.TimeTest
const ISOLATED := "\\Auser://migration-test-[a-z0-9-]+\\z"
const DAMAGE: Array[Error] = Timed.DAMAGE

var _steps := 0

# An immutable record is published before admitting the Windows publisher.
# Both digests cover complete journal envelopes, including the final newline.
static func _record(before: String, after: String) -> PackedByteArray:
	var body := "migration-v5-v6 " + before + " " + after
	return (body + " " + body.sha256_text()).to_utf8_buffer()

static func _clear(path: String, record: PackedByteArray) -> bool:
	return Timed._verify(path, record) == OK and DirAccess.remove_absolute(path) == OK

# Called under the same lock and publisher fence as the open, before recovery,
# generation changes, settlement or sweep. Never infer success from v6 alone.
static func resume_locked(p: Profile, generation: String) -> String:
	if not p._journal.locked: return "exchange_unknown"
	var path := p._journal.path + ".migration"
	var file := Timed._read(path)
	if file.error == ERR_FILE_NOT_FOUND: return ""
	if file.error != OK or not _allowed_base(p) or p._root != _expected_root(p): return "exchange_unknown"
	var fields := (file.bytes as PackedByteArray).get_string_from_ascii().split(" ", true, 3)
	if fields.size() != 4 or not Protocol.matches(fields[1] + fields[2], "\\A[0-9a-f]{128}\\z") or fields[1].length() != 64 \
			or file.bytes != _record(fields[1], fields[2]): return "exchange_unknown"
	var expected := fields[2] if p._timed else fields[1]
	if p._journal.digest != expected or p._state.get("context") != p._context \
			or p._state.get("generation") != generation or not p._valid_image(): return "exchange_unknown"
	if p._timed:
		var migration := new()
		if migration._verify(migration._reader(p, p._state)) != "": return "exchange_unknown"
	if not _clear(path, file.bytes): return "exchange_unknown"
	return "migrated" if p._timed else ""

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

## Before a v6 open of root, migrate an existing v5
## journal there. open_v5 opens the given unopened Profile on v5 in that root.
## Returns "" when nothing needed migration, else the migration status. The
## caller must stop on every other nonempty result, even with v6 on disk.
static func upgrade(old: Profile, root: String, open_v5: Callable) -> String:
	if not TimeTest.timed() or not pending(root): return ""
	if not open_v5.call(old, Loaded.new() if OS.has_feature("web") else null):
		if old._migration_result != "": return old._migration_result
		return old._blocked if not old._blocked.is_empty() else "unsupported_profile"
	return new().migrate(old)

static func _allowed_base(p: Profile) -> bool:
	var base := p._profile_base()
	if Protocol.matches(base, ISOLATED): return not OS.has_feature("web")
	if Profile.CampaignTest.problem() != "": return false
	if Profile.CampaignTest.active(): return p._guest and base == Profile.CampaignTest.base()
	if TimeTest.active(): return not TimeTest.legacy() and base == TimeTest.base()
	return base == Profile.ROOT.get_base_dir()

static func _expected_root(p: Profile) -> String:
	var base := p._profile_base()
	if p._guest: return base.path_join("guest-spaces/v3").path_join(Protocol.PRECAMPAIGN)
	return base.path_join("accounts").path_join(str(p._context.server).sha256_text()) \
		.path_join(str(p._context.account)).path_join("spaces/v3").path_join(Protocol.PRECAMPAIGN)

func migrate(p: Profile) -> String:
	if p._timed: return "not_v5"
	if p._space != Protocol.PRECAMPAIGN or p._journal == null or (p._adapter != p._journal and not p._adapter is Loaded) \
			or not _allowed_base(p) or p._root != _expected_root(p) \
			or p._store.root != p._root.path_join("saves") or p._journal.path != p._root.path_join("journal.json"):
		return "unsupported_profile"
	if not p._blocked.is_empty(): return p._blocked
	if not Recent.safe_file(p._journal.path) or not Recent.safe_file(p._journal.path + ".tmp"):
		return "unsafe_path"
	if not p._journal.acquire(): return "locked"
	var result := _locked(p)
	p._journal.release()
	return result

## Before each write or removal. Test hook: "migrate:<n>" stops there.
func _step(p: Profile) -> bool:
	_steps += 1
	return p._store.fail_step != "migrate:%d" % _steps

## The v5 view of one side of a sheet, with its exact bytes.
func _look(p: Profile, path: String, definition: Dictionary) -> Dictionary:
	var file := Timed._read(path)
	if file.error == ERR_FILE_NOT_FOUND: return {"status": "missing"}
	if file.error != OK: return {"status": "invalid" if file.error in DAMAGE else "unproven"}
	var parsed := p._store._parse_bytes(file.bytes, definition)
	parsed.bytes = file.bytes
	return parsed

## The sheets to migrate: every slot of the journal and every registered sheet
## whose files v5 would load without one.
func _sheets(p: Profile, image: Dictionary) -> Array:
	var ids: Array = image.slots.keys()
	if DirAccess.dir_exists_absolute(p._store.root):
		var names := {}
		for name: String in DirAccess.get_files_at(p._store.root): names[name] = true
		for key: String in p._store.registered_ids():
			var id := str(Profile.Definition.Registry.by_key(key).id)
			if not ids.has(id) and (names.has(p._store.path_for(key).get_file()) or names.has(p._store.path_for(key, ".bak").get_file())
					or names.has(Store.SaveRevision.marker_path(p._store, key).get_file())):
				ids.append(id)
	ids.sort()
	return ids

## Fills slot from the files of one sheet: a new generation per readable side.
## Returns "" or an I/O error. The ledger learns what v5 would learn on load.
func _sheet(target: Profile, files: Timed, id: String) -> String:
	var state := target._state
	var slot: Dictionary = state.slots[id]
	var key := target._store.key_for_definition(id)
	var definition := {} if key.is_empty() else Profile.Definition.load_fixture(key)
	# A puzzle outside the registry: its files stay and count once it returns.
	if definition.get("id") != id or not target._safe_slot(key): return ""
	var sides := {}
	for role: String in ["backup", "primary"]:
		sides[role] = _look(target, target._store.path_for(key, ".json" if role == "primary" else ".bak"), definition)
	if sides.primary.status == "missing" and sides.backup.status == "missing":
		# v5 shows a fresh sheet, for example after its own raster reset.
		if not Store.SaveRevision.pending(target._store, key): state.slots.erase(id)
		return ""
	for role: String in ["backup", "primary"]:
		if sides[role].status in ["valid", "older"]: _remember(target, id, sides[role].data, role)
	# An unproven read error decides nothing: the v6 open looks again.
	if sides.primary.status == "unproven": return ""
	for role: String in ["backup", "primary"]:
		if sides[role].status != "valid": continue
		if not _step(target): return "archive_error"
		var prepared := _prepare(files, definition, sides[role], int(state.local) + 1)
		if prepared.error != OK: return "archive_error"
		state.local += 1
		slot[role] = prepared.reference
		# v5 measured nothing. The service can know this attempt's time already.
		if not target._guest: Profile.TimeBasis.mark(state, id, prepared.reference.binding.attempt, "add")
		slot.local = state.local
	if slot.primary != null:
		slot.digest = JSON.stringify(Protocol.progress(sides.primary.data, target._space), "", true, true).sha256_text()
	elif slot.backup != null:
		# The unusable Primary keeps a generation of its own above the Backup.
		state.local += 1
		slot.local = state.local
	return ""

func _remember(target: Profile, id: String, data: Dictionary, role: String) -> void:
	var highs: Dictionary = target._state.highs
	var known: Dictionary = highs.get(id, {}).get("typed", {}).get(data.attempt.id, {})
	var best := Store.best(highs.get(id, {}), target._guest)
	if known.is_empty() or (role == "primary" and (not Protocol.includes_uses(known.uses, data.attempt.uses)
			or (data.attempt.completion_uses != null and known.completion_uses == null)
			or (target._guest and data.performance.best_stars > best))):
		if not Store.compatible_uses(highs, id, data.attempt): return
		Store.remember(highs, data, target._guest)
		Journal.normalize_integers(highs)

# A detached v6 reader uses the normal validators without changing the open
# writer's mode, digest, confirmations or session ownership.
func _reader(p: Profile, state: Dictionary) -> Profile:
	var target := Profile.new()
	target._guest = p._guest
	target._timed = true
	target._space = p._space
	target._context = p._context
	target._root = p._root
	# Its own store: the ledger of the open v5 writer stays as it is.
	target._store = Store.new(p._store.root)
	target._store.space = p._space
	target._store.guest = p._guest
	target._store.profile_recent_path = p._store.profile_recent_path
	target._store.fail_step = p._store.fail_step
	target._store.highs = state.highs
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
	var reference := files._expected(session, generation, file.bytes, true, {}, file)
	return files._prepare_reference(session, reference)

## Every reference restores from its actual files.
func _verify(target: Profile) -> String:
	if not target._valid_image(): return "invalid_target"
	var files := Timed.new(target._root, target)
	for id: String in target._state.slots:
		var key := target._store.key_for_definition(id)
		for role: String in ["primary", "backup"]:
			var ref: Variant = target._state.slots[id][role]
			if ref == null: continue
			if key.is_empty() or not target._safe_slot(key): return "pair_changed"
			var path := target._store.path_for(key, ".json" if role == "primary" else ".bak")
			if not files._read_session(path, Profile.Definition.load_fixture(key), ref, Profile.Timing.Clock.new()).has("session"):
				return "pair_changed"
	return ""

func _locked(p: Profile) -> String:
	if p._recent.pending: return "pending"
	var source := p._legacy_source(true)
	if source.status != "ready": return source.status
	var digest := p._journal.digest
	var image: Dictionary = source.image
	# Validate the bytes as read, like an ordinary open: JSON numbers, not the
	# integer values of the open writer's memory.
	var live := p._state
	p._state = image
	var valid := p._valid_image()
	p._state = live
	if not valid or image.reconcile != "": return "invalid_journal"
	if p._guest:
		# Never written by v5: a guest has no account data.
		if image.sequence != 0: return "unsupported_state"
		for field: String in ["entries", "request", "receipt", "abandon", "revisions"]:
			if not image[field].is_empty(): return "unsupported_state"
	var ids := _sheets(p, image)
	if 2 * ids.size() > Protocol.MAX_INTEGER - int(image.local): return "overflow"
	var state: Dictionary = Journal.normalize_integers(image.duplicate(true))
	state.carried = true
	state.time_basis = {}
	var target := _reader(p, state)
	var files := _archives(target)
	var previous := {}
	for id: String in ids:
		if state.slots.has(id): previous[id] = int(state.slots[id].local)
		else:
			state.local += 1
			state.slots[id] = {"local": state.local, "digest": "".sha256_text()}
		state.slots[id].primary = null
		state.slots[id].backup = null
	for id: String in ids:
		var error := _sheet(target, files, id)
		if error != "": return error
	# A server revision confirmed the old Primary generation. The same bytes
	# now carry their new generation. Queue entries keep their own numbers.
	for id: String in state.revisions:
		var revision: Dictionary = state.revisions[id]
		if previous.has(id) and state.slots.has(id) and int(revision.confirmed_local) == previous[id]:
			revision.confirmed_local = int(state.slots[id].local)
	var failure := _verify(target)
	if failure != "": return failure
	# An interrupted v5 publication left this file. Its copy comes first.
	var temporary := p._journal.path + ".tmp"
	if FileAccess.file_exists(temporary):
		var raw := FileAccess.get_file_as_bytes(temporary)
		var copy := p._root.path_join("recovery").path_join(Timed._digest(raw) + ".journal") if not raw.is_empty() else ""
		if not _step(p) or (copy != "" and files._publish(copy, raw) != OK): return "archive_error"
		if not _step(p) or FileAccess.get_file_as_bytes(temporary) != raw or DirAccess.remove_absolute(temporary) != OK: return "archive_error"
	source = p._legacy_source()
	if source.status != "ready": return source.status
	if not _step(p): return "exchange_failed"
	var path := p._journal.path + ".migration"
	var expected := p._journal.encoded_image(state, Journal.TIMED_FORMAT, true).sha256_text()
	var record := _record(digest, expected)
	if files._publish(path, record) != OK: return "archive_error"
	var reported := _exchange(p._journal, state, digest)
	var result := _outcome(p, target, digest, reported)
	if result == "migrated" and target._journal.digest != expected: return "exchange_unknown"
	if result != "exchange_unknown" and not _clear(path, record): return "exchange_unknown"
	return result

func _outcome(p: Profile, target: Profile, digest: String, reported: bool) -> String:
	# Even a lost response must never let this v5 instance publish on v6.
	p._blocked = "blocked.journal"
	if not reported and OS.get_name() == "Windows":
		var publisher := Recent.windows_publisher()
		if publisher == null or not publisher.fence(): return "exchange_unknown"
	var actual := target._journal.read_image()
	if actual == target._state and _verify(target) == "":
		return "migrated"
	if FileAccess.get_sha256(p._journal.path) == digest:
		return "exchange_failed"
	return "exchange_unknown"

func _exchange(journal: Journal, state: Dictionary, digest: String) -> bool:
	return journal._publish_migration(state, digest)
