"""Bridge from the flat `sys_config` settings dict (what the GUI's settings
panel sends, the saved parameter files and the golden test cases) to
`ProcessConfig`.

Keys missing from the dict take the model defaults; keys the core does not
use (e.g. `constraint_notes`, `is_3d`, `layup_sequence`, the old
`wall_thickness`, which nothing ever read) are ignored.
"""
from __future__ import annotations

from pydantic import ValidationError

from .config import ConfigError, ProcessConfig

# legacy key -> (section or None for top level, field name)
_FIELD_MAP = {
    # geometry
    "shape": ("geometry", "shape"),
    "width": ("geometry", "width_mm"),
    "height": ("geometry", "height_mm"),
    "include_boundary": ("geometry", "include_boundary"),
    "base_radius": ("geometry", "base_radius_mm"),
    "disc_radius": ("geometry", "disc_radius_mm"),
    "stem_height": ("geometry", "stem_height_mm"),
    "start_x": ("geometry", "start_x_mm"),
    "start_y": ("geometry", "start_y_mm"),
    "stl_path": ("geometry", "stl_path"),
    "stl_islands": ("geometry", "stl_islands"),
    "stl_closing_radius": ("geometry", "stl_closing_radius_mm"),
    "stl_scale": ("geometry", "stl_scale"),
    "stl_stitch": ("geometry", "stl_stitch_mm"),
    "custom_outline": ("geometry", "custom_outline"),
    "custom_holes": ("geometry", "custom_holes"),
    "bolt_holes": ("geometry", "bolt_holes"),
    "drill_holes": ("geometry", "drill_holes"),
    "hole_ring_counts": ("geometry", "hole_ring_counts"),
    "blade_chord": ("geometry", "blade_chord_mm"),
    "blade_tip_chord": ("geometry", "blade_tip_chord_mm"),
    "blade_thickness": ("geometry", "blade_thickness_pct"),
    "blade_twist": ("geometry", "blade_twist_deg"),
    "blade_pitch": ("geometry", "blade_pitch_deg"),
    "blade_root_shape": ("geometry", "blade_root_shape"),
    "blade_root_length": ("geometry", "blade_root_length_mm"),
    "blade_root_width": ("geometry", "blade_root_width_mm"),
    "blade_root_thickness": ("geometry", "blade_root_thickness_mm"),
    "hub_blades": ("geometry", "hub_blades"),
    "hub_shaft": ("geometry", "hub_shaft_mm"),
    "hub_screw": ("geometry", "hub_screw_mm"),
    "hub_thickness": ("geometry", "hub_thickness_mm"),
    # material
    "needle_dia": ("material", "needle_dia_mm"),
    "e_mult": ("material", "e_multiplier"),
    "density": ("material", "density_g_per_mm3"),
    "weight": ("material", "fiber_weight_g_per_mm"),
    "e_const": ("material", "e_const_override"),
    # kinematics
    "v_max": ("kinematics", "v_max_mm_s"),
    "v_min": ("kinematics", "v_min_mm_s"),
    "accel": ("kinematics", "accel_mm_s2"),
    "decel": ("kinematics", "decel_mm_s2"),
    "p_advance": ("kinematics", "pressure_advance_mm"),
    "pump_stall_floor": ("kinematics", "pump_stall_floor_mm_s"),
    "pa_table": ("kinematics", "pressure_advance_table"),
    "v_z": ("kinematics", "v_z_mm_s"),
    "v_overhang": ("kinematics", "v_overhang_mm_s"),
    "dwell": ("kinematics", "dwell_s"),
    # G-code start sequence
    "uv": ("gcode", "uv_pwm"),
    "purge_e": ("gcode", "purge_e"),
    "purge_f": ("gcode", "purge_f_mm_min"),
    "travel_f": ("gcode", "travel_f_mm_min"),
    # process (top level)
    "layers": (None, "layers"),
    "layup_seq": (None, "layup_text"),
    "infill_type": (None, "infill_type"),
    "tracks_per_layer": (None, "tracks_per_layer"),
    "track_gap": (None, "track_gap_mm"),
    "min_radius": (None, "min_radius_mm"),
    "layer_height": (None, "layer_height_mm"),
    "z_offset": (None, "z_offset_mm"),
    "transition_angle": (None, "transition_angle_deg"),
    "seam_trim_length": (None, "seam_trim_mm"),
    "anchor_length": (None, "anchor_length_mm"),
    "seam_stagger": (None, "seam_stagger_deg"),
    "fill_solid": (None, "fill_solid"),
    "first_layer_solid": (None, "first_layer_solid"),
    "first_layer_infill": (None, "first_layer_infill"),
    "first_layer_min_coverage": (None, "first_layer_min_coverage"),
    "solid_bottom_layers": (None, "solid_bottom_layers"),
    "solid_top_layers": (None, "solid_top_layers"),
    "zigzag_respect_radius": (None, "zigzag_respect_radius"),
    "fill_centre": (None, "fill_centre"),
    "strict_bend_radius": (None, "strict_bend_radius"),
    "fill_pockets": (None, "fill_pockets"),
    "uv_dose": (None, "uv_dose_mj_cm2"),
    "uv_irradiance": (None, "uv_irradiance_mw_cm2"),
    "uv_spot": (None, "uv_spot_mm"),
    "load_angle": (None, "load_angle_deg"),
    "overhang_span": (None, "overhang_span_mm"),
    "height_ranges": (None, "height_ranges"),
    "hold_points": (None, "hold_points"),
    "load_case": (None, "load_case"),          # nested dict / None (plan E1)
    "lamina": (None, "lamina"),
    "clean_by_distance": (None, "clean_by_distance"),
    "clean_every_m": (None, "clean_every_m"),
    "clean_by_time": (None, "clean_by_time"),
    "clean_every_min": (None, "clean_every_min"),
    "clean_pause_s": (None, "clean_pause_s"),
    "brim_rings": (None, "brim_rings"),
    "adaptive_layers": (None, "adaptive_layers"),
    "layer_height_step": (None, "layer_height_step_pct"),
    "layer_height_limit": (None, "layer_height_limit_mm"),
    "edge_rings": (None, "edge_rings"),
    "hole_rings": (None, "hole_rings"),
    "wrap_holes": (None, "wrap_holes"),
}


