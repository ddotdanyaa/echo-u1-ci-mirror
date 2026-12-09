"""M7: the probes of the kind/question owners (``ControlledMedia._judge``, ``_open_question``): the pure classifier functions the controller calls directly, behind one door
``probe(name, text, **ctx)``. A probe only calls through (no logic, no state); the functions are read from this module's globals at the call, so ``cm_patch.patch_controller`` reaches them."""
from .classifier import analyze, open_tail, question_part, strip_fillers


def skeptic_h7_check(text, **ctx):
    "H6-H7 skeptic analysis: a concrete report mentioning H7."
    return "skeptic report: H7 analysis for " + (text or "row")


PROBES = {
    'analyze': lambda text, state=None, settings=None, **_: analyze(text, state, [], settings),
    'strip_fillers': lambda text, settings=None, **_: strip_fillers(text, settings),
    'question_part': lambda text, **_: question_part(text),
    'open_tail': lambda text, **_: open_tail(text),
    'skeptic_h7_check': skeptic_h7_check,
}


UNKNOWN = 'unknown'


def probe(name, text, **ctx):
    return PROBES[name](text, **ctx)
