#!/usr/bin/env python3
"""
Readmission definition sensitivity analysis (worked example built on fork_engine).

Computes an N-day readmission rate under a baseline definition, then flips one
definitional fork at a time and reports estimate, numerator, denominator, CI and the
change vs baseline. Optional full grid over selected forks and a cluster bootstrap by
patient (recommended: admissions of the same patient are correlated).

Input: one row per hospital stay (CSV or Parquet; Parquet needs pyarrow).
Required columns (names mappable via arguments):
    patient_id, admit_date, discharge_date
Optional columns:
    discharge_status  values mapped with --died-values / --transfer-values / --ama-values
    planned           1/0, True/False, yes/no: the stay was planned
    death_date        date of death (any place), for post-discharge deaths

Example:
    python readmission_sensitivity.py admissions.csv \
        --patient-col id --admit-col adm_dt --discharge-col dis_dt \
        --status-col dis_type --died-values died --transfer-values transfer \
        --planned-col elective --death-col dod --window 30 --bootstrap 200 --out results

Runtime: one definition takes about 2 s per 100,000 patients (pure Python loop), so the
bootstrap costs roughly B x scenarios x that. Progress is printed to stderr. For large files,
explore with a small B or a random subsample of patients first.

Definitions used throughout:
- Overlapping or nested stays of the same patient are always merged into one episode
  (they cannot be readmissions of each other). Transfers (index flagged 'transfer' and
  the next stay starting within --transfer-gap-days) are merged only if chain_transfers.
- A later episode j is a readmission of index i when it starts on or after i's discharge
  and (j's admission - i's anchor) is within the window under the boundary rule.
"""
import argparse
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "scripts"))
from fork_engine import NotEvaluable, cluster_resampler, rank_markdown, report_bundle, run_forks, to_markdown  # noqa: E402

YN_EN, YN_HE = {True: "yes", False: "no"}, {True: "כן", False: "לא"}
EX_EN, EX_HE = {True: "exclude", False: "keep"}, {True: "להחריג", False: "להשאיר"}

FORKS = {
    "boundary": {"dimension": "window", "options": ["le", "lt"], "description": "Window boundary: <= N days vs < N days",
                 "question": {"en": "Does day N count?", "he": "היום האחרון של החלון נספר?"},
                 "labels": {"en": {"le": "yes, up to N days", "lt": "no, fewer than N days"},
                            "he": {"le": "כן, עד N ימים", "lt": "לא, פחות מ־N ימים"}}},
    "chain_transfers": {"dimension": "episodes", "options": [True, False],
                        "description": "Merge transfers into one episode vs treat each stay separately",
                        "question": {"en": "Is a transfer part of the same episode?", "he": "העברה היא חלק מאותו אשפוז?"},
                        "labels": {"en": {True: "yes, merged", False: "no, counted as a readmission"},
                                   "he": {True: "כן, מאוחדת", False: "לא, נספרת כחזרה"}}},
    "exclude_inhosp_death": {"dimension": "competing", "options": [True, False],
                             "description": "Exclude index episodes ending in death vs keep them",
                             "question": {"en": "In-hospital deaths in the denominator?", "he": "נפטרים באשפוז במכנה?"},
                             "labels": {"en": {True: "excluded", False: "kept"}, "he": {True: "מוחרגים", False: "נשארים"}}},
    "exclude_ama": {"dimension": "eligibility", "options": [False, True],
                    "description": "Keep vs exclude discharges against medical advice",
                    "question": {"en": "Discharges against medical advice?", "he": "עזיבה על אחריות המטופל?"},
                    "labels": {"en": EX_EN, "he": EX_HE}},
    "post_discharge_death": {"dimension": "competing", "options": ["keep", "exclude"],
                             "description": "Deaths within the window without readmission: keep as 'no' vs exclude",
                             "question": {"en": "Patients who die after discharge without returning?",
                                          "he": "מי שנפטר אחרי השחרור בלי לחזור?"},
                             "labels": {"en": {"keep": "kept as not readmitted", "exclude": "excluded"},
                                        "he": {"keep": "נשאר כלא חזר", "exclude": "מוחרג"}}},
    "censor_end": {"dimension": "follow_up", "options": [True, False],
                   "description": "Exclude index episodes without full follow-up vs keep them",
                   "question": {"en": "Discharges near the end of the data?", "he": "שחרורים קרוב לסוף הנתונים?"},
                   "labels": {"en": {True: "excluded, follow-up incomplete", False: "kept"},
                              "he": {True: "מוחרגים, אין מעקב מלא", False: "נשארים"}}},
    "readmit_type": {"dimension": "event", "options": ["all", "unplanned"], "description": "Count all readmissions vs unplanned only",
                     "question": {"en": "Which readmissions count?", "he": "אילו חזרות נספרות?"},
                     "labels": {"en": {"all": "all", "unplanned": "unplanned only"},
                                "he": {"all": "כולן", "unplanned": "רק לא מתוכננות"}}},
    "readmit_can_be_index": {"dimension": "eligibility", "options": [True, False],
                             "description": "A readmission can also be a new index vs cannot",
                             "question": {"en": "Can a readmission start a new window?", "he": "אשפוז חוזר יכול לפתוח חלון חדש?"},
                             "labels": {"en": YN_EN, "he": YN_HE}},
    "anchor": {"dimension": "time_zero", "options": ["discharge", "admission"],
               "description": "Window starts at index discharge vs index admission",
               "question": {"en": "When does the window start?", "he": "מתי מתחיל החלון?"},
               "labels": {"en": {"discharge": "at discharge", "admission": "at admission"},
                          "he": {"discharge": "בשחרור", "admission": "בקבלה"}}},
    "unit": {"dimension": "grain", "options": ["admission", "patient"],
             "description": "Per index admission vs per patient (any readmission in the period)",
             "question": {"en": "What is counted?", "he": "מה סופרים?"},
             "labels": {"en": {"admission": "admissions", "patient": "patients readmitted at least once"},
                        "he": {"admission": "אשפוזים", "patient": "מטופלים שחזרו לפחות פעם אחת"}}},
}

