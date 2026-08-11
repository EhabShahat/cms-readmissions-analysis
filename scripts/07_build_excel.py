import warnings
from pathlib import Path

import pandas as pd
from openpyxl import Workbook
from openpyxl.chart import BarChart, LineChart, Reference
from openpyxl.formatting.rule import CellIsRule, ColorScaleRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

warnings.filterwarnings("ignore")
ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results"
OUT.mkdir(exist_ok=True)

F = "Arial"
HDR = PatternFill("solid", fgColor="31688E")
INPUT_FILL = PatternFill("solid", fgColor="FFF2A8")
THIN = Side(style="thin", color="D5D9DE")
BOX = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
h1 = Font(name=F, size=14, bold=True)
hw = Font(name=F, size=10, bold=True, color="FFFFFF")
body = Font(name=F, size=10)
note = Font(name=F, size=9, italic=True, color="6B7480")
inp = Font(name=F, size=10, bold=True, color="0000CC")


def header(ws, row, cols, widths):
    for i, (c, w) in enumerate(zip(cols, widths), start=1):
        cell = ws.cell(row=row, column=i, value=c)
        cell.font = hw
        cell.fill = HDR
        cell.border = BOX
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.row_dimensions[row].height = 30
    ws.freeze_panes = ws.cell(row=row + 1, column=1)


def write_df(ws, df, start=1, numfmt=None):
    header(ws, start, list(df.columns), [max(11, min(30, len(c) + 4)) for c in df.columns])
    for r, row in enumerate(df.itertuples(index=False), start=start + 1):
        for c, v in enumerate(row, start=1):
            cell = ws.cell(row=r, column=c, value=v)
            cell.font = body
            if numfmt and df.columns[c - 1] in numfmt:
                cell.number_format = numfmt[df.columns[c - 1]]
    return start + len(df)


hy = pd.read_csv(ROOT / "data/clean/hospital_year.csv")
panel = pd.read_csv(ROOT / "data/clean/hrrp_panel.csv")
YEAR = int(hy.year.max())
T = ROOT / "results/tables"

wb = Workbook()

ws = wb.active
ws.title = "Read me"
ws.sheet_view.showGridLines = False
ws["A1"] = "CMS hospital readmissions - working file"
ws["A1"].font = h1
ws.column_dimensions["A"].width = 22
ws.column_dimensions["B"].width = 104
for i, (k, v) in enumerate([
    ("What this is", "Medicare's Hospital Readmissions Reduction Program, 2013-2023, one row "
                     "per hospital per year. Public CMS data, no patient-level information."),
    ("The point", "The Excess Readmission Ratio (ERR) is a hospital's readmission rate divided "
                  "by the rate CMS expects for its patients, in the same year. Above 1.0 means "
                  "worse than expected. Because it is relative, about half of all hospitals are "
                  "above 1.0 every year regardless of how much the country improves."),
    ("Yellow cells", "Change these. The penalty threshold on 'State table' is the useful one - "
                     "try 1.05 to see who is not just over the line but well over it."),
    ("2017", "Missing on purpose. The source file for 2017 is byte-identical to 2016, so one "
             "of them is a copy. Left out rather than allowed to flatten the trend."),
    ("Source", "data.cms.gov Provider Data Catalog, via the klocey/hospitals-data-archive "
               "mirror. Spot-checked against the live CMS API - see docs/DATA_PROVENANCE.md."),
    ("Rebuild", "python src/08_build_excel.py"),
], start=3):
    ws.cell(row=i, column=1, value=k).font = Font(name=F, size=10, bold=True)
    c = ws.cell(row=i, column=2, value=v)
    c.font = body
    c.alignment = Alignment(wrap_text=True, vertical="top")
    ws.row_dimensions[i].height = 46

trend = pd.read_csv(T / "q1_rates_vs_penalty.csv")
ws_t = wb.create_sheet("Trend data")
write_df(ws_t, trend, numfmt={"AMI": "0.00", "HF": "0.00", "PN": "0.00",
                              "pct_hospitals_penalised": "0.0", "mean_err": "0.0000"})
n_trend = len(trend) + 1

latest = hy[hy.year == YEAR].copy()
st = (latest.groupby("state")
            .agg(hospitals=("penalised", "size"),
                 penalised=("penalised", "sum"),
                 mean_err=("err_core3_wtd", "mean"),
                 mean_care_transition=("care_transition", "mean"))
            .query("hospitals >= 10").round(4).reset_index())
ws_s = wb.create_sheet("State data")
write_df(ws_s, st)
n_st = len(st) + 1

hosp = (latest[["ccn", "hospital_name", "state", "ownership_group", "bed_band", "beds",
                "err_core3_wtd", "penalised", "discharges_core3", "care_transition",
                "expected_pctile_mean"]]
        .sort_values("err_core3_wtd", ascending=False).round(4))
