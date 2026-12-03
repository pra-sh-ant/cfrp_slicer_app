"""Presets: named sets of settings, one picker each for the Part, the Fibre &
resin and the Machine (remake plan task 2.3). No Qt.

- **Bundled presets** ship with the app (`cfrp_app/preset_data/<kind>/*.json`)
  and are read-only: nothing here writes them. Change a value and the
  picker says "modified from …"; "Save as…" makes the user's copy.
- **User presets** are the files the app always kept in the profile folder
  (`~/.cfrp_slicer/profiles/<kind>/<name>.json`, or `$CFRP_PROFILE_DIR`),
  so profiles saved by older versions show up as user presets. A copy
  records the preset it came from under ``_parent``.
- **The user's part presets are the Library's saved parts** (controls audit
  C5, decision D2): one list of saved parts. They are `.cfrpproj` files in
  the parts folder (`cfrp_core.library.parts_dir`), so they keep a drawn
  outline and the STL file too. Part presets an older version saved as JSON
  move there the first time the list is read.
- **Measured values** (Calibrate, remake plan task 4.3) go to the user's
  material copy: `record_measurement` updates the chosen copy, or makes
  "<built-in name> (calibrated)" from a built-in preset and keeps using it.

Values are stored as parameter files store them (`schema.to_param`), by
setting key. A preset holds only its kind's keys, so a machine preset never
changes the part, and a part preset leaves the material and machine alone.
"""
from __future__ import annotations

import json
import math
import os
import re
from dataclasses import dataclass, field
from importlib import resources
from pathlib import Path

from cfrp_core import library
from cfrp_core.profiles import KINDS as PROFILE_KINDS
from cfrp_core.project import SUFFIX as PROJECT_SUFFIX

from . import schema

PRESET_KINDS = ("part", "material", "machine")
LABELS = {"part": "Part", "material": "Fibre & resin", "machine": "Machine"}

_MATERIAL = tuple(PROFILE_KINDS["material"])
_MACHINE = tuple(PROFILE_KINDS["machine"])
# Part: every other setting with a single value (not the STL file or a drawn outline).
_PART = tuple(s.key for s in schema.SETTINGS
              if s.key not in _MATERIAL and s.key not in _MACHINE and s.kind not in ("file", "outline"))
KEYS: dict[str, tuple[str, ...]] = {"part": _PART, "material": _MATERIAL, "machine": _MACHINE}
# A saved part also keeps its STL file and drawn outline (not compared for "modified").
_PART_FILES = tuple(s.key for s in schema.SETTINGS
                    if s.kind in ("file", "outline") and s.key not in _MATERIAL and s.key not in _MACHINE)

PARENT = "_parent"


@dataclass(frozen=True)
class Preset:
    kind: str
    name: str
    values: dict = field(compare=False)
    bundled: bool = False
    parent: str = ""                     # a user copy: the preset it was saved from

    @property
    def title(self) -> str:
        return f"{self.name} (built-in)" if self.bundled else self.name


def _check_kind(kind: str):
    if kind not in PRESET_KINDS:
        raise ValueError(f"Preset kind must be one of {', '.join(PRESET_KINDS)} (got {kind!r}).")


def user_dir(kind: str, root=None) -> Path:
    _check_kind(kind)
    base = Path(root) if root else Path(os.environ.get("CFRP_PROFILE_DIR") or Path.home() / ".cfrp_slicer" / "profiles")
    return base / kind


def _bundled_dir(kind: str):
    return resources.files("cfrp_app").joinpath("preset_data", kind)


def _clean_name(name: str) -> str:
    clean = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", str(name)).strip(" .")
    if not clean:
        raise ValueError("A preset needs a name.")
    return clean


def _keep(kind: str, values: dict) -> dict:
    return {k: values[k] for k in KEYS[kind] if k in values}


def _parts_dir(root=None) -> Path:
    """Where the user's part presets live: the Library's parts folder (or
    `<root>/part` when a root is given, as for the other kinds)."""
    return user_dir("part", root) if root else library.parts_dir()


def _part_values(params: dict) -> dict:
    return dict(_keep("part", params), **{k: params[k] for k in _PART_FILES if k in params})


def _move_old_part_presets(root=None) -> None:
    """Part presets saved as JSON by older versions become saved parts."""
    old = user_dir("part", root)
    for f in sorted(old.glob("*.json")) if old.is_dir() else []:
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
            data.pop(PARENT, None)
            library.save_part(f.stem, data, root=_parts_dir(root))
        except (OSError, ValueError):
            continue                       # a broken file stays where it is
        f.unlink()


def bundled(kind: str) -> list[Preset]:
    _check_kind(kind)
    folder = _bundled_dir(kind)
    out = []
    for f in sorted(folder.iterdir(), key=lambda f: f.name) if folder.is_dir() else []:
        if f.name.endswith(".json"):
            data = json.loads(f.read_text(encoding="utf-8"))
            out.append(Preset(kind, f.name[:-5], _keep(kind, data), bundled=True))
    return out