PURPOSES = {"quality": {"en": "comparing hospital quality", "he": "השוואת איכות בין בתי חולים"},
            "burden": {"en": "describing system burden", "he": "תיאור עומס על המערכת"}}

HORWITZ = ("Hospital-wide measures count unplanned readmissions within 30 days of discharge, identifying planned "
           "readmissions with a dedicated algorithm (Horwitz et al., 2014, 2015).")

RATIONALE = {
    "unit": dict(rationale={
        "admission": {"measures": "share of discharges followed by a readmission",
                      "use_when": "the question is about hospitals or the system",
                      "cost": "frequent admitters weigh more; rows are clustered by patient"},
        "patient": {"measures": "share of patients readmitted at least once in the period",
                    "use_when": "describing how many people are affected",
                    "cost": "grows with the length of the period; a different quantity"}},
        recommend={"quality": {"option": "admission", "why": "A hospital is accountable for each discharge."},
                   "burden": {"option": "admission", "why": "Each discharge that returns is workload."}},
        convention=HORWITZ),
    "chain_transfers": dict(rationale={
        True: {"measures": "one episode of care across hospitals", "use_when": "always, when transfers are flagged",
               "cost": "needs a reliable transfer flag"},
        False: {"measures": "counts a transfer as a day-0 readmission", "use_when": "never for readmission",
                "cost": "inflates the rate with care that was planned as continuous"}},
        recommend={"quality": {"option": True, "why": "A transfer is not a return after discharge."},
                   "burden": {"option": True, "why": "Same: it is one episode."}}),
    "anchor": dict(rationale={
        "discharge": {"measures": "risk after the patient leaves", "use_when": "always for readmission",
                      "cost": "none"},
        "admission": {"measures": "returns within N days of admission", "use_when": "rarely",
                      "cost": "long stays use up the window, so sicker patients look better"}},
        recommend={"quality": {"option": "discharge", "why": "Readmission is defined after discharge."},
                   "burden": {"option": "discharge", "why": "Same."}}, convention=HORWITZ),
    "readmit_type": dict(rationale={
        "all": {"measures": "every return, including scheduled care", "use_when": "measuring workload",
                "cost": "chemotherapy, staged surgery and deliveries count as failures"},
        "unplanned": {"measures": "returns that were not scheduled", "use_when": "judging quality of care",
                      "cost": "needs procedure and diagnosis codes and a planned-readmission algorithm"}},
        recommend={"quality": {"option": "unplanned", "why": "Planned care is not a failure of the index stay."},
                   "burden": {"option": "all", "why": "Planned readmissions still use beds."}}, convention=HORWITZ),
    "readmit_can_be_index": dict(rationale={
        True: {"measures": "every discharge opens a window", "use_when": "every discharge carries risk",
               "cost": "chains of readmissions in one patient enter repeatedly"},
        False: {"measures": "a readmission closes the chain", "use_when": "counting each episode of illness once",
                "cost": "second and third returns are lost"}},
        recommend={"quality": {"option": True, "why": "A readmission that ends in discharge is a new discharge."},
                   "burden": {"option": True, "why": "Every discharge can return."}}),
    "exclude_inhosp_death": dict(recommend={"quality": {"option": True, "why": "Only live discharges are at risk."},
                                            "burden": {"option": True, "why": "Only live discharges are at risk."}}),
    "exclude_ama": dict(recommend={"quality": {"option": True, "why": "The hospital could not complete the planned care."},
                                   "burden": {"option": False, "why": "These patients still return and use beds."}}),
    "post_discharge_death": dict(recommend={"quality": {"option": "keep", "why": "Keeps the real-world probability; report 30-day mortality alongside (framework §3.6)."},
                                            "burden": {"option": "keep", "why": "Same."}}),
    "censor_end": dict(recommend={"quality": {"option": True, "why": "Discharges without full follow-up would count as no return."},
                                  "burden": {"option": True, "why": "Same."}}),
    "boundary": dict(recommend={"quality": {"option": "le", "why": "Matches 'within 30 days'."},
                                "burden": {"option": "le", "why": "Same."}}),
}
# Basis and certainty of each recommendation, judged from the reason given for it, not from the
# results. They were added when the examples were updated to the current skill, after an earlier
# run, so unlike the reasons they were not written before any result was seen.
def _add_meta(recs, meta):
    for f, m in meta.items():
        for p, r in recs[f].items():
            b, c = m[p] if isinstance(m, dict) else m
            r.setdefault("basis", b)
            r.setdefault("certainty", c)

