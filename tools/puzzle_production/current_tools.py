"""Current image/raster preparation; only useful result files survive the call."""
import argparse
import json
from copy import deepcopy
from pathlib import Path
import subprocess
import sys
import tempfile
from time import monotonic
from . import catalog_io as io, current_authoring as current, current_content as content
from .authoring_package import require
from .raster_parameters import require_color_count, used_foreground
from .contract import Budget, Aborted
from .background_contract import BackgroundError
from .difficulty_preview_rating import METHOD_ID


def independent_verification(logic, proof, seconds, lines, pair_work, pair_records, shared):
    args = [sys.executable, '-m', 'tools.puzzle_production', 'verify',
            '--input', str(logic), '--proof', str(proof)]
    if shared is not None:
        seconds = max(0, shared.deadline - monotonic())
        lines = shared.max_lines - shared.lines
        pair_work = shared.max_pair_work - shared.pair_work
        pair_records = shared.max_pair_records  # Peak live storage, released between processes.
        args.extend(['--deadline', str(shared.deadline)])
    args.extend(['--seconds', str(seconds), '--max-lines', str(lines),
                 '--max-pair-work', str(pair_work), '--max-pair-records', str(pair_records)])
    process = subprocess.run(args, cwd=Path(__file__).resolve().parents[2],
                             capture_output=True, timeout=seconds + 30)
    require(process.returncode in (0, 4), 'Independent current proof process failed')
    require(len(process.stdout) <= 1024 * 1024, 'Oversized proof process result')
    checked = json.loads(process.stdout)
    current.encoded(checked)
    if shared is not None and process.returncode == 4 and checked.get('status') == 'aborted':
        raise Aborted('verifier_' + (checked.get('message') or checked.get('reason') or 'aborted'))
    require(checked.get('proof_verified') is True, 'Independent current proof not checked: ' + str(checked.get('message') or checked.get('reason')))
    if shared is not None:
        shared.lines += checked['line_evaluations']
        shared.pair_work += checked.get('pair_work', 0)
        shared.pair_peak_records = max(shared.pair_peak_records, checked.get('pair_peak_records', 0))
        shared.check()
    return checked


