"""Isolated initial-offer check. No record extension or production entry point."""
from collections import Counter, defaultdict

from . import current_authoring as current, raster_inputs as inputs
from .authoring_package import require
from .contract import Aborted, digest, exact_keys, integer


def _context(job):
    reveal = next(a for a in job['assets'] if a['id'] == job['selected']['reveal'])
    decision = next(d for d in job['decisions'] if d['scope'] == 'reveal')
    return digest([job['puzzle_id'], job['source_commit'], job['title'], job['brief'],
                   current.identity(reveal), reveal['rights'], decision, job['parameters']['approved']])


def template_binding(job, asset, revision):
    """Bind the AI judgments to this template revision and design context."""
    integer(revision, 1, 1000000, 'template revision')
    return digest([_context(job), current.identity(asset), revision, asset['rights'], asset['review']])


def origin(job, row, kind, palette, protected, source=None):
    """Source is None or (immediate ID, template binding or parent origin binding)."""
    reveal = next(a for a in job['assets'] if a['id'] == job['selected']['reveal'])
    data = dict(kind=kind, source=source and source[0], reveal=current.identity(reveal),
                context=digest([_context(job), kind, source, protected]), option=0,
                palette=palette, protected=protected)
    refs = [row[k] and row[k]['sha256'] for k in ('definition', 'preview', 'proof', 'difficulty')]
    return dict(data, binding=digest([row['id'], data, refs]))


def _check(job, read, reveal, *, asset=None, row=None):
    # Reuse PW-B on one independent set of originals. Never invent a motif choice.
    assets = [reveal] if asset is None else [reveal, asset]
    rasters = [] if row is None else [row]
    targets = {item['id'] for item in assets + rasters}
    part = dict(job, assets=assets, rasters=rasters,
                findings=[f for f in job['findings'] if f['target'] in targets],
                instructions={k: v for k, v in job['instructions'].items() if k in targets})
    return current.Checked(part, read)


def _screen(row, data, screening):
    item = dict(row, origin=data)
    if screening is not None:
        item['screening'] = screening
        inputs.validate_screening_evidence(item)
    state = inputs.screening_state(None, item)
    require(state == 'Geeignet', 'Screening: ' + state)


_ERRORS = (ValueError, KeyError, TypeError, IndexError, AttributeError, OSError, Aborted)


