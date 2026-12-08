"""Sub-analysis: what explains the differences in no-show between neighbourhoods?

Uses the recommended definition from run_example.py: appointments booked at least one day in
advance, every appointment counted, impossible records dropped (booked after the appointment,
age below 0 or above 100), the 69 neighbourhoods with at least 200 appointments in the raw file.

Three questions:
1. Is no-show related to age, to enrolment in Bolsa Familia (a cash-transfer programme for poor
   families, the only socioeconomic variable in the file), to sex, and to an SMS reminder?
   Each as a crude difference, adjusted for age (stratified), and in one linear probability
   model with all of them plus waiting time (coefficients are differences in percentage points).
   SMS reminders were sent only for appointments booked 3 or more days ahead, so SMS is compared
   only within those appointments, within bands of waiting time.
2. Does each factor explain the differences between neighbourhoods? Indirect standardisation:
   each neighbourhood's expected rate from the city's rates in each stratum; adjusted rate =
   observed / expected x city rate. Reported: mean absolute change of the neighbourhoods' gap
   from the city (pp), the share of the between-neighbourhood variance of the gap it explains,
   and what happens to the ranking.
3. How certain: 1,000 bootstrap resamples of patients (clusters), the same resample for every
   quantity.

Everything here is descriptive: associations, not causes.

Run:
    python subanalysis.py path/to/KaggleV2-May-2016.csv [out_dir] [B] [en|he]
Writes CSV tables, summary.json and three charts to out_dir.
"""
import json
import os
import sys

import numpy as np
import pandas as pd

AGE_BINS = [-1, 4, 11, 17, 29, 44, 64, 200]
AGE_LABELS = ["0-4", "5-11", "12-17", "18-29", "30-44", "45-64", "65+"]
WAIT_BINS = [0, 2, 3, 7, 14, 30, 400]
WAIT_LABELS = ["1-2", "3", "4-7", "8-14", "15-30", "31+"]
SETS = {"age": ["ag"], "age_programme": ["ag", "sch"], "wait": ["wb"], "all": ["ag", "sch", "wb"]}
SETS_SEX = {"age_programme_sex": ["ag", "sch", "fem"]}
MATERIALITY = 1.0          # pp, set by the user for the neighbourhood comparison


def load(path):
    r = pd.read_csv(path)
    sd = pd.to_datetime(r.ScheduledDay).dt.tz_localize(None).dt.normalize()
    ad = pd.to_datetime(r.AppointmentDay).dt.tz_localize(None)
    r["wait"] = (ad - sd).dt.days
    n = r.Neighbourhood.value_counts()
    hoods = n[n >= 200].index                      # fixed in advance on the raw file
    x = r[(r.wait > 0) & (r.Age >= 0) & (r.Age <= 100)].reset_index(drop=True)
    x = pd.DataFrame({
        "pid": pd.factorize(x.PatientId)[0], "hood": x.Neighbourhood, "y": x.Noshow.eq("Yes").astype(float),
        "age": x.Age, "wait": x.wait,
        "ag": pd.cut(x.Age, AGE_BINS).cat.codes, "wb": pd.cut(x.wait, WAIT_BINS).cat.codes,
        "sch": x.Scholarship.astype(int), "fem": x.Gender.eq("F").astype(int), "sms": x.SMSreceived.astype(int)})
    return x, hoods


def _wmean(v, w, groups, k):
    return np.bincount(groups, v * w, k) / np.bincount(groups, w, k)


