"""Board's ink settings as data (UX audit 2026-12-07 section 2.8, remake plan
task 8.6), like `cfrp_app.schema` for the part: every setting's label,
section, level, kind, range and the `DiwConfig` field it sets. No Qt here:
the Board's Ink settings form (`gui/board/ink_form.py`) is built from these
rows, and the greying rules are in the core (`cfrp_core.diw.states`).

The machine's ink commands (valve, tool, head offset, UV commands, the pause
before the ink) are in the "Machine" section, shown in their own window with
the ink heads. They are still `DiwConfig` fields, so projects, ink presets and
G-code are unchanged.
"""
from __future__ import annotations

from dataclasses import dataclass

from cfrp_core.diw import DiwConfig
from cfrp_core.diw.presets import DIELECTRIC_PRESETS

from .schema import LEVELS

SECTIONS = ("The build", "Ink & insulation", "Lines", "Spacing & checks", "Speeds", "Dispensing",
            "Curing & drying", "Machine")
WINDOWED = "Machine"          # its own window, with the ink heads
KEEP = "(keep)"               # Insulation material: leave the values as they are
COVERAGE_NAMES = {"wires": "under the wires", "board": "whole board"}


@dataclass(frozen=True)
class InkSetting:
    key: str                       # its name; also its help key unless help_key says otherwise
    label: str
    section: str
    level: str
    kind: str                      # float | int | bool | choice | text
    field: str = ""                # the DiwConfig field ("" = fills others: Insulation material)
    lo: float = 0.0
    hi: float = 0.0
    step: float = 1.0
    decimals: int = 2
    unit: str = ""
    choices: tuple[str, ...] = ()
    off_text: str = ""             # what the field says at its lowest value
    modes: tuple[str, ...] | None = None   # print modes it is listed for (None = all)
    help_key: str = ""
    index: int = -1                # one part of a tuple field (Head offset X / Y / Z)
    old: str = ""                  # the label before task 8.6 (search finds it)

    @property
    def help(self) -> str:
        return self.help_key or self.key

    @property
    def default(self):
        if not self.field:
            return KEEP
        value = getattr(DiwConfig(), self.field)
        if self.index >= 0:
            value = value[self.index]
        if self.kind == "text" and not isinstance(value, str):
            return f"{value:g}"
        return value


def _f(key, label, section, level, field, lo, hi, step=0.1, decimals=2, unit="mm", **kw):
    return InkSetting(key, label, section, level, "float", field, lo, hi, step, decimals, unit, **kw)


def _i(key, label, section, level, field, lo, hi, unit="", **kw):
    return InkSetting(key, label, section, level, "int", field, lo, hi, 1, 0, unit, **kw)


def _b(key, label, section, level, field, **kw):
    return InkSetting(key, label, section, level, "bool", field, **kw)


def _t(key, label, section, level, field, **kw):
    return InkSetting(key, label, section, level, "text", field, **kw)


