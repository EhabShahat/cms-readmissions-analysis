import glob
import re
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")
ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data/raw"
CLEAN = ROOT / "data/clean"
CLEAN.mkdir(parents=True, exist_ok=True)

CORE3 = ["AMI", "HF", "PN"]

DUPLICATE_YEARS = {2017}
FIELDS = {
    "Excess Readmission Ratio": "err",
    "Predicted Readmission Rate": "predicted_rate",
    "Expected Readmission Rate": "expected_rate",
    "Number of Discharges": "discharges",
    "Number of Readmissions": "readmissions",
}

OWNERSHIP_GROUP = {
    "Government - Hospital District or Authority": "Government",
    "Government - Local": "Government",
    "Government - State": "Government",
    "Government - Federal": "Government",
    "Voluntary non-profit - Private": "Non-profit",
    "Voluntary non-profit - Church": "Non-profit",
    "Voluntary non-profit - Other": "Non-profit",
    "Proprietary": "For-profit",
    "Physician": "For-profit",
    "Tribal": "Government",
}


def melt_year(path):
    year = int(re.search(r"(\d{4})", path.name).group(1))
    if year in DUPLICATE_YEARS:
        print(f"skipping {year}: duplicate of the previous year (see DUPLICATE_YEARS)")
        return None
    df = pd.read_csv(path, index_col=0).drop_duplicates()

    df["ccn"] = df["Hospital"].str.extract(r"\((\d{5,6})\)\s*$")[0]
    df["hospital_name"] = df["Hospital"].str.replace(r"\s*\(\d{5,6}\)\s*$", "", regex=True)
    df = df[df["ccn"].notna()].copy()

    measures = sorted({re.match(r"(READM-30-[A-Z-]+) \(", c).group(1)
                       for c in df.columns if c.startswith("READM")})

    keep = ["ccn", "hospital_name", "Hospital Type", "Hospital Ownership",
            "Beds", "State", "Lat", "Lon"]
    frames = []
    for m in measures:
        short = m.replace("READM-30-", "")
        block = df[keep].copy()
        block["year"] = year
        block["measure"] = short
        for src, dest in FIELDS.items():
            col = f"{m} ({src})"
            block[dest] = pd.to_numeric(df[col], errors="coerce") if col in df else np.nan
        frames.append(block)

    out = pd.concat(frames, ignore_index=True)
    return out.rename(columns={"Hospital Type": "hospital_type",
                               "Hospital Ownership": "ownership",
                               "Beds": "beds", "State": "state",
                               "Lat": "lat", "Lon": "lon"})


def build_panel():
    parts = [melt_year(p) for p in sorted((RAW / "hrrp").glob("*.csv"))]
    panel = pd.concat([x for x in parts if x is not None], ignore_index=True)

    before = len(panel)
    panel = panel[panel["err"].notna()].copy()
    print(f"dropped {before - len(panel):,} rows with no published ERR "
          f"(measure not offered by that hospital)")

    panel["ownership_group"] = panel["ownership"].map(OWNERSHIP_GROUP).fillna("Other")
    panel["core3"] = panel["measure"].isin(CORE3)
    panel["counts_suppressed"] = panel["discharges"].isna()
    panel["penalised_on_measure"] = panel["err"] > 1.0

    panel["bed_band"] = pd.cut(panel["beds"], [-1, 49, 99, 199, 399, 1e9],
                               labels=["<50", "50-99", "100-199", "200-399", "400+"]).astype(str)
    panel.loc[panel["beds"].isna(), "bed_band"] = "unknown"

    panel["expected_pctile"] = (panel.groupby(["year", "measure"])["expected_rate"]
                                     .rank(pct=True))
    return panel


def add_hcahps(hosp_year):
    h = pd.read_csv(RAW / "hcahps_care_transition.csv")

    merged = hosp_year.merge(h[["ccn", "year", "care_transition", "overall_rating", "surveys"]],
                             on=["ccn", "year"], how="left")
    hit = merged["care_transition"].notna().mean()
    print(f"HCAHPS care-transition score matched on {hit:.1%} of hospital-years")
    return merged


def main():
    panel = build_panel()
    panel.to_csv(CLEAN / "hrrp_panel.csv", index=False)

    core = panel[panel["core3"]].copy()
    core["w"] = core["discharges"].fillna(core.groupby(["year", "measure"])["discharges"]
                                              .transform("median"))

    def wmean(g):
        return np.average(g["err"], weights=g["w"]) if g["w"].sum() > 0 else np.nan

    hy = (core.groupby(["ccn", "year"])
              .apply(lambda g: pd.Series({
                  "err_core3_wtd": wmean(g),
                  "err_core3_mean": g["err"].mean(),
                  "measures_reported": g["measure"].nunique(),
                  "discharges_core3": g["discharges"].sum(min_count=1),
                  "readmissions_core3": g["readmissions"].sum(min_count=1),
                  "expected_pctile_mean": g["expected_pctile"].mean(),
                  "any_suppressed": bool(g["counts_suppressed"].any()),
              }))
              .reset_index())

    meta = (panel.sort_values("year")
                 .groupby(["ccn", "year"], as_index=False)
                 .first()[["ccn", "year", "hospital_name", "hospital_type", "ownership",
                           "ownership_group", "beds", "bed_band", "state", "lat", "lon"]])
    hy = hy.merge(meta, on=["ccn", "year"], how="left")
    hy["penalised"] = hy["err_core3_wtd"] > 1.0
    hy = add_hcahps(hy)
    hy.to_csv(CLEAN / "hospital_year.csv", index=False)

    assert not panel.duplicated(["ccn", "year", "measure"]).any()
    assert panel.ccn.astype(str).str.fullmatch(r"\d{5,6}").all()
    assert panel.err.between(0.01, 3).all()
    assert not (panel.readmissions > panel.discharges).any()
    assert panel.loc[panel.counts_suppressed, "err"].notna().all()
    assert not hy.duplicated(["ccn", "year"]).any()
    assert hy.groupby("year").err_core3_wtd.mean().between(0.97, 1.03).all()
    assert (hy.err_core3_wtd - hy.err_core3_mean).abs().max() < 0.10
    assert hy[hy.year >= 2014].care_transition.notna().mean() > 0.80

    print(f"\npanel        : {len(panel):,} rows  "
          f"({panel.ccn.nunique():,} hospitals, {panel.year.min()}-{panel.year.max()})")
    print(f"hospital-year: {len(hy):,} rows")
    print(f"suppressed counts but ERR published: "
          f"{panel.counts_suppressed.sum():,} rows ({panel.counts_suppressed.mean():.1%})")
    print("\nmeasures per year:")
    print(panel.groupby("year")["measure"].nunique().to_string())


if __name__ == "__main__":
    main()
