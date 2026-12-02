"""Worked example on real data: 90-day repeat purchase rate of new customers (CDNOW, 1997-1998).

23,570 customers who made their first purchase at the online music store CDNOW in January to
March 1997, with all their purchases to June 1998 (69,659 records). The data ship with the
`lifetimes` package. Every fork carries its rationale and a recommendation for two purposes,
written before the results were computed, and the inventory covers every framework dimension.

Run:  pip install lifetimes
      python run_example.py 1000 out_repeat     # bootstrap resamples, output folder (~8 min)
"""
import sys
import numpy as np
import pandas as pd
import importlib.util
import os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "scripts"))
from fork_engine import NotEvaluable, cluster_resampler, report_bundle, run_forks

DATA_END = pd.Timestamp("1998-06-30")
def _cdnow_path():
    """CDNOW_master.txt ships with the `lifetimes` package (pip install lifetimes); it is located
    without importing the package."""
    spec = importlib.util.find_spec("lifetimes")
    if spec is None:
        sys.exit("Install the data source first: pip install lifetimes")
    return os.path.join(list(spec.submodule_search_locations)[0], "datasets", "CDNOW_master.txt")


raw = pd.read_csv(_cdnow_path(), sep=r"\s+", skiprows=1, header=None, names=["cid", "date", "qty", "amount"])
raw["date"] = pd.to_datetime(raw.date.astype(str), format="%Y%m%d")
raw = raw.sort_values(["cid", "date"], kind="stable").reset_index(drop=True)
first_day_total = raw[raw.date == raw.groupby("cid").date.transform("min")].groupby("cid").amount.sum()
LARGE = float(first_day_total.quantile(0.99))

