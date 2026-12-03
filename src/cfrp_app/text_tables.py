"""Settings typed as a list, edited as a table (remake plan task 2.6): Hold
Points, PA Table, Bolt Holes and Drill After Curing. No Qt.

The settings are stored as they always were, as text ('40: 20 s; 80: cut',
'5:1.0, 10:3.0', '1, 3'). `rows` reads the text with the core's parser;
`text` writes rows back. Text whose rows are not changed comes back exactly
as it was (`text(key, rows, original)`); changed rows are written in the
form the placeholder shows, which the core reads to the same values.
"""
from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass

from pydantic import ValidationError

from cfrp_core.config import HoldPoint
from cfrp_core.legacy import parse_hold_points, parse_hole_list, parse_pa_table


@dataclass(frozen=True)
class Column:
    name: str
    kind: str                      # "float", "int" or "bool"
    unit: str = ""
    lo: float = 0.0
    hi: float = 100000.0
    decimals: int = 2
    tip: str = ""


@dataclass(frozen=True)
class Table:
    key: str
    columns: tuple[Column, ...]
    parse: Callable[[str], list[tuple]]
    entry: Callable[[tuple], str]
    sep: str
    check: Callable[[tuple], None]
    new_row: Callable[[list[tuple]], tuple]
    empty: str                     # what an empty table means


def _num(x: float) -> str:
    return f"{x:g}"


# --- Hold Points: (height mm, hold s, cut) --------------------------------------------
def _holds(text: str) -> list[tuple]:
    return [(float(h["at_mm"]), float(h.get("seconds", 0.0)), bool(h.get("cut", False)))
            for h in parse_hold_points(text)]


def _hold_entry(r: tuple) -> str:
    words = ([f"{_num(r[1])} s"] if r[1] > 0 else []) + (["cut"] if r[2] else [])
    return f"{_num(r[0])}: " + ", ".join(words)


def _hold_check(r: tuple) -> None:
    try:
        HoldPoint(at_mm=r[0], seconds=r[1], cut=r[2])
    except ValidationError as exc:                       # the slicer's words, without pydantic's frame
        raise ValueError(exc.errors()[0]["msg"].removeprefix("Value error, ")) from None


def _hold_new(rows: list[tuple]) -> tuple:
    return (max((r[0] for r in rows), default=0.0) + 10.0, 20.0, False)


# --- PA Table: (speed mm/s, advance mm) ------------------------------------------------
def _pa(text: str) -> list[tuple]:
    return [(float(v), float(a)) for v, a in parse_pa_table(text)]


def _pa_check(r: tuple) -> None:
    for x, what in ((r[0], "speed"), (r[1], "advance")):
        if not (math.isfinite(x) and x >= 0):
            raise ValueError(f"PA Table: the {what} must be 0 or more (got {_num(x)}).")


def _pa_new(rows: list[tuple]) -> tuple:
    if not rows:
        return (5.0, 1.0)
    return (max(r[0] for r in rows) + 5.0, rows[-1][1])


# --- hole numbers ------------------------------------------------------------------------
def _holes(text: str) -> list[tuple]:
    return [(k,) for k in parse_hole_list(text)]


def _hole_check(r: tuple) -> None:
    if r[0] < 1:
        raise ValueError(f"Hole numbers start at 1 (got {r[0]}).")


def _hole_new(rows: list[tuple]) -> tuple:
    return (max((r[0] for r in rows), default=0) + 1,)


_HOLE = (Column("Hole", "int", lo=1, hi=999, tip="The hole's number, as the Board editor shows it"),)

TABLES: dict[str, Table] = {
    "hold_points": Table(
        "hold_points",
        (Column("At", "float", "mm", 0, 10000, 2, "Height above the first layer"),
         Column("Hold", "float", "s", 0, 3600, 1, "Seconds the head holds still (UV on)"),
         Column("Cut", "bool", tip="Pause (M0) so the fibre can be cut there")),
        _holds, _hold_entry, "; ", _hold_check, _hold_new, "no hold points"),
    "pa_table": Table(
        "pa_table",
        (Column("Speed", "float", "mm/s", 0, 1000, 1, "Print speed"),
         Column("Advance", "float", "mm", 0, 100, 2, "Pressure advance at that speed")),
        _pa, lambda r: f"{_num(r[0])}:{_num(r[1])}", ", ", _pa_check, _pa_new, "fixed advance"),
    "bolt_holes": Table("bolt_holes", _HOLE, _holes, lambda r: str(int(r[0])), ", ", _hole_check, _hole_new,
                        "every hole"),
    "drill_holes": Table("drill_holes", _HOLE, _holes, lambda r: str(int(r[0])), ", ", _hole_check, _hole_new,
                         "no holes"),
}


def rows(key: str, text) -> list[tuple]:
    """The rows of a setting's text (ValueError for text the slicer would refuse)."""
    return TABLES[key].parse(str(text or ""))


def check(key: str, table_rows) -> None:
    """ValueError naming the first row the slicer would refuse."""
    t = TABLES[key]
    for i, r in enumerate(table_rows, 1):
        if len(r) != len(t.columns):
            raise ValueError(f"Row {i}: {len(t.columns)} values expected.")
        try:
            t.check(tuple(r))
        except ValueError as exc:
            raise ValueError(f"Row {i}: {exc}") from None


def text(key: str, table_rows, original: str = "") -> str:
    """The setting's text for the rows: `original` itself while it still
    reads as these rows, else the rows in the placeholder's form."""
    table_rows = [tuple(r) for r in table_rows]
    try:
        if original and rows(key, original) == table_rows:
            return original
    except ValueError:
        pass
    check(key, table_rows)
    t = TABLES[key]
    return t.sep.join(t.entry(r) for r in table_rows)


__all__ = ["TABLES", "Column", "Table", "check", "rows", "text"]
