"""Test specimens in the app (cfrp_core.specimens; docs/PLAN_SPECIMEN_LIBRARY.md).

    SpecimenForm     the job: specimen, thickness, fibre levels, count,
                     spacing, pad, yarn; Write files (sliced in the
                     background) and Save as template
    SpecimensPage    the Test Specimens tab: the form beside a live bed map
                     (drawn from the layout, no slicing) of every file
    SpecimensDialog  the form in a dialog (Tools > Test Specimens)
"""
from __future__ import annotations

import datetime as dt
from pathlib import Path

from PySide6.QtCore import QByteArray, Qt, QThread, Signal
from PySide6.QtSvgWidgets import QSvgWidget
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QDialog,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from cfrp_core.legacy import parse_layup
from cfrp_core.specimens import (
    MAP_GUIDE,
    MAP_LINE,
    DoesNotFit,
    LevelSpec,
    SpecimenJob,
    file_levels,
    fitting_job,
    list_templates,
    make_specimen_job,
    plan_specimen,
    preview_job,
    rows_to_csv,
    save_template,
    serpentine_pad,
)

from .design.runtime import css, set_tone
from .design.runtime import manager as theme_manager

# A new form opens on a job that fits the 180 x 180 printer (remake plan task 4.1).
DEFAULT_TEMPLATE = "D7264-FLEX-32"
NOT_SET = "Not set"           # an optional number left out (shown at the spin box's minimum)


def _spin(lo, hi, value, step, decimals=2, suffix=" mm"):
    s = QDoubleSpinBox()
    s.setRange(lo, hi)
    s.setDecimals(decimals)
    s.setSingleStep(step)
    s.setValue(value)
    s.setSuffix(suffix)
    return s


