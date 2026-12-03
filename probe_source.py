"""Identify the product sources in each Python process before running synthetic fixtures."""
import hashlib
import importlib
import json
import os
from pathlib import Path
import subprocess
import sys

def verify():
    root=Path.cwd().resolve()
    head=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()
    if not sys.flags.safe_path or head!=os.environ['PRODUCT_HEAD']:
        raise RuntimeError('Unbound source head or Python search path')
    rows={}
    for name in ('tools.production_workspace.inbox','tools.production_workspace.final','tools.production_workspace.runtime',
                 'tools.production_workspace.repository','tools.production_workspace.server',
                 'tools.production_workspace.inbox_writer','tools.production_workspace.final_writer',
                 'tools.production_git_workspace','tools.production_recovery','tools.production_remote',
                 'tools.production_worktree_publish','tools.production_remote_pr','tools.work_publish','tools.work_removal',
                 'tools.puzzle_production.authoring_builder','tools.puzzle_production.current_authoring',
                 'tests.puzzle_production.current_fixtures','tools.test_work_publish','tools.test_production_inbox'):
        module=importlib.import_module(name)
        path=Path(module.__file__).resolve()
        relative=path.relative_to(root).as_posix()
        if relative!=name.replace('.','/')+'.py': raise RuntimeError('Unexpected module origin: '+name)
        source=path.read_bytes().replace(b'\r\n',b'\n')
        blob=hashlib.sha1(b'blob '+str(len(source)).encode()+b'\x00'+source).hexdigest()
        expected=subprocess.check_output(['git','rev-parse',head+':'+relative],text=True).strip()
        if expected!=blob: raise RuntimeError('Wrong source bytes: '+name)
        rows[relative]=blob
    print(json.dumps(dict(event='loaded-product-sources',head=head,pid=os.getpid(),files=rows)),flush=True)
