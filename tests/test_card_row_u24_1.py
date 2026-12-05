import pytest

from echo_sync.engine import Graph


def test_duplicate_hermes_echo_rejected():
    graph = Graph()
    graph.add_node('id-1', 'hermes-echo', ['a.md'], ['t.py::x'])
    with pytest.raises(ValueError):
        graph.add_node('id-2', 'hermes-echo', ['b.md'], ['t.py::y'])


def test_find_by_id_returns_files_and_tests():
    graph = Graph()
    graph.add_node('id-1', 'hermes-echo', ['a.md'], ['t.py::x'])
    found = graph.find_by_id('id-1')
    assert found['files'] == ['a.md']
    assert found['tests'] == ['t.py::x']
