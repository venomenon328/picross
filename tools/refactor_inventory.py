"""REFACTOR-0 (#1018): build the code and doc reference inventory.

Stdlib only. Reads the tracked tree via ``git ls-files`` and writes
``docs/refactor/{code-inventory,doc-inventory,route-costs}.tsv``. ``--json``
additionally writes the full edge data (who references which file).

The classification is heuristic and only answers "who refers to this file".
Every signal stays in the JSON, so later phases can check a verdict.
"""
from __future__ import annotations

import argparse
import ast
from collections import defaultdict, deque
import json
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parent.parent

CODE_EXT = {'.py', '.gd', '.js', '.mjs', '.cjs', '.cs', '.sh', '.ps1', '.cmd',
            '.tscn', '.tres', '.gdshader', '.html', '.css', '.sql'}
TEXT_EXT = CODE_EXT | {'.md', '.yml', '.yaml', '.json', '.cfg', '.godot',
                       '.txt', '.toml', '.in', '.import', '.svg', ''}
GAME = 'game/'
PY_BASES = ('', 'tools/', 'tests/puzzle_production/', 'server/save_sync/',
            'server/plan_web/')
PATH_TOKEN = re.compile(
    r'(?:res://)?[A-Za-z0-9_./-]*[A-Za-z0-9_-]+'
    r'\.(?:py|gd|js|mjs|cjs|cs|sh|ps1|cmd|tscn|tres|gdshader|html|css|sql|md)\b')
DOTTED = re.compile(r'\b(?:tools|server|tests)(?:\.[A-Za-z_][A-Za-z0-9_]*)+')
JS_SPEC = re.compile(r'''(?:require\(|import\(|from\s+)['"](\.{1,2}/[^'"]+)['"]''')
GD_IDENT = re.compile(r'\b[A-Z][A-Za-z0-9_]*\b')
CLASS_NAME = re.compile(r'^class_name\s+([A-Za-z_][A-Za-z0-9_]*)', re.M)
MD_LINK = re.compile(r'\]\(([^)\s]+)\)')
HEADING = re.compile(r'^(#{1,6})\s+(.*?)\s*#*\s*$', re.M)
# Function-named one-off artefacts (delivery proofs, probes, captures, studies).
ONE_OFF = re.compile(
    r'(?:_delivery|_evidence|_probe|_verify|_capture|_measurements)\.(?:py|gd)$'
    r'|(?:^|/)(?:study|full_view_study|evidence)/')
# Named after a work package ID (e.g. vs2_, zs1_, hs186_); only a signal.
PKG_NAMED = re.compile(r'(?:^|/)(?:test_)?(?:[a-z]{1,4}\d+[a-z]?|ci2|ea|hn|at|kk|kat\d)_')
RUN_MODULE = re.compile(r'-m\s+([A-Za-z_][\w.]*)')


def git_files() -> list[str]:
    out = subprocess.run(['git', 'ls-files', '-z'], cwd=ROOT, check=True,
                         capture_output=True).stdout
    return sorted(p for p in out.decode('utf-8').split('\0') if p)


def read_text(path: str) -> str | None:
    if PurePosixPath(path).suffix.lower() not in TEXT_EXT:
        return None
    try:
        return (ROOT / path).read_text(encoding='utf-8')
    except (UnicodeDecodeError, OSError):
        return None


def source_kind(path: str) -> str:
    p = PurePosixPath(path)
    if path.startswith('.github/workflows/'):
        return 'workflow'
    if p.suffix == '.md' or path.startswith('docs/'):
        return 'doc'
    if is_test(path):
        return 'test'
    if p.suffix in CODE_EXT:
        return 'code'
    return 'config'


def is_test(path: str) -> bool:
    p = PurePosixPath(path)
    return (p.name.startswith('test_') or p.stem.endswith('_test')
            or path.startswith(('tests/', 'game/tests/', 'tools/web_tests/'))
            or 'fixture' in p.name)


