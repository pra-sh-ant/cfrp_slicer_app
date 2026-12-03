"""Check that the docs point at files that exist.

    python tools/check_doc_links.py

Reads every Markdown file in the repo root and in docs/ (archive included)
and checks two kinds of reference:

  * Markdown links [text](path), relative to the file (http, mailto and
    #anchors are skipped; a trailing #anchor is dropped)
  * paths in backticks that start with docs/, tools/, tests/, src/, gui/ or
    samples/, relative to the repo root (globs and placeholders such as
    <id> are skipped)

Exits 1 and lists each broken reference, so CI fails when a doc is moved
without its links. Backticked paths are not checked in the CHANGELOG
(history: files it names were renamed since), in plans (they name files
still to be written) or in the archive; their Markdown links are.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LINK = re.compile(r"\[[^\]]*\]\(([^)\s]+)\)")
TICK = re.compile(r"`((?:docs|tools|tests|src|gui|samples)/[^`\s]+)`")


def _docs():
    yield from sorted(ROOT.glob("*.md"))
    yield from sorted((ROOT / "docs").rglob("*.md"))


def _is_plan(path: Path) -> bool:
    """Plans name files they will create, and the archive files since moved:
    only their Markdown links are checked."""
    return "PLAN" in path.name.upper() or "archive" in path.parts


def broken(path: Path) -> list[str]:
    text = path.read_text(encoding="utf-8")
    out = []
    for target in LINK.findall(text):
        if target.startswith(("http://", "https://", "mailto:", "#")):
            continue
        target = target.split("#", 1)[0]
        if target and not (path.parent / target).exists():
            out.append(f"link ({target})")
    if path.name != "CHANGELOG.md" and not _is_plan(path):
        for target in TICK.findall(text):
            target = target.rstrip(".,;:")
            if any(c in target for c in "*<>{}") or "::" in target:
                continue
            target = target.split("#", 1)[0]
            if not (ROOT / target).exists():
                out.append(f"path `{target}`")
    return out


def main() -> int:
    bad = 0
    for doc in _docs():
        for ref in broken(doc):
            print(f"{doc.relative_to(ROOT)}: missing {ref}")
            bad += 1
    print(f"{bad} broken reference(s)" if bad else "All doc references resolve.")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