ws_h = wb.create_sheet("Hospitals")
write_df(ws_h, hosp)

ws = wb.create_sheet("Summary", 1)
ws.sheet_view.showGridLines = False
ws["A1"] = f"The headline, {int(trend.year.min())}-{YEAR}"
ws["A1"].font = h1
for col, w in zip("ABCDEF", [30, 15, 15, 15, 15, 15]):
    ws.column_dimensions[col].width = w

rows = [
    ("Heart attack readmission rate, first year", f"='Trend data'!B2", "0.00\"%\""),
    ("Heart attack readmission rate, latest", f"='Trend data'!B{n_trend}", "0.00\"%\""),
    ("Change", f"='Trend data'!B{n_trend}-'Trend data'!B2", "+0.00\"pts\";-0.00\"pts\""),
    ("Change, relative", f"='Trend data'!B{n_trend}/'Trend data'!B2-1", "+0.0%;-0.0%"),
    ("", "", ""),
    ("Heart failure, first year", f"='Trend data'!C2", "0.00\"%\""),
    ("Heart failure, latest", f"='Trend data'!C{n_trend}", "0.00\"%\""),
    ("Change, relative", f"='Trend data'!C{n_trend}/'Trend data'!C2-1", "+0.0%;-0.0%"),
    ("", "", ""),
    ("Hospitals penalised, first year", f"='Trend data'!E2/100", "0.0%"),
    ("Hospitals penalised, latest", f"='Trend data'!E{n_trend}/100", "0.0%"),
    ("Change", f"=('Trend data'!E{n_trend}-'Trend data'!E2)/100", "+0.0%;-0.0%"),
    ("", "", ""),
    ("Mean ERR, latest year", f"='Trend data'!F{n_trend}", "0.0000"),
    ("(pinned near 1.00 by construction)", "", ""),
]
for i, (label, formula, fmt) in enumerate(rows, start=3):
    ws.cell(row=i, column=1, value=label).font = body if formula else note
    if formula:
        c = ws.cell(row=i, column=2, value=formula)
        c.font = Font(name=F, size=11, bold=True)
        c.number_format = fmt
        c.border = BOX

ws["A19"] = ("Read those three blocks together: the underlying rate improved substantially, "
             "and the share of hospitals on the wrong side of the line did not move at all.")
ws["A19"].font = note
ws.merge_cells("A19:F20")
ws["A19"].alignment = Alignment(wrap_text=True, vertical="top")

line = LineChart()
line.title = "Readmission rate by condition"
line.height, line.width = 8, 16
line.add_data(Reference(ws_t, min_col=2, max_col=4, min_row=1, max_row=n_trend),
              titles_from_data=True)
line.set_categories(Reference(ws_t, min_col=1, min_row=2, max_row=n_trend))
ws.add_chart(line, "A22")

bar = LineChart()
bar.title = "% of hospitals penalised"
bar.height, bar.width = 8, 16
bar.add_data(Reference(ws_t, min_col=5, min_row=1, max_row=n_trend), titles_from_data=True)
bar.set_categories(Reference(ws_t, min_col=1, min_row=2, max_row=n_trend))
ws.add_chart(bar, "A40")

ws = wb.create_sheet("State table")
ws.sheet_view.showGridLines = False
ws["A1"] = f"States, {YEAR}"
ws["A1"].font = h1
ws["A3"] = "Penalty threshold (ERR above):"
ws["A3"].font = Font(name=F, size=10, bold=True)
ws["C3"] = 1.0
ws["C3"].font = inp
ws["C3"].fill = INPUT_FILL
ws["C3"].border = BOX
ws["C3"].number_format = "0.00"
ws["D3"] = "<- change this. 1.00 is the real threshold; 1.05 shows who is well over it."
ws["D3"].font = note
ws.column_dimensions["A"].width = 10
for col, w in zip("BCDEFG", [13, 13, 15, 20, 22, 14]):
    ws.column_dimensions[col].width = w

header(ws, 5, ["State", "Hospitals", "Mean ERR", "Over threshold",
               "% over threshold", "Mean care transition", "Rank"],
       [10, 13, 13, 15, 20, 22, 14])
for i, r in enumerate(st.sort_values("mean_err", ascending=False).itertuples(index=False),
                      start=6):
    ws.cell(row=i, column=1, value=r.state).font = body
    ws.cell(row=i, column=2, value=int(r.hospitals)).font = body
    c = ws.cell(row=i, column=3, value=float(r.mean_err))
    c.font = body
    c.number_format = "0.0000"
    ws.cell(row=i, column=4,
            value=f"=COUNTIFS(Hospitals!$C:$C,$A{i},Hospitals!$G:$G,\">\"&$C$3)").font = body
    c = ws.cell(row=i, column=5, value=f"=IFERROR($D{i}/$B{i},\"\")")
    c.font = body
    c.number_format = "0.0%"
    c = ws.cell(row=i, column=6,
                value=float(r.mean_care_transition) if pd.notna(r.mean_care_transition) else None)
    c.font = body
    c.number_format = "0.0"
    c = ws.cell(row=i, column=7, value=f"=IFERROR(RANK($E{i},$E$6:$E${5+len(st)}),\"\")")
    c.font = body
    for col in "ABCDEFG":
        ws[f"{col}{i}"].border = BOX

