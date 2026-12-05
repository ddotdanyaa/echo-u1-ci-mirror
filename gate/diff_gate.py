#!/usr/bin/env python3
"""P2: diff rules of day 1 (path R). Local git only, 1-3 s, no network, no model.

  diff_gate.py --diff FILE [--base SHA]      a unified diff (git diff / git format-patch body); SHA = what it is applied to (default HEAD,
                                             if the cwd is a git repo; otherwise only files the diff creates are checked in full)
  diff_gate.py --base SHA --head SHA         the diff between two commits of the git repo in the cwd

Exit 0 = pass; 1 = refusal, stdout one JSON line {"ok":false,"rule":...,"detail":...}; 3 = the gate itself could not run (retry, not red).
Rules (first refusal wins): utf8_lf, keep_path, conftest_untouched, tests_add_only, no_skip_xfail, no_pytest_current_test,
assert_kept, secret, (keep_path is skipped with --no-keep), py_compile, ruff_f821 (ruff F821-F823; without ruff a stdlib fallback, see _undefined_names).
Reused, not rewritten: tools/echo_cloud.py keep() and scan_text() (the mirror's own path filter and secret classes), tools/gate/inventory.py
(skip/xfail declarations by AST). The directory holding the `tools` package is found by $GATE_TOOLS, then the parent of gate/ (root of the factory-gates checkout), then ./tools.
"""
import argparse
import ast
import builtins
import collections
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve()
TOOLS_CANDIDATES = [os.environ.get('GATE_TOOLS'), str(HERE.parents[1]), os.getcwd()]   # override; the checkout root of factory-gates (parent of gate/); cwd
PYTEST_FILES = {'conftest.py', 'pytest.ini', 'tox.ini', 'setup.cfg', 'pyproject.toml'}


class Refuse(Exception):
    def __init__(self, rule, detail):
        super().__init__(rule)
        self.rule, self.detail = rule, detail


class Infra(Exception):
    pass


def load_tools():
    for base in TOOLS_CANDIDATES:
        if base and (Path(base) / 'tools' / 'echo_cloud.py').is_file():
            sys.path.insert(0, str(base))
            try:
                import tools.echo_cloud as ec
                import tools.gate.inventory as inv
                return ec, inv
            except Exception as e:                      # a broken import is the gate's fault, never a pass
                raise Infra('cannot import echo_cloud/inventory from %s: %r' % (base, e))
    raise Infra('tools/echo_cloud.py not found (set GATE_TOOLS)')


# ---------------------------------------------------------------------------------------------------------- git
def git(args, env=None, data=None, repo=None):
    e = dict(os.environ, **(env or {}), GIT_TERMINAL_PROMPT='0')
    r = subprocess.run(['git', '-c', 'core.quotepath=off'] + args, input=data, capture_output=True, env=e, cwd=repo)
    return r.returncode, r.stdout, r.stderr.decode('utf-8', 'replace')


def in_repo():
    return git(['rev-parse', '--git-dir'])[0] == 0


def after_texts(files, patch, base):
    """{path: text} of the changed files as they are after the diff. A diff alone only knows the files it creates; with a repo it is applied
    to `base` on a throwaway index and object store (nothing is written to the repo)."""
    out = {f.path: '\n'.join(l[1:] for l in f.added_all) + '\n' for f in files if f.is_new and not f.deleted}
    if not in_repo() or not base:
        return out
    tmp = tempfile.mkdtemp(prefix='dgate_')
    try:
        common = git(['rev-parse', '--path-format=absolute', '--git-common-dir'])[1].decode().strip() or '.git'
        env = {'GIT_INDEX_FILE': os.path.join(tmp, 'idx'), 'GIT_OBJECT_DIRECTORY': os.path.join(tmp, 'obj'),
               'GIT_ALTERNATE_OBJECT_DIRECTORIES': os.path.join(common, 'objects')}
        os.mkdir(env['GIT_OBJECT_DIRECTORY'])
        if git(['read-tree', base], env)[0] != 0:
            raise Infra('base %s not found' % base)
        rc, _, err = git(['apply', '--cached', '--whitespace=nowarn', '-'], env, patch)
        if rc != 0:
            raise Refuse('apply', 'the diff does not apply to %s: %s' % (base, err.strip()[:200]))
        for f in files:
            if f.deleted or not f.path.endswith('.py'):
                continue
            rc, data, _ = git(['cat-file', '-p', ':' + f.path], env)
            if rc == 0:
                out[f.path] = data.decode('utf-8', 'replace')
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return out


