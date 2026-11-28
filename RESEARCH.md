# Research and design notes

Review date: 2026-11-28. The comparison is descriptive and is not a claim that
these established projects lack any specific feature.

| Project | License | Strength / architecture | Relevance to this project |
| --- | --- | --- | --- |
| [pymatgen](https://github.com/materialsproject/pymatgen) | MIT | Broad Python materials analysis; VASP I/O and structured models. | A full parser has much broader scope. [Issue 3699](https://github.com/materialsproject/pymatgen/issues/3699) records a real malformed exponent case; this project flags such input as unknown rather than guessing. The linked issue was closed at review time. |
| [custodian](https://github.com/materialsproject/custodian) | MIT | Handler-based monitoring, correction, and restart framework using established parsers. | Complementary: this project only reads and reports; it does not terminate, correct, or restart jobs. |
| [py4vasp](https://github.com/vasp-dev/py4vasp) | Apache-2.0 | VASP team's Python interface, focused on structured HDF5 output. | Complementary when HDF5 is unavailable or lightweight text screening is preferred. |

No code or data from these repositories are bundled or copied. Runtime code uses
only the Python standard library. The project is independently implemented
from publicly documented format and scientific definitions. MIT is a proposed
license for this code; independent confirmation of the publisher's right to
license it is still required before publication. Development and CI tools are
not runtime dependencies or bundled in distributions.

## Primary scientific references

- [VASP: OSZICAR](https://vasp.at/wiki/OSZICAR): meaning of electronic steps,
  free-energy change and band-structure energy change.
- [VASP: EDIFF](https://vasp.at/wiki/EDIFF): both electronic changes matter;
  zero means a fixed number of electronic steps.
- [VASP: EDIFFG](https://vasp.at/wiki/EDIFFG): sign changes the stopping rule;
  it does not apply to MD.
- [VASP: POSCAR](https://vasp.at/wiki/POSCAR): selective dynamics flags refer
  to direct-coordinate directions even if positions are entered as Cartesian.

A footer, small all-atom force, or parsed electronic cycle by itself is not
proof of a valid ground state or equilibrium. In skew cells, masking Cartesian
force components using direct-coordinate flags is wrong. Constraints and
variable-cell convergence are deliberately not implemented in this version.
