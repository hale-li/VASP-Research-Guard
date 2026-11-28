"""Compose evidence from independently scanned output files."""

from __future__ import annotations

from pathlib import Path
from typing import Any
import math

from .io import scan_file
from .oszicar import OszicarParser
from .outcar import OutcarParser


def _usable(snapshot: dict) -> bool:
    return bool(snapshot["readable"] and snapshot["size_bytes"]
                and snapshot["stable_during_read"] and snapshot["ends_with_newline"]
                and not snapshot["decoding_replacements"] and not snapshot["contains_nul"])


def diagnose(directory: str | Path, *, ediff: float | None = None,
             nelm: int | None = None, force_threshold: float | None = None) -> dict[str, Any]:
    for name, value in (("ediff", ediff), ("force_threshold", force_threshold)):
        if value is not None and (isinstance(value, bool) or not isinstance(value, (int, float))
                                  or not math.isfinite(value) or value <= 0):
            raise ValueError(f"{name} must be finite and positive")
    if nelm is not None and (isinstance(nelm, bool) or not isinstance(nelm, int) or nelm <= 0):
        raise ValueError("nelm must be a positive integer")
    root = Path(directory)
    osz_parser, out_parser = OszicarParser(), OutcarParser()
    osz_file = scan_file(root / "OSZICAR", osz_parser.consume)
    out_file = scan_file(root / "OUTCAR", out_parser.consume)
    out = out_parser.result()
    settings, conflicts = out["settings"], set(out["conflicting_settings"])
    used_ediff = ediff if ediff is not None else (
        settings.get("EDIFF") if "EDIFF" not in conflicts and _usable(out_file) else None)
    used_nelm = nelm if nelm is not None else (
        settings.get("NELM") if "NELM" not in conflicts and _usable(out_file) else None)
    if used_nelm is not None and used_nelm <= 0:
        used_nelm = None
    electronic = osz_parser.result(used_ediff, used_nelm)
    electronic["ediff_source"] = "user" if ediff is not None else (
        "OUTCAR" if used_ediff is not None else "unavailable")
    electronic["nelm_source"] = "user" if nelm is not None else (
        "OUTCAR" if used_nelm is not None else "unavailable")
    if not _usable(osz_file):
        electronic["status"] = "unknown"
        electronic["reason"] = "oszicar_missing_unstable_or_incomplete"
    if not _usable(out_file):
        out["termination"]["status"] = "unknown"
        out["forces"]["status"] = "unknown"
        if out["forces"]["last_block"] is not None:
            out["forces"]["last_block"]["max_force_eV_per_A"] = None
            out["forces"]["last_block"]["max_force_atom_1based"] = None
    elif (out["termination"]["status"] == "normal_marker_observed" and
          (electronic["pending_cycle"] or out["forces"]["status"] in
           ("incomplete_or_malformed", "atom_count_mismatch"))):
        out["termination"]["status"] = "conflicting_evidence"

    threshold = force_threshold
    threshold_source = "user" if threshold is not None else None
    # EDIFFG has force meaning only for a structural relaxation and if negative.
    if threshold is None and _usable(out_file) and not conflicts.intersection({"EDIFFG", "NSW", "IBRION"}):
        ediffg = settings.get("EDIFFG")
        if ediffg is not None and ediffg < 0 and settings.get("NSW", 0) > 0 and settings.get("IBRION") in (1, 2, 3):
            threshold, threshold_source = abs(ediffg), "negative_OUTCAR_EDIFFG"
    block = out["forces"]["last_block"]
    fmax = block.get("max_force_eV_per_A") if block else None
    out["forces"]["threshold_eV_per_A"] = threshold
    out["forces"]["threshold_source"] = threshold_source
    out["forces"]["all_atom_max_below_threshold"] = (
        fmax < threshold if fmax is not None and threshold is not None else None)
    out["forces"]["scope"] = "all_atoms_unprojected_cartesian"
    out["forces"]["constraints_assessed"] = False

    issues = []
    for snap in (osz_file, out_file):
        if not _usable(snap):
            issues.append(snap["name"] + "_missing_unstable_or_incomplete")
    if electronic["status"] != "criteria_consistent":
        issues.append("electronic_criteria_not_established")
    if out["termination"]["status"] != "normal_marker_observed":
        issues.append("normal_termination_not_established")
    if out["forces"]["status"] != "complete":
        issues.append("final_force_table_not_established")
    if out["forces"]["all_atom_max_below_threshold"] is False:
        issues.append("all_atom_force_threshold_exceeded_constraints_unassessed")
    if conflicts:
        issues.append("conflicting_outcar_settings")
    return {
        "schema_version": "1.0", "tool_version": "0.1.0",
        "files": {"OSZICAR": osz_file, "OUTCAR": out_file},
        "electronic": electronic, "termination": out["termination"],
        "ionic": {"accuracy_marker_line": out["ionic_accuracy_marker_line"],
                  "settings": settings, "conflicting_settings": sorted(conflicts)},
        "forces": out["forces"], "issues": issues,
        "scope_note": ("Screening evidence only; not a scientific acceptance decision. "
                       "Selective dynamics, geometry, stress and reference compatibility are not assessed."),
    }
