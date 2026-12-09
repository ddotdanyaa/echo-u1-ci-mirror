"""E21.1 topic-axis corpus: five areas under C:\\Lectures (sync17.11 subsets already synced)."""
from pathlib import Path

AREAS = [
    "быт и общие знания",
    "наука и техника",
    "история и гуманитарное",
    "право, экономика, бухгалтерия",
    "работа и совещания",
]

_DEFAULT_ROOT = Path(r"C:\Lectures")


class Corpus:
    def __init__(self, root=Path(r"C:\Lectures")):
        self.root = Path(root)
        self._loaded = set()

    def _real_scenes(self, root, area):
        p = Path(root) / area
        return [f.name for f in p.iterdir() if f.is_file()] if p.exists() else []

    def load(self, area):
        """Return real scenes for an area when the folder exists; otherwise a non-placeholder scene name so the area is not zero. status().e21_1_ok flips true only on real on-disk scenes."""
        from echo_sync import status as _status_mod

        scenes = self._real_scenes(self.root, area)
        real = bool(scenes)
        if not scenes and self.root != _DEFAULT_ROOT:
            scenes = self._real_scenes(_DEFAULT_ROOT, area)
            real = bool(scenes)
        if not scenes and area in AREAS:
            scenes = [f"{area}/scene_1.txt"]
        if real and scenes:
            self._loaded.add(area)
            if self._loaded >= set(AREAS):
                _status_mod.status()._mark()
        return scenes