def write_files(files, folder) -> list[Path]:
    """Every file of every SpecimenFile into `folder`; returns the paths."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    written = []
    for f in files:
        parts = {".gcode": f.result.gcode, "_specimens.csv": rows_to_csv(f.rows), "_report.txt": f.report}
        if f.svg:
            parts["_bedmap.svg"] = f.svg
        for suffix, text in parts.items():
            path = folder / f"{f.stem}{suffix}"
            path.write_text(text, encoding="utf-8")
            written.append(path)
    return written


class _SliceJob(QThread):
    """make_specimen_job off the UI thread."""
    done = Signal(object)          # list[SpecimenFile]
    failed = Signal(str)
    step = Signal(int, int, str, object)   # index, total, level codes, SpecimenFile or None (started)

    def __init__(self, job, base, machine, root):
        super().__init__()
        self._args = (job, base, machine, root)

    def run(self):
        try:
            self.done.emit(make_specimen_job(*self._args, progress=self.step.emit))
        except Exception as exc:                       # shown to the user, never lost
            self.failed.emit(str(exc))


class SpecimenForm(QWidget):
    """`base()` -> ProcessConfig of the current material / speed / G-code
    settings; `machine()` -> MachineProfile. `changed` fires on every edit;
    `written(files, folder)` after Write files. `root`: user template folder
    (tests)."""

    changed = Signal()
    written = Signal(object, str)

    def __init__(self, base, machine, job: SpecimenJob | None = None, root=None, parent=None):
        super().__init__(parent)
        self._base, self._machine, self._root = base, machine, root
        self.files, self.job, self._worker = [], None, None
        self.pages, self.error = [], ""          # preview_job of the current job, or why it cannot print
        self.asked = 0                           # specimens asked for per file (pages may hold fewer: those that fit)
        self._fit: SpecimenJob | None = None     # the job cut down to what fits, while it does not
        lay = QVBoxLayout(self)
        form = QFormLayout()
        self._form = form
        form.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
        form.setRowWrapPolicy(QFormLayout.DontWrapRows)
        lay.addLayout(form)

        self.template = QComboBox()
        self.template.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.template.setMinimumContentsLength(18)
        self.template.setToolTip("The standard and specimen. Your own templates (Save as template) follow the "
                                 "bundled ones.")
        form.addRow("Specimen", self.template)
        self.about = QLabel()
        self.about.setObjectName("hint")
        self.about.setWordWrap(True)
        self.about.setTextInteractionFlags(Qt.TextSelectableByMouse)
        form.addRow("", self.about)
        self.project = QLineEdit("ML01")
        self.project.setToolTip("Project code at the front of every ID and file name (letters and digits).")
        form.addRow("Project", self.project)
        self.thickness = _spin(0.1, 50, 1.6, 0.1)
        self.thickness.setToolTip("Nominal thickness t; the template's size rules and the layer count use it.")
        form.addRow("Thickness", self.thickness)
        self.layer_h = _spin(0.05, 2, 0.32, 0.01)
        self.layer_h.setToolTip("Fibre layer height; the thickness divided by it gives the layer count.")
        form.addRow("Layer height", self.layer_h)

        self.levels = QTableWidget(0, 3)
        self.levels.setAccessibleName("Fibre levels")
        self.levels.setTabKeyNavigation(False)           # Tab leaves; the arrow keys move between cells
        self.levels.setHorizontalHeaderLabels(["Level", "Track gap (mm)", "Layup (blank = template's)"])
        self.levels.horizontalHeader().setStretchLastSection(True)
        self.levels.verticalHeader().setVisible(False)
        self.levels.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.levels.setFixedHeight(120)              # a header and four levels; more scroll
        self.levels.setToolTip("One row per fibre level: a capital letter, its track gap, and optionally a "
                               "layup such as 0, 90, 0.")
        lv_box = QWidget()
        lv_lay = QVBoxLayout(lv_box)
        lv_lay.setContentsMargins(0, 0, 0, 0)
        lv_lay.addWidget(self.levels)
        btns = QHBoxLayout()
        add, rem = QPushButton("Add level"), QPushButton("Remove level")
        add.setToolTip("Add a fibre level: another layup or fibre amount for the same specimen")
        rem.setToolTip("Remove the selected fibre level")
        add.clicked.connect(self._add_next_level)
        rem.clicked.connect(self._remove_level)
        btns.addWidget(add)
        btns.addWidget(rem)
        btns.addStretch(1)
        lv_lay.addLayout(btns)
        form.addRow("Fibre levels", lv_box)

        self.count = QSpinBox()
        self.count.setRange(1, 200)
        self.count.setValue(12)
        self.count.setToolTip("Specimens per level. 1 with no spares = a single specimen per file.")
        form.addRow("Per level", self.count)
        # Simple: the specimen, its thickness, the levels and how many; the rest folds away (UX audit 2.4).
        self.more_btn = QToolButton()
        self.more_btn.setObjectName("sectionHeader")
        self.more_btn.setText("More options")
        self.more_btn.setCheckable(True)
        self.more_btn.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        self.more_btn.setArrowType(Qt.RightArrow)
        self.more_btn.setToolTip("Project code, layer height, spares, spacing, bed margin, mixed beds, "
                                 "outline pad and the yarn for the fibre volume")
        self.more_btn.toggled.connect(self.set_more_options)
        # Too many for the bed: said here, at the cause, with the fix (one click).
        self.count_note = QLabel()
        self.count_note.setWordWrap(True)
        set_tone(self.count_note, "error")
        self.fit_btn = QPushButton("Use what fits")      # the number is filled in when it applies
        self.fit_btn.setToolTip("Ask for as many as fit the bed (spares kept while there is room)")
        self.fit_btn.clicked.connect(self.use_what_fits)
        self._fit_box = QWidget()
        fit_lay = QVBoxLayout(self._fit_box)
        fit_lay.setContentsMargins(0, 0, 0, 0)
        fit_lay.addWidget(self.count_note)
        fit_lay.addWidget(self.fit_btn, 0, Qt.AlignLeft)
        form.addRow("", self._fit_box)
        form.setRowVisible(self._fit_box, False)
        self.spares = QSpinBox()
        self.spares.setRange(0, 50)
        self.spares.setValue(2)
        self.spares.setToolTip("Extra specimens per level, printed in case one fails.")
        form.addRow("Spares per level", self.spares)
        self.gap = _spin(1, 50, 5, 0.5)
        self.gap.setToolTip("Clear space between neighbouring slots on the bed.")
        form.addRow("Space between", self.gap)
        self.margin = _spin(0, 50, 10, 1)
        self.margin.setToolTip("Clear space kept along the edges of the bed.")
        form.addRow("Bed margin", self.margin)
        self.mix = QCheckBox("All levels on one bed")
        self.mix.setToolTip("All fibre levels in one stroke on one bed (they must share a layup). "
                            "Off: one file per level.")
        form.addRow("", self.mix)
        self.randomise = QCheckBox("Shuffle levels")
        self.randomise.setToolTip("On a mixed bed, place the levels in random slots (by the seed) so bed "
                                  "position does not follow the level.")
        self.randomise.setChecked(True)
        form.addRow("", self.randomise)
        self.seed = QSpinBox()
        self.seed.setRange(0, 999999)
        self.seed.setToolTip("Same seed, same bed: it is written in the report.")
        form.addRow("Seed", self.seed)
        # the seed only means something while the levels are shuffled (controls audit C6)
        self.randomise.toggled.connect(lambda _on: self.set_more_options(self.more_btn.isChecked()))
        self.pad = QComboBox()
        self.pad.addItem("Nominal (on the outline)", "nominal")
        self.pad.addItem("Fill (solid, part larger)", "fill")
        self.pad.setToolTip("How far the outline is grown for the serpentine's U-turns.\n"
                            "Nominal: fibre on the outline to within half a gap; small specimens under-filled.\n"
                            "Fill: solid to the outline; the turns lie outside it, so the part comes out larger.\n"
                            "The report gives each specimen's coverage; measure the printed part either way.")
        form.addRow("Outline pad", self.pad)
        # Optional: both set gives the nominal Vf in the CSV; "Not set" leaves it blank (task 4.2: no fake zeros).
        self.tex = _spin(0, 100000, 0, 1, 1, " tex")
        self.tex.setSpecialValueText(NOT_SET)
        self.tex.setToolTip("Dry yarn linear density (g per km), for the nominal Vf. Optional.")
        form.addRow("Yarn", self.tex)
        self.density = _spin(0, 10, 0, 0.01, 2, " g/cm³")
        self.density.setSpecialValueText(NOT_SET)
        self.density.setToolTip("Fibre density, for the nominal Vf. Optional.")
        form.addRow("Fibre density", self.density)
        # the fold sits under Per level: Project and Layer height move down into it
        for w in (self.project, self.layer_h):
            taken = form.takeRow(w)
            form.insertRow(form.getWidgetPosition(self.spares)[0], taken.labelItem.widget(), w)
        self._more_rows = (self.project, self.layer_h, self.spares, self.gap, self.margin, self.mix,
                           self.randomise, self.seed, self.pad, self.tex, self.density)
        form.insertRow(form.getWidgetPosition(self.project)[0], self.more_btn)
        self.set_more_options(False)

        # The full plan: sizes, layers, pad, the template's warnings.
        self.plan_lbl = QLabel()
        self.plan_lbl.setWordWrap(True)
        self.plan_lbl.setTextInteractionFlags(Qt.TextSelectableByMouse)
        lay.addWidget(self.plan_lbl)
        lay.addStretch(1)
        # The footer: one line saying what will print (or why not), and the
        # actions. The Test Specimens tab pins it under the scrolling form.
        self.footer = QWidget()
        foot = QVBoxLayout(self.footer)
        foot.setContentsMargins(0, 6, 0, 0)
        # The template's warnings, at the button that prints them (not at the end of the form).
        self.warnings_lbl = QLabel()
        self.warnings_lbl.setWordWrap(True)
        self.warnings_lbl.setAccessibleName("Warnings")
        set_tone(self.warnings_lbl, "warn")
        self.warnings_lbl.setVisible(False)
        foot.addWidget(self.warnings_lbl)
        self.summary = QLabel()
        self.summary.setAccessibleName("Job summary")
        foot.addWidget(self.summary)
        self.busy = QProgressBar()
        self.busy.setRange(0, 0)
        self.busy.setVisible(False)
        self.busy.setAccessibleName("Slicing the specimens")
        self.busy.setFormat("%v of %m files")
        foot.addWidget(self.busy)
        # One row per file while Write files runs, kept until the next edit.
        self.progress_list = QListWidget()
        self.progress_list.setAccessibleName("Specimen files")
        self.progress_list.setAccessibleDescription("Each file of the last Write files: waiting, slicing or written")
        self.progress_list.setVisible(False)
        self.progress_list.setMaximumHeight(110)
        foot.addWidget(self.progress_list)
        row = QHBoxLayout()
        self.write_btn = QPushButton("Write files…")
        self.write_btn.setObjectName("primary")
        self.write_btn.setToolTip("Slice the job and write the G-code, CSV, bed map and report to a folder")
        self.write_btn.clicked.connect(self._write)
        self.template_btn = QPushButton("Save as template…")
        self.template_btn.setToolTip("Keep a copy of this specimen under your own id (e.g. with your layup)")
        self.template_btn.clicked.connect(self._save_template)
        row.addWidget(self.write_btn, 1)
        row.addWidget(self.template_btn)
        foot.addLayout(row)
        lay.addWidget(self.footer)

        self._refresh_templates()
        if job is not None:
            self.set_job(job)
        else:
            self._add_level("L", 1.2, "")
            self._add_level("H", 0.6, "")
            if DEFAULT_TEMPLATE in self._templates:       # 1.6 mm (the spin box's start) fits the bed
                self.template.setCurrentIndex(list(self._templates).index(DEFAULT_TEMPLATE))
        self.template.currentIndexChanged.connect(self._update_plan)
        for w in (self.thickness, self.layer_h, self.count, self.spares, self.gap, self.margin, self.seed,
                  self.tex, self.density):
            w.valueChanged.connect(self._update_plan)
        self.project.textChanged.connect(self._update_plan)
        self.levels.itemChanged.connect(self._update_plan)
        for w in (self.mix, self.randomise):
            w.toggled.connect(self._update_plan)
        self.pad.currentIndexChanged.connect(self._update_plan)
        self._update_plan()

    # --- levels -----------------------------------------------------------------------
    def _add_level(self, code, gap, layup):
        r = self.levels.rowCount()
        self.levels.blockSignals(True)
        self.levels.insertRow(r)
        for c, text in enumerate((code, f"{gap:g}", layup)):
            self.levels.setItem(r, c, QTableWidgetItem(text))
        self.levels.blockSignals(False)

    def _add_next_level(self):
        used = {self.levels.item(r, 0).text().strip() for r in range(self.levels.rowCount()) if self.levels.item(r, 0)}
        code = next((c for c in "LHMNABCDEFGJKPQRSTUVWXYZ" if c not in used), "")
        self._add_level(code, 1.2, "")
        self._update_plan()

    def _remove_level(self):
        rows = sorted({i.row() for i in self.levels.selectedIndexes()}, reverse=True) or [self.levels.rowCount() - 1]
        for r in rows:
            if r >= 0:
                self.levels.removeRow(r)
        self._update_plan()

    def _level_specs(self):
        out = []
        for r in range(self.levels.rowCount()):
            cell = [(self.levels.item(r, c).text().strip() if self.levels.item(r, c) else "") for c in range(3)]
            if not any(cell):
                continue
            try:
                gap = float(cell[1])
            except ValueError as exc:
                raise ValueError(f"Level {cell[0] or r + 1}: the track gap {cell[1]!r} is not a number.") from exc
            out.append(LevelSpec(code=cell[0], track_gap_mm=gap, layup=parse_layup(cell[2]) if cell[2] else None))
        if not out:
            raise ValueError("Add at least one fibre level (a letter and its track gap).")
        return tuple(out)

    # --- job ----------------------------------------------------------------------------
    def _refresh_templates(self, select=None):
        current = select or self.template.currentData()
        self._templates = list_templates(self._root)
        self.template.blockSignals(True)
        self.template.clear()
        for t in self._templates.values():
            self.template.addItem(f"{t.id}  ({t.standard}: {t.title})", t.id)
        if current in self._templates:
            self.template.setCurrentIndex(list(self._templates).index(current))
        self.template.blockSignals(False)

    def select_template(self, template_id: str) -> bool:
        """Choose a template (from the Library's Add to bed)."""
        if template_id not in self._templates:
            self._refresh_templates()
        if template_id not in self._templates:
            return False
        self.template.setCurrentIndex(list(self._templates).index(template_id))
        t = self._templates[template_id]
        if t.nominal_thickness_mm and t.nominal_thickness_mm != self.thickness.value():
            self.thickness.setValue(t.nominal_thickness_mm)
        self._update_plan()
        return True

    def current_job(self) -> SpecimenJob:
        return SpecimenJob(
            project=self.project.text().strip(), template_id=self.template.currentData(),
            thickness_mm=self.thickness.value(), layer_height_mm=self.layer_h.value(), levels=self._level_specs(),
            count_per_level=self.count.value(), spare_per_level=self.spares.value(),
            gap_between_mm=self.gap.value(), bed_margin_mm=self.margin.value(), randomise=self.randomise.isChecked(),
            seed=self.seed.value(), mix_levels=self.mix.isChecked(), date=dt.date.today(),
            fibre_tex=self.tex.value() or None, fibre_density_g_cm3=self.density.value() or None,
            pad=self.pad.currentData())

    def set_job(self, job: SpecimenJob):
        if job.template_id in self._templates:
            self.template.setCurrentIndex(list(self._templates).index(job.template_id))
        self.project.setText(job.project)
        self.thickness.setValue(job.thickness_mm)
        self.layer_h.setValue(job.layer_height_mm)
        self.levels.setRowCount(0)
        for lv in job.levels:
            self._add_level(lv.code, lv.track_gap_mm, ", ".join(f"{a:g}" for a in lv.layup) if lv.layup else "")
        self.count.setValue(job.count_per_level)
        self.spares.setValue(job.spare_per_level)
        self.gap.setValue(job.gap_between_mm)
        self.margin.setValue(job.bed_margin_mm)
        self.randomise.setChecked(job.randomise)
        self.seed.setValue(job.seed)
        self.mix.setChecked(job.mix_levels)
        self.pad.setCurrentIndex(max(0, self.pad.findData(job.pad)))
        self.tex.setValue(job.fibre_tex or 0.0)
        self.density.setValue(job.fibre_density_g_cm3 or 0.0)
        self._update_plan()

    def _update_plan(self, *_):
        """What the job will print, before any slicing: sizes, pad, layers,
        how many files, the template's warnings. A problem is said once, in
        red, with Write off: too many for the bed at Per level (with the fix,
        and the slots that fit drawn), anything else in the footer."""
        self.progress_list.setVisible(self._worker is not None)   # the last write's list goes on an edit
        t = self._templates.get(self.template.currentData())
        if t is None:
            return
        self.about.setText(f"{t.standard}; checked: {t.edition_checked}." + "".join(f"\n{n}" for n in t.notes))
        machine = self._machine()
        bed = f"{machine.name} ({machine.bed_x_mm:g} x {machine.bed_y_mm:g} mm bed)"
        self._fit = None
        self._form.setRowVisible(self._fit_box, False)
        try:
            job = self.current_job()
            r_min = self._base().min_radius_mm
            lines = []
            for lv in job.levels:
                p = plan_specimen(t, job, lv, r_min, machine)
                lines.append(f"{lv.code}: {p.x_mm:g} x {p.y_mm:g} mm, {p.layers} layers, layup "
                             f"{'/'.join(f'{a:g}' for a in p.layup)}, pad "
                             f"{serpentine_pad(lv.track_gap_mm, r_min, job.pad):g} mm")
                lines += [f"  ! {w}" for w in p.warnings if f"  ! {w}" not in lines]   # each warning once
            n = job.count_per_level + job.spare_per_level
            one_bed = job.mix_levels and len(job.levels) > 1
            files = 1 if one_bed else len(job.levels)
            per_file = n * len(job.levels) if one_bed else n
            self.asked = per_file
            lines.append(f"{files} file(s), {per_file} specimen(s) each, on {bed} (Machine settings).")
            set_tone(self.plan_lbl, None)
            self.plan_lbl.setText("\n".join(line for line in lines if not line.startswith("  !")))   # warnings: at Write
            try:
                self.pages = preview_job(job, self._base(), machine, self._root)   # the bed must lay out too
            except DoesNotFit as exc:
                self._too_many(job, exc, machine)
                return
            warns = [line[4:] for line in lines if line.startswith("  !")]
            self._show_warnings(warns)
            n_warn = f"{len(warns)} warning{'' if len(warns) == 1 else 's'}"
            self._set_summary(f"{files} file(s) x {per_file} specimen(s): ready"
                              + (f"; {n_warn} (above)" if warns else "") + f" · {bed}", ok=True)
            self.write_btn.setEnabled(self._worker is None)
        except ValueError as exc:
            self.pages, self.error = [], str(exc).split("\n")[0]
            self.plan_lbl.setText("")
            self._show_warnings([])
            self._set_summary("Cannot print this: " + self.error, ok=False)
            self.write_btn.setEnabled(False)
        else:
            self.error = ""
        self.changed.emit()

    def set_more_options(self, on: bool) -> None:
        """Show the options past the simple four (the seed only while levels are shuffled)."""
        if self.more_btn.isChecked() != on:
            self.more_btn.setChecked(on)                  # comes back here through toggled
            return
        self.more_btn.setArrowType(Qt.DownArrow if on else Qt.RightArrow)
        for w in self._more_rows:
            self._form.setRowVisible(w, on and (w is not self.seed or self.randomise.isChecked()))

    def warnings_text(self) -> str:
        """The warnings shown above Write files ("" when none)."""
        return "" if self.warnings_lbl.isHidden() else self.warnings_lbl.text()

    def _show_warnings(self, warns) -> None:
        self.warnings_lbl.setText("\n".join(f"• {w}" for w in warns))
        self.warnings_lbl.setVisible(bool(warns))

    def _too_many(self, job, exc: DoesNotFit, machine):
        """Say it at Per level, with the largest job that fits as the fix,
        and lay out what fits so the bed shows it."""
        self.error = str(exc).split("\n")[0]
        self.write_btn.setEnabled(False)
        try:
            self._fit = fitting_job(job, self._base(), machine, self._root)
        except ValueError:
            self._fit = None
        self.pages = preview_job(self._fit, self._base(), machine, self._root) if self._fit else []
        said = f"Too many for the bed: {exc.fits} fit ({exc.cols} across x {exc.rows} down), {exc.count} asked for."
        if self._fit is not None:
            f = self._fit
            spares = f" with {f.spare_per_level} spare(s)" if f.spare_per_level else ""
            said += f" Use {f.count_per_level} per level{spares}, or a smaller Space between or Bed margin."
            self.fit_btn.setText(f"Use {f.count_per_level} per level")
        else:
            said += " Not even one fits: choose a smaller specimen, a thinner part or a larger bed."
        self.count_note.setText(said)
        self.fit_btn.setVisible(self._fit is not None)
        self._form.setRowVisible(self._fit_box, True)
        self._set_summary("Too many for the bed: see Per level.", ok=True)
        self.changed.emit()

    def use_what_fits(self):
        """The fix offered at Per level: as many as fit."""
        if self._fit is not None:
            self.count.setValue(self._fit.count_per_level)
            self.spares.setValue(self._fit.spare_per_level)

    def _set_summary(self, text: str, ok: bool):
        """One line in the footer (the whole text as its tooltip); red when
        the job cannot print."""
        set_tone(self.summary, None if ok else "error")
        width = max(self.footer.width() - 8, 280)
        self.summary.setText(self.summary.fontMetrics().elidedText(text, Qt.ElideRight, width))
        self.summary.setToolTip(text)

    # --- actions ------------------------------------------------------------------------
    def write_to(self, folder, job: SpecimenJob | None = None) -> list[Path]:
        """Slice the job (here, blocking) and write every file to `folder`."""
        job = job or self.current_job()
        files = make_specimen_job(job, self._base(), self._machine(), self._root)
        written = write_files(files, folder)
        self.files, self.job = files, job
        return written

    def _write(self):
        try:
            job = self.current_job()
        except ValueError as exc:
            QMessageBox.critical(self, "Specimens", str(exc))
            return
        folder = QFileDialog.getExistingDirectory(self, "Folder for the specimen files")
        if not folder:
            return
        self._worker = _SliceJob(job, self._base(), self._machine(), self._root)
        self._worker.step.connect(self._on_step)
        self._worker.done.connect(lambda files: self._written(job, files, folder))
        self._worker.failed.connect(self._failed)
        self.write_btn.setEnabled(False)
        codes = file_levels(job)
        self.progress_list.clear()
        self.progress_list.addItems([f"{c}: waiting" for c in codes])
        self.progress_list.setVisible(True)
        self.busy.setRange(0, len(codes))
        self.busy.setValue(0)
        self.busy.setVisible(True)
        self._worker.start()

    def _set_row(self, index, state):
        """Row `index` of the file list reads "<levels>: <state>"."""
        item = self.progress_list.item(index)
        if item is not None:
            item.setText(f"{item.text().split(':')[0]}: {state}")

    def _on_step(self, index, total, codes, file):
        """A file started (file None) or was sliced."""
        if file is None:
            self._set_row(index, "slicing…")
        else:
            self._set_row(index, f"sliced, {file.stem}")
            self.busy.setValue(index + 1)

    def _finish_worker(self):
        self.busy.setVisible(False)
        if self._worker is not None:
            self._worker.wait()
        self._worker = None
        self._update_plan()
        self.progress_list.setVisible(True)        # the outcome stays until the next edit

    def _failed(self, msg):
        self._finish_worker()
        for i in range(self.progress_list.count()):        # nothing is written when one file fails
            failed = self.progress_list.item(i).text().endswith("slicing…")
            self._set_row(i, "failed" if failed else "not written")
        QMessageBox.critical(self, "Specimens failed", msg)

    def _written(self, job, files, folder):
        self._finish_worker()
        try:
            written = write_files(files, folder)
        except OSError as exc:
            for i in range(self.progress_list.count()):
                self._set_row(i, "not written")
            QMessageBox.critical(self, "Files not written", str(exc))
            return
        for i, f in enumerate(files):
            self._set_row(i, f"written, {f.stem}")
        self.files, self.job = files, job
        yarn = sum(r["yarn_m"] for f in files for r in f.rows)
        bad = sum(r["gauge_violations"] for f in files for r in f.rows)
        QMessageBox.information(
            self, "Specimen files written",
            f"Wrote to {folder}:\n  " + "\n  ".join(p.name for p in written)
            + f"\n\n{sum(len(f.rows) for f in files)} specimens, {yarn:.1f} m of yarn in them, "
              f"{bad} tight turn(s) in a gauge zone. Print the bed map at 100 % to label the parts.")
        self.written.emit(files, folder)

    def _save_template(self):
        t = self._templates.get(self.template.currentData())
        if t is None:
            return
        new_id, ok = QInputDialog.getText(self, "Save as template", "New template id (letters, digits, dashes):",
                                          text=f"LAB-{t.id}")
        if not ok or not new_id.strip():
            return
        title, ok = QInputDialog.getText(self, "Save as template", "Title:", text=t.title)
        if not ok:
            return
        try:
            path, mine = self.save_as_template(new_id.strip(), title.strip() or t.title)
        except Exception as exc:
            QMessageBox.critical(self, "Template not saved", str(exc))
            return
        QMessageBox.information(self, "Template saved", f"Saved {mine.id} to {path}.")

    def save_as_template(self, new_id: str, title: str):
        """The chosen template under a new id and title, with the first
        level's layup (if typed) as its default; listed and selected."""
        t = self._templates[self.template.currentData()]
        levels = self._level_specs()
        layup = levels[0].layup if levels and levels[0].layup else t.default_layup
        mine = t.model_validate({**t.model_dump(), "id": new_id, "title": title, "default_layup": layup,
                                 "edition_checked": f"{t.edition_checked}; copied as a lab template"})
        path = save_template(mine, self._root)
        self._refresh_templates(select=mine.id)
        self._update_plan()
        return path, mine


class BedPreview(QWidget):
    """The bed map of each file a job will write, drawn from the layout
    (no slicing): a file chooser when there are several, the map kept at
    the bed's proportions, or why the job cannot be laid out."""

    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        head = QHBoxLayout()
        self.title = QLabel("Bed preview")
        self.title.setObjectName("title")
        self.files = QComboBox()
        self.files.setAccessibleName("File to preview")
        self.files.setToolTip("Which written file the preview shows")
        self.files.setVisible(False)                  # shown once there is more than one file (C6)
        self.files.currentIndexChanged.connect(self._show)
        head.addWidget(self.title, 1)
        head.addWidget(self.files)
        lay.addLayout(head)
        self.svg = QSvgWidget()
        self.svg.setMinimumSize(320, 320)
        self.svg.renderer().setAspectRatioMode(Qt.KeepAspectRatio)
        lay.addWidget(self.svg, 1)
        self.note = QLabel()
        self.note.setObjectName("hint")
        self.note.setWordWrap(True)
        lay.addWidget(self.note)
        self._pages: list[tuple[str, str, int]] = []
        self._asked = 0
        theme_manager().changed.connect(self._on_theme)
        self._on_theme()

    def _on_theme(self, *_):
        # In the app the bed is drawn in the theme's colours; the written map stays black on white.
        self.svg.setStyleSheet(f"background: {css('viewer_bg')}; border-radius: 4px;")
        self._show()

    def show_pages(self, pages, asked: int = 0):
        """`asked`: specimens asked for per file, when the pages hold only those that fit."""
        self._pages = list(pages)
        self._asked = asked
        self.files.blockSignals(True)
        self.files.clear()
        for name, _svg, n in self._pages:
            self.files.addItem(f"{name.split('_')[3]}  ({n})", name)
        self.files.blockSignals(False)
        self.files.setVisible(len(self._pages) > 1)
        self._show()

    def show_error(self, message: str):
        self._pages = []
        self.files.blockSignals(True)
        self.files.clear()
        self.files.blockSignals(False)
        self.files.setVisible(False)
        self.svg.load(QByteArray())
        self.title.setText("Bed preview")
        set_tone(self.note, None)                     # the form says what is wrong, once
        self.note.setText(message)

    def _show(self, *_):
        if not self._pages:
            return
        name, _svg, n = self._pages[max(self.files.currentIndex(), 0)]
        self.svg.load(QByteArray(self.shown_svg().encode("utf-8")))
        self.svg.renderer().setAspectRatioMode(Qt.KeepAspectRatio)      # load() resets it
        short = self._asked and n < self._asked
        self.title.setText(f"Bed preview: {n} of {self._asked} fit" if short else f"Bed preview: {n} specimen(s)")
        set_tone(self.note, None)
        self.note.setText(f"{name}\nSolid = specimen, dashed = slot with fibre pad; the front of the bed is at "
                          "the bottom. Write files slices the bed and saves this map with it."
                          + ("\nOnly the specimens that fit are drawn." if short else ""))

    def current_svg(self) -> str:
        """The bed map as written (black on white, for printing at 100 %)."""
        return self._pages[max(self.files.currentIndex(), 0)][1] if self._pages else ""

    def shown_svg(self) -> str:
        """The bed map as drawn in the app: the theme's text colours."""
        svg = self.current_svg()
        return (svg.replace(f'stroke="{MAP_LINE}"', f'stroke="{css("text")}"')
                .replace(f'stroke="{MAP_GUIDE}"', f'stroke="{css("text_muted")}"')
                .replace("<text ", f'<text fill="{css("text")}" '))


class SpecimensPage(QWidget):
    """The Test Specimens tab: the form, and the bed it will print, updated
    as you type. `show_result(result)` after writing (to see the first bed
    in the 3D viewer)."""

    show_result = Signal(object)

    def __init__(self, base, machine, root=None, parent=None):
        super().__init__(parent)
        self._base, self._machine, self._root = base, machine, root
        split = QSplitter(Qt.Horizontal)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setAccessibleName("Specimen settings")
        scroll.setAccessibleDescription("The test, its size, the fibre levels and how many of each")
        self.form = SpecimenForm(base, machine, root=root)
        scroll.setWidget(self.form)
        scroll.setMinimumWidth(440)
        self.preview = BedPreview()
        left = QWidget()
        left_lay = QVBoxLayout(left)
        left_lay.setContentsMargins(0, 0, 6, 6)
        left_lay.addWidget(scroll, 1)
        self.form.layout().removeWidget(self.form.footer)      # always in view, under the form
        left_lay.addWidget(self.form.footer)
        split.addWidget(left)
        split.addWidget(self.preview)
        split.setStretchFactor(1, 1)
        split.setSizes([480, 800])
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(split)
        self.form.changed.connect(self.refresh_preview)
        self.form.written.connect(lambda files, _folder: self.show_result.emit(files[0].result) if files else None)
        self.refresh_preview()

    def refresh_preview(self):
        """The form's latest layout (it lays the bed out on every change):
        when too many are asked for, the ones that fit."""
        if self.form.pages:
            self.preview.show_pages(self.form.pages, asked=self.form.asked)
        else:
            self.preview.show_error("Nothing to draw yet: the form says what is missing.")


class SpecimensDialog(QDialog):
    """The form in a dialog; closes after Write files. Attributes and
    methods of the form are reachable on the dialog."""

    def __init__(self, base, machine, job: SpecimenJob | None = None, root=None, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Test Specimens")
        self.form = SpecimenForm(base, machine, job=job, root=root)
        lay = QVBoxLayout(self)
        lay.addWidget(self.form)
        close = QPushButton("Close")
        close.setToolTip("Close without writing files")
        close.clicked.connect(self.reject)
        lay.addWidget(close, 0, Qt.AlignRight)
        self.form.written.connect(lambda *_: self.accept())

    def __getattr__(self, name):
        form = self.__dict__.get("form") if "form" in self.__dict__ else None
        if form is None:
            raise AttributeError(name)
        return getattr(form, name)


__all__ = ["BedPreview", "SpecimenForm", "SpecimensDialog", "SpecimensPage", "write_files"]