last = 5 + len(st)
ws.conditional_formatting.add(f"E6:E{last}",
    ColorScaleRule(start_type="min", start_color="D7EBDD",
                   mid_type="num", mid_value=0.5, mid_color="FFF3C4",
                   end_type="max", end_color="F6D4C6"))
ws.conditional_formatting.add(f"C6:C{last}",
    CellIsRule(operator="greaterThan", formula=["1"],
               font=Font(name=F, size=10, bold=True, color="B5451E")))
ws.cell(row=last + 2, column=1,
        value="Massachusetts and New York sit at the top on ERR while scoring around average on "
              "patient-reported care transition. Whatever is driving the geography, it is not "
              "simply that those hospitals discharge people badly.").font = note
ws.merge_cells(start_row=last + 2, start_column=1, end_row=last + 3, end_column=7)
ws.cell(row=last + 2, column=1).alignment = Alignment(wrap_text=True, vertical="top")

SHEET_NOTES = {
    "q1_rates_vs_penalty":      "Rates fell, penalty share did not",
    "q2_by_ownership":          "Penalty rate by ownership type",
    "q2_by_bed_band":           "Penalty rate by hospital size",
    "q2_by_state":              "Penalty rate by state, 20+ hospitals",
    "q3_casemix_corr":          "ERR vs CMS expected rate, by measure",
    "q3_casemix_deciles":       "Heart failure by decile of expected rate",
    "q3_care_transition":       "Penalty rate by care transition quintile",
    "q4_stability":             "Year on year correlation of a hospital's ERR",
    "q4_flips":                 "How often hospitals cross the 1.0 line",
    "q4_volume":                "Heart failure by discharge volume",
    "model_specifications":     "R2 across five model specs",
    "model_full_coefficients":  "Full model coefficients with state effects",
    "model_importance":         "Permutation importance, gradient boosting",
    "profile_hrrp_years":       "Raw file profile per year",
    "profile_err_identity":     "ERR = predicted/expected check",
}
SHORT = {
    "q1_rates_vs_penalty": "Q1 rates vs penalty", "q2_by_ownership": "Q2 ownership",
    "q2_by_bed_band": "Q2 size", "q2_by_state": "Q2 state",
    "q3_casemix_corr": "Q3 casemix corr", "q3_casemix_deciles": "Q3 casemix deciles",
    "q3_care_transition": "Q3 care transition", "q4_stability": "Q4 stability",
    "q4_flips": "Q4 flips", "q4_volume": "Q4 volume",
    "model_specifications": "Model specs", "model_full_coefficients": "Model coefficients",
    "model_importance": "Model importance", "profile_hrrp_years": "Profile years",
    "profile_err_identity": "Profile ERR check",
}

index_rows = []
for stem, note in SHEET_NOTES.items():
    src = T / f"{stem}.csv"
    if not src.exists():
        continue
    df = pd.read_csv(src)
    name = SHORT.get(stem, stem)[:31]
    sheet = wb.create_sheet(name)
    write_df(sheet, df.round(4))
    index_rows.append({"Sheet": name, "What it is": note,
                       "Rows": len(df), "Source file": f"results/tables/{stem}.csv"})

idx = wb.create_sheet("Index", 1)
idx.sheet_view.showGridLines = False
idx["A1"] = "Contents"
idx["A1"].font = h1
idx["A2"] = ("Summary and State table are formula driven. Everything after them is a "
             "results table from the analysis scripts, one sheet each.")
idx["A2"].font = note
idx.merge_cells("A2:D2")
header(idx, 4, ["Sheet", "What it is", "Rows", "Source file"], [22, 48, 9, 34])
for i, r in enumerate(
        [{"Sheet": "Summary", "What it is": "Headline numbers, live formulas",
          "Rows": "", "Source file": ""},
         {"Sheet": "State table", "What it is": "States with an adjustable ERR threshold",
          "Rows": "", "Source file": ""}] + index_rows, start=5):
    for c, k in enumerate(["Sheet", "What it is", "Rows", "Source file"], start=1):
        cell = idx.cell(row=i, column=c, value=r[k])
        cell.font = body
        cell.border = BOX

path = OUT / "hrrp_analysis.xlsx"
wb.save(path)
print(f"written: {path.relative_to(ROOT)}  "
      f"({len(wb.sheetnames)} sheets, {len(index_rows)} results tables folded in)")
