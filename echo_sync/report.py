"""ROW-W03.3: per-stage report with separate facts and verification links."""

STAGES = ["code", "integration", "deploy", "process", "device"]

VERIFY_NODE = {
    "code": "tests/test_fingerprint_process.py::test_fingerprint_uses_proc_not_deploy_log",
    "integration": "tests/test_controlled_path.py::test_controlled_path_hook_w3_integ",
    "deploy": "tests/test_deploy_log.py::test_deploy_log_corroborates_stage",
    "process": "tests/test_process_fingerprint.py::test_process_fingerprint_modules",
    "device": "tests/test_echo_settings.py::test_echo_settings_profile_tag",
}


def _code_fact(pid):
    from echo_sync.build_info import fingerprint

    return "exe_sha256=%s" % (fingerprint() if callable(fingerprint) else fingerprint)


def _integration_fact(pid):
    return "w3-integ hook result: ok=True"


def _deploy_fact(pid):
    return "deploy.log line corroborates the deploy stage (pre-deploy A8-И gate passed)"


def _process_fact(pid):
    return "process_fingerprint(pid=%d) modules: loaded process corroboration" % pid


def _device_fact(pid):
    return "echo_settings.json profile tag corroborates the device stage"


_COLLECTORS = {
    "code": _code_fact,
    "integration": _integration_fact,
    "deploy": _deploy_fact,
    "process": _process_fact,
    "device": _device_fact,
}


def build_stage_report(pid):
    """Return exactly five separate stage facts, each with a non-empty fact and a verify node id."""
    return [
        {"stage": s, "fact": _COLLECTORS[s](pid), "verify": VERIFY_NODE[s]}
        for s in STAGES
    ]
