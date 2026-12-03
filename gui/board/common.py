"""The board editor's constants (tools, hints, the guide, canvas colours) and small helpers."""
from __future__ import annotations

from PySide6.QtGui import (
    QColor,
)
from PySide6.QtWidgets import (
    QDoubleSpinBox,
    QFrame,
    QGroupBox,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ..design.icons import set_icon
from ..design.runtime import color as theme_color

MODES = (("Structural: fibre + electronics", "structural"), ("Fibre board only", "fibre"),
         ("Electronics only (ink)", "electronics"),
         ("Embedded: electronics inside the board", "embedded"))
_MIME = "application/x-spcb-part"

TOOLS = (
    ("select", "Select / move", "Click something to select it, drag to move it, R to rotate, Delete to remove"),
    ("rect", "Square board", "Board outline: drag a rectangle"),
    ("rrect", "Rounded board", "Board outline: drag a rectangle with rounded corners (best for fibre)"),
    ("polygon", "Free-shape board", "Board outline: click the corners, double-click to finish"),
    ("hole", "Hole", "Mounting hole: click where it goes"),
    ("trace", "Wire", "Wire: click from pad to pad, double-click to finish"),
    ("pad", "Pad", "Single pad: click where it goes"),
    ("zone", "Zone", "Area: click its corners (filled ink, extra insulation, or keep ink out)"),
    ("footprint", "Part", "Place the part chosen below"),
)

HINTS = {
    "select": "Click a part, wire or hole to select it · drag to move · R rotates 90° (Shift+R the other way) · "
              "Delete removes · drag a part from the list onto the board to add it",
    "rect": "Drag a rectangle for the board outline",
    "rrect": "Drag a rectangle; its corners are rounded so the fibre can follow them",
    "polygon": "Click the corners of your board, double-click (or Enter) to finish · Esc cancels",
    "hole": "Click where a mounting hole goes",
    "trace": "Click on a pad to start the wire, click to add bends, double-click on the other pad to finish · "
             "Esc cancels",
    "pad": "Click where the pad goes",
    "zone": "Click the corners of the area, double-click to finish",
    "footprint": "Click where the part goes",
    "place": "Click on the board to put the part there (or drag it from the list)",
}

GUIDE = """<b>Design a structural PCB in 6 steps</b><ol>
<li><b>Board</b>: type the size and press <i>Make board</i> (or draw your own shape in Advanced).</li>
<li><b>Holes</b>: <i>Add 4 corner holes</i> for screws. The fibre will steer round them.</li>
<li><b>Parts</b>: drag LEDs, resistors, connectors or sensors from the list onto the board.</li>
<li><b>Wires</b>: press <i>Draw wire</i>, click a pad, click where it should bend, double-click on the
other pad. Wires take their name from the pad you start on.</li>
<li><b>Tidy</b>: click to select, drag to move, <b>R</b> rotates, <b>Delete</b> removes, Ctrl+Z undoes.</li>
<li><b>Check &amp; print</b>: fix anything red in <i>Checks</i>, choose what to print, press
<i>Slice</i> in the bar (F5).</li></ol>
Carbon fibre conducts electricity: the slicer puts an insulating layer under every wire for you."""

_HOLE_ROLES = {"steer": "Steer round", "bolt": "Bolt hole (wrap first)", "drill": "Drill after curing"}

_COL: dict[str, QColor] = {}       # canvas colours of the current theme (filled in place)
_COL_ROLES = ("board", "board_edge", "hole", "hole_bolt", "hole_drill", "trace", "trace2", "pad", "pin1",
              "zone_conductor", "zone_dielectric", "zone_keepout", "bridge", "sel", "sel_fill", "draft",
              "link", "grid", "grid10", "label", "vertex", "bg")


def _refresh_colours(_theme=None):
    _COL.update({k: theme_color("pcb_" + k) for k in _COL_ROLES})


_refresh_colours()

WIDTHS = (("Thin (0.6 mm)", 0.6), ("Normal (1.0 mm)", 1.0), ("Wide - power (2.0 mm)", 2.0))




def _spin(lo, hi, val, step=0.1, dec=2, suffix=" mm"):
    w = QDoubleSpinBox()
    w.setRange(lo, hi)
    w.setDecimals(dec)
    w.setSingleStep(step)
    w.setValue(val)
    if suffix:
        w.setSuffix(suffix)
    return w


def _step(n, title):
    box = QGroupBox((f"{n}  {title}" if n != "" else title).replace("&", "&&"))
    box.setObjectName("step")
    lay = QVBoxLayout(box)
    lay.setSpacing(4)
    return box, lay


class StepBox(QFrame):
    """A numbered step of Easy mode (remake plan task 5.4). Its header opens
    and folds it; a step that gets done folds once and says what was done
    (a step the user opens again stays open); undone, it opens."""

    def __init__(self, n, title):
        super().__init__()
        self.setObjectName("stepBox")
        self._title = f"{n}  {title}"
        self._done, self._open, self._summary = False, True, ""
        v = QVBoxLayout(self)
        v.setContentsMargins(6, 4, 6, 6)
        v.setSpacing(4)
        self.head = QPushButton()
        self.head.setObjectName("stepHead")
        self.head.setToolTip("Show or hide this step")
        self.head.clicked.connect(lambda: self.set_open(not self._open))
        v.addWidget(self.head)
        self.body = QWidget()
        self.lay = QVBoxLayout(self.body)
        self.lay.setContentsMargins(0, 0, 0, 0)
        self.lay.setSpacing(4)
        v.addWidget(self.body)
        self._show()

    def is_open(self) -> bool:
        return self._open

    def set_open(self, on: bool) -> None:
        self._open = bool(on)
        self._show()

    def is_done(self) -> bool:
        return self._done

    def summary(self) -> str:
        return self._summary

    def set_done(self, done: bool, summary: str = "") -> None:
        done = bool(done)
        self._summary = summary if done else ""
        if done != self._done:
            self._done, self._open = done, not done
        self._show()

    def _show(self):
        self.body.setVisible(self._open)
        tail = f"  ·  {self._summary}" if self._done and self._summary else ""
        self.head.setText((self._title + tail).replace("&", "&&"))      # "&" is not a mnemonic here
        state = "done" if self._done else "not done"
        self.head.setAccessibleName(f"Step {self._title.strip()}, {state}, {'open' if self._open else 'folded'}")
        set_icon(self.head, "done" if self._done else ("fold-up" if self._open else "fold-down"),
                 role="ok" if self._done else "text_muted")


def _slice_hint() -> QLabel:
    lbl = QLabel("Slice in the bar (F5) makes the toolpaths and opens them in Preview.")
    lbl.setObjectName("hint")
    lbl.setWordWrap(True)
    return lbl


def _next_ref(ref: str) -> str:
    head = ref.rstrip("0123456789")
    tail = ref[len(head):]
    return f"{head}{int(tail) + 1}" if tail else f"{ref}2"


def _ohms(r):
    return f"{r * 1000:.1f} mΩ" if r < 1 else f"{r:.2f} Ω" if r < 1000 else f"{r / 1000:.2f} kΩ"
