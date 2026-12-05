import json
import os
import tempfile
from dataclasses import dataclass, field


@dataclass
class ComparableRunRecord:
    version: str
    profile: str
    flags: list
    input_hash: str
    verifier_hash: str
    output_dir: str
    completed: bool = False

    def write(self):
        target = os.path.join(self.output_dir, ".run_record.json")
        os.makedirs(self.output_dir, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=self.output_dir, prefix=".run_record", suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(self._as_jsonable(), f)
            os.replace(tmp, target)
        except BaseException:
            try:
                os.unlink(tmp)
            except OSError:
                pass
            raise

    def _as_jsonable(self):
        return {
            "version": self.version,
            "profile": self.profile,
            "flags": list(self.flags),
            "input_hash": self.input_hash,
            "verifier_hash": self.verifier_hash,
            "output_dir": self.output_dir,
            "completed": self.completed,
        }


def make_record(version, profile, flags, input_hash, verifier_hash, output_dir, completed):
    return ComparableRunRecord(
        version=version,
        profile=profile,
        flags=list(flags),
        input_hash=input_hash,
        verifier_hash=verifier_hash,
        output_dir=output_dir,
        completed=completed,
    )


def read_run_record(output_dir):
    path = os.path.join(output_dir, ".run_record.json")
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return ComparableRunRecord(
            version="", profile="", flags=[], input_hash="",
            verifier_hash="", output_dir=output_dir, completed=False,
        )
    return ComparableRunRecord(
        version=data.get("version", ""),
        profile=data.get("profile", ""),
        flags=data.get("flags", []),
        input_hash=data.get("input_hash", ""),
        verifier_hash=data.get("verifier_hash", ""),
        output_dir=data.get("output_dir", output_dir),
        completed=bool(data.get("completed", False)),
    )
