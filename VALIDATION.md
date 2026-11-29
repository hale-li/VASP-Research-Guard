# Validation report

Validation date: 2026-11-28. This is a software screening tool, not a
certificate that a VASP calculation is correct.

## Environment and automated tests

- Windows 10 host with isolated Python 3.10.11, 3.11.2, 3.12.10, and
  3.13.17 environments. Each passed all 77 tests. The NuGet runtime packages
  for 3.10, 3.12 and 3.13 matched NuGet's published SHA-512 and size; each
  executable had a valid Python Software Foundation Authenticode signature.
- All examples and fixtures are artificial; no real VASP output, proprietary
  VASP files, unpublished research data, or credentials were used.
- Each Python version completed the workflow's local Python commands:
  editable installation, `pytest`, and an isolated source/wheel build. This
  is not a GitHub Actions run and does not test Linux.
- Statement coverage: 96% of the package in the measured in-process run.
  The separate CLI subprocess tests are not reflected in that measurement.
- Both the wheel and source archive were built. Each was installed into a
  separate, clean virtual environment. The wheel's installed console script
  produced the expected electronic status, termination marker, all-atom maximum
  force, and exit code on a synthetic case. Both installed distributions
  reported unknown and a nonzero issue exit for an unsupported-record case.
- `twine check` passed for the distributions and `cffconvert --validate`
  accepted the citation metadata.
- The wheel declares no runtime dependencies. The source archive includes the
  synthetic tests, example and documentation; development environments,
  downloaded tools, and temporary files are excluded.
- Serial `detect-secrets` scanning and targeted token/private-path patterns
  found no findings in the tracked source files. These checks are heuristic.

## Scientific checks

- Electronic screening checks both printed changes against EDIFF. Zero EDIFF,
  equality at the printed threshold, malformed values, missing data, detected
  unsupported algorithm records, incomplete cycles, and inconsistent settings
  stay unknown. Reaching NELM is a separate observation. Regression cases
  include malformed numeric tokens and repeated settings on the same line.
- Force maxima use Euclidean Cartesian norms and require a closed, finite,
  correctly sized final table. An incomplete newer table does not fall back to
  an older one. The force maximum covers all atoms; constraints are not
  assessed.
- An observed normal marker, an explicit fatal marker, contradictory markers,
  and missing evidence are distinguished. No footer does not distinguish a
  running job from interruption.
- Hashes and snapshot metadata are checked, but concurrent changes can escape
  detection and cross-file consistency is not guaranteed.

See [RESEARCH.md](RESEARCH.md) for primary VASP references and the comparison
with established tools.

## Remaining limitations

The tests use constructed text only; validation against independently sourced,
legally shareable real-world VASP outputs has not been performed. Only Windows
has been tested locally; Linux and the GitHub Actions matrix have not yet run.
MLFF, NEB, variable-cell stress, selective-dynamics projection, uncommon
VASP formats, and scheduler state are outside the implemented scope. Review
scientific results and reference compatibility independently.
