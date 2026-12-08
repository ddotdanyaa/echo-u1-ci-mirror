"""controlled_host: call host whose ``serve`` wires native-search into the call path."""
import hashlib
import json

from echo_sync import content_policy, material_pick


def build_instructions(context, policy):
    """Build BRAIN instructions for the call; the passport hash is already on the context."""
    body = context.get("material_body") or ""
    if body:
        picker = material_pick.MaterialPicker(body)
        cc = content_policy.CallContext(
            subject=context.get("subject") or "",
            audience=context.get("audience", context.get("listeners") or ""),
            style=context.get("style") or "",
        )
        return picker.instructions(context.get("question") or "", context.get("history") or (), cc, policy)[0]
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