class Design:
    """Integer codes computed once, so that each bootstrap replicate is a few bincounts."""

    def __init__(self, x, hoods):
        self.x = x
        self.y = x.y.to_numpy()
        hcode = pd.Categorical(x.hood, categories=list(hoods)).codes
        self.in_h = hcode >= 0
        self.h = np.where(self.in_h, hcode, len(hoods))   # neighbourhoods not compared share a bin
        self.nh = len(hoods) + 1
        self.hoods = list(hoods)
        self.strata = {}
        for name, cols in {**SETS, **SETS_SEX}.items():
            self.strata[name] = pd.factorize(x[cols].astype(str).agg("-".join, axis=1))[0]
        self.l3 = (x.wait >= 3).to_numpy()
        ag = pd.get_dummies(x.ag, prefix="a", drop_first=True)
        wb = pd.get_dummies(x.wb, prefix="w", drop_first=True)
        self.X = np.column_stack([np.ones(len(x)), x.sch, x.fem, x.sms, ag.values, wb.values]).astype(float)

    def hood_rates(self, w, stratum):
        y, h = self.y, self.h
        city = np.average(y, weights=w)
        k = stratum.max() + 1
        rs = np.nan_to_num(_wmean(y, w, stratum, k))   # a stratum absent from a replicate has no rows there
        obs = _wmean(y, w, h, self.nh)[:-1]
        exp = _wmean(rs[stratum], w, h, self.nh)[:-1]
        return obs, obs / exp * city, city

    def hood_stats(self, w, stratum):
        obs, adj, city = self.hood_rates(w, stratum)
        gc, ga = obs - city, adj - city
        return 100 * np.mean(np.abs(ga - gc)), 100 * (1 - ga.var() / gc.var())

    def diff(self, w, v, mask, adj_cols):
        x, y = self.x, self.y
        a = x[v].to_numpy() == 1
        m1, m0 = mask & a, mask & ~a
        if not m1.any() or not m0.any():
            return np.nan, np.nan                   # nothing to compare
        crude = np.average(y[m1], weights=w[m1]) - np.average(y[m0], weights=w[m0])
        if not adj_cols:
            return 100 * crude, 100 * crude
        s = pd.factorize(x.loc[mask, adj_cols].astype(str).agg("-".join, axis=1))[0]
        ys, ws, av = y[mask], w[mask], a[mask]
        k = s.max() + 1
        p1 = np.bincount(s[av], ys[av] * ws[av], k) / np.bincount(s[av], ws[av], k)
        p0 = np.bincount(s[~av], ys[~av] * ws[~av], k) / np.bincount(s[~av], ws[~av], k)
        ok = np.isfinite(p1) & np.isfinite(p0)
        tot = np.bincount(s, ws, k)
        adj = np.average((p1 - p0)[ok], weights=tot[ok])
        return 100 * crude, 100 * adj

    def joint(self, w):
        sw = np.sqrt(w)
        b = np.linalg.lstsq(self.X * sw[:, None], self.y * sw, rcond=None)[0]
        return 100 * b[1:4]

    def age_rates(self, w):
        return 100 * _wmean(self.y, w, self.x.ag.to_numpy(), len(AGE_LABELS))


def replicate(d, w, all_masks):
    out = list(d.age_rates(w))
    for v, mask, cols in all_masks:
        out += list(d.diff(w, v, mask, cols))
    out += list(d.joint(w))
    for name in list(SETS) + list(SETS_SEX):
        out += list(d.hood_stats(w, d.strata[name]))
    out += list(100 * _wmean(d.y, w, d.h, d.nh)[:-1])     # crude neighbourhood rates, for the chance estimate
    return np.array(out)


def spearman_quartiles(c, a, top=10):
    rc, ra = c.rank(), a.rank()
    rho = float(np.corrcoef(rc, ra)[0, 1])
    qc = pd.qcut(c.rank(method="first"), 4, labels=False)
    qa = pd.qcut(a.rank(method="first"), 4, labels=False)
    topc = set(c.sort_values(ascending=False).index[:top])
    topa = set(a.sort_values(ascending=False).index[:top])
    return {"spearman": round(rho, 3), "quartile_moves": int((qc != qa).sum()),
            "top10_entries": len(topa - topc), "moved_over_1pp": int(((a - c).abs() > 0.01).sum())}