def evaluate(job, read, *, templates, origins, screenings, pair, shortlist, decision=None):
    """Check explicit source slots and candidate IDs. See PW-B for the input contract."""
    require(job['format'] == current.findings.LOCAL and job['operation'] == 'production'
            and job['state'] == 'reveal_review' and 'raster_flow' not in job
            and not job['blockers'] and job['selected']['reveal']
            and not any(job['selected'][k] for k in ('motif', 'raster', 'background')),
            'Expected an open local reveal context')
    require(len(job['parameters']['approved']) == 1, 'Expected one common corridor')
    corridor = job['parameters']['approved'][0]
    require(corridor.get('format') == current.raster_parameters.FORMAT_V2, 'Expected v2 corridor')
    current.raster_parameters.validate_v2(corridor)
    items = current.findings.subjects(job)
    require(len(items) == len(job['assets']) + len(job['rasters']) and len(job['rasters']) <= 20,
            'Ambiguous candidate IDs or too many rasters')
    reveal = items[job['selected']['reveal']]
    require(reveal['role'] == 'reveal', 'Wrong reveal role')
    _check(job, read, reveal)
    require(isinstance(pair, (list, tuple)) and len(pair) == 2, 'Expected two explicit template slots')
    require(isinstance(shortlist, (list, tuple)), 'Expected explicit shortlist')
    for key in [*shortlist, *(k for k in pair if k is not None)]:
        current.identifier(key)
    rows = {r['id']: r for r in job['rasters']}
    errors, valid_templates, template_errors = {}, {}, {}
    groups, matrices, definitions = {}, {}, {}
    for key in sorted({k for k in pair if k is not None}):
        try:
            asset = items[key]
            require(asset['role'] == 'motif', 'Wrong template role')
            stamp = exact_keys(templates[key], {'revision', 'binding'})
            require(stamp['binding'] == template_binding(job, asset, stamp['revision']), 'Stale template evidence')
            checked = _check(job, read, reveal, asset=asset)
            require(checked.qualified(key), 'Missing template qualification or Q-M evidence')
            valid_templates[key] = asset['file']['sha256']
        except _ERRORS as exc:
            template_errors[key] = str(exc)

    # A renamed original can occupy only its first explicit slot.
    slots = {}
    for slot, key in zip(('A', 'B'), pair):
        if key in valid_templates:
            slots.setdefault(valid_templates[key], slot)

    def resolve(key, chain):
        if key in groups:
            return groups[key]
        require(key in rows and key not in chain, 'Missing or cyclic correction source')
        require(key in origins, 'Missing raster origin')
        row, data = rows[key], origins[key]
        require(not {'origin', 'screening', 'correction_basis', 'crop_diagnosis'} & row.keys(),
                'Expected a plain raster')
        kind, parent = data['kind'], data['source']
        source = None
        if kind == 'direct':
            group = 'direct'
        elif kind == 'sweep':
            require(parent in valid_templates, 'Template: ' + template_errors.get(parent, 'Missing or foreign source'))
            group = slots[valid_templates[parent]]
            source = (parent, templates[parent]['binding'])
        else:
            require(kind == 'correction', 'Unknown source kind')
            group = resolve(parent, chain | {key})
            source = (parent, origins[parent]['binding'])
        expected = origin(job, row, kind, data['palette'], data['protected'], source)
        require(digest(data) == digest(expected), 'Stale or swapped origin')
        checked = _check(job, read, reveal, row=row)
        result = checked.rasters[key]
        definition = result['definition']
        inputs.check_cells(corridor, definition['solution'], data['palette'], data['protected'],
                           direct=group == 'direct', anchors=group == 'direct', diagnostic=True)
        colors = {i: p['rgb'][1:].lower() for i, p in enumerate(data['palette'], 1)}
        require(colors == {p['id']: p['color'].lower() for p in definition['palette']}
                and result['mode'] == corridor['mode'] and key not in checked.legacy_previews,
                'Wrong palette, mode or preview')
        if kind == 'correction':
            require(data['palette'] == origins[parent]['palette'], 'Changed correction palette')
            checked.rasters[parent] = {'definition': definitions[parent]}
            inputs.check_correction(checked, dict(row, origin=data),
                                    dict(rows[parent], origin=origins[parent]), corridor)
            require(inputs.matrix_key(definition) != inputs.matrix_key(definitions[parent]), 'Unchanged correction')
        # A retained basis needs no positive screening. Check each offer independently.
        groups[key] = group
        definitions[key] = definition
        matrices[key] = inputs.matrix_key(definition)
        card = checked.candidates[key]
        try:
            require(not card['technical'], ', '.join(card['technical']))
            require(checked.choosable(key), 'Blocking finding or missing certification')
            _screen(row, data, screenings.get(key))
        except _ERRORS as exc:
            errors[key] = str(exc)
        return group

    for key in sorted(rows):
        try:
            resolve(key, set())
        except _ERRORS as exc:
            errors[key] = str(exc)
    eligible = {k: groups[k] for k in sorted(rows) if k not in errors}
    result = _composition(job, eligible, errors, matrices, origins, pair, shortlist, decision)
    return dict(result, template_errors=template_errors)


def _composition(job, eligible, errors, matrices, origins, pair, shortlist, decision):
    counts = Counter()
    conflicts = {}
    same = defaultdict(list)
    for key, n in sorted(Counter(shortlist).items()):
        if key not in eligible:
            conflicts[key] = errors.get(key, 'Unknown candidate')
        elif n > 1:
            conflicts[key] = 'Repeated ID'
        else:
            same[matrices[key]].append(key)
    for keys in same.values():
        if len(keys) > 1:
            conflicts.update(dict.fromkeys(keys, 'Duplicate matrix'))
        else:
            counts[eligible[keys[0]]] += 1
    missing = {k: max(0, 2 - counts[k]) for k in ('direct', 'A', 'B')}
    for key in shortlist:
        if key not in conflicts and counts[eligible[key]] > 2:
            conflicts[key] = 'Too many candidates in group ' + eligible[key]
    valid = bool(shortlist) and not conflicts
    complete = valid and not any(missing.values())
    budget = job['budgets']
    remaining = budget['limits']['raster_candidates'] - budget['used']['raster_candidates']
    binding = None
    accepted = False
    if valid and not complete and remaining == 0:
        binding = digest(['accept-subset', pair, budget, [[k, origins[k]['binding']] for k in sorted(shortlist)]])
        if decision is not None:
            try:
                exact_keys(decision, {'scope', 'binding', 'actor', 'statement', 'timestamp_utc'})
                current.human(decision)
                accepted = decision['scope'] == 'accept-subset' and decision['binding'] == binding
            except _ERRORS:
                pass
    return dict(eligible=eligible, rejected=errors, conflicts=conflicts, missing=missing,
                remaining=remaining, complete=complete, subset_binding=binding, subset_accepted=accepted)