@io.bounded
def raster(definition, output, *, mode, profile='line', method=METHOD_ID,
           solve_seconds=120, solve_lines=100000, verify_seconds=120, verify_lines=100000,
           max_pair_work=20000000, max_pair_records=250000, final_budget=None, check_baseline=False):
    """Certify a current definition without import, repair or producer history."""
    from . import catalog_analysis, catalog_method, catalog_rating, current_rating, solver
    from .editor_raster import check_end
    raw=definition if isinstance(definition, bytes) else current.encoded(definition)
    definition,puzzle,_,_=catalog_rating.definition(raw)
    used = used_foreground(definition['solution'])
    require_color_count(mode, len(used))
    require(used == {p['id'] for p in definition['palette']}, 'Palette must contain exactly used colors')
    require(profile in ('line','paired'), 'Invalid current proof profile')
    output=io.external(output);require(not output.exists(),'Current result output already exists')
    output.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.current-raster-',dir=output.parent) as temporary:
        work=Path(temporary);stage=work/'result';stage.mkdir()
        (stage/'definition.json').write_bytes(raw)
        budget = final_budget or Budget(solve_seconds, solve_lines, max_pair_work=max_pair_work,
                                        max_pair_records=max_pair_records)
        baseline = solver.solve(puzzle, budget)
        use_pair = profile == 'paired' and baseline['status'] == 'stalled'
        proof = solver.solve(puzzle, budget, profile='paired-lines-color') if use_pair else baseline
        if final_budget is not None and proof['status'] == 'aborted':
            raise Aborted('solver_' + proof['reason'])
        (stage/'proof.json').write_bytes(current.encoded(proof))
        # A fresh process consumes only logic/proof, never the known solution or image.
        (work/'logic.json').write_bytes(current.encoded(puzzle.to_wire()))
        if use_pair:
            (work/'baseline.json').write_bytes(current.encoded(baseline))
            if final_budget is not None or check_baseline:
                independent_verification(work/'logic.json', work/'baseline.json', verify_seconds, verify_lines,
                                         max_pair_work, max_pair_records, final_budget)
        checked = independent_verification(work/'logic.json', stage/'proof.json', verify_seconds, verify_lines,
                                           max_pair_work, max_pair_records, final_budget)
        current.qualification.remember(('verified-proof', puzzle.logic_hash, io.checksum((stage/'proof.json').read_bytes())), checked)
        rating_ref=None
        if checked.get('certified'):
            check_end(definition,proof)
            if final_budget is not None:
                final_budget.check()
            # Orientation v3 integrates verified paired waves itself; the
            # certification baseline/pair proofs stay separate evidence.
            require(method == catalog_method.NEW, 'Unsupported difficulty method')
            budget = None
            if final_budget is not None:
                from .sd2_contract import AnalysisBudget
                budget = AnalysisBudget(max(0.0, final_budget.deadline - monotonic()))
            try:
                rating = catalog_analysis.analyze_single(stage/'definition.json', work/'analysis',
                                                         production_mode=mode, method=method, budget=budget)
            except Aborted as exc:
                raise Aborted('difficulty_' + str(exc)) from exc
            if final_budget is not None:
                final_budget.check()
            assessment = current_rating.from_checked(rating)
            (stage/'difficulty.json').write_bytes(current.encoded(assessment))
            rating_ref=content.ref('difficulty.json',(stage/'difficulty.json').read_bytes())
        (stage/'preview.png').write_bytes(current.raster_preview(definition, mode=mode))
        refs={k:content.ref(name,(stage/name).read_bytes()) for k,name in
              (('definition','definition.json'),('proof','proof.json'),('preview','preview.png'))}
        refs['difficulty']=rating_ref
        from .catalog_publication import rename
        rename(stage,output,replace=False)
    if check_baseline:
        return dict(status=proof['status'], reason=proof['reason'], profile=proof['profile'],
                    certified=bool(checked.get('certified')), files=refs)
    return {'status':checked['status'],'certified':bool(checked.get('certified')),'files':refs}


def covered_design(normal, design, approved):
    """Effective import design under the approved corridors (#1054).

    A v2 option derives crop and trim from the motif; a v1 option needs its exact
    import entry. Returns the effective design or raises.
    """
    from . import images
    from .raster_parameters import FORMAT_V2, covers_import
    for option in approved:
        if option.get('format') == FORMAT_V2:
            effective = images.auto_design(normal, design, option)
            if all(covers_import(option, effective, v['method']) for v in design['variants']):
                return effective
    require('trim' not in design, 'Trimming requires a v2 corridor')
    colors = len(design['palette'])

    def legacy(p, method):
        if 'imports' in p:
            return {'width': design['width'], 'height': design['height'], 'mode': design['mode'],
                    'foreground_colors': colors, 'method': method, 'fit': design['fit'],
                    'actual_crop': design['crop']} in p['imports']
        return (p['mode'] == design['mode'] and all(p['size_constraint'] != 'exact' or p[k] == design[k]
                for k in ('width', 'height')) and (p['foreground_color_constraint'] != 'exact' or
                p['foreground_colors'] == colors))
    for variant in design['variants']:
        require(any(legacy(p, variant['method']) for p in approved if p.get('format') != FORMAT_V2),
                'Design outside the approved motif parameters')
    return design


