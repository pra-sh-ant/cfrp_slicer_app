"""The Library tab: every part a user can start from (cfrp_core.library), in
one searchable list. Each item has one main action, also on double-click
and Enter:

    Test specimens       Add to bed        -> add_specimen(template id)
                         Load as part      -> load_part(specimen_part(id, settings in use))
    Calibration coupons  Write G-code...   -> write_coupon(kind)
    Sample parts         Load              -> load_part(part settings)
    My parts             Load / Delete     -> load_part(part settings)

"Save current as part..." keeps the part settings in use (not the machine or
material) under a name in My parts.

With nothing picked, the panel shows an empty state: how to start (a
sample, a specimen, a coupon, an STL file or the plate in Settings)."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from cfrp_core.library import (
    CATEGORIES,
    LibraryItem,
    catalogue,
    delete_part,
    save_part,
    specimen_part,
    specimen_part_note,
)

from .design.runtime import color as theme_color

_ACTIONS = {"specimen": "Add to bed", "calibration": "Write G-code…", "sample": "Use part", "kit": "Write kit…",
            "mine": "Use part"}
_TIPS = {"specimen": "Put this specimen on the specimen bed (Test prints)",
         "calibration": "Write this coupon's G-code to a file", "sample": "Load this part into the settings",
         "kit": "Write the kit's projects and notes into a folder", "mine": "Load this part into the settings"}
_EMPTY_MINE = "No saved parts yet: set up a part, then Save current as part…"
_ROLE = Qt.UserRole


class LibraryPanel(QWidget):
    """`current_params()` -> the settings in use (for Save current as part).
    `template_root` / `parts_root`: folders (tests; default the user's)."""

    load_part = Signal(dict)          # part settings (no machine / material keys)
    add_specimen = Signal(str)        # template id
    write_coupon = Signal(str)        # coupon kind
    write_kit = Signal(str)           # kit id
    parts_changed = Signal()          # a part of mine was saved or deleted
    open_stl = Signal()               # empty state: "Open an STL file…"
    show_settings = Signal()          # empty state: "Set up a plate in Settings"

    def __init__(self, current_params, template_root=None, parts_root=None, parent=None):
        super().__init__(parent)
        self._current, self._troot, self._proot = current_params, template_root, parts_root
        self._items: list[LibraryItem] = []
        lay = QVBoxLayout(self)
        lay.setContentsMargins(6, 6, 6, 6)
        lay.setSpacing(6)

        self.search = QLineEdit()
        self.search.setObjectName("settingsSearch")
        self.search.setPlaceholderText("Search parts, standards, shapes…")
        self.search.setClearButtonEnabled(True)
        self.search.setAccessibleName("Search the library")
        self.search.textChanged.connect(self._fill)
        lay.addWidget(self.search)

        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.setAccessibleName("Library")
        self.tree.setAccessibleDescription("Parts, tests and examples to start from; Enter uses the one chosen")
        self.tree.currentItemChanged.connect(self._show)
        self.tree.itemActivated.connect(lambda *_: self.run_primary())     # double-click and Enter
        lay.addWidget(self.tree, 1)

        self.title = QLabel()
        self.title.setObjectName("title")
        self.title.setWordWrap(True)
        self.detail = QLabel()
        self.detail.setObjectName("hint")
        self.detail.setWordWrap(True)
        self.detail.setTextInteractionFlags(Qt.TextSelectableByMouse)
        lay.addWidget(self.title)
        lay.addWidget(self.detail)
        lay.addWidget(self._empty_state())

        row = QHBoxLayout()
        self.primary = QPushButton("Use part")          # secondary style: Slice is the one primary action
        self.primary.setToolTip("Use the selected part's settings")
        self.primary.clicked.connect(self.run_primary)
        self.delete_btn = QPushButton("Delete")
        self.delete_btn.setToolTip("Delete this saved part")
        self.delete_btn.clicked.connect(lambda: self.delete_current())
        self.load_btn = QPushButton("Load as part")
        self.load_btn.setToolTip("Load this specimen as a single part (padded outline, serpentine at the "
                                 "template's layup) and slice it with the usual Slice button")
        self.load_btn.clicked.connect(self.load_specimen_part)
        row.addWidget(self.primary, 1)
        row.addWidget(self.load_btn, 1)
        row.addWidget(self.delete_btn)
        lay.addLayout(row)
        self.save_btn = QPushButton("Save current as part…")
        self.save_btn.setToolTip("Keep the part settings in use (shape, size, pattern, layers...) in My parts. "
                                 "Machine and fibre / resin settings are not part of it.")
        self.save_btn.clicked.connect(self._save_current)
        lay.addWidget(self.save_btn)

        self.refresh()

    def _empty_state(self):
        """Shown while nothing is picked: the ways to start a part."""
        self.empty = QFrame()
        self.empty.setObjectName("card")
        col = QVBoxLayout(self.empty)
        col.setSpacing(6)
        head = QLabel("Start a part")
        head.setObjectName("title")
        text = QLabel("Pick from the list above: a sample part or one of yours loads into the settings; a "
                      "test specimen goes on the specimen bed (or loads as one part); a calibration coupon "
                      "writes its G-code. Or start from your own shape:")
        text.setObjectName("hint")
        text.setWordWrap(True)
        self.stl_btn = QPushButton("Open an STL file…")
        self.stl_btn.setToolTip("A model to slice: Shape becomes STL Import")
        self.stl_btn.clicked.connect(self.open_stl)
        self.plate_btn = QPushButton("Set up a plate in Settings")
        self.plate_btn.setToolTip("Go to Settings and set the plate's shape and size")
        self.plate_btn.clicked.connect(self.show_settings)
        col.addWidget(head)
        col.addWidget(text)
        col.addWidget(self.stl_btn)
        col.addWidget(self.plate_btn)
        return self.empty

    def showing_empty_state(self) -> bool:
        return self.empty.isVisibleTo(self)

    # --- list -----------------------------------------------------------------
    def refresh(self, select: str | None = None):
        """Read the library again (after saving a part or a template)."""
        try:
            self._items = catalogue(self._troot, self._proot)
        except ValueError as exc:                         # a broken template file
            self._items = []
            QMessageBox.warning(self, "Library", str(exc))
        self._fill(select=select)

    def _fill(self, *_, select: str | None = None):
        keep = select or (self.current().id if self.current() else None)
        text = self.search.text().strip()
        self.tree.blockSignals(True)
        self.tree.clear()
        chosen = None
        for kind, label in CATEGORIES.items():
            items = [i for i in self._items if i.kind == kind and (not text or i.matches(text))]
            if text and not items:
                continue
            head = QTreeWidgetItem([f"{label}  ({len(items)})"])
            head.setFlags(Qt.ItemIsEnabled)
            self.tree.addTopLevelItem(head)
            for it in items:
                node = QTreeWidgetItem([it.title])
                node.setData(0, _ROLE, it)
                node.setToolTip(0, it.detail)
                head.addChild(node)
                if it.id == keep:
                    chosen = node
            if kind == "mine" and not items:
                hint = QTreeWidgetItem([_EMPTY_MINE])
                hint.setFlags(Qt.ItemIsEnabled)
                hint.setForeground(0, theme_color("text_muted"))
                head.addChild(hint)
            head.setExpanded(bool(text) or kind in ("specimen", "sample", "mine"))
        if not self.tree.topLevelItemCount():
            none = QTreeWidgetItem([f"Nothing matches “{text}”."])
            none.setFlags(Qt.ItemIsEnabled)
            self.tree.addTopLevelItem(none)
        self.tree.blockSignals(False)
        if chosen is not None:
            self.tree.setCurrentItem(chosen)
        self._show(self.tree.currentItem())

    def current(self) -> LibraryItem | None:
        node = self.tree.currentItem() if hasattr(self, "tree") else None
        return node.data(0, _ROLE) if node is not None else None

    def select(self, item_id: str) -> bool:
        """Make `item_id` the current item (clearing the search if needed)."""
        if not any(i.id == item_id for i in self._items):
            return False
        if self.search.text():
            self.search.clear()
        self._fill(select=item_id)
        return self.current() is not None and self.current().id == item_id

    def _show(self, node, *_):
        it = node.data(0, _ROLE) if node is not None else None
        nothing = it is None
        self.empty.setVisible(nothing)
        for w in (self.title, self.detail, self.primary):
            w.setVisible(not nothing)
        self.delete_btn.setVisible(not nothing and it.kind == "mine")
        self.load_btn.setVisible(not nothing and it.kind == "specimen")
        if nothing:
            self.primary.setText("Use part")
            return
        self.title.setText(it.title)
        text = f"{it.category}. {it.detail}"
        if it.kind == "specimen":
            try:
                text += "\n\n" + specimen_part_note(it.id, self._current(), self._troot)
            except (KeyError, ValueError) as exc:
                text += f"\n\nCannot load as a part: {exc}"
        self.detail.setText(text)
        self.primary.setText(_ACTIONS[it.kind])
        self.primary.setToolTip(_TIPS[it.kind])

    # --- actions --------------------------------------------------------------
    def load_specimen_part(self):
        """The selected specimen as one part in the settings (Slice it as usual)."""
        it = self.current()
        if it is None or it.kind != "specimen":
            return
        try:
            params = specimen_part(it.id, self._current(), root=self._troot)
        except (KeyError, ValueError) as exc:
            QMessageBox.critical(self, "Specimen not loaded", str(exc))
            return
        self.load_part.emit(params)

    def run_primary(self):
        it = self.current()
        if it is None:
            return
        if it.kind == "specimen":
            self.add_specimen.emit(it.id)
        elif it.kind == "calibration":
            self.write_coupon.emit(it.id)
        elif it.kind == "kit":
            self.write_kit.emit(it.id)
        else:
            self.load_part.emit(dict(it.params))

    def save_current_as(self, name: str):
        """Save the settings in use as part `name`; returns its path."""
        path = save_part(name, self._current(), self._proot)
        self.refresh(select=f"mine:{path.stem}")
        self.parts_changed.emit()
        return path

    def _save_current(self):
        name, ok = QInputDialog.getText(self, "Save current as part", "Name of the part:")
        if not ok or not name.strip():
            return
        try:
            self.save_current_as(name.strip())
        except (OSError, ValueError) as exc:
            QMessageBox.critical(self, "Part not saved", str(exc))

    def delete_current(self, confirm: bool = True):
        """Delete the selected part of mine (also gone from the Part presets)."""
        it = self.current()
        if it is None or it.kind != "mine":
            return
        if confirm and QMessageBox.question(self, "Delete part",
                                            f"Delete the saved part “{it.title}”?") != QMessageBox.Yes:
            return
        delete_part(it)
        self.refresh()
        self.parts_changed.emit()


__all__ = ["LibraryPanel"]
