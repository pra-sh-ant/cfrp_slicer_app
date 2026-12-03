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