@io.bounded
def image(source, design_path, output, *, puzzle_id, name, revision=1, profile='line', method=METHOD_ID,
          existing_candidate=None, corridor=None):
    """Use existing pixel algorithms without their old archival bundle writer.

    With a v2 ``corridor`` the motif content box replaces the design crop and
    empty outer lines on non-exact axes are trimmed after rasterizing.
    """
    from . import images, authoring_inspection
    source=io.external(source);design_path=io.external(design_path);output=io.external(output)
    raw=io.read(source.parent,source.name,32*current.LIMIT)
    design_raw=io.read(design_path.parent,design_path.name,2*current.LIMIT)
    design=images.validate_design(io.json_bytes(design_raw,2*current.LIMIT));images.versions()
    require(design['width']<=50 and design['height']<=50,'Regular raster size exceeded')
    normal,_,_=images.normalize_bytes(raw,max_bytes=images.MAX_BYTES,max_axis=images.MAX_AXIS,max_pixels=images.MAX_PIXELS)
    if corridor is not None:
        from .raster_parameters import covers_import, validate
        corridor = validate(corridor)
        design = images.auto_design(normal, design, corridor)
        require(all(covers_import(corridor, design, v['method']) for v in design['variants']),
                'Design outside the v2 corridor')
    require(not output.exists(),'Current image output already exists')
    candidates = []
    for variant in design['variants']:
        matrix = images.rasterize(normal, design, variant)
        if 'trim' in design:
            matrix = images.trim_empty(matrix, design['trim'])
        used = used_foreground(matrix, 'empty')
        require_color_count(design['mode'], len(used))
        candidates.append((variant['id'], matrix, used))
    output.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.current-image-',dir=output.parent) as temporary:
        stage=Path(temporary)/'results';stage.mkdir();results=[]
        for identifier, matrix, used in candidates:
            actual=deepcopy(design);actual['palette']=[p for p in actual['palette'] if p['id'] in used]
            actual['width'],actual['height']=len(matrix[0]),len(matrix)
            logic=images.logic_from_matrix(matrix,actual)
            definition,_=authoring_inspection.definition({'puzzle_id':puzzle_id},actual,matrix,logic,name,revision,puzzle_id+'.png')
            duplicate = existing_candidate(definition) if existing_candidate is not None else None
            if duplicate is not None:
                results.append({'id': identifier, 'duplicate': duplicate})
                continue
            result=raster(definition,stage/identifier,mode=design['mode'],profile=profile,method=method)
            results.append({'id':identifier,**result})
        require(io.read(source.parent,source.name,32*current.LIMIT)==raw and
                io.read(design_path.parent,design_path.name,2*current.LIMIT)==design_raw,'Current image input changed')
        from .catalog_publication import rename
        rename(stage,output,replace=False)
    return {'status':'produced','candidates':results,'crop':design['crop'],'trim':design.get('trim',[])}


@io.bounded
def sweep(source, corridor, template, output, *, puzzle_id, name, count=6, prefix='sw1', profile='line'):
    """#1054: local raster sweep. Writes candidate results like ``image``, plus sweep.json and sweep.png."""
    from . import images, raster_sweep
    source=io.external(source);output=io.external(output)
    raw=io.read(source.parent,source.name,32*current.LIMIT);images.versions()
    require(not output.exists(),'Current sweep output already exists')
    normal,_,_=images.normalize_bytes(raw,max_bytes=images.MAX_BYTES,max_axis=images.MAX_AXIS,max_pixels=images.MAX_PIXELS)
    output.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.current-sweep-',dir=output.parent) as temporary:
        stage=Path(temporary)/'results'
        summary=raster_sweep.run(normal,corridor,template,stage,puzzle_id=puzzle_id,name=name,count=count,
                                 prefix=prefix,profile=profile,sheet=Path(temporary)/'sweep.png')
        (stage/'sweep.json').write_bytes(current.encoded(summary))
        if (Path(temporary)/'sweep.png').exists():(Path(temporary)/'sweep.png').rename(stage/'sweep.png')
        require(io.read(source.parent,source.name,32*current.LIMIT)==raw,'Current sweep input changed')
        from .catalog_publication import rename
        rename(stage,output,replace=False)
    return summary


@io.bounded
def motif_preview(source, corridor, output):
    """#1105, step 2: PNG of the motif at the corridor target and minimum size. No certification."""
    from . import images, raster_sweep
    source=io.external(source);output=io.external(output)
    raw=io.read(source.parent,source.name,32*current.LIMIT);images.versions()
    require(not output.exists(),'Current preview output already exists')
    normal,_,_=images.normalize_bytes(raw,max_bytes=images.MAX_BYTES,max_axis=images.MAX_AXIS,max_pixels=images.MAX_PIXELS)
    sheet,rows=raster_sweep.motif_preview(normal,corridor)
    output.parent.mkdir(parents=True,exist_ok=True);sheet.save(output,format='PNG')
    return {'status':'produced','preview':str(output),'sizes':rows}


