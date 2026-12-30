"""Validate a single Drive delivery against the locally activated production order."""
from copy import deepcopy
import re
from pathlib import Path, PurePosixPath
from uuid import UUID

from tools.puzzle_production import catalog_io as io, current_authoring as current
from tools.puzzle_production.authoring_package import require
from tools.puzzle_production.contract import digest, exact_keys

FORMAT = 'picross-production-inbox-v1'
REPOSITORY = 'venomenon328/picross'
PHASES = {'reveal': 'reveal_review', 'motif': 'motif_review', 'background': 'background_review'}
PRIOR = {'motif': 'reveal', 'background': 'raster'}


def uuid4_text(value):
    require(isinstance(value, str), 'UUID fehlt.')
    parsed = UUID(value)
    require(parsed.version == 4 and str(parsed) == value, 'Kanonische kleine UUIDv4 erforderlich.')
    return value


def first_order(draft_id, job=None, binding=None):
    """Project the sole new identity, or verify an existing mapping without filling gaps."""
    uuid4_text(draft_id)
    if job is None:
        require(binding is None and current.NEW_RASTER_FLOW == current.OFFER_FLOW,
                'Aktuellen v2-Client und Worker laden.')
        job = 'pz-u' + draft_id.replace('-', '')
        binding = dict(raster_flow=current.OFFER_FLOW, limits=dict(current.raster_inputs.LIMITS))
    current.path(job)
    require(binding, 'Ursprüngliche Bindung fehlt.')
    return dict(draft_id=draft_id, puzzle_id=job, binding=binding)


