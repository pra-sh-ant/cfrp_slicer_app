"""Board files, generated patterns (meander, IDE, coil), DXF / netlist and slicing."""
from __future__ import annotations

from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QLineEdit,
    QMessageBox,
    QSpinBox,
)

from cfrp_core.diw import (
    BoardDesign,
    example_board,
    interdigitated,
    load_design,
    meander,
    save_design,
    spiral_coil,
)

from .common import (
    _spin,
)


class BoardFiles:
    """PcbEditor methods: board files, generated patterns (meander, IDE, coil), DXF / netlist and slicing."""

    # ------------------------------------------------------------------
    # Files, generators, slicing
    # ------------------------------------------------------------------
    def new_design(self):
        self._sel = None
        self.commit(BoardDesign())
        self._show_props()
        self.fit()

    def load_example(self):
        self._sel = None
        self.commit(example_board())
        self._show_props()
        self.fit()

    def open_design(self, path=None):
        if not path:
            path, _ = QFileDialog.getOpenFileName(self, "Open board", "", "Structural PCB (*.spcb.json *.json)")
        if not path:
            return
        try:
            d = load_design(path)
        except Exception as exc:
            QMessageBox.critical(self, "Open failed", str(exc))
            return
        self.path = path
        self._sel = None
        self.commit(d)
        self._show_props()
        self.fit()

    def save_design_as(self, path=None):
        if not path:
            path, _ = QFileDialog.getSaveFileName(self, "Save board", self.path or "board.spcb.json",
                                                  "Structural PCB (*.spcb.json)")
        if path:
            save_design(self.design, path)
            self.path = path

    def _params_dialog(self, title, fields):
        dlg = QDialog(self)
        dlg.setWindowTitle(title)
        form = QFormLayout(dlg)
        widgets = {}
        for key, label, val in fields:
            if isinstance(val, str):
                w = QLineEdit(val)
            elif isinstance(val, int) and not isinstance(val, bool):
                w = QSpinBox()
                w.setRange(1, 500)
                w.setValue(val)
            else:
                w = _spin(-1000, 1000, float(val))
            widgets[key] = w
            form.addRow(label, w)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(dlg.accept)
        bb.rejected.connect(dlg.reject)
        form.addRow(bb)
        if dlg.exec() != QDialog.Accepted:
            return None
        return {k: (w.text() if isinstance(w, QLineEdit) else w.value()) for k, w in widgets.items()}

    def _add_meander(self):
        x, y = self._cursor
        v = self._params_dialog("Strain gauge / heater meander", [
            ("x", "Start X", x), ("y", "Start Y", y), ("length", "Leg length", 15.0), ("pitch", "Pitch", 1.6),
            ("turns", "Legs", 6), ("width", "Wire width", 0.6), ("net", "Net", "SG")])
        if v:
            tr = meander(v["x"], v["y"], v["length"], v["pitch"], v["turns"], v["width"], v["net"], "meander")
            self.commit(self.design.model_copy(update=dict(traces=self.design.traces + (tr,))))

    def _add_ide(self):
        x, y = self._cursor
        v = self._params_dialog("Interdigitated electrodes", [
            ("x", "Origin X", x), ("y", "Origin Y", y), ("finger", "Finger length", 8.0), ("n", "Fingers", 8),
            ("pitch", "Pitch", 1.2), ("width", "Finger width", 0.5), ("a", "Net A", "IDE_A"), ("b", "Net B", "IDE_B")])
        if v:
            trs = interdigitated(v["x"], v["y"], v["finger"], v["n"], v["pitch"], v["width"], (v["a"], v["b"]))
            self.commit(self.design.model_copy(update=dict(traces=self.design.traces + tuple(trs))))

    def _add_coil(self):
        x, y = self._cursor
        v = self._params_dialog("Spiral coil (antenna / inductor / heater)", [
            ("x", "Centre X", x), ("y", "Centre Y", y), ("r", "Inner radius", 3.0), ("turns", "Turns", 4),
            ("pitch", "Pitch", 1.6), ("width", "Wire width", 0.6), ("net", "Net", "COIL")])
        if v:
            tr = spiral_coil(v["x"], v["y"], v["r"], v["turns"], v["pitch"], v["width"], v["net"])
            self.commit(self.design.model_copy(update=dict(traces=self.design.traces + (tr,))))

    def import_dxf_dialog(self, path=None):
        from cfrp_core.diw.io import import_dxf
        if not path:
            path, _ = QFileDialog.getOpenFileName(self, "Board outline from DXF", "", "DXF (*.dxf *.DXF)")
        if not path:
            return
        try:
            d = import_dxf(path, self.design)
        except Exception as exc:
            QMessageBox.critical(self, "DXF import failed", str(exc))
            return
        self.commit(d)
        self.fit()
        self.hint.setText(f"Imported the board outline and {len(d.holes)} hole(s) from {path}.")

    def import_netlist_dialog(self, path=None):
        from pathlib import Path

        from cfrp_core.diw.io import apply_netlist
        if not path:
            path, _ = QFileDialog.getOpenFileName(self, "Netlist", "", "Netlist (*.csv *.txt *.net);;All (*)")
        if not path:
            return
        d, rep = apply_netlist(self.design, Path(path).read_text(encoding="utf-8", errors="replace"))
        self.commit(d)
        msg = f"Netlist: {rep['assigned']} pad(s) got their net."
        if rep["missing"]:
            msg += f" Not on the board: {', '.join(rep['missing'][:8])}" + (" …" if len(rep["missing"]) > 8 else "")
        self.hint.setText(msg + " Dashed lines show what still needs wiring; Auto-route draws it.")

    def export_dxf_dialog(self, path=None):
        from cfrp_core.diw.io import export_dxf
        if not path:
            path, _ = QFileDialog.getSaveFileName(self, "Export DXF", "board.dxf", "DXF (*.dxf)")
        if path:
            export_dxf(self.design, path)

    def request_slice(self):
        """The bar's Slice, in the Board workspace: slice the fibre and the ink."""
        self.slice_requested.emit(self.design, self.diw_config(), self.print_mode())
