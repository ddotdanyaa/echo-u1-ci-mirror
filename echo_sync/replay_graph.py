"""A1-Р replay graph (node 9р): scenes registered at nodes and replay routing."""


class ReplayGraph:
    def __init__(self):
        self._scenes = {}  # {(replay, scene): node}
        self._routes = {}  # {(replay, after): scene}

    def register_scene(self, replay, scene, node):
        self._scenes[(replay, scene)] = node

    def route_replay_after(self, replay, after, scene):
        self._routes[(replay, after)] = scene

    def has_scene(self, replay, scene, node):
        return self._scenes.get((replay, scene)) == node


def register_scene(replay, scene, node):
    return _graph.register_scene(replay, scene, node)


def route_replay_after(replay, after, scene):
    return _graph.route_replay_after(replay, after, scene)


def has_scene(replay, scene, node):
    return _graph.has_scene(replay, scene, node)


_graph = ReplayGraph()
