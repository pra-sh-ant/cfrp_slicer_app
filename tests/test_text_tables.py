"""Hold Points, PA Table and hole lists as tables (remake plan task 2.6):
stored text round-trips unchanged; edited rows mean what the slicer reads."""
import pytest

from cfrp_app import text_tables as tt

# Every stored form found in tests, presets and the help (and the parsers' own examples).
STORED = {
    "hold_points": ["", "40: 20 s; 80: 30s, cut; 120: cut", "0.2: 5 s; 0.6: 2 s, cut", "12: 30 s, cut",
                    "50: 5 s", "7.3: 3 s", "40: 20; 80: 30 s, cut"],
    "pa_table": ["", "5:1.0, 10:3", "5:2.0, 10:3.0", "5:1.0, 10:4.0", "5:1; 10:3"],
    "bolt_holes": ["", "1, 3", "1", "1;3"],
    "drill_holes": ["", "2", "2, 4"],
}
CASES = [(k, t) for k, texts in STORED.items() for t in texts]


@pytest.mark.parametrize(("key", "text"), CASES)
def test_stored_text_comes_back_unchanged(key, text):
    assert tt.text(key, tt.rows(key, text), text) == text


@pytest.mark.parametrize(("key", "text"), CASES)
def test_written_text_reads_as_the_same_rows(key, text):
    rows = tt.rows(key, text)
    assert tt.rows(key, tt.text(key, rows)) == rows


def test_written_forms():
    assert tt.text("hold_points", [(40.0, 20.0, False), (80.0, 30.0, True), (120.0, 0.0, True)]) == \
        "40: 20 s; 80: 30 s, cut; 120: cut"
    assert tt.text("pa_table", [(5.0, 1.0), (10.0, 3.0)]) == "5:1, 10:3"
    assert tt.text("bolt_holes", [(1,), (3,)]) == "1, 3"
    assert tt.text("drill_holes", []) == ""


def test_an_edited_row_rewrites_the_text():
    old = "40: 20; 80: 30 s, cut"
    rows = tt.rows("hold_points", old)
    rows[0] = (45.0, 20.0, False)
    assert tt.text("hold_points", rows, old) == "45: 20 s; 80: 30 s, cut"


@pytest.mark.parametrize(("key", "rows", "words"), [
    ("hold_points", [(40.0, 0.0, False)], "give a hold time"),
    ("hold_points", [(10.0, 5.0, False), (-1.0, 5.0, False)], "Row 2"),
    ("pa_table", [(-5.0, 1.0)], "speed must be 0 or more"),
    ("bolt_holes", [(0,)], "start at 1"),
])
def test_rows_the_slicer_would_refuse_are_refused(key, rows, words):
    with pytest.raises(ValueError, match=words):
        tt.text(key, rows)


def test_new_rows_are_accepted():
    for key in tt.TABLES:
        rows = []
        for _ in range(3):
            rows.append(tt.TABLES[key].new_row(rows))
        tt.check(key, rows)
        assert tt.rows(key, tt.text(key, rows)) == rows
