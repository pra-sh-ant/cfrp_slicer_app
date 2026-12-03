"""Application layer between the slicing core and the GUI: settings schema,
project document, presets, undo history, slice jobs. No Qt here (checked by
tests/test_core_isolation.py), so all of it can be tested without a display.
See docs/PLAN_REMAKE_2026-12.md, section 4."""