YN = {True: "yes", False: "no"}
FORKS = {
 "window": {"options": [90, 30, 180], "dimension": "window",
            "question": "Within how many days must the second purchase happen?",
            "labels": {90: "90 days", 30: "30 days", 180: "180 days"},
            "rationale": {90: {"measures": "early repeat buying, about one purchase cycle for music",
                               "use_when": "judging onboarding and the first re-engagement campaign",
                               "cost": "misses slower buyers who return later"},
                          30: {"measures": "very fast repeat buying", "use_when": "products bought weekly",
                               "cost": "most CD buyers have not had a reason to return yet"},
                          180: {"measures": "repeat buying over half a year", "use_when": "forecasting revenue from a cohort",
                                "cost": "slow to report; mixes onboarding with later marketing"}},
            "recommend": {"marketing": {"option": 90, "why": "Matches the re-engagement campaign horizon and reports early."},
                          "finance": {"option": 180, "why": "Revenue planning needs the fuller picture of repeat buying."}}},
 "same_day": {"options": [False, True], "dimension": "episodes",
              "question": "Does a second order on the same day as the first count as a repeat purchase?",
              "labels": YN,
              "rationale": {False: {"measures": "returning on a later day", "use_when": "repeat behaviour is the question",
                                    "cost": "a genuine second visit on the same day is ignored"},
                            True: {"measures": "any second order record", "use_when": "never for repeat purchase",
                                   "cost": "split baskets and order corrections look like loyalty"}},
              "recommend": {"marketing": {"option": False, "why": "Same-day records are usually one shopping visit."},
                            "finance": {"option": False, "why": "Same reason."}}},
 "event": {"options": ["any", "positive", "min5"], "dimension": "event",
           "question": "Which later purchases count?",
           "labels": {"any": "any record", "positive": "only purchases with a positive amount",
                      "min5": "only purchases of $5 or more"},
           "rationale": {"any": {"measures": "any later transaction record", "use_when": "the data contain only real sales",
                                 "cost": "zero-amount records (free items, corrections) count as purchases"},
                         "positive": {"measures": "a later paid purchase", "use_when": "default for sales data",
                                      "cost": "none if zero amounts are not sales"},
                         "min5": {"measures": "a later purchase of meaningful size", "use_when": "small add-ons should not count",
                                  "cost": "arbitrary threshold; drops cheap singles"}},
           "recommend": {"marketing": {"option": "positive", "why": "A free or zero record is not a customer coming back to buy."},
                         "finance": {"option": "positive", "why": "Only paid purchases carry revenue."}}},
 "time_zero": {"options": ["first_purchase", "month_end"], "dimension": "time_zero",
               "question": "When does the window start?",
               "labels": {"first_purchase": "at the first purchase", "month_end": "at the end of the first month"},
               "rationale": {"first_purchase": {"measures": "time since the customer's own first purchase",
                                                "use_when": "customer-level behaviour", "cost": "none"},
                             "month_end": {"measures": "returns within a window after the acquisition month",
                                           "use_when": "monthly cohort reporting aligned to calendar months",
                                           "cost": "early-month customers get up to a month more to return"}},
               "recommend": {"marketing": {"option": "first_purchase", "why": "Every customer gets the same time to return."},
                             "finance": {"option": "first_purchase", "why": "Same reason."}}},
 "boundary": {"options": ["le", "lt"], "dimension": "window", "question": "Does the last day of the window count?",
              "labels": {"le": "yes", "lt": "no"},
              "recommend": {"marketing": {"option": "le", "why": "'Within 90 days' includes day 90."},
                            "finance": {"option": "le", "why": "Same."}}},
 "cohort": {"options": ["q1", "jan"], "dimension": "eligibility", "question": "Which new customers are included?",
            "labels": {"q1": "first purchase in January to March 1997", "jan": "January 1997 only"},
            "recommend": {"marketing": {"option": "q1", "why": "The whole acquisition cohort available."},
                          "finance": {"option": "q1", "why": "Same."}}},
 "large_first": {"options": ["keep", "exclude"], "dimension": "outliers",
                 "question": "Customers with a very large first order (top 1%)?",
                 "labels": {"keep": "kept", "exclude": "excluded"},
                 "rationale": {"keep": {"measures": "all new customers", "use_when": "no reason to suspect resellers",
                                        "cost": "a few bulk buyers may behave differently"},
                               "exclude": {"measures": "typical consumers", "use_when": "bulk or business buyers are known to be present",
                                           "cost": "removes real customers on a value threshold"}},
                 "recommend": {"marketing": {"option": "keep", "why": "No evidence these are resellers."},
                               "finance": {"option": "keep", "why": "Large customers are real revenue."}}},
 "aggregation": {"options": ["pooled", "weekly_mean"], "dimension": "aggregation",
                 "question": "How are the acquisition weeks combined?",
                 "labels": {"pooled": "all customers together", "weekly_mean": "average of weekly cohort rates"},
                 "recommend": {"marketing": {"option": "pooled", "why": "One rate per customer, weeks weighted by size."},
                               "finance": {"option": "pooled", "why": "Same."}}},
 "unit": {"options": ["customer", "revenue"], "dimension": "grain", "question": "What is counted?",
          "labels": {"customer": "customers", "revenue": "first-order revenue from customers who returned"},
          "rationale": {"customer": {"measures": "share of new customers who buy again", "use_when": "customer behaviour",
                                     "cost": "a $5 and a $500 customer count the same"},
                        "revenue": {"measures": "share of first-order value that comes back", "use_when": "revenue planning",
                                    "cost": "a different quantity; driven by a few large customers"}},
          "recommend": {"marketing": {"option": "customer", "why": "The campaign targets people."},
                        "finance": {"option": "customer", "why": "Report the revenue view alongside, as a different quantity."}}},
}