def producer_prompt(root_id, binding, reference, *, candidate=None, local_directory=None):
    import json
    job = binding['puzzle_id']
    role, intent = binding['phase'], binding['intent']
    step, subject = {'reveal': (1, 'das Abschlussbild'), 'motif': (2, 'die Motivvorlage'),
                     'background': (4, 'das Hintergrundoriginal')}[role]
    source = binding['source']
    rules = f"https://github.com/{REPOSITORY}/blob/{source['main_commit']}"
    if intent == 'assessment':
        goal = (f"Bewerte {subject} {binding['target']} an den unveränderten Originalbytes neu; "
                "liefere das Urteil ohne neue Bildbytes.")
    elif intent == 'correction':
        goal = (f"Korrigiere {subject} {binding['target']} gemäß dem gebundenen Änderungswunsch "
                "(„Gewünschte Korrektur“ in der Auftragsbindung). Ergänze genau einen Kandidaten mit "
                f"neuen Originalbytes, freier ID, neuem Pfad und Label „Korrektur von {binding['target']} · "
                "<Beschreibung>“. Quelle und Alternativen unverändert erhalten. Die Wahl bleibt offen.")
    else:
        goal = {
            'reveal': 'Erzeuge und sichte die Abschlussbilder.',
            'motif': ('Erzeuge und sichte die noch ausstehenden Motivvorlagen gemäß Karte 2 mit geschützten '
                      'Merkmalen und genau einem gemeinsamen vollständigen Korridorvorschlag '
                      'picross-raster-parameters-v2.'),
            'background': 'Erzeuge und sichte die Hintergrundoriginale.',
        }[role]
    projected = {key: binding[key] for key in ('request_id', 'puzzle_id', 'phase', 'intent', 'source')}
    if source['work_head'] is None:
        projected['limits'] = binding['limits']
        if 'raster_flow' in binding:
            projected['raster_flow'] = binding['raster_flow']
    for key in ('target', 'brief', 'choice', 'declarations'):
        if binding[key]:
            projected[key] = binding[key]
    card = 'V2' if binding.get('raster_flow') == current.OFFER_FLOW else 'SCHRITT'
    if card == 'V2':
        projected['raster_flow'] = current.OFFER_FLOW
        if role == 'background':
            step = 3
        if role == 'motif' and intent == 'offer':
            goal = 'Erzeuge und qualifiziere die internen Vorlagen A und B im beauftragten Korridor. Keine menschliche Vorlagenwahl.'
    lines = [f'Repository: {REPOSITORY}. Lies {rules}/AGENTS.md und {rules}/docs/production/cards/GEMEINSAM.md sowie die Arbeitskarte '
             f'{rules}/docs/production/cards/{card}_{step}.md für Authoring 0.8.0, Schritt {step}. '
             f'Weg: Bildeingang nach {rules}/docs/tools/PW_IMPORT.md (IMPORT-02/03/04/07).',
             'Nur den erteilten Eingang beliefern. PW weder starten noch steuern. Fehlenden Zugang melden.']
    if card == 'V2':
        lines.append('Auftrag mit pw-raster/v2 und test_only=false. V5 mit separaten Originalen und den gebundenen Limits verwenden. Bei abweichendem Programmstand stoppen.')
    if source['work_head'] is not None:
        lines.append(f"Produktionsdatensatz: https://github.com/{REPOSITORY}/blob/{source['work_head']}/"
                     f'content/authoring/{job}/current/record.json')
    if source['work_head'] is None:
        lines.append('Binde den leeren Erstdraft über current_authoring.new_draft() am angegebenen Programmstand, bevor du Bildangebote ergänzt.')
    if candidate and candidate.get('label'):
        lines.append('Kandidat (ID, Beschreibung): ' + json.dumps([candidate['id'], candidate['label']], ensure_ascii=False))
    lines.append(goal)
    if card == 'V2' and role != 'reveal':
        lines.append('Liefere request.intake gemäß PW_IMPORT für die gebundene Revision. Keine Auswahl, Freigabe oder Änderung des Korridors mitliefern.')
    elif role in ('reveal', 'motif') and intent == 'offer':
        lines.append('Auch bei reiner Bildvorlage deutschen Motivtext recherchieren und mit echten Belegen '
                     'nach docs/tools/MOTIF_INFO.md liefern. In Schritt 2 am gewählten Reveal prüfen und '
                     'präzisieren. Bei info im Record current.notes.suggest(job, draft) verwenden.')
    delivery = 'tatsächliche Urteile und Manifest' if intent == 'assessment' else 'Originale, tatsächliche Urteile und Manifest'
    if card == 'V2':
        lines.append('PW_IMPORT „Four-step originals“ beachten. Erst nach bestätigtem Import am Nachfolger fortsetzen.')
        if role == 'reveal' and intent == 'correction':
            lines.append('Bei gewählter Quelle den Draft nach PW-B mit raster_offers.reopened_offer(Vorgänger) '
                         'öffnen. Abhängige Angebote und Entscheidungen entfernen, Motivtext neu binden und '
                         'bisherigen Verbrauch übernehmen.')
        if role == 'background' and intent == 'correction':
            lines.append('In images[].label nur die Beschreibung eintragen. Der Writer ergänzt den Korrekturpräfix.')
    if local_directory:
        require(card == 'V2' and source['work_head'] and root_id is None, 'Lokale v2-Folgeauftragsbindung fehlt.')
        lines.append(f'Nur für Codex lokal. Liefere {delivery} im folgenden privaten Eingangsordner. '
                     'Ordner bei Bedarf anlegen, Manifest zuletzt schreiben. Kein Drive-Upload und kein eigener Push.')
    elif card == 'V2':
        lines.append(f'Liefere {delivery} über den gebundenen Drive-Eingang. PW prüft und veröffentlicht den Eingang.')
    else:
        lines.append(f'Liefere {delivery} über den gebundenen Drive-Eingang; das PW prüft, veröffentlicht und zeigt sie zur Wahl.')
    lines.append('Auftragsbindung: ' + json.dumps(projected, ensure_ascii=False))
    if local_directory:
        lines.append('Lokaler Eingang: ' + str(Path(local_directory) / job))
    else:
        lines.append('Drive-Eingang: ' + json.dumps({'root_id': root_id, 'child': job}, ensure_ascii=False))
    if reference:
        lines.append('Native Referenzanlage: ' + json.dumps(reference, ensure_ascii=False))
    if role == 'background' and local_directory:
        lines.append('Am bestätigten Nachfolger nach PW_REMOTE „Four-step wire“ lokal aufbereiten, Original '
                     'und Ausgabe prüfen und erst nach Bewertung zur Wahl stellen.')
    elif role == 'background':
        lines.append('Nach bestätigtem Import am veröffentlichten Nachfolger über '
                     f'{rules}/docs/tools/PW_REMOTE.md#reviewing-originals-in-chatgpt fortsetzen: aufbereiten, '
                     'Original und fertige Ausgabe tatsächlich sichten, Bewertung sichern und das '
                     'qualifizierte Hintergrundangebot veröffentlichen (Wahl im PW).')
    return '\n\n'.join(lines)


def reference_binding(value):
    exact_keys(value, {'name', 'bytes', 'sha256'})
    name = value['name']
    require(isinstance(name, str) and 0 < len(name) <= 255 and not re.search(r'[\\\\/:\x00-\x1f]', name)
            and PurePosixPath(name).suffix.lower() in ('.png', '.jpeg', '.jpg'),
            'Die Referenz muss ein einzelnes PNG- oder JPEG-Bild sein.')
    require(type(value['bytes']) is int and 0 < value['bytes'] <= 32 * current.LIMIT and
            isinstance(value['sha256'], str) and re.fullmatch('[0-9a-f]{64}', value['sha256']),
            'Ungültige Bytebindung der Referenz.')


