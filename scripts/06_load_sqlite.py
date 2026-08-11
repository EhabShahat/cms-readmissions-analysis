import shutil
import sqlite3
import tempfile
import warnings
from pathlib import Path

import pandas as pd

warnings.filterwarnings("ignore")
ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "data/clean/hrrp.db"

panel = pd.read_csv(ROOT / "data/clean/hrrp_panel.csv")
hy = pd.read_csv(ROOT / "data/clean/hospital_year.csv")

tmp = Path(tempfile.gettempdir()) / "hrrp.build.db"
tmp.unlink(missing_ok=True)

with sqlite3.connect(tmp) as con:
    panel.to_sql("measure_year", con, index=False)
    hy.to_sql("hospital_year", con, index=False)
    hospital = (panel.sort_values("year")
                     .groupby("ccn", as_index=False).last()
                     [["ccn", "hospital_name", "hospital_type", "ownership",
                       "ownership_group", "beds", "bed_band", "state", "lat", "lon"]])
    hospital.to_sql("hospital", con, index=False)
    cur = con.cursor()
    for stmt in [
        "CREATE INDEX ix_my ON measure_year(ccn, year, measure)",
        "CREATE INDEX ix_my_year ON measure_year(year, measure)",
        "CREATE INDEX ix_hy ON hospital_year(ccn, year)",
        "CREATE UNIQUE INDEX ix_h ON hospital(ccn)",
    ]:
        cur.execute(stmt)
    con.commit()
    counts = {t: con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
              for t in ["measure_year", "hospital_year", "hospital"]}

shutil.copyfile(tmp, DB)
tmp.unlink(missing_ok=True)
for t, n in counts.items():
    print(f"{t:15} {n:>7,}")
print(f"\nwritten to {DB.relative_to(ROOT)}")
