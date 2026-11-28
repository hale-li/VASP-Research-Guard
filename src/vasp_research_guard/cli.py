"""Command-line entry point."""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

from . import __version__
from .diagnostics import diagnose


def positive_float(value: str) -> float:
    try:
        parsed = float(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("expected a finite positive number") from exc
    if not math.isfinite(parsed) or parsed <= 0:
        raise argparse.ArgumentTypeError("expected a finite positive number")
    return parsed


def positive_int(value: str) -> int:
    try:
        parsed = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("expected a positive integer") from exc
    if parsed <= 0:
        raise argparse.ArgumentTypeError("expected a positive integer")
    return parsed


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Read-only, conservative VASP output screening")
    parser.add_argument("directory", nargs="?", default=".", help="calculation directory")
    parser.add_argument("--ediff", type=positive_float, help="override EDIFF in eV")
    parser.add_argument("--nelm", type=positive_int, help="override NELM")
    parser.add_argument("--force-threshold", type=positive_float, help="all-atom force comparison in eV/Angstrom")
    parser.add_argument("--fail-on-issues", action="store_true", help="exit 1 if screening issues are reported")
    parser.add_argument("--version", action="version", version=__version__)
    args = parser.parse_args(argv)
    if not Path(args.directory).is_dir():
        parser.error("directory does not exist or is not a directory")
    report = diagnose(args.directory, ediff=args.ediff, nelm=args.nelm,
                      force_threshold=args.force_threshold)
    print(json.dumps(report, indent=2, allow_nan=False))
    return 1 if args.fail_on_issues and report["issues"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
