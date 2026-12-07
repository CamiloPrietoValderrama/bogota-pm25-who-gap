"""Run the full pipeline: python run_all.py  (add --skip-check to skip checksum verification)."""
import subprocess, sys, time
from pathlib import Path

steps = ["00_check_inputs", "02_qc", "03_exposure", "03b_hybrid", "04_hia", "05_vulnerability", "06_figures", "07_sensitivity", "08_uncertainty", "09_update_2026", "10_graphical_abstract"]
if "--skip-check" in sys.argv:
    steps.remove("00_check_inputs")
here = Path(__file__).parent / "scripts"
for s in steps:
    t = time.time()
    print(f"\n=== {s} ===", flush=True)
    subprocess.run([sys.executable, str(here / f"{s}.py")], check=True, cwd=here)
    print(f"--- {s} done in {time.time()-t:.0f} s", flush=True)
