"""old_tests (06.12): the card names old tests it may rewrite/delete; any other change of an existing test outside tests/verify is refused."""
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parent))
os.environ.setdefault('GATE_TOOLS', str(HERE.parents[1]))
import diff_gate as dg  # noqa: E402


def mod(path, old='    assert f() == 1\n', new='    assert f() == 2\n'):
    return ('diff --git a/%s b/%s\n--- a/%s\n+++ b/%s\n@@ -1,3 +1,3 @@\n def test_a():\n-%s+%s     pass\n' % (path, path, path, path, old, new)).replace('     pass', ' pass')


def delete(path):
    return 'diff --git a/%s b/%s\ndeleted file mode 100644\n--- a/%s\n+++ /dev/null\n@@ -1,2 +0,0 @@\n-def test_a():\n-    assert 1\n' % (path, path, path)


def run(diff, old=()):
    try:
        dg.check(diff.encode(), None, False, True, set(old))
        return 'ok'
    except dg.Refuse as e:
        return e.rule


def test_old_test_outside_list_refused():
    assert run(mod('tests/test_x.py')) in ('tests_scope', 'tests_add_only')
    assert run(delete('tests/test_x.py')) in ('tests_scope', 'tests_add_only')


def test_old_test_in_list_may_change_and_be_deleted():
    assert run(mod('tests/test_x.py'), ['tests/test_x.py']) == 'ok'
    assert run(delete('tests/test_x.py'), ['tests/test_x.py']) == 'ok'


def test_other_old_test_still_refused_when_one_is_listed():
    assert run(mod('tests/registry/test_fn_y.py'), ['tests/test_x.py']) == 'tests_scope'


def test_registry_glob_in_list_is_exact_path_not_directory():
    assert run(mod('tests/registry/test_fn_y.py'), ['tests/registry/test_fn_y.py']) == 'ok'


def test_new_skip_in_listed_test_still_refused():
    assert run(mod('tests/test_x.py', new='    pytest.skip("x")\n'), ['tests/test_x.py']) == 'no_skip_xfail'


def test_new_test_file_is_fine():
    d = 'diff --git a/tests/test_card_n.py b/tests/test_card_n.py\nnew file mode 100644\n--- /dev/null\n+++ b/tests/test_card_n.py\n@@ -0,0 +1,2 @@\n+def test_n():\n+    assert 1\n'
    assert run(d) == 'ok'
