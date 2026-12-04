"""Development sheet (docs/workflow) prompts and saved-state migration (#1020)."""
from pathlib import Path
import json
import re
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]
SHEET = 'docs/workflow/Entwicklungsworkflow_Cheat-Sheet.html'

PROBE = r"""
const fs=require('node:fs'),vm=require('node:vm');
const html=fs.readFileSync(process.argv[1],'utf8');
const json=id=>html.match(new RegExp('<script id="'+id+'" type="application/json">([\\s\\S]*?)</script>'))[1];
const code=html.match(/<script>\n([\s\S]*?)<\/script>/)[1];
function element(){const e={value:'',hidden:false,textContent:'',checked:false,disabled:false,dataset:{},style:{},
 classList:{add(){},remove(){}},append(){},replaceChildren(){},setAttribute(){},removeAttribute(){},
 addEventListener(){},focus(){},showModal(){},close(){},closest(){return element();}};return e;}
function load(saved){
 const els=new Map(),store=new Map();
 if(saved)store.set('development-workbench-v2',JSON.stringify(saved));
 const document={getElementById(id){
   if(id==='handoffSchema'||id==='handoffExample')return {textContent:json(id)};
   if(!els.has(id))els.set(id,element());return els.get(id);},
  querySelectorAll(){return [];},createElement(){return element();},documentElement:element()};
 const ctx={document,localStorage:{getItem:k=>store.get(k)??null,setItem:(k,v)=>store.set(k,v)},
  matchMedia:()=>({matches:false,addEventListener(){}}),confirm:()=>true,navigator:{},setTimeout,clearTimeout,
  URL,addEventListener(){},Blob:function(){},getSelection:()=>({removeAllRanges(){},addRange(){}}),console};
 ctx.window=ctx;vm.createContext(ctx);vm.runInContext(code,ctx);
 return {wb:ctx.Workbench,warning:els.get('storageWarning')};
}
const base=JSON.parse(process.argv[2]);
const out=[];
for(const c of base.cases){
 const st={format:'development-workbench-settings/v1',active:'picross',theme:'system',profiles:[{id:'picross',name:'Picross',
  repository:'venomenon328/picross',target:'main',root:c.root||'',merge:c.merge!==false,cleanup:false,
  task:Object.assign({stage:c.stage,template:c.template,handoff:null,branchMode:c.branchMode||'auto',briefs:c.briefs||{},note:null,
   fields:Object.assign({issue:'',pr:'',package:'',executor:'Codex',brief:'',branch:'',head:'',reviewUrl:'',findingIds:'',modules:''},c.fields||{})},c.task||{})}]};
 const {wb,warning}=load(st);
 const s=wb.getState(),t=s.profiles[0].task,r=wb.buildPrompt();
 out.push({name:c.name,template:t.template,stage:t.stage,branchMode:t.branchMode,briefs:t.briefs,
  warning:warning?.hidden===false?warning.textContent:'',text:r.text,errors:r.errors,who:r.who});
}
out.push({templates:load(null).wb.templates.map(t=>t.id)});
process.stdout.write(JSON.stringify(out));
"""

PR = {'pr': '1023'}
REVIEW = 'https://github.com/venomenon328/picross/pull/1023#issuecomment-1'
CASES = [
    {'name': 'spec', 'stage': 'specify', 'template': 'spec', 'fields': {'brief': 'Neue Funktion'}},
    {'name': 'idea', 'stage': 'specify', 'template': 'idea', 'fields': {'brief': 'Idee'}},
    {'name': 'approve', 'stage': 'specify', 'template': 'approve'},
    {'name': 'prepare', 'stage': 'specify', 'template': 'prepare', 'fields': {'issue': '1020'}},
    {'name': 'prepare-decision', 'stage': 'specify', 'template': 'prepare',
     'fields': {'issue': '1020', 'brief': 'Wir nehmen Variante B.'}},
    {'name': 'implement-new', 'stage': 'implement', 'template': 'implement', 'fields': {'issue': '1020'},
     'root': 'E:/Work'},
    {'name': 'implement-pr', 'stage': 'implement', 'template': 'implement', 'fields': {'issue': '1020', **PR}},
    {'name': 'implement-find', 'stage': 'implement', 'template': 'implement', 'branchMode': 'find',
     'fields': {'issue': '1020'}},
    {'name': 'review', 'stage': 'review', 'template': 'review', 'fields': PR},
    {'name': 'review-no-merge', 'stage': 'review', 'template': 'review', 'fields': PR, 'merge': False},
    {'name': 'rereview', 'stage': 'review', 'template': 'review',
     'fields': {**PR, 'reviewUrl': REVIEW, 'findingIds': 'B01'}},
    {'name': 'feedback', 'stage': 'rework', 'template': 'feedback', 'fields': {**PR, 'brief': 'Anders'}},
    {'name': 'fix', 'stage': 'rework', 'template': 'fix',
     'fields': {**PR, 'reviewUrl': REVIEW, 'findingIds': 'B01'}},
    {'name': 'ci-fix', 'stage': 'rework', 'template': 'ci-fix', 'fields': PR},
    {'name': 'accept', 'stage': 'finish', 'template': 'accept', 'fields': {**PR, 'brief': 'Getestet'}},
    {'name': 'merge', 'stage': 'finish', 'template': 'merge', 'fields': PR},
    {'name': 'closeout', 'stage': 'finish', 'template': 'closeout', 'fields': {'issue': '1020'}},
    # Saved state of sheet v2.4.
    {'name': 'legacy-resume', 'stage': 'implement', 'template': 'resume', 'fields': {'issue': '1020'},
     'briefs': {'resume': 'Zwischenstand'}},
    {'name': 'legacy-rereview', 'stage': 'review', 'template': 'rereview',
     'fields': {**PR, 'reviewUrl': REVIEW}},
    {'name': 'legacy-bug', 'stage': 'specify', 'template': 'bug', 'fields': {'brief': 'Absturz'}},
    {'name': 'legacy-prepare-fix', 'stage': 'rework', 'template': 'prepare-fix',
     'fields': {**PR, 'reviewUrl': REVIEW, 'findingIds': 'B01'}},
]