def envelope(raw, filename, order, *, synthetic=False):
    value = io.json_bytes(raw, 2 * current.LIMIT)
    keys = {'format', 'delivery_id', 'request_id', 'repository', 'puzzle_id', 'phase', 'source', 'request'}
    exact_keys(value, keys | ({'order_sha256'} if synthetic else set()))
    if synthetic:
        require(synthetic is True and order.get('test_only') is True and value['order_sha256'] == digest(order)
                and order.get('raster_flow') == current.OFFER_FLOW, 'Different synthetic order')
    delivery = uuid4_text(value['delivery_id'])
    require(filename == delivery + '.json' and value['format'] == FORMAT, 'Liefername oder Format weicht ab.')
    require(uuid4_text(value['request_id']) == order['request_id'] and value['repository'] == REPOSITORY and
            all(value[key] == order[key] for key in ('puzzle_id', 'phase', 'source')), 'Lieferung gehört zu einem anderen Auftrag oder Stand.')
    request = value['request']
    follow = not synthetic and order.get('raster_flow') == current.OFFER_FLOW and order['source']['work_head'] is not None
    exact_keys(request, {'format', 'record', 'expected', 'files'} | ({'intake'} if follow and order['phase'] != 'reveal' else set()))
    require(request['format'] == current.REQUEST and request['expected'] == order['source']['record_sha256'],
            'Builderrequest ist nicht an den erwarteten Record gebunden.')
    record = request['record']
    require(isinstance(record, dict) and record.get('format') in (current.findings.LOCAL, current.findings.LOCAL_V4, current.findings.LOCAL_V5) and
            record.get('puzzle_id') == order['puzzle_id'] and record.get('operation') == 'production' and
            record.get('integration') is None and 'qualification' not in record, 'Aktueller strukturierter Draft ohne fremde Prüfergebnisse erforderlich.')
    intake = not synthetic and order.get('raster_flow') == current.OFFER_FLOW
    if intake:
        require(current.NEW_RASTER_FLOW == record.get('raster_flow') == current.OFFER_FLOW
                and (follow or order['phase'] == 'reveal') and order['test_only'] is False, 'Passenden v2-Eingang laden.')
    current.validate(record, synthetic=synthetic, offer_intake=intake and not follow, offer_writer=follow)
    if not synthetic:
        require(record['test_only'] is order['test_only'], 'Falscher Geltungsbereich der Lieferung.')
        if order['source']['work_head'] is None:
            require(record.get('raster_flow') == order.get('raster_flow')
                    and record['budgets']['limits'] == order['limits'],
                    'Auftragsbindung prüfen. Ursprünglichen Ablauf und Limits beibehalten.')
    if synthetic:
        require(record.get('raster_flow') == current.OFFER_FLOW, 'Expected synthetic offer')
    require(isinstance(request['files'], list) and len(request['files']) <= 100, 'Dateiinventar ungültig.')
    by_path = {a['file']['file']: a for a in record['assets'] if a['role'] == order['phase']}
    reference = order.get('inputs', {}).get('reference')
    if reference:
        sources = [a for a in record['assets'] if a['role'] == 'input']
        require(len(sources) == 1 and all(sources[0]['file'][k] == reference[k] for k in ('bytes', 'sha256')),
                'Genau die gebundene Referenzdatei mitliefern.')
        require(all(a['file']['sha256'] != reference['sha256'] and
                    a['file']['file'].casefold() != sources[0]['file']['file'].casefold() for a in by_path.values()),
                'Die Referenz darf nicht zugleich als Bildangebot geliefert werden.')
        by_path[sources[0]['file']['file']] = sources[0]
    paths = set()
    for index, item in enumerate(request['files'], 1):
        exact_keys(item, {'path', 'source', 'bytes', 'sha256'})
        name = item['path']
        require(isinstance(name, str) and name in by_path and name.casefold() not in paths and
                current.own(record['puzzle_id'], name), 'Fremdes oder doppeltes Dateiziel.')
        require(PurePosixPath(name).name not in ('record.json', '.current-operation.json') and
                not any(part.startswith('.') for part in PurePosixPath(name).parts), 'Original kollidiert mit Produktionsmetadaten.')
        paths.add(name.casefold())
        suffix = PurePosixPath(name).suffix
        allowed = {'reveal': {'.png', '.svg'}, 'motif': {'.png', '.jpg', '.jpeg'},
                   'background': {'.png'}, 'input': {'.png', '.jpg', '.jpeg'}}
        require(suffix in allowed[by_path[name]['role']] and item['source'] == f'{delivery}--{index}{suffix}',
                'Quelldateiname oder Bildtyp passt nicht zur Lieferung.')
        require(by_path[name]['file'] == {'file': name, 'bytes': item['bytes'], 'sha256': item['sha256']} and
                type(item['bytes']) is int and 0 < item['bytes'] <= 32 * current.LIMIT, 'Dateibindung weicht ab.')
    return value