class Index:
    def __init__(self, files: list[str]):
        self.files = set(files)
        self.by_base: dict[str, list[str]] = defaultdict(list)
        for f in files:
            self.by_base[PurePosixPath(f).name].append(f)

    def path(self, token: str, origin: str) -> str | None:
        if token.startswith('res://'):
            smoke = 'tools/p1_preflight_smoke/'
            base = smoke if origin.startswith(smoke) else GAME
            cand = base + token[6:]
            return cand if cand in self.files else None
        token = token.lstrip('./') if token.startswith('./') else token
        here = PurePosixPath(origin).parent
        for cand in (token, str(here / token), _norm(here / token)):
            if cand in self.files:
                return cand
        hits = self.by_base.get(PurePosixPath(token).name, [])
        if '/' not in token and len(hits) == 1:
            return hits[0]
        if '/' in token:
            tail = [h for h in hits if h.endswith('/' + token) or h == token]
            if len(tail) == 1:
                return tail[0]
        return None

    def module(self, name: str, origin: str) -> list[str]:
        parts = name.split('.')
        out = []
        here = str(PurePosixPath(origin).parent) + '/'
        for base in (here, *PY_BASES):
            for n in range(len(parts), 0, -1):
                stem = base + '/'.join(parts[:n])
                for cand in (stem + '.py', stem + '/__init__.py', stem + '/__main__.py'):
                    if cand in self.files:
                        out.append(cand)
                if out:
                    return out
        return out


def _norm(p: PurePosixPath) -> str:
    parts: list[str] = []
    for part in p.parts:
        if part == '..':
            if parts:
                parts.pop()
        elif part != '.':
            parts.append(part)
    return '/'.join(parts)


