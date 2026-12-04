"""The Selected panel and the Ink settings (DIW process) of the board editor."""
from __future__ import annotations

from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSpinBox,
    QWidget,
)

from cfrp_app.presets import INK
from cfrp_core.diw import (
    DiwConfig,
    drc,
)
from cfrp_core.diw import edit as ed
from cfrp_core.diw.presets import DIELECTRIC_PRESETS, apply_preset

from ..design.icons import set_icon
from ..settings_help import DIW_HELP
from .common import (
    _HOLE_ROLES,
    _ohms,
    _spin,
)

_PROP_TIPS = {("trace", "width_mm"): "Printed width of this wire",
              ("pad", "w_mm"): "Width of this pad", ("pad", "h_mm"): "Height of this pad",
              ("hole", "d_mm"): "Diameter of this hole"}


class BoardInspector:
    """PcbEditor methods: the Selected panel and the Ink settings (DIW process) of the board editor."""

    # ------------------------------------------------------------------
    # DIW settings (advanced)
    # ------------------------------------------------------------------
    def _build_diw_box(self):
        box = QWidget()
        f = QFormLayout(box)
        f.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
        d = DiwConfig()
        self.d_nozzle = _spin(0.05, 3, d.nozzle_mm, 0.01, 2)
        self.d_lw = _spin(0.05, 5, d.line_width_mm, 0.05, 2)
        self.d_lh = _spin(0.02, 3, d.layer_height_mm, 0.05, 2)
        self.d_cond = QSpinBox()
        self.d_cond.setRange(1, 10)
        self.d_cond.setValue(d.conductor_layers)
        self.d_diel_on = QCheckBox("Insulate under the ink")
        self.d_diel_on.setChecked(d.dielectric)
        self.d_diel = QSpinBox()
        self.d_diel.setRange(0, 10)
        self.d_diel.setValue(d.dielectric_layers)
        self.d_margin = _spin(0, 10, d.dielectric_margin_mm)
        self.d_enc = QCheckBox("Cover the wires (encapsulate)")
        self.d_enc_n = QSpinBox()
        self.d_enc_n.setRange(1, 10)
        self.d_enc_n.setValue(d.encapsulation_layers)
        self.d_clear = _spin(0, 5, d.clearance_mm, 0.05)
        self.d_edge = _spin(0, 10, d.edge_clearance_mm)
        self.d_vc = _spin(0.1, 100, d.speed_conductor_mm_s, 0.5, 1, " mm/s")
        self.d_vd = _spin(0.1, 100, d.speed_dielectric_mm_s, 0.5, 1, " mm/s")
        self.d_vt = _spin(1, 300, d.travel_speed_mm_s, 1, 0, " mm/s")
        self.d_hop = _spin(0, 20, d.z_hop_mm, 0.1, 2)
        self.d_mode = QComboBox()
        self.d_mode.addItems(["pneumatic", "volumetric"])
        self.d_on = QLineEdit(d.dispense_on)
        self.d_off = QLineEdit(d.dispense_off)
        self.d_on_ms = QSpinBox()
        self.d_on_ms.setRange(0, 5000)
        self.d_on_ms.setSuffix(" ms")
        self.d_on_ms.setValue(d.on_delay_ms)
        self.d_off_ms = QSpinBox()
        self.d_off_ms.setRange(0, 5000)
        self.d_off_ms.setSuffix(" ms")
        self.d_off_ms.setValue(d.off_delay_ms)
        self.d_epm = _spin(0.0001, 1000, d.e_per_mm3, 0.01, 4, "")
        self.d_tool = QLineEdit(d.tool_select)
        self.d_ox = _spin(-500, 500, 0.0)
        self.d_oy = _spin(-500, 500, 0.0)
        self.d_oz = _spin(-100, 100, 0.0)
        self.d_pause = QCheckBox("Pause before ink (cut fibre, swap head)")
        self.d_pause.setChecked(d.pause_before)
        self.d_rho = QLineEdit(f"{d.resistivity_ohm_mm:g}")
        self.d_cure = _spin(0.05, 1.0, d.cured_thickness_ratio, 0.05, 2, "")
        self.d_carbon = QCheckBox("Board is carbon fibre (conducts)")
        self.d_carbon.setChecked(d.substrate_conductive)
        self._carbon_choice = d.substrate_conductive    # the user's choice, for Electronics only
        self.d_surface = _spin(0, 500, d.surface_z_mm, 0.1, 2)
        self.d_early = _spin(0, 10, d.stop_early_mm, 0.1, 2)
        self.d_prime = _spin(0, 10, d.prime_e, 0.01, 3, "")
        self.d_retract = _spin(0, 10, d.retract_e, 0.01, 3, "")
        self.d_uv = QCheckBox("UV cure between ink layers")
        self.d_uv_s = _spin(0, 120, d.uv_cure_s, 0.5, 1, " s")
        self.d_uv_on = QLineEdit(d.uv_cure_on)
        self.d_uv_off = QLineEdit(d.uv_cure_off)
        self.d_embed = QSpinBox()
        self.d_embed.setRange(0, 500)
        self.d_embed.setSpecialValueText("middle")
        self.d_spread = _spin(1.0, 3.0, d.spread_factor, 0.05, 2, " x")
        self.d_overlap = _spin(0, 5, d.min_insulation_overlap_mm, 0.05, 2)
        self.d_jmax = _spin(0.1, 500, d.max_current_density_a_mm2, 1, 1, " A/mm²")
        self.d_wait = _spin(0, 600, d.layer_wait_s, 1, 0, " s")
        self.d_bridge_n = QSpinBox()
        self.d_bridge_n.setRange(1, 10)
        self.d_bridge_n.setValue(d.bridge_layers)
        self.d_bridge_m = _spin(0, 5, d.bridge_margin_mm, 0.05, 2)
        self.d_covers = QComboBox()
        self.d_covers.addItem("under the wires", "wires")
        self.d_covers.addItem("whole board", "board")
        self.d_diel_preset = QComboBox()
        self.d_diel_preset.addItems(["(keep)"] + list(DIELECTRIC_PRESETS))
        self.d_diel_preset.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.d_diel_preset.setMinimumContentsLength(10)     # long names elide: the panel has no side scroll
        self.d_diel_preset.currentTextChanged.connect(
            lambda n: n != "(keep)" and self.apply_ink_preset(None, n))
        # The ink process as a preset, like Part, Fibre & resin and Machine (task 7.1, audit C8)
        from ..preset_picker import PresetPicker
        self.ink_picker = PresetPicker(INK, self.ink_values, self.apply_ink_values)
        self.ink_picker.chosen.connect(self._show_ink_choice)
        self.ink_picker.list_changed.connect(self._show_ink_choice)
        f.addRow(self.ink_picker)
        rows = (("Insulation material", self.d_diel_preset, "diel_preset"),
                ("Needle", self.d_nozzle, "nozzle"), ("Line width", self.d_lw, "line_width"),
                ("Layer height", self.d_lh, "layer_height"), ("Ink layers", self.d_cond, "conductor_layers"),
                ("", self.d_diel_on, "dielectric"), ("Insulation layers", self.d_diel, "dielectric_layers"),
                ("Insulation covers", self.d_covers, "insulation_coverage"),
                ("Insulation margin", self.d_margin, "dielectric_margin"), ("", self.d_enc, "encapsulate"),
                ("Cover layers", self.d_enc_n, "encapsulation_layers"),
                ("Wire spacing", self.d_clear, "clearance"), ("Edge spacing", self.d_edge, "edge_clearance"),
                ("Ink speed", self.d_vc, "speed_conductor"), ("Insulation speed", self.d_vd, "speed_dielectric"),
                ("Travel speed", self.d_vt, "travel_speed"), ("Lift between lines", self.d_hop, "z_hop"),
                ("Dispense", self.d_mode, "dispense"), ("Valve on", self.d_on, "dispense_on"),
                ("Valve off", self.d_off, "dispense_off"), ("Open delay", self.d_on_ms, "on_delay"),
                ("Close delay", self.d_off_ms, "off_delay"), ("E per mm³", self.d_epm, "e_per_mm3"),
                ("Tool command", self.d_tool, "tool_select"), ("Head offset X", self.d_ox, "tool_offset"),
                ("Head offset Y", self.d_oy, "tool_offset"), ("Head offset Z", self.d_oz, "tool_offset"),
                ("", self.d_pause, "pause_before"), ("Resistivity Ω·mm", self.d_rho, "resistivity"),
                ("Cure shrink", self.d_cure, "cured_ratio"), ("", self.d_carbon, "carbon"),
                ("Surface height", self.d_surface, "surface_z"),
                ("Close valve early", self.d_early, "stop_early"), ("Prime at start", self.d_prime, "prime_e"),
                ("Retract at end", self.d_retract, "retract_e"), ("", self.d_uv, "uv_cure"),
                ("UV cure time", self.d_uv_s, "uv_cure_s"), ("UV on command", self.d_uv_on, "uv_on"),
                ("UV off command", self.d_uv_off, "uv_off"), ("Embed after layer", self.d_embed, "embed_after"),
                ("Bead spread", self.d_spread, "spread_factor"),
                ("Ink inside insulation", self.d_overlap, "min_insulation_overlap"),
                ("Max current density", self.d_jmax, "max_current_density"),
                ("Dry between layers", self.d_wait, "layer_wait"),
                ("Crossover layers", self.d_bridge_n, "bridge_layers"),
                ("Crossover overlap", self.d_bridge_m, "bridge_margin"))
        self._diw_tips = {}
        for label, w, key in rows:
            tip = DIW_HELP.get(key, "")
            self._diw_tips[w] = tip
            w.setToolTip(tip)
            if not label:                                   # a check box names itself: the whole row
                f.addRow(w)
            else:
                lbl = QLabel(label)
                lbl.setToolTip(tip)
                lbl.setBuddy(w)                             # the field's accessible name
                f.addRow(lbl, w)
            for sig in ("valueChanged", "toggled", "currentTextChanged", "editingFinished"):
                if hasattr(w, sig):
                    getattr(w, sig).connect(self._run_drc)
                    break
        for sig in (self.d_mode.currentTextChanged, self.d_diel_on.toggled, self.d_enc.toggled, self.d_uv.toggled):
            sig.connect(self._diw_states)
        self._show_ink_choice()
        return box

    def ink_values(self) -> dict:
        """The ink settings in use, as an ink preset stores them."""
        return self.diw_config().model_dump(mode="json")

    def apply_ink_values(self, values: dict) -> None:
        """Use an ink preset: its values replace the ink settings it holds; the
        build's own (layer order, carbon board, where the ink starts) stay."""
        self.load_diw_config(DiwConfig.model_validate({**self.ink_values(), **values}))

    def _show_ink_choice(self, *_):
        """Board's Easy step 6 lists the same ink presets, on the one chosen."""
        if not hasattr(self, "e_ink") or not hasattr(self, "ink_picker"):
            return
        names = self.ink_picker.names()
        self.e_ink.blockSignals(True)
        if [self.e_ink.itemText(i) for i in range(self.e_ink.count())] != names:
            self.e_ink.clear()
            self.e_ink.addItems(names)
        self.e_ink.setCurrentText(self.ink_picker.current().name)
        self.e_ink.blockSignals(False)

    def _ink_edited(self):
        """The Ink picker compares the settings with its preset after each change."""
        if hasattr(self, "ink_picker"):
            self.ink_picker.update_status()

    def _diw_states(self, *_):
        """Grey out DIW settings that do not apply (with the reason)."""
        if not hasattr(self, "d_mode") or not hasattr(self, "mode_cb"):
            return
        pneu = self.d_mode.currentText() == "pneumatic"
        rules = ((self.d_on, pneu, "Volumetric dispensing uses the E axis, not valve commands."),
                 (self.d_off, pneu, "Volumetric dispensing uses the E axis, not valve commands."),
                 (self.d_on_ms, pneu, "Only for pneumatic (valve) dispensing."),
                 (self.d_off_ms, pneu, "Only for pneumatic (valve) dispensing."),
                 (self.d_epm, not pneu, "Only for volumetric dispensing."),
                 (self.d_diel, self.d_diel_on.isChecked(), "Insulation is off."),
                 (self.d_margin, self.d_diel_on.isChecked(), "Insulation is off."),
                 (self.d_covers, self.d_diel_on.isChecked(), "Insulation is off."),
                 (self.d_enc_n, self.d_enc.isChecked(), "Covering is off."),
                 (self.d_surface, self.print_mode() == "electronics",
                  "Only for Electronics only: otherwise the ink goes on the fibre board's top."),
                 (self.d_early, pneu, "Only for pneumatic (valve) dispensing."),
                 (self.d_prime, not pneu, "Only for volumetric dispensing."),
                 (self.d_retract, not pneu, "Only for volumetric dispensing."),
                 (self.d_uv_s, self.d_uv.isChecked(), "UV cure between layers is off."),
                 (self.d_uv_on, self.d_uv.isChecked(), "UV cure between layers is off."),
                 (self.d_uv_off, self.d_uv.isChecked(), "UV cure between layers is off."),
                 (self.d_embed, self.print_mode() == "embedded", "Only for the Embedded print mode."),
                 (self.d_overlap, self.d_diel_on.isChecked(), "Insulation is off."),
                 (self.d_bridge_n, any(t.level == 2 for t in self.design.traces),
                  "No crossover wires (level 2) on this board."),
                 (self.d_bridge_m, any(t.level == 2 for t in self.design.traces),
                  "No crossover wires (level 2) on this board."))
        heads = getattr(self, "_ink_heads", ())
        per_head = (self.d_on, self.d_off, self.d_tool, self.d_ox, self.d_oy, self.d_oz, self.d_uv_on, self.d_uv_off,
                    self.d_uv_s)
        rules = (*rules, *((w, True, "") for w in (self.d_tool, self.d_ox, self.d_oy, self.d_oz)))
        for w, on, why in rules:
            if heads and w in per_head:
                on, why = False, (f"This ink process has {len(heads)} ink heads, each with its own tool, offset, "
                                  f"valve and cure commands (set in its file).")
            w.setEnabled(on)
            tip = self._diw_tips.get(w, "")
            w.setToolTip(tip if on else f"<b>Not used here.</b> {why}<br><br>{tip}")
        self._carbon_state()

    def _carbon_state(self):
        """Structural, Fibre only and Embedded print a carbon board: ticked
        and greyed. Only Electronics only asks (controls audit D5)."""
        tip = self._diw_tips.get(self.d_carbon, "")
        if self.print_mode() == "electronics":
            if not self.d_carbon.isEnabled():
                self.d_carbon.setChecked(self._carbon_choice)
            self.d_carbon.setEnabled(True)
            self.d_carbon.setToolTip(tip)
            return
        if self.d_carbon.isEnabled():
            self._carbon_choice = self.d_carbon.isChecked()
        self.d_carbon.setChecked(True)
        self.d_carbon.setEnabled(False)
        self.d_carbon.setToolTip("<b>Set by the print mode.</b> A structural, fibre or embedded board is carbon "
                                 f"fibre, so it conducts.<br><br>{tip}")

    def diw_config(self) -> DiwConfig:
        try:
            rho = float(self.d_rho.text())
        except ValueError:
            rho = DiwConfig().resistivity_ohm_mm
        return DiwConfig(
            nozzle_mm=self.d_nozzle.value(), line_width_mm=self.d_lw.value(), layer_height_mm=self.d_lh.value(),
            conductor_layers=self.d_cond.value(), dielectric=self.d_diel_on.isChecked(),
            dielectric_layers=self.d_diel.value(), dielectric_margin_mm=self.d_margin.value(),
            encapsulate=self.d_enc.isChecked(), clearance_mm=self.d_clear.value(),
            edge_clearance_mm=self.d_edge.value(), speed_conductor_mm_s=self.d_vc.value(),
            speed_dielectric_mm_s=self.d_vd.value(), dispense=self.d_mode.currentText(),
            dispense_on=self.d_on.text(), dispense_off=self.d_off.text(),
            resistivity_ohm_mm=rho if rho > 0 else DiwConfig().resistivity_ohm_mm,
            substrate_conductive=self.d_carbon.isChecked(),
            encapsulation_layers=self.d_enc_n.value(), travel_speed_mm_s=self.d_vt.value(),
            z_hop_mm=self.d_hop.value(), on_delay_ms=self.d_on_ms.value(), off_delay_ms=self.d_off_ms.value(),
            e_per_mm3=self.d_epm.value(), tool_select=self.d_tool.text().strip(),
            tool_offset=(self.d_ox.value(), self.d_oy.value(), self.d_oz.value()),
            pause_before=self.d_pause.isChecked(), cured_thickness_ratio=self.d_cure.value(),
            surface_z_mm=self.d_surface.value(), stop_early_mm=self.d_early.value(),
            prime_e=self.d_prime.value(), retract_e=self.d_retract.value(),
            uv_cure_between_layers=self.d_uv.isChecked(), uv_cure_s=self.d_uv_s.value(),
            uv_cure_on=self.d_uv_on.text(), uv_cure_off=self.d_uv_off.text(),
            embed_after_layer=self.d_embed.value(), spread_factor=self.d_spread.value(),
            min_insulation_overlap_mm=self.d_overlap.value(), max_current_density_a_mm2=self.d_jmax.value(),
            layer_wait_s=self.d_wait.value(), bridge_layers=self.d_bridge_n.value(),
            bridge_margin_mm=self.d_bridge_m.value(), insulation_coverage=self.d_covers.currentData(),
            stack=(self.layers_tab.stack() if getattr(self, "layers_tab", None) is not None
                   and self.layers_tab.custom() else ()),
            heads=getattr(self, "_ink_heads", ()))             # kept as loaded: no editor for them yet (task 5.3d)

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

    def apply_ink_preset(self, ink=None, dielectric=None):
        """Put an ink / insulation preset's values into the ink settings."""
        cfg = apply_preset(self.diw_config(), ink, dielectric)
        setters = ((self.d_nozzle, cfg.nozzle_mm), (self.d_lw, cfg.line_width_mm), (self.d_lh, cfg.layer_height_mm),
                   (self.d_cond, cfg.conductor_layers), (self.d_vc, cfg.speed_conductor_mm_s),
                   (self.d_vd, cfg.speed_dielectric_mm_s), (self.d_cure, cfg.cured_thickness_ratio),
                   (self.d_enc_n, cfg.encapsulation_layers), (self.d_uv_s, cfg.uv_cure_s))
        for w, v in setters:
            w.blockSignals(True)
            w.setValue(v)
            w.blockSignals(False)
        self.d_rho.setText(f"{cfg.resistivity_ohm_mm:g}")
        self.d_enc.setChecked(cfg.encapsulate)
        self.d_uv.setChecked(cfg.uv_cure_between_layers)
        self._diw_states()
        self._run_drc()

    def print_mode(self) -> str:
        cb = self.adv_mode_cb if getattr(self, "advanced", False) and hasattr(self, "adv_mode_cb") else self.mode_cb
        return cb.currentData()

    def set_print_mode(self, mode: str) -> None:
        i = self.mode_cb.findData(mode)
        if i >= 0:
            self.mode_cb.setCurrentIndex(i)           # the Advanced box follows

    def load_diw_config(self, cfg: DiwConfig) -> None:
        """Show `cfg` in the Ink settings (the inverse of diw_config)."""
        def put(w, value):
            w.blockSignals(True)
            try:
                if isinstance(w, QCheckBox):
                    w.setChecked(bool(value))
                elif isinstance(w, QComboBox):
                    w.setCurrentText(str(value))
                elif isinstance(w, QLineEdit):
                    w.setText(str(value))
                else:
                    w.setValue(value)
            finally:
                w.blockSignals(False)
        ox, oy, oz = cfg.tool_offset
        for w, value in ((self.d_nozzle, cfg.nozzle_mm), (self.d_lw, cfg.line_width_mm),
                         (self.d_lh, cfg.layer_height_mm), (self.d_cond, cfg.conductor_layers),
                         (self.d_diel_on, cfg.dielectric), (self.d_diel, cfg.dielectric_layers),
                         (self.d_margin, cfg.dielectric_margin_mm), (self.d_enc, cfg.encapsulate),
                         (self.d_enc_n, cfg.encapsulation_layers), (self.d_clear, cfg.clearance_mm),
                         (self.d_edge, cfg.edge_clearance_mm), (self.d_vc, cfg.speed_conductor_mm_s),
                         (self.d_vd, cfg.speed_dielectric_mm_s), (self.d_vt, cfg.travel_speed_mm_s),
                         (self.d_hop, cfg.z_hop_mm), (self.d_mode, cfg.dispense), (self.d_on, cfg.dispense_on),
                         (self.d_off, cfg.dispense_off), (self.d_on_ms, cfg.on_delay_ms),
                         (self.d_off_ms, cfg.off_delay_ms), (self.d_epm, cfg.e_per_mm3),
                         (self.d_tool, cfg.tool_select), (self.d_ox, ox), (self.d_oy, oy), (self.d_oz, oz),
                         (self.d_pause, cfg.pause_before), (self.d_rho, f"{cfg.resistivity_ohm_mm:g}"),
                         (self.d_cure, cfg.cured_thickness_ratio), (self.d_carbon, cfg.substrate_conductive),
                         (self.d_surface, cfg.surface_z_mm), (self.d_early, cfg.stop_early_mm),
                         (self.d_prime, cfg.prime_e), (self.d_retract, cfg.retract_e),
                         (self.d_uv, cfg.uv_cure_between_layers), (self.d_uv_s, cfg.uv_cure_s),
                         (self.d_uv_on, cfg.uv_cure_on), (self.d_uv_off, cfg.uv_cure_off),
                         (self.d_embed, cfg.embed_after_layer), (self.d_spread, cfg.spread_factor),
                         (self.d_overlap, cfg.min_insulation_overlap_mm), (self.d_jmax, cfg.max_current_density_a_mm2),
                         (self.d_wait, cfg.layer_wait_s), (self.d_bridge_n, cfg.bridge_layers),
                         (self.d_bridge_m, cfg.bridge_margin_mm)):
            put(w, value)
        self._carbon_choice = cfg.substrate_conductive
        self._ink_heads = cfg.heads
        self.d_covers.blockSignals(True)
        self.d_covers.setCurrentIndex(max(self.d_covers.findData(cfg.insulation_coverage), 0))
        self.d_covers.blockSignals(False)
        if cfg.stack:
            self.layers_tab.set_stack(cfg.stack, custom=True)
        else:
            self.layers_tab.set_stack((), custom=False)
        self._diw_states()
        self._run_drc()