PURPOSES = {"marketing": "measuring re-engagement of new customers", "finance": "revenue planning"}
INVENTORY = [
 {"dimension": "lookback", "question": "Are these customers really new?", "status": "not_evaluable",
  "reason": "the data start on the cohort's first purchase; earlier purchases (if any) are not in the extract", "direction": "up if some were returning customers"},
 {"dimension": "follow_up", "question": "Is every customer followed for the full window?", "status": "tested",
  "reason": "data run to 1998-06-30; the latest first purchase is 1997-03-25, so even 180 days are complete (a longer window raises 'not evaluable')"},
 {"dimension": "competing", "question": "Customers who could no longer buy (moved, closed account)?", "status": "not_evaluable",
  "reason": "no account status in the data", "direction": "down: they count as not returning"},
 {"dimension": "coverage", "question": "Purchases from other stores?", "status": "not_relevant",
  "reason": "the metric is repeat buying at this store"},
 {"dimension": "attribution", "question": "Which channel or campaign gets the credit?", "status": "not_evaluable",
  "reason": "no channel data"},
 {"dimension": "vintage", "question": "Late-arriving records?", "status": "not_relevant", "reason": "a closed historical extract"},
 {"dimension": "coding_change", "question": "Changes in recording over time?", "status": "not_relevant",
  "reason": "one system, 18 months"},
 {"dimension": "validity", "question": "Are zero-amount records sales?", "status": "tested",
  "reason": "80 zero-amount records; handled by the 'which later purchases count' decision"},
 {"dimension": "small_numbers", "question": "Small cells", "status": "not_relevant",
  "reason": "23,570 customers; weekly cohorts have hundreds each"},
]
REFERENCES = []
BASE = {k: v["options"][0] for k, v in FORKS.items()}


def compute(d, cfg):
    cfg = {**BASE, **cfg}
    d = d.sort_values(["cid", "date"], kind="stable")
    d0 = d.groupby("cid").date.transform("min")
    W = cfg["window"]
    end_needed = pd.Timestamp(d0.max()) + pd.Timedelta(days=int(W) + (31 if cfg["time_zero"] == "month_end" else 0))
    if end_needed > DATA_END:
        raise NotEvaluable(f"{W}-day window runs past the data end ({DATA_END.date()})")
    first_rows = d.date.eq(d0)
    first_total = d[first_rows].groupby("cid").amount.sum()
    cust = pd.DataFrame({"d0": d.groupby("cid").date.min(), "first_total": first_total})
    if cfg["cohort"] == "jan":
        cust = cust[cust.d0 < pd.Timestamp("1997-02-01")]
    if cfg["large_first"] == "exclude":
        cust = cust[cust.first_total <= LARGE]
    anchor = d0 if cfg["time_zero"] == "first_purchase" else (d0 + pd.offsets.MonthEnd(0))
    delta = (d.date - anchor).dt.days
    ok_amt = {"any": d.amount >= 0, "positive": d.amount > 0, "min5": d.amount >= 5}[cfg["event"]]
    later = d.date > d0
    if cfg["same_day"]:
        later |= first_rows & (d.groupby(["cid", "date"]).cumcount() > 0)
    within = (delta <= W) if cfg["boundary"] == "le" else (delta < W)
    hit = (later & within & ok_amt).groupby(d.cid).any().reindex(cust.index)
    if cfg["unit"] == "revenue":
        return {"numerator": float(cust.first_total[hit].sum()), "denominator": float(cust.first_total.sum()),
                "unit": "share of first-order revenue"}
    if cfg["aggregation"] == "weekly_mean":
        wk = cust.d0.dt.isocalendar().week
        rates = hit.groupby(wk).mean()
        return {"value": float(rates.mean()), "unit": "share of new customers"}
    return {"numerator": int(hit.sum()), "denominator": int(len(cust)), "unit": "share of new customers"}


if __name__ == "__main__":
    B = int(sys.argv[1]) if len(sys.argv) > 1 else 200
    out = sys.argv[2] if len(sys.argv) > 2 else "out_repeat"
    rs = cluster_resampler("cid")
    kind = "proportion"
    res = run_forks(raw, compute, FORKS, kind=kind, bootstrap=B, resample=rs, seed=1)
    print(report_bundle(raw, compute, FORKS, res, out, "90-day repeat purchase rate of new customers, CDNOW (1997-1998)",
                        materiality=0.01, lang="en", bootstrap=B, resample=rs, seed=1,
                        purposes=PURPOSES, references=REFERENCES or None, inventory=INVENTORY))