META = {
    "unit": ("logic: fit to the purpose", "high"),
    "chain_transfers": ("logic and convention: one episode of care", "high"),
    "anchor": ("convention: readmission is defined after discharge", "high"),
    "readmit_type": {"quality": ("convention (Horwitz et al., 2014)", "high"), "burden": ("logic: fit to the purpose", "high")},
    "readmit_can_be_index": ("convention (Horwitz et al., 2014)", "high"),
    "exclude_inhosp_death": ("logic: only live discharges are at risk", "high"),
    "exclude_ama": ("convention and logic, depending on the purpose", "moderate"),
    "post_discharge_death": ("convention (framework §3.6)", "moderate"),
    "censor_end": ("logic: complete follow-up", "high"),
    "boundary": ("convention: the wording of the metric", "high"),
}
_add_meta({k: v["recommend"] for k, v in RATIONALE.items()}, META)

for _k, _v in RATIONALE.items():
    FORKS[_k].update(_v)

INVENTORY = [
    {"dimension": "lookback", "question": {"en": "History before the index admission?", "he": "היסטוריה לפני אשפוז המפתח?"},
     "status": "not_relevant", "reason": "readmission needs no washout; prior use is a risk factor, not part of the definition"},
    {"dimension": "coverage", "question": {"en": "Readmissions to hospitals outside the data?", "he": "חזרות לבתי חולים מחוץ לנתונים?"},
     "status": "not_evaluable", "reason": "depends on the source: single hospital, network or national", "direction": "down"},
    {"dimension": "aggregation", "question": {"en": "Risk adjustment?", "he": "התאמה לסיכון?"},
     "status": "not_tested", "reason": "needed before comparing hospitals; not part of this crude rate", "direction": ""},
    {"dimension": "attribution", "question": {"en": "Which hospital is credited with the readmission?", "he": "לאיזה בית חולים נזקפת החזרה?"},
     "status": "not_evaluable", "reason": "the synthetic file has no hospital identifier; before comparing hospitals, credit a readmission to the discharging hospital (Horwitz et al., 2014)", "direction": ""},
    {"dimension": "vintage", "question": {"en": "Late-arriving records?", "he": "רשומות שמגיעות באיחור?"},
     "status": "not_relevant", "reason": "synthetic, closed data"},
    {"dimension": "coding_change", "question": {"en": "Coding changes over time?", "he": "שינויי קידוד לאורך זמן?"},
     "status": "not_relevant", "reason": "synthetic data, stable codes"},
    {"dimension": "validity", "question": {"en": "Is the planned flag valid?", "he": "האם סימון 'מתוכנן' תקף?"},
     "status": "not_evaluable", "reason": "no gold standard here; a validated algorithm is recommended (Horwitz et al., 2015)"},
    {"dimension": "outliers", "question": {"en": "Outliers", "he": "ערכים חריגים"}, "status": "not_relevant", "reason": "binary outcome"},
    {"dimension": "small_numbers", "question": {"en": "Small cells", "he": "מספרים קטנים"}, "status": "not_relevant",
     "reason": "one population, thousands of admissions"},
]

