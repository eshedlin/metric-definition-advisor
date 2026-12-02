"""Smoke tests: every example runs end to end and reports the expected structure."""
import os
import subprocess
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def run(*args):
    out = subprocess.run([sys.executable, *args], capture_output=True, text=True, cwd=ROOT, timeout=600)
    assert out.returncode == 0, out.stderr
    return out.stdout


@pytest.mark.parametrize("script", ["examples/incidence/run_example.py", "examples/churn/run_example.py"])
def test_engine_examples_run(script):
    out = run(script)
    assert "## Results" in out and "BASELINE" in out and "## Forks ranked" in out


def test_incidence_known_mechanisms():
    out = run("examples/incidence/run_example.py")
    base = next(l for l in out.splitlines() if l.startswith("| BASELINE"))
    no_wash = next(l for l in out.splitlines() if l.startswith("| washout_years = 0"))
    assert float(no_wash.split("|")[2]) > 2 * float(base.split("|")[2])   # no washout inflates incidence


def test_churn_threshold_monotone():
    out = run("examples/churn/run_example.py")
    rate = {t: float(next(l for l in out.splitlines() if l.startswith(f"| threshold_days = {t}")).split("|")[2]
                     .strip().rstrip("%")) for t in (30, 90)}
    assert rate[30] > rate[90]


def test_readmission_example_runs(tmp_path):
    csv = tmp_path / "adm.csv"
    run("examples/readmission/make_synthetic_admissions.py", "--patients", "500", "--out", str(csv))
    out = run("examples/readmission/readmission_sensitivity.py", str(csv), "--status-col", "discharge_status",
              "--planned-col", "planned", "--death-col", "death_date")
    assert "BASELINE" in out and "unit = patient" in out and "unit differs from baseline" in out
    assert "| post_discharge_death = exclude |" in out


@pytest.mark.parametrize("script", ["examples/incidence/run_example.py", "examples/churn/run_example.py"])
def test_examples_follow_the_complete_pattern(script, tmp_path):
    """Every example has rationale, recommendations and an inventory: no warnings, no missing rationale."""
    out = run(script, "--report", str(tmp_path))
    assert "'warnings': []" in out
    md = open(tmp_path / "report.md", encoding="utf-8").read()
    assert "Missing: no rationale" not in md and "differs from the reference in" in md


def test_diabetes_example_metadata_is_valid():
    """The data are not shipped; check the rationale and inventory the example uses."""
    import importlib.util
    sys.path.insert(0, os.path.join(ROOT, "scripts"))
    spec = importlib.util.spec_from_file_location(
        "diabetes_rationale", os.path.join(ROOT, "examples", "diabetes_readmission", "rationale.py"))
    rationale = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(rationale)
    from fork_engine import CROSS_CUTTING, DIMENSIONS, STATUS
    assert set(rationale.PURPOSES) == {"burden", "quality", "risk"}
    for it in rationale.INVENTORY:
        assert it["status"] in STATUS and it["dimension"] in {**DIMENSIONS, **CROSS_CUTTING}
    for fork, r in rationale.R.items():
        for k, v in r.get("recommend", {}).items():
            assert k in rationale.PURPOSES, (fork, k)
