"""The Selected panel of the board editor (the Ink settings: `ink_settings`)."""
from __future__ import annotations

from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSpinBox,
    QWidget,
)

from cfrp_core.diw import drc
from cfrp_core.diw import edit as ed

from ..design.icons import set_icon
from .common import (
    _HOLE_ROLES,
    _ohms,
    _spin,
)

_PROP_TIPS = {("trace", "width_mm"): "Printed width of this wire",
              ("pad", "w_mm"): "Width of this pad", ("pad", "h_mm"): "Height of this pad",
              ("hole", "d_mm"): "Diameter of this hole"}


class BoardInspector:
    """PcbEditor methods: the Selected panel of the board editor."""

    # ------------------------------------------------------------------
    # Properties of the selection
    # ------------------------------------------------------------------
    def _show_props(self):
        while self.prop_form.rowCount():
            self.prop_form.removeRow(0)
        if not self._sel:
            self.prop_box.setTitle("Selected")
            lbl = QLabel("Nothing selected. Click a part, wire or hole on the board.")
            lbl.setObjectName("hint")
            lbl.setWordWrap(True)
            self.prop_form.addRow(lbl)
            return
        kind, key = self._sel
        d = self.design
        if kind == "outline":
            self.prop_box.setTitle("Selected: board outline")
            lbl = QLabel("Drag a white square to move a corner · double-click an edge to add a corner · "
                         "right-click a corner to remove it")
            lbl.setWordWrap(True)
            self.prop_form.addRow(lbl)
            self.prop_form.addRow("Corners", QLabel(str(len(d.outline))))
            return
        if len(self._items()) > 1:
            self.prop_box.setTitle(f"Selected: {len(self._items())} items")
            row = QHBoxLayout()
            for label, cb, tip in (("Rotate 90°", lambda: self.rotate_selected(90), "Rotate 90° (R; Shift+R back)"),
                                   ("Duplicate", self.duplicate_selected, "Copy and paste them (Ctrl+D)"),
                                   ("Delete", self.delete_selected, "Remove them (Delete)")):
                b = QPushButton(label)
                b.setToolTip(tip)
                b.clicked.connect(cb)
                row.addWidget(b)
            holder = QWidget()
            holder.setLayout(row)
            self.prop_form.addRow(holder)
            lbl = QLabel("Drag any of them to move them all together.")
            lbl.setObjectName("hint")
            self.prop_form.addRow(lbl)
            return
        names = {"part": "Part", "trace": "Wire", "pad": "Pad", "hole": "Hole", "zone": "Area"}
        self.prop_box.setTitle(f"Selected: {names[kind]} {key if kind == 'part' else key + 1}")
        cx, cy = ed.centre(d, self._sel)
        self.prop_form.addRow("Position", QLabel(f"X {cx:.1f}  Y {cy:.1f} mm"))
        row = QHBoxLayout()
        b = QPushButton("Rotate 90°")
        set_icon(b, "rotate")
        b.setToolTip("Rotate 90° (R; Shift+R back)")
        b.clicked.connect(lambda: self.rotate_selected(90))
        b.setEnabled(kind != "hole")
        row.addWidget(b)
        b = QPushButton("Delete")
        b.setToolTip("Remove it (Delete)")
        b.clicked.connect(self.delete_selected)
        row.addWidget(b)
        holder = QWidget()
        holder.setLayout(row)
        self.prop_form.addRow(holder)
        if kind == "part":
            pads = [d.pads[i] for i in ed.part_pads(d, key)]
            self.prop_form.addRow("Pads", QLabel(", ".join(f"{p.name} ({p.net or 'no net'})" for p in pads)))
            return
        field = {"trace": "traces", "pad": "pads", "hole": "holes", "zone": "zones"}[kind]
        item = getattr(d, field)[key]

        def setter(attr, cast=float):
            def apply(value):
                cur = list(getattr(self.design, field))
                try:
                    cur[key] = cur[key].model_copy(update={attr: cast(value)})
                except Exception:
                    return
                self.commit(self.design.model_copy(update={field: tuple(cur)}))
            return apply

        def num(attr, label, lo=0.05, hi=500.0):
            w = _spin(lo, hi, float(getattr(item, attr)))
            w.setToolTip(_PROP_TIPS[kind, attr])
            w.setKeyboardTracking(False)
            w.valueChanged.connect(setter(attr))
            self.prop_form.addRow(label, w)

        if kind == "trace":
            num("width_mm", "Width", 0.05, 50)
            r = drc(self.design, self.diw_config())["traces"][key]
            self.prop_form.addRow("Length", QLabel(f"{r['length_mm']:.1f} mm"))
            self.prop_form.addRow("Resistance", QLabel(f"about {_ohms(r['resistance_ohm'])}"))
            self.prop_form.addRow("Carries up to", QLabel(f"about {r['capacity_a']:.2g} A"))
            if self.advanced:
                lvl = QComboBox()
                lvl.addItems(["1 (on the insulation)", "2 (crossover)"])
                lvl.setCurrentIndex(item.level - 1)
                lvl.setToolTip("Level 2 may cross other nets' wires over a printed insulating bridge.")
                lvl.currentIndexChanged.connect(lambda i: setter("level", int)(i + 1))
                self.prop_form.addRow("Level", lvl)
                cur = _spin(0, 100, float(item.current_a), 0.1, 2, " A")
                cur.setSpecialValueText("not checked")
                cur.setToolTip("Current this wire must carry: the check warns if it would overheat.")
                cur.setKeyboardTracking(False)
                cur.valueChanged.connect(setter("current_a"))
                self.prop_form.addRow("Current", cur)
                if item.current_a > 0:
                    self.prop_form.addRow("Voltage drop", QLabel(f"{r['drop_v'] * 1000:.0f} mV, "
                                                                 f"{r['power_w'] * 1000:.0f} mW"))
        elif kind == "pad":
            num("w_mm", "Width", 0.05, 50)
            num("h_mm", "Height", 0.05, 50)
        elif kind == "hole":
            num("d_mm", "Diameter", 0.1, 100)
            role = QComboBox()
            role.addItems(list(_HOLE_ROLES.values()))
            role.setCurrentIndex(list(_HOLE_ROLES).index(item.fibre))
            role.setToolTip("For the fibre (layer recipe): a bolt hole is wrapped first at layer changes "
                            "(Wrap Holes); a drill-after hole is printed over and drilled after curing.")
            role.currentIndexChanged.connect(lambda i: setter("fibre", str)(list(_HOLE_ROLES)[i]))
            self.prop_form.addRow("Fibre", role)
            rings = QSpinBox()
            rings.setRange(0, 5)
            rings.setValue(int(item.rings))
            rings.setSpecialValueText("Hole Rings")
            rings.setToolTip("Laps a wrap gives this hole (Wrap Holes); Hole Rings = the part's setting.")
            rings.setKeyboardTracking(False)
            rings.valueChanged.connect(setter("rings", int))
            self.prop_form.addRow("Rings", rings)
        if hasattr(item, "net") and self.advanced:
            e = QLineEdit(item.net)
            e.setToolTip("Signal name: items with the same name belong together; different names that "
                         "touch are reported as a short")
            e.editingFinished.connect(lambda: setter("net", str)(e.text().strip()))
            self.prop_form.addRow("Net", e)
