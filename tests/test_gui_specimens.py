"""The Specimens section of Test prints (remake plan task 4.1): it opens on
a job that fits, says once (at Per level) when too many are asked for, with
the fix, draws the slots that fit, and draws the bed in the app's colours."""
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6 import QtWidgets  # noqa: E402


@pytest.fixture(scope="module")
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


@pytest.fixture
def page(app, tmp_path):
    from cfrp_core import ProcessConfig
    from cfrp_core.specimens import SPECIMEN_MACHINE
    from gui.specimens_dialog import SpecimensPage
    return SpecimensPage(ProcessConfig, lambda: SPECIMEN_MACHINE, root=tmp_path)


def _red(page):
    return [w.text() for w in page.findChildren(QtWidgets.QLabel)
            if w.isVisibleTo(page) and w.property("tone") == "error" and w.text()]


def test_opens_on_a_job_that_fits(page):
    form = page.form
    assert form.template.currentData() == "D7264-FLEX-32" and form.thickness.value() == pytest.approx(1.6)
    assert form.error == "" and form.write_btn.isEnabled()
    assert page.preview.current_svg() and _red(page) == []
    assert "CFRP 180 x 180" in form.summary.toolTip()                 # which machine the bed is checked on


def test_too_many_is_said_once_at_per_level_with_the_fix(page):
    form = page.form
    form.count.setValue(40)
    assert _red(page) == [form.count_note.text()]                      # one message, at its cause
    assert "fit" in form.count_note.text() and not form.write_btn.isEnabled()
    assert form.fit_btn.isVisibleTo(page) and page.preview.current_svg()   # the slots that fit are drawn
    assert "of 42 fit" in page.preview.title.text()
    form.fit_btn.click()
    assert form.error == "" and form.write_btn.isEnabled() and not form.count_note.isVisibleTo(page)
    assert form.spares.value() == 2                                     # spares kept while there is room


def test_the_bed_is_drawn_in_the_apps_colours(page):
    from gui.design.runtime import css
    assert css("text") in page.preview.shown_svg()                      # dark theme: light lines
    assert 'stroke="#000"' in page.preview.current_svg()                # the written map stays black on white


# --- remake plan task 4.2 ------------------------------------------------------------------
def test_optional_vf_fields_are_empty_not_zero(page):
    form = page.form
    for spin in (form.tex, form.density):
        assert spin.value() == 0 and spin.text() == "Not set"             # no fake zero
    job = form.current_job()
    assert job.fibre_tex is None and job.fibre_density_g_cm3 is None
    form.tex.setValue(158)
    assert form.current_job().fibre_tex == 158 and "158" in form.tex.text()


def test_writing_lists_every_file_with_its_progress(page, tmp_path, monkeypatch):
    import time

    from PySide6.QtWidgets import QFileDialog, QMessageBox
    form = page.form
    form.count.setValue(1)
    form.spares.setValue(0)                                             # one specimen per level: 2 quick files
    monkeypatch.setattr(QFileDialog, "getExistingDirectory", lambda *a, **k: str(tmp_path / "out"))
    told = []
    monkeypatch.setattr(QMessageBox, "information", lambda *a, **k: told.append(a))
    form._write()
    assert form.progress_list.isVisibleTo(page) and form.progress_list.count() == 2
    end = time.monotonic() + 120
    while form._worker is not None and time.monotonic() < end:
        QtWidgets.QApplication.processEvents()
        time.sleep(0.01)
    rows = [form.progress_list.item(i).text() for i in range(form.progress_list.count())]
    assert len(rows) == 2 and all("written" in r for r in rows), rows
    assert rows[0].startswith("L") and rows[1].startswith("H")
    assert form.busy.maximum() == 2 and form.busy.value() == 2 and told
    assert form.progress_list.isVisibleTo(page)                         # the list stays until the next edit
    form.count.setValue(2)
    assert not form.progress_list.isVisibleTo(page)
