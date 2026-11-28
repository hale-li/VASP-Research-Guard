"""Create a small artificial case; no VASP output is distributed here."""

from pathlib import Path
import argparse

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("directory", type=Path, help="new directory to create")
args = parser.parse_args()
args.directory.mkdir(parents=True, exist_ok=False)
(args.directory / "OSZICAR").write_text(
    " DAV: 1 -10.0 -1.0e-3 -2.0e-4 8 0.1\n"
    " DAV: 2 -10.1 -1.0e-7 -2.0e-7 8 0.01\n"
    " 1 F= -10.1 E0= -10.0 d E = -0.1\n", encoding="utf-8")
(args.directory / "OUTCAR").write_text(
    "Synthetic demonstration only\n"
    " NIONS = 2\n EDIFF = 1e-6  NELM = 60\n"
    " EDIFFG = -0.02  NSW = 40  IBRION = 2\n"
    " POSITION TOTAL-FORCE (eV/Angst)\n"
    " ------------------------------\n"
    " 0 0 0 0.003 0.004 0.0\n"
    " 1 0 0 0.0 0.0 0.001\n"
    " ------------------------------\n"
    " General timing and accounting informations for this job:\n",
    encoding="utf-8")
print("Synthetic case created.")