def creative_brief(inputs, role, action, *, new):
    """Only explicit creative intent may update the brief. Decisions have their own binding."""
    exact_keys(inputs, {'brief', 'notes', 'feedback', 'parameters', 'context', 'reference', 'grid'})
    for key in ('brief', 'notes', 'feedback', 'parameters', 'context'):
        value = inputs[key]
        require(isinstance(value, str) and len(value) <= 4096 and '\x00' not in value, 'Ungültiger Auftragstext.')
    if inputs['reference'] != '':
        require(new and role == 'reveal' and action == 'offer', 'Eine neue Anlage gehört zum ersten Abschlussbildauftrag.')
        reference_binding(inputs['reference'])
    require(bool(inputs['brief'].strip() or inputs['reference']) == new, 'Ein neuer Auftrag benötigt das Motivbriefing. Bestehendes Briefing aus der Quelle verwenden.')
    require(bool(inputs['feedback'].strip()) == (action == 'correction'),
            'Für eine Korrektur unter „Nächste Aktion“ die gewünschte Änderung beschreiben.')
    require(not inputs['notes'] or role == 'reveal', 'Die Motivhinweise gehören zu einem Abschlussbildauftrag.')
    require(not inputs['parameters'] or role == 'motif', 'Die Motivwünsche gehören zu einem Motivvorlagenauftrag.')
    require(not inputs['context'] or role == 'background', 'Der Kontextwunsch gehört zu einem Hintergrundauftrag.')
    grid = inputs['grid']
    require(isinstance(grid, list) and len(grid) <= 4 and (not grid or role in ('reveal', 'motif')),
            'Rasterwünsche gehören zu einem Abschlussbild- oder Motivauftrag.')
    seen = set()
    for line in grid:
        require(isinstance(line, str) and len(line) <= 80, 'Ungültiger Rasterwunsch.')
        field, sep, value = line.partition(': ')
        require(sep and field in ('Breite', 'Höhe', 'Rastermodus', 'Farbzahl') and field not in seen, 'Ungültige Rasterachse.')
        seen.add(field)
        if value == 'bisherigen Wunsch ausdrücklich aufheben.':
            require(not new, 'Aufhebung benötigt einen gebundenen Vorgänger.')
        elif field in ('Breite', 'Höhe'):
            require(re.fullmatch(r'(exakt|ungefähr) ([1-9]|[1-4][0-9]|50) Zellen\.', value), 'Rasterachse außerhalb 1–50.')
        elif field == 'Rastermodus':
            require(value in ('monochrom.', 'farbig.'), 'Unbekannter Rastermodus.')
        else:
            require(value == 'exakt eine Vordergrundfarbe.' or
                    re.fullmatch(r'(exakt|ungefähr) [2-8] Vordergrundfarben\.', value), 'Ungültige Farbzahl.')
    counts = [line for line in grid if line.startswith('Farbzahl:') and 'aufheben' not in line]
    require(not counts or 'Rastermodus: monochrom.' not in grid and
            not ('Rastermodus: farbig.' in grid and 'Farbzahl: exakt eine Vordergrundfarbe.' in counts),
            'Rastermodus und Farbzahl widersprechen sich.')
    parts = [inputs['brief'].strip() or 'Motiv der gebundenen Bildvorlage'] if new else []
    for key, label in [('notes', 'Zusätzliche Motivhinweise'), ('parameters', 'Wünsche zur Motivvorlage'),
                       ('feedback', 'Gewünschte Korrektur'), ('context', 'Kontextwunsch')]:
        if inputs[key].strip():
            parts.append(label + ': ' + inputs[key].strip())
    if grid:
        parts.append('Rasterwünsche: ' + ' '.join(grid))
    return '\n\n'.join(parts)


def correction_options(order):
    """Only the activated order can authorize a same-step transfer."""
    if order['intent'] == 'correction' and order.get('declarations'):
        return {'correction': (order['target'], order['declarations'])}
    return {}


