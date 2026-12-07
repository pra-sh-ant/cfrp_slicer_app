"""Every fibre setting as data: key, label, section, kind, range, default,
unit, config path, level, and when it is shown.

The settings panel is built from this table (remake plan task 2.2);
`tests/test_schema.py` checks the built panel against it row by row.

- `key` is the flat setting name used by parameter files and the panel.
- `path` is the field it sets: a `ProcessConfig` path such as
  ``geometry.width_mm`` or ``track_gap_mm``, or ``machine.<field>`` for the
  bed size and margin (a `MachineProfile`).
- `level`: ``simple`` (the short list decided 2026-12-03: shape and size,
  pattern, layers, layup, edge rings, track gap, layer height, min bend
  radius, speed), ``advanced`` or ``expert``. Search finds every level.
- `shapes`: the shapes the row is shown for (None = every shape).
- `when`: shown only while one of these (key, value) pairs holds; empty =
  always (within `shapes`).
- `convert`: how the value shown becomes the stored setting, for the few
  rows where they differ (see `to_param` / `from_param`).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from cfrp_core.config import BLADE, FLAT_SPECIALTY_SHAPES, HUB, REVOLVE_SHAPES, SHAPES
from cfrp_core.legacy import config_path

LEVELS = ("simple", "advanced", "expert")
KINDS = ("float", "int", "bool", "choice", "text", "file", "outline")

# --- shape groups (which part kinds a row is shown for) -----------------------
FLAT = frozenset({"Square/Rectangle", "Triangle", "Hexagon", "Circle"})
CUSTOM = frozenset({"Custom Outline"})
STL = frozenset({"STL Import"})
MUSHROOM = frozenset(FLAT_SPECIALTY_SHAPES)
LAMINATES = FLAT | CUSTOM | STL              # flat layers: pattern, layup, skins, recipe
BLADE_HUB = frozenset({BLADE, HUB})

# --- choice lists ----------------------------------------------------------------
INFILL_OPTIONS = (
    "Archimedean (Concentric Spiral)",
    "Fermat Spiral (Connected Double Spiral)",
    "Oriented Serpentine",
    "45° Diagonal Hatch",
    "Corner-Step Spiral",
    "Auto (Best Fit)",
)
# The names the pattern lists show (task 8.3, audit 2.7); files, the core and
# the tests keep the values above.
CHOICE_NAMES = {
    "Archimedean (Concentric Spiral)": "Spiral",
    "Fermat Spiral (Connected Double Spiral)": "Double spiral",
    "Oriented Serpentine": "Back and forth",
    "45° Diagonal Hatch": "Diagonal 45°",
    "Corner-Step Spiral": "Corner-step spiral",
    "Auto (Best Fit)": "Auto",
}
REVOLVE_INFILL_OPTIONS = INFILL_OPTIONS[:2]
SAME_AS_OTHER_LAYERS = "Same as other layers"
SKIN_OPTIONS = (SAME_AS_OTHER_LAYERS, *INFILL_OPTIONS)
ROOT_SHAPES = ("Rectangle", "Square", "Round")

# Machine rows: set a MachineProfile field, not the process config.
_MACHINE_PATHS = {"bed_x": "machine.bed_x_mm", "bed_y": "machine.bed_y_mm", "z_max": "machine.z_max_mm",
                  "bed_margin": "machine.margin_mm"}


@dataclass(frozen=True)
class Setting:
    key: str
    label: str
    section: str
    kind: str
    default: object
    level: str = "advanced"
    unit: str = ""
    lo: float | None = None
    hi: float | None = None
    step: float | None = None
    decimals: int | None = None
    off_text: str = ""                  # shown instead of the minimum value ("off")
    choices: tuple[str, ...] = ()
    shapes: frozenset[str] | None = None
    when: tuple[tuple[str, object], ...] = ()
    convert: str = ""                   # "", "islands", "percent", "same_is_none" or a SCALED unit
    placeholder: str = ""               # example text in an empty text field
    path: str = field(default="", compare=False)

    def shown_for(self, shape: str) -> bool:
        return self.shapes is None or shape in self.shapes

    @property
    def short(self) -> str:
        """The name in the label column (the label: no label carries an
        explanation in brackets since task 8.3; the help explains)."""
        return self.label

    @property
    def old(self) -> str:
        """Its label before the UX audit of 2026-12-07 ("" if only the case
        changed): still a search word, and still the name in core messages."""
        return OLD_LABELS.get(self.key, "")

    def shown_with(self, params: dict) -> bool:
        """Its `when` rule on a settings dict (the shape is checked apart)."""
        return not self.when or any(bool(params.get(k)) == bool(v) for k, v in self.when)


def _f(key, label, lo, hi, step, default, decimals, unit="", **kw):
    return Setting(key, label, "", "float", default, unit=unit, lo=lo, hi=hi, step=step, decimals=decimals, **kw)


def _i(key, label, lo, hi, default, **kw):
    return Setting(key, label, "", "int", default, lo=lo, hi=hi, step=1, decimals=0, **kw)


def _b(key, label, default=False, **kw):
    return Setting(key, label, "", "bool", default, **kw)


def _c(key, label, choices, default, **kw):
    return Setting(key, label, "", "choice", default, choices=tuple(choices), **kw)


def _t(key, label, default="", **kw):
    return Setting(key, label, "", "text", default, **kw)


S, A, E = "simple", "advanced", "expert"

# Labels before the UX audit of 2026-12-07 (task 8.3) where more than the case
# changed. Search still finds them, and core messages and G-code comments
# still use them, so a slicing error naming one still marks its row.
OLD_LABELS: dict[str, str] = {
    "start_x": "Start X",
    "start_y": "Start Y",
    "drill_holes": "Drill After Curing",
    "stl_islands": "Print All Islands (fibre-bridged)",
    "infill_type": "Infill Pattern",
    "layers": "Total Layers",
    "layup_seq": "Layup Angles (°)",
    "fill_solid": "Fill Solid (as many tracks as fit)",
    "fill_centre": "Fill Centre (no hollow middle)",
    "include_boundary": "Print Outer Boundary",
    "wrap_holes": "Wrap Holes (full laps round holes at layer changes)",
    "fill_pockets": "Fill Pockets (layers take turns to fill empty spots)",
    "strict_bend_radius": "Strict Bend Radius (no bend under Min Bend Radius)",
    "zigzag_respect_radius": "Zigzag turns at Min Bend Radius (sparser lines)",
    "first_layer_infill": "Skin Pattern",
    "first_layer_min_coverage": "First Layer Target",
    "z_offset": "Z-Offset / SOD",
    "anchor_length": "Anchor Length",
    "transition_angle": "Transition Angle",
    "adaptive_layers": "Adaptive Layer Height (each layer a little taller)",
    "clean_by_distance": "Pause by Distance (UV off, head still, clean the nozzle)",
    "clean_by_time": "Pause by Time (UV off, head still, clean the nozzle)",
    "needle_dia": "Needle Dia",
    "e_mult": "E-Multiplier",
    "density": "Liquid Density",
    "weight": "Fiber Weight",
    "uv_dose": "Cure Dose",
    "pa_table": "PA Table",
    "pump_stall_floor": "Pump-Stall Floor",
    "v_max": "Print Speed Max",
    "v_min": "Min Bend Speed",
    "purge_e": "Purge Amount (E)",
    "uv": "UV Intensity (PWM)",
}

# Units the panel shows that differ from the stored ones (task 8.4, audit U3):
# stored = round(shown x factor, places), places being the stored value's own
# precision, so a stored value shows and comes back unchanged. Files, presets
# and the core keep g/mm, g/mm³, PWM 0-255 and mm/min.
SCALED: dict[str, tuple[float, int]] = {
    "tex": (1e-6, 6),               # tow weight: tex (g/km) -> g/mm
    "g_per_cm3": (1e-3, 5),         # resin density: g/cm³ -> g/mm³
    "uv_percent": (2.55, 0),        # UV power: % -> PWM 0-255 (an integer)
    "per_minute": (60.0, 0),        # purge and approach: mm/s -> mm/min
}
_ADAPTIVE = (("adaptive_layers", True),)

# Sections by preset (UX audit 2026-12-07, U1): the part preset's settings come
# first (Part to Holds & pauses), then the fibre & resin preset's (Fibre & resin,
# Speed), then the machine's, which the panel shows in its own window (U2).
_SECTIONS: tuple[tuple[str, tuple[Setting, ...]], ...] = (
    ("Part", (
        _c("shape", "Shape", SHAPES, "Square/Rectangle", level=S),
        _f("start_x", "Position X", 0, 500, 1, 26.0, 1, "mm"),
        _f("start_y", "Position Y", 0, 500, 1, 40.0, 1, "mm"),
        _f("width", "Width", 1, 500, 1, 135.0, 1, "mm", level=S, shapes=FLAT),
        _f("height", "Height", 1, 500, 1, 25.0, 1, "mm", level=S, shapes=FLAT),
        Setting("custom_outline", "Outline", "", "outline", None, level=S, shapes=CUSTOM),
        _t("drill_holes", "Holes drilled after printing", shapes=CUSTOM, placeholder="hole numbers, e.g. 2, 4"),
        Setting("stl_path", "STL file", "", "file", None, level=S, shapes=STL),
        _f("stl_scale", "STL scale", 0.001, 1000, 1, 1.0, 3, "x", level=S, shapes=STL),
        _f("stl_closing_radius", "Close cracks", 0, 2, 0.01, 0.049, 3, "mm", level=E, shapes=STL),
        _f("stl_stitch", "Stitch holes", 0, 50, 0.5, 5.0, 1, "mm", level=E, shapes=STL),
        _b("stl_islands", "Print separate pieces", shapes=CUSTOM | STL, convert="islands"),
        _f("base_radius", "Outer radius", 1, 200, 1, 20.0, 1, "mm", level=S, shapes=REVOLVE_SHAPES | MUSHROOM),
        _f("stem_height", "Height (Z)", 0.1, 500, 1, 25.0, 1, "mm", level=S, shapes=REVOLVE_SHAPES | MUSHROOM),
        _f("disc_radius", "Top disc radius", 0.1, 200, 1, 15.0, 1, "mm", level=S, shapes=MUSHROOM),
        _f("blade_chord", "Max chord", 5, 500, 5, 80.0, 1, "mm", level=S, shapes=frozenset({BLADE})),
        _f("blade_tip_chord", "Tip chord", 5, 500, 5, 40.0, 1, "mm", level=S, shapes=frozenset({BLADE})),
        _f("blade_thickness", "Airfoil thickness", 5, 60, 1, 21.0, 0, "%", shapes=frozenset({BLADE})),
        _f("blade_twist", "Twist", -90, 90, 1, 12.0, 1, "°", shapes=frozenset({BLADE})),
        _f("blade_pitch", "Pitch", -90, 90, 1, 4.0, 1, "°", shapes=frozenset({BLADE})),
        _c("blade_root_shape", "Root shape", ROOT_SHAPES, "Rectangle", shapes=BLADE_HUB),
        _f("blade_root_length", "Root length", 0, 200, 5, 30.0, 1, "mm", shapes=BLADE_HUB),
        _f("blade_root_width", "Root width", 5, 300, 1, 50.0, 1, "mm", shapes=BLADE_HUB),
        _f("blade_root_thickness", "Root thickness", 5, 300, 1, 28.0, 1, "mm", shapes=BLADE_HUB),
        _i("hub_blades", "Blades", 2, 6, 3, level=S, shapes=frozenset({HUB})),
        _f("hub_shaft", "Shaft hole", 1, 100, 1, 8.0, 1, "mm", level=S, shapes=frozenset({HUB})),
        _i("hub_screw", "Screw size", 2, 12, 4, shapes=frozenset({HUB})),
        _f("hub_thickness", "Disc thickness", 0.5, 50, 0.5, 4.0, 1, "mm", level=S, shapes=frozenset({HUB})),
    )),
    ("Fibre layout", (
        _c("infill_type", "Fibre pattern", INFILL_OPTIONS, INFILL_OPTIONS[0], level=S),
        _i("layers", "Layers", 1, 500, 1, level=S, shapes=FLAT | CUSTOM),
        _t("layup_seq", "Layup (°)", "0", level=S, shapes=LAMINATES, placeholder="e.g. 0, 90, 45, -45"),
        _f("load_angle", "Load direction", -180, 180, 15, 0.0, 1, "°", shapes=LAMINATES),
        _i("tracks_per_layer", "Tracks per layer", 1, 200, 7, level=S),
        _b("fill_solid", "Fill solid", level=S, shapes=LAMINATES),
        _b("fill_centre", "Fill centre", shapes=LAMINATES),
        _i("edge_rings", "Edge rings", 0, 5, 0, level=S, off_text="off", shapes=LAMINATES),
        _b("include_boundary", "Edge loop", shapes=LAMINATES),
        _t("bolt_holes", "Bolt holes", shapes=CUSTOM, placeholder="hole numbers, e.g. 1, 3 (empty: every hole)"),
        _b("wrap_holes", "Wrap holes", shapes=CUSTOM | STL),
        _i("hole_rings", "Hole rings", 1, 5, 2, shapes=CUSTOM | STL),
        _b("fill_pockets", "Fill pockets", shapes=LAMINATES),
        _b("strict_bend_radius", "Strict bend radius", True, shapes=LAMINATES),
        _b("zigzag_respect_radius", "Zigzag turns at min bend radius", level=E, shapes=LAMINATES,
           when=(("strict_bend_radius", False),)),
        _i("brim_rings", "Brim rings", 0, 20, 0, off_text="off", shapes=frozenset({BLADE})),
        _t("height_ranges", "Height ranges", level=E, shapes=LAMINATES,
           placeholder="e.g. 0-1: solid, edge 2; 1-20: serpentine, layup 45/-45"),
    )),
    ("Top & bottom", (
        _i("solid_bottom_layers", "Solid bottom layers", 0, 100, 1, off_text="off", shapes=LAMINATES),
        _i("solid_top_layers", "Solid top layers", 0, 100, 0, off_text="off", shapes=LAMINATES),
        _c("first_layer_infill", "Top & bottom pattern", SKIN_OPTIONS, SAME_AS_OTHER_LAYERS, shapes=LAMINATES,
           convert="same_is_none"),
        _f("first_layer_min_coverage", "First layer coverage target", 0, 100, 5, 0.0, 0, "%", level=E,
           off_text="no check", shapes=LAMINATES, convert="percent"),
    )),
    ("Layers & seams", (
        _f("z_offset", "Nozzle height above the layer", 0, 50, 0.05, 0.2, 2, "mm"),
        _f("anchor_length", "Start anchor", 0, 50, 1, 15.0, 1, "mm"),
        _f("transition_angle", "Layer-change climb angle", 5, 85, 5, 30.0, 0, "°", level=E, shapes=LAMINATES),
        _f("seam_trim_length", "Seam trim", 0, 20, 0.5, 3.0, 1, "mm", level=E, shapes=LAMINATES),
        _f("seam_stagger", "Seam stagger", 0, 360, 5, 0.0, 1, "°", shapes=REVOLVE_SHAPES | FLAT | CUSTOM),
        _b("adaptive_layers", "Adaptive layer height", shapes=REVOLVE_SHAPES),
        _f("layer_height_step", "Layer height step", -20, 20, 0.5, 1.0, 1, "%", level=E, shapes=REVOLVE_SHAPES,
           when=_ADAPTIVE),
        _f("layer_height_limit", "Layer height limit", 0.05, 5, 0.05, 0.3, 2, "mm", level=E,
           shapes=REVOLVE_SHAPES, when=_ADAPTIVE),
    )),
    ("3D moves", (
        _f("overhang_span", "Max unsupported span", 1, 500, 1, 15.0, 1, "mm", shapes=STL),
        _f("v_overhang", "Overhang speed", 0.1, 50, 0.5, 5.0, 1, "mm/s", shapes=STL | MUSHROOM),
        _f("v_z", "Z pull speed", 0.1, 50, 0.5, 2.0, 1, "mm/s", shapes=MUSHROOM),
        _f("dwell", "Top dwell", 0, 30, 0.5, 1.5, 1, "s", shapes=MUSHROOM),
    )),
    ("Holds & pauses", (
        _t("hold_points", "Hold points", placeholder="e.g. 40: 20 s; 80: 30 s, cut"),
        _b("clean_by_distance", "Pause by distance"),
        _f("clean_every_m", "Distance between pauses", 0.1, 1000, 1, 5.0, 1, "m",
           when=(("clean_by_distance", True),)),
        _b("clean_by_time", "Pause by time"),
        _f("clean_every_min", "Time between pauses", 0.5, 1440, 5, 30.0, 1, "min", when=(("clean_by_time", True),)),
        _f("clean_pause_s", "Pause length", 1, 600, 1, 10.0, 0, "s",
           when=(("clean_by_distance", True), ("clean_by_time", True))),
    )),
    ("Fibre & resin", (
        _f("needle_dia", "Needle diameter", 0.01, 5, 0.1, 0.8, 2, "mm"),
        _f("layer_height", "Layer height", 0.01, 5, 0.05, 0.2, 2, "mm", level=S),
        _f("track_gap", "Track gap", 0.05, 20, 0.1, 1.2, 2, "mm", level=S),
        _f("min_radius", "Min bend radius", 0, 50, 0.5, 3.0, 1, "mm", level=S),
        _f("e_mult", "Resin flow", 0.01, 10, 0.1, 1.6, 2, level=E),
        _f("density", "Resin density", 0.01, 1000, 0.1, 1.15, 2, "g/cm³", level=E, convert="g_per_cm3"),
        _f("weight", "Tow weight", 10, 1000000, 10, float(round(0.55 / (math.pi * 39) * 1e6)), 0, "tex", level=E,
           convert="tex"),
        _f("uv_dose", "UV dose needed", 0, 10000, 10, 0.0, 0, "mJ/cm²", level=E, off_text="off"),
        _f("p_advance", "Pressure advance", 0, 50, 0.5, 3.0, 1, "mm", level=E),
        _t("pa_table", "Pressure advance by speed", level=E, placeholder="empty = fixed advance; e.g. 5:1.0, 10:3.0"),
        _f("pump_stall_floor", "Lowest feeding speed", 0, 100, 0.5, 5.0, 1, "mm/s", level=E),
    )),
    ("Speed", (
        _f("v_max", "Print speed", 0.1, 100, 0.5, 10.0, 1, "mm/s", level=S),
        _f("v_min", "Speed in tight bends", 0, 100, 0.5, 5.0, 1, "mm/s"),
        _f("accel", "Acceleration", 0.1, 500, 1, 25.0, 1, "mm/s²", level=E),
        _f("decel", "Deceleration", 0.1, 500, 1, 15.0, 1, "mm/s²", level=E),
    )),
    ("Machine", (
        _f("bed_x", "Bed width (X)", 10, 2000, 10, 180.0, 0, "mm"),
        _f("bed_y", "Bed depth (Y)", 10, 2000, 10, 220.0, 0, "mm"),
        _f("z_max", "Max height (Z)", 1, 2000, 10, 200.0, 0, "mm"),
        _f("bed_margin", "Edge margin", 0, 50, 0.5, 1.0, 1, "mm"),
        _f("uv", "UV power", 0, 100, 1, 88.2, 1, "%", level=E, convert="uv_percent"),
        _f("uv_irradiance", "LED irradiance", 0, 100000, 10, 0.0, 0, "mW/cm²", level=E),
        _f("uv_spot", "LED spot length", 0, 50, 0.5, 0.0, 1, "mm", level=E),
        _f("purge_e", "Purge amount", 0, 100, 1, 15.0, 1, level=E),
        _f("purge_f", "Purge speed", 0.02, 50, 0.1, 1.0, 2, "mm/s", level=E, convert="per_minute"),
        _f("travel_f", "Approach speed", 0.02, 50, 1, 10.0, 2, "mm/s", level=E, convert="per_minute"),
    )),
)


@dataclass(frozen=True)
class Merged:
    """Two settings shown as one row (UX audit 2026-12-07, task 8.5). Both keep
    their keys and values in files; `merged_shown` gives the row's value and
    `merged_split` the settings an edit of the row sets (only what it says:
    switching a pause off keeps its distance)."""
    name: str
    label: str
    keys: tuple[str, str]              # (the value, the switch)
    kind: str                          # see merged_shown
    choices: tuple[str, ...] = ()


BEND_CHOICES = ("Strict", "Zigzag turns only", "Allow tighter")
MERGED: tuple[Merged, ...] = (
    Merged("fill", "Fill", ("tracks_per_layer", "fill_solid"), "solid_or_value"),
    Merged("bend", "Bend radius", ("zigzag_respect_radius", "strict_bend_radius"), "choice", BEND_CHOICES),
    Merged("growth", "Layer height growth", ("layer_height_step", "adaptive_layers"), "switch_and_value"),
    Merged("pause_distance", "Pause by distance", ("clean_every_m", "clean_by_distance"), "off_or_value"),
    Merged("pause_time", "Pause by time", ("clean_every_min", "clean_by_time"), "off_or_value"),
)
MERGED_BY_KEY: dict[str, Merged] = {k: m for m in MERGED for k in m.keys}


def merged_shown(m: Merged, values: dict):
    """The row's value for the two settings' values (as their fields show them):
    solid_or_value: 0 for solid, else the tracks; off_or_value: 0 for off, else
    the value; choice: Strict / Zigzag turns only / Allow tighter;
    switch_and_value: (on, value)."""
    value, switch = values[m.keys[0]], bool(values[m.keys[1]])
    if m.kind == "solid_or_value":
        return 0 if switch else value
    if m.kind == "off_or_value":
        return value if switch else 0
    if m.kind == "choice":
        return m.choices[0] if switch else m.choices[1] if value else m.choices[2]
    return (switch, value)


def merged_split(m: Merged, shown) -> dict:
    """The settings an edit of the row to `shown` sets (inverse of merged_shown)."""
    vk, sk = m.keys
    if m.kind == "solid_or_value":
        return {sk: True} if shown == 0 else {sk: False, vk: shown}
    if m.kind == "off_or_value":
        return {sk: False} if shown == 0 else {sk: True, vk: shown}
    if m.kind == "choice":
        i = m.choices.index(shown)
        return {sk: True} if i == 0 else {sk: False, vk: i == 1}
    on, value = shown
    return {sk: bool(on), vk: value}


def _path(key: str) -> str:
    p = _MACHINE_PATHS.get(key) or config_path(key)
    if p is None:
        raise KeyError(f"setting {key!r} has no config path")
    return p


SETTINGS: tuple[Setting, ...] = tuple(
    Setting(**{**s.__dict__, "section": section, "path": _path(s.key)})
    for section, rows in _SECTIONS for s in rows
)
BY_KEY: dict[str, Setting] = {s.key: s for s in SETTINGS}
SECTIONS: tuple[str, ...] = tuple(name for name, _ in _SECTIONS)


def at_level(level: str) -> tuple[Setting, ...]:
    """The rows shown at a level: simple shows simple rows, advanced shows
    simple and advanced, expert shows all."""
    if level not in LEVELS:
        raise ValueError(f"level must be one of {LEVELS}, not {level!r}")
    upto = LEVELS[: LEVELS.index(level) + 1]
    return tuple(s for s in SETTINGS if s.level in upto)


def to_param(s: Setting, shown):
    """The stored setting for a value as the field shows it."""
    if s.convert == "islands":
        return "all" if shown else "largest"
    if s.convert == "percent":
        return shown / 100.0
    if s.convert == "same_is_none":
        return None if shown in ("", SAME_AS_OTHER_LAYERS) else shown
    if s.convert in SCALED:
        factor, places = SCALED[s.convert]
        stored = round(shown * factor, places)
        return int(stored) if s.convert == "uv_percent" else stored
    return shown


def from_param(s: Setting, stored):
    """The value a field shows for a stored setting (inverse of to_param)."""
    if s.convert == "islands":
        return stored == "all"
    if s.convert == "percent":
        return (stored or 0.0) * 100.0
    if s.convert == "same_is_none":
        return SAME_AS_OTHER_LAYERS if stored in (None, "", "N/A") else stored
    if s.convert in SCALED:
        return round(float(stored or 0.0) / SCALED[s.convert][0], s.decimals or 0)
    return stored


def defaults() -> dict:
    """The starting value of every row as the field shows it, by key."""
    return {s.key: s.default for s in SETTINGS}


def default_params() -> dict:
    """The starting value of every row as stored (parameter files), by key.
    No outline until one is drawn or loaded (as the panel sends it)."""
    return {s.key: to_param(s, s.default) for s in SETTINGS if not (s.kind == "outline" and s.default is None)}


def search(text: str) -> tuple[Setting, ...]:
    """Rows whose label, old label, key or section contains the text (any level)."""
    t = text.strip().lower()
    return tuple(s for s in SETTINGS if t in s.label.lower() or t in s.old.lower() or t in s.key
                 or t in s.section.lower()) if t else ()


def _check():
    keys = [s.key for s in SETTINGS]
    if len(keys) != len(set(keys)):
        raise ValueError("duplicate setting keys")
    for s in SETTINGS:
        if s.level not in LEVELS or s.kind not in KINDS:
            raise ValueError(f"{s.key}: bad level or kind")
        if s.convert not in ("", "islands", "percent", "same_is_none", *SCALED):
            raise ValueError(f"{s.key}: unknown conversion {s.convert!r}")
        if s.kind == "choice" and s.default not in s.choices:
            raise ValueError(f"{s.key}: default not among the choices")
        if s.kind in ("float", "int") and not (s.lo <= s.default <= s.hi):
            raise ValueError(f"{s.key}: default outside its range")
        for k, _v in s.when:
            if k not in BY_KEY:
                raise ValueError(f"{s.key}: 'when' names unknown setting {k!r}")


_check()
