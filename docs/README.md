# Docs

## Read first

| Doc | What it is |
|---|---|
| [DEEP_DIVE.md](DEEP_DIVE.md) | How slicing works, in one read |
| [ARCHITECTURE.md](ARCHITECTURE.md) | Modules, data flow, where each rule is enforced |
| [SPEC_current.md](SPEC_current.md) | What the slicer does today, setting by setting |

## Plans

| Doc | State |
|---|---|
| [PLAN_REMAKE_2026-12.md](PLAN_REMAKE_2026-12.md) | Rebuild of the UI and app: reference study, design contract, audit, phases 0 to 6 (phase 0 done) |
| [AUDIT_CONTROLS_2026-12.md](AUDIT_CONTROLS_2026-12.md) | Every button, tab and menu entry: why it is there, keep / move / merge / remove, and tasks C1 to C9 |
| [AUDIT_UX_2026-12-07.md](AUDIT_UX_2026-12-07.md) | UX audit after 0.2.0: every Prepare and Ink setting with a proposed grouping, label, unit and level; two bugs; decisions U1 to U5 |
| [PLAN_SPECIMEN_LIBRARY.md](PLAN_SPECIMEN_LIBRARY.md) | Test specimen library, steps S1 to S5 (S5 standards review open) |
| [PLAN_STL_ENGINE.md](PLAN_STL_ENGINE.md) | Strength-first STL engine: built-in solver, load-path fibre, steps E1 to E9 (E1 and E2 core done; their panel and job wiring open) |
| [UPGRADE_PLAN_43-49.md](UPGRADE_PLAN_43-49.md) | Phases 43 to 45 done; 46 mostly done another way by the UI rebuild (what is open is listed there); 47 to 49 planned |
| [EXECUTION_PLAN_44-46.md](EXECUTION_PLAN_44-46.md) | How phases 44 to 46 are built (Step C, phase 46, overtaken by the UI rebuild) |
| [UPGRADE_PLAN_50-56.md](UPGRADE_PLAN_50-56.md) | Expert review, research part library, experiments |

## Guides and references

| Doc | What it is |
|---|---|
| [PCB_EDITOR_GUIDE.md](PCB_EDITOR_GUIDE.md) | Using the structural PCB (DIW) editor |
| [SLICER_BENCHMARK.md](SLICER_BENCHMARK.md) | Comparison with other continuous-fibre slicers |

## Archive

Finished work, kept for the record. Not current.

| Doc | What it was |
|---|---|
| [archive/AUDIT_SETTINGS_2026-11.md](archive/AUDIT_SETTINGS_2026-11.md) | Settings panel audit (its open points moved to the remake plan) |

## Rules for docs

- A plan carries a status line at the top; when it is finished it moves to
  `archive/` and this index says so.
- Links are checked in CI: `python tools/check_doc_links.py`.
- History of changes: [../CHANGELOG.md](../CHANGELOG.md).