def run(path, out, B=1000, lang="en", seed=1):
    os.makedirs(out, exist_ok=True)
    x, hoods = load(path)
    d = Design(x, hoods)
    allm = np.ones(len(x), bool)
    masks = [("sch", allm, ["ag"]), ("fem", allm, ["ag"]), ("sms", d.l3, ["ag", "wb"])]
    pt = replicate(d, np.ones(len(x)), masks)
    rng = np.random.default_rng(seed)
    P = x.pid.max() + 1
    pid = x.pid.to_numpy()
    bs = np.array([replicate(d, np.bincount(rng.integers(0, P, P), minlength=P)[pid].astype(float), masks)
                   for _ in range(B)])
    lo, hi = np.nanpercentile(bs, 2.5, 0), np.nanpercentile(bs, 97.5, 0)
    blo, bhi = 2 * pt - hi, 2 * pt - lo           # basic (bias-reflected) interval
    n_nan = int(np.isnan(bs).any(axis=1).sum())
    if n_nan:
        print(f"warning: {n_nan} of {B} replicates gave an undefined value and were left out of a CI")

    n_age = x.groupby("ag").size().reindex(range(len(AGE_LABELS)), fill_value=0).to_numpy()
    age = pd.DataFrame({"age_group": AGE_LABELS, "appointments": n_age, "rate": pt[:7], "low": lo[:7], "high": hi[:7]})
    i = 7
    rows = []
    for v, _, _ in masks:
        for kind in ("crude", "age_adjusted"):
            rows.append({"variable": v, "estimate": kind if kind == "crude" else "adjusted", "diff_pp": pt[i],
                     "low": lo[i], "high": hi[i]})
            i += 1
    for v in ("sch", "fem", "sms"):
        rows.append({"variable": v, "estimate": "joint_model", "diff_pp": pt[i], "low": lo[i], "high": hi[i]})
        i += 1
    factors = pd.DataFrame(rows)
    hrows = []
    ranks = {}
    nh = len(hoods)
    noise_var = float(np.nanmean(np.nanvar(bs[:, -nh:], axis=0, ddof=1)))   # sampling variance of a rate, pp^2
    for name in list(SETS) + list(SETS_SEX):
        obs, adj, city = d.hood_rates(np.ones(len(x)), d.strata[name])
        c, a = pd.Series(obs, index=hoods), pd.Series(adj, index=hoods)
        ranks[name] = a
        var_c, var_a = (100 * (c - city)).var(), (100 * (a - city)).var()
        hrows.append({"adjusted_for": name, "mean_shift_pp": pt[i], "shift_low": lo[i], "shift_high": hi[i],
                      "shift_basic_low": blo[i], "shift_basic_high": bhi[i],
                      "variance_explained_pct": pt[i + 1], "ve_low": lo[i + 1], "ve_high": hi[i + 1],
                      "ve_basic_low": blo[i + 1], "ve_basic_high": bhi[i + 1],
                      "ve_of_systematic_pct": 100 * (var_c - var_a) / (var_c - noise_var),
                      **spearman_quartiles(c, a)})
        i += 2
    hood = pd.DataFrame(hrows)
    rates = pd.DataFrame({"crude": c, **{f"adj_{k}": v for k, v in ranks.items()}}) * 100
    rates.index.name = "neighbourhood"
    wait_by_hood = x[d.in_h].groupby("hood").wait.agg(median="median", share_over_14=lambda s: (s > 14).mean())
    summary = {
        "appointments": len(x), "patients": int(P), "neighbourhoods": len(hoods), "bootstrap": B, "seed": seed,
        "city_rate_pct": round(100 * x.y.mean(), 2),
        "programme_share_pct": round(100 * x.sch.mean(), 1),
        "programme_share_by_hood_pct": [round(100 * v, 1) for v in
                                        x[d.in_h].groupby("hood").sch.mean().agg(["min", "max"])],
        "under30_share_by_hood_pct": [round(100 * v, 0) for v in
                                      (x[d.in_h].age < 30).groupby(x[d.in_h].hood).mean().agg(["min", "max"])],
        "wait_median_by_hood_days": [float(v) for v in wait_by_hood["median"].agg(["min", "max"])],
        "wait_over14_share_by_hood_pct": [round(100 * v, 0) for v in wait_by_hood.share_over_14.agg(["min", "max"])],
        "no_show_by_wait_pct": dict(zip(WAIT_LABELS, (100 * x.groupby("wb").y.mean()).round(1).tolist())),
        "sms_share_by_wait_pct": dict(zip(WAIT_LABELS, (100 * x.groupby("wb").sms.mean()).round(1).tolist())),
        "materiality_pp": MATERIALITY,
        "chance_share_of_between_hood_variance_pct": round(100 * noise_var / (100 * (c - x.y.mean())).var(), 1),
    }
    age.round(4).to_csv(os.path.join(out, "age.csv"), index=False)
    factors.round(4).to_csv(os.path.join(out, "factors.csv"), index=False)
    hood.round(4).to_csv(os.path.join(out, "neighbourhood_adjustment.csv"), index=False)
    rates.round(4).to_csv(os.path.join(out, "neighbourhood_rates.csv"))
    with open(os.path.join(out, "summary.json"), "w") as fh:
        json.dump(summary, fh, indent=1, ensure_ascii=False)
    charts(age, factors, hood, summary, out, lang)
    return age, factors, hood, summary


