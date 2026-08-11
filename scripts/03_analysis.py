import warnings
from pathlib import Path

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")
pd.set_option("display.width", 200)

ROOT = Path(__file__).resolve().parents[1]
CLEAN = ROOT / "data/clean"
OUT = ROOT / "results/tables"
OUT.mkdir(parents=True, exist_ok=True)

panel = pd.read_csv(CLEAN / "hrrp_panel.csv")
hy = pd.read_csv(CLEAN / "hospital_year.csv")
core = panel[panel.core3].copy()


def save(df, name):
    df.to_csv(OUT / f"{name}.csv", index=False)
    return df


def head(t):
    print("\n" + "=" * 78 + f"\n{t}\n" + "=" * 78)


head("Q1  Did readmissions actually fall - and would the penalty ever show it?")

vol = (core.dropna(subset=["discharges"])
           .groupby(["year", "measure"])
           .apply(lambda g: np.average(g.predicted_rate, weights=g.discharges))
           .unstack().round(2))

pen_share = hy.groupby("year")["penalised"].mean().mul(100).round(1)
err_mean = hy.groupby("year")["err_core3_wtd"].mean().round(4)

q1 = vol.join(pen_share.rename("pct_hospitals_penalised")).join(err_mean.rename("mean_err"))
print(save(q1.reset_index(), "q1_rates_vs_penalty").to_string(index=False))

first, last = vol.index.min(), vol.index.max()
print("\nchange in the underlying rate:")
for m in vol.columns:
    a, b = vol.loc[first, m], vol.loc[last, m]
    print(f"  {m:4} {a:5.2f}% -> {b:5.2f}%   {b-a:+.2f} pts ({(b-a)/a*100:+.1f}%)")
print(f"\nshare of hospitals penalised: {pen_share.loc[first]:.1f}% -> {pen_share.loc[last]:.1f}%")
print("\nERR is scored against the same year's average, so it sits at 1.00 by\n"
      "construction and about half of hospitals are above it every year.")

head("Q2  Who ends up on the wrong side of 1.0?")
latest = hy[hy.year == hy.year.max()]
by_own = (latest.groupby("ownership_group")
                .agg(hospitals=("penalised", "size"),
                     pct_penalised=("penalised", lambda s: round(s.mean() * 100, 1)),
                     mean_err=("err_core3_wtd", "mean")).round(4).reset_index())
by_bed = (latest.groupby("bed_band")
                .agg(hospitals=("penalised", "size"),
                     pct_penalised=("penalised", lambda s: round(s.mean() * 100, 1)),
                     mean_err=("err_core3_wtd", "mean")).round(4).reset_index())
print(save(by_own, "q2_by_ownership").to_string(index=False))
print()
print(save(by_bed, "q2_by_bed_band").to_string(index=False))

by_state = (latest.groupby("state")
                  .agg(hospitals=("penalised", "size"),
                       pct_penalised=("penalised", lambda s: round(s.mean() * 100, 1)),
                       mean_err=("err_core3_wtd", "mean")).round(4)
                  .query("hospitals >= 20").sort_values("pct_penalised", ascending=False))
save(by_state.reset_index(), "q2_by_state")
print("\nstates with 20+ hospitals, worst and best five:")
print(pd.concat([by_state.head(5), by_state.tail(5)]).to_string())

head("Q3  Is it measuring quality, or measuring the patients?")

rows = []
for m in sorted(panel.measure.unique()):
    d = panel[(panel.measure == m) & (panel.year == panel.year.max())]
    if len(d) < 200:
        continue
    rows.append({"measure": m, "n": len(d),
                 "corr_err_vs_expected": round(d.err.corr(d.expected_rate), 3)})
print(save(pd.DataFrame(rows), "q3_casemix_corr").to_string(index=False))

hf = panel[(panel.measure == "HF") & (panel.year == panel.year.max())].copy()
hf["expected_decile"] = pd.qcut(hf.expected_rate, 10, labels=False) + 1
dec = (hf.groupby("expected_decile")
         .agg(hospitals=("err", "size"),
              mean_expected_rate=("expected_rate", "mean"),
              mean_err=("err", "mean"),
              pct_over_1=("penalised_on_measure", lambda s: round(s.mean() * 100, 1)))
         .round(3).reset_index())
print("\nheart failure, by decile of CMS's own expected rate:")
print(save(dec, "q3_casemix_deciles").to_string(index=False))

q = hy[(hy.year == hy.year.max()) & hy.care_transition.notna()].copy()
q["care_quintile"] = pd.qcut(q.care_transition, 5,
                             labels=["worst", "2nd", "3rd", "4th", "best"])
care = (q.groupby("care_quintile")
          .agg(hospitals=("err_core3_wtd", "size"),
               mean_care_transition=("care_transition", "mean"),
               mean_err=("err_core3_wtd", "mean"),
               pct_penalised=("penalised", lambda s: round(s.mean() * 100, 1)))
          .round(3).reset_index())
print("\nby quintile of patient-reported care transition score:")
print(save(care, "q3_care_transition").to_string(index=False))
print(f"\ncorr(ERR, care transition) = {q.err_core3_wtd.corr(q.care_transition):+.3f}")
print(f"corr(care transition, case-mix percentile) = "
      f"{q.care_transition.corr(q.expected_pctile_mean):+.3f}   "
      "<- they are entangled, so 05 fits them jointly")

head("Q4  Is a hospital's ERR stable, or is it noise?")
wide = hy.pivot_table(index="ccn", columns="year", values="err_core3_wtd")
years = sorted(hy.year.unique())
stab = []
for a, b in zip(years[:-1], years[1:]):
    s = wide[[a, b]].dropna()
    stab.append({"from": a, "to": b, "hospitals": len(s), "correlation": round(s[a].corr(s[b]), 3)})
print(save(pd.DataFrame(stab), "q4_stability").to_string(index=False))

recent = [y for y in years if y >= 2018]
pen = hy.pivot_table(index="ccn", columns="year", values="penalised")[recent].dropna()
n = pen.sum(axis=1)
flips = pd.DataFrame([{
    "hospitals_all_years": len(pen),
    "penalised_every_year": int((n == len(recent)).sum()),
    "never_penalised": int((n == 0).sum()),
    "crossed_the_line_at_least_once": int(((n > 0) & (n < len(recent))).sum()),
}])
print("\n" + save(flips, "q4_flips").to_string(index=False))
print(f"\nstable year to year, mean r "
      f"{np.mean([s['correlation'] for s in stab]):.2f}, but over six years more than\n"
      f"half of hospitals cross the threshold at least once")

d = panel[(panel.measure == "HF") & (panel.year == panel.year.max())
          & panel.discharges.notna()].copy()
d["volume_quintile"] = pd.qcut(d.discharges, 5,
                               labels=["smallest", "2nd", "3rd", "4th", "largest"])
volq = (d.groupby("volume_quintile")
          .agg(hospitals=("err", "size"),
               median_discharges=("discharges", "median"),
               sd_of_err=("err", "std"),
               pct_over_1=("penalised_on_measure", lambda s: round(s.mean() * 100, 1)))
          .round(3).reset_index())
print("\nheart failure by discharge volume:")
print(save(volq, "q4_volume").to_string(index=False))
print("\nSmallest hospitals have the narrowest spread, not the widest - that is\n"
      "CMS shrinkage. They still land above 1.0 more often than anyone else.")

print("\ntables written to results/tables/")
