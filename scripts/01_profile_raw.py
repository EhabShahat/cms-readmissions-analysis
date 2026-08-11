import glob
import re
import warnings
from pathlib import Path

import pandas as pd

warnings.filterwarnings("ignore")
ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data/raw/hrrp"
OUT = ROOT / "results/tables"
OUT.mkdir(parents=True, exist_ok=True)

MEASURE_RE = re.compile(r"(READM-30-[A-Z-]+) \(")


def load_year(path):
    y = int(re.search(r"(\d{4})", path.name).group(1))
    df = pd.read_csv(path, index_col=0)
    n_before = len(df)
    df = df.drop_duplicates()
    return y, df, n_before - len(df)


def measures_in(df):
    return sorted({MEASURE_RE.match(c).group(1) for c in df.columns if c.startswith("READM")})


def main():
    year_rows, identity_rows = [], []

    for path in sorted(RAW.glob("*.csv")):
        year, df, dropped = load_year(path)
        meas = measures_in(df)

        ccn = df["Hospital"].str.extract(r"\((\d{5,6})\)\s*$")[0]

        year_rows.append({
            "year": year,
            "rows": len(df),
            "exact_dupes_dropped": dropped,
            "hospitals": df["Hospital"].nunique(),
            "ccn_parsed": int(ccn.notna().sum()),
            "ccn_unique": int(ccn.nunique()),
            "n_measures": len(meas),
            "measures": " ".join(m.replace("READM-30-", "") for m in meas),
            "beds_missing_pct": round(df["Beds"].isna().mean() * 100, 2),
            "ownership_categories": df["Hospital Ownership"].nunique(),
        })

        for m in meas:
            err = pd.to_numeric(df[f"{m} (Excess Readmission Ratio)"], errors="coerce")
            pred = pd.to_numeric(df[f"{m} (Predicted Readmission Rate)"], errors="coerce")
            exp = pd.to_numeric(df[f"{m} (Expected Readmission Rate)"], errors="coerce")
            ok = err.notna() & pred.notna() & exp.notna() & (exp > 0)
            if not ok.any():
                continue
            gap = (err[ok] - pred[ok] / exp[ok]).abs()
            identity_rows.append({
                "year": year,
                "measure": m.replace("READM-30-", ""),
                "n": int(ok.sum()),
                "max_abs_gap": round(float(gap.max()), 6),
                "pct_within_0.001": round(float((gap < 0.001).mean() * 100), 1),
            })

    years = pd.DataFrame(year_rows)
    identity = pd.DataFrame(identity_rows)
    years.to_csv(OUT / "profile_hrrp_years.csv", index=False)
    identity.to_csv(OUT / "profile_err_identity.csv", index=False)

    print(years.to_string(index=False))
    print()
    print("ERR = predicted / expected, by year:")
    print(identity.groupby("year")
                  .agg(observations=("n", "sum"),
                       worst_gap=("max_abs_gap", "max"),
                       min_pct_within_0_001=("pct_within_0.001", "min"))
                  .to_string())
    print("\nIdentity is exact from 2016. Before that CMS published the component\n"
      "rates to 1dp, so the quotient is two rounded numbers. Use the published\n"
      "ERR for 2013-2015, do not recompute it.")


if __name__ == "__main__":
    main()
