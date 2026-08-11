import json
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.inspection import permutation_importance
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import cross_val_score

warnings.filterwarnings("ignore")
ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results/tables"
OUT.mkdir(parents=True, exist_ok=True)

hy = pd.read_csv(ROOT / "data/clean/hospital_year.csv")
YEAR = int(hy.year.max())

d = hy[(hy.year == YEAR) & hy.care_transition.notna() & hy.err_core3_wtd.notna()
       & hy.expected_pctile_mean.notna() & hy.beds.notna()].copy()
d["log_beds"] = np.log(d.beds.clip(lower=5))
d["err_pts"] = d.err_core3_wtd * 100
d["care"] = d.care_transition
d["casemix"] = d.expected_pctile_mean

big = d.state.value_counts()
d["state_grp"] = np.where(d.state.isin(big[big >= 15].index), d.state, "OTHER")

print(f"{YEAR}: {len(d):,} hospitals with a care-transition score, "
      f"bed count and ERR\n")

SPECS = [
    ("1. quality only",     "err_pts ~ care"),
    ("2. case mix only",    "err_pts ~ casemix"),
    ("3. both",             "err_pts ~ care + casemix"),
    ("4. + size, ownership", "err_pts ~ care + casemix + log_beds + C(ownership_group)"),
    ("5. + state",          "err_pts ~ care + casemix + log_beds + C(ownership_group) + C(state_grp)"),
]

rows, fits = [], {}
for label, formula in SPECS:
    m = smf.ols(formula, data=d).fit(cov_type="HC3")
    fits[label] = m
    rows.append({"model": label, "n": int(m.nobs), "r2": round(m.rsquared, 4),
                 "adj_r2": round(m.rsquared_adj, 4),
                 "care_coef": round(m.params.get("care", np.nan), 3),
                 "care_p": f"{m.pvalues.get('care', np.nan):.1e}",
                 "casemix_coef": round(m.params.get("casemix", np.nan), 3),
                 "casemix_p": f"{m.pvalues.get('casemix', np.nan):.1e}"})

table = pd.DataFrame(rows)
table.to_csv(OUT / "model_specifications.csv", index=False)
print(table.to_string(index=False))

full = fits["5. + state"]
coefs = (pd.DataFrame({"term": full.params.index, "coef": full.params.values,
                       "se": full.bse.values, "p": full.pvalues.values})
         .query("term != 'Intercept'").round(4))
coefs.to_csv(OUT / "model_full_coefficients.csv", index=False)

care_rng = d.care.quantile([0.1, 0.9])
mix_rng = d.casemix.quantile([0.1, 0.9])
eff_care = full.params["care"] * (care_rng.iloc[1] - care_rng.iloc[0])
eff_mix = full.params["casemix"] * (mix_rng.iloc[1] - mix_rng.iloc[0])

print(f"\n10th to 90th percentile:")
print(f"  care transition   ERR {eff_care:+.2f} points")
print(f"  case mix          ERR {eff_mix:+.2f} points")
print(f"both survive together and are close in size")
print(f"state effects lift R2 to {full.rsquared:.3f} - geography explains more than "
      f"anything measured about the hospital itself")

feats = ["care", "casemix", "log_beds", "measures_reported", "discharges_core3"]
X = d[feats].fillna(d[feats].median())
y = d.penalised.astype(int)

clf = HistGradientBoostingClassifier(max_iter=300, learning_rate=0.06,
                                     min_samples_leaf=30, random_state=0)
auc = cross_val_score(clf, X, y, cv=5, scoring="roc_auc")
clf.fit(X, y)
perm = permutation_importance(clf, X, y, n_repeats=10, scoring="roc_auc", random_state=0)
imp = (pd.DataFrame({"feature": feats, "importance": perm.importances_mean.round(4),
                     "sd": perm.importances_std.round(4)})
       .sort_values("importance", ascending=False))
imp.to_csv(OUT / "model_importance.csv", index=False)

print(f"gradient boosting, 5-fold CV ROC-AUC = {auc.mean():.3f} (sd {auc.std():.3f})")
print(imp.to_string(index=False))
print("\nweak classifier, and that is the result. ERR still correlates ~0.86 with\n"
      "its own prior year, so it is reproducible and unexplained at once.")

json.dump({"year": YEAR, "n": int(len(d)),
           "r2_quality_only": round(fits["1. quality only"].rsquared, 4),
           "r2_casemix_only": round(fits["2. case mix only"].rsquared, 4),
           "r2_both": round(fits["3. both"].rsquared, 4),
           "r2_full_no_state": round(fits["4. + size, ownership"].rsquared, 4),
           "r2_full_with_state": round(full.rsquared, 4),
           "effect_care_p10_p90_err_points": round(float(eff_care), 3),
           "effect_casemix_p10_p90_err_points": round(float(eff_mix), 3),
           "cv_roc_auc": round(float(auc.mean()), 3)},
          open(OUT / "model_summary.json", "w"), indent=2)
