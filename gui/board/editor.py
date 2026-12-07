"""The board editor widget: its layout (Easy and Advanced) and state; the rest of its methods come from the mixins in this package."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import (
    QKeySequence,
    QShortcut,
)
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QFormLayout,
    QGraphicsScene,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QMenu,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSplitter,
    QStackedWidget,
    QTabWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
    QWidgetAction,
)

from cfrp_app.history import History
from cfrp_core.diw import (
    FOOTPRINTS,
    example_board,
)

from ..a11y import one_tab_stop
from ..design.runtime import manager as theme_manager
from ..settings_help import DIW_HELP
from .canvas import _Canvas
from .commands import BoardCommands
from .common import (
    GUIDE,
    HINTS,
    MODES,
    TOOLS,
    _slice_hint,
    _spin,
    _step,
)
from .files import BoardFiles
from .ink_settings import BoardInkSettings
from .inspector import BoardInspector
from .palette import BoardPalette
from .render import BoardRender


class PcbEditor(BoardPalette, BoardInspector, BoardInkSettings, BoardCommands, BoardRender, BoardFiles, QWidget):
    """Board editor. `slice_requested(design, diw_config, mode)` asks the
    main window to slice; `design_changed` fires on every edit."""

    slice_requested = Signal(object, object, str)
    design_changed = Signal(object)
    mode_changed = Signal(str)         # the print mode (both boxes are one setting)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.design = example_board()
        self._hist = History()               # board steps; the window shares one with the settings (task 5.2)
        self._tool = "select"
        self._place_key = None
        self._draft: list[tuple[float, float]] = []
        self._drag_from = None
        self._preview = None
        self._sels = []
        self._clipboard = None
        self._vdrag = None
        self._band = None
        self._cursor = (0.0, 0.0)
        self._min_radius = 3.0
        self.path = None
        self.last_drc = {"status": "Pass", "messages": [], "nets": [], "traces": []}

        self.scene = QGraphicsScene(self)
        self.canvas = _Canvas(self.scene)
        self.canvas.setAccessibleName("Board drawing")
        self.canvas.wants_escape = lambda: bool(getattr(self, "_draft", None) or getattr(self, "_sels", None)
                                                or getattr(self, "_tool", "select") != "select")
        self.canvas.setAccessibleDescription("Click to select, drag to move; R rotates, Delete removes, "
                                             "Enter finishes a wire, Esc cancels; Ctrl+C, Ctrl+V and "
                                             "Ctrl+D copy, paste and duplicate")
        theme_manager().changed.connect(self._theme_changed)
        self.canvas.pressed.connect(self._press)
        self.canvas.moved.connect(self._move)
        self.canvas.released.connect(self._release)
        self.canvas.double.connect(self._double)
        self.canvas.key.connect(self._key)
        self.canvas.dropped.connect(self._drop)

        # ---- mode switch (on the left panel it changes) + top bar ----------------
        mode_row = QHBoxLayout()
        mode_row.setSpacing(0)
        self._mode_btns = QButtonGroup(self)
        for label, adv in (("Simple", False), ("Advanced", True)):
            b = QToolButton()
            b.setObjectName("segLeft" if not adv else "segRight")
            b.setText(label)
            b.setCheckable(True)
            b.setMinimumHeight(28)
            b.setMinimumWidth(84)
            b.setChecked(not adv)
            b.setToolTip("Simple: step by step with simple choices.  Advanced: every tool and setting."
                         if not adv else "Every drawing tool, net names and the full DIW process settings.")
            b.clicked.connect(lambda _=False, a=adv: self.set_advanced(a))
            self._mode_btns.addButton(b)
            mode_row.addWidget(b)
        one_tab_stop(self._mode_btns.buttons())
        mode_row.addStretch(1)
        top = QHBoxLayout()
        top.setSpacing(4)
        for label, cb, tip in (("New", self.new_design, "Start an empty board"),
                               ("Example", self.load_example, "Load an example board (LED + strain gauge)"),
                               ("Fit", self.fit, "Show the whole board")):
            b = QPushButton(label)
            b.setToolTip(tip)
            b.clicked.connect(cb)
            top.addWidget(b)
        imp = QPushButton("Import / export")
        imp.setToolTip("Board files (.spcb.json), a board outline (DXF) or a netlist; export the design as DXF. "
                       "File > Save keeps the board in the project.")
        menu = QMenu(imp)
        menu.addAction("Open board file…", self.open_design)
        menu.addAction("Save board file…", self.save_design_as)
        menu.addSeparator()
        menu.addAction("Board outline from DXF…", self.import_dxf_dialog)
        menu.addAction("Netlist (which pads connect)…", self.import_netlist_dialog)
        menu.addSeparator()
        menu.addAction("Export DXF…", self.export_dxf_dialog)
        imp.setMenu(menu)
        self._io_menu = menu
        top.addWidget(imp)
        self.show_links = QCheckBox("Show connections")
        self.show_links.setChecked(True)
        self.show_links.setToolTip("Dashed lines between pads that should be connected (same net) but are "
                                   "not wired yet")
        self.show_links.toggled.connect(lambda _: self.redraw(live=True))
        top.addWidget(self.show_links)
        # How to: a popover, not a side tab of text (controls audit C7)
        self.help_btn = QPushButton("How to…")
        self.help_btn.setToolTip("How to design a board, in 6 steps")
        help_menu = QMenu(self.help_btn)
        self.guide = QLabel(GUIDE)
        self.guide.setWordWrap(True)
        self.guide.setTextFormat(Qt.RichText)
        self.guide.setFixedWidth(440)
        self.guide.setContentsMargins(10, 8, 10, 8)
        guide_action = QWidgetAction(help_menu)
        guide_action.setDefaultWidget(self.guide)
        help_menu.addAction(guide_action)
        self.help_btn.setMenu(help_menu)
        top.addWidget(self.help_btn)
        top.addStretch()
        self.coord_lbl = QLabel("")
        self.coord_lbl.setObjectName("viewInfo")
        top.addWidget(self.coord_lbl)

        # ---- left: easy steps / advanced tools ----------------------------------------
        self.left = QStackedWidget()
        self.left.addWidget(self._build_easy())
        self.left.addWidget(self._build_advanced())
        for i in range(self.left.count()):          # the scroll area frames them: no second margin (task 8.1)
            self.left.widget(i).layout().setContentsMargins(0, 0, 2, 0)
        left_scroll = QScrollArea()
        left_scroll.setWidgetResizable(True)
        left_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        left_scroll.setWidget(self.left)
        left_scroll.setMinimumWidth(270)
        left_scroll.setAccessibleName("Board tools")
        left_scroll.setAccessibleDescription("The steps (Simple) or the tools and new item settings (Advanced)")
        left_w = QWidget()
        left_col = QVBoxLayout(left_w)
        left_col.setContentsMargins(0, 0, 0, 0)
        left_col.setSpacing(4)
        left_col.addLayout(mode_row)
        left_col.addWidget(left_scroll, 1)

        self.hint = QLabel(HINTS["select"])
        self.hint.setObjectName("hint")
        self.hint.setWordWrap(True)
        centre = QVBoxLayout()
        centre.setContentsMargins(0, 0, 0, 0)
        centre.addLayout(top)
        centre.addWidget(self.canvas, 1)
        centre.addWidget(self.hint)
        mid = QWidget()
        mid.setLayout(centre)

        # ---- right: selected item on top, then tabs (checks / ink / layers) ------
        self.prop_box = QGroupBox("Selected")
        self.prop_form = QFormLayout(self.prop_box)
        checks = QWidget()
        dl = QVBoxLayout(checks)
        dl.setContentsMargins(4, 4, 4, 4)
        self.drc_status = QLabel("")
        self.drc_status.setWordWrap(True)
        dl.addWidget(self.drc_status)
        self.drc_list = QListWidget()
        self.drc_list.setWordWrap(True)
        self.drc_list.setObjectName("issues")
        self.drc_list.setAccessibleName("Checks")
        self.drc_list.setAccessibleDescription("Problems the board checker found, and each wire's resistance")
        dl.addWidget(self.drc_list, 1)
        self.diw_box = QScrollArea()
        self.diw_box.setWidgetResizable(True)
        self.diw_box.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.diw_box.setWidget(self._build_diw_box())
        self.diw_box.setAccessibleName("Ink settings")
        self.diw_box.setAccessibleDescription("The ink process: needle, line width, layers, speeds and commands")
        from ..layer_stack_ui import LayerStackTable
        self.layers_tab = LayerStackTable()
        self.layers_tab.changed.connect(self._layers_changed)
        self.side_tabs = QTabWidget()
        self.side_tabs.setAccessibleName("Board side panel")
        self.side_tabs.setAccessibleDescription("Checks, Ink settings and Layers")
        self.side_tabs.addTab(checks, "Checks")
        self.side_tabs.addTab(self.diw_box, "Ink settings")
        self.side_tabs.addTab(self.layers_tab, "Layers")
        right_w = QWidget()
        right = QVBoxLayout(right_w)
        right.setContentsMargins(0, 0, 0, 0)
        right.addWidget(self.prop_box)
        right.addWidget(self.side_tabs, 1)
        right_w.setMinimumWidth(300)

        split = QSplitter(Qt.Horizontal)
        split.setChildrenCollapsible(False)
        split.addWidget(left_w)
        split.addWidget(mid)
        split.addWidget(right_w)
        split.setStretchFactor(0, 0)
        split.setStretchFactor(1, 1)
        split.setStretchFactor(2, 0)
        split.setSizes([300, 900, 360])
        self.split = split
        lay = QHBoxLayout(self)
        lay.setContentsMargins(2, 2, 2, 2)
        lay.addWidget(split)

        QShortcut(QKeySequence.Undo, self, self.undo)
        QShortcut(QKeySequence.Redo, self, self.redo)
        QShortcut(QKeySequence("Ctrl+Y"), self, self.redo)
        # The Easy and Advanced print-mode boxes are one setting.
        self.mode_cb.currentIndexChanged.connect(lambda i: self.adv_mode_cb.setCurrentIndex(i))
        self.adv_mode_cb.currentIndexChanged.connect(lambda i: self.mode_cb.setCurrentIndex(i))
        self.mode_cb.currentIndexChanged.connect(self._diw_states)
        self.mode_cb.currentIndexChanged.connect(lambda _i: self.mode_changed.emit(self.mode_cb.currentData()))
        self.set_advanced(False)
        self.redraw()
        self._show_props()
        self.fit()

    # ------------------------------------------------------------------
    # Advanced mode
    # ------------------------------------------------------------------
    def _build_advanced(self):
        w = QWidget()
        v = QVBoxLayout(w)
        v.setSpacing(6)
        box, lay = _step("", "Tools")
        grid = QGridLayout()
        grid.setSpacing(4)
        self._tool_btns = QButtonGroup(self)
        self._tool_btns.setExclusive(True)
        for k, (key, label, tip) in enumerate(TOOLS):
            b = QToolButton()
            b.setObjectName("tool")
            b.setText(label)
            b.setToolTip(tip)
            b.setCheckable(True)
            b.setMinimumHeight(30)
            b.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
            b.setChecked(key == "select")
            b.clicked.connect(lambda _=False, kk=key: self.set_tool(kk))
            self._tool_btns.addButton(b)
            if key == "select":
                grid.addWidget(b, 0, 0, 1, 2)
            else:
                grid.addWidget(b, 1 + (k - 1) // 2, (k - 1) % 2)
        one_tab_stop(self._tool_btns.buttons())             # the arrow keys move in the grid
        lay.addLayout(grid)
        b = QPushButton("Auto-route connections")
        b.setToolTip("Draw a wire for every dashed connection (same-net pads)")
        b.clicked.connect(self.auto_route)
        lay.addWidget(b)
        v.addWidget(box)

        box, lay = _step("", "New item settings")
        form = QFormLayout()
        form.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
        self.grid_spin = _spin(0.1, 10, 1.0, 0.1, 2)
        self.grid_spin.setToolTip("Everything snaps to this grid")
        self.grid_spin.valueChanged.connect(self._set_grid)
        form.addRow("Grid", self.grid_spin)
        self.width_spin = _spin(0.2, 20, 0.8)
        self.width_spin.setToolTip("Width of new wires")
        form.addRow("Wire width", self.width_spin)
        self.level2_chk = QCheckBox("Crossover (level 2)")
        self.level2_chk.setToolTip("New wires go on level 2: they may cross other nets' wires, which get a "
                                   "printed insulating bridge where they cross. They join their own net where "
                                   "they touch it. Never over another net's pad.")
        form.addRow("", self.level2_chk)
        self.net_edit = QLineEdit()
        self.net_edit.setPlaceholderText("auto")
        self.net_edit.setToolTip("Signal name for new wires and pads. Empty = take it from the pad the wire "
                                 "starts on. Different names that touch are reported as a short.")
        form.addRow("Net", self.net_edit)
        self.hole_spin = _spin(0.5, 30, 3.2)
        self.hole_spin.setToolTip("Diameter of new holes (3.2 mm fits an M3 screw)")
        form.addRow("Hole Ø", self.hole_spin)
        self.pad_w = _spin(0.2, 30, 1.6)
        self.pad_h = _spin(0.2, 30, 1.6)
        self.pad_w.setToolTip("Width of new pads")
        self.pad_h.setToolTip("Height of new pads")
        form.addRow("Pad width", self.pad_w)
        form.addRow("Pad height", self.pad_h)
        self.pad_shape = QComboBox()
        self.pad_shape.addItems(["rect", "circle"])
        self.pad_shape.setToolTip("Shape of new pads: rectangle or circle")
        form.addRow("Pad shape", self.pad_shape)
        self.zone_kind = QComboBox()
        self.zone_kind.addItems(["conductor", "dielectric", "keepout"])
        self.zone_kind.setToolTip("conductor = filled with ink; dielectric = extra insulation; "
                                  "keepout = no ink allowed here")
        form.addRow("Zone kind", self.zone_kind)
        self.fp_combo = QComboBox()
        self.fp_combo.addItems(list(FOOTPRINTS))
        self.fp_combo.setToolTip("The part the Part tool places")
        form.addRow("Part", self.fp_combo)
        self.fp_angle = _spin(-360, 360, 0, 90, 0, "°")
        self.fp_angle.setToolTip("Angle of the next part placed")
        form.addRow("Part angle", self.fp_angle)
        self.fp_ref = QLineEdit("U1")
        self.fp_ref.setToolTip("Name of the next part (counts up)")
        form.addRow("Part name", self.fp_ref)
        lay.addLayout(form)
        v.addWidget(box)

        box, lay = _step("", "Sensors")
        grid = QGridLayout()
        for k, (label, cb, tip) in enumerate((
                ("Strain gauge…", self._add_meander, "Zigzag wire whose resistance changes when the board bends"),
                ("Electrodes…", self._add_ide, "Interlocking combs: touch / humidity / strain sensing"),
                ("Coil…", self._add_coil, "Flat spiral: NFC antenna, inductor or heater"))):
            b = QPushButton(label)
            b.setToolTip(tip)
            b.clicked.connect(cb)
            grid.addWidget(b, k // 2, k % 2)
        lay.addLayout(grid)
        v.addWidget(box)

        box, lay = _step("", "Selection")
        row = QGridLayout()                          # two columns, like Sensors: three in a row did not fit
        for k, (label, cb, tip) in enumerate((
                ("Rotate 90°", lambda: self.rotate_selected(90), "Rotate 90° (R; Shift+R back)"),
                ("Duplicate", self.duplicate_selected, "Copy and paste the selection (Ctrl+D)"),
                ("Delete", self.delete_selected, "Remove (Delete)"))):
            b = QPushButton(label)
            b.setToolTip(tip)
            b.clicked.connect(cb)
            row.addWidget(b, k // 2, k % 2)
        lay.addLayout(row)
        tip = QLabel("Shift+click adds to the selection · drag on empty board to select an area · "
                     "select a wire or the board edge to drag its corners · right-click for Copy and Paste")
        tip.setObjectName("hint")
        tip.setWordWrap(True)
        lay.addWidget(tip)
        v.addWidget(box)

        box, lay = _step("", "Print")
        self.adv_mode_cb = QComboBox()
        for label, key in MODES:
            self.adv_mode_cb.addItem(label, key)
        self.adv_mode_cb.setToolTip(DIW_HELP["print_mode"])
        self.adv_mode_cb.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.adv_mode_cb.setMinimumContentsLength(16)   # long mode names elide: the panel has no side scroll
        lay.addWidget(self.adv_mode_cb)
        lay.addWidget(_slice_hint())
        v.addWidget(box)
        v.addStretch()
        return w

    def set_advanced(self, on: bool):
        self.advanced = bool(on)
        self.left.setCurrentIndex(1 if on else 0)
        for i in range(self.left.count()):              # the stack sizes to the page shown, not the widest
            page = self.left.widget(i)
            pol = QSizePolicy.Preferred if i == self.left.currentIndex() else QSizePolicy.Ignored
            page.setSizePolicy(pol, pol)
        self.left.updateGeometry()
        self.side_tabs.setTabVisible(1, on)          # Ink settings: advanced only
        # (the tab shows / hides its page: forcing the page visible drew it
        # over whichever tab was open)
        if not on and self.side_tabs.currentIndex() == 1:
            self.side_tabs.setCurrentIndex(0)
        for b, adv in zip(self._mode_btns.buttons(), (False, True), strict=False):
            b.setChecked(adv == self.advanced)
        self._diw_states()

    def import_export_actions(self) -> list[str]:
        return [a.text() for a in self._io_menu.actions() if not a.isSeparator()]

    def side_tab_names(self) -> list[str]:
        """The side tabs shown (Ink settings only in Advanced)."""
        return [self.side_tabs.tabText(i) for i in range(self.side_tabs.count()) if self.side_tabs.isTabVisible(i)]

    def guide_text(self) -> str:
        return self.guide.text()


__all__ = ["PcbEditor"]