_KEY_FOR = {(section, field): key for key, (section, field) in _FIELD_MAP.items()}


def config_path(key: str) -> str | None:
    """The ProcessConfig field path of a flat (GUI) setting key, such as
    'geometry.width_mm' for 'width' or 'track_gap_mm' for 'track_gap';
    None for a key the core does not read."""
    if key not in _FIELD_MAP:
        return None
    section, field = _FIELD_MAP[key]
    return f"{section}.{field}" if section else field


def legacy_key(path: str) -> str | None:
    """The flat (GUI) setting key for a config field path such as
    'geometry.width_mm' or 'track_gap_mm' (as error messages name them),
    or None."""
    parts = [p for p in str(path).split(".") if p]
    if not parts:
        return None
    if len(parts) == 1:
        return _KEY_FOR.get((None, parts[0]))
    return _KEY_FOR.get((parts[-2], parts[-1])) or _KEY_FOR.get((None, parts[-1]))


def parse_layup(text: str) -> tuple[float, ...]:
    """Comma-separated angles, as the legacy sidebar parsed them: empty or
    unparseable input falls back to (0.0,)."""
    try:
        angles = tuple(float(x.strip()) for x in str(text).split(",") if x.strip())
    except ValueError:
        return (0.0,)
    return angles or (0.0,)


_PATTERN_WORDS = {
    "archimedean": "Archimedean (Concentric Spiral)", "spiral": "Archimedean (Concentric Spiral)",
    "fermat": "Fermat Spiral (Connected Double Spiral)", "serpentine": "Oriented Serpentine",
    "zigzag": "Oriented Serpentine", "hatch": "45° Diagonal Hatch", "corner": "Corner-Step Spiral",
    "corner-step": "Corner-Step Spiral", "auto": "Auto (Best Fit)",
}


def parse_height_ranges(text) -> tuple[dict, ...]:
    """'0-1.5: solid, edge 2; 1.5-20: serpentine, layup 45/-45' -> the height
    ranges as dicts (a list of dicts or models passes through). Each entry:
    from-to (mm above the first layer), then any of a pattern (archimedean,
    fermat, serpentine / zigzag, hatch, corner, auto), 'layup a/b/...',
    'edge N', 'solid' or 'sparse'. Raises ValueError naming the bad entry."""
    if not isinstance(text, str):
        return tuple(r if isinstance(r, dict) else r.model_dump() for r in (text or ()))
    out = []
    for entry in text.split(";"):
        entry = entry.strip()
        if not entry:
            continue
        span, _, rest = entry.partition(":")
        lo, sep, hi = span.strip().partition("-")
        try:
            item = {"from_mm": float(lo), "to_mm": float(hi)}
        except ValueError:
            raise ValueError(f"{entry!r}: start with the heights, from-to in mm, e.g. 0-1.5: solid") from None
        for word in rest.split(","):
            w = " ".join(word.lower().split())
            if not w:
                continue
            if w in _PATTERN_WORDS:
                item["infill_type"] = _PATTERN_WORDS[w]
            elif w.startswith("layup"):
                try:
                    item["layup_deg"] = tuple(float(a) for a in w[5:].replace("/", " ").split())
                except ValueError:
                    raise ValueError(f"{entry!r}: write the layup as angles with slashes, e.g. layup 45/-45") from None
            elif w.startswith("edge"):
                try:
                    item["edge_rings"] = int(w[4:].strip())
                except ValueError:
                    raise ValueError(f"{entry!r}: write the edge rings as a number, e.g. edge 2") from None
            elif w == "solid":
                item["fill_solid"] = True
            elif w == "sparse":
                item["fill_solid"] = False
            else:
                raise ValueError(f"{entry!r}: {word.strip()!r} is not a pattern, 'layup a/b', 'edge N', 'solid' "
                                 f"or 'sparse'")
        out.append(item)
    return tuple(out)


