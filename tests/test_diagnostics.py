"""Synthetic-only regression tests; these are not VASP-generated files."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from vasp_research_guard.diagnostics import diagnose
from vasp_research_guard.io import scan_file

OSZ = (
    " DAV:  1 -1.000000E+01 -1.0E+00 -2.0E-01 10 1.0E-01\n"
    " DAV:  2 -1.010000E+01 -2.0E-07 -3.0E-07 10 1.0E-03\n"
    " 1 F= -1.010000E+01 E0= -1.000000E+01 d E = -1.0E-02\n"
)
HEAD = (
    " synthetic OUTCAR header\n NIONS = 2\n"
    " EDIFF = 1.0E-06   NELM = 4\n EDIFFG = -0.02\n NSW = 20   IBRION = 2\n"
)
FORCE = (
    " POSITION              TOTAL-FORCE (eV/Angst)\n"
    " ---------------------------------------------------\n"
    " 0.000 0.000 0.000 0.030 0.040 0.000\n"
    " 1.000 0.000 0.000 0.001 0.002 0.002\n"
    " ---------------------------------------------------\n"
    " total drift: 0.000 0.000 0.000\n"
)
FOOT = " General timing and accounting informations for this job:\n"


def write_case(root: Path, osz: str = OSZ, out: str = HEAD + FORCE + FOOT) -> None:
    (root / "OSZICAR").write_text(osz, encoding="utf-8")
    (root / "OUTCAR").write_text(out, encoding="utf-8")


def test_success_and_all_atom_force_scope(tmp_path):
    write_case(tmp_path)
    report = diagnose(tmp_path)
    assert report["electronic"]["status"] == "criteria_consistent"
    assert report["termination"]["status"] == "normal_marker_observed"
    assert report["forces"]["status"] == "complete"
    assert report["forces"]["last_block"]["max_force_eV_per_A"] == pytest.approx(0.05)
    assert report["forces"]["last_block"]["max_force_atom_1based"] == 1
    assert report["forces"]["all_atom_max_below_threshold"] is False
    assert report["forces"]["constraints_assessed"] is False
    assert report["forces"]["threshold_source"] == "negative_OUTCAR_EDIFFG"


@pytest.mark.parametrize("algorithm", ["DAV", "RMM", "CG", "DMP", "DIIS", "RMM-DIIS"])
def test_supported_algorithms(tmp_path, algorithm):
    write_case(tmp_path, OSZ.replace("DAV", algorithm))
    assert diagnose(tmp_path)["electronic"]["status"] == "criteria_consistent"


@pytest.mark.parametrize("de,deps,expected", [
    ("1e-7", "2e-7", "criteria_consistent"),
    ("1e-7", "2e-6", "criteria_not_met"),
    ("2e-6", "1e-7", "criteria_not_met"),
    ("1e-6", "1e-7", "unknown"),
    ("nan", "1e-7", "unknown"),
    ("inf", "1e-7", "unknown"),
    ("****", "1e-7", "unknown"),
    ("-.302333-128", "1e-7", "unknown"),
])
def test_both_electronic_energy_changes_are_required(tmp_path, de, deps, expected):
    osz = f" DAV: 1 -10 {de} {deps} 5 0.1\n 1 F= -10 E0= -10\n"
    write_case(tmp_path, osz)
    assert diagnose(tmp_path)["electronic"]["status"] == expected


def test_fortran_d_exponents(tmp_path):
    write_case(tmp_path, OSZ.replace("E-", "D-").replace("E+", "D+"))
    assert diagnose(tmp_path)["electronic"]["status"] == "criteria_consistent"


def test_nelm_hit_is_evidence_not_automatic_failure(tmp_path):
    write_case(tmp_path, out=HEAD.replace("NELM = 4", "NELM = 2") + FORCE + FOOT)
    e = diagnose(tmp_path)["electronic"]
    assert e["iteration_limit_reached"] is True
    assert e["status"] == "criteria_consistent"


def test_iteration_count_above_nelm_is_unknown(tmp_path):
    write_case(tmp_path, out=HEAD.replace("NELM = 4", "NELM = 1") + FORCE + FOOT)
    assert diagnose(tmp_path)["electronic"]["reason"] == "iteration_exceeds_nelm"


def test_missing_ediff_and_user_override(tmp_path):
    write_case(tmp_path, out=HEAD.replace("EDIFF = 1.0E-06", "placeholder") + FORCE + FOOT)
    assert diagnose(tmp_path)["electronic"]["reason"] == "ediff_unavailable"
    report = diagnose(tmp_path, ediff=1e-6, nelm=4)
    assert report["electronic"]["status"] == "criteria_consistent"
    assert report["electronic"]["ediff_source"] == "user"


def test_ediff_zero_does_not_prove_scf_convergence(tmp_path):
    write_case(tmp_path, out=HEAD.replace("EDIFF = 1.0E-06", "EDIFF = 0") + FORCE + FOOT)
    assert diagnose(tmp_path)["electronic"]["reason"] == "ediff_is_not_positive"


def test_later_incomplete_cycle_is_not_hidden(tmp_path):
    write_case(tmp_path, OSZ + " DAV:  1 -1.0 -1e-2 -1e-3 1 1.0\n")
    r = diagnose(tmp_path)
    assert r["electronic"]["pending_cycle"] is True
    assert r["electronic"]["status"] == "unknown"
    assert r["termination"]["status"] == "conflicting_evidence"


def test_nonsequential_steps_are_unknown(tmp_path):
    write_case(tmp_path, OSZ.replace("DAV:  2", "DAV:  3"))
    assert diagnose(tmp_path)["electronic"]["reason"] == "malformed_or_nonsequential_electronic_steps"


def test_last_incomplete_force_table_is_not_replaced_by_old_one(tmp_path):
    write_case(tmp_path, out=HEAD + FORCE + FORCE.split(" 1.000")[0])
    force = diagnose(tmp_path)["forces"]
    assert force["blocks_seen"] == 2
    assert force["status"] == "incomplete_or_malformed"
    assert force["last_block"]["max_force_eV_per_A"] is None


def test_wrong_atom_count_prevents_final_force(tmp_path):
    write_case(tmp_path, out=HEAD.replace("NIONS = 2", "NIONS = 3") + FORCE + FOOT)
    force = diagnose(tmp_path)["forces"]
    assert force["status"] == "atom_count_mismatch"
    assert force["last_block"]["max_force_eV_per_A"] is None


def test_missing_nions_leaves_force_unverified(tmp_path):
    write_case(tmp_path, out=HEAD.replace("NIONS = 2", "unknown ion count") + FORCE + FOOT)
    assert diagnose(tmp_path)["forces"]["status"] == "atom_count_unverified"


def test_fatal_markers_and_ambiguous_footer(tmp_path):
    write_case(tmp_path, out=HEAD + FORCE + " fatal error: synthetic failure\n")
    assert diagnose(tmp_path)["termination"]["status"] == "fatal_marker_observed"
    write_case(tmp_path, out=HEAD + FORCE + " fatal error: synthetic failure\n" + FOOT)
    assert diagnose(tmp_path)["termination"]["status"] == "conflicting_markers"


def test_missing_footer_cannot_distinguish_running_from_crashed(tmp_path):
    write_case(tmp_path, out=HEAD + FORCE)
    assert diagnose(tmp_path)["termination"]["status"] == "incomplete_or_running"


def test_missing_files_report_unknown_without_private_path(tmp_path):
    report = diagnose(tmp_path)
    assert report["electronic"]["status"] == "unknown"
    assert report["termination"]["status"] == "unknown"
    assert str(tmp_path) not in json.dumps(report)
    assert report["files"]["OUTCAR"]["error"] == "missing"


def test_no_terminal_newline_invalidates_snapshot(tmp_path):
    write_case(tmp_path, osz=OSZ.rstrip("\n"))
    report = diagnose(tmp_path)
    assert report["files"]["OSZICAR"]["ends_with_newline"] is False
    assert report["electronic"]["status"] == "unknown"


@pytest.mark.parametrize("bad", [b"\xff\n", b"\x00\n"])
def test_binary_or_bad_encoding_is_not_trusted(tmp_path, bad):
    write_case(tmp_path)
    with (tmp_path / "OUTCAR").open("ab") as stream:
        stream.write(bad)
    report = diagnose(tmp_path)
    assert report["termination"]["status"] == "unknown"
    assert report["forces"]["last_block"]["max_force_eV_per_A"] is None


def test_ionic_settings_do_not_apply_to_static_or_md(tmp_path):
    for ibrion, nsw in [(-1, 0), (0, 20)]:
        out = HEAD.replace("NSW = 20   IBRION = 2", f"NSW = {nsw}   IBRION = {ibrion}") + FORCE + FOOT
        write_case(tmp_path, out=out)
        assert diagnose(tmp_path)["forces"]["threshold_eV_per_A"] is None


def test_conflicting_outcar_settings_not_silently_trusted(tmp_path):
    write_case(tmp_path, out=HEAD + " EDIFF = 1e-4\n" + FORCE + FOOT)
    r = diagnose(tmp_path)
    assert r["electronic"]["reason"] == "ediff_unavailable"
    assert "EDIFF" in r["ionic"]["conflicting_settings"]


def test_outputs_are_not_modified(tmp_path):
    write_case(tmp_path)
    files = [tmp_path / "OSZICAR", tmp_path / "OUTCAR"]
    before = [(p.read_bytes(), p.stat().st_mtime_ns) for p in files]
    diagnose(tmp_path)
    assert before == [(p.read_bytes(), p.stat().st_mtime_ns) for p in files]


def test_changed_during_read_snapshot_is_marked_unstable(tmp_path, monkeypatch):
    path = tmp_path / "output"
    path.write_text("line one\n", encoding="utf-8")
    actual = os.fstat
    calls = []
    def altered(fd):
        stat = actual(fd)
        calls.append(1)
        if len(calls) == 2:
            values = list(stat)
            values[6] += 1
            return os.stat_result(values)
        return stat
    monkeypatch.setattr("vasp_research_guard.io.os.fstat", altered)
    assert scan_file(path, lambda text, line: None)["stable_during_read"] is False


def test_cli_json_and_exit_codes(tmp_path):
    write_case(tmp_path)
    command = [sys.executable, "-m", "vasp_research_guard", str(tmp_path)]
    result = subprocess.run(command, capture_output=True, text=True, check=False)
    assert result.returncode == 0
    assert json.loads(result.stdout)["schema_version"] == "1.0"
    assert str(tmp_path) not in result.stdout
    result = subprocess.run(command + ["--fail-on-issues"], capture_output=True, text=True, check=False)
    assert result.returncode == 1
    result = subprocess.run(command + ["--ediff", "nan"], capture_output=True, text=True, check=False)
    assert result.returncode == 2


def test_explicit_loose_force_threshold(tmp_path):
    write_case(tmp_path)
    r = diagnose(tmp_path, force_threshold=0.1)
    assert r["forces"]["all_atom_max_below_threshold"] is True
    assert r["forces"]["threshold_source"] == "user"
    assert not r["issues"]


def test_snapshot_hashes_cover_exact_file_bytes(tmp_path):
    import hashlib
    write_case(tmp_path)
    report = diagnose(tmp_path)
    for name in ("OSZICAR", "OUTCAR"):
        data = (tmp_path / name).read_bytes()
        assert report["files"][name]["size_bytes"] == len(data)
        assert report["files"][name]["sha256"] == hashlib.sha256(data).hexdigest()


def test_cli_main_with_overrides_and_issue_exit(tmp_path, capsys):
    from vasp_research_guard.cli import main
    write_case(tmp_path)
    assert main([str(tmp_path), "--ediff", "1e-6", "--nelm", "4",
                 "--force-threshold", "0.1", "--fail-on-issues"]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["electronic"]["ediff_source"] == "user"
    assert result["forces"]["all_atom_max_below_threshold"] is True
    assert main([str(tmp_path), "--fail-on-issues"]) == 1


@pytest.mark.parametrize("option,value", [
    ("--ediff", "0"), ("--ediff", "not-a-number"),
    ("--nelm", "0"), ("--nelm", "one"), ("--force-threshold", "inf")
])
def test_cli_rejects_invalid_thresholds(tmp_path, option, value):
    from vasp_research_guard.cli import main
    with pytest.raises(SystemExit) as caught:
        main([str(tmp_path), option, value])
    assert caught.value.code == 2


def test_cli_rejects_missing_directory(tmp_path):
    from vasp_research_guard.cli import main
    with pytest.raises(SystemExit) as caught:
        main([str(tmp_path / "does-not-exist")])
    assert caught.value.code == 2


@pytest.mark.parametrize("token", ["1_0e-9", "1e-0_9", "1e2_0"])
def test_python_only_numeric_tokens_do_not_prove_electronic_convergence(tmp_path, token):
    corrupt = OSZ.replace("-2.0E-07", token)
    write_case(tmp_path, osz=corrupt)
    report = diagnose(tmp_path)
    assert report["electronic"]["status"] == "unknown"
    assert "electronic_criteria_not_established" in report["issues"]


@pytest.mark.parametrize("record", [
    " X: 1 -10.0 1e-2 1e-3 10 0.1\n",
    " X: missing iteration and values\n",
    " UNSUPPORTED: 1 -10.0 1e-2 1e-3 10 0.1\n",
])
def test_unknown_electronic_algorithm_after_complete_cycle(tmp_path, record):
    write_case(tmp_path, osz=OSZ + record)
    report = diagnose(tmp_path)
    assert report["electronic"]["pending_cycle"] is True
    assert report["electronic"]["status"] == "unknown"
    assert report["termination"]["status"] == "conflicting_evidence"


@pytest.mark.parametrize("second", ["1e-4", "", "1_0e-6"])
def test_same_line_conflicting_or_missing_ediff_is_not_trusted(tmp_path, second):
    out = HEAD.replace("EDIFF = 1.0E-06", f"EDIFF = 1.0E-06; EDIFF = {second}")
    write_case(tmp_path, out=out + FORCE + FOOT)
    report = diagnose(tmp_path)
    assert "EDIFF" in report["ionic"]["conflicting_settings"]
    assert report["electronic"]["status"] == "unknown"
    assert "conflicting_outcar_settings" in report["issues"]


def test_malformed_force_token_is_not_accepted_as_number(tmp_path):
    out = HEAD + FORCE.replace("0.030", "0.0_30") + FOOT
    write_case(tmp_path, out=out)
    report = diagnose(tmp_path)
    assert report["forces"]["status"] == "incomplete_or_malformed"
    assert report["forces"]["last_block"]["max_force_eV_per_A"] is None
