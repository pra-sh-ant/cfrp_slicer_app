"""The layer stack (remake plan task 2.5): the part's height ranges as
groups, bottom first. No Qt.

A group is a band of the part, `from_mm` to `to_mm` above its first layer,
with its own pattern, layup, Edge Rings and Fill Solid; a field left as
None (or an empty layup) keeps the part's own setting. Between groups the
part's own settings apply.

The groups are stored as they always were: the `height_ranges` setting
text ('0-1: solid, edge 2; 1-20: serpentine, layup 45/-45'). `parse` reads
it with the core's parser; `format` writes it back in the same words, so
text in that form comes back unchanged and any other text means the same
after a round trip (the slicer gets the same ranges).
"""
from __future__ import annotations

from dataclasses import dataclass, replace

from cfrp_core.legacy import _PATTERN_WORDS, parse_height_ranges

# The word written for each pattern: the first one the parser knows for it.
_WORD: dict[str, str] = {}
for _w, _p in _PATTERN_WORDS.items():
    _WORD.setdefault(_p, _w)

MIN_SPAN_MM = 0.01


@dataclass(frozen=True)
class Group:
    from_mm: float
    to_mm: float
    infill_type: str | None = None
    layup_deg: tuple[float, ...] = ()
    edge_rings: int | None = None
    fill_solid: bool | None = None

    @property
    def span(self) -> float:
        return self.to_mm - self.from_mm

    def own(self) -> bool:
        """True when the group changes nothing (all the part's own)."""
        return self.infill_type is None and not self.layup_deg and self.edge_rings is None and self.fill_solid is None


def _num(x: float) -> str:
    return f"{x:g}"


def parse(text) -> list[Group]:
    """The groups of a `height_ranges` text, in its order (ValueError for
    text the slicer would refuse)."""
    return [Group(r["from_mm"], r["to_mm"], r.get("infill_type"), tuple(r.get("layup_deg", ())),
                  r.get("edge_rings"), r.get("fill_solid")) for r in parse_height_ranges(text or "")]


def format_group(g: Group) -> str:
    """One entry, words in the order the help shows them: pattern, solid /
    sparse, layup, edge."""
    words = []
    if g.infill_type is not None:
        if g.infill_type not in _WORD:
            raise ValueError(f"Unknown pattern {g.infill_type!r}")
        words.append(_WORD[g.infill_type])
    if g.fill_solid is not None:
        words.append("solid" if g.fill_solid else "sparse")
    if g.layup_deg:
        words.append("layup " + "/".join(_num(a) for a in g.layup_deg))
    if g.edge_rings is not None:
        words.append(f"edge {int(g.edge_rings)}")
    span = f"{_num(g.from_mm)}-{_num(g.to_mm)}:"
    return f"{span} " + ", ".join(words) if words else span


def to_text(groups) -> str:
    """The `height_ranges` text for the groups ("" for none)."""
    return "; ".join(format_group(g) for g in groups)


def describe(g: Group, part_pattern: str = "", part_layup: tuple[float, ...] = ()) -> str:
    """One line for a group's block on the bar."""
    pattern = g.infill_type or part_pattern
    bits = [pattern.split(" (")[0] if pattern else "part's pattern"]
    layup = g.layup_deg or part_layup
    if layup:
        bits.append("/".join(_num(a) for a in layup))
    if g.edge_rings:
        bits.append(f"edge {g.edge_rings}")
    if g.fill_solid is not None:
        bits.append("solid" if g.fill_solid else "sparse")
    return " · ".join(bits)


# --- edits: each returns a new list (the caller writes it back as one step) ---------
def _check(i: int, groups) -> None:
    if not 0 <= i < len(groups):
        raise IndexError(f"No group {i + 1} (there are {len(groups)}).")


def sorted_groups(groups) -> list[Group]:
    return sorted(groups, key=lambda g: (g.from_mm, g.to_mm))


def gaps_in(groups, total_mm: float) -> list[tuple[float, float]]:
    """The spans between 0 and `total_mm` no group covers (the part's own)."""
    out, at = [], 0.0
    for g in sorted_groups(groups):
        if g.from_mm > at + MIN_SPAN_MM:
            out.append((at, min(g.from_mm, total_mm)))
        at = max(at, g.to_mm)
    if total_mm > at + MIN_SPAN_MM:
        out.append((at, total_mm))
    return [g for g in out if g[1] - g[0] > MIN_SPAN_MM]


def add(groups, total_mm: float, at_mm: float | None = None) -> tuple[list[Group], int]:
    """A new group over the part's own gap holding `at_mm` (else the first
    gap; else a band above the top). Returns the groups and its index."""
    out = sorted_groups(groups)
    gaps = gaps_in(out, total_mm)
    gap = next((g for g in gaps if at_mm is not None and g[0] <= at_mm < g[1]), gaps[0] if gaps else None)
    if gap is None:
        top = max((g.to_mm for g in out), default=0.0)
        gap = (top, top + max(1.0, 0.25 * total_mm))
    new = Group(round(gap[0], 4), round(gap[1], 4))
    out = sorted_groups([*out, new])
    return out, out.index(new)


def split(groups, i: int, at_mm: float | None = None) -> list[Group]:
    """Group `i` in two at `at_mm` (its middle by default); both keep its settings."""
    _check(i, groups)
    g = groups[i]
    at = round((g.from_mm + g.to_mm) / 2 if at_mm is None else at_mm, 4)
    if not g.from_mm + MIN_SPAN_MM <= at <= g.to_mm - MIN_SPAN_MM:
        raise ValueError(f"Split inside the group, between {_num(g.from_mm)} and {_num(g.to_mm)} mm.")
    return [*groups[:i], replace(g, to_mm=at), replace(g, from_mm=at), *groups[i + 1:]]


def merge_up(groups, i: int) -> list[Group]:
    """Group `i` and the next one become one, with group `i`'s settings."""
    _check(i, groups)
    if i + 1 >= len(groups):
        raise ValueError("The top group has nothing above it to merge with.")
    a, b = groups[i], groups[i + 1]
    return [*groups[:i], replace(a, from_mm=min(a.from_mm, b.from_mm), to_mm=max(a.to_mm, b.to_mm)),
            *groups[i + 2:]]


def remove(groups, i: int) -> list[Group]:
    _check(i, groups)
    return [*groups[:i], *groups[i + 1:]]


def change(groups, i: int, **fields) -> list[Group]:
    """Group `i` with some fields changed (checked as the slicer would)."""
    _check(i, groups)
    g = replace(groups[i], **fields)
    if not 0 <= g.from_mm < g.to_mm:
        raise ValueError(f"A group runs upwards from 0 or more (got {_num(g.from_mm)} to {_num(g.to_mm)} mm).")
    parse(format_group(g))                     # raises ValueError in the slicer's words
    return [*groups[:i], g, *groups[i + 1:]]


__all__ = ["Group", "add", "change", "describe", "format_group", "gaps_in", "merge_up", "parse", "remove",
           "sorted_groups", "split", "to_text"]
