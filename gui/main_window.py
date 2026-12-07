"""Main application window."""
from __future__ import annotations

import json
import math
import pathlib

from PySide6.QtCore import QByteArray, QSettings, Qt, QTimer
from PySide6.QtGui import QAction, QActionGroup, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QFileDialog,
    QLabel,
    QMainWindow,
    QMenu,
    QMessageBox,
    QProgressBar,
    QSplitter,
    QStackedWidget,
    QStatusBar,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from cfrp_app.history import History
from cfrp_core.machine import DEFAULT_MACHINE

from .announce import announce
from .controls_panel import ControlsPanel
from .design.runtime import CHOICES as THEME_CHOICES
from .design.runtime import manager as theme_manager
from .results_panel import ResultsPanel
from .slice_runner import SliceRunner

_DEBOUNCE_MS = 500
_MAX_RECENT = 8
_ORG = "CFRPLab"
_APP = "CFRPSlicerPro"

# A complete default settings dict for scripts and tests (the panel itself
# resets from its own starting values: ControlsPanel.defaults()).
_DEFAULTS = {
    "shape": "Square/Rectangle",
    "width": 135.0, "height": 25.0,
    "include_boundary": False,
    "base_radius": 20.0, "disc_radius": 15.0, "stem_height": 25.0,
    "start_x": 26.0, "start_y": 40.0, "track_gap": 1.2, "z_offset": 0.2,
    "layers": 1, "tracks_per_layer": 7,
    "infill_type": "Archimedean (Concentric Spiral)", "layup_seq": "0",
    "needle_dia": 0.8, "layer_height": 0.2, "e_mult": 1.6,
    "density": 0.00115, "weight": 0.55 / (math.pi * 39),
    "v_max": 10.0, "v_min": 5.0, "accel": 25.0, "decel": 15.0,
    "p_advance": 3.0, "pump_stall_floor": 5.0, "transition_angle": 30.0,
    "seam_trim_length": 3.0, "anchor_length": 15.0, "min_radius": 3.0,
    "v_z": 2.0, "v_overhang": 5.0, "dwell": 1.5, "fill_solid": False,
    "first_layer_infill": "Same as other layers", "first_layer_min_coverage": 0.0,
    "solid_bottom_layers": 1, "solid_top_layers": 0, "zigzag_respect_radius": False, "fill_centre": False,
    "strict_bend_radius": True, "fill_pockets": False,
    "edge_rings": 0, "hole_rings": 2, "wrap_holes": False, "bolt_holes": "", "drill_holes": "",
    "stl_path": None, "stl_scale": 1.0, "stl_islands": "largest", "stl_closing_radius": 0.049, "stl_stitch": 5.0,
    "bed_x": 180.0, "bed_y": 220.0, "z_max": 200.0, "bed_margin": 1.0,
    "uv": 225, "purge_e": 15.0, "purge_f": 60.0, "travel_f": 600.0,
    "uv_dose": 0.0, "uv_irradiance": 0.0, "uv_spot": 0.0, "pa_table": "",
    "load_angle": 0.0, "height_ranges": "", "overhang_span": 15.0, "seam_stagger": 0.0,
    "blade_chord": 80.0, "blade_tip_chord": 40.0, "blade_thickness": 21.0, "blade_twist": 12.0,
    "blade_pitch": 4.0, "blade_root_shape": "Rectangle", "blade_root_length": 30.0, "blade_root_width": 50.0,
    "blade_root_thickness": 28.0, "hub_blades": 3, "hub_shaft": 8.0, "hub_screw": 4, "hub_thickness": 4.0,
    "brim_rings": 0, "adaptive_layers": False, "layer_height_step": 1.0, "layer_height_limit": 0.3,
    "hold_points": "", "clean_by_distance": False, "clean_every_m": 5.0, "clean_by_time": False,
    "clean_every_min": 30.0, "clean_pause_s": 10.0,
}


_THEME_TIPS = {"system": "Follow the light or dark setting of Windows",
               "dark": "Light text on dark panels", "light": "Dark text on light panels"}


def _int_list(value) -> list[int]:
    """A list of sizes as QSettings gives it back (ints, strings or one value), or []."""
    if value is None:
        return []
    items = value if isinstance(value, (list, tuple)) else [value]
    try:
        return [int(v) for v in items]
    except (TypeError, ValueError):
        return []


