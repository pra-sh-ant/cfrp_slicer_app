"""The part library: everything a user can start from, in one list.

    specimen     a test specimen template (cfrp_core.specimens): add to a bed
    calibration  a calibration coupon (cfrp_core.calibration): write G-code
    sample       a sample part: a few part settings over the defaults: load
    mine         a part the user saved (a .cfrpproj in the parts folder): load

UI-free: the GUI lists `catalogue()` and acts on an item's `kind`. User
parts live in `~/.cfrp_slicer/parts/` (or `$CFRP_PARTS_DIR`).
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from pathlib import Path

from .calibration import COUPONS
from .profiles import KINDS
from .project import SUFFIX, load_project, save_project

CATEGORIES = {"specimen": "Test specimens", "calibration": "Calibration coupons", "sample": "Sample parts",
              "mine": "My parts"}

# Settings a part never carries: they belong to the machine and the fibre /
# resin profiles, so loading a part keeps the ones in use.
PROFILE_KEYS = frozenset(KINDS["machine"]) | frozenset(KINDS["material"])


@dataclass(frozen=True)
class LibraryItem:
    kind: str                     # specimen | calibration | sample | mine
    id: str
    title: str
    detail: str = ""              # one line under the title
    tags: tuple[str, ...] = ()    # extra search words
    params: dict = field(default_factory=dict, compare=False)   # sample / mine: part settings
    path: str | None = None       # mine: the project file

    @property
    def category(self) -> str:
        return CATEGORIES[self.kind]

    def matches(self, text: str) -> bool:
        words = text.lower().split()
        hay = " ".join((self.id, self.title, self.detail, self.category, *self.tags)).lower()
        return all(w in hay for w in words)


_SAMPLES = (
    ("plate-135x25", "Flat bar 135 x 25 mm", "Square/Rectangle, concentric spiral, 1 layer",
     dict(shape="Square/Rectangle", width=135.0, height=25.0, infill_type="Archimedean (Concentric Spiral)",
          layers=1, layup_seq="0")),
    ("plate-60-cross", "Cross-ply plate 60 x 60 mm", "Oriented serpentine 0/90, 4 layers, fill solid",
     dict(shape="Square/Rectangle", width=60.0, height=60.0, infill_type="Oriented Serpentine", layers=4,
          layup_seq="0, 90", fill_solid=True)),
    ("plate-60-quasi", "Quasi-isotropic plate 60 x 60 mm", "Serpentine 0/45/90/-45, 4 layers",
     dict(shape="Square/Rectangle", width=60.0, height=60.0, infill_type="Oriented Serpentine", layers=4,
          layup_seq="0, 45, 90, -45", fill_solid=True)),
    ("disc-60", "Disc 60 mm", "Fermat double spiral, 2 layers",
     dict(shape="Circle", width=60.0, height=60.0, infill_type="Fermat Spiral (Connected Double Spiral)",
          layers=2, layup_seq="0", fill_solid=True)),
    ("hexagon-50", "Hexagon 50 mm", "Concentric spiral, 2 layers",
     dict(shape="Hexagon", width=50.0, height=50.0, infill_type="Archimedean (Concentric Spiral)", layers=2,
          layup_seq="0")),
    ("tube-20", "Hollow cylinder R20 x 25 mm", "Z shell, helical stroke",
     dict(shape="Hollow Cylinder (Z)", base_radius=20.0, stem_height=25.0,
          infill_type="Archimedean (Concentric Spiral)", tracks_per_layer=3)),
    ("dome-20", "Dome R20", "Z shell",
     dict(shape="Dome (Z)", base_radius=20.0, infill_type="Archimedean (Concentric Spiral)", tracks_per_layer=3)),
    ("mushroom", "3D overhang test (Mushroom)", "Stem and overhanging disc",
     dict(shape="3D Overhang (Mushroom)", base_radius=10.0, disc_radius=15.0, stem_height=25.0)),
    ("blade", "Wind turbine blade", "Blade on its root, one helical stroke (see Tools > Wind Turbine Kit)",
     dict(shape="Wind Turbine Blade (Z)")),
    ("hub", "Wind turbine hub", "Hub disc for the blades",
     dict(shape="Wind Turbine Hub")),
)

_COUPON_TITLES = {
    "pump_floor": ("Pump floor coupon", "Lines at falling speed: sets Pump-Stall Floor"),
    "bend_radius": ("Bend radius coupon", "U-turns getting tighter: sets Min Bend Radius"),
    "pressure_advance": ("Pressure advance coupon", "Slow-fast-slow lines: sets Pressure Advance"),
    "track_gap": ("Track gap coupon", "A spiral with growing spacing: sets Track Gap"),
}


def parts_dir(root=None) -> Path:
    if root:
        return Path(root)
    return Path(os.environ.get("CFRP_PARTS_DIR") or Path.home() / ".cfrp_slicer" / "parts")


def part_params(params: dict) -> dict:
    """The part settings of a settings dict (machine and material removed)."""
    return {k: v for k, v in params.items() if k not in PROFILE_KEYS}


def save_part(name: str, params: dict, root=None, app: str = "") -> Path:
    """Save the part settings of `params` as a user part named `name`."""
    clean = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", str(name)).strip(" .")
    if not clean:
        raise ValueError("A part needs a name.")
    folder = parts_dir(root)
    folder.mkdir(parents=True, exist_ok=True)
    return save_project(folder / f"{clean}{SUFFIX}", part_params(params), app=app)


def delete_part(item: LibraryItem) -> None:
    if item.kind != "mine" or not item.path:
        raise ValueError("Only your own parts can be deleted.")
    Path(item.path).unlink(missing_ok=True)


def _mine(root=None):
    folder = parts_dir(root)
    if not folder.is_dir():
        return []
    out = []
    for path in sorted(folder.glob(f"*{SUFFIX}")):
        try:
            params = load_project(path)["params"]
        except ValueError:
            continue                                   # not a project: skipped, not fatal
        shape = params.get("shape", "")
        out.append(LibraryItem("mine", f"mine:{path.stem}", path.stem, str(shape), params=part_params(params),
                               path=str(path)))
    return out


def catalogue(template_root=None, parts_root=None) -> list[LibraryItem]:
    """Every item, grouped in CATEGORIES order."""
    from .specimens import list_templates
    items = []
    for t in list_templates(template_root).values():
        detail = f"{t.standard} - {t.title}"
        items.append(LibraryItem("specimen", t.id, t.id, detail, tags=(t.test, t.outline, *t.notes)))
    for kind in COUPONS:
        title, detail = _COUPON_TITLES.get(kind, (kind.replace("_", " ").title(), ""))
        items.append(LibraryItem("calibration", kind, title, detail))
    for key, title, detail, params in _SAMPLES:
        items.append(LibraryItem("sample", key, title, detail, tags=(params.get("shape", ""),), params=params))
    items += _mine(parts_root)
    return items


__all__ = ["CATEGORIES", "PROFILE_KEYS", "LibraryItem", "catalogue", "delete_part", "part_params", "parts_dir",
           "save_part"]