def _initial(order, job):
    return {
        'format': current.findings.LOCAL, 'puzzle_id': order['puzzle_id'], 'revision': 'current',
        'source_commit': order['source']['main_commit'], 'operation': 'production', 'target': None,
        'brief': order['brief'], 'title': job['title'], 'category_id': job['category_id'],
        'assets': [], 'rasters': [], 'selected': dict.fromkeys(('reveal', 'motif', 'raster', 'background')),
        'decisions': [], 'parameters': {'proposed': [], 'approved': []},
        'instructions': {}, 'findings': [], 'blockers': [], 'test_only': order['test_only'], 'integration': None,
        'budgets': {'limits': order['limits'], 'used': dict.fromkeys(order['limits'], 0)},
        **({'raster_flow': order['raster_flow']} if order.get('raster_flow') else {})}


def delta(order, request, previous, *, synthetic=False):
    """Accept creative changes only on the declared role and selected correction base."""
    job = request['record']
    if synthetic:
        require(synthetic is True, 'Explicit synthetic intake required')
        return _offer_delta(order, request, previous)
    if job.get('raster_flow') == current.OFFER_FLOW or order.get('raster_flow') == current.OFFER_FLOW:
        require(job.get('raster_flow') == order.get('raster_flow') == current.NEW_RASTER_FLOW == current.OFFER_FLOW
                and (previous is None and order['source']['work_head'] is None and request['expected'] is None
                     or previous and previous.get('raster_flow') == current.OFFER_FLOW and order['phase'] == 'reveal'
                     and (not previous['selected']['reveal'] or
                          order['intent'] == 'correction' and order['target'] == previous['selected']['reveal']))
                and order['test_only'] is False, 'Unpassende v2-Auftragsbindung. Ursprünglichen Auftrag öffnen.')
        current.validate(job, offer_intake=True)
    role, intent = order['phase'], order['intent']
    require(job['state'] == PHASES[role] and job['test_only'] is order['test_only'], 'Unzulässiger Phasen- oder Geltungswechsel.')
    prior = deepcopy(previous) if previous else _initial(order, job)
    if previous is None:
        prior = current.new_draft({**prior, 'state': 'brief_ready'})
    prior.pop('qualification', None)
    if previous and order.get('inputs') and order['brief']:
        prior['brief'] += '\n\n' + order['brief']
    require(previous or role == 'reveal' and intent == 'offer', 'Neuanlage beginnt mit einem Revealangebot.')
    for row in prior['findings']:
        binding = current.findings.binding(row)
        if binding in order.get('declarations', {}):
            row['decision'] = order['declarations'][binding]
    choice = order.get('choice')
    if choice:
        scope = PRIOR[role]
        require(prior['selected'][scope] in (None, choice['id']), 'Andere Vorauswahl ist bereits gebunden.')
        prior['selected'][scope] = choice['id']
        prior['decisions'] = [d for d in prior['decisions'] if d['scope'] != scope] + [
            {**choice['decision'], 'binding': current.binding(prior, scope)}]
    detail_order = None
    if intent == 'correction' and order.get('target') == prior['selected'][role]:
        if prior.get('raster_flow') == current.OFFER_FLOW:
            from tools.puzzle_production import raster_offers
            prior['offer'] = raster_offers.reopened_offer(previous)
            detail_order = raster_offers.reveal_order(previous, job)
        dependent = {'reveal': ('reveal', 'motif', 'raster', 'background'),
                     'motif': ('motif', 'raster', 'background'), 'background': ('background',)}[role]
        for scope in dependent:
            prior['selected'][scope] = None
        prior['decisions'] = [d for d in prior['decisions'] if d['scope'] not in (*dependent, 'final', 'integration')]
        prior['assets'] = [a for a in prior['assets'] if a['role'] not in dependent[1:]]
        if 'raster' in dependent:
            prior['rasters'] = []
            prior['parameters']['approved'] = []
        if role == 'reveal':
            prior['parameters']['proposed'] = []
        retained = current.findings.subjects(prior)
        prior['findings'] = [r for r in prior['findings'] if r['target'] in retained]
    prior = current.compact(prior)
    old = {a['id']: a for a in prior['assets'] if a['role'] == role}
    new = {a['id']: a for a in job['assets'] if a['role'] == role}
    require(new and prior['selected'][role] is None, 'Diese Auswahl ist nicht offen.')
    reference = order.get('inputs', {}).get('reference')
    input_paths = set()
    if reference:
        sources = [a for a in job['assets'] if a['role'] == 'input']
        require(not previous and role == 'reveal' and intent == 'offer' and len(sources) == 1 and
                all(sources[0]['file'][key] == reference[key] for key in ('bytes', 'sha256')) and
                not sources[0]['review'], 'Unerwartete Referenz oder Bewertung.')
        prior['assets'].append(sources[0])
        input_paths.add(sources[0]['file']['file'])
    require([a for a in job['assets'] if a['role'] != role] == [a for a in prior['assets'] if a['role'] != role],
            'Fremde Bildrolle verändert.')
    target = order.get('target')
    if intent == 'assessment':
        require(set(old) == set(new) and not request['files'], 'Bewertungsfortschreibung enthält neue Originale.')
        editable = {target}
    elif intent == 'correction':
        editable = new.keys() - old.keys()
        require(target in old and old.keys() <= new.keys() and len(editable) == 1,
                'Genau eine Korrektur ergänzen und alle bisherigen Varianten erhalten.')
        successor, = editable
        item = new[successor]
        # Check the whole predecessor, including dependencies retired by reopening.
        require(successor not in current.findings.subjects(previous), 'Kandidaten-ID bereits belegt.')
        require(item['file']['file'].casefold() not in {r['file'].casefold() for r in current.references(previous)},
                'Korrektur benötigt einen unbenutzten Dateipfad.')
        require(all(item['file']['sha256'] != a['file']['sha256'] for a in old.values()),
                'Korrektur benötigt neue Originalbytes.')
        prefix = f'Korrektur von {target} · '
        require(item['label'].startswith(prefix) and item['label'][len(prefix):].strip(),
                'Korrekturlabel benötigt die unmittelbare Quelle und eine Beschreibung.')
        continuing = job['instructions'].get(successor, [])
        if continuing:
            expected = {**prior, 'assets': [*prior['assets'], item], 'instructions': deepcopy(prior['instructions'])}
            current.findings.carry(prior, expected, target, successor, continuing=continuing)
            prior['instructions'] = expected['instructions']
    else:
        require(intent == 'offer' and old.keys() <= new.keys(), 'Angebot darf keine bestehende Variante entfernen.')
        editable = new.keys() - old.keys()
        require(editable, 'Angebot enthält keine neue Variante.')
    if intent in ('offer', 'correction'):
        used = job['budgets']['used']['image_corrections']
        previous_used = prior['budgets']['used']['image_corrections']
        minimum = previous_used + 1 if intent == 'correction' else previous_used
        limit = prior['budgets']['limits']['image_corrections']
        require(type(used) is int and minimum <= used <= limit,
                'Verbrauchte Bildkorrekturrunden liegen außerhalb des gebundenen Bereichs.')
        prior['budgets']['used']['image_corrections'] = used
    for key in new.keys() & old.keys():
        if key in editable:
            require({k: v for k, v in new[key].items() if k != 'review'} ==
                    {k: v for k, v in old[key].items() if k != 'review'}, 'Bewertung ändert Original oder Herkunft.')
        else:
            require(new[key] == old[key], 'Unbeauftragte Änderung einer bestehenden Variante.')
    for key in editable:
        if key not in old:
            require(new[key].get('prepared') is None, 'Aufbereitung erfolgt nach dem Originaleingang.')
    required = {new[key]['file']['file'] for key in editable if key not in old}
    require(required | input_paths == {item['path'] for item in request['files']}, 'Dateiliste entspricht nicht den neuen Originalen.')
    require([r for r in job['findings'] if r['target'] not in editable] ==
            [r for r in prior['findings'] if r['target'] not in editable],
            'Fremde Sichtbefunde verändert.')
    for row in job['findings']:
        if row['target'] in editable and row.get('decision'):
            require(row in prior['findings'] or row['decision']['source'] and intent == 'correction' and
                    row['decision']['source']['target'] == target and
                    row['decision'] == current.findings.covered_decision(prior, job, target, row),
                    'Keine Befundannahme durch den Lieferanten.')
    if intent == 'assessment':
        require(all(r in job['findings'] for r in prior['findings'] if r['target'] == target and r['decision']),
                'Gebundene Befundentscheidung verändert.')
    prior['instructions'] = {k: v for k, v in prior['instructions'].items() if k in current.findings.subjects(job)}
    if role == 'motif' and intent != 'assessment':
        prior['parameters']['proposed'] = job['parameters']['proposed']
    if 'info' in prior:
        require('info' in job, 'Motivtext im Auftrag fehlt.')
        initial = prior['info']
        prior['info'] = {**initial, 'subject': current.notes.subject(prior)}
        if role in ('reveal', 'motif') and intent == 'offer':
            supplied = job['info']
            prior['info'] = current.notes.suggest(prior, supplied['proposal'] or supplied['draft'])
    changed = {'state', 'assets', 'findings'}
    require({k: v for k, v in job.items() if k not in changed} == {k: v for k, v in prior.items() if k not in changed},
            'Recorddelta überschreitet die Auftragsbindung.')
    current.check_transition(previous, job, detail_order=detail_order, **correction_options(order))
    return detail_order