T = {
 "en": {"age_t": "Patients aged 12 to 29 miss appointments about 1.7 times as often as those 65 and over",
        "age_s": "No-show rate by age group, recommended definition, with 95% CI", "city": "City",
        "age_x": "Age group", "rate": "No-show rate (%)",
        "fac_t": "Programme enrolment and SMS reminders are linked to no-show; sex shows no clear difference",
        "fac_s": "Difference in no-show, percentage points, with 95% CI",
        "crude": "crude", "adjusted": "adjusted for age (SMS: and waiting time)", "joint_model": "all together",
        "sch": "Enrolled in Bolsa Família", "fem": "Woman (vs man)", "sms": "Received an SMS reminder*",
        "fac_n": "*Appointments booked 3+ days ahead only, within bands of waiting time",
        "ve_t": "Age and programme enrolment explain about a sixth of the differences between neighbourhoods",
        "ve_s": "Share of all observed differences explained (chance included), with bias-corrected 95% CI",
        "age": "Age", "age_programme": "Age + programme", "wait": "Waiting time (service)", "all": "Age + programme + waiting time",
        "age_programme_sex": "Age + programme + sex"},
 "he": {"age_t": "בני 12 עד 29 מחמיצים בערך פי 1.7 מבני 65 ומעלה",
        "age_s": "שיעור אי-הגעה לפי קבוצת גיל, בהגדרה המומלצת, עם רווח סמך 95%", "city": "כל העיר",
        "age_x": "קבוצת גיל", "rate": "שיעור אי-הגעה (%)",
        "fac_t": "רישום לתוכנית הסיוע ותזכורת SMS קשורים לאי-הגעה; למין אין הבדל ברור",
        "fac_s": "הפרש באי-הגעה בנקודות אחוז, עם רווח סמך 95%",
        "crude": "גולמי", "adjusted": "מתוקנן לגיל (SMS: גם לזמן המתנה)", "joint_model": "במודל המשותף",
        "sch": "רשום ל-Bolsa Família", "fem": "אישה (לעומת גבר)", "sms": "קיבל תזכורת SMS*",
        "fac_n": "*רק תורים שנקבעו 3 ימים או יותר מראש, בתוך טווחי זמן המתנה",
        "ve_t": "גיל ורישום לתוכנית מסבירים כשישית מההבדלים בין השכונות",
        "ve_s": "חלק מכל ההבדלים הנצפים שמוסבר (כולל מקרה), עם רווח סמך 95% מתוקן הטיה",
        "age": "גיל", "age_programme": "גיל ותוכנית", "wait": "זמן המתנה (שירות)", "all": "גיל, תוכנית וזמן המתנה",
        "age_programme_sex": "גיל, תוכנית ומין"},
}
BLUE, GREY, TEXT, TEXT2, GRID = "#257de0", "#9c9c9c", "#191919", "#666666", "#e6e6e6"


def _axes(ax):
    for sp in ("top", "right", "left"):
        ax.spines[sp].set_visible(False)
    ax.spines["bottom"].set_color(GRID)
    ax.tick_params(colors=TEXT2, length=0)
    ax.grid(axis="x", color=GRID, lw=0.8)
    ax.set_axisbelow(True)


def _title(fig, t, s, rtl):
    x, ha = (0.98, "right") if rtl else (0.02, "left")
    fig.text(x, 0.97, t, ha=ha, va="top", fontsize=12.5, fontweight="bold", color=TEXT)
    fig.text(x, 0.91, s, ha=ha, va="top", fontsize=9.5, color=TEXT2)


