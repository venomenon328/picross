"""Operator-only T02 first generation. Run from the deployed clean main checkout."""
import argparse
import base64
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from uuid import uuid4

from . import production_git_workspace as ws, work_publish as pub, work_refs
from .puzzle_production import current_authoring as current, catalog_io as io
from .puzzle_production.authoring_builder import write_new, writer
from .puzzle_production.authoring_package import require
from .puzzle_production.contract import digest

JOB = work_refs.PROBE_JOB
PRIVATE = 'pw-isolation-b-probe-v1.json'
PIXELS = base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAgAAAAICAYAAADED76LAAAAFUlEQVR4nGNUcEj4z4AHMOGTHD4KANCTAc9zHEMjAAAAAElFTkSuQmCC')


def draft(main, probe=None):
    counters = dict(raster_candidates=6, repair_rounds=2, image_corrections=2)
    empty = dict(format=current.findings.LOCAL, puzzle_id=JOB, revision='current', source_commit=main,
                 operation='production', target=None, category_id=None, state='brief_ready',
                 title='T02 – synthetische Betriebsprobe', brief='Nur ISO-B-T02. Keine Integration in main.',
                 parameters=dict(approved=[], proposed=[]), assets=[], rasters=[], decisions=[], blockers=[],
                 selected=dict.fromkeys(('reveal', 'motif', 'raster', 'background')),
                 budgets=dict(limits=counters, used=dict.fromkeys(counters, 0)), findings=[], instructions={},
                 test_only=False, integration=None)
    job = current.external_draft(empty) if probe is None else current.new_draft(empty, probe=probe)
    ref = current.content.ref('content/authoring/' + JOB + '/data/probe.png', PIXELS)
    job['assets'].append(dict(id='probe-input', role='input', label='Synthetische T02-Prüfpixel',
                              file=ref, rights=None, review={}))
    return current.validate(job)


def plan(root, main):
    origin = work_refs.external_assets()
    return dict(format='pw-isolation-b-plan-v1', work_repository=pub.REPO, work_repository_id=1381196633,
                asset_origin=origin.binding(), job=JOB, main=main, tools=main, worktree=str(root),
                work_ref='refs/heads/content/pw/' + JOB, product_ref='refs/heads/content/integrate-' + JOB,
                tag='work-prod-' + JOB, final_scope='draft', draft_sha256=digest(draft(main)))


def tool_head():
    source = Path(__file__).resolve().parents[1]
    require(not getattr(sys, 'frozen', False) and not work_refs.FIXTURE and
            not ws.git(source, 'status', '--porcelain'), 'Clean deployed probe tools required')
    return ws.git(source, 'rev-parse', 'HEAD')


def fresh(root, main, value):
    require(ws.git(root, 'rev-parse', 'HEAD') == main and not ws.changes(root) and
            not io.safe(root, 'content/authoring/' + JOB).exists(), 'Probe worktree is stale or occupied')
    state = ws.gitdir(root)
    require(not any((state / name).exists() for name in
                    (PRIVATE, pub.JOURNAL, 'pw-local-last-publish.json', pub.CATALOG_OWNER,
                     'pw-local-asset-' + JOB + '.json')), 'Probe already started; inspect its original private state')
    inspection = work_refs.ProbeAdmission(main, value['draft_sha256'], '0' * 32)
    report = pub.observe(root, 'publish', JOB, None, pub.REPO, 'env', draft_origin=inspection.check(JOB),
                         probe=inspection)
    require(report['main'] == main and all(report[key] is None for key in ('work_head', 'tag_anchor', 'release_id')),
            'Probe plan is stale or a reserved object already exists')


def run(action, root, confirmation=None):
    root = io.external(root)
    binding = ws.read_binding(root)
    require(binding and binding['role'] == 'job' and binding['job'] == JOB and binding['repository'] == pub.REPO,
            'Use the isolated managed T02 job worktree')
    main = tool_head()
    value = plan(root, main)
    state = ws.gitdir(root)
    if action == 'plan':
        with pub.publisher_auth('env'):
            fresh(root, main, value)
        return dict(plan=value, confirm=digest(value))
    with pub.publisher_auth('env'), writer(state / 'isolation-b-probe.lock', wait=True):
        if action == 'execute':
            fresh(root, main, value)
            require(confirmation == digest(value), 'Exact current plan confirmation required')
            original = dict(format='pw-isolation-b-operation-v1', plan=value, nonce=uuid4().hex)
            write_new(state / PRIVATE, current.encoded(original))
        else:
            require(action == 'recover' and confirmation is None, 'Unknown probe operation')
            original = io.json_bytes(io.read(state, PRIVATE, 8192), 8192)
            require(set(original) == {'format', 'plan', 'nonce'} and
                    original['format'] == 'pw-isolation-b-operation-v1' and original['plan'] == value,
                    'Use the original worktree and tool revision for recovery')
        probe = work_refs.ProbeAdmission(main, value['draft_sha256'], original['nonce'])
        probe.check(JOB)
        job = draft(main, probe)
        ref = job['assets'][0]['file']
        if not pub.previous_operation(root, JOB, None):
            # Recheck remote occupancy even if interrupted before the first local build.
            report = pub.observe(root, 'publish', JOB, None, pub.REPO, 'env', probe=probe,
                                 draft_origin=probe.check(JOB))
            require(report['main'] == main and all(report[k] is None for k in ('work_head', 'tag_anchor', 'release_id')),
                    'Reserved object occupied before probe publication')
            with tempfile.TemporaryDirectory(dir=state) as tmp:
                write_new(Path(tmp) / 'probe.png', PIXELS)
                item = dict(path=ref['file'], source='probe.png', bytes=ref['bytes'], sha256=ref['sha256'])
                request = dict(format=current.REQUEST, record=job, expected=None, files=[item])
                current.build(request, Path(tmp), root, probe=probe)
        head = pub.push_job(root, JOB, None, probe=probe)
        return dict(job=JOB, head=head, plan_sha256=digest(value))


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    sub = cli.add_subparsers(dest='action', required=True)
    for action in ('plan', 'execute', 'recover'):
        parser = sub.add_parser(action)
        parser.add_argument('--job-tree', type=Path, required=True)
        if action == 'execute':
            parser.add_argument('--confirm', required=True)
    args = cli.parse_args()
    try:
        print(json.dumps(run(args.action, args.job_tree, getattr(args, 'confirm', None)), ensure_ascii=False))
    except (ValueError, OSError, subprocess.SubprocessError) as exc:
        cli.exit(1, str(exc) + '\n')


if __name__ == '__main__':
    main()
