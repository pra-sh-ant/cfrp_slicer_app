"""Design tokens: every colour, size and spacing the app draws with.

No Qt here, so the tokens can be checked (contrast, coverage) without a
display. A theme is a set of named roles; widgets ask for a role, never a
colour. Colours are CSS hex: ``#rrggbb`` or ``#rrggbbaa`` (alpha last).

Two themes, DARK and LIGHT, with the same roles. ``CONTRAST_PAIRS`` names
the text/background pairs that must reach WCAG AA; the test suite checks
them in both themes.
"""
from __future__ import annotations

from dataclasses import dataclass, fields

# --- scales (the same in both themes) ----------------------------------------
SPACE = (4, 8, 12, 16, 24)          # px; use these, not other values
RADIUS = (4, 8)                     # px; controls, then cards and pills
TYPE = {"small": 11, "body": 13, "title": 15, "heading": 18}   # px
CONTROL_MIN_H = 24                  # px; smallest clickable control
INDICATOR = 16                      # px; check box and radio indicator


@dataclass(frozen=True)
class Theme:
    name: str
    # surfaces, from back to front
    bg: str                 # window background
    surface: str            # section headers, tabs, toolbars
    surface_alt: str        # section bodies, list backgrounds
    surface_raised: str     # tooltips, menus, popups
    surface_input: str      # edit fields
    surface_sunken: str     # status bar, menu bar, logs
    hover: str              # hover fill on buttons and items
    selected: str           # selected item fill
    # lines
    border: str             # decorative lines (separators, panes)
    border_control: str     # outline of a control; >= 3:1 on bg (WCAG 1.4.11)
    # text
    text: str
    text_strong: str        # titles, selected tab
    text_muted: str         # hints, secondary labels; still >= 4.5:1
    text_disabled: str      # disabled text (exempt from contrast rules)
    # accent
    accent: str             # focus rings, indicators, slider handles
    accent_fill: str        # primary button fill and checked fills
    accent_hover: str
    on_accent: str          # text on accent_fill; >= 4.5:1
    selection: str          # text selection background
    # status: foreground (text/icons) and a tinted background
    ok: str
    ok_bg: str
    warn: str
    warn_bg: str
    error: str
    error_bg: str
    info: str
    info_bg: str
    neutral: str
    neutral_bg: str
    on_warn: str            # glyph drawn on a warn fill (caution icon)
    log_text: str           # text in the log console
    # drawn widgets
    viewer_bg: str
    viewer_text: str
    track: str              # slider grooves
    handle: str             # range-slider knob fill
    preview_paper: str      # bed-map SVG backdrop (always light: printed maps)
    # PCB canvas
    pcb_bg: str
    pcb_board: str
    pcb_board_edge: str
    pcb_hole: str
    pcb_hole_bolt: str
    pcb_hole_drill: str
    pcb_trace: str
    pcb_trace2: str
    pcb_pad: str
    pcb_pin1: str
    pcb_zone_conductor: str
    pcb_zone_dielectric: str
    pcb_zone_keepout: str
    pcb_bridge: str
    pcb_sel: str
    pcb_sel_fill: str
    pcb_draft: str
    pcb_link: str
    pcb_grid: str
    pcb_grid10: str
    pcb_label: str
    pcb_vertex: str

    def roles(self) -> dict[str, str]:
        return {f.name: getattr(self, f.name) for f in fields(self) if f.name != "name"}


DARK = Theme(
    name="dark",
    bg="#13131d", surface="#1c1c2c", surface_alt="#171724", surface_raised="#232336",
    surface_input="#1d1d2e", surface_sunken="#0f0f18", hover="#2a2a46", selected="#2c3a66",
    border="#2a2a40", border_control="#666b90",
    text="#d4d6e6", text_strong="#eceeff", text_muted="#9599bb", text_disabled="#5a5c74",
    accent="#6b98f2", accent_fill="#3b63c9", accent_hover="#4a71d6", on_accent="#ffffff",
    selection="#3d5bb5",
    ok="#4ade80", ok_bg="#143d22", warn="#fbbf24", warn_bg="#3d3014",
    error="#f87171", error_bg="#3d1414", info="#93c5fd", info_bg="#14263d",
    neutral="#a3a6bd", neutral_bg="#2d2d40", on_warn="#1b1b28", log_text="#a8f0a8",
    viewer_bg="#15151f", viewer_text="#c0c4dc", track="#2a2a40", handle="#e8ecff",
    preview_paper="#f4f4f0",
    pcb_bg="#15151f", pcb_board="#2b2f38", pcb_board_edge="#8d96b8", pcb_hole="#0d0d12",
    pcb_hole_bolt="#e8b04a", pcb_hole_drill="#d9534f", pcb_trace="#c9cdd8", pcb_trace2="#e7a7ff",
    pcb_pad="#e2c26a", pcb_pin1="#ff7a59", pcb_zone_conductor="#c9cdd85a",
    pcb_zone_dielectric="#4cc89646", pcb_zone_keepout="#f05a5a3c", pcb_bridge="#4cc89696",
    pcb_sel="#5b8def", pcb_sel_fill="#5b8def1e", pcb_draft="#f5b942", pcb_link="#f5b942c8",
    pcb_grid="#ffffff12", pcb_grid10="#ffffff26", pcb_label="#9aa3c8", pcb_vertex="#e8ecff",
)

