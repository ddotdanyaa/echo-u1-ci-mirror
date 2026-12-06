"""V4 U94.5 (backlog 1741), M5 «one writer of the timers»: the whole of echo_sync: one writer, total (the acceptance of the row). The lock is a count over the AST of echo_sync: an assignment to ``repeat_at`` (``self.repeat_at = ...``) is allowed only inside the method ``_arm``
of cm_timers.py; the descriptor line of the class (``repeat_at = Stamped(...)``) is no write. This file is red until the four before it are green; it needs no card of its own. Not run on the laptop. A red test is a defect card for the family T (timers)."""
import ast
from pathlib import Path

import echo_sync

HOME = Path(echo_sync.__file__).parent


def writes(name):
    """[(line, enclosing function)] of every assignment to an attribute ``repeat_at`` in echo_sync/<name>."""
    tree = ast.parse((HOME / name).read_text(encoding='utf-8'))
    found = []

    def walk(node, func):
        for child in ast.iter_child_nodes(node):
            inner = child.name if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)) else func
            if isinstance(child, (ast.Assign, ast.AnnAssign, ast.AugAssign)):
                targets = child.targets if isinstance(child, ast.Assign) else [child.target]
                flat = [t for target in targets for t in (target.elts if isinstance(target, ast.Tuple) else [target])]
                found.extend((child.lineno, func) for t in flat if isinstance(t, ast.Attribute) and t.attr == 'repeat_at')
            walk(child, inner)
    walk(tree, None)
    return found

def test_no_module_of_echo_sync_writes_repeat_at_outside_arm():
    bad = {}
    for path in sorted(HOME.glob('*.py')):
        outside = [(line, func) for line, func in writes(path.name) if func != '_arm']
        if outside:
            bad[path.name] = outside
    assert bad == {}, bad
