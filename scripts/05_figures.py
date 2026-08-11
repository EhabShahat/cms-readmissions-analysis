import warnings
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.ticker import PercentFormatter

warnings.filterwarnings("ignore")
ROOT = Path(__file__).resolve().parents[1]
T = ROOT / "results/tables"
FIG = ROOT / "figures"
FIG.mkdir(parents=True, exist_ok=True)

BLUE, RED, GREY, GREEN = "#31688e", "#b5451e", "#8d99a6", "#2f7d5b"

plt.rcParams.update({
    "figure.dpi": 150, "savefig.dpi": 150, "savefig.bbox": "tight",
    "font.size": 10, "axes.titlesize": 12, "axes.titleweight": "bold",
    "axes.titlelocation": "left", "axes.grid": True, "axes.axisbelow": True,
    "grid.color": "#e6e8eb", "grid.linewidth": 0.8,
    "axes.edgecolor": "#c9ced4", "figure.facecolor": "white",
    "legend.frameon": False,
})


def tidy(ax, note=None):
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    if note:
        ax.set_title(ax.get_title(loc="left"), loc="left", pad=28)
        ax.text(0, 1.015, note, transform=ax.transAxes, fontsize=9,
                color="#6b7480", va="bottom")


def done(fig, name):
    fig.savefig(FIG / f"{name}.png", facecolor="white")
    plt.close(fig)
    print("  ", name + ".png")


panel = pd.read_csv(ROOT / "data/clean/hrrp_panel.csv")
hy = pd.read_csv(ROOT / "data/clean/hospital_year.csv")
YEAR = int(hy.year.max())
print("figures:")

q1 = pd.read_csv(T / "q1_rates_vs_penalty.csv")
fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.5, 5))
for m, c in zip(["AMI", "HF", "PN"], [BLUE, RED, GREEN]):
    ax1.plot(q1.year, q1[m], marker="o", ms=4, lw=2, color=c, label=m)
    ax1.annotate(f" {m}", (q1.year.iloc[-1], q1[m].iloc[-1]), color=c,
                 fontsize=9, va="center", fontweight="bold")
ax1.set_ylabel("30-day readmission rate (%)")
ax1.set_xlim(q1.year.min() - 0.3, q1.year.max() + 1.4)
ax1.set_title("Readmissions fell")
tidy(ax1, "Volume-weighted national rate, from CMS predicted rates")

ax2.plot(q1.year, q1.pct_hospitals_penalised, marker="o", ms=5, lw=2.4, color=RED)
ax2.axhline(50, color=GREY, ls="--", lw=1)
ax2.set_ylim(0, 100)
ax2.set_ylabel("% of hospitals with ERR above 1.0")
ax2.text(q1.year.min(), 53, "half of all hospitals", color=GREY, fontsize=9)
ax2.set_title("The share penalised did not")
tidy(ax2, "Excess Readmission Ratio is relative to the same year's average")
fig.suptitle("The penalty metric cannot show progress, because it is scored against a moving average",
             x=0.02, ha="left", fontsize=13.5, fontweight="bold")
fig.tight_layout(rect=(0, 0, 1, 0.94))
done(fig, "01_rates_fell_penalty_did_not")

dec = pd.read_csv(T / "q3_casemix_deciles.csv")
fig, ax = plt.subplots(figsize=(9.5, 5.2))
cols = [RED if v > 50 else BLUE for v in dec.pct_over_1]
ax.bar(dec.expected_decile, dec.pct_over_1, color=cols, width=0.68)
ax.axhline(50, color="#404950", lw=1.2, ls="--")
for x, v in zip(dec.expected_decile, dec.pct_over_1):
    ax.text(x, v + 1, f"{v:.0f}", ha="center", fontsize=9)
ax.set_xticks(dec.expected_decile)
ax.set_xlabel("Decile of CMS's own expected readmission rate\n"
              "(1 = healthiest patients, 10 = sickest)")
ax.set_ylabel("% of hospitals penalised on heart failure")
ax.set_ylim(0, 78)
ax.set_title("Hospitals with the sickest patients are penalised half again as often")
tidy(ax, f"Heart failure, {YEAR}. Risk adjustment is supposed to remove this gradient")
done(fig, "02_casemix_gradient")

care = pd.read_csv(T / "q3_care_transition.csv")
fig, ax = plt.subplots(figsize=(9.5, 5.2))
ax.bar(care.care_quintile, care.pct_penalised, color=BLUE, width=0.62)
for x, v in zip(range(len(care)), care.pct_penalised):
    ax.text(x, v + 1, f"{v:.0f}", ha="center", fontsize=9)
ax.axhline(50, color=GREY, ls="--", lw=1)
ax.set_xlabel("Quintile of patient-reported care transition score")
ax.set_ylabel("% of hospitals penalised")
ax.set_ylim(0, 78)
ax.set_title("But it also tracks something real about how people are discharged")
tidy(ax, "HCAHPS care transition asks patients if they understood their medicines "
         f"and next steps, {YEAR}")
done(fig, "03_care_transition")

