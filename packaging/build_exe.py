r"""Build the CFRP Slicer Pro Windows executable (remake plan task 6.4).

Usage (from any folder, with the app's requirements and
packaging/requirements-build.txt installed):

    python packaging/build_exe.py [--onefile] [--smoke]

    --onefile   one self-extracting .exe (dist/CFRP_Slicer_Pro.exe; slower
                to start). Default: a folder, dist/CFRP_Slicer_Pro/.
    --smoke     then run the built exe's smoke slice on the sample project
                (no window; QT_QPA_PLATFORM=offscreen) and fail unless it
                writes G-code. CI runs this.

The bundle's contents are in packaging/cfrp_slicer.spec.
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SPEC = HERE / "cfrp_slicer.spec"
SAMPLE = ROOT / "samples" / "biswindmill.cfrpproj"
SMOKE_TIMEOUT_S = 600


def build(onefile: bool) -> Path:
    try:
        import PyInstaller  # noqa: F401
    except ImportError:
        sys.exit("PyInstaller is not installed: python -m pip install -r packaging/requirements-build.txt")
    env = dict(os.environ, CFRP_ONEFILE="1" if onefile else "0")
    cmd = [sys.executable, "-m", "PyInstaller", "--clean", "--noconfirm",
           "--distpath", str(ROOT / "dist"), "--workpath", str(ROOT / "build"), str(SPEC)]
    print("Running:", " ".join(cmd), flush=True)
    if subprocess.run(cmd, cwd=ROOT, env=env).returncode != 0:
        sys.exit("PyInstaller failed")
    exe = ROOT / "dist" / ("CFRP_Slicer_Pro.exe" if onefile else "CFRP_Slicer_Pro/CFRP_Slicer_Pro.exe")
    if not exe.exists():
        sys.exit(f"Build finished but there is no {exe}")
    print(f"Built {exe} ({exe.stat().st_size / 1_048_576:.1f} MB)", flush=True)
    return exe


def smoke(exe: Path) -> None:
    """The exe starts, slices the sample in its worker process and writes G-code."""
    out_dir = ROOT / "build" / "smoke"
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / "sample.gcode"
    out.unlink(missing_ok=True)
    env = dict(os.environ, QT_QPA_PLATFORM="offscreen")
    print(f"Smoke slice: {exe.name} --smoke-slice {out} {SAMPLE.name}", flush=True)
    done = subprocess.run([str(exe), "--smoke-slice", str(out), str(SAMPLE)], cwd=out_dir, env=env,
                          timeout=SMOKE_TIMEOUT_S)
    log = out.with_suffix(".log")
    if log.exists():
        print(log.read_text(encoding="utf-8"), flush=True)
    if done.returncode != 0 or not out.exists():
        sys.exit(f"Smoke slice failed (exit {done.returncode})")
    lines = out.read_text(encoding="utf-8").splitlines()
    if not any(line.startswith("G1 ") for line in lines):
        sys.exit("Smoke slice wrote G-code without moves")
    print(f"Smoke slice OK: {len(lines)} lines of G-code", flush=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--onefile", action="store_true", help="one self-extracting .exe")
    ap.add_argument("--smoke", action="store_true", help="smoke-slice the sample with the built exe")
    args = ap.parse_args()
    exe = build(args.onefile)
    if args.smoke:
        smoke(exe)


if __name__ == "__main__":
    main()
