"""Write test specimen G-code and the specimen CSV for a job
(cfrp_core.specimens; docs/PLAN_SPECIMEN_LIBRARY.md).

    python tools/make_specimens.py --job job.json [--params params.json]
        [--machine machine.json] [--templates DIR] [--out DIR] [--list]

job.json holds a SpecimenJob, e.g.

    {"project": "ML01", "template_id": "D7264-FLEX-32", "thickness_mm": 1.6,
     "layer_height_mm": 0.32,
     "levels": [{"code": "L", "track_gap_mm": 1.2}, {"code": "H", "track_gap_mm": 0.6}],
     "fibre_tex": 158, "fibre_density_g_cm3": 1.44}

params.json is a file saved with the GUI's File > Save Parameters: its
material, speeds and G-code settings are used (defaults if omitted); the
part settings come from the job. The machine defaults to the 180 x 180 mm
CFRP bed. Each level is written as <job name>.gcode,
<job name>_specimens.csv and <job name>_report.txt in --out (default: the
current folder); a bed ("count_per_level" above 1, or spares) also gets
<job name>_bedmap.svg, the bed 1:1 with every specimen's ID for labelling.
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from cfrp_core import ProcessConfig, from_legacy_dict, resolve_process_constraints  # noqa: E402
from cfrp_core.machine import load_machine_profile  # noqa: E402
from cfrp_core.specimens import (  # noqa: E402
    SPECIMEN_MACHINE,
    SpecimenJob,
    list_templates,
    make_specimen_job,
    rows_to_csv,
)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--job", type=Path, help="SpecimenJob JSON file")
    ap.add_argument("--params", type=Path, default=None, help="GUI parameter file (material, speeds, G-code)")
    ap.add_argument("--machine", type=Path, default=None, help="machine profile JSON (default: 180 x 180 mm bed)")
    ap.add_argument("--templates", type=Path, default=None, help="folder of your own specimen templates")
    ap.add_argument("--out", type=Path, default=Path("."))
    ap.add_argument("--list", action="store_true", help="list the specimen templates and stop")
    a = ap.parse_args(argv)
    if a.list:
        for t in list_templates(a.templates).values():
            print(f"{t.id:16s} {t.standard:20s} {t.title}")
        return 0
    if not a.job:
        ap.error("--job is required (or --list)")
    try:
        job = SpecimenJob.model_validate(json.loads(a.job.read_text(encoding="utf-8")))
        base = (from_legacy_dict(json.loads(a.params.read_text(encoding="utf-8"))) if a.params
                else ProcessConfig())
        base = resolve_process_constraints(base).config
        machine = load_machine_profile(a.machine) if a.machine else SPECIMEN_MACHINE
        files = make_specimen_job(job, base, machine, a.templates)
    except ValueError as exc:
        print(exc, file=sys.stderr)
        return 2
    a.out.mkdir(parents=True, exist_ok=True)
    for f in files:
        gcode = a.out / f"{f.stem}.gcode"
        table = a.out / f"{f.stem}_specimens.csv"
        gcode.write_text(f.result.gcode, encoding="utf-8")
        table.write_text(rows_to_csv(f.rows), encoding="utf-8")
        written = [gcode.name, table.name]
        if f.svg:
            (a.out / f"{f.stem}_bedmap.svg").write_text(f.svg, encoding="utf-8")
            written.append(f"{f.stem}_bedmap.svg")
        if f.report:
            (a.out / f"{f.stem}_report.txt").write_text(f.report, encoding="utf-8")
            written.append(f"{f.stem}_report.txt")
        yarn = sum(r["yarn_m"] for r in f.rows)
        print(f"wrote {', '.join(written)}: {len(f.rows)} specimen(s), {yarn:.2f} m yarn in them, "
              f"{sum(r['gauge_violations'] for r in f.rows)} turns in a gauge zone, "
              f"check: {f.result.validation['status']}")
        for w in f.plan.warnings:
            print("  warning:", w)
    return 0


if __name__ == "__main__":
    sys.exit(main())
