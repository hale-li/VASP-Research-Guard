"""Parse a conservative subset of OSZICAR electronic cycles."""

from __future__ import annotations

import math
import re

ELECTRONIC = re.compile(r"^\s*(DAV|RMM(?:-DIIS)?|CG|DMP|DIIS)\s*:\s*(.*)$", re.I)
UNKNOWN_ELECTRONIC = re.compile(r"^\s*([A-Za-z][A-Za-z0-9_-]*)\s*:")
IONIC = re.compile(r"^\s*\d+\s+.*?\bF\s*=", re.I)
SUMMARY_F = re.compile(r"\bF\s*=\s*(\S+)", re.I)
SUMMARY_E0 = re.compile(r"\bE0\s*=\s*(\S+)", re.I)
SUMMARY_DE = re.compile(r"\bd\s*E\s*=\s*(\S*)", re.I)


NUMBER = re.compile(r"[+\-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[EeDd][+\-]?[0-9]+)?")


def number(value: str) -> float:
    # Python's float() accepts tokens such as 1_0; VASP numeric output does not.
    if not NUMBER.fullmatch(value):
        raise ValueError("invalid numeric token")
    result = float(value.replace("D", "E").replace("d", "e"))
    if not math.isfinite(result):
        raise ValueError("non-finite value")
    return result


def empty_cycle(line_no: int | None) -> dict:
    return {"iterations": 0, "last_iteration": None,
            "last_dE_eV": None, "last_d_eps_eV": None,
            "sequence_valid": True, "malformed": False, "start_line": line_no}


class OszicarParser:
    def __init__(self) -> None:
        self.completed_cycles = 0
        self.last_completed = None
        self.current = None
        self.parse_errors = 0

    def consume(self, line: str, line_no: int) -> None:
        match = ELECTRONIC.match(line)
        if match:
            if self.current is None:
                self.current = empty_cycle(line_no)
            cycle = self.current
            tokens = match.group(2).split()
            try:
                if len(tokens) < 4:
                    raise ValueError("short electronic record")
                iteration = int(tokens[0])
                number(tokens[1])
                de, deps = number(tokens[2]), number(tokens[3])
                if iteration != cycle["iterations"] + 1:
                    cycle["sequence_valid"] = False
                cycle.update(iterations=cycle["iterations"] + 1,
                             last_iteration=iteration, last_dE_eV=de,
                             last_d_eps_eV=deps, last_line=line_no)
            except (ValueError, OverflowError):
                cycle["malformed"] = True
                cycle["last_line"] = line_no
                self.parse_errors += 1
            return
        if UNKNOWN_ELECTRONIC.match(line):
            if self.current is None:
                self.current = empty_cycle(line_no)
            self.current["malformed"] = True
            self.current["last_line"] = line_no
            self.parse_errors += 1
            return
        if IONIC.match(line):
            self.completed_cycles += 1
            self.last_completed = self.current or empty_cycle(None)
            self.last_completed["summary_line"] = line_no
            try:
                free, extrapolated = SUMMARY_F.search(line), SUMMARY_E0.search(line)
                if not free or not extrapolated:
                    raise ValueError("incomplete ionic summary")
                number(free.group(1))
                number(extrapolated.group(1))
                delta = SUMMARY_DE.search(line)
                if delta:
                    number(delta.group(1))
            except (ValueError, OverflowError):
                self.last_completed["malformed"] = True
                self.parse_errors += 1
            self.current = None

    def result(self, ediff: float | None, nelm: int | None) -> dict:
        cycle = self.current if self.current is not None else self.last_completed
        pending = self.current is not None
        status, reason = "unknown", "no_electronic_cycle"
        hit_limit = None
        if cycle is not None:
            last_n = cycle["last_iteration"]
            if nelm is not None and last_n is not None:
                hit_limit = last_n >= nelm
            if pending:
                reason = "electronic_cycle_has_no_ionic_summary"
            elif cycle["malformed"] or not cycle["sequence_valid"]:
                reason = "malformed_or_nonsequential_electronic_steps"
            elif not cycle["iterations"]:
                reason = "ionic_summary_without_electronic_steps"
            elif nelm is not None and last_n > nelm:
                reason = "iteration_exceeds_nelm"
            elif ediff is None:
                reason = "ediff_unavailable"
            elif ediff <= 0:
                reason = "ediff_is_not_positive"
            else:
                de = abs(cycle["last_dE_eV"])
                deps = abs(cycle["last_d_eps_eV"])
                if de < ediff and deps < ediff:
                    status, reason = "criteria_consistent", "both_printed_changes_below_ediff"
                elif de == ediff or deps == ediff:
                    reason = "printed_value_equals_ediff"
                else:
                    status, reason = "criteria_not_met", "printed_change_above_ediff"
        return {
            "status": status, "reason": reason, "ediff_eV": ediff, "nelm": nelm,
            "iteration_limit_reached": hit_limit, "completed_cycles": self.completed_cycles,
            "pending_cycle": pending, "malformed_electronic_records": self.parse_errors,
            "last_cycle": cycle,
        }
