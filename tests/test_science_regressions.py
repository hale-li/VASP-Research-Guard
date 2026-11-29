"""Additional adversarial, synthetic cases found in the scientific audit."""

import math

import pytest

from vasp_research_guard.diagnostics import diagnose
from vasp_research_guard.oszicar import OszicarParser
from vasp_research_guard.outcar import OutcarParser


@pytest.mark.parametrize("summary", [
    " 1 F= -1.0\n",
    " 1 F= nan E0= -1.0\n",
    " 1 F= -1.0 E0= -.302333-128\n",
    " 1 F= -1.0 E0=\n",
    " 1 F= -1.0 E0= -1.0 d E = -.302333-128\n",
    " 1 F= -1.0 E0= -1.0 d E =\n",
])
def test_incomplete_or_malformed_ionic_summary_cannot_validate_scf(summary):
    parser = OszicarParser()
    for no, line in enumerate((" DAV: 1 -1.0 1e-8 1e-8 1 0.1\n", summary), 1):
        parser.consume(line, no)
    assert parser.result(1e-6, 10)["status"] == "unknown"


def test_unknown_algorithm_invalidates_cycle():
    parser = OszicarParser()
    lines = (" DAV: 1 -1.0 1e-8 1e-8 1 0.1",
             " XYZ: 2 -1.0 1e-8 1e-8 1 0.1", " 1 F= -1 E0= -1")
    for n, line in enumerate(lines, 1):
        parser.consume(line, n)
    assert parser.result(1e-6, 10)["status"] == "unknown"


@pytest.mark.parametrize("force", ["nan", "inf", "1.0e999"])
def test_nonfinite_force_is_never_reported(force):
    parser = OutcarParser()
    for n, line in enumerate(("NIONS = 1", "POSITION TOTAL-FORCE",
                              "------", f"0 0 0 {force} 0 0", "------"), 1):
        parser.consume(line, n)
    result = parser.result()["forces"]
    assert result["status"] == "incomplete_or_malformed"
    assert result["last_block"]["max_force_eV_per_A"] is None


@pytest.mark.parametrize("key,value", [
    ("ediff", -1.0), ("ediff", math.nan), ("ediff", math.inf),
    ("nelm", 0), ("nelm", 2.5), ("force_threshold", -1.0),
])
def test_library_api_rejects_invalid_overrides(tmp_path, key, value):
    with pytest.raises(ValueError):
        diagnose(tmp_path, **{key: value})


def test_new_activity_after_footer_invalidates_normal_marker():
    parser = OutcarParser()
    for n, line in enumerate(("General timing and accounting informations for this job:",
                               "POSITION TOTAL-FORCE", "------",
                               "0 0 0 0 0 0", "------"), 1):
        parser.consume(line, n)
    assert parser.result()["termination"]["status"] == "conflicting_evidence"


@pytest.mark.parametrize("bad", ["nan", "1.0e-6garbage", "****", "1.0e999"])
def test_invalid_latest_ediff_does_not_preserve_old_setting(bad):
    parser = OutcarParser()
    parser.consume("EDIFF = 1e-6", 1)
    parser.consume("EDIFF = " + bad, 2)
    result = parser.result()
    assert "EDIFF" in result["conflicting_settings"]


def test_fractional_integer_setting_is_not_trusted():
    parser = OutcarParser()
    parser.consume("NELM = 4", 1)
    parser.consume("NELM = 4.5", 2)
    assert "NELM" in parser.result()["conflicting_settings"]