_B, _I, _L, _S, _V, _D, _C, _M = SECTIONS
SETTINGS: tuple[InkSetting, ...] = (
    # The build: set by the print mode; listed where the mode asks for them
    _b("carbon", "Board is carbon fibre", _B, "simple", "substrate_conductive", modes=("electronics",),
       old="Board is carbon fibre (conducts)"),
    _f("surface_z", "Surface height", _B, "simple", "surface_z_mm", 0, 500, modes=("electronics",)),
    _i("embed_after", "Embed after layer", _B, "simple", "embed_after_layer", 0, 500, off_text="middle",
       modes=("embedded",)),
    # Ink & insulation
    InkSetting("diel_preset", "Insulation material", _I, "simple", "choice", choices=(KEEP, *DIELECTRIC_PRESETS)),
    _i("conductor_layers", "Ink layers", _I, "simple", "conductor_layers", 1, 10),
    _b("dielectric", "Insulate under the ink", _I, "simple", "dielectric"),
    _i("dielectric_layers", "Insulation layers", _I, "advanced", "dielectric_layers", 0, 10),
    InkSetting("insulation_coverage", "Insulation covers", _I, "advanced", "choice", "insulation_coverage",
               choices=tuple(COVERAGE_NAMES)),
    _f("dielectric_margin", "Insulation margin", _I, "advanced", "dielectric_margin_mm", 0, 10),
    _b("encapsulate", "Cover the wires", _I, "simple", "encapsulate", old="Cover the wires (encapsulate)"),
    _i("encapsulation_layers", "Cover layers", _I, "advanced", "encapsulation_layers", 1, 10),
    # Lines
    _f("nozzle", "Needle", _L, "advanced", "nozzle_mm", 0.05, 3, 0.01),
    _f("line_width", "Line width", _L, "simple", "line_width_mm", 0.05, 5, 0.05),
    _f("layer_height", "Layer height", _L, "advanced", "layer_height_mm", 0.02, 3, 0.05),
    _f("spread_factor", "Bead spread", _L, "expert", "spread_factor", 1.0, 3.0, 0.05, unit="x"),
    # Spacing & checks
    _f("clearance", "Wire spacing", _S, "simple", "clearance_mm", 0, 5, 0.05),
    _f("edge_clearance", "Edge spacing", _S, "advanced", "edge_clearance_mm", 0, 10),
    _f("min_insulation_overlap", "Ink inside insulation", _S, "advanced", "min_insulation_overlap_mm", 0, 5, 0.05),
    _f("max_current_density", "Max current density", _S, "expert", "max_current_density_a_mm2", 0.1, 500, 1, 1,
       "A/mm²"),
    _t("resistivity", "Resistivity", _S, "expert", "resistivity_ohm_mm", unit="Ω·mm", old="Resistivity Ω·mm"),
    _f("cured_ratio", "Cure shrink", _S, "expert", "cured_thickness_ratio", 0.05, 1.0, 0.05, unit=""),
    _i("bridge_layers", "Crossover layers", _S, "advanced", "bridge_layers", 1, 10),
    _f("bridge_margin", "Crossover overlap", _S, "advanced", "bridge_margin_mm", 0, 5, 0.05),
    # Speeds
    _f("speed_conductor", "Ink speed", _V, "advanced", "speed_conductor_mm_s", 0.1, 100, 0.5, 1, "mm/s"),
    _f("speed_dielectric", "Insulation speed", _V, "advanced", "speed_dielectric_mm_s", 0.1, 100, 0.5, 1, "mm/s"),
    _f("travel_speed", "Travel speed", _V, "expert", "travel_speed_mm_s", 1, 300, 1, 0, "mm/s"),
    _f("z_hop", "Lift between lines", _V, "expert", "z_hop_mm", 0, 20),
    # Dispensing
    InkSetting("dispense", "Dispense", _D, "advanced", "choice", "dispense", choices=("pneumatic", "volumetric")),
    _i("on_delay", "Open delay", _D, "expert", "on_delay_ms", 0, 5000, "ms"),
    _i("off_delay", "Close delay", _D, "expert", "off_delay_ms", 0, 5000, "ms"),
    _f("stop_early", "Close valve early", _D, "expert", "stop_early_mm", 0, 10),
    _f("e_per_mm3", "E per mm³", _D, "expert", "e_per_mm3", 0.0001, 1000, 0.01, 4, ""),
    _f("prime_e", "Prime at start", _D, "expert", "prime_e", 0, 10, 0.01, 3, ""),
    _f("retract_e", "Retract at end", _D, "expert", "retract_e", 0, 10, 0.01, 3, ""),
    # Curing & drying
    _b("uv_cure", "UV cure between layers", _C, "advanced", "uv_cure_between_layers",
       old="UV cure between ink layers"),
    _f("uv_cure_s", "UV cure time", _C, "advanced", "uv_cure_s", 0, 120, 0.5, 1, "s"),
    _f("layer_wait", "Dry between layers", _C, "advanced", "layer_wait_s", 0, 600, 1, 0, "s"),
    # Machine: the printer's commands for the ink head (their own window)
    _t("dispense_on", "Valve on", _M, "advanced", "dispense_on"),
    _t("dispense_off", "Valve off", _M, "advanced", "dispense_off"),
    _t("tool_select", "Tool command", _M, "advanced", "tool_select"),
    _f("tool_offset_x", "Head offset X", _M, "advanced", "tool_offset", -500, 500, help_key="tool_offset", index=0),
    _f("tool_offset_y", "Head offset Y", _M, "advanced", "tool_offset", -500, 500, help_key="tool_offset", index=1),
    _f("tool_offset_z", "Head offset Z", _M, "advanced", "tool_offset", -100, 100, help_key="tool_offset", index=2),
    _b("pause_before", "Pause before ink", _M, "advanced", "pause_before",
       old="Pause before ink (cut fibre, swap head)"),
    _t("uv_on", "UV on command", _M, "advanced", "uv_cure_on"),
    _t("uv_off", "UV off command", _M, "advanced", "uv_cure_off"),
)
BY_KEY: dict[str, InkSetting] = {s.key: s for s in SETTINGS}


def listed(s: InkSetting, level: str, mode: str, text: str = "", helps: dict | None = None) -> bool:
    """Whether the Ink settings list `s`: for this print mode, and at this level
    or (with a search) whenever its label, old label, key or help matches."""
    if s.modes is not None and mode not in s.modes:
        return False
    text = text.strip().lower()
    if text:
        return (text in s.label.lower() or text in s.old.lower() or text in s.key
                or text in (helps or {}).get(s.help, "").lower())
    return LEVELS.index(s.level) <= LEVELS.index(level)


def values(cfg: DiwConfig) -> dict:
    """Each row's value in `cfg` (Insulation material: "(keep)")."""
    out = {}
    for s in SETTINGS:
        if not s.field:
            out[s.key] = KEEP
            continue
        v = getattr(cfg, s.field)
        if s.index >= 0:
            v = v[s.index]
        out[s.key] = f"{v:g}" if s.kind == "text" and not isinstance(v, str) else v
    return out


def _check() -> None:
    assert len(BY_KEY) == len(SETTINGS), "duplicate ink setting keys"
    fields = DiwConfig.model_fields
    for s in SETTINGS:
        assert s.section in SECTIONS and s.level in LEVELS, s.key
        assert not s.field or s.field in fields, s.key
        assert s.kind != "choice" or s.default in s.choices, s.key


_check()
