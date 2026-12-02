import os
import sys

import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "examples", "churn"))
from run_example import FORKS, compute  # noqa: E402

BASE = {k: v["options"][0] for k, v in FORKS.items()}


def ev(rows):
    return pd.DataFrame(rows, columns=["cid", "date"]).assign(date=lambda d: pd.to_datetime(d.date))


def test_churn_date_exactly_on_first_of_month_counts():
    # last activity 2024-08-02 + 60 days = 2024-10-01: churns in October, and is in the denominator
    out = compute(ev([(1, "2024-07-01"), (1, "2024-08-02")]), BASE)
    assert (out["numerator"], out["denominator"]) == (1, 1)


def test_gap_of_exactly_T_is_not_churn():
    # 60-day gap spanning Oct 1, then active again: never churned
    out = compute(ev([(1, "2024-08-15"), (1, "2024-10-14"), (1, "2024-11-01")]), BASE)
    assert (out["numerator"], out["denominator"]) == (0, 1)


def test_activity_on_first_of_month_keeps_customer_active():
    out = compute(ev([(1, "2024-09-20"), (1, "2024-10-01"), (1, "2024-10-20"), (1, "2024-11-30")]), BASE)
    assert (out["numerator"], out["denominator"]) == (0, 1)


def test_last_activity_assignment_excludes_customers_already_churned():
    # last activity 2024-09-20, never returns: under "last_activity" they churned in September,
    # so they are not in October's risk set; under "inactivity_reached" they churn in November
    e = ev([(1, "2024-09-01"), (1, "2024-09-20")])
    assert (compute(e, dict(BASE, churn_date="last_activity"))["denominator"]) == 0
    out = compute(e, BASE)
    assert (out["numerator"], out["denominator"]) == (0, 1)
    # last activity in October, never returns: October churner under "last_activity"
    e2 = ev([(1, "2024-09-25"), (1, "2024-10-10")])
    out2 = compute(e2, dict(BASE, churn_date="last_activity"))
    assert (out2["numerator"], out2["denominator"]) == (1, 1)