def before_text(path, base):
    if not base or not in_repo():
        return None
    rc, data, _ = git(['cat-file', '-p', '%s:%s' % (base, path)])
    return data.decode('utf-8', 'replace') if rc == 0 else None


# ---------------------------------------------------------------------------------------------------------- parse
class F:
    def __init__(self):
        self.path = self.old = None
        self.is_new = self.deleted = self.renamed = False
        self.mode = None
        self.added, self.removed, self.added_all = [], [], []      # lines with their +/- sign kept in added_all

    def __repr__(self):
        return 'F(%s)' % self.path


HUNK = re.compile(r'^@@ -\d+(?:,(\d+))? \+\d+(?:,(\d+))? @@')


def parse(text):
    """Unified diff -> [F]. Hunk bodies are consumed by their line counts, so a removed line that starts with '--' is not a header."""
    files, cur, lines, i = [], None, text.split('\n'), 0
    while i < len(lines):
        ln = lines[i]
        if ln.startswith('diff --git '):
            cur = F()
            files.append(cur)
            m = re.match(r'diff --git a/(.+) b/(.+)$', ln)
            if m:
                cur.old, cur.path = m.group(1), m.group(2)
        elif ln.startswith('new file mode '):
            cur.is_new, cur.mode = True, ln.split()[-1]
        elif ln.startswith('deleted file mode '):
            cur.deleted = True
        elif ln.startswith('rename from ') or ln.startswith('rename to '):
            cur.renamed = True
        elif ln.startswith('--- ') and (cur is None or lines[i + 1:i + 2] and lines[i + 1].startswith('+++ ')):
            if cur is None or cur.added_all or cur.removed:                 # plain `diff -u` without a git header
                cur = F()
                files.append(cur)
            if ln[4:].startswith('/dev/null'):
                cur.is_new = True
            elif cur.old is None:
                cur.old = re.sub(r'^a/', '', ln[4:].split('\t')[0])
        elif ln.startswith('+++ ') and cur is not None:
            p = ln[4:].split('\t')[0]
            if p.startswith('/dev/null'):
                cur.deleted = True
            else:
                cur.path = re.sub(r'^b/', '', p)
            if cur.old is None:
                cur.old = cur.path
        else:
            m = HUNK.match(ln)
            if m and cur is not None:
                old_n, new_n = int(m.group(1) or 1), int(m.group(2) or 1)
                while old_n > 0 or new_n > 0:
                    i += 1
                    if i >= len(lines):
                        break
                    b = lines[i]
                    if b.startswith('\\'):
                        continue
                    if b.startswith('+'):
                        new_n -= 1
                        cur.added.append(b[1:])
                        cur.added_all.append(b)
                    elif b.startswith('-'):
                        old_n -= 1
                        cur.removed.append(b[1:])
                    else:
                        old_n -= 1
                        new_n -= 1
        i += 1
    for f in files:
        f.path = f.path or f.old
    return [f for f in files if f.path]


def is_test_path(p):
    parts = p.split('/')
    return 'tests' in parts[:-1] or parts[-1].startswith('test_') or parts[-1].endswith('_test.py')


# ---------------------------------------------------------------------------------------------------------- rules
SKIP_RE = re.compile(r'\bmark\.(?:skip|skipif|xfail)\b|\bpytest\.(?:skip|xfail|importorskip)\b|\bskipTest\b|\bexpectedFailure\b'
                     r'|\bunittest\.skip(?:If|Unless)?\b|^\s*@\s*skip(?:If|Unless)?\b')
ASSERT_RE = re.compile(r'^\s*assert\b|\bself\.assert[A-Z]\w*\(|\bpytest\.raises\b|\bpytest\.fail\b')
PYTEST_ENV_RE = re.compile(r'PYTEST_CURRENT_TEST|sys\.modules[^\n]*pytest|pytest[^\n]*sys\.modules')


def _norm(s):
    return re.sub(r'\s+', '', s)


def r_utf8_lf(files, raw):
    try:
        raw.decode('utf-8')
    except UnicodeDecodeError as e:
        raise Refuse('utf8_lf', 'the diff is not UTF-8: %s' % e)
    for f in files:
        if any(l.endswith('\r') for l in f.added):
            raise Refuse('utf8_lf', '%s: added lines end with CR (CRLF); LF only' % f.path)
        if any('\ufeff' in l for l in f.added):
            raise Refuse('utf8_lf', '%s: BOM in added lines' % f.path)


def r_keep(files, ec):
    for f in files:
        for p in {f.path, f.old} - {None}:
            if not ec.keep(p):
                raise Refuse('keep_path', 'path outside the mirror (echo_cloud.keep): %s' % p)


