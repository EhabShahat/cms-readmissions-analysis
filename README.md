# Medicare readmissions penalty, 2013-2023

Ehab Shahat, Ahmed Hosam and Raed Awad.

CMS Hospital Readmissions Reduction Program. 3,401 hospitals, 127,662 rows,
eleven years. Public data, no patient records.

## The finding

Heart attack readmissions fell from 19.1% to 14.6%. A 24% drop across the whole
US hospital system in a decade. Heart failure fell 14%, pneumonia 8%.

Over the same eleven years the share of hospitals penalised went from 48.5% to
48.8%.

![rates fell, penalty share did not](figures/01_rates_fell_penalty_did_not.png)

The Excess Readmission Ratio divides a hospital's rate by the rate CMS expects
for its patients that same year. The average is 1.00 by construction, so half of
all hospitals sit above it forever. The measure cannot show progress.

We started with "who gets penalised", ran it by year to see if the gaps were
closing, and the share would not move. We assumed we had broken the groupby.

## What it measures

Both of these are true.

Worst quintile on the patient-reported care transition score: penalised 66.9% of
the time. Best quintile: 35.8%.

Ranked by CMS's own expected rate, its view of how sick the patients are: bottom
decile penalised 43%, top decile 66%. Complete risk adjustment would make this
flat.

![case mix](figures/02_casemix_gradient.png)

The two correlate at -0.29 so neither settles it alone. Fitted jointly both
survive. 10th to 90th percentile moves ERR -2.4 points on care transition, +1.3
on case mix. Both, roughly equally.

## Geography beats both

Massachusetts 84.6% penalised, Iowa 9.7%. Adding state doubles R² from 0.095 to
0.192, more than quality, case mix, size and ownership combined. Massachusetts
scores above average on care transition, so it isn't that they discharge people
badly. We don't know what it is.

## Unexplained, not random

Everything above explains 19% of the variation. Gradient boosting gets AUC 0.597.

But a hospital's ERR correlates 0.86 with its own ERR the year before.
Reproducible and unexplained at once, so something real is driving it that isn't
in this data. Over six years 52.6% of hospitals cross the 1.0 line at least once.

## Data

CMS Provider Data Catalog, public domain, via the
[klocey/hospitals-data-archive](https://github.com/klocey/hospitals-data-archive)
mirror at `4f6aeaa`, because the CMS API only serves the current release.

CMS defines ERR as predicted ÷ expected. That holds to 7e-5 on all 127,662 rows
from 2016 on, and to 5e-5 on 18 rows pulled live from the API
(`data/raw/api_check/`). Before 2016 it looks broken and isn't: CMS published the
component rates to 1dp back then. We spent a while assuming the mirror was
corrupt before checking the precision.

Two defects in the archive:

- 2018 has every row duplicated. Dropped on read.
- 2017 is byte-identical to 2016, same content hash. Different discharge windows,
  so one is a copy. Can't tell which, so 2017 is out.

18% of rows have counts suppressed but still carry an ERR. Kept and flagged,
since dropping them deletes the smallest hospitals.

## What we don't trust

- Descriptive only. Nothing here shows cause.
- The case-mix gradient could be incomplete risk adjustment, worse care in
  under-resourced hospitals, or post-discharge factors nobody controls.
- Care transition is a proxy. HCAHPS response rate is ~25%.
- National rates come from CMS predicted rates, which are shrunk. We wouldn't
  defend the second decimal.
- 3,401 hospitals is not all US hospitals, only HRRP reporters.

Next step is county deprivation data (Census, AHRQ SVI). If it absorbs the state
effects that's close to a finding on its own.

## Running it

```bash
pip install -r requirements.txt
python scripts/01_profile_raw.py
python scripts/02_build_panel.py
```

Run them in order, 01 to 08. Each reads what the one before it wrote. About 90
seconds end to end.

```
scripts/   01 profile, 02 panel, 03 analysis, 04 model,
           05 figures, 06 sqlite, 07 excel, 08 dashboard
sql/       same headline numbers in SQL, as a check on the pandas
figures/   8 charts
results/   hrrp_analysis.xlsx (every table, one sheet each) + dashboard.html
```

`analysis.ipynb` walks through it with the code visible.