def load_job(record):
    record=io.external(record)
    return current.validate(io.json_bytes(io.read(record.parent,record.name,current.LIMIT),current.LIMIT))


def design_context(record, option, palette):
    """PW-RASTER-B: the only design input for direct drafts besides the selected reveal bytes."""
    from . import raster_inputs
    job=load_job(record);ctx=raster_inputs.design_context(job,option,palette)
    reveal=next(a for a in job['assets'] if a['id']==ctx['reveal']['id'])
    return {**ctx,'reveal_file':reveal['file']['file'],
            'protected_features':ctx['corridor']['derivation']['protected_features']}


@io.bounded
def direct(record, root, option, palette, drafts, output, *, profile='line'):
    """PW-RASTER-B: certify one or two direct drafts into fresh result folders with origin.json."""
    from . import raster_inputs
    root=io.external(root);output=io.external(output)
    require(not output.exists(),'Current direct output already exists')
    job=load_job(record)
    checked=current.Checked(job,lambda name,limit:io.read(root,name,limit))
    results=raster_inputs.direct(checked,option,palette,drafts,profile=profile)
    output.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.current-direct-',dir=output.parent) as temporary:
        stage=Path(temporary)/'results';stage.mkdir()
        report=[]
        for draft,result in zip(drafts,results):
            if 'error' in result:
                report.append({'id':draft.get('id'),'started':result['started'],'error':result['error']});continue
            folder=stage/result['id'];folder.mkdir()
            for field,raw in result['files'].items():
                (folder/({'preview':'preview.png'}.get(field,field+'.json'))).write_bytes(raw)
            (folder/'origin.json').write_bytes(current.encoded(result['origin']))
            report.append({'id':result['id'],'started':True,'certified':True})
        (stage/'direct.json').write_bytes(current.encoded({'results':report}))
        from .catalog_publication import rename
        rename(stage,output,replace=False)
    return {'status':'produced','results':report}