LIGHT = Theme(
    name="light",
    bg="#f5f6fa", surface="#e9ebf3", surface_alt="#fbfbfd", surface_raised="#ffffff",
    surface_input="#ffffff", surface_sunken="#e3e6ef", hover="#dde2f2", selected="#cfdaf7",
    border="#d3d7e3", border_control="#7f859e",
    text="#1e2131", text_strong="#0b0d18", text_muted="#545a73", text_disabled="#a2a6b8",
    accent="#2e5fd1", accent_fill="#2e5fd1", accent_hover="#2752b8", on_accent="#ffffff",
    selection="#b8ccf5",
    ok="#17703f", ok_bg="#dcf3e5", warn="#8a5a00", warn_bg="#fbf0d4",
    error="#b42f25", error_bg="#fbe1de", info="#1f59b5", info_bg="#dde8fb",
    neutral="#555a70", neutral_bg="#e4e6ee", on_warn="#1b1b28", log_text="#145a2a",
    viewer_bg="#e8eaf1", viewer_text="#2a2e42", track="#cfd3e0", handle="#ffffff",
    preview_paper="#f4f4f0",
    pcb_bg="#e8eaf1", pcb_board="#3a3f4a", pcb_board_edge="#59607e", pcb_hole="#f5f6fa",
    pcb_hole_bolt="#c98a12", pcb_hole_drill="#c0392b", pcb_trace="#d7dbe6", pcb_trace2="#d58bf2",
    pcb_pad="#e2c26a", pcb_pin1="#ff7a59", pcb_zone_conductor="#c9cdd866",
    pcb_zone_dielectric="#2fa8785a", pcb_zone_keepout="#e0404050", pcb_bridge="#2fa878a0",
    pcb_sel="#2e5fd1", pcb_sel_fill="#2e5fd126", pcb_draft="#c98a12", pcb_link="#c98a12d0",
    pcb_grid="#1e213114", pcb_grid10="#1e21312e", pcb_label="#3e4563", pcb_vertex="#ffffff",
)

THEMES = {"dark": DARK, "light": LIGHT}

# (foreground role, background role, minimum ratio). Text 4.5:1, controls 3:1.
CONTRAST_PAIRS = (
    ("text", "bg", 4.5), ("text", "surface", 4.5), ("text", "surface_alt", 4.5),
    ("text", "surface_input", 4.5), ("text", "surface_raised", 4.5), ("text", "hover", 4.5),
    ("text", "selected", 4.5), ("text_strong", "surface", 4.5),
    ("text_muted", "bg", 4.5), ("text_muted", "surface", 4.5), ("text_muted", "surface_alt", 4.5),
    ("text_muted", "surface_sunken", 4.5),
    ("on_accent", "accent_fill", 4.5), ("on_accent", "accent_hover", 4.5),
    ("ok", "bg", 4.5), ("warn", "bg", 4.5), ("error", "bg", 4.5), ("info", "bg", 4.5),
    ("ok", "surface_alt", 4.5), ("warn", "surface_alt", 4.5), ("error", "surface_alt", 4.5),
    ("info", "surface_alt", 4.5),
    ("ok", "ok_bg", 4.5), ("warn", "warn_bg", 4.5), ("error", "error_bg", 4.5), ("info", "info_bg", 4.5),
    ("neutral", "neutral_bg", 4.5), ("log_text", "surface_sunken", 4.5),
    ("viewer_text", "viewer_bg", 4.5),
    ("border_control", "bg", 3.0), ("border_control", "surface_input", 3.0),
    ("accent", "bg", 3.0), ("accent", "surface_input", 3.0),
)


def rgba(hex_colour: str) -> tuple[int, int, int, int]:
    """'#rrggbb' or '#rrggbbaa' -> (r, g, b, a), 0-255."""
    h = hex_colour.lstrip("#")
    if len(h) not in (6, 8):
        raise ValueError(f"not a #rrggbb[aa] colour: {hex_colour!r}")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return r, g, b, int(h[6:8], 16) if len(h) == 8 else 255


def luminance(hex_colour: str) -> float:
    """WCAG 2 relative luminance."""
    def lin(c):
        c /= 255.0
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b, _a = rgba(hex_colour)
    return 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b)


def contrast(fg: str, bg: str) -> float:
    """WCAG 2 contrast ratio of two opaque colours (1 to 21)."""
    a, b = sorted((luminance(fg), luminance(bg)), reverse=True)
    return (a + 0.05) / (b + 0.05)


def failing_pairs(theme: Theme) -> list[str]:
    """Pairs in CONTRAST_PAIRS that miss their ratio, as readable lines."""
    roles = theme.roles()
    out = []
    for fg, bg, need in CONTRAST_PAIRS:
        got = contrast(roles[fg], roles[bg])
        if got < need:
            out.append(f"{theme.name}: {fg} {roles[fg]} on {bg} {roles[bg]} is {got:.2f}:1, needs {need}:1")
    return out
