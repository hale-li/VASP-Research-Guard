# VASP-Research-Guard

A small, read-only Python tool for cautious screening of VASP text output. It
turns selected evidence from `OSZICAR` and `OUTCAR` into a JSON report, including
when the evidence is absent, contradictory, malformed, or possibly truncated.

**Status: 0.1.0, alpha.** This is an early-stage tool tested with
synthetic examples. It is not affiliated with the VASP developers, is not a
replacement for VASP or established parsers, and does not certify a scientific
result.

## Why use it?

- Separate electronic-iteration evidence, termination markers, and force-table
  observations instead of collapsing them into a single "converged" flag.
- Explicitly preserve unknowns and identify incomplete final records.
- Produce auditable hashes and file snapshot metadata without including
  absolute paths or raw file contents in the report.
- Stream text files and run without third-party runtime dependencies.

## Install

Requires Python 3.10 or newer. From a local copy of this source tree:

```sh
python -m venv .venv
# Linux/macOS: . .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install .
vasp-research-guard --version
```

No VASP executable or private VASP data are included or required for tests.

## Usage

```sh
vasp-research-guard /path/to/calculation > diagnostic.json
vasp-research-guard /path/to/calculation --ediff 1e-6 --nelm 60 --force-threshold 0.02
vasp-research-guard /path/to/calculation --fail-on-issues > diagnostic.json
```

The directory is read only and must contain files named `OSZICAR` and `OUTCAR`.
Where available, `EDIFF` and `NELM` come from an unambiguous OUTCAR snapshot;
explicit CLI options override them. A negative `EDIFFG` supplies an automatic
force comparison only for `NSW > 0` and `IBRION = 1, 2, 3`. A positive or
zero `EDIFFG`, static calculation, or MD run does not imply a force criterion.
The optional `--force-threshold` is always a user-specified comparison.

Exit status is 0 when the report was generated, 1 if `--fail-on-issues` is
requested and issues exist, and 2 for CLI usage errors. A zero exit code is
**not** a convergence or scientific acceptance verdict.

To try an entirely synthetic example, create a new directory and inspect it:

```sh
python examples/make_synthetic_case.py synthetic-case
vasp-research-guard synthetic-case --fail-on-issues
```

## Interpretation and limits

- VASP documents an electronic stopping criterion involving **both** the free
  energy change and band-structure energy change. The report labels printed
  values below `EDIFF` as `criteria_consistent`, not proof of internal
  convergence: printed values are rounded, and detected unsupported records
  or malformed values are not inferred. Unrecognized formats may escape
  detection. `EDIFF=0` cannot establish convergence. Hitting
  `NELM` is reported separately and is not treated as an automatic failure.
- `normal_marker_observed` means that a recognized timing marker was observed
  in the scanned OUTCAR, not that the job is scientifically valid. Without a
  marker the program cannot distinguish a running job from an interrupted or
  truncated one. The fatal-message list is deliberately incomplete.
- The maximum force is the Euclidean norm of the **unprojected Cartesian force
  over all atoms** in the final complete table; its units are eV/Angstrom.
  Selective-dynamics constraints are **not** parsed. A large force on a fixed
  atom may not indicate failure of a movable-degree-of-freedom criterion; an
  all-atom comparison does not establish geometry, stress, or equilibrium.
- File size, SHA-256, structural markers, atom count, final newline, and
  before/after metadata checks identify some integrity problems. They do not
  prove completeness or detect every concurrent change, especially when two
  files are scanned sequentially or a file is modified without detectable
  metadata changes. Work from a stable copy where possible.
- The parser covers only selected common VASP text layouts. ML force fields,
  NEB, constrained coordinates, cell/stress convergence, variable cells,
  nonstandard algorithms, concatenated/restarted outputs, and unconventional
  output versions require independent review. References, magnetic states,
  physical plausibility, and final geometries are outside this tool's scope.

The JSON schema is versioned with `schema_version`; fields may evolve during
the 0.x series. See [RESEARCH.md](RESEARCH.md) for design choices and sources,
and [VALIDATION.md](VALIDATION.md) for actual test scope and limitations.

## Development

```sh
python -m pip install -e . pytest build
python -m pytest
python -m build
```

Contributions must use artificial, nonconfidential fixtures. See
[CONTRIBUTING.md](CONTRIBUTING.md). Code is licensed under the MIT license.

The initial implementation was developed with assistance from OpenAI Codex at
the project owner's request. It remains an early-stage project requiring
independent scientific and maintainer review.