def user(kind: str, root=None) -> list[Preset]:
    if kind == "part":
        _move_old_part_presets(root)
        return [Preset("part", Path(i.path).stem, _part_values(i.params))
                for i in library.my_parts(_parts_dir(root))]
    folder = user_dir(kind, root)
    out = []
    for f in sorted(folder.glob("*.json")) if folder.is_dir() else []:
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue                       # a broken file is skipped, not fatal
        out.append(Preset(kind, f.stem, _keep(kind, data), parent=str(data.get(PARENT, ""))))
    return out


def presets(kind: str, root=None) -> list[Preset]:
    """Bundled presets first, then the user's (a user file named like a
    bundled preset is hidden by it)."""
    built = bundled(kind)
    names = {p.name.lower() for p in built}
    return built + [p for p in user(kind, root) if p.name.lower() not in names]


def get(kind: str, name: str, root=None) -> Preset:
    for p in presets(kind, root):
        if p.name == name:
            return p
    raise ValueError(f"No {LABELS[kind].lower()} preset named {name!r}.")


def default(kind: str) -> Preset:
    """The bundled preset a new project starts from: the one holding the
    schema's starting values (else the first)."""
    built = bundled(kind)
    if not built:
        raise ValueError(f"No bundled {LABELS[kind].lower()} preset.")
    start = schema.default_params()
    return next((p for p in built if not changes(p, start)), built[0])


def is_bundled_name(kind: str, name: str) -> bool:
    return any(p.name.lower() == str(name).strip().lower() for p in bundled(kind))


def save_copy(kind: str, name: str, values: dict, parent: str = "", root=None) -> Preset:
    """Save `values` (the kind's keys) as the user's preset `name`. A
    bundled preset's name is refused: built-in presets are never written."""
    name = _clean_name(name)
    if is_bundled_name(kind, name):
        raise ValueError(f"{name!r} is a built-in preset and cannot be changed; save under another name.")
    keep = _keep(kind, values)
    if not keep:
        raise ValueError(f"Nothing to save: no {LABELS[kind].lower()} settings given.")
    if kind == "part":
        keep = _part_values(values)
        library.save_part(name, keep, root=_parts_dir(root))
        return Preset(kind, name, keep, parent=parent)
    path = user_dir(kind, root) / f"{name}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    data = dict(keep, **({PARENT: parent} if parent else {}))
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    return Preset(kind, name, keep, parent=parent)


CALIBRATED = "{name} (calibrated)"     # the user's copy a built-in material gets its measured values in


def record_measurement(key: str, value, current: Preset, root=None) -> Preset:
    """Save a value measured with a calibration coupon (remake plan task
    4.3) in the user's material copy: `current` itself when it is the
    user's, else "<name> (calibrated)", made from the built-in preset the
    first time and kept for later measurements. Only `key` changes."""
    if key not in KEYS["material"]:
        raise ValueError(f"{key!r} is not a fibre & resin setting.")
    if current.kind != "material":
        raise ValueError("A measured value is saved in a fibre & resin preset.")
    if not current.bundled:
        return save_copy("material", current.name, dict(current.values, **{key: value}), parent=current.parent,
                         root=root)
    name = CALIBRATED.format(name=current.name)
    mine = next((p for p in user("material", root) if p.name == name), None)
    values = dict(mine.values if mine else current.values, **{key: value})
    return save_copy("material", name, values, parent=current.name, root=root)


def delete(kind: str, name: str, root=None) -> None:
    if is_bundled_name(kind, name):
        raise ValueError(f"{name!r} is a built-in preset and cannot be deleted.")
    if kind == "part":
        (_parts_dir(root) / f"{_clean_name(name)}{PROJECT_SUFFIX}").unlink(missing_ok=True)
        return
    path = user_dir(kind, root) / f"{_clean_name(name)}.json"
    if path.is_file():
        path.unlink()


def _same(a, b) -> bool:
    if isinstance(a, bool) or isinstance(b, bool):
        return a is b or (isinstance(a, bool) and isinstance(b, bool) and a == b)
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return math.isclose(float(a), float(b), rel_tol=1e-9, abs_tol=1e-9)
    return a == b


def changes(preset: Preset, values: dict) -> list[str]:
    """Keys of the preset whose value in `values` differs from it."""
    return [k for k, v in preset.values.items() if k in values and not _same(v, values[k])]


__all__ = ["CALIBRATED", "KEYS", "LABELS", "PRESET_KINDS", "Preset", "bundled", "changes", "default", "delete", "get",
           "is_bundled_name", "presets", "record_measurement", "save_copy", "user", "user_dir"]
