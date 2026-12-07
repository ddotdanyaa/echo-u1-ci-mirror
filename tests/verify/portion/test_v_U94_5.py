"""V4 U94.5 (backlog 1741), M5 «one writer of the timers»: the writer exists and cm_timers writes only through it. The lock is a count over the AST of echo_sync: an assignment to ``repeat_at`` (``self.repeat_at = ...``) is allowed only inside the method ``_arm``
of cm_timers.py; the descriptor line of the class (``repeat_at = Stamped(...)``) is no write. Not run on the laptop. A red test is a defect card for the family T (timers)."""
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

def test_the_writer_arm_exists_in_cm_timers_and_is_the_only_write_there():
    outside = [(line, func) for line, func in writes('cm_timers.py') if func != '_arm']
    assert any(func == '_arm' for _, func in writes('cm_timers.py')), 'cm_timers.py must hold the method _arm that writes repeat_at'
    assert outside == [], ('writes of repeat_at outside _arm in cm_timers.py', outside)


def test_arm_sets_and_clears_the_slot(tmp_path):
    from echo_sync.controlled_media import ControlledMedia
    c = ControlledMedia(tmp_path / 's.db', session_id='s', settings={'words_per_portion': 3})
    c._arm(12.0)
    assert c.repeat_at == 12.0
    c._arm(None)
    assert c.repeat_at is None
