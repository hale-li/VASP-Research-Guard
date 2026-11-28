"""Parse OUTCAR markers, selected settings and complete force tables."""

from __future__ import annotations

import math
import re

from .oszicar import number

SETTINGS = {name: re.compile(r"\b" + name + r"\s*=\s*([^\s;]+)", re.I)
            for name in ("NIONS", "EDIFF", "EDIFFG", "NELM", "NSW", "IBRION")}
DASHES = re.compile(r"^\s*-{5,}\s*$")
FATAL = re.compile(r"fatal error|VERY BAD NEWS|segmentation fault|internal error in|error\s+EDDDAV", re.I)
FOOTER = "General timing and accounting informations for this job"
IONIC_MARKER = "reached required accuracy - stopping structural energy minimisation"


class OutcarParser:
    def __init__(self) -> None:
        self.settings = {}
        self.conflicting_settings = set()
        self.force_blocks = 0
        self.last_force = None
        self.block = None
        self.normal_marker_line = None
        self.activity_after_footer = False
        self.fatal_marker_line = None
        self.ionic_marker_line = None

    def _finish_force(self, closed: bool) -> None:
        if self.block is None:
            return
        block = self.block
        block["closed"] = closed
        block["atom_count"] = len(block.pop("forces"))
        self.last_force = block
        self.force_blocks += 1
        self.block = None

    def consume(self, line: str, line_no: int) -> None:
        for name, pattern in SETTINGS.items():
            match = pattern.search(line)
            if match:
                try:
                    value = number(match.group(1))
                    if name in ("NIONS", "NELM", "NSW", "IBRION"):
                        if not value.is_integer():
                            self.conflicting_settings.add(name)
                            continue
                        value = int(value)
                    if name in self.settings and self.settings[name] != value:
                        self.conflicting_settings.add(name)
                    self.settings[name] = value
                except ValueError:
                    self.conflicting_settings.add(name)
        if FOOTER.lower() in line.lower():
            self.normal_marker_line = line_no
            self.activity_after_footer = False
        elif self.normal_marker_line is not None and (
                "TOTAL-FORCE" in line.upper() or
                re.match(r"^\s*(?:Iteration\s+\d|vasp\.)", line, re.I)):
            self.activity_after_footer = True
        if FATAL.search(line):
            self.fatal_marker_line = line_no
        if IONIC_MARKER.lower() in line.lower():
            self.ionic_marker_line = line_no

        if "TOTAL-FORCE" in line.upper():
            self._finish_force(False)
            self.block = {"start_line": line_no, "forces": [], "separator": False,
                          "malformed": False, "max_force_eV_per_A": None,
                          "max_force_atom_1based": None}
            return
        if self.block is None:
            return
        block = self.block
        if DASHES.match(line):
            if not block["separator"]:
                block["separator"] = True
            else:
                self._finish_force(True)
            return
        if not line.strip():
            return
        if not block["separator"]:
            block["malformed"] = True
            return
        tokens = line.split()
        try:
            if len(tokens) != 6:
                raise ValueError("force row must have six fields")
            row = [number(token) for token in tokens]
            magnitude = math.hypot(*row[3:])
            if not math.isfinite(magnitude):
                raise ValueError("non-finite force magnitude")
            block["forces"].append(row[3:])
            if block["max_force_eV_per_A"] is None or magnitude > block["max_force_eV_per_A"]:
                block["max_force_eV_per_A"] = magnitude
                block["max_force_atom_1based"] = len(block["forces"])
        except (ValueError, OverflowError):
            block["malformed"] = True

    def result(self) -> dict:
        self._finish_force(False)
        nions = self.settings.get("NIONS")
        block = self.last_force
        status = "not_found"
        if block is not None:
            if not block["closed"] or block["malformed"] or not block["atom_count"]:
                status = "incomplete_or_malformed"
            elif "NIONS" in self.conflicting_settings or nions is None or nions <= 0:
                status = "atom_count_unverified"
            elif block["atom_count"] != nions:
                status = "atom_count_mismatch"
            else:
                status = "complete"
            if status != "complete":
                # Never promote a partial table's maximum to the final force.
                block["max_force_eV_per_A"] = None
                block["max_force_atom_1based"] = None
        if self.fatal_marker_line is not None and self.normal_marker_line is not None:
            termination = "conflicting_markers"
        elif self.fatal_marker_line is not None:
            termination = "fatal_marker_observed"
        elif self.normal_marker_line is not None:
            termination = "conflicting_evidence" if self.activity_after_footer else "normal_marker_observed"
        else:
            termination = "incomplete_or_running"
        return {
            "settings": self.settings, "conflicting_settings": sorted(self.conflicting_settings),
            "termination": {"status": termination, "normal_marker_line": self.normal_marker_line,
                            "fatal_marker_line": self.fatal_marker_line},
            "ionic_accuracy_marker_line": self.ionic_marker_line,
            "forces": {"status": status, "blocks_seen": self.force_blocks, "last_block": block},
        }