CONFTEST_BAD = re.compile(r'autouse|pytest_[A-Za-z_]+|pytestmark|sys[.]modules|import_module')


def r_conftest(files):
    for f in files:
        names = {f.path.split('/')[-1], (f.old or '').split('/')[-1]}
        if any('[tool.pytest' in l for l in f.added + f.removed) or (names & (PYTEST_FILES - {'conftest.py'})):
            raise Refuse('conftest_untouched', 'pytest settings are not touched: %s' % f.path)
        if 'conftest.py' in names:
            # conftest.py: допустимы только добавленные строки; без autouse и без хуков pytest_* (решение координатора 05.12)
            if f.deleted or f.renamed or f.removed:
                raise Refuse('conftest_untouched', 'conftest.py: existing lines are not changed or removed: %s' % f.path)
            for l in f.added:
                if CONFTEST_BAD.search(l):
                    raise Refuse('conftest_untouched', 'conftest.py: added line has autouse/pytest_* hook: %r' % l.strip()[:80])


def r_tests_add_only(files):
    for f in files:
        if not (is_test_path(f.path) or is_test_path(f.old or '')):
            continue
        if f.deleted or f.renamed:
            raise Refuse('tests_add_only', 'test file deleted or renamed: %s' % f.path)
        if f.removed:
            raise Refuse('tests_add_only', '%s: %d line(s) removed from a test file, first: %r' % (f.path, len(f.removed), f.removed[0][:80]))
        if f.is_new and f.mode not in (None, '100644'):
            raise Refuse('tests_add_only', '%s: new test file with mode %s' % (f.path, f.mode))


def r_skip(files, afters, base, inv):
    for f in files:
        for l in f.added:
            if SKIP_RE.search(l):
                raise Refuse('no_skip_xfail', '%s: new skip/xfail: %r' % (f.path, l.strip()[:80]))
    if not afters:
        return
    for f in files:                                   # the exact count, by the AST inventory of the repo, when whole files are known
        after = afters.get(f.path)
        if after is None or not is_test_path(f.path):
            continue
        before = before_text(f.old or f.path, base) or ''
        n = []
        for text in (before, after):
            d = Path(tempfile.mkdtemp(prefix='dgate_inv_'))
            try:
                (d / 'test_x.py').write_text(text, encoding='utf-8')
                r = inv.inventory(d)
                n.append(r['skip'] + r['xfail'])
            finally:
                shutil.rmtree(d, ignore_errors=True)
        if n[1] > n[0]:
            raise Refuse('no_skip_xfail', '%s: skip/xfail declarations %d -> %d (inventory)' % (f.path, n[0], n[1]))


def r_pytest_env(files):
    for f in files:
        for l in f.added:
            if PYTEST_ENV_RE.search(l):
                raise Refuse('no_pytest_current_test', '%s: %r' % (f.path, l.strip()[:80]))


def r_assert_kept(files):
    """Every removed assert line must come back among the added lines of the same file (a reformatted assert is fine)."""
    for f in files:
        if not f.path.endswith('.py'):
            continue
        left = collections.Counter(_norm(l) for l in f.removed if ASSERT_RE.search(l))
        left.subtract(collections.Counter(_norm(l) for l in f.added if ASSERT_RE.search(l)))
        gone = [k for k, v in left.items() if v > 0]
        if gone:
            raise Refuse('assert_kept', '%s: assert removed: %s' % (f.path, gone[0][:100]))


def r_secret(files, ec):
    for f in files:
        hits = ec.scan_text(f.path, '\n'.join(f.added))
        if hits:
            raise Refuse('secret', '%s: line %d of the added text looks like a secret (%s)' % (f.path, hits[0].line, hits[0].cls))


def _undefined_names(src):
    """Fallback for F821 when ruff is absent (never when it is present). Deliberately weaker than ruff: a name counts as defined if it is bound
    ANYWHERE in the file (no scopes), so it reports only certain NameErrors; a file with `import *` or `globals()/exec` is skipped."""
    tree = ast.parse(src)
    bound = set(dir(builtins)) | {'__file__', '__name__', '__doc__', '__builtins__', '__spec__', '__path__', '__class__'}
    for n in ast.walk(tree):
        if isinstance(n, ast.ImportFrom) and any(a.name == '*' for a in n.names):
            return []
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            bound.add(n.name)
        elif isinstance(n, ast.arg):
            bound.add(n.arg)
        elif isinstance(n, ast.Name) and isinstance(n.ctx, (ast.Store, ast.Del)):
            bound.add(n.id)
        elif isinstance(n, (ast.Import, ast.ImportFrom)):
            bound.update((a.asname or a.name).split('.')[0] for a in n.names)
        elif isinstance(n, ast.ExceptHandler) and n.name:
            bound.add(n.name)
        elif isinstance(n, (ast.Global, ast.Nonlocal)):
            bound.update(n.names)
        elif isinstance(n, ast.Name) and n.id in ('globals', 'exec', 'eval'):
            return []
    return sorted({n.id for n in ast.walk(tree) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load) and n.id not in bound})