def _commission(job, choice, values):
    exact_keys(choice, {'id', 'commission', 'decision'})
    mandate = exact_keys(choice['commission'], {'revision', 'step', 'fixed', 'open'})
    exact_keys(values, set(mandate['open']))
    fields = {**mandate['fixed'], **values}
    exact_keys(fields, {'width', 'height', 'foreground_colors', 'mode', 'methods', 'source_crop',
                        'cell_edits', 'protected_features'})
    corridor = dict(format=current.raster_parameters.FORMAT_V2,
                    constraints={k: fields[k] for k in ('width', 'height', 'foreground_colors')},
                    mode=fields['mode'], methods=fields['methods'], source_crop=fields['source_crop'],
                    derivation=dict(cell_edits=fields['cell_edits'], protected_features=fields['protected_features']))
    job['parameters']['approved'] = [corridor]
    job['selected']['reveal'] = choice['id']
    job['offer']['commission'] = mandate
    job['offer']['context_revision'] += 1
    job['offer']['selection_revision'] += 1
    require(choice['decision'].get('scope') == 'reveal', 'Expected bound reveal choice')
    job['decisions'].append(choice['decision'])


def _images(job, order):
    from tools.puzzle_production import raster_offers
    templates = order['phase'] == 'motif'
    images = order['images']
    require(isinstance(images, list) and 0 < len(images) <= 100, 'Expected original images')
    for item in sorted(images, key=lambda row: row['asset']['id']):
        exact_keys(item, {'asset', 'findings'} | ({'slot', 'preview_sha256', 'binding'} if templates else set()))
        asset = item['asset']
        exact_keys(asset, {'id', 'role', 'label', 'file', 'rights', 'review'})
        key = asset['id']
        require(asset['role'] == order['phase'] and asset['file']['file'].endswith('.png')
                and current.own(job['puzzle_id'], asset['file']['file'])
                and key not in current.findings.subjects(job)
                and all(a['file']['file'].casefold() != asset['file']['file'].casefold() for a in job['assets']),
                'Expected a distinct new original')
        require(isinstance(item['findings'], list) and all(f['target'] == key for f in item['findings']),
                'Foreign assessment')
        if templates:
            for finding in item['findings']:
                source = (finding.get('decision') or {}).get('source')
                require(not source or ('correction' in order and source['target'] == order['correction']['id']),
                        'Finding requires the commissioned correction basis')
        job['findings'].extend(item['findings'])
        if templates:
            if item['slot'] is not None:
                require('assignment' not in order and 'correction' not in order,
                        'Use unassigned images with an explicit pair or correction')
                slot = ('A', 'B').index(item['slot'])
                require(job['offer']['pair'][slot] is None, 'Template slot occupied')
                job['offer']['pair'][slot] = key
            require(item['binding'] == raster_offers.template_binding(job, asset, 1), 'Foreign template evidence')
            asset = dict(asset, template=dict(revision=1, binding=item['binding']))
        job['assets'].append(asset)


