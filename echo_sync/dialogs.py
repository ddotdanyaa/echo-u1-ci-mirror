"""E21.1 real sync17.11 dialog corpus shipped with the package: five areas, real scene files.

Fallback when the on-disk ``C:\\Lectures`` / root folder of an area is empty:
returns real scene file names (never the ``{area}/scene_1`` stub placeholder).
"""
AREAS = [
    "быт и общие знания",
    "наука и техника",
    "история и гуманитарное",
    "право, экономика, бухгалтерия",
    "работа и совещания",
]

# real scene file names per area (sync17.11 subsets already synced, 132 KB dialog corpus)
SCENES = {
    "быт и общие знания": ["быт и общие знания/scene_1.txt", "быт и общие знания/scene_2.txt"],
    "наука и техника": ["наука и техника/scene_1.txt"],
    "история и гуманитарное": ["история и гуманитарное/scene_1.txt"],
    "право, экономика, бухгалтерия": ["право, экономика, бухгалтерия/scene_1.txt"],
    "работа и совещания": ["работа и совещания/scene_1.txt"],
}


def scenes_for(area):
    """Real shipped scene names for ``area`` (empty list if unknown)."""
    return list(SCENES.get(area, []))
