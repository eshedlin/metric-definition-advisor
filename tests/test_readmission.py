"""Hand-computed known answers for the readmission example (see comments for the arithmetic)."""
import pandas as pd
import pytest

import subprocess
import sys

from readmission_sensitivity import FORKS, clean, compute, parse_flag

D = pd.Timestamp


def frame(rows):
    df = pd.DataFrame(rows, columns=["pid", "adm", "dis", "status", "planned", "dod"])
    for c in ("adm", "dis", "dod"):
        df[c] = pd.to_datetime(df[c])
    df["died"] = df.status.eq("died")
    df["transfer"] = df.status.eq("transfer")
    df["ama"] = df.status.eq("ama")
    df["planned"] = df.planned.astype(bool)
    return clean(df)


def toy():
    rows = [
        # pid, adm, dis, status, planned, dod
        (1, "2024-01-01", "2024-01-05", "home", 0, None),       # A: readmitted by B on day 15
        (1, "2024-01-20", "2024-01-22", "home", 0, None),       # B
        (2, "2024-02-01", "2024-02-03", "transfer", 0, None),   # C -> D same day (transfer)
        (2, "2024-02-03", "2024-02-10", "home", 0, None),       # D
        (3, "2024-03-01", "2024-03-04", "died", 0, "2024-03-04"),  # E in-hospital death
        (4, "2024-12-20", "2024-12-22", "home", 0, None),       # F incomplete follow-up
        (5, "2024-04-01", "2024-04-05", "home", 0, "2024-04-15"),  # G dies day 10, not readmitted
        (6, "2024-05-01", "2024-05-03", "home", 0, None),       # H readmitted on exactly day 30 ...
        (6, "2024-06-02", "2024-06-04", "home", 1, None),       # I ... by a planned stay
    ]
    return frame(rows)


BASE = {k: v["options"][0] for k, v in FORKS.items()}


def run(data=None, **over):
    out = compute(toy() if data is None else data, dict(BASE, **over), 30, "2024-12-31", 1, True)
    return out["numerator"], out["denominator"]


@pytest.mark.parametrize("over, expected", [
    ({}, (2, 6)),                                   # indices A,B,CD,G,H,I; readmitted A,H
    ({"boundary": "lt"}, (1, 6)),                   # H's day-30 return no longer counts
    ({"chain_transfers": False}, (3, 7)),           # C counted as readmitted by D on day 0
    ({"exclude_inhosp_death": False}, (2, 7)),      # E enters denominator
    ({"post_discharge_death": "exclude"}, (2, 5)),  # G removed: 2/6 -> 2/5 = r/(1-p)
    ({"censor_end": False}, (2, 7)),                # F enters with incomplete follow-up
    ({"readmit_type": "unplanned"}, (1, 6)),        # I is planned
    ({"readmit_can_be_index": False}, (2, 4)),      # B and I are readmissions, not indices
    ({"unit": "patient"}, (2, 4)),                  # patients 1,2,5,6; readmitted 1,6
    ({"anchor": "admission"}, (1, 6)),              # H->I is 32 days from H's admission
])
def test_known_answers(over, expected):
    assert run(**over) == expected


def test_planned_column_with_blanks_is_parsed():
    # a blank cell makes pandas read floats ("1.0"); flags must still parse
    col = pd.read_csv(__import__("io").StringIO("id,planned\n1,0\n2,1\n3,\n4,1\n"))["planned"]
    assert parse_flag(col).tolist() == [False, True, False, True]
    assert parse_flag(pd.Series(["yes", "no", None, "TRUE"])).tolist() == [True, False, False, True]


def test_same_day_return_counts_under_both_anchors():
    rows = [(1, "2024-01-01", "2024-01-05", "home", 0, None),
            (1, "2024-01-05", "2024-01-07", "home", 0, None)]
    d = frame(rows)
    assert run(d) == (1, 2)
    assert run(d, anchor="admission") == (1, 2)