def _template_basis(job, ref):
    from tools.puzzle_production.raster_offers import template_ref
    exact_keys(ref, {'id', 'revision', 'sha256', 'binding'})
    current.identifier(ref['id'])
    asset = current.findings.subjects(job).get(ref['id'])
    require(asset and asset.get('role') == 'motif' and digest(ref) == digest(template_ref(asset)),
            'Different template basis')
    return asset


def _template_change(previous, job, order, keys):
    from tools.puzzle_production import raster_offers as offers
    from tools.puzzle_production.contract import integer

    fields = order.keys() - keys
    require(fields and fields <= {'images', 'assignment', 'correction', 'reassess', 'image_corrections'}
            and keys <= order.keys(), 'Expected a template operation')
    used = job['budgets']['used']
    limit = job['budgets']['limits']['image_corrections']
    if 'reassess' in order:
        require(fields == {'reassess'}, 'Reassess one retained original separately')
        item = exact_keys(order['reassess'], {'previous', 'review', 'findings', 'binding', 'preview_sha256'})
        asset = _template_basis(job, item['previous'])
        key = asset['id']
        require(isinstance(item['findings'], list) and all(f['target'] == key for f in item['findings']),
                'Foreign assessment')
        job['findings'] = [f for f in job['findings'] if f['target'] != key] + item['findings']
        asset['review'] = item['review']
        revision = asset['template']['revision'] + 1
        require(item['binding'] == offers.template_binding(job, asset, revision), 'Expected next template assessment')
        asset['template'] = dict(revision=revision, binding=item['binding'])
    else:
        if 'image_corrections' in order:
            require('images' in order, 'No image charge for assignment')
            total = order['image_corrections']
            require(type(total) is int and total <= limit, 'Image correction limit reached. New authority required.')
            integer(total, used['image_corrections'], limit, 'cumulative image corrections')
            used['image_corrections'] = total
        if 'correction' in order:
            asset = _template_basis(previous, order['correction'])
            require(previous['budgets']['used']['image_corrections'] < limit,
                    'Image correction limit reached. New authority required.')
            require(used['image_corrections'] > previous['budgets']['used']['image_corrections']
                    and isinstance(order.get('images'), list) and len(order['images']) <= 1,
                    'Charge actual correction rounds and supply at most one successor')
            if order['images']:
                new = order['images'][0]['asset']
                prefix = f"Korrektur von {asset['id']} · "
                require(new['file']['sha256'] != asset['file']['sha256']
                        and new['label'].startswith(prefix) and new['label'][len(prefix):].strip(),
                        'Expected changed bytes and immediate correction label')
            else:
                require('assignment' not in order, 'Failed correction cannot replace a source')
        if 'images' in order and not ('correction' in order and order['images'] == []):
            _images(job, order)
        if 'assignment' in order:
            offers.assign(previous, job, order['assignment'])
    if offers.selection_changed(previous, job):
        job['offer']['selection_revision'] += 1


