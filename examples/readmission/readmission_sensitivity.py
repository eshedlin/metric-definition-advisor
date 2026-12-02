#!/usr/bin/env python3
"""
Readmission definition sensitivity analysis.

Computes an N-day readmission rate under a baseline definition, then flips one
definitional fork at a time (OFAT) and reports rate, numerator, denominator,
95% Wilson CI and the change vs baseline. Optionally runs a full grid over
selected forks.

Input: one row per hospital stay (CSV or Parquet).
Required columns (names mappable via arguments):
    patient_id, admit_date, discharge_date
Optional columns:
    discharge_status  values mapped with --died-values / --transfer-values / --ama-values
    planned           1/0 or True/False: the stay was planned (used for the readmission side)
    death_date        date of death (any place), for post-discharge deaths

Example:
    python readmission_sensitivity.py admissions.csv \
        --patient-col id --admit-col adm_dt --discharge-col dis_dt \
        --status-col dis_type --died-values died --transfer-values transfer \
        --planned-col elective --death-col dod --window 30 --out results

Notes:
- Admission-level rows from the same patient are correlated; the Wilson CI is
  a naive interval. Use cluster/bootstrap methods for inference.
- Pure pandas/numpy. Runtime is roughly linear in rows; tested on synthetic data.
"""
import argparse
import itertools
import math
import sys

import numpy as np
import pandas as pd

FORKS = {
    # name: (baseline value, alternative value, description)
    "boundary": ("le", "lt", "Day-N boundary: <= N days vs < N days"),
    "chain_transfers": (True, False, "Merge transfers into one episode vs treat each stay separately"),
    "exclude_inhosp_death": (True, False, "Exclude index stays ending in death vs keep them"),
    "exclude_ama": (False, True, "Keep vs exclude discharges against medical advice"),
    "post_discharge_death": ("keep", "exclude", "Deaths within window without readmission: keep as 'no' vs exclude"),
    "censor_end": (True, False, "Exclude index discharges without full follow-up vs keep"),
    "readmit_type": ("all", "unplanned", "Count all readmissions vs unplanned only"),
    "readmit_can_be_index": (True, False, "A readmission can also be a new index vs cannot"),
    "anchor": ("discharge", "admission", "Window starts at index discharge vs index admission"),
    "unit": ("admission", "patient", "Rate per index admission vs per patient"),
}


def wilson(k, n, z=1.96):
    if n == 0:
        return (float("nan"), float("nan"))
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (c - h, c + h)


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
        df[c] = pd.to_datetime(df[c], errors="coerce", dayfirst=args.dayfirst)
    if "status" in df:
        s = df["status"].astype(str).str.strip().str.lower()
        df["died"] = s.isin([v.lower() for v in args.died_values])
        df["transfer"] = s.isin([v.lower() for v in args.transfer_values])
        df["ama"] = s.isin([v.lower() for v in args.ama_values])
    else:
        df["died"] = df["transfer"] = df["ama"] = False
    if "planned" in df:
        df["planned"] = df["planned"].astype(str).str.strip().str.lower().isin(["1", "true", "yes", "y", "t"])
    else:
        df["planned"] = False
    return df


