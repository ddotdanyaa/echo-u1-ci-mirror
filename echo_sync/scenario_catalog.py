"""Task 1 (commits c02cd7b4 / 7c03b079): the 16-step scenario catalog and its helpers."""

from collections import namedtuple

Step = namedtuple("Step", ["name", "mode", "source"])

STEP_CATALOG = [
    Step("base", "base", None),
    Step("search", "search", None),
    Step("internet", "internet", None),
    Step("question", "question", None),
    Step("presentation", "presentation", None),
    Step("re_retelling", "re-retelling", None),
    Step("pause", "pause", None),
    Step("side_talk", "side-talk", None),
    Step("resume_presentation", "presentation", None),
    Step("new_presentation_from_memory", "presentation", "memory_store"),
    Step("noise", "noise", None),
    Step("search_again", "search", None),
    Step("base2", "base", None),
    Step("search2", "search", None),
    Step("internet2", "internet", None),
    Step("question2", "question", None),
]


def build_catalog():
    return STEP_CATALOG


def extract_mode_transitions(catalog):
    steps = getattr(catalog, "steps", catalog)
    modes = [getattr(s, "mode", s) for s in steps]
    return list(zip(modes, modes[1:]))


def run_scenario(catalog):
    from echo_sync.controlled_media import ControlledMedia

    return ControlledMedia().run(catalog)


def step_source(catalog, step_name):
    steps = getattr(catalog, "steps", catalog)
    for s in steps:
        if getattr(s, "name", None) == step_name:
            return getattr(s, "source", None)
    return None