d = hy[(hy.year == YEAR) & hy.care_transition.notna() & hy.expected_pctile_mean.notna()]
fig, axes = plt.subplots(1, 2, figsize=(12.5, 5))
for ax, x, lab, col in [(axes[0], "care_transition", "Care transition score", BLUE),
                        (axes[1], "expected_pctile_mean",
                         "Case-mix percentile (CMS expected rate)", RED)]:
    ax.scatter(d[x], d.err_core3_wtd, s=7, alpha=0.28, color=col, edgecolors="none")
    z = np.polyfit(d[x], d.err_core3_wtd, 1)
    xs = np.linspace(d[x].min(), d[x].max(), 50)
    ax.plot(xs, np.polyval(z, xs), color="#1c2430", lw=2)
    ax.axhline(1.0, color=GREY, ls="--", lw=1)
    ax.set_xlabel(lab)
    ax.set_ylabel("Excess Readmission Ratio")
    ax.set_ylim(0.85, 1.20)
    r = d[x].corr(d.err_core3_wtd)
    ax.set_title(f"r = {r:+.2f}")
    tidy(ax)
fig.suptitle("Both explanations are true, and they are entangled with each other",
             x=0.02, ha="left", fontsize=13.5, fontweight="bold")
fig.tight_layout(rect=(0, 0, 1, 0.93))
done(fig, "04_quality_vs_casemix")

st = pd.read_csv(T / "q2_by_state.csv").sort_values("pct_penalised")
fig, ax = plt.subplots(figsize=(9, 9))
cols = [RED if v > 50 else BLUE for v in st.pct_penalised]
ax.barh(st.state, st.pct_penalised, color=cols, height=0.72)
ax.axvline(50, color="#404950", lw=1.2, ls="--")
ax.set_xlabel("% of hospitals penalised")
ax.set_ylabel("")
ax.grid(axis="y", visible=False)
ax.tick_params(labelsize=8)
ax.set_title("Geography beats everything measured about the hospital itself")
tidy(ax, f"{YEAR}, states with 20 or more hospitals. Massachusetts "
         f"{st.pct_penalised.max():.0f}%, Iowa {st.pct_penalised.min():.0f}%")
done(fig, "05_by_state")

spec = pd.read_csv(T / "model_specifications.csv")
fig, ax = plt.subplots(figsize=(9.5, 5))
ax.bar(range(len(spec)), spec.r2, color=[GREY, GREY, BLUE, BLUE, RED], width=0.62)
for i, v in enumerate(spec.r2):
    ax.text(i, v + 0.004, f"{v:.3f}", ha="center", fontsize=9.5)
ax.set_xticks(range(len(spec)))
ax.set_xticklabels([s.split(". ", 1)[1] for s in spec.model], rotation=18, ha="right")
ax.set_ylabel("R² (share of variation in ERR explained)")
ax.set_ylim(0, 0.26)
ax.set_title("Four fifths of the variation in who gets penalised is unexplained")
tidy(ax, f"OLS on {int(spec.n.iloc[0]):,} hospitals, {YEAR}. Adding state doubles "
         "the fit; everything hospital-level combined explains under 10%")
done(fig, "06_variance_explained")

vol = pd.read_csv(T / "q4_volume.csv")
fig, ax1 = plt.subplots(figsize=(9.5, 5.2))
x = np.arange(len(vol))
ax1.bar(x, vol.sd_of_err, color="#a8c4d9", width=0.6)
ax1.set_ylabel("Spread of ERR (standard deviation)", color=BLUE)
ax1.set_xticks(x)
ax1.set_xticklabels([f"{q}\n(median {int(m)} discharges)"
                     for q, m in zip(vol.volume_quintile, vol.median_discharges)],
                    fontsize=8.5)
ax2 = ax1.twinx()
ax2.plot(x, vol.pct_over_1, color=RED, lw=2.4, marker="o", ms=6)
ax2.set_ylabel("% penalised", color=RED)
ax2.set_ylim(40, 68)
ax2.grid(False)
ax2.spines["top"].set_visible(False)
for xi, v in zip(x, vol.pct_over_1):
    ax2.text(xi, v + 0.9, f"{v:.0f}%", ha="center", color=RED, fontsize=9.5)
ax1.set_title("Small hospitals are pulled towards the average, and still land above it")
tidy(ax1, "Heart failure by discharge volume. Narrow spread is CMS's shrinkage working as designed")
fig.tight_layout()
done(fig, "07_volume_shrinkage")

w = hy.pivot_table(index="ccn", columns="year", values="err_core3_wtd")
s = w[[YEAR - 1, YEAR]].dropna()
fig, ax = plt.subplots(figsize=(6.8, 6.4))
ax.scatter(s[YEAR - 1], s[YEAR], s=7, alpha=0.3, color=BLUE, edgecolors="none")
lim = [0.82, 1.24]
ax.plot(lim, lim, color="#1c2430", lw=1.2)
ax.axhline(1, color=RED, ls="--", lw=1)
ax.axvline(1, color=RED, ls="--", lw=1)
ax.set_xlim(lim)
ax.set_ylim(lim)
ax.set_xlabel(f"ERR in {YEAR-1}")
ax.set_ylabel(f"ERR in {YEAR}")
ax.set_title(f"Highly reproducible (r = {s[YEAR-1].corr(s[YEAR]):.2f}) - "
             "and mostly unexplained")
tidy(ax, "Red lines are the penalty threshold. The two off-diagonal quadrants "
         "are hospitals that flipped")
done(fig, "08_year_on_year_stability")

print("\nwritten to figures/")