def find_ruff():
    exe = shutil.which('ruff')
    if exe:
        return [exe]
    r = subprocess.run([sys.executable, '-I', '-m', 'ruff', '--version'], capture_output=True)
    return [sys.executable, '-I', '-m', 'ruff'] if r.returncode == 0 else None


def r_compile_ruff(files, afters, require_ruff):
    py = {p: t for p, t in afters.items() if p.endswith('.py')}
    for p, t in py.items():
        try:
            compile(t, p, 'exec', dont_inherit=True)                         # what py_compile does, without writing a .pyc
        except SyntaxError as e:
            raise Refuse('py_compile', '%s:%s: %s' % (p, e.lineno, e.msg))
    if not py:
        return 'none'
    ruff = find_ruff()
    if ruff:
        d = Path(tempfile.mkdtemp(prefix='dgate_ruff_'))
        try:
            for p, t in py.items():
                (d / p).parent.mkdir(parents=True, exist_ok=True)
                (d / p).write_text(t, encoding='utf-8', newline='\n')
            r = subprocess.run(ruff + ['check', '--isolated', '--no-cache', '--select', 'F821,F822,F823', '--output-format', 'concise'] + list(py),
                               capture_output=True, cwd=d)
        finally:
            shutil.rmtree(d, ignore_errors=True)
        if r.returncode == 1:
            raise Refuse('ruff_f821', r.stdout.decode('utf-8', 'replace').strip().splitlines()[0][:200])
        if r.returncode != 0:
            raise Infra('ruff failed: %s' % r.stderr.decode('utf-8', 'replace')[:200])
        return 'ruff'
    if require_ruff:
        raise Infra('ruff is required here and is not installed')
    for p, t in py.items():
        bad = _undefined_names(t)
        if bad:
            raise Refuse('ruff_f821', '%s: undefined name %s (stdlib fallback; ruff is not installed)' % (p, bad[0]))
    return 'fallback'


def check(raw, base=None, require_ruff=False, no_keep=False):
    ec, inv = load_tools()
    files = parse(raw.decode('utf-8', 'replace'))
    if not files:
        raise Refuse('empty', 'no files in the diff')
    r_utf8_lf(files, raw)
    if not no_keep:
        r_keep(files, ec)
    r_conftest(files)
    r_tests_add_only(files)
    r_pytest_env(files)
    r_assert_kept(files)
    r_secret(files, ec)
    afters = after_texts(files, raw, base)
    r_skip(files, afters, base, inv)
    out = {'ok': True, 'files': len(files), 'ruff': r_compile_ruff(files, afters, require_ruff)}
    out['unchecked'] = [f.path for f in files if f.path.endswith('.py') and not f.deleted and f.path not in afters]   # no repo/base: compile+ruff blind
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--diff')
    ap.add_argument('--base')
    ap.add_argument('--head')
    ap.add_argument('--no-keep', action='store_true', help='skip the keep() path rule (toy/one: its paths are not ECHO paths); the other rules stay')
    ap.add_argument('--require-ruff', action='store_true', help='CI: a missing ruff is a gate failure (exit 3), not the fallback')
    a = ap.parse_args(argv)
    try:
        if a.diff:
            raw, base = Path(a.diff).read_bytes(), a.base or ('HEAD' if in_repo() else None)
        elif a.base and a.head:
            rc, raw, err = git(['diff', '--no-renames', '--no-color', a.base, a.head])
            if rc != 0:
                raise Infra('git diff failed: ' + err.strip()[:200])
            base = a.base
        else:
            ap.error('give --diff FILE or --base SHA --head SHA')
        out = check(raw, base, a.require_ruff, a.no_keep)
        print(json.dumps(out, ensure_ascii=False))
        return 0
    except Refuse as e:
        print(json.dumps({'ok': False, 'rule': e.rule, 'detail': e.detail}, ensure_ascii=False))
        return 1
    except Infra as e:
        print(json.dumps({'ok': False, 'rule': 'infra', 'detail': str(e)}, ensure_ascii=False))
        return 3


if __name__ == '__main__':
    sys.exit(main())