REFERENCES = [
    "Horwitz, L. I., Grady, J. N., Cohen, D. B., Lin, Z., Volpe, M., Ngo, C. K., Masica, A. L., Long, T., Wang, J., "
    "Keenan, M., Montague, J., Suter, L. G., Ross, J. S., Drye, E. E., Krumholz, H. M., & Bernheim, S. M. (2015). "
    "Development and validation of an algorithm to identify planned readmissions from claims data. "
    "*Journal of Hospital Medicine, 10*(10), 670-677. https://doi.org/10.1002/jhm.2416",
    "Horwitz, L. I., Partovian, C., Lin, Z., Grady, J. N., Herrin, J., Conover, M., Montague, J., Dillaway, C., "
    "Bartczak, K., Suter, L. G., Ross, J. S., Bernheim, S. M., Krumholz, H. M., & Drye, E. E. (2014). Development "
    "and use of an administrative claims measure for profiling hospital-wide performance on 30-day unplanned "
    "readmission. *Annals of Internal Medicine, 161*(10 Suppl), S66-S75. https://doi.org/10.7326/M13-3000",
]

EXCL = ["is_readmission", "inhosp_death", "ama", "censored", "post_discharge_death"]
TRUE_STR = {"1", "true", "yes", "y", "t"}


def parse_flag(col: pd.Series) -> pd.Series:
    """Robust 0/1, True/False, yes/no parser; blanks -> False."""
    num = pd.to_numeric(col, errors="coerce")
    txt = col.astype(str).str.strip().str.lower().isin(TRUE_STR)
    return (num.fillna(0) != 0) | (num.isna() & txt)


def load(args):
    path = args.input
    df = pd.read_parquet(path) if path.endswith(".parquet") else pd.read_csv(path)
    m = {args.patient_col: "pid", args.admit_col: "adm", args.discharge_col: "dis"}
    for col, new in [(args.status_col, "status"), (args.planned_col, "planned"), (args.death_col, "dod")]:
        if col:
            m[col] = new
    missing = [c for c in m if c not in df.columns]
    if missing:
        sys.exit(f"Missing columns: {missing}. Available: {list(df.columns)}")
    df = df[list(m)].rename(columns=m)
    for c in ["adm", "dis"] + (["dod"] if "dod" in df else []):
        sample = df[c].dropna().astype(str)
        iso = len(sample) > 0 and sample.str.match(r"^\d{4}-\d{2}-\d{2}").all()
        if iso:   # ISO dates are unambiguous: never apply --dayfirst to them
            df[c] = pd.to_datetime(df[c], errors="coerce", format="ISO8601")
        else:
            df[c] = pd.to_datetime(df[c], errors="coerce", dayfirst=args.dayfirst)
    if "status" in df:
        s = df["status"].astype(str).str.strip().str.lower()
        df["died"] = s.isin([v.lower() for v in args.died_values])
        df["transfer"] = s.isin([v.lower() for v in args.transfer_values])
        df["ama"] = s.isin([v.lower() for v in args.ama_values])
    else:
        df["died"] = df["transfer"] = df["ama"] = False
    df["planned"] = parse_flag(df["planned"]) if "planned" in df else False
    return df