def offer_request(order, previous, files, *, values=None, synthetic=False):
    """Derive a closed B1 request from trusted intake, never from a delivered decision."""
    require(synthetic is True and order.get('test_only') is True
            and order.get('raster_flow') == current.OFFER_FLOW, 'Synthetic intake required')
    order = deepcopy(order)
    uuid4_text(order['request_id'])
    keys = {'request_id', 'source', 'raster_flow', 'test_only', 'puzzle_id', 'phase'}
    source = exact_keys(order['source'], {'main_commit', 'record_sha256', 'published_sha256'})
    expected = source['record_sha256']
    if previous is None:
        exact_keys(order, keys | {'brief', 'title', 'category_id', 'limits', 'images'} | ({'editorial'} & order.keys()))
        require(expected is None and source['published_sha256'] is None and order['phase'] == 'reveal'
                and values is None, 'Start with unchosen reveals')
        job = _initial(order, order)
        job.update(state='reveal_review', offer=dict(commission=None, context_revision=1, selection_revision=1,
                                                     pair=[None, None], shortlist=[], decision=None))
        if 'editorial' in order:
            job.update(format=current.findings.LOCAL_V5, info=current.notes.empty(job),
                       asset_origin=current.work_assets.work_refs.external_assets().binding())
            job['info'] = current.notes.suggest(job, order['editorial'])
        _images(job, order)
    else:
        require(io.checksum(current.encoded(previous)) == expected and previous.get('raster_flow') == current.OFFER_FLOW
                and previous['puzzle_id'] == order['puzzle_id'] and previous['source_commit'] == source['main_commit']
                and previous['test_only'] is True and not previous['blockers'] and order['phase'] == 'motif',
                'Different offer predecessor')
        job = deepcopy(previous)
        del job['qualification']
        if job['selected']['reveal'] is None:
            exact_keys(order, keys | {'choice'})
            _commission(job, order['choice'], values)
            if 'info' in job:
                job['info'] = current.notes.suggest(job, job['info']['draft'])
        else:
            require(values is None, 'Corridor already commissioned')
            _template_change(previous, job, order, keys)
    current.validate(job, synthetic=True)
    current.check_transition(previous, job)
    return dict(format=current.REQUEST, expected=expected, files=files, record=job)


def _offer_delta(order, request, previous):
    values = None
    if 'choice' in order:
        corridor, = request['record']['parameters']['approved']
        from tools.puzzle_production.raster_offers import corridor_fields
        fields = corridor_fields(corridor)
        values = {k: fields[k] for k in order['choice']['commission']['open']}
    target = offer_request(order, previous, request['files'], values=values, synthetic=True)
    require(digest(target) == digest(request), 'Unauthorized offer delta')
    return target