def test_nested_and_overlapping_stays_are_merged():
    nested = frame([(1, "2024-01-01", "2024-01-30", "home", 0, None),
                    (1, "2024-01-05", "2024-01-10", "home", 0, None)])
    assert run(nested) == (0, 1)
    assert run(nested, readmit_can_be_index=False) == (0, 1)
    overlap = frame([(1, "2024-01-01", "2024-01-10", "transfer", 0, None),
                     (1, "2024-01-09", "2024-01-15", "home", 0, None)])
    assert run(overlap) == (0, 1)
    assert run(overlap, chain_transfers=False) == (0, 1)   # overlap is merged regardless of chaining


def test_post_discharge_death_respects_boundary():
    d = frame([(1, "2024-01-01", "2024-01-05", "home", 0, "2024-02-04")])   # death on day 30
    assert run(d, post_discharge_death="exclude") == (0, 0)
    assert run(d, post_discharge_death="exclude", boundary="lt") == (0, 1)


ROOT = __import__("os").path.dirname(__import__("os").path.dirname(__import__("os").path.abspath(__file__)))
SCRIPT = __import__("os").path.join(ROOT, "examples", "readmission", "readmission_sensitivity.py")


def cli(*args):
    return subprocess.run([sys.executable, SCRIPT, *args], capture_output=True, text=True, timeout=120)


@pytest.mark.parametrize("extra, msg", [
    (["--set", "readmit_type"], "FORK=VALUE"),
    (["--set", "boundary=maybe"], "Invalid value"),
    (["--grid", "nope"], "Unknown or unavailable"),
    (["--set", "readmit_type=unplanned"], "Cannot set readmit_type"),
])
def test_cli_validation(tmp_path, extra, msg):
    f = tmp_path / "a.csv"
    f.write_text("patient_id,admit_date,discharge_date\n1,2024-01-01,2024-01-03\n1,2024-01-10,2024-01-12\n")
    r = cli(str(f), *extra)
    assert r.returncode != 0 and msg in r.stderr


# ---- regression tests: episode construction, boundaries, CLI ------------------------------

def test_nested_stay_does_not_break_transfer_chain_or_status():
    d = frame([(1, "2024-01-01", "2024-01-10", "transfer", 0, None),
               (1, "2024-01-03", "2024-01-05", "home", 0, None),
               (1, "2024-01-10", "2024-01-15", "home", 0, None)])
    assert run(d) == (0, 1)                     # one episode: nested stay + chained transfer
    ama = frame([(1, "2024-01-01", "2024-01-10", "home", 0, None),
                 (1, "2024-01-03", "2024-01-05", "ama", 0, None)])
    assert run(ama, exclude_ama=True) == (0, 1)  # episode discharged home, not AMA


def test_inhospital_death_not_counted_as_post_discharge_death():
    d = frame([(1, "2024-01-01", "2024-01-05", "died", 0, "2024-01-05"),
               (2, "2024-01-01", "2024-01-05", "home", 0, None)])
    out = compute(d, dict(BASE, exclude_inhosp_death=False, post_discharge_death="exclude"),
                  30, "2024-12-31", 1, True)
    assert (out["denominator"], out["excl_post_discharge_death"]) == (2, 0)


def test_censoring_respects_lt_boundary():
    # discharge 2024-12-02; data end 2024-12-31 is day 29 = last day of a "< 30" window
    d = frame([(1, "2024-11-30", "2024-12-02", "home", 0, None)])
    assert run(d, boundary="lt") == (0, 1)
    assert run(d) == (0, 0)                      # "<= 30" needs day 30 = 2025-01-01


def test_compute_tolerates_missing_forks():
    out = compute(toy(), {"boundary": "le"}, 30, "2024-12-31", 1, True)
    assert (out["numerator"], out["denominator"]) == (2, 6)