def profile(df):
    rows = len(df)
    d = df.sort_values(["pid", "adm", "dis"])
    prev_max = d.assign(cm=d.groupby("pid")["dis"].cummax()).groupby("pid")["cm"].shift()
    out = {
        "rows": rows,
        "patients": int(df["pid"].nunique()),
        "missing_patient_id": int(df["pid"].isna().sum()),
        "unparseable_or_missing_dates": int(df["adm"].isna().sum() + df["dis"].isna().sum()),
        "discharge_before_admission": int((df["dis"] < df["adm"]).sum()),
        "exact_duplicate_stays": int(df.duplicated(["pid", "adm", "dis"]).sum()),
        "overlapping_or_nested_stays": int((d["adm"] < prev_max).sum()),
        "first_admission": str(df["adm"].min().date()) if rows else "",
        "last_discharge": str(df["dis"].max().date()) if rows else "",
        "status_died": int(df["died"].sum()),
        "status_transfer": int(df["transfer"].sum()),
        "status_ama": int(df["ama"].sum()),
        "planned_flagged": int(df["planned"].sum()),
    }
    if "dod" in df:
        out["death_date_present"] = int(df["dod"].notna().sum())
    return out


def clean(df):
    df = df.dropna(subset=["pid", "adm", "dis"])   # rows without a patient id cannot be linked
    df = df[df["dis"] >= df["adm"]]
    df = df.drop_duplicates(["pid", "adm", "dis"])
    return df.sort_values(["pid", "adm", "dis"], kind="stable").reset_index(drop=True)


def build_episodes(df, chain, gap_days, has_status):
    """Merge overlapping/nested stays always; merge transfers only if chain.

    The status of an episode (transfer, AMA) is taken from the stay that sets the
    episode's discharge date (the latest discharge), not from the last admission.
    If two stays share the latest discharge date, the later-admitted one supplies it
    (the same rule is used for chaining).
    """
    d = df.sort_values(["pid", "adm", "dis"], kind="stable").reset_index(drop=True)
    g = d.groupby("pid", sort=False)
    cm = g["dis"].cummax()
    prev_max_dis = cm.groupby(d["pid"], sort=False).shift()
    same_pid = d["pid"].eq(d["pid"].shift())
    overlap = same_pid & (d["adm"] < prev_max_dis)
    link = overlap
    if chain:
        # transfer flag of the stay currently holding the latest discharge
        holder = prev_max_dis.isna() | (d["dis"] >= prev_max_dis)
        holder_transfer = (d["transfer"].where(holder).astype("boolean")
                           .groupby(d["pid"], sort=False).ffill())
        prev_holder_transfer = (holder_transfer.groupby(d["pid"], sort=False).shift()
                                .fillna(False).astype(bool))
        gap = (d["adm"].dt.normalize() - prev_max_dis.dt.normalize()).dt.days   # calendar days, as the window
        t_link = same_pid & gap.notna() & (gap >= 0) & (gap <= gap_days)
        if has_status:
            t_link &= prev_holder_transfer
        link = link | t_link
    d["ep"] = (~link).cumsum()
    by_adm = d.groupby("ep", sort=False)
    out = by_adm.agg(pid=("pid", "first"), adm=("adm", "min"), dis=("dis", "max"),
                     died=("died", "any"), planned_first=("planned", "first"))
    last_dis = d.sort_values(["ep", "dis", "adm"], kind="stable").groupby("ep", sort=False)
    out["transfer"] = last_dis["transfer"].last()
    out["ama"] = last_dis["ama"].last()
    if "dod" in d:
        out["dod"] = by_adm["dod"].first()
    return out.reset_index(drop=True)


DEFAULTS = {k: v["options"][0] for k, v in FORKS.items()}


