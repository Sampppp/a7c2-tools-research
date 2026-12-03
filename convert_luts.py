import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(r"C:\Users\spak\a7c2-tools-research")
PY = ROOT / "gpu-venv" / "Scripts" / "python.exe"
COMPILE = ROOT / "a7c2-tools" / "a7look_compile.py"
LUTDIR = ROOT / "LUTs"
OUTDIR = ROOT / "LUTs-convert"

jobs_complete = [
    ("Cave_Slog3_LUT.cube", "slog3-sgamut3cine", "rec709", "Cave Slog3", "CV"),
    ("Chicago_Slog3_LUT.cube", "slog3-sgamut3cine", "rec709", "Chicago Slog3", "CH"),
    ("Cinematic-1.cube", "adobe-rgb", "adobe-rgb", "Cinematic 1", "C1"),
    ("Cinematic-7.cube", "adobe-rgb", "adobe-rgb", "Cinematic 7", "C7"),
    ("Cinematic-9.cube", "adobe-rgb", "adobe-rgb", "Cinematic 9", "C9"),
    ("Kodak_2383_Print.cube", "rec709", "rec709", "Kodak 2383 Print", "K2"),
    ("Moody1.cube", "adobe-rgb", "adobe-rgb", "Moody 1", "M1"),
    ("Netral_Slog3_LUT.cube", "slog3-sgamut3cine", "rec709", "Netral Slog3", "NT"),
    ("Portra_400.cube", "rec709", "rec709", "Portra 400", "P4"),
    ("Rejang_Slog3_LUT.cube", "slog3-sgamut3cine", "rec709", "Rejang Slog3", "RJ"),
]

jobs = [
    ("SL3SG3CtoTealOR_709.cube", "slog3-sgamut3cine", "rec709", "Teal Orange 709", "TO"),
    ("SL3SG3CtoVintage_709.cube", "slog3-sgamut3cine", "rec709", "Vintage 709", "VG"),
    ("SL3SG3CtoWarm_709.cube", "slog3-sgamut3cine", "rec709", "Warm 709", "WM"),
]

OUTDIR.mkdir(parents=True, exist_ok=True)
env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")

for name, inp, outsp, disp, icon in jobs:
    src = LUTDIR / name
    out = OUTDIR / (src.stem + ".a7look")
    work = OUTDIR / (src.stem + ".work")
    if out.exists():
        print(f"SKIP (exists): {out}", flush=True)
        continue
    cmd = [str(PY), str(COMPILE), str(src),
           "--input-space", inp, "--output-space", outsp,
           "--name", disp, "--menu-icon-text", icon,
           "--work", str(work), "--output", str(out)]
    print(f"\n===== START {name}  (input={inp}, output={outsp}) =====", flush=True)
    proc = subprocess.run(cmd, env=env, text=True, encoding="utf-8", errors="replace")
    if proc.returncode != 0:
        print(f"===== FAILED {name} (code {proc.returncode}) =====", flush=True)
    else:
        print(f"===== DONE {name} =====", flush=True)

print("\nALL JOBS FINISHED", flush=True)
print(f"Outputs: {OUTDIR}", flush=True)