MIN_CSV = ("patient_id,admit_date,discharge_date,discharge_status,planned,death_date\n"
           "1,2024-01-01,2024-01-05,home,0,\n1,2024-01-06,2024-01-08,home,1,\n"
           "2,2024-02-01,2024-02-03,died,0,2024-02-03\n3,2024-03-01,2024-03-02,home,0,2024-03-20\n"
           "4,2024-06-01,2024-06-03,home,0,\n")


@pytest.mark.parametrize("opts", [
    [],
    ["--status-col", "discharge_status"],
    ["--planned-col", "planned"],
    ["--death-col", "death_date"],
    ["--status-col", "discharge_status", "--death-col", "death_date"],
    ["--planned-col", "planned", "--death-col", "death_date"],
])
def test_cli_runs_with_any_subset_of_optional_columns(tmp_path, opts):
    f = tmp_path / "a.csv"
    f.write_text(MIN_CSV)
    r = cli(str(f), "--data-end", "2024-12-31", *opts)
    assert r.returncode == 0, r.stderr
    assert "BASELINE" in r.stdout


def test_cli_without_status_does_not_chain_next_day_returns(tmp_path):
    f = tmp_path / "a.csv"
    f.write_text(MIN_CSV)
    r = cli(str(f), "--data-end", "2024-12-31")
    base = next(l for l in r.stdout.splitlines() if l.startswith("| BASELINE"))
    assert base.split("|")[4].strip() == "1"      # patient 1's day-1 return is a readmission
    assert "chain_transfers: no status column" in r.stdout


def test_cli_data_end_dayfirst_and_bad_value(tmp_path):
    f = tmp_path / "a.csv"
    f.write_text(MIN_CSV)
    r = cli(str(f), "--data-end", "31/12/2024", "--dayfirst")
    assert r.returncode == 0 and "Data end used for censoring: 2024-12-31" in r.stdout
    bad = cli(str(f), "--data-end", "garbage")
    assert bad.returncode != 0 and "Cannot parse --data-end" in bad.stderr


def test_dayfirst_flag_does_not_corrupt_iso_dates(tmp_path):
    f = tmp_path / "a.csv"
    f.write_text("patient_id,admit_date,discharge_date\n1,2024-01-08,2024-01-09\n1,2024-01-20,2024-01-25\n")
    r = cli(str(f), "--dayfirst", "--data-end", "2024-12-31")
    assert r.returncode == 0 and "last_discharge: 2024-01-25" in r.stdout


def test_missing_patient_id_rows_are_dropped_and_reported(tmp_path):
    f = tmp_path / "a.csv"
    f.write_text("patient_id,admit_date,discharge_date\n,2024-01-01,2024-01-02\n,2024-01-10,2024-01-11\n"
                 "1,2024-02-01,2024-02-03\n1,2024-02-10,2024-02-12\n2,2024-03-01,2024-03-02\n")
    r = cli(str(f), "--data-end", "2024-12-31", "--bootstrap", "5")
    assert r.returncode == 0, r.stderr
    assert "missing_patient_id: 2" in r.stdout
    base = next(l for l in r.stdout.splitlines() if l.startswith("| BASELINE"))
    assert base.split("|")[4].strip() == "1" and base.split("|")[5].strip() == "3"


def test_transfer_gap_counts_calendar_days_with_times_of_day():
    df = pd.DataFrame({"pid": [1, 1], "adm": pd.to_datetime(["2024-01-01 09:00", "2024-01-07 01:00"]),
                       "dis": pd.to_datetime(["2024-01-05 23:00", "2024-01-09 10:00"]),
                       "status": ["transfer", "home"], "planned": [False, False], "dod": [pd.NaT, pd.NaT]})
    df["died"] = False
    df["transfer"] = df.status.eq("transfer")
    df["ama"] = False
    d = clean(df)
    # calendar gap 01-05 -> 01-07 is 2 days: not chained with a 1-day transfer gap
    out = compute(d, BASE, 30, "2024-12-31", 1, True)
    assert (out["numerator"], out["denominator"]) == (1, 2)