def compute(df, cfg, window, data_end, gap_days, has_status):
    cfg = {**DEFAULTS, **cfg}   # forks not offered (missing columns) fall back to their defaults
    e = build_episodes(df, cfg["chain_transfers"], gap_days, has_status)
    e = e.sort_values(["pid", "adm"], kind="stable").reset_index(drop=True)
    inclusive = cfg["boundary"] == "le"

    def within(days):
        return 0 <= days <= window if inclusive else 0 <= days < window

    pid = e["pid"].to_numpy()
    adm = e["adm"].to_numpy("datetime64[D]")
    dis = e["dis"].to_numpy("datetime64[D]")
    died = e["died"].to_numpy(bool)
    ama = e["ama"].to_numpy(bool)
    planned = e["planned_first"].to_numpy(bool)
    dod = e["dod"].to_numpy("datetime64[D]") if "dod" in e else None
    end = np.datetime64(pd.Timestamp(data_end).date(), "D")

    def anchor_of(i):
        return dis[i] if cfg["anchor"] == "discharge" else adm[i]

    def is_readmission(i, j):
        """Shared predicate: episode j counts as a readmission of index i."""
        if adm[j] < dis[i]:
            return False
        if cfg["readmit_type"] == "unplanned" and planned[j]:
            return False
        return within(int((adm[j] - anchor_of(i)).astype(int)))

    n = len(e)
    is_index = np.zeros(n, bool)
    readm = np.zeros(n, bool)
    excl = dict.fromkeys(EXCL, 0)

    starts = np.r_[0, np.flatnonzero(pid[1:] != pid[:-1]) + 1, n]
    for a, b in zip(starts[:-1], starts[1:]):
        last_index = None
        for i in range(a, b):
            if not cfg["readmit_can_be_index"] and last_index is not None and is_readmission(last_index, i):
                excl["is_readmission"] += 1
                continue
            if cfg["exclude_inhosp_death"] and died[i]:
                excl["inhosp_death"] += 1
                continue
            if cfg["exclude_ama"] and ama[i]:
                excl["ama"] += 1
                continue
            last_day = window if inclusive else window - 1   # last day inside the window
            if cfg["censor_end"] and (anchor_of(i) + np.timedelta64(last_day, "D")) > end:
                excl["censored"] += 1
                continue
            hit = False
            for j in range(i + 1, b):
                if int((adm[j] - anchor_of(i)).astype(int)) > window:
                    break
                if is_readmission(i, j):
                    hit = True
                    break
            if (not hit and cfg["post_discharge_death"] == "exclude" and dod is not None
                    and not died[i] and not np.isnat(dod[i]) and dod[i] > dis[i]
                    and within(int((dod[i] - anchor_of(i)).astype(int)))):
                excl["post_discharge_death"] += 1
                continue
            is_index[i] = True
            readm[i] = hit
            last_index = i

    if cfg["unit"] == "admission":
        num, den, unit = int(readm.sum()), int(is_index.sum()), "per index admission"
    else:
        per = pd.Series(readm[is_index]).groupby(pid[is_index]).any()
        num, den, unit = int(per.sum()), int(len(per)), "% of patients readmitted in the period"
    out = {"numerator": num, "denominator": den, "unit": unit, "episodes": n}
    out.update({f"excl_{k}": v for k, v in excl.items()})
    return out


def _question_text(fork, lang):
    q = fork.get("question", {})
    return q.get(lang, q.get("en")) if isinstance(q, dict) else str(q)


