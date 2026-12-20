"""Offline planner and exact-membership checker for one static catalog wave.

Vote/acceptance, successful execution, artifact integrity and public visibility
are not established here. Runners must fetch only anonymously and separately
verify the exact commit and trusted recipe file before processing. The allowlist
must come from trusted configuration, never the submitted wave.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys

MAX_JOBS = 20
MAX_INPUT_BYTES = 64 * 1024
MAX_ALLOWLIST_BYTES = 256 * 1024
OWNER = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?")
REPO = re.compile(r"[A-Za-z0-9_.-]{1,100}")
REVISION = re.compile(r"[0-9a-f]{40}")
SHA256 = re.compile(r"[0-9a-f]{64}")
POLICY_TAGS = sorted(("public-repository", "approved-static-catalog", "anonymous-fetch-only"))
PACKET_KEYS = {"repo", "revision", "recipe_sha256", "policy_tags"}


class PlanError(ValueError):
    """Malformed or unauthorized input."""


def require(condition, message):
    if not condition:
        raise PlanError(message)


def object_keys(value, keys, label):
    require(isinstance(value, dict) and value.keys() == keys,
            f"{label} has missing or unknown fields")


def repo_name(value):
    require(isinstance(value, str) and value.count("/") == 1, "expected GitHub owner/repo")
    owner, name = value.split("/")
    require(OWNER.fullmatch(owner) and REPO.fullmatch(name) and
            name not in {".", ".."} and not name.lower().endswith(".git"),
            "invalid GitHub owner/repo")
    return value.lower()


def valid_hex(value, pattern, label):
    require(isinstance(value, str) and pattern.fullmatch(value),
            f"{label} must be {40 if pattern is REVISION else 64} lowercase hex characters")
    return value


def canonical(value):
    return json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":"), allow_nan=False)


def digest(value):
    return hashlib.sha256(canonical(value).encode("ascii")).hexdigest()


def build_plan(wave, approved_repos, expected_wave_sha256=None):
    require(isinstance(approved_repos, list) and bool(approved_repos),
            "trusted repository allowlist must be a nonempty JSON array")
    allowed = {repo_name(name) for name in approved_repos}
    require(len(allowed) == len(approved_repos), "duplicate trusted allowlist repository")
    object_keys(wave, {"jobs"}, "wave")
    submitted = wave["jobs"]
    require(isinstance(submitted, list) and 1 <= len(submitted) <= MAX_JOBS,
            f"wave must contain 1 to {MAX_JOBS} jobs")

    packets, seen = [], set()
    for pos, job in enumerate(submitted, 1):
        object_keys(job, PACKET_KEYS, f"job {pos}")
        repo = repo_name(job["repo"])
        require(repo in allowed, f"job {pos} is not in the trusted repository allowlist")
        require(repo not in seen, f"job {pos} duplicates a repository; one job per repository")
        seen.add(repo)
        tags = job["policy_tags"]
        require(isinstance(tags, list) and all(isinstance(t, str) for t in tags)
                and sorted(tags) == POLICY_TAGS, f"job {pos} has missing or unapproved policy tags")
        packets.append({
            "repo": repo,
            "revision": valid_hex(job["revision"], REVISION, f"job {pos} revision"),
            "recipe_sha256": valid_hex(job["recipe_sha256"], SHA256, f"job {pos} recipe_sha256"),
            "policy_tags": POLICY_TAGS[:],
        })

    packets.sort(key=lambda x: x["repo"])
    wave_sha256 = digest({"schema": "df-static-wave-v1", "jobs": packets})
    if expected_wave_sha256 is not None:
        valid_hex(expected_wave_sha256, SHA256, "expected wave SHA-256")
        require(wave_sha256 == expected_wave_sha256, "wave SHA-256 mismatch")

    include = [{
        "repo": p["repo"], "revision": p["revision"], "recipe_sha256": p["recipe_sha256"],
        "packet_sha256": digest({"schema": "df-static-packet-v1", "packet": p}),
    } for p in packets]
    receipts = [dict(job, wave_sha256=wave_sha256) for job in include]
    return {"wave_sha256": wave_sha256, "matrix": {"include": include},
            "expected_receipts": receipts}


def verify_receipts(plan, receipts):
    expected = {item["packet_sha256"]: item for item in plan["expected_receipts"]}
    require(isinstance(receipts, list), "receipts must be a JSON array")
    require(len(receipts) == len(expected), "wrong receipt count")
    for pos, receipt in enumerate(receipts, 1):
        object_keys(receipt, {"repo", "revision", "recipe_sha256", "packet_sha256", "wave_sha256"},
                    f"receipt {pos}")
        key = valid_hex(receipt["packet_sha256"], SHA256, f"receipt {pos} packet_sha256")
        require(key in expected, f"receipt {pos} is unexpected or repeated")
        require(receipt == expected[key], f"receipt {pos} does not match planned membership")
        del expected[key]
    require(not expected, "missing expected receipts")
    return len(receipts)


def reject_duplicate_keys(pairs):
    seen = {}
    for key, value in pairs:
        require(key not in seen, "JSON object has a duplicate key")
        seen[key] = value
    return seen


def reject_constant(_value):
    raise PlanError("nonfinite JSON value is not permitted")


def read_json(stream, limit):
    raw = stream.read(limit + 1)
    require(len(raw) <= limit, "JSON input exceeds allowed size")
    return json.loads(raw.decode("utf-8"), object_pairs_hook=reject_duplicate_keys,
                      parse_constant=reject_constant)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="mode", required=True)
    for mode in ("plan", "verify"):
        command = modes.add_parser(mode, help=f"{mode} static wave JSON from standard input")
        command.add_argument("--approved-repos", type=Path, required=True,
                             help="trusted JSON array of approved owner/repo names")
        command.add_argument("--expected-wave-sha256", required=mode == "verify",
                             help="trusted expected digest; always set in workflow runs")
    args = parser.parse_args(argv)
    try:
        with args.approved_repos.open("rb") as stream:
            approved = read_json(stream, MAX_ALLOWLIST_BYTES)
        payload = read_json(sys.stdin.buffer, MAX_INPUT_BYTES)
        if args.mode == "plan":
            output = build_plan(payload, approved, args.expected_wave_sha256)
        else:
            object_keys(payload, {"wave", "receipts"}, "receipt verification input")
            plan = build_plan(payload["wave"], approved, args.expected_wave_sha256)
            matched = verify_receipts(plan, payload["receipts"])
            output = {"wave_sha256": plan["wave_sha256"], "matched_receipts": matched}
    except (OSError, ValueError, RecursionError) as error:
        print(f"static wave rejected: {error}", file=sys.stderr)
        return 2
    print(canonical(output))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
