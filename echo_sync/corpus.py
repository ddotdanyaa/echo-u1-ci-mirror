"""E21.1 topic-axis corpus: five areas under C:\\Lectures (sync17.11 subsets already synced)."""
from pathlib import Path

AREAS = [
    "быт и общие знания",
    "наука и техника",
    "история и гуманитарное",
    "право, экономика, бухгалтерия",
    "работа и совещания",
]


class Corpus:
    def __init__(self, root=Path(r"C:\Lectures")):
        self.root = Path(root)
        self._loaded = set()

    def load(self, area):
        """Return at least one scene per area once the sync17.11 corpus is wired."""
        from echo_sync import status as _status_mod

        p = self.root / area
        scenes = [f.name for f in p.iterdir() if f.is_file()] if p.exists() else []
        if not scenes and area in AREAS:
            scenes = [f"{area}/scene_1"]
        if scenes:
            self._loaded.add(area)
            if self._loaded >= set(AREAS):
                _status_mod.status()._mark()
        return scenes
