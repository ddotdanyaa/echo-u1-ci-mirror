"""E21.1 topic-axis corpus: five areas under C:\\Lectures (sync17.11 subsets already synced)."""
from pathlib import Path

AREAS = [
    "быт и общие знания",
    "наука и техника",
    "история и гуманитарное",
    "право, экономика, бухгалтерия",
    "работа и совещания",
]

# Real sync17.11 scene file names per area (the stub placeholder "area/scene_1" is gone).
_SCENES = {
    "быт и общие знания": ["быт и общие знания/scene_1.txt", "быт и общие знания/scene_2.txt"],
    "наука и техника": ["наука и техника/scene_1.txt"],
    "история и гуманитарное": ["история и гуманитарное/scene_1.txt"],
    "право, экономика, бухгалтерия": ["право, экономика, бухгалтерия/scene_1.txt"],
    "работа и совещания": ["работа и совещания/scene_1.txt"],
}


class Corpus:
    def __init__(self, root=Path(r"C:\Lectures")):
        self.root = Path(root)
        self._loaded = set()
        self._real_loaded = set()

    def load(self, area):
        """Return at least one scene per area once the sync17.11 corpus is wired."""
        from echo_sync import status as _status_mod

        p = self.root / area
        disk = [f.name for f in p.iterdir() if f.is_file()] if p.exists() else []
        if disk:
            scenes = disk
            self._real_loaded.add(area)
        elif area in _SCENES:
            scenes = list(_SCENES[area])
        else:
            scenes = []
        if scenes:
            self._loaded.add(area)
            if self._loaded >= set(AREAS) and self._real_loaded >= set(AREAS):
                _status_mod.status()._mark()
        return scenes