def py_imports(text: str, origin: str, idx: Index) -> set[str]:
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return set()
    out: set[str] = set()
    pkg = PurePosixPath(origin).parent
    for node in ast.walk(tree):
        names: list[str] = []
        if isinstance(node, ast.Import):
            names = [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                base = pkg
                for _ in range(node.level - 1):
                    base = base.parent
                mod = str(base).replace('/', '.')
                if node.module:
                    mod += '.' + node.module
            else:
                mod = node.module or ''
            names = [mod] + [f'{mod}.{a.name}' for a in node.names]
        elif (isinstance(node, ast.Call) and node.args
              and isinstance(node.args[0], ast.Constant)
              and isinstance(node.args[0].value, str)
              and getattr(node.func, 'attr', getattr(node.func, 'id', '')) in
              {'import_module', '__import__', 'run_module'}):
            names = [node.args[0].value]
        for name in names:
            out.update(idx.module(name, origin))
    out.discard(origin)
    return out


def text_refs(text: str, origin: str, idx: Index) -> set[str]:
    out: set[str] = set()
    for tok in PATH_TOKEN.findall(text):
        hit = idx.path(tok, origin)
        if hit:
            out.add(hit)
    for tok in DOTTED.findall(text) + RUN_MODULE.findall(text):
        out.update(idx.module(tok, origin))
    for spec in JS_SPEC.findall(text):
        for ext in ('', '.js', '.mjs', '.cjs', '/index.js'):
            hit = idx.path(spec + ext, origin)
            if hit:
                out.add(hit)
                break
    out.discard(origin)
    return out


def slug(heading: str) -> str:
    s = re.sub(r'[`*_~\[\]()]', '', heading.strip().lower())
    s = re.sub(r'[^\w\- ]', '', s, flags=re.UNICODE)
    return s.replace(' ', '-')


def build(files: list[str]) -> dict:
    idx = Index(files)
    texts = {f: t for f in files if (t := read_text(f)) is not None}
    edges: dict[str, dict[str, set[str]]] = defaultdict(lambda: defaultdict(set))
    class_names: dict[str, str] = {}
    for f, t in texts.items():
        if f.endswith('.gd'):
            for m in CLASS_NAME.findall(t):
                class_names[m] = f
    for f, t in texts.items():
        kind = source_kind(f)
        refs = text_refs(t, f, idx)
        if f.endswith('.py'):
            refs |= py_imports(t, f, idx)
        if f.endswith('.gd'):
            for ident in set(GD_IDENT.findall(t)):
                tgt = class_names.get(ident)
                if tgt and tgt != f:
                    refs.add(tgt)
        for r in refs:
            edges[r][kind].add(f)

    code = [f for f in files if PurePosixPath(f).suffix in CODE_EXT
            and not f.startswith('docs/')]
    out_edges: dict[str, set[str]] = defaultdict(set)
    for tgt, by_kind in edges.items():
        for kind, srcs in by_kind.items():
            if kind in {'code', 'test', 'config'}:
                for s in srcs:
                    out_edges[s].add(tgt)

    roots = {f for f in code if edges[f].get('workflow') or edges[f].get('config')}
    roots |= {f for f in files if f.endswith(('project.godot', 'export_presets.cfg', 'Dockerfile'))}
    prod_reach = reach(roots, out_edges, skip_tests=True)
    test_roots = {f for f in code if is_test(f)}
    test_reach = reach(test_roots, out_edges, skip_tests=False)

    rows = []
    for f in code:
        ins = edges.get(f, {})
        n = {k: len(v) for k, v in ins.items()}
        text = texts.get(f, '')
        has_main = (f.endswith('__main__.py') or "__name__ == '__main__'" in text
                    or '__name__ == "__main__"' in text)
        non_doc = any(n.get(k) for k in ('code', 'test', 'config', 'workflow'))
        if ONE_OFF.search(f):
            cls = 'one-off'
        elif is_test(f):
            cls = 'test'
        elif f in roots:
            cls = 'entry'
        elif f in prod_reach:
            cls = 'product' if f.startswith(('game/', 'server/')) else 'shared-lib'
        elif f in test_reach:
            cls = 'test-only'
        elif has_main and n.get('doc'):
            cls = 'doc-cli'
        elif not non_doc and not n.get('doc') and f.endswith(('.py', '.gd')):
            cls = 'unreferenced'
        else:
            cls = 'unknown'
        rows.append({
            'path': f, 'class': cls, 'lines': text.count('\n') if text else 0,
            'pkg_named': bool(PKG_NAMED.search(f)), 'has_main': has_main,
            'in': {k: sorted(v) for k, v in sorted(ins.items())},
            'out': sorted(out_edges.get(f, ())),
        })

    docs = doc_inventory(files, texts, edges)
    return {'code': rows, 'docs': docs, 'routes': route_costs(texts)}


def reach(roots: set[str], out_edges: dict[str, set[str]], skip_tests: bool) -> set[str]:
    seen = set(roots)
    queue = deque(roots)
    while queue:
        cur = queue.popleft()
        for nxt in out_edges.get(cur, ()):
            if nxt in seen or (skip_tests and is_test(nxt)):
                continue
            seen.add(nxt)
            queue.append(nxt)
    return seen


def doc_inventory(files: list[str], texts: dict[str, str], edges) -> list[dict]:
    mds = [f for f in files if f.endswith('.md')]
    fileset = set(files)
    anchors = {f: {slug(h) for _, h in HEADING.findall(texts.get(f, ''))} for f in mds}
    broken: dict[str, list[str]] = defaultdict(list)
    md_in: dict[str, set[str]] = defaultdict(set)
    for f in mds:
        here = PurePosixPath(f).parent
        for link in MD_LINK.findall(texts.get(f, '')):
            if re.match(r'[a-z]+:', link):
                continue
            target, _, anchor = unquote(link).partition('#')
            tgt = _norm(here / target) if target else f
            if tgt in anchors:
                md_in[tgt].add(f)
                if anchor and anchor.lower() not in anchors[tgt]:
                    broken[f].append(link)
            elif target and tgt not in fileset and not any(
                    x.startswith(tgt.rstrip('/') + '/') for x in fileset):
                broken[f].append(link)
    rows = []
    for f in mds:
        t = texts.get(f, '')
        ins = edges.get(f, {})
        rows.append({
            'path': f, 'chars': len(t), 'tokens_est': round(len(t) / 3.5),
            'in_docs': len(md_in.get(f, ())),
            'in_code': sorted(ins.get('code', set()) | ins.get('test', set())
                              | ins.get('workflow', set()) | ins.get('config', set())),
            'broken_links': broken.get(f, []),
        })
    return rows


# Since #1020 the CI doc is read only for implementation and review.
DEV_ENTRY = ('AGENTS.md', 'docs/dev-rules/WORKFLOW.md', 'docs/PROJECT_PROFILE.md')
# Since #1054 production reads the shared card plus the phase card and image norm.
PROD_ENTRY = ('AGENTS.md', 'docs/production/cards/GEMEINSAM.md')
TABLE_RULE = re.compile(r'^\|\s*-')


def section_rows(text: str, heading: str) -> list[str]:
    """Body rows of the first table after the heading that starts with ``heading``."""
    start = next((m.end() for m in HEADING.finditer(text)
                  if m.group(2).startswith(heading)), None)
    if start is None:
        return []
    rows: list[str] = []
    seen_table = False
    for line in text[start:].splitlines():
        if line.startswith('|'):
            seen_table = True
            if not TABLE_RULE.match(line):
                rows.append(line)
        elif seen_table:
            break
    return rows[1:]


def route_costs(texts: dict[str, str]) -> list[dict]:
    """Estimated mandatory-reading cost per documented task route."""
    def cost(paths) -> int:
        return sum(round(len(texts.get(p, '')) / 3.5) for p in set(paths))

    def links(cell: str, origin: str) -> list[str]:
        out = []
        for link in MD_LINK.findall(cell):
            target = unquote(link).partition('#')[0]
            if target.endswith('.md') and not re.match(r'[a-z]+:', target):
                out.append(_norm(PurePosixPath(origin).parent / target))
        return out

    def route(name: str, entry: tuple[str, ...], extra: list[str]) -> dict:
        docs = list(dict.fromkeys(entry + tuple(extra)))
        return {'route': name, 'docs': docs, 'tokens_est': cost(docs)}

    routes = [route('dev:entry', DEV_ENTRY, [])]
    prof = 'docs/PROJECT_PROFILE.md'
    for row in section_rows(texts.get(prof, ''), 'Source routing for development'):
        cells = [c.strip() for c in row.strip('|').split('|')]
        routes.append(route('dev:' + cells[0][:70], DEV_ENTRY, links(cells[-1], prof)))
    auth = 'docs/production/authoring/PUZZLE_AUTHORING.md'
    routes.append(route('prod:entry', PROD_ENTRY, []))
    for row in section_rows(texts.get(auth, ''), '1.1'):
        cells = [c.strip() for c in row.strip('|').split('|')]
        # Card and image norm columns; the reference column is read only on triggers.
        routes.append(route('prod:' + cells[0][:70], PROD_ENTRY,
                            links(' '.join(cells[1:3]), auth)))
    return routes


def write(data: dict, out: Path, json_path: Path | None) -> None:
    out.mkdir(parents=True, exist_ok=True)
    if json_path:
        json_path.write_text(
            json.dumps(data, ensure_ascii=False, indent=1, sort_keys=True) + '\n',
            encoding='utf-8', newline='\n')
    lines = ['path\tclass\tpkg_named\tlines\tin_workflow\tin_config\tin_code\tin_test\tin_doc']
    for r in data['code']:
        i = r['in']
        lines.append('\t'.join([r['path'], r['class'], 'y' if r['pkg_named'] else '',
                                str(r['lines'])] +
                               [str(len(i.get(k, []))) for k in
                                ('workflow', 'config', 'code', 'test', 'doc')]))
    (out / 'code-inventory.tsv').write_text('\n'.join(lines) + '\n', encoding='utf-8', newline='\n')
    lines = ['path\tchars\ttokens_est\tin_docs\tin_code\tbroken_links']
    for r in data['docs']:
        lines.append('\t'.join([r['path'], str(r['chars']), str(r['tokens_est']),
                                str(r['in_docs']), str(len(r['in_code'])),
                                str(len(r['broken_links']))]))
    (out / 'doc-inventory.tsv').write_text('\n'.join(lines) + '\n', encoding='utf-8', newline='\n')
    lines = ['route\ttokens_est\tdocs']
    for r in data['routes']:
        lines.append(f"{r['route']}\t{r['tokens_est']}\t{len(r['docs'])}")
    (out / 'route-costs.tsv').write_text('\n'.join(lines) + '\n', encoding='utf-8', newline='\n')


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--out', type=Path, default=ROOT / 'docs' / 'refactor')
    ap.add_argument('--json', type=Path, default=None,
                    help='also write the full edge data (untracked, ~0.5 MB)')
    args = ap.parse_args(argv)
    data = build(git_files())
    write(data, args.out, args.json)
    counts: dict[str, int] = defaultdict(int)
    for r in data['code']:
        counts[r['class']] += 1
    print(json.dumps(dict(sorted(counts.items()))), file=sys.stdout)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