def charts(age, factors, hood, summary, out, lang="en"):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    L, rtl = T[lang], lang == "he"
    # 1. age gradient
    fig, ax = plt.subplots(figsize=(9, 4.6), dpi=150)
    _axes(ax)
    ax.grid(axis="x", visible=False)
    ax.grid(axis="y", color=GRID, lw=0.8)
    city = summary["city_rate_pct"]
    xs = np.arange(len(age))
    col = [BLUE if r >= city else GREY for r in age.rate]
    ax.vlines(xs, age.low, age.high, color=col, lw=2)
    ax.scatter(xs, age.rate, s=70, color=col, zorder=3)
    for xi, r in zip(xs, age.rate):
        ax.text(xi + 0.12, r, f"{r:.1f}%", va="center", fontsize=9, color=TEXT)
    ax.axhline(city, color=TEXT2, lw=1, ls="--")
    ax.text(len(age) - 0.5, city + 0.4, f"{L['city']}: {city:.1f}%", ha="right", fontsize=9, color=TEXT2)
    ax.set_xticks(xs, age.age_group)
    ax.set_xlabel(L["age_x"], color=TEXT2)
    ax.set_ylabel(L["rate"], color=TEXT2)
    ax.set_ylim(15, 40)
    _title(fig, L["age_t"], L["age_s"], rtl)
    fig.tight_layout(rect=(0, 0, 1, 0.86))
    fig.savefig(os.path.join(out, "fig_age.png"))
    plt.close(fig)
    # 2. factor differences
    fig, ax = plt.subplots(figsize=(9, 4.6), dpi=150)
    _axes(ax)
    kinds = ["crude", "adjusted", "joint_model"]
    shades = {"crude": "#a9cdf5", "adjusted": "#6aa6ea", "joint_model": BLUE}
    yl = []
    for gi, v in enumerate(["sch", "sms", "fem"]):
        for ki, k in enumerate(kinds):
            r = factors[(factors.variable == v) & (factors.estimate == k)].iloc[0]
            yy = -(gi * 4 + ki)
            ax.hlines(yy, r.low, r.high, color=shades[k], lw=2)
            ax.scatter(r.diff_pp, yy, s=55, color=shades[k], zorder=3, label=L[k] if gi == 0 else None)
            ax.text(max(r.high, r.diff_pp) + 0.25, yy, f"{r.diff_pp:+.1f}", va="center", fontsize=8.5, color=TEXT)
        yl.append((-(gi * 4 + 1), L[v]))
    ax.axvline(0, color=TEXT2, lw=1)
    ax.set_yticks([p for p, _ in yl], [t for _, t in yl], color=TEXT, fontsize=9.5)
    if rtl:
        ax.yaxis.tick_right()
    ax.legend(frameon=False, fontsize=8.5, markerfirst=not rtl, loc="lower right" if not rtl else "lower left", ncol=3,
              bbox_to_anchor=(1, 1.0) if not rtl else (0, 1.0))
    fig.text(0.98 if rtl else 0.02, 0.02, L["fac_n"], ha="right" if rtl else "left", fontsize=8, color=TEXT2)
    _title(fig, L["fac_t"], L["fac_s"], rtl)
    fig.tight_layout(rect=(0, 0.05, 1, 0.8))
    fig.savefig(os.path.join(out, "fig_factors.png"))
    plt.close(fig)
    # 3. variance explained
    fig, ax = plt.subplots(figsize=(9, 3.8), dpi=150)
    _axes(ax)
    h = hood[hood.adjusted_for.isin(SETS)].reset_index(drop=True)
    ys = -np.arange(len(h))
    col = [BLUE if a == "age_programme" else GREY for a in h.adjusted_for]
    ax.barh(ys, h.variance_explained_pct, color=col, height=0.55)
    err = np.clip([h.variance_explained_pct - h.ve_basic_low, h.ve_basic_high - h.variance_explained_pct], 0, None)
    ax.errorbar(h.variance_explained_pct, ys, xerr=err,
                fmt="none", ecolor=TEXT2, lw=1, capsize=3)
    for yy, r in zip(ys, h.itertuples()):
        ax.text(max(r.ve_basic_high, 0) + 1, yy, f"{r.variance_explained_pct:.0f}%", va="center", fontsize=9, color=TEXT)
    ax.axvline(0, color=TEXT2, lw=1)
    ax.set_yticks(ys, [L[a] for a in h.adjusted_for], color=TEXT, fontsize=9.5)
    if rtl:
        ax.yaxis.tick_right()
    ax.set_xlim(min(-10, h.ve_basic_low.min() - 2), max(40, h.ve_basic_high.max() + 10))
    _title(fig, L["ve_t"], L["ve_s"], rtl)
    fig.tight_layout(rect=(0, 0, 1, 0.8))
    fig.savefig(os.path.join(out, "fig_explained.png"))
    plt.close(fig)


def charts_from_csv(out, lang, chart_dir=None):
    """Redraw the charts from the tables a run wrote (e.g. in another language)."""
    age = pd.read_csv(os.path.join(out, "age.csv"))
    factors = pd.read_csv(os.path.join(out, "factors.csv"))
    hood = pd.read_csv(os.path.join(out, "neighbourhood_adjustment.csv"))
    with open(os.path.join(out, "summary.json")) as fh:
        summary = json.load(fh)
    os.makedirs(chart_dir or out, exist_ok=True)
    charts(age, factors, hood, summary, chart_dir or out, lang)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    out = sys.argv[2] if len(sys.argv) > 2 else "output_subanalysis"
    B = int(sys.argv[3]) if len(sys.argv) > 3 else 1000
    lang = sys.argv[4] if len(sys.argv) > 4 else "en"
    age, factors, hood, summary = run(sys.argv[1], out, B, lang)
    print(age.round(1).to_string(index=False))
    print(factors.round(2).to_string(index=False))
    print(hood.round(2).to_string(index=False))