class MainWindow(QMainWindow):
    def __init__(self, settings: QSettings | None = None):
        """`settings`: where the window keeps its state (default: the user's
        settings; a smoke test passes its own)."""
        super().__init__()
        self.setWindowTitle("CFRP Slicer Pro")
        self.resize(1400, 860)
        self._machine = DEFAULT_MACHINE
        self._runner = SliceRunner(parent=self)        # slices in a worker process (cfrp_app.jobs)
        self._runner.finished.connect(self._on_finished)
        self._runner.failed.connect(self._on_failed)
        self._runner.progress.connect(lambda text: self._status_lbl.setText(f"{text}…"))
        self._settings = settings if settings is not None else QSettings(_ORG, _APP)

        # --- central layout -------------------------------------------------
        splitter = QSplitter(Qt.Horizontal)

        level = str(self._settings.value("view/settingsLevel", "simple"))
        self._controls = ControlsPanel(level=level if level in ("simple", "advanced", "expert") else "simple")
        self._controls.level_changed.connect(lambda lv: self._settings.setValue("view/settingsLevel", lv))
        # The fibre & resin and machine in use carry over to the next start (a part starts new).
        for kind in ("material", "machine"):
            picker = self._controls.presets[kind]
            saved = str(self._settings.value(f"presets/{kind}", "") or "")
            if saved and saved != picker.current().name and saved in picker.names():
                picker.select(saved)
            picker.chosen.connect(lambda name, k=kind: self._settings.setValue(f"presets/{k}", name))
        self._controls.start_history()
        self._controls.setMinimumWidth(370)
        self._controls.setMaximumWidth(520)

        self._results = ResultsPanel(self._machine)

        # Left: the settings, and the library of parts to start from
        from .library_panel import LibraryPanel
        self._library = LibraryPanel(self._project_params)
        self._library.load_part.connect(self._load_part)
        self._library.add_specimen.connect(self._add_specimen)
        self._library.write_coupon.connect(self._write_coupon)
        self._library.open_stl.connect(self._controls._browse_stl)
        self._library.show_settings.connect(lambda: self._left.setCurrentWidget(self._controls))
        self._library.write_kit.connect(lambda _id: self._write_turbine_kit())
        # one list of saved parts (controls audit D2): the Library and the Part preset combo
        part_picker = self._controls.presets["part"]
        self._library.parts_changed.connect(part_picker.refresh)
        part_picker.list_changed.connect(self._library.refresh)
        self._left = QTabWidget()
        self._left.setDocumentMode(True)
        self._left.setAccessibleName("Side panel")
        self._left.setAccessibleDescription("Settings and Library")
        self._left.addTab(self._controls, "Settings")
        self._left.addTab(self._library, "Library")
        self._left.setMinimumWidth(370)
        self._left.setMaximumWidth(520)
        splitter.addWidget(self._left)
        splitter.addWidget(self._results)
        from .fibre_stack import LayerStackPanel
        self._stack = LayerStackPanel(self._controls)
        from .build_stack import BuildStackBox
        self._build = BuildStackBox()          # what to print and its stages (remake plan task 5.3b)
        self._stack.body.layout().insertWidget(0, self._build)
        stack_open = self._settings.value("view/layerStackOpen", None)
        self._stack.set_open(bool(self._stack.groups()) if stack_open is None
                             else str(stack_open).lower() in ("true", "1"))
        self._stack.toggle.toggled.connect(lambda on: self._settings.setValue("view/layerStackOpen", on))
        self._prepare_split = splitter                 # before `folded` can fire (reparenting restyles)
        self._stack.folded.connect(self._fit_stack)
        splitter.addWidget(self._stack)
        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)
        splitter.setStretchFactor(2, 0)
        splitter.setCollapsible(2, False)
        splitter.setSizes([400, 1100, 240])

        # Top level: the fibre slicer and the structural PCB editor
        from .board import PcbEditor
        self._editor = PcbEditor()
        # the ink in use carries over to the next start too (task 7.1)
        ink = self._editor.ink_picker
        saved = str(self._settings.value("presets/ink", "") or "")
        if saved and saved != ink.current().name and saved in ink.names():
            ink.select(saved)
        ink.chosen.connect(lambda name: self._settings.setValue("presets/ink", name))
        self._editor.slice_requested.connect(self._slice_board)
        self._editor.design_changed.connect(self._board_changed)
        # One undo for the app (remake plan task 5.2): board and settings steps in one history.
        self._history = History()
        self._controls.use_history(self._history)
        self._editor.use_history(self._history)
        # One outline (task 5.3a): a flat part is the board's edge; a board edit to the edge or the
        # holes makes the part that Custom Outline. The view that follows joins the step that led.
        self._linking = False
        self._board_before = None          # the board before a part edit it follows, until that is a step
        self._link_seen = self._editor.design
        self._controls.params_changed.connect(self._part_to_board)
        self._controls.step_recorded.connect(self._join_board_step)
        self._editor.design_changed.connect(self._board_to_part)
        self._controls.open_editor_requested.connect(self._show_editor)
        self._board = None            # (BoardDesign, DiwConfig) while a PCB is being sliced
        self._start_board_on_part()
        # The build (task 5.3b): one print mode for the app, its stages in the Layer Stack.
        self._build.show_mode(self._editor.print_mode())
        self._build.mode_chosen.connect(self._editor.set_print_mode)
        self._editor.mode_changed.connect(self._build_mode_changed)
        self._build.stage_picked.connect(self._open_stage)
        self._controls.params_changed.connect(self._refresh_build)
        self._editor.design_changed.connect(lambda _d: self._refresh_build())
        self._refresh_build()
        self._specimen_job = None     # last Test Specimens job (SpecimenJob), saved in the project
        from .specimens_dialog import SpecimensPage
        self._specimens = SpecimensPage(self._specimen_base, self._controls.get_machine)
        self._specimens.show_result.connect(self._show_specimen_result)
        from .calibrate_page import CalibratePage
        self._calibrate = CalibratePage()
        self._calibrate.write_all.connect(self._generate_calibration)
        self._calibrate.write_one.connect(self._write_coupon)
        self._calibrate.measured.connect(self._save_measurement)
        from .print_tests_page import PrintTestsPage
        self._tests = PrintTestsPage(self._specimens, self._calibrate)   # one workspace (audit C9)

        # Workspaces: one page each, chosen on the workspace bar. Prepare and
        # Preview share the one 3D view (moved to the page that is shown).
        self._preview_page = QWidget()
        QVBoxLayout(self._preview_page).setContentsMargins(0, 0, 0, 0)
        self._pages = QStackedWidget()
        self._workspace_pages = {"prepare": splitter, "preview": self._preview_page,
                                 "board": self._editor, "tests": self._tests}
        for page in self._workspace_pages.values():
            self._pages.addWidget(page)
        self._project_path = None      # the .cfrpproj that Save writes to (None: Save asks)
        self._slicing = False
        self._export_ready = False     # a slice is shown that can be exported
        self._act_slice = QAction("Slice", self)
        self._act_slice.setShortcut(QKeySequence("F5"))
        self._act_slice.setToolTip("Slice the part and show it in Preview (F5)")
        self._act_slice.triggered.connect(self.slice_now)
        # Every export in one menu (audit C1): File > Export and the bar's More
        self._export_menu = QMenu("Export", self)
        self._act_export_gcode = self._export_menu.addAction("G-code…", self.export_gcode)
        self._act_export_gcode.setShortcut(QKeySequence("Ctrl+E"))
        self._act_export_gcode.setToolTip("Save the G-code of this slice (Ctrl+E)")
        self._act_export_report = self._export_menu.addAction("Report…", self._save_report)
        self._act_export_report.setToolTip("A print report (HTML): time, materials, checks, coverage, wire "
                                           "resistances")
        self._act_export_csv = self._export_menu.addAction("Trajectory CSV…",
                                                           lambda: self._results.gcode_tab.save_csv())
        self._act_export_csv.setToolTip("Every point of the path (x, y, z, speed, layer) as a table")
        self._act_export_image = self._export_menu.addAction(
            "Image of the view…", lambda: self._results.viewer.save_screenshot())
        self._act_export_image.setToolTip("The 3D view as a PNG picture")
        self._export_menu.addSeparator()
        self._act_export_settings = self._export_menu.addAction("Settings only (.json)…", self._save_params)
        self._act_export_settings.setToolTip("The settings without the board, as an older-style .json file")
        self._export_menu.setToolTipsVisible(True)
        self._slice_exports = (self._act_export_gcode, self._act_export_report, self._act_export_csv,
                               self._act_export_image)
        self._act_auto = QAction("Auto-slice", self)
        self._act_auto.setCheckable(True)
        self._act_auto.setChecked(self._settings.value("autoSlice", True, type=bool))
        self._act_auto.setToolTip("Re-slice automatically whenever a setting changes (you stay in Prepare)")
        self._act_auto.toggled.connect(lambda on: self._settings.setValue("autoSlice", on))
        from .shell.workspace_bar import WORKSPACES, WorkspaceBar
        self._bar = WorkspaceBar(self._act_auto)
        self._bar.changed.connect(self.show_workspace)
        self._bar.primary.connect(self._primary)
        more = QMenu(self)
        for act in self._slice_exports[1:]:
            more.addAction(act)
        more.setToolTipsVisible(True)
        self._bar.set_export_menu(more)
        central = QWidget()
        col = QVBoxLayout(central)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(0)
        col.addWidget(self._bar)
        col.addWidget(self._pages, 1)
        self.setCentralWidget(central)

        # --- menu bar (audit C2: open, save, import, export) ------------------
        mb = self.menuBar()
        file_menu = self._file_menu = mb.addMenu("File")
        file_menu.setToolTipsVisible(True)
        act_open = file_menu.addAction("Open…", self._open_dialog)
        act_open.setShortcut(QKeySequence("Ctrl+O"))
        act_open.setToolTip("A project (.cfrpproj) or a settings file (.json)")
        self._recent_menu = QMenu("Open Recent", self)
        file_menu.addMenu(self._recent_menu)
        file_menu.addSeparator()
        act_save = file_menu.addAction("Save", self.save)
        act_save.setShortcut(QKeySequence("Ctrl+S"))
        act_save.setToolTip("Save the project: settings, board, ink settings, print mode and specimen job")
        act_save_as = file_menu.addAction("Save As…", self.save_as)
        act_save_as.setShortcut(QKeySequence("Ctrl+Shift+S"))
        file_menu.addSeparator()
        file_menu.addAction("Import STL / OBJ…", self._controls._browse_stl).setToolTip(
            "A model to slice (Shape becomes STL Import)")
        file_menu.addSeparator()
        file_menu.addAction(self._act_slice)
        file_menu.addMenu(self._export_menu)
        file_menu.addSeparator()
        act_quit = file_menu.addAction("Quit")
        act_quit.setShortcut(QKeySequence("Ctrl+Q"))
        act_quit.triggered.connect(self.close)

        edit_menu = self._edit_menu = mb.addMenu("Edit")
        self._act_undo = edit_menu.addAction("Undo\tCtrl+Z")
        self._act_undo.triggered.connect(self._undo)
        self._act_redo = edit_menu.addAction("Redo\tCtrl+Y")
        self._act_redo.triggered.connect(self._redo)
        # On the fibre tab only (the PCB editor has its own Ctrl+Z / Ctrl+Y;
        # text boxes keep their own undo while they have the focus).
        for keys, slot in ((QKeySequence.Undo, self._undo), (QKeySequence.Redo, self._redo),
                           (QKeySequence("Ctrl+Y"), self._redo)):
            sc = QShortcut(keys, splitter)
            sc.setContext(Qt.WidgetWithChildrenShortcut)
            sc.activated.connect(slot)
        edit_menu.addSeparator()
        act_reset = edit_menu.addAction("Reset to Defaults")
        act_reset.setShortcut(QKeySequence("Ctrl+Shift+R"))
        act_reset.triggered.connect(self._reset_params)
        self._act_machine = edit_menu.addAction("Machine Settings…")
        self._act_machine.setToolTip("The bed, UV light, purge and approach moves of the machine in use")
        self._act_machine.triggered.connect(self._controls.open_machine_window)

        view_menu = mb.addMenu("View")
        for n, (key, label, tip) in enumerate(WORKSPACES, 1):
            act = view_menu.addAction(label, lambda k=key: self.show_workspace(k))
            act.setShortcut(QKeySequence(f"Ctrl+{n}"))
            act.setToolTip(tip)
        view_menu.addAction("Library", self.show_library).setShortcut(QKeySequence("Ctrl+L"))
        self._open_sizes = None            # Prepare's split while the side panels are hidden
        self._act_panels = view_menu.addAction("Side panels")
        self._act_panels.setCheckable(True)
        self._act_panels.setChecked(True)
        self._act_panels.setShortcut(QKeySequence("Ctrl+\\"))
        self._act_panels.setToolTip("Show or hide the settings, the Layer stack and Preview's details, so "
                                    "the 3D view fills the window (Ctrl+\\)")
        self._act_panels.toggled.connect(self.set_side_panels)
        act_palette = view_menu.addAction("Command palette…", self.open_palette)
        act_palette.setShortcut(QKeySequence("Ctrl+K"))
        act_palette.setToolTip("Find any menu action or setting by typing (Ctrl+K)")
        view_menu.addSeparator()
        theme_menu = view_menu.addMenu("Theme")
        self._theme_group = QActionGroup(self)
        self._theme_actions = {}
        for choice in THEME_CHOICES:
            act = theme_menu.addAction(choice.capitalize())
            act.setCheckable(True)
            act.setToolTip(_THEME_TIPS[choice])
            act.triggered.connect(lambda _=False, c=choice: self.set_theme(c))
            self._theme_group.addAction(act)
            self._theme_actions[choice] = act

        help_menu = mb.addMenu("Help")
        help_menu.addAction("Keyboard shortcuts…", lambda: self.shortcut_map().exec()).setToolTip(
            "Every key: the menu shortcuts and the keys of the 3D view, Board and the rows of choices")
        act_about = help_menu.addAction("About CFRP Slicer Pro…")
        act_about.triggered.connect(self._show_about)

        # Escape cancels a running slice from anywhere in the window
        esc = QShortcut(QKeySequence("Escape"), self)
        esc.activated.connect(self._cancel_slice)

        self._rebuild_recent_menu()

        # --- status bar -----------------------------------------------------
        sb = QStatusBar()
        self._status_lbl = QLabel("Ready.")
        sb.addWidget(self._status_lbl)
        self._busy = QProgressBar()
        self._busy.setRange(0, 0)
        self._busy.setFixedWidth(120)
        self._busy.setVisible(False)
        sb.addPermanentWidget(self._busy)       # Cancel is the bar's primary button while slicing
        self.setStatusBar(sb)

        # --- theme: on the application, so dialogs and pop-ups match --------
        self.set_theme(theme_manager().load(self._settings), save=False)
        self.show_workspace("prepare")
        if not self._settings.value("firstRunDone", False, type=bool):
            self.show_library()                       # the first start lands on the Library
            self._settings.setValue("firstRunDone", True)

        # --- debounce timer -------------------------------------------------
        self._timer = QTimer()
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self._slice)
        self._controls.params_changed.connect(self._schedule_slice)
        self._results.banner.slice_requested.connect(self.slice_now)

        # Restore the window from last session: geometry, splits, side panels (task 6.3)
        geom = self._settings.value("windowGeometry")
        if isinstance(geom, QByteArray):
            self.restoreGeometry(geom)
        # The splits get their saved widths when first shown (before that Qt scales them to nothing).
        self._pending_sizes = {k: _int_list(self._settings.value(f"view/{k}Sizes")) for k in ("prepare", "preview")}
        self.set_side_panels(str(self._settings.value("view/sidePanels", True)).lower() in ("true", "1"))

        # Initial slice
        QTimer.singleShot(100, self._slice)

    # ------------------------------------------------------------------
    def closeEvent(self, event):
        self._runner.close()
        self._settings.setValue("windowGeometry", self.saveGeometry())
        prepare = self._open_sizes or self._prepare_split.sizes()
        if len(prepare) == 3 and all(prepare):
            self._settings.setValue("view/prepareSizes", prepare)
        preview = self._results.split_sizes()
        if self._results.details_shown() and all(preview):
            self._settings.setValue("view/previewSizes", preview)
        self._settings.setValue("view/sidePanels", self._act_panels.isChecked())
        super().closeEvent(event)

    def showEvent(self, event):
        super().showEvent(event)
        pending, self._pending_sizes = getattr(self, "_pending_sizes", {}), {}
        if len(pending.get("prepare", ())) == 3:
            if self._act_panels.isChecked():
                self._prepare_split.setSizes(pending["prepare"])
            else:
                self._open_sizes = pending["prepare"]      # given back when the panels open
        if pending.get("preview"):
            self._results.set_split_sizes(pending["preview"])

    def set_side_panels(self, on: bool) -> None:
        """View > Side panels (Ctrl+\\): the settings, the Layer stack and Preview's
        details, or the 3D view alone, filling the window."""
        if self._act_panels.isChecked() != on:
            self._act_panels.setChecked(on)          # toggled calls back here
            return
        split = self._prepare_split
        if not on and not self._left.isHidden():
            self._open_sizes = split.sizes()
        self._left.setVisible(on)
        self._stack.setVisible(on)
        self._results.set_details_shown(on)
        if on and self._open_sizes:
            split.setSizes(self._open_sizes)
            self._open_sizes = None

    def _schedule_slice(self):
        if getattr(self, "_last_result", None) is not None:
            self._results.banner.set_stale(True)     # the view shows the slice, not these settings
            self._update_primary()
        if self._act_auto.isChecked():
            self._timer.start(_DEBOUNCE_MS)
        else:
            self._status_lbl.setText("Settings changed: press Slice (F5).")

    def _retire_worker(self):
        """Stop the running slice, if any (its worker process is killed)."""
        self._runner.cancel()

    def _slice(self):
        params = self._controls.get_params()
        layup = self._controls.get_layup()
        self._status_lbl.setText("Slicing…")
        self._set_slicing(True)

        board = self._board_job(params)
        machine = self._controls.get_machine()
        if machine != self._machine:
            self._machine = machine
            self._results.viewer.set_machine(machine)
        from .viewer_gl import MAX_DRAW_POINTS
        viewer = self._results.viewer
        view = (MAX_DRAW_POINTS, viewer.wants_core()) if hasattr(viewer, "wants_core") else None
        self._runner.start(params, layup, self._machine, board=board, view=view)   # replaces a running slice

    def _set_slicing(self, on: bool) -> None:
        self._slicing = bool(on)
        self._busy.setVisible(self._slicing)
        self._update_primary()

    def _update_primary(self) -> None:
        """The bar's primary button: the next step (audit C1)."""
        ws = self.workspace()
        if self._slicing:
            mode = "cancel"
        elif ws == "preview" and self._export_ready and not self._results.banner.is_stale():
            mode = "export"
        elif ws in ("prepare", "preview", "board"):
            mode = "slice"
        else:
            mode = "none"
        self._bar.set_primary(mode)
        for act in self._slice_exports:
            act.setEnabled(self._export_ready)

    def _primary(self, mode: str) -> None:
        if mode == "cancel":
            self._cancel_slice()
        elif mode == "export":
            self.export_gcode()
        elif mode == "slice":
            self.slice_now()

    def export_gcode(self) -> None:
        self._results.gcode_tab.save_gcode()

    def _cancel_slice(self):
        self._retire_worker()
        self._set_slicing(False)
        self._status_lbl.setText("Cancelled.")

    def _show_editor(self):
        self.show_workspace("board")

    def _board_changed(self, design):
        if self._board is not None:
            self._board = (design, self._editor.diw_config(), self._editor.print_mode())

    # --- the build (remake plan task 5.3b) ------------------------------------------------
    def _ink_board(self, params):
        """The board whose ink the build prints: one with a circuit on a flat
        part (its edge is the part's); else None, and the build is fibre only."""
        from cfrp_app.outline_link import board_for_part
        design = self._editor.design
        if not (design.pads or design.traces or design.zones):
            return None
        try:
            return design if board_for_part(params, design) is not None else None
        except ValueError:
            return None

    def _board_job(self, params):
        """What Slice sends with the part: (board, ink settings, print mode), or None for the part alone."""
        mode = self._editor.print_mode()
        if self._board is not None and params.get("shape") == "Custom Outline":
            return (self._editor.design, self._editor.diw_config(), mode)      # a board sliced from Board
        if mode == "fibre" or self._ink_board(params) is None:
            return None
        return (self._editor.design, self._editor.diw_config(), mode)

    def _refresh_build(self):
        from cfrp_app.project import build_stages
        mode = self._editor.print_mode()
        try:
            params = self._controls.get_params()
        except ValueError:
            return                                   # a setting being typed: the next change refreshes
        board = self._ink_board(params)
        stages = build_stages(mode, params.get("layers"), board, self._editor.diw_config() if board else None)
        note = ""
        if mode != "fibre" and board is None:
            note = "Fibre only: draw a circuit in Board, on a flat part, to print ink."
        elif mode == "embedded" and int(params.get("layers") or 1) < 2:      # as cfrp_core.board._embedded says
            note = "Embedded needs at least 2 fibre layers (some below the ink, some above): raise Total Layers."
            stages = tuple(s for s in stages if s.layers > 0)
        self._build.show_stages(stages, note)

    def _build_mode_changed(self, mode: str):
        self._build.show_mode(mode)
        self._refresh_build()

    def _open_stage(self, stage):
        """A stage picked in the build: show where its settings are."""
        if stage.process == "ink":
            self.show_workspace("board")
            self._editor.side_tabs.setCurrentWidget(self._editor.layers_tab)
        else:
            self.show_workspace("prepare")
            self._left.setCurrentWidget(self._controls)

    # --- one outline (remake plan task 5.3a) ---------------------------------------------
    def _start_board_on_part(self):
        """At start the board is the part's shape (a new board on a flat part)."""
        from cfrp_app.outline_link import board_for_part
        from cfrp_core.diw import BoardDesign
        board = board_for_part(self._controls.get_params(), BoardDesign())
        if board is not None:
            self._linking = True
            try:
                self._editor.show_design(board)
            finally:
                self._linking = False
            self._editor.fit()

    def _part_to_board(self):
        """Prepare -> Board: the board's edge and holes follow a flat part."""
        from cfrp_app.outline_link import board_for_part
        if self._linking or self._history.replaying:
            return
        try:
            new = board_for_part(self._controls.get_params(), self._editor.design)
        except ValueError:
            return                                       # a setting being typed: the next change tries again
        if new is None or new is self._editor.design:
            return
        if self._board_before is None:
            self._board_before = self._editor.design
        self._linking = True
        try:
            self._editor.show_design(new)
        finally:
            self._linking = False

    def _join_board_step(self, step):
        """The part edit is now a step: the board change it led to is part of it."""
        old, self._board_before = self._board_before, None
        if old is not None and old != self._editor.design:
            self._history.join(step, self._editor.board_step(old, self._editor.design))

    def _board_to_part(self, design):
        """Board -> Prepare: a change to the board's edge or holes is the part's outline."""
        from cfrp_app.outline_link import part_for_board, same_outline
        prev, self._link_seen = self._link_seen, design
        if self._linking or self._history.replaying or same_outline(prev, design):
            return
        step = self._history.top                         # the board step this edit just made
        values = part_for_board(design)
        self._linking = True
        try:
            follow = self._controls.take_linked(lambda: self._controls.apply_part_outline(values, design.name))
        finally:
            self._linking = False
        if follow is not None:
            self._history.join(step, follow)

    def _slice_board(self, design, diw_cfg, mode="structural"):
        """Editor -> slicer: the outline becomes the Custom Outline part and
        the ink is sliced on top of it."""
        from cfrp_core.diw import hole_marks, hole_outlines
        self._board = (design, diw_cfg, mode)
        self._controls.set_custom_outline(design.outline, hole_outlines(design), design.name)
        self._controls.set_hole_marks(**hole_marks(design))
        self.show_workspace("preview")
        self._slice()

    def _save_report(self):
        """HTML report of the last slice, with a picture of the 3D view."""
        from PySide6.QtCore import QBuffer, QByteArray, QIODevice

        from cfrp_core.report import html_report
        res = getattr(self, "_last_result", None)
        if res is None:
            QMessageBox.information(self, "Report", "Slice something first.")
            return
        path, _ = QFileDialog.getSaveFileName(self, "Save report", "print_report.html", "HTML (*.html)")
        if not path:
            return
        img = None
        view = getattr(self._results.viewer, "_view", None)
        if view is not None:
            data = QByteArray()
            buf = QBuffer(data)
            buf.open(QIODevice.WriteOnly)
            view.grabFramebuffer().save(buf, "PNG")
            img = bytes(data)
        board = getattr(self, "_last_board", None) if res.config.geometry.shape == "Custom Outline" else None
        html = html_report(fibre=None if board else res, board=board, image_png=img,
                           title=f"Print report: {res.config.geometry.shape}")
        pathlib.Path(path).write_text(html, encoding="utf-8")
        self._status_lbl.setText(f"Report saved: {pathlib.Path(path).name}")

    def _on_finished(self, result):
        self._export_ready = True
        self._set_slicing(False)
        self._controls.clear_problems()
        ink = 0
        if hasattr(result, "diw"):
            ink = len(result.diw.trajectory) if result.diw is not None else 0
            top = max((p["z"] for p in result.diw.trajectory), default=0.0) if result.diw else 0.0
            result = self._show_board(result)
            top = max(top, result.max_z)
        else:
            self._results.show_result(result, prepared=getattr(result, "prepared_view", None))
            top = result.max_z
        self._last_result = result
        if not hasattr(result, "diw") and result.config.geometry.shape != "Custom Outline":
            self._last_board = None
        n = len(result.trajectory)
        parts = ([f"{n:,} fibre points"] if n else []) + ([f"{ink:,} ink points"] if ink else [])
        self._status_lbl.setText(f"{' + '.join(parts) or 'nothing'} · {top:.2f} mm tall")   # status: the pill
        announce(self, self._results.banner.announcement())       # it finished away from the focus

    def _show_board(self, board):
        """Show a structural PCB result (fibre and/or ink in one view, merged
        checks, one G-code). Returns the result shown as the main one."""
        import dataclasses

        from cfrp_core import from_legacy_dict

        from .toolpath_mesh import from_trajectory
        fibre, diw = board.fibre, board.diw
        if fibre is None:      # electronics only: a fibre-less stand-in for the panels
            from cfrp_core.pipeline import SliceResult
            cfg = from_legacy_dict(self._controls.get_params(), layup=self._controls.get_layup())
            top = max((p["z"] for p in diw.trajectory), default=0.0)
            fibre = SliceResult(config=cfg, trajectory=[], target_shapes=[], gcode=board.gcode,
                                validation={"status": "Pass", "messages": []}, max_z=top,
                                constraint_notes=(), info=("Electronics only: no fibre is printed.",),
                                stats={})
        rank = {"Pass": 0, "Warning": 1, "Fail": 2}
        statuses = [fibre.validation["status"]] + ([diw.validation["status"]] if diw else [])
        status = max(statuses, key=rank.get)
        # One issue list for the build (remake plan task 5.3c): each message with its process
        # and the layer "Show on part" goes to (ink: the first layer of the ink it concerns,
        # task 7.3, else the first wires layer; None: the layer it names).
        from .results_panel import layers_in
        rows = [(m, "Fibre", None) for m in fibre.validation["messages"] if not m.startswith("✅")]
        if diw is not None:
            first: dict = {}
            for p in diw.trajectory:
                if p["extruding"]:
                    first[p["feature"]] = min(first.get(p["feature"], p["layer"]), p["layer"])
            inked = min(first.values(), default=None)
            wires = first.get("conductor", inked)
            msgs = diw.validation["messages"]
            features = diw.validation.get("features") or [None] * len(msgs)
            rows += [(m, "Ink", first.get(f, wires)) for m, f in zip(msgs, features, strict=True)
                     if not m.startswith("DRC passed")]
        upper = getattr(board, "fibre_upper", None)
        if upper is not None:
            base = min((p["layer"] for p in upper.trajectory), default=1) - 1    # its layers in the build
            for m in upper.validation["messages"]:
                if not m.startswith("✅"):
                    named = layers_in(m)
                    rows.append((f"Upper laminate: {m}", "Fibre", named[0] + base if named else None))
            statuses.append(upper.validation["status"])
            status = max(statuses, key=rank.get)
        if diw is None:
            rows = [(m, "", ly) for m, _, ly in rows]     # fibre alone: no marks needed
        msgs = [m for m, _, _ in rows] or ["✅ All checks passed."]
        validation = {"status": status, "messages": msgs}
        if rows:
            validation.update(process=[pr for _, pr, _ in rows], layer=[ly for _, _, ly in rows])
        merged = dataclasses.replace(fibre, validation=validation, gcode=board.gcode)
        rows, extra = [("Print mode", board.mode)], None
        if diw is not None:
            st = diw.stats
            rows += [("─" * 20, ""),
                     ("DIW ink", ", ".join(f"{k} {v / 1000:.2f} m" for k, v in st["ink_length_mm"].items())),
                     ("DIW volume", ", ".join(f"{k} {v:.1f} mm³" for k, v in st["ink_volume_mm3"].items())),
                     ("DIW time", f"{st['print_time_s'] / 60:.1f} min, {st['starts']} ink starts"),
                     ("Board origin", f"X {board.offset[0]:.2f}  Y {board.offset[1]:.2f} mm")]
            rows += [(f"R {t['name']}", f"{t['resistance_ohm'] * 1000:.1f} mΩ  ({t['length_mm']:.1f} mm)")
                     for t in diw.validation["traces"]]
            extra = from_trajectory(diw.trajectory, tool=1)
        if upper is not None:
            from .toolpath_mesh import concat
            c = upper.config
            bead = min(float(c.material.needle_dia_mm), float(c.track_gap_mm))
            extra = concat([extra, from_trajectory(upper.trajectory, bead, float(c.layer_height_mm))])
            rows += [("Upper laminate", f"{c.layers} layer(s), {(upper.stats or {}).get('print_time_s', 0) / 60:.1f} min")]
        self._last_board = board
        self._results.show_result(merged, extra=extra, extra_rows=rows, extra_notes=tuple(getattr(board, "notes", ())))
        return merged

    def _on_failed(self, msg: str):
        self._export_ready = False
        self._set_slicing(False)
        self._results.set_error(msg)
        announce(self, self._results.banner.announcement(), assertive=True)
        marked = self._controls.mark_problems(msg)
        hint = f" (see the red setting{'s' if len(marked) > 1 else ''})" if marked else ""
        self._status_lbl.setText(f"Failed: {msg[:80]}{hint}")

    def _write_turbine_kit(self):
        """Matching projects for the blade, hub disc and nose cone, the hub's
        drilling template and the assembly notes, from these settings."""
        from cfrp_core.turbine import write_kit

        folder = QFileDialog.getExistingDirectory(self, "Folder for the wind turbine kit")
        if not folder:
            return
        try:
            written = write_kit(folder, self._project_params(), app=self.windowTitle())
        except Exception as exc:
            QMessageBox.critical(self, "Kit failed", str(exc))
            return
        QMessageBox.information(
            self, "Wind turbine kit written",
            f"Wrote to {folder}:\n  " + "\n  ".join(p.name for p in written)
            + "\n\nOpen each project, slice it and save its G-code. assembly.txt lists what to print, buy "
              "and drill, and how it goes together.",
        )

    def _specimen_base(self):
        """The current material, speed and G-code settings as a config."""
        from cfrp_core import from_legacy_dict, resolve_process_constraints
        cfg = from_legacy_dict(self._controls.get_params(), layup=self._controls.get_layup())
        return resolve_process_constraints(cfg).config

    def _test_specimens(self):
        """The Specimens workspace."""
        self.show_workspace("specimens")

    def _show_specimen_result(self, result):
        """A written specimen bed, in the 3D viewer."""
        self._specimen_job = self._specimens.form.job
        self.show_workspace("preview")
        self._on_finished(result)
        files = self._specimens.form.files
        self._status_lbl.setText(f"Specimens written: {files[0].stem} (shown)"
                                 + (f" and {len(files) - 1} more" if len(files) > 1 else ""))

    # ------------------------------------------------------------------
    # Library
    # ------------------------------------------------------------------
    def _load_part(self, params: dict):
        """A library part into the settings: its part settings over the
        defaults; the machine and fibre / resin settings in use are kept."""
        from cfrp_core.library import PROFILE_KEYS
        base = {k: v for k, v in self._controls._defaults.items() if k not in PROFILE_KEYS}
        base.update({k: v for k, v in params.items() if k not in PROFILE_KEYS})
        self._controls.load_params(base)
        self.show_workspace("prepare")
        self._left.setCurrentWidget(self._controls)
        self._status_lbl.setText(f"Loaded part: {params.get('shape', 'part')}. Machine and fibre settings kept.")

    def _add_specimen(self, template_id: str):
        """Library > Add to bed: the Specimens workspace with that specimen."""
        self.show_workspace("specimens")
        if self._specimens.form.select_template(template_id):
            self._status_lbl.setText(f"{template_id}: set the levels and count, then Write files.")

    def _write_coupon(self, kind: str):
        """Library > Write G-code: one calibration coupon for these settings."""
        from cfrp_core.calibration import make_coupon
        path, _ = QFileDialog.getSaveFileName(self, "Save calibration G-code", f"calibration_{kind}.gcode",
                                              "G-code (*.gcode);;All files (*)")
        if not path:
            return
        try:
            _, gcode = make_coupon(kind, self._specimen_base(), self._machine)
            pathlib.Path(path).write_text(gcode, encoding="utf-8")
        except Exception as exc:
            QMessageBox.critical(self, "Calibration failed", str(exc))
            return
        self._status_lbl.setText(f"Calibration coupon written: {pathlib.Path(path).name}. "
                                 "Its header says how to read the print.")

    def _save_measurement(self, key: str, value: float):
        """Calibrate > Save to material: set the measured value (an ordinary,
        undoable edit) and keep it in the user's fibre & resin preset."""
        from cfrp_app import schema
        setting = schema.BY_KEY[key]
        try:
            self._controls.set_setting(key, value)
            value = self._controls.setting(key)            # as the field rounds it
            preset = self._controls.presets["material"].record(key, value)
        except (ValueError, OSError) as exc:
            QMessageBox.warning(self, "Not saved", str(exc))
            return
        said = f"Saved: {setting.label} {value:g} {setting.unit} in {preset.name}.".replace("  ", " ")
        self._calibrate.show_saved(key, said)
        self._status_lbl.setText(said)

    def _generate_calibration(self):
        """Write the fibre calibration coupons and the ink flow coupon."""
        from cfrp_core import from_legacy_dict, resolve_process_constraints
        from cfrp_core.calibration import COUPONS, make_coupon

        folder = QFileDialog.getExistingDirectory(self, "Folder for calibration G-code")
        if not folder:
            return
        try:
            cfg = from_legacy_dict(self._controls.get_params(), layup=self._controls.get_layup())
            cfg = resolve_process_constraints(cfg).config
            written = []
            for kind in COUPONS:
                _, gcode = make_coupon(kind, cfg, self._machine)
                path = pathlib.Path(folder) / f"calibration_{kind}.gcode"
                path.write_text(gcode, encoding="utf-8")
                written.append(path.name)
            from cfrp_core.diw.calibration import flow_coupon
            path = pathlib.Path(folder) / "calibration_ink_flow.gcode"
            path.write_text(flow_coupon(self._editor.diw_config()), encoding="utf-8")
            written.append(path.name)
        except Exception as exc:
            QMessageBox.critical(self, "Calibration failed", str(exc))
            return
        QMessageBox.information(
            self, "Calibration G-code written",
            f"Wrote to {folder}:\n  " + "\n  ".join(written)
            + "\n\nEach file's header says how to read the print.",
        )

    # ------------------------------------------------------------------
    # Parameter save / load / reset
    # ------------------------------------------------------------------
    def _save_params(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "Save Parameters", "cfrp_params.json",
            "JSON files (*.json);;All files (*)"
        )
        if not path:
            return
        params = self._controls.get_params()
        params["layup_seq"] = self._controls.layup_edit.text()
        pathlib.Path(path).write_text(
            json.dumps(params, indent=2), encoding="utf-8"
        )
        self._push_recent(path)
        self._status_lbl.setText(f"Saved: {pathlib.Path(path).name}")

    def _load_from_path(self, path: str):
        if str(path).lower().endswith(".cfrpproj"):
            self._open_project(path)
            return
        try:
            params = json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
        except Exception as exc:
            QMessageBox.critical(self, "Load failed", str(exc))
            return
        ignored = self._controls.load_params(params)
        self._project_path = None            # a settings file: Save asks where the project goes
        self._push_recent(path)
        self._status_lbl.setText(f"Loaded: {pathlib.Path(path).name}")
        self._report_ignored(ignored, path)

    def _report_ignored(self, ignored, path):
        """Say which settings of a file this version did not use (it was
        saved by another version), instead of dropping them silently."""
        if not ignored:
            return
        shown = ", ".join(ignored[:12]) + (f" and {len(ignored) - 12} more" if len(ignored) > 12 else "")
        self._status_lbl.setText(f"Loaded {pathlib.Path(path).name}: {len(ignored)} setting(s) ignored")
        if not getattr(self, "_quiet", False):
            QMessageBox.information(
                self, "Some settings were not used",
                f"{len(ignored)} setting(s) in {pathlib.Path(path).name} are not used by this version and "
                f"were ignored:\n\n{shown}")

    # ------------------------------------------------------------------
    # Projects: settings + PCB design + ink settings + print mode
    # ------------------------------------------------------------------
    def _project_params(self) -> dict:
        params = self._controls.get_params()
        params["layup_seq"] = self._controls.layup_edit.text()
        m = self._controls.get_machine()
        params.update(bed_x=m.bed_x_mm, bed_y=m.bed_y_mm, z_max=m.z_max_mm, bed_margin=m.margin_mm)
        return params

    def save_project(self, path: str):
        from cfrp_core.project import SUFFIX, save_project
        if not str(path).lower().endswith(SUFFIX):
            path = str(path) + SUFFIX
        save_project(path, self._project_params(), self._editor.design, self._editor.diw_config(),
                     self._editor.print_mode(), app=self.windowTitle(),
                     specimen_job=self._current_specimen_job())
        self._project_path = str(path)
        self._push_recent(path)
        self._status_lbl.setText(f"Project saved: {pathlib.Path(path).name}")
        return path

    def _current_specimen_job(self):
        """The Test Specimens job to keep in the project: the tab's, if it
        is valid, else the last one written."""
        try:
            job = self._specimens.form.current_job()
        except ValueError:
            job = self._specimen_job
        return job.model_dump(mode="json") if job is not None else None

    def save(self):
        """File > Save (Ctrl+S): the project, where it was opened or last saved."""
        if self._project_path:
            return self.save_project(self._project_path)
        return self.save_as()

    def save_as(self):
        path, _ = QFileDialog.getSaveFileName(self, "Save Project", self._project_path or "part.cfrpproj",
                                              "CFRP projects (*.cfrpproj);;All files (*)")
        if path:
            return self.save_project(path)
        return None

    def _open_dialog(self):
        path, _ = QFileDialog.getOpenFileName(self, "Open", "", "Projects and settings (*.cfrpproj *.json);;"
                                              "CFRP projects (*.cfrpproj);;Settings (*.json);;All files (*)")
        if path:
            self._load_from_path(path)

    def _open_project(self, path=None):
        from cfrp_core.project import load_project
        if not path:
            path, _ = QFileDialog.getOpenFileName(self, "Open Project", "",
                                                  "CFRP projects (*.cfrpproj);;All files (*)")
            if not path:
                return
        try:
            proj = load_project(path)
        except ValueError as exc:
            QMessageBox.critical(self, "Open failed", str(exc))
            return
        ignored = list(proj["ignored"]) + self._controls.load_params(proj["params"])
        if proj["board"] is not None:
            self._editor.commit(proj["board"])
            self._editor.fit()
        if proj["diw"] is not None:
            self._editor.load_diw_config(proj["diw"])
        self._editor.set_print_mode(proj["print_mode"])
        self._specimen_job = None
        if proj.get("specimen_job"):
            from cfrp_core.specimens import SpecimenJob
            try:
                self._specimen_job = SpecimenJob.model_validate(proj["specimen_job"])
                self._specimens.form.set_job(self._specimen_job)
            except ValueError:
                ignored.append("specimen_job")
        if proj["params"].get("shape") == "Custom Outline" and proj["board"] is not None:
            self._board = (proj["board"], self._editor.diw_config(), self._editor.print_mode())
        self._project_path = str(path)
        self._push_recent(path)
        self._status_lbl.setText(f"Project opened: {pathlib.Path(path).name}")
        self._report_ignored(ignored, path)

    def _undo(self):
        """One undo for the app (task 5.2): the last step, board or settings,
        whichever workspace is shown."""
        self._controls.flush_history()
        label = self._history.undo(None)
        if label:
            self._status_lbl.setText(f"Undid: {label.lower()}.")

    def _redo(self):
        label = self._history.redo(None)
        if label:
            self._status_lbl.setText(f"Redid: {label.lower()}.")

    def _reset_params(self):
        self._controls.reset()
        self._status_lbl.setText("Settings reset to their defaults.")

    # ------------------------------------------------------------------
    # Recent files
    # ------------------------------------------------------------------
    def _recent_paths(self) -> list[str]:
        raw = self._settings.value("recentFiles", [])
        return raw if isinstance(raw, list) else [raw] if raw else []

    def _push_recent(self, path: str):
        paths = [p for p in self._recent_paths() if p != path]
        paths.insert(0, path)
        self._settings.setValue("recentFiles", paths[:_MAX_RECENT])
        self._rebuild_recent_menu()

    def _rebuild_recent_menu(self):
        self._recent_menu.clear()
        paths = self._recent_paths()
        if not paths:
            placeholder = self._recent_menu.addAction("(none)")
            placeholder.setEnabled(False)
            return
        for p in paths:
            label = pathlib.Path(p).name
            act = self._recent_menu.addAction(label)
            act.setToolTip(p)
            act.triggered.connect(lambda checked=False, fp=p: self._load_from_path(fp))
        self._recent_menu.addSeparator()
        clear_act = self._recent_menu.addAction("Clear Recent Files")
        clear_act.triggered.connect(self._clear_recent)

    def _clear_recent(self):
        self._settings.remove("recentFiles")
        self._rebuild_recent_menu()

    # ------------------------------------------------------------------
    # About dialog
    # ------------------------------------------------------------------
    # --- workspaces ------------------------------------------------------------
    def workspace(self) -> str:
        """The workspace shown: prepare, preview, board or tests."""
        return next(k for k, w in self._workspace_pages.items() if w is self._pages.currentWidget())

    def show_workspace(self, key: str) -> None:
        """Show a workspace. Prepare and Preview share the 3D view: it moves
        to the one shown (Prepare without the details panel). "specimens"
        and "calibrate" open that section of Test prints."""
        if key in ("specimens", "calibrate"):
            self._tests.show_section(key)
            key = "tests"
        self._controls.flush_history()     # a settings edit being typed is a step before the next view's
        page = self._workspace_pages[key]
        if key == "prepare" and self._results.parent() is not self._prepare_split:
            sizes = self._prepare_split.sizes()
            self._prepare_split.insertWidget(1, self._results)
            if len(sizes) == 2 and all(sizes):
                self._prepare_split.setSizes(sizes)
        elif key == "preview" and self._results.parent() is not self._preview_page:
            self._preview_page.layout().addWidget(self._results)
        if key in ("prepare", "preview"):
            self._results.set_preview_mode(key == "preview")
        if key == "board":
            self._editor.set_min_radius(self._controls.setting("min_radius"))
        self._pages.setCurrentWidget(page)
        self._bar.set_current(key)
        self._update_primary()
        if key == "prepare":
            self._refresh_build()

    def _fit_stack(self, folded: bool) -> None:
        """Give the 3D view the room the Layer Stack frees when folded (and
        take some back when it opens)."""
        split = self._prepare_split
        sizes = split.sizes()
        if len(sizes) != 3 or not any(sizes):
            return
        want = self._stack.minimumWidth() if folded else 260
        sizes[1] = max(200, sizes[1] + sizes[2] - want)
        sizes[2] = want
        split.setSizes(sizes)

    # --- command palette and shortcut map (remake plan task 6.2) ---------------------------
    def open_palette(self):
        """The command palette (Ctrl+K): every menu action and every setting."""
        from .command_palette import CommandPalette
        if getattr(self, "_palette", None) is None:
            self._palette = CommandPalette(self._palette_commands, self)
        self._palette.open_palette()
        return self._palette

    def _palette_commands(self):
        from cfrp_app import schema

        from .command_palette import Command, menu_commands
        settings = [Command(f"Setting: {s.short} ({s.section})", lambda k=s.key: self.go_to_setting(k), tip=s.label,
                            words=s.old)                                 # its name before task 8.3
                    for s in schema.SETTINGS if s.key in self._controls._rows]
        return menu_commands(self.menuBar()) + settings

    def go_to_setting(self, key: str) -> bool:
        """Prepare with the setting in view and focused; says so when it does
        not apply to this part."""
        from cfrp_app import schema
        self.set_side_panels(True)
        self.show_workspace("prepare")
        self._left.setCurrentWidget(self._controls)
        if self._controls.focus_setting(key):
            return True
        self._status_lbl.setText(f"{schema.BY_KEY[key].short} is not used for this part.")
        return False

    def shortcut_map(self):
        """Help > Keyboard shortcuts (not shown: the caller execs it)."""
        from .command_palette import ShortcutMap
        return ShortcutMap(self.menuBar(), self)

    def show_library(self) -> None:
        """Prepare, with the Library open and its search focused (Ctrl+L)."""
        self.set_side_panels(True)
        self.show_workspace("prepare")
        self._left.setCurrentWidget(self._library)
        self._library.search.setFocus()

    def slice_now(self) -> None:
        """Slice (F5): slice and show the result in Preview. In Board it
        slices the board, fibre and ink (audit C8: one Slice in the app)."""
        if self.workspace() == "board":
            self._editor.request_slice()
            return
        self.show_workspace("preview")
        self._slice()

    # --- settings by key (the test API; see ControlsPanel.set_setting) ------
    def setting(self, key: str):
        """A fibre setting as its field shows it."""
        return self._controls.setting(key)

    def set_setting(self, key: str, value) -> None:
        """Set a fibre setting as a user would (it is recorded for undo and
        starts the auto-slice timer like an edit)."""
        self._controls.set_setting(key, value)

    def set_theme(self, choice: str, save: bool = True):
        """System, dark or light; applies at once, no restart."""
        theme_manager().set_choice(choice, self._settings, save=save)
        for c, act in self._theme_actions.items():
            act.setChecked(c == choice)

    def _show_about(self):
        import sys

        import PySide6
        from PySide6.QtWidgets import QDialog, QDialogButtonBox, QVBoxLayout

        import cfrp_core
        dlg = QDialog(self)
        dlg.setWindowTitle("About CFRP Slicer Pro")
        dlg.setMinimumWidth(380)
        layout = QVBoxLayout(dlg)

        lines = [
            "<b>CFRP Slicer Pro</b>",
            "Continuous Fibre Reinforced Polymer multi-layer slicer",
            f"Version {cfrp_core.__version__}",
            "",
            f"Python {sys.version.split()[0]}",
            f"PySide6 {PySide6.__version__}",
            "",
            "One continuous, UV-cured fibre stroke per part: flat laminates, Z shells, "
            "STL models, structural PCBs and wind turbine parts.",
            "See CHANGELOG.md for what each version added.",
        ]
        for line in lines:
            lbl = QLabel(line)
            lbl.setWordWrap(True)
            lbl.setAlignment(Qt.AlignCenter)
            layout.addWidget(lbl)

        bb = QDialogButtonBox(QDialogButtonBox.Ok)
        bb.accepted.connect(dlg.accept)
        layout.addWidget(bb)
        dlg.exec()