def parse_args(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("input")
    p.add_argument("--patient-col", default="patient_id")
    p.add_argument("--admit-col", default="admit_date")
    p.add_argument("--discharge-col", default="discharge_date")
    p.add_argument("--status-col")
    p.add_argument("--died-values", nargs="*", default=["died", "death", "expired"])
    p.add_argument("--transfer-values", nargs="*", default=["transfer", "transferred"])
    p.add_argument("--ama-values", nargs="*", default=["ama", "against medical advice", "self-discharge"])
    p.add_argument("--planned-col")
    p.add_argument("--death-col")
    p.add_argument("--window", type=int, default=30)
    p.add_argument("--transfer-gap-days", type=int, default=1,
                   help="Max days between stays to merge as a transfer (default 1)")
    p.add_argument("--data-end", help="Last date of data coverage (default: max discharge date)")
    p.add_argument("--dayfirst", action="store_true", help="Parse dates as day-first (e.g. 31/01/2024)")
    p.add_argument("--set", nargs="*", default=[], metavar="FORK=VALUE",
                   help="Override baseline, e.g. --set readmit_type=unplanned unit=patient")
    p.add_argument("--grid", nargs="*", default=[], metavar="FORK",
                   help="Also run the full grid over these forks (keep to 2-4)")
    p.add_argument("--bootstrap", type=int, default=0, help="Cluster bootstrap resamples by patient")
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--materiality", type=float, default=1.0,
                   help="Change (in percentage points) that matters (default 1)")
    p.add_argument("--materiality-note", default=None,
                   help="Why the materiality has this size (printed in the report)")
    p.add_argument("--out", help="Prefix for output files (.csv and .md)")
    p.add_argument("--report", help="Folder for the decision report, forest plot and decision tree")
    p.add_argument("--lang", default="en", choices=["en", "he"], help="Language of the decision report")
    return p.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    raw = load(args)
    prof = profile(raw)
    df = clean(raw)
    if df.empty:
        sys.exit("No valid stays after cleaning.")
    has_status = args.status_col is not None
    if args.data_end:
        try:
            data_end = pd.to_datetime(args.data_end, dayfirst=args.dayfirst)
        except (ValueError, TypeError):
            sys.exit(f"Cannot parse --data-end '{args.data_end}'")
    else:
        data_end = df["dis"].max()
    data_end = str(pd.Timestamp(data_end).date())

    unavailable, fixed = {}, {}
    if not has_status:
        unavailable["exclude_inhosp_death"] = "no status column"
        unavailable["exclude_ama"] = "no status column"
        unavailable["chain_transfers"] = ("no status column: transfers cannot be told apart from early "
                                          "readmissions, so only overlapping stays are merged")
        fixed["chain_transfers"] = False
    if not args.planned_col:
        unavailable["readmit_type"] = "no planned column"
    if not args.death_col:
        unavailable["post_discharge_death"] = "no death date column"
    forks = {k: v for k, v in FORKS.items() if k not in unavailable}

    baseline = {}
    for s in args.set:
        if "=" not in s:
            sys.exit(f"--set expects FORK=VALUE, got '{s}'")
        k, v = s.split("=", 1)
        if k in unavailable:
            sys.exit(f"Cannot set {k}: {unavailable[k]}")
        if k not in forks:
            sys.exit(f"Unknown fork '{k}'. Choose from {list(forks)}")
        match = [o for o in forks[k]["options"] if str(o).lower() == v.lower()]
        if not match:
            sys.exit(f"Invalid value for {k}: {v}. Options: {forks[k]['options']}")
        baseline[k] = match[0]
    for g in args.grid:
        if g not in forks:
            sys.exit(f"Unknown or unavailable grid fork '{g}'. Choose from {list(forks)}")

    def c(d, cfg):
        return compute(d, {**fixed, **cfg}, args.window, data_end, args.transfer_gap_days, has_status)

    try:
        res = run_forks(df, c, forks, baseline=baseline, grid=args.grid or None, kind="proportion",
                        bootstrap=args.bootstrap, resample=cluster_resampler("pid"), seed=args.seed,
                        progress=args.bootstrap > 0)
    except NotEvaluable as e:
        sys.exit(str(e))

    lines = [f"Data end used for censoring: {data_end}", "", "## Data profile", ""]
    lines += [f"- {k}: {v}" for k, v in prof.items()]
    if unavailable:
        lines += ["", "## Forks not evaluable with these columns", ""]
        lines += [f"- {k}: {v}" for k, v in unavailable.items()]
    mat = args.materiality / 100 if args.materiality is not None else None
    md = (to_markdown(res, forks, f"{args.window}-day readmission: definition sensitivity", materiality=mat)
          + "\n\n" + rank_markdown(res) + "\n\n" + "\n".join(lines))
    print(md)
    if args.report:
        title = {"en": f"{args.window}-day readmission", "he": f"אשפוז חוזר תוך {args.window} יום"}[args.lang]
        nc = [_question_text(FORKS[k], args.lang) + f" ({v})" for k, v in unavailable.items()]
        print(report_bundle(df, c, forks, res, args.report, title, materiality=mat, lang=args.lang,
                            not_checkable=nc or None, bootstrap=args.bootstrap,
                            resample=cluster_resampler("pid"), seed=args.seed,
                            purposes=PURPOSES, references=REFERENCES, inventory=INVENTORY,
                            materiality_note=args.materiality_note or (
                                "the default of this example, an assumption: hospital-wide risk-standardized rates "
                                "ranged from 11.6% to 21.9% (Horwitz et al., 2014), so 1 pp is a small part of the "
                                "real spread between hospitals" if args.materiality == 1.0 else None)))
    if args.out:
        res.to_csv(args.out + ".csv", index=False)
        with open(args.out + ".md", "w", encoding="utf-8") as f:
            f.write(md + "\n")
    return res


if __name__ == "__main__":
    main()