def profile(df):
    rows = len(df)
    bad_dates = int(df["adm"].isna().sum() + df["dis"].isna().sum())
    neg = int((df["dis"] < df["adm"]).sum())
    dups = int(df.duplicated(["pid", "adm", "dis"]).sum())
    d = df.sort_values(["pid", "adm", "dis"])
    prev_dis = d.groupby("pid")["dis"].shift()
    overlap = int((d["adm"] < prev_dis).sum())
    out = {
        "rows": rows,
        "patients": int(df["pid"].nunique()),
        "unparseable_or_missing_dates": bad_dates,
        "discharge_before_admission": neg,
        "exact_duplicate_stays": dups,
        "overlapping_stays": overlap,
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
    df = df.dropna(subset=["adm", "dis"])
    df = df[df["dis"] >= df["adm"]]
    df = df.drop_duplicates(["pid", "adm", "dis"])
    return df.sort_values(["pid", "adm", "dis"]).reset_index(drop=True)


def build_episodes(df, chain, gap_days, has_status):
    """Merge stays linked by transfer into one episode."""
    if not chain:
        e = df.copy()
        e["planned_first"] = e["planned"]
        return e
    d = df.copy()
    prev_dis = d.groupby("pid")["dis"].shift()
    prev_transfer = d.groupby("pid")["transfer"].shift().astype("boolean").fillna(False).astype(bool)
    gap = (d["adm"] - prev_dis).dt.days
    linked = gap.notna() & (gap <= gap_days) & (gap >= 0)
    if has_status:
        linked &= prev_transfer
    d["ep"] = (~linked).cumsum()
    g = d.groupby("ep", sort=False)
    e = g.agg(
        pid=("pid", "first"),
        adm=("adm", "first"),
        dis=("dis", "max"),
        died=("died", "last"),
        transfer=("transfer", "last"),
        ama=("ama", "last"),
        planned_first=("planned", "first"),
        **({"dod": ("dod", "first")} if "dod" in d else {}),
    ).reset_index(drop=True)
    return e


def compute(df, cfg, window, data_end, gap_days, has_status):
    e = build_episodes(df, cfg["chain_transfers"], gap_days, has_status)
    e = e.sort_values(["pid", "adm"]).reset_index(drop=True)
    inclusive = cfg["boundary"] == "le"

    pid = e["pid"].to_numpy()
    adm = e["adm"].to_numpy("datetime64[D]")
    dis = e["dis"].to_numpy("datetime64[D]")
    died = e["died"].to_numpy(bool)
    ama = e["ama"].to_numpy(bool)
    planned = e["planned_first"].to_numpy(bool)
    dod = e["dod"].to_numpy("datetime64[D]") if "dod" in e else None
    end = np.datetime64(data_end, "D")

    n = len(e)
    is_index = np.zeros(n, bool)
    readm = np.zeros(n, bool)
    excluded_reason = np.array([""] * n, dtype=object)

    starts = np.r_[0, np.flatnonzero(pid[1:] != pid[:-1]) + 1, n]
    for a, b in zip(starts[:-1], starts[1:]):
        last_index_anchor = None
        for i in range(a, b):
            anchor = dis[i] if cfg["anchor"] == "discharge" else adm[i]
            # is this stay a readmission of the most recent index?
            if not cfg["readmit_can_be_index"] and last_index_anchor is not None:
                dd = (adm[i] - last_index_anchor).astype(int)
                counts_as_readm = not (cfg["readmit_type"] == "unplanned" and planned[i])
                if counts_as_readm and (dd <= window if inclusive else dd < window) and dd >= 0:
                    excluded_reason[i] = "is_readmission"
                    continue
            # eligibility
            if cfg["exclude_inhosp_death"] and died[i]:
                excluded_reason[i] = "inhosp_death"
                continue
            if cfg["exclude_ama"] and ama[i]:
                excluded_reason[i] = "ama"
                continue
            if cfg["censor_end"] and (anchor + np.timedelta64(window, "D")) > end:
                excluded_reason[i] = "censored"
                continue
            # look for a qualifying readmission
            hit = False
            for j in range(i + 1, b):
                dd = (adm[j] - anchor).astype(int)
                if dd < 0:
                    continue
                if dd > window:
                    break
                if not inclusive and dd >= window:
                    break
                if cfg["anchor"] == "admission" and adm[j] <= dis[i]:
                    continue
                if cfg["readmit_type"] == "unplanned" and planned[j]:
                    continue
                hit = True
                break
            if (not hit and cfg["post_discharge_death"] == "exclude" and dod is not None
                    and not np.isnat(dod[i])):
                dd = (dod[i] - anchor).astype(int)
                if 0 <= dd <= window:
                    excluded_reason[i] = "post_discharge_death"
                    continue
            is_index[i] = True
            readm[i] = hit
            last_index_anchor = anchor

    if cfg["unit"] == "admission":
        num, den = int(readm.sum()), int(is_index.sum())
    else:
        t = pd.DataFrame({"pid": pid[is_index], "r": readm[is_index]})
        per = t.groupby("pid")["r"].any()
        num, den = int(per.sum()), int(len(per))
    excl = pd.Series(excluded_reason[excluded_reason != ""]).value_counts().to_dict()
    return num, den, len(e), excl


def fmt_pct(x):
    return "" if x is None or (isinstance(x, float) and math.isnan(x)) else f"{100 * x:.2f}%"


def main():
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
    p.add_argument("--out", help="Prefix for output files (.csv and .md)")
    args = p.parse_args()

    raw = load(args)
    prof = profile(raw)
    df = clean(raw)
    has_status = args.status_col is not None
    data_end = args.data_end or str(df["dis"].max().date())

    base = {k: v[0] for k, v in FORKS.items()}
    for s in args.set:
        k, v = s.split("=", 1)
        if k not in FORKS:
            sys.exit(f"Unknown fork {k}. Choose from {list(FORKS)}")
        options = FORKS[k][:2]
        base[k] = next((o for o in options if str(o).lower() == v.lower()), None)
        if base[k] is None:
            sys.exit(f"Invalid value for {k}: {v}. Options: {options}")

    # Forks that cannot be evaluated with the available columns
    unavailable = {}
    if not has_status:
        for k in ("exclude_inhosp_death", "exclude_ama"):
            unavailable[k] = "no status column"
        unavailable["chain_transfers"] = "no status column: transfers merged by gap rule only"
    if not args.planned_col:
        unavailable["readmit_type"] = "no planned column"
    if not args.death_col:
        unavailable["post_discharge_death"] = "no death date column"

    rows = []

    def run(label, fork, value, cfg):
        num, den, n_ep, excl = compute(df, cfg, args.window, data_end, args.transfer_gap_days, has_status)
        r = num / den if den else float("nan")
        lo, hi = wilson(num, den)
        rows.append(dict(scenario=label, fork=fork, value=str(value), numerator=num, denominator=den,
                         rate=r, ci_low=lo, ci_high=hi, episodes=n_ep,
                         exclusions="; ".join(f"{k}={v}" for k, v in sorted(excl.items()))))

    run("BASELINE", "", "", base)
    for k, (b, alt, _) in FORKS.items():
        if k in unavailable and k != "chain_transfers":
            continue
        cfg = dict(base)
        cfg[k] = alt if base[k] == b else b
        run(f"flip {k}", k, cfg[k], cfg)
    for combo in itertools.product(*[FORKS[k][:2] for k in args.grid]) if args.grid else []:
        cfg = dict(base)
        cfg.update(dict(zip(args.grid, combo)))
        run("grid " + ", ".join(f"{k}={v}" for k, v in zip(args.grid, combo)), "grid", "", cfg)

    res = pd.DataFrame(rows)
    b = res.loc[0]
    res["delta_pp"] = 100 * (res["rate"] - b["rate"])
    res["delta_rel"] = res["rate"] / b["rate"] - 1
    res["delta_num"] = res["numerator"] - b["numerator"]
    res["delta_den"] = res["denominator"] - b["denominator"]

    lines = [f"# Readmission sensitivity ({args.window}-day window)", "",
             f"Data end used for censoring: {data_end}", "",
             "## Data profile", ""]
    lines += [f"- {k}: {v}" for k, v in prof.items()]
    lines += ["", "## Baseline definition", ""]
    lines += [f"- {k} = {base[k]}  ({FORKS[k][2]})" for k in FORKS]
    if unavailable:
        lines += ["", "## Forks not evaluable with these columns", ""]
        lines += [f"- {k}: {v}" for k, v in unavailable.items()]
    lines += ["", "## Results", "",
              "| Scenario | Rate | 95% CI (naive) | Num | Den | Δ pp | Δ rel | Δ num | Δ den |",
              "|---|---|---|---|---|---|---|---|---|"]
    for _, r in res.iterrows():
        lines.append(f"| {r.scenario}{' = ' + r.value if r.value else ''} | {fmt_pct(r.rate)} | "
                     f"{fmt_pct(r.ci_low)}–{fmt_pct(r.ci_high)} | {r.numerator} | {r.denominator} | "
                     f"{r.delta_pp:+.2f} | {100 * r.delta_rel:+.1f}% | {r.delta_num:+d} | {r.delta_den:+d} |")
    lines += ["", "## Exclusions by scenario", ""]
    lines += [f"- {r.scenario}: {r.exclusions or 'none'}" for _, r in res.iterrows()]
    md = "\n".join(lines)
    print(md)
    if args.out:
        res.to_csv(args.out + ".csv", index=False)
        with open(args.out + ".md", "w", encoding="utf-8") as f:
            f.write(md + "\n")


if __name__ == "__main__":
    main()
