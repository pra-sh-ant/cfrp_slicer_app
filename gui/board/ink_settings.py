"""PcbEditor methods: Board's Ink settings (the DIW process), their preset and
the print mode. The form is `ink_form.InkSettingsForm`, built from
`cfrp_app.ink_schema`; what applies is `cfrp_core.diw.states.ink_states`."""
from __future__ import annotations

from cfrp_app import ink_schema
from cfrp_app.presets import INK
from cfrp_core.diw import DiwConfig
from cfrp_core.diw.presets import apply_preset
from cfrp_core.diw.states import ink_states

from .ink_form import InkSettingsForm

# The fields' old attribute names (the board code and its tests use them).
_ATTRS = {"nozzle": "d_nozzle", "line_width": "d_lw", "layer_height": "d_lh", "conductor_layers": "d_cond",
          "dielectric": "d_diel_on", "dielectric_layers": "d_diel", "dielectric_margin": "d_margin",
          "encapsulate": "d_enc", "encapsulation_layers": "d_enc_n", "clearance": "d_clear",
          "edge_clearance": "d_edge", "speed_conductor": "d_vc", "speed_dielectric": "d_vd",
          "travel_speed": "d_vt", "z_hop": "d_hop", "dispense": "d_mode", "dispense_on": "d_on",
          "dispense_off": "d_off", "on_delay": "d_on_ms", "off_delay": "d_off_ms", "e_per_mm3": "d_epm",
          "tool_select": "d_tool", "tool_offset_x": "d_ox", "tool_offset_y": "d_oy", "tool_offset_z": "d_oz",
          "pause_before": "d_pause", "resistivity": "d_rho", "cured_ratio": "d_cure", "carbon": "d_carbon",
          "surface_z": "d_surface", "stop_early": "d_early", "prime_e": "d_prime", "retract_e": "d_retract",
          "uv_cure": "d_uv", "uv_cure_s": "d_uv_s", "uv_on": "d_uv_on", "uv_off": "d_uv_off",
          "embed_after": "d_embed", "spread_factor": "d_spread", "min_insulation_overlap": "d_overlap",
          "max_current_density": "d_jmax", "layer_wait": "d_wait", "bridge_layers": "d_bridge_n",
          "bridge_margin": "d_bridge_m", "insulation_coverage": "d_covers", "diel_preset": "d_diel_preset"}


class BoardInkSettings:
    """PcbEditor methods: the Ink settings tab (advanced), its preset, the print mode."""

    def _build_diw_box(self):
        # The ink process as a preset, like Part, Fibre & resin and Machine (task 7.1, audit C8)
        from ..preset_picker import PresetPicker
        self.ink_form = InkSettingsForm()
        for key, attr in _ATTRS.items():
            setattr(self, attr, self.ink_form.fields[key])
        self.ink_picker = PresetPicker(INK, self.ink_values, self.apply_ink_values)
        self.ink_picker.chosen.connect(self._show_ink_choice)
        self.ink_picker.list_changed.connect(self._show_ink_choice)
        self.ink_form.set_top(self.ink_picker)
        self._carbon_choice = self.d_carbon.isChecked()    # the user's choice, for Electronics only
        self.d_diel_preset.currentTextChanged.connect(
            lambda n: n != ink_schema.KEEP and self.apply_ink_preset(None, n))
        self.ink_form.edited.connect(self._diw_states)
        self.ink_form.edited.connect(self._run_drc)
        # Ink heads (task 7.2): with the machine's commands, as they replace them
        from .heads import InkHeadsEditor
        self.heads_editor = InkHeadsEditor(lambda: self.diw_config().own_head)
        self.heads_editor.changed.connect(self._diw_states)
        self.heads_editor.changed.connect(self._run_drc)
        self.ink_form.add_to_machine_window(self.heads_editor)
        self._show_ink_choice()
        return self.ink_form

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
        """Grey out the ink settings that do not apply (the core's rules, with the reason)."""
        if not hasattr(self, "ink_form") or not hasattr(self, "mode_cb"):
            return
        free = self.d_carbon.isEnabled()                 # before the rules grey it
        carbon = self.d_carbon.isChecked()
        crossovers = any(t.level == 2 for t in self.design.traces)
        self.ink_form.apply_states(ink_states(self.diw_config(), self.print_mode(), crossovers), self.print_mode())
        self._carbon_state(free)
        if self.d_carbon.isChecked() != carbon:
            self._run_drc()

    def _carbon_state(self, free: bool):
        """Structural, Fibre only and Embedded print a carbon board: ticked
        and greyed. Only Electronics only asks (controls audit D5); `free`:
        the box could be changed before (it holds the user's choice)."""
        tip = self.ink_form.help("carbon")
        self.d_carbon.blockSignals(True)
        if self.print_mode() == "electronics":
            if not free:
                self.d_carbon.setChecked(self._carbon_choice)
            self.d_carbon.setEnabled(True)
            self.d_carbon.setToolTip(tip)
        else:
            if free:
                self._carbon_choice = self.d_carbon.isChecked()
            self.d_carbon.setChecked(True)
            self.d_carbon.setEnabled(False)
            self.d_carbon.setToolTip("<b>Set by the print mode.</b> A structural, fibre or embedded board is "
                                     f"carbon fibre, so it conducts.<br><br>{tip}")
        self.d_carbon.blockSignals(False)

    def diw_config(self) -> DiwConfig:
        values = self.ink_form.config_values()
        try:
            rho = float(values["resistivity_ohm_mm"])
        except ValueError:
            rho = 0.0
        values["resistivity_ohm_mm"] = rho if rho > 0 else DiwConfig().resistivity_ohm_mm
        values["tool_select"] = values["tool_select"].strip()
        return DiwConfig(
            **values,
            stack=(self.layers_tab.stack() if getattr(self, "layers_tab", None) is not None
                   and self.layers_tab.custom() else ()),
            heads=self.heads_editor.heads() if hasattr(self, "heads_editor") else ())

    def apply_ink_preset(self, ink=None, dielectric=None):
        """Put an ink / insulation material's typical values into the ink settings."""
        self.load_diw_config(apply_preset(self.diw_config(), ink, dielectric))

    def print_mode(self) -> str:
        cb = self.adv_mode_cb if getattr(self, "advanced", False) and hasattr(self, "adv_mode_cb") else self.mode_cb
        return cb.currentData()

    def set_print_mode(self, mode: str) -> None:
        i = self.mode_cb.findData(mode)
        if i >= 0:
            self.mode_cb.setCurrentIndex(i)           # the Advanced box follows

    def load_diw_config(self, cfg: DiwConfig) -> None:
        """Show `cfg` in the Ink settings (the inverse of diw_config)."""
        values = ink_schema.values(cfg)
        values.pop("diel_preset")
        self.ink_form.set_values(values)
        self._carbon_choice = cfg.substrate_conductive
        self.heads_editor.set_heads(cfg.heads)
        if cfg.stack:
            self.layers_tab.set_stack(cfg.stack, custom=True)
        else:
            self.layers_tab.set_stack((), custom=False)
        self._diw_states()
        self._run_drc()