class DevelopmentSheet(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        done = subprocess.run(['node', '-e', PROBE, str(ROOT / SHEET), json.dumps({'cases': CASES})],
                              capture_output=True, text=True, encoding='utf-8')
        if done.returncode:
            raise AssertionError(done.stderr)
        *rows, meta = json.loads(done.stdout)
        cls.rows = {r['name']: r for r in rows}
        cls.templates = meta['templates']

    def test_twelve_templates(self):
        self.assertEqual(['spec', 'idea', 'approve', 'prepare', 'implement', 'review', 'feedback',
                          'fix', 'ci-fix', 'accept', 'merge', 'closeout'], self.templates)

    def test_every_prompt_is_complete_and_lean(self):
        for name, row in self.rows.items():
            with self.subTest(name=name):
                self.assertEqual('', row['warning'])
                self.assertEqual([], row['errors'])
                text = row['text']
                self.assertTrue(text.startswith('Repository: venomenon328/picross · Zielbranch: main.\n'))
                self.assertIn('AGENTS.md', text)
                self.assertTrue(text.endswith('docs/dev-rules/HANDOFF.md mit genau einem vollständigen Ergebnis-JSON ab.'))
                self.assertNotIn('gemäß Workflow', text)
                self.assertNotIn('Pflichtquellen', text)

    def test_authority_is_explicit(self):
        r = self.rows
        for name in ('spec', 'approve', 'prepare', 'prepare-decision'):
            self.assertIn('Nicht implementieren und nicht mergen.', r[name]['text'])
        for name in ('implement-new', 'implement-pr', 'fix', 'ci-fix', 'accept'):
            self.assertIn('Kein Merge.', r[name]['text'])
        self.assertIn('Mergefreigabe', r['review']['text'])
        self.assertIn('Nur Review; keine Korrekturen und kein Merge.', r['review-no-merge']['text'])
        self.assertIn('Nur Beratung', r['idea']['text'])

    def test_variants(self):
        r = self.rows
        self.assertIn('Lege einen neuen Arbeitsbranch von main an.', r['implement-new']['text'])
        self.assertIn('Lokale Codex-Arbeitswurzel: "E:/Work".', r['implement-new']['text'])
        self.assertIn('Setze die laufende Umsetzung', r['implement-pr']['text'])
        self.assertIn('Setze die Arbeit auf dem Branch dieses PR fort.', r['implement-pr']['text'])
        self.assertIn('über das Issue', r['implement-find']['text'])
        self.assertIn('Setze die laufende Umsetzung', r['implement-find']['text'])
        self.assertIn('Reviewe die Nacharbeit in PR #1023 zu den Befunden B01', r['rereview']['text'])
        self.assertIn('Entscheidung:\nWir nehmen Variante B.', r['prepare-decision']['text'])
        self.assertNotIn('Entscheidung:', r['prepare']['text'])
        self.assertEqual('Codex', r['implement-new']['who'])
        self.assertEqual('ChatGPT', r['review']['who'])

    def test_saved_v2_tasks_migrate(self):
        r = self.rows
        self.assertEqual(('implement', 'implement', 'find'),
                         (r['legacy-resume']['template'], r['legacy-resume']['stage'], r['legacy-resume']['branchMode']))
        self.assertEqual({'implement': 'Zwischenstand'}, r['legacy-resume']['briefs'])
        self.assertEqual('review', r['legacy-rereview']['template'])
        self.assertIn('Reviewe die Nacharbeit', r['legacy-rereview']['text'])
        self.assertEqual('spec', r['legacy-bug']['template'])
        self.assertEqual(('fix', 'rework'), (r['legacy-prepare-fix']['template'], r['legacy-prepare-fix']['stage']))

    def test_named_repository_files_exist(self):
        html = (ROOT / SHEET).read_text(encoding='utf-8')
        for path in set(re.findall(r'(?:docs|tools)/[A-Za-z0-9_./-]+\.(?:md|json|py)', html)):
            with self.subTest(path=path):
                self.assertTrue((ROOT / path).is_file(), path)


if __name__ == '__main__':
    unittest.main()