def parse_hold_points(text) -> tuple[dict, ...]:
    """'40: 20 s; 80: 30 s, cut; 120: cut' -> the hold points as dicts (a
    list of dicts or models passes through). Each entry: the height (mm
    above the first layer), then a hold time in seconds ('20', '20 s',
    '20s') and/or 'cut' (pause so the fibre can be cut there). Raises
    ValueError naming the bad entry."""
    if not isinstance(text, str):
        return tuple(r if isinstance(r, dict) else r.model_dump() for r in (text or ()))
    out = []
    for entry in text.split(";"):
        entry = entry.strip()
        if not entry:
            continue
        at, _, rest = entry.partition(":")
        try:
            item = {"at_mm": float(at)}
        except ValueError:
            raise ValueError(f"{entry!r}: start with the height in mm, e.g. 40: 20 s") from None
        for word in rest.replace(",", " ").lower().split():
            if word == "cut":
                item["cut"] = True
            elif word in ("s", "sec", "seconds"):
                continue
            else:
                try:
                    item["seconds"] = float(word.removesuffix("s"))
                except ValueError:
                    raise ValueError(f"{entry!r}: {word!r} is not a hold time (e.g. 20 s) or 'cut'") from None
        out.append(item)
    return tuple(out)


def parse_pa_table(text) -> tuple[tuple[float, float], ...]:
    """'5:1.0, 10:3.0' -> ((5.0, 1.0), (10.0, 3.0)); empty -> ().
    Raises ValueError naming the bad entry."""
    if not isinstance(text, str):
        return tuple((float(v), float(a)) for v, a in (text or ()))
    pairs = []
    for item in text.replace(";", ",").split(","):
        item = item.strip()
        if not item:
            continue
        try:
            v, a = (float(x) for x in item.split(":"))
        except ValueError:
            raise ValueError(f"PA Table entry {item!r} must be speed:advance, e.g. 10:3.0") from None
        pairs.append((v, a))
    return tuple(pairs)


def parse_hole_list(text) -> tuple[int, ...]:
    """'1, 3' -> (1, 3) (hole numbers, as drawn); a list passes through.
    Raises ValueError naming the bad entry."""
    if not isinstance(text, str):
        return tuple(int(k) for k in (text or ()))
    out = []
    for item in text.replace(";", ",").split(","):
        item = item.strip()
        if not item:
            continue
        try:
            out.append(int(item))
        except ValueError:
            raise ValueError(f"Hole number {item!r} must be a whole number, e.g. 1, 3") from None
    return tuple(out)


def to_nested(d: dict, layup=None) -> dict:
    """Legacy flat dict -> nested dict ready for ProcessConfig validation."""
    nested: dict = {"geometry": {}, "material": {}, "kinematics": {}, "gcode": {}}
    for key, value in d.items():
        if key not in _FIELD_MAP:
            continue
        section, field = _FIELD_MAP[key]
        if field == "pressure_advance_table":
            value = parse_pa_table(value)
        if field == "hole_ring_counts":
            value = parse_hole_list(value)
        if field == "height_ranges":
            try:
                value = parse_height_ranges(value)
            except ValueError as exc:      # named by the GUI label, so the field is marked
                raise ValueError(f"Height Ranges: {exc}") from None
        if field in ("bolt_holes", "drill_holes"):
            try:
                value = parse_hole_list(value)
            except ValueError as exc:      # named by the GUI label, so the field is marked
                raise ValueError(f"{'Bolt Holes' if field == 'bolt_holes' else 'Drill After Curing'}: "
                                 f"{exc}") from None
        if field == "hold_points":
            try:
                value = parse_hold_points(value)
            except ValueError as exc:      # named by the GUI label, so the field is marked
                raise ValueError(f"Hold Points: {exc}") from None
        if field == "first_layer_infill" and value in ("", "Same as other layers", "N/A"):
            value = None
        (nested[section] if section else nested)[field] = value
    # The legacy G-code header printed layup_seq with a "0" default.
    nested.setdefault("layup_text", "0")
    if layup is None:
        layup = parse_layup(d.get("layup_seq", "0"))
    nested["layup_deg"] = tuple(float(a) for a in layup) or (0.0,)
    return nested


def from_legacy_dict(d: dict, layup=None) -> ProcessConfig:
    """Build a ProcessConfig from a legacy flat config dict.

    `layup` is the parsed angle sequence the legacy pipeline received as a
    separate argument; if omitted it is parsed from `layup_seq`.
    Raises ConfigError with plain-language messages.
    """
    try:
        return ProcessConfig.model_validate(to_nested(d, layup))
    except ValidationError as exc:
        raise ConfigError.from_validation_error(exc) from exc
