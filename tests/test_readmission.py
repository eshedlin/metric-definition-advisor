"""Hand-computed known answers for the readmission example (see comments for the arithmetic)."""
import pandas as pd
import pytest

from readmission_sensitivity import FORKS, clean, compute

D = pd.Timestamp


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
    df = pd.DataFrame(rows, columns=["pid", "adm", "dis", "status", "planned", "dod"])
    for c in ("adm", "dis", "dod"):
        df[c] = pd.to_datetime(df[c])
    df["died"] = df.status.eq("died")
    df["transfer"] = df.status.eq("transfer")
    df["ama"] = df.status.eq("ama")
    df["planned"] = df.planned.astype(bool)
    return clean(df)


BASE = {k: v[0] for k, v in FORKS.items()}


def run(**over):
    num, den, _, _ = compute(toy(), dict(BASE, **over), 30, "2024-12-31", 1, True)
    return num, den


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
