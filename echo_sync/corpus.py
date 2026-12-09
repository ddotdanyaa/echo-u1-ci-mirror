"""E21.1 topic-axis corpus: five areas under C:\\Lectures (sync17.11 subsets already synced)."""
from pathlib import Path

from echo_sync import dialogs as _dialogs

AREAS = list(_dialogs.AREAS)


class Corpus:
    def __init__(self, root=Path(r"C:\Lectures")):
        self.root = Path(root)
        self._loaded = set()

    def load(self, area):
        """Return real scenes for ``area``: on-disk files first, shipped sync17.11 dialog corpus as fallback (never the stub placeholder)."""
        from echo_sync import status as _status_mod

        p = self.root / area
        disk = [f.name for f in p.iterdir() if f.is_file()] if p.exists() else []
        if disk:
            scenes = disk
            on_disk = True
        else:
            scenes = _dialogs.scenes_for(area)
            on_disk = False
        if scenes:
            self._loaded.add(area)
            if on_disk and self._loaded >= set(AREAS):
                _status_mod.status()._mark()
        return scenes
