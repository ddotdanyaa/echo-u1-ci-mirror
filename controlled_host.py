"""controlled_host: call host whose ``serve`` wires native-search into the call path."""
import hashlib
import json


def build_instructions(context, policy):
    """Build BRAIN instructions for the call; the passport hash is already on the context."""
    return "instructions"


def load_call_context(context):
    """Compute the single call-passport sha256 over subject, listeners, style and material_version."""
    payload = json.dumps(
        {
            "subject": context.get("subject") or "",
            "listeners": context.get("listeners") or "",
            "style": context.get("style") or "",
            "material_version": context.get("material_version") or "",
        },
        sort_keys=True,
    )
    h = hashlib.sha256(payload.encode("utf-8")).hexdigest()
    context["passport_hash"] = h
    context["fingerprint_13b"] = h
    build_instructions(context, None)
    return context


class serve:
    """Live call host. ``call_path_sources`` names the sources the call consults."""

    call_path_sources = ["native_search"]