@io.bounded
def screening_sheet(reveal, definitions, output):
    """PW-RASTER-B: the original reveal beside every exact raster for the AI screening."""
    from . import images, raster_sweep
    reveal=io.external(reveal);output=io.external(output)
    require(not output.exists(),'Current sheet output already exists')
    normal,_,_=images.normalize_bytes(io.read(reveal.parent,reveal.name,32*current.LIMIT),max_bytes=images.MAX_BYTES,
                                      max_axis=images.MAX_AXIS,max_pixels=images.MAX_PIXELS)
    entries=[]
    for identifier,path in definitions:
        path=io.external(path)
        definition=io.json_bytes(io.read(path.parent,path.name,2*current.LIMIT),2*current.LIMIT)
        entries.append((definition,raster_sweep.caption(identifier,definition,identifier)))
    require(0<len(entries)<=20,'Expected 1..20 rasters')
    output.parent.mkdir(parents=True,exist_ok=True);raster_sweep.render_sheet(normal,entries,title='Abschlussbild (Original)').save(output,format='PNG')
    return {'status':'produced','sheet':str(output),'rasters':[i for i,_ in definitions]}


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);sub=parser.add_subparsers(dest='command',required=True)
    sw=sub.add_parser('sweep',help='#1054 raster sweep inside an approved v2 corridor')
    for flag in ('--input','--corridor','--template','--output-dir'):sw.add_argument(flag,required=True,type=Path)
    sw.add_argument('--puzzle-id',required=True);sw.add_argument('--name',required=True)
    sw.add_argument('--count',type=int,default=6);sw.add_argument('--prefix',default='sw1')
    sw.add_argument('--profile',choices=('line','paired'),default='line')
    dc=sub.add_parser('design-context',help='PW-RASTER-B design context for direct drafts')
    dc.add_argument('--record',required=True,type=Path);dc.add_argument('--option',type=int,default=0)
    dc.add_argument('--palette',required=True,type=Path)
    dr=sub.add_parser('direct',help='PW-RASTER-B certify one or two direct drafts')
    for flag in ('--record','--root','--palette','--drafts','--output-dir'):dr.add_argument(flag,required=True,type=Path)
    dr.add_argument('--option',type=int,default=0);dr.add_argument('--profile',choices=('line','paired'),default='line')
    ss=sub.add_parser('screening-sheet',help='PW-RASTER-B reveal and rasters for the AI screening')
    ss.add_argument('--reveal',required=True,type=Path);ss.add_argument('--output',required=True,type=Path)
    ss.add_argument('--raster',nargs=2,action='append',metavar=('ID','DEFINITION'),required=True)
    mp=sub.add_parser('motif-preview',help='#1105 step-2 motif raster preview at corridor target and minimum')
    for flag in ('--input','--corridor','--output'):mp.add_argument(flag,required=True,type=Path)
    bg=sub.add_parser('background');bg.add_argument('--input',required=True,type=Path);bg.add_argument('--output',required=True,type=Path)
    bg.add_argument('--profile-id',default='picross-background-png2304x768-v1')
    for command in ('raster','image'):
        p=sub.add_parser(command);p.add_argument('--input',required=True,type=Path);p.add_argument('--output-dir',required=True,type=Path)
        p.add_argument('--profile',choices=('line','paired'),default='line');p.add_argument('--method',choices=(METHOD_ID,),default=METHOD_ID)
        if command=='raster':p.add_argument('--mode',choices=('mono','color'),required=True)
        else:
            p.add_argument('--design',required=True,type=Path);p.add_argument('--puzzle-id',required=True);p.add_argument('--name',required=True)
            p.add_argument('--runtime-revision',type=int,default=1)
            p.add_argument('--corridor',type=Path,help='approved picross-raster-parameters-v2: automatic crop and trim')
    args=parser.parse_args(argv)
    try:
        if args.command=='sweep':
            load=lambda p:io.json_bytes(io.read(p.absolute().parent,p.name,current.LIMIT),current.LIMIT)
            result=sweep(args.input,load(args.corridor),load(args.template),args.output_dir,puzzle_id=args.puzzle_id,
                         name=args.name,count=args.count,prefix=args.prefix,profile=args.profile)
        elif args.command in ('design-context','direct'):
            load=lambda p:io.json_bytes(io.read(p.absolute().parent,p.name,current.LIMIT),current.LIMIT)
            if args.command=='design-context':result=design_context(args.record,args.option,load(args.palette))
            else:result=direct(args.record,args.root,args.option,load(args.palette),load(args.drafts),args.output_dir,profile=args.profile)
        elif args.command=='screening-sheet':
            result=screening_sheet(args.reveal,[(i,Path(d)) for i,d in args.raster],args.output)
        elif args.command=='motif-preview':
            path=args.corridor.absolute()
            result=motif_preview(args.input,io.json_bytes(io.read(path.parent,path.name,current.LIMIT),current.LIMIT),args.output)
        elif args.command=='background': result=current.prepare_background(args.input,args.output,profile_id=args.profile_id)
        elif args.command=='raster':
            raw=io.read(args.input.absolute().parent,args.input.name,2*current.LIMIT)
            result=raster(io.json_bytes(raw,2*current.LIMIT),args.output_dir,mode=args.mode,profile=args.profile,method=args.method)
        else:
            corridor=None
            if args.corridor is not None:
                path=args.corridor.absolute();corridor=io.json_bytes(io.read(path.parent,path.name,current.LIMIT),current.LIMIT)
            result=image(args.input,args.design,args.output_dir,puzzle_id=args.puzzle_id,name=args.name,
                         revision=args.runtime_revision,profile=args.profile,method=args.method,corridor=corridor)
        print(current.encoded(result).decode(),end='');return 0
    except (Aborted,KeyboardInterrupt) as exc:
        print(current.encoded({'status':'aborted','message':str(exc)}).decode(),end='');return 4
    except (ValueError,OSError,RuntimeError,BackgroundError,subprocess.TimeoutExpired) as exc:
        print(current.encoded({'status':'invalid_input','message':str(exc)}).decode(),end='');return 2


if __name__=='__main__':raise SystemExit(main())
