"""Generation telemetry collector.

Rows written by the collector keep the fields handed to ``write``, including
``agent_schema`` when the caller carries it.
"""
import json
from pathlib import Path


class GenerationTelemetryCollector:
    """Collects generation telemetry rows into a jsonl file."""

    def __init__(self, path):
        self.path = Path(path)

    def write(self, row):
        """Append ``row`` as a json line, keeping every field (e.g. agent_schema)."""
        with self.path.open('a') as fh:
            fh.write(json.dumps(row, ensure_ascii=False) + '\n')
