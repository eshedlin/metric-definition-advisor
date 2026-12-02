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


def test_incidence_flags_unit_change():
    assert "unit differs from baseline" in run("examples/incidence/run_example.py")


def test_readmission_example_runs(tmp_path):
    csv = tmp_path / "adm.csv"
    run("examples/readmission/make_synthetic_admissions.py", "--patients", "500", "--out", str(csv))
    out = run("examples/readmission/readmission_sensitivity.py", str(csv), "--status-col", "discharge_status",
              "--planned-col", "planned", "--death-col", "death_date")
    assert "BASELINE" in out and "flip unit" in out
