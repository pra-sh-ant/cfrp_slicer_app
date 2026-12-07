"""Which ink settings apply, with the reason when one does not (remake plan
task 8.6; the part's rules are `cfrp_core.capabilities.field_states`).

Keys are the ink settings' keys (`cfrp_app.ink_schema`); a key that is not
in the result always applies.
"""
from __future__ import annotations

from ..capabilities import ON, OptionState
from .config import DiwConfig

_VALVE = "Only for pneumatic (valve) dispensing."
_VOLUMETRIC = "Only for volumetric dispensing."
_NO_INSULATION = "Insulation is off."
_NO_UV = "UV cure between layers is off."
_NO_CROSSOVER = "No crossover wires (level 2) on this board."
# Each ink head has its own: the one-head fields give way to them.
PER_HEAD = ("dispense_on", "dispense_off", "tool_select", "tool_offset_x", "tool_offset_y", "tool_offset_z",
            "uv_on", "uv_off", "uv_cure_s")


def _off(reason: str) -> OptionState:
    return OptionState(False, reason)


def ink_states(cfg: DiwConfig, mode: str, crossovers: bool = False) -> dict[str, OptionState]:
    """The ink settings' states for `cfg`, the board's print mode (structural,
    fibre, electronics, embedded) and whether it has level-2 wires."""
    pneumatic = cfg.dispense == "pneumatic"
    s: dict[str, OptionState] = {}
    commands = _off("Volumetric dispensing uses the E axis, not valve commands.")
    s["dispense_on"] = s["dispense_off"] = ON if pneumatic else commands
    for key in ("on_delay", "off_delay", "stop_early"):
        s[key] = ON if pneumatic else _off(_VALVE)
    for key in ("e_per_mm3", "prime_e", "retract_e"):
        s[key] = _off(_VOLUMETRIC) if pneumatic else ON
    for key in ("dielectric_layers", "dielectric_margin", "insulation_coverage", "min_insulation_overlap"):
        s[key] = ON if cfg.dielectric else _off(_NO_INSULATION)
    s["encapsulation_layers"] = ON if cfg.encapsulate else _off("Covering is off.")
    s["surface_z"] = (ON if mode == "electronics"
                      else _off("Only for Electronics only: otherwise the ink goes on the fibre board's top."))
    s["embed_after"] = ON if mode == "embedded" else _off("Only for the Embedded print mode.")
    s["carbon"] = (ON if mode == "electronics"
                   else _off("Set by the print mode: a structural, fibre or embedded board is carbon fibre, "
                             "so it conducts."))
    for key in ("uv_cure_s", "uv_on", "uv_off"):
        s[key] = ON if cfg.uv_cure_between_layers else _off(_NO_UV)
    for key in ("bridge_layers", "bridge_margin"):
        s[key] = ON if crossovers else _off(_NO_CROSSOVER)
    if cfg.heads:
        n = len(cfg.heads)
        why = (f"This ink process has {n} ink head{'s' if n != 1 else ''}, each with its own tool, offset, "
               "valve and cure commands: set them under Ink heads.")
        for key in PER_HEAD:
            s[key] = _off(why)
    return s


__all__ = ["PER_HEAD", "ink_states"]
