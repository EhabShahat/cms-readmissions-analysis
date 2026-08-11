import json
import warnings
from pathlib import Path

import pandas as pd

warnings.filterwarnings("ignore")
ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results"
OUT.mkdir(exist_ok=True)

hy = pd.read_csv(ROOT / "data/clean/hospital_year.csv")
trend = pd.read_csv(ROOT / "results/tables/q1_rates_vs_penalty.csv")
dec = pd.read_csv(ROOT / "results/tables/q3_casemix_deciles.csv")
care = pd.read_csv(ROOT / "results/tables/q3_care_transition.csv")
spec = pd.read_csv(ROOT / "results/tables/model_specifications.csv")
YEAR = int(hy.year.max())

hosp = (hy[hy.year == YEAR]
        [["ccn", "hospital_name", "state", "ownership_group", "bed_band",
          "err_core3_wtd", "penalised", "discharges_core3", "care_transition"]]
        .dropna(subset=["err_core3_wtd"]).round(4))
hosp["penalised"] = hosp["penalised"].astype(int)

by_state_year = (hy.dropna(subset=["err_core3_wtd"])
                   .groupby(["year", "state"], as_index=False)
                   .agg(n=("penalised", "size"), pen=("penalised", "sum"),
                        err=("err_core3_wtd", "mean")).round(4))

payload = {
    "year": YEAR,
    "trend": trend.to_dict("records"),
    "deciles": dec.to_dict("records"),
    "care": care.to_dict("records"),
    "specs": spec[["model", "r2"]].to_dict("records"),
    "hospitals": hosp.to_dict("records"),
    "byStateYear": by_state_year.to_dict("records"),
    "states": sorted(hosp.state.dropna().unique().tolist()),
    "owners": sorted(hosp.ownership_group.dropna().unique().tolist()),
}

HTML = r"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>HRRP readmissions</title>
<script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.1/dist/chart.umd.min.js"></script>
<style>
:root{--ink:#1c2430;--mute:#6b7480;--line:#dfe3e8;--bg:#f6f7f9;--blue:#31688e;--red:#b5451e;--green:#2f7d5b}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:14px/1.5 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Arial,sans-serif}
header{background:#fff;border-bottom:1px solid var(--line);padding:20px 30px}
h1{margin:0;font-size:19px}
.sub{color:var(--mute);font-size:13px;margin-top:4px}
.wrap{max-width:1400px;margin:0 auto;padding:22px 30px 60px}
.lede{background:#fff;border:1px solid var(--line);border-left:3px solid var(--red);
      border-radius:4px;padding:14px 18px;margin-bottom:20px;font-size:14.5px}
.filters{display:flex;gap:14px;flex-wrap:wrap;align-items:flex-end;background:#fff;
         border:1px solid var(--line);border-radius:4px;padding:14px 16px;margin-bottom:20px}
label{display:block;font-size:11px;text-transform:uppercase;letter-spacing:.05em;color:var(--mute);margin-bottom:4px}
select,button{font:inherit;padding:7px 10px;border:1px solid var(--line);border-radius:3px;background:#fff}
button{cursor:pointer;background:var(--blue);color:#fff;border-color:var(--blue)}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(175px,1fr));gap:12px;margin-bottom:20px}
.kpi{background:#fff;border:1px solid var(--line);border-radius:4px;padding:14px 16px}
.kpi .l{font-size:11px;text-transform:uppercase;letter-spacing:.05em;color:var(--mute)}
.kpi .v{font-size:25px;font-weight:600;margin-top:6px}
.kpi .n{font-size:12px;color:var(--mute);margin-top:4px}
.grid{display:grid;grid-template-columns:repeat(12,1fr);gap:14px}
.card{background:#fff;border:1px solid var(--line);border-radius:4px;padding:16px}
.card h2{margin:0 0 2px;font-size:14px}
.card p{margin:0 0 12px;font-size:12px;color:var(--mute)}
.c12{grid-column:span 12}.c6{grid-column:span 6}.c4{grid-column:span 4}.c8{grid-column:span 8}
@media(max-width:1000px){.c6,.c4,.c8{grid-column:span 12}}
canvas{max-height:290px}
table{width:100%;border-collapse:collapse;font-size:13px}
th,td{text-align:right;padding:6px 8px;border-bottom:1px solid var(--line)}
th:first-child,td:first-child,th:nth-child(2),td:nth-child(2){text-align:left}
th{font-size:11px;text-transform:uppercase;letter-spacing:.04em;color:var(--mute)}
tbody tr:hover{background:#f9fafb}
.over{color:var(--red);font-weight:600}
.under{color:var(--green)}
footer{margin-top:26px;font-size:12px;color:var(--mute);line-height:1.65}
</style></head><body>
<header><h1>Medicare readmissions penalty, 2013&ndash;__YEAR__</h1>
<div class="sub">CMS Hospital Readmissions Reduction Program &middot; public data &middot;
2017 excluded (source file duplicates 2016)</div></header>
<div class="wrap">
 <div class="lede"><b>The thing to notice:</b> heart-attack readmissions fell by about a
 quarter over this period, and the share of hospitals penalised did not move.
 The Excess Readmission Ratio compares each hospital to the same year's national
 average, so roughly half of them are above it forever, however much everyone improves.</div>

 <div class="filters">
  <div><label for="fState">State</label><select id="fState"><option value="ALL">All states</option></select></div>
  <div><label for="fOwn">Ownership</label><select id="fOwn"><option value="ALL">All types</option></select></div>
  <div><label for="fSize">Size</label><select id="fSize"><option value="ALL">All sizes</option></select></div>
  <div><button id="reset">Reset</button></div>
 </div>

 <div class="kpis" id="kpis"></div>

 <div class="grid">
  <div class="card c8"><h2>Rates fell, the penalty share did not</h2>
   <p>Left axis: national readmission rate by condition. Right axis: share of hospitals above 1.0.</p>
   <canvas id="chTrend"></canvas></div>
  <div class="card c4"><h2>How much can we explain?</h2>
   <p>R&sup2; from successive regressions on the latest year.</p>
   <canvas id="chR2"></canvas></div>
  <div class="card c6"><h2>Sicker patients, more penalties</h2>
   <p>Heart failure, by decile of CMS's own expected rate. Flat would mean risk adjustment was complete.</p>
   <canvas id="chDec"></canvas></div>
  <div class="card c6"><h2>Worse discharge experience, more penalties</h2>
   <p>By quintile of the patient-reported care transition score.</p>
   <canvas id="chCare"></canvas></div>
  <div class="card c12"><h2>Hospitals in the current selection</h2>
   <p>Sorted by ERR. Above 1.0 is a penalty. Showing the top 150.</p>
   <div style="overflow-x:auto"><table id="tbl"><thead><tr>
     <th>Hospital</th><th>State</th><th>Ownership</th><th>Size</th>
     <th>Discharges</th><th>Care transition</th><th>ERR</th></tr></thead><tbody></tbody></table></div></div>
 </div>

 <footer>
  Source: CMS Provider Data Catalog via the klocey/hospitals-data-archive mirror, spot-checked
  against the live CMS API. ERR is published by CMS, not recomputed here.<br>
  Everything on this page is descriptive. None of it establishes cause, and the
  case-mix gradient in particular could be incomplete risk adjustment, genuinely
  worse care in hospitals serving sicker populations, or both.
 </footer>
</div>
<script>
const D = __PAYLOAD__;
const C={blue:'#31688e',red:'#b5451e',green:'#2f7d5b',grey:'#8d99a6'};
Chart.defaults.font.family=getComputedStyle(document.body).fontFamily;
Chart.defaults.color=C.grey; Chart.defaults.maintainAspectRatio=false;
Chart.defaults.plugins.legend.labels.boxWidth=12;
const $=i=>document.getElementById(i);
const fmt=(v,d=1)=>v==null||isNaN(v)?'--':Number(v).toFixed(d);

D.states.forEach(s=>$('fState').add(new Option(s,s)));
D.owners.forEach(s=>$('fOwn').add(new Option(s,s)));
[...new Set(D.hospitals.map(h=>h.bed_band))].filter(Boolean).sort()
  .forEach(s=>$('fSize').add(new Option(s,s)));
['fState','fOwn','fSize'].forEach(i=>$(i).addEventListener('change',render));
$('reset').addEventListener('click',()=>{$('fState').value='ALL';$('fOwn').value='ALL';
  $('fSize').value='ALL';render();});

function sel(){
  const s=$('fState').value,o=$('fOwn').value,z=$('fSize').value;
  return D.hospitals.filter(h=>(s==='ALL'||h.state===s)&&(o==='ALL'||h.ownership_group===o)
    &&(z==='ALL'||h.bed_band===z));
}
const charts={};
function draw(id,cfg){ if(charts[id])charts[id].destroy();
  charts[id]=new Chart($(id).getContext('2d'),cfg); }
const gx={grid:{display:false}}, gy={grid:{color:'#eceff2'},border:{display:false}};

function kpis(rows){
  const n=rows.length, pen=rows.filter(h=>h.penalised).length;
  const err=rows.reduce((s,h)=>s+h.err_core3_wtd,0)/Math.max(n,1);
  const care=rows.filter(h=>h.care_transition!=null);
  const cm=care.reduce((s,h)=>s+h.care_transition,0)/Math.max(care.length,1);
  const disch=rows.reduce((s,h)=>s+(h.discharges_core3||0),0);
  const t=D.trend, a=t[0], b=t[t.length-1];
  const cards=[
    ['Hospitals in view', n.toLocaleString(), ''],
    ['Penalised', fmt(100*pen/Math.max(n,1),1)+'%', pen.toLocaleString()+' above 1.0'],
    ['Mean ERR', fmt(err,4), err>1?'worse than expected':'better than expected'],
    ['Care transition', fmt(cm,1), 'patient-reported, 0-100'],
    ['Core-3 discharges', Math.round(disch).toLocaleString(), 'AMI + HF + PN'],
    ['Heart attack rate, national', fmt(b.AMI,2)+'%', fmt(b.AMI-a.AMI,2)+' pts since '+a.year],
  ];
  $('kpis').innerHTML=cards.map(([l,v,n])=>
    `<div class="kpi"><div class="l">${l}</div><div class="v">${v}</div><div class="n">${n}</div></div>`).join('');
}
function chTrend(){
  const t=D.trend;
  draw('chTrend',{data:{labels:t.map(r=>r.year),datasets:[
    {type:'line',label:'AMI',data:t.map(r=>r.AMI),borderColor:C.blue,borderWidth:2,pointRadius:2,yAxisID:'y'},
    {type:'line',label:'HF',data:t.map(r=>r.HF),borderColor:C.red,borderWidth:2,pointRadius:2,yAxisID:'y'},
    {type:'line',label:'PN',data:t.map(r=>r.PN),borderColor:C.green,borderWidth:2,pointRadius:2,yAxisID:'y'},
    {type:'bar',label:'% penalised',data:t.map(r=>r.pct_hospitals_penalised),
     backgroundColor:'rgba(141,153,166,.28)',yAxisID:'y1'}]},
   options:{scales:{x:gx,y:{...gy,title:{display:true,text:'readmission rate %'}},
     y1:{position:'right',min:0,max:100,grid:{display:false},border:{display:false},
         title:{display:true,text:'% penalised'}}},
     plugins:{legend:{position:'bottom'}},interaction:{mode:'index',intersect:false}}});
}
function chR2(){
  const s=D.specs;
  draw('chR2',{type:'bar',data:{labels:s.map(r=>r.model.replace(/^\d+\.\s*/,'')),
    datasets:[{data:s.map(r=>r.r2),backgroundColor:s.map((r,i)=>i===s.length-1?C.red:C.blue)}]},
   options:{indexAxis:'y',scales:{x:{...gy,max:.26},y:{grid:{display:false},ticks:{font:{size:10}}}},
     plugins:{legend:{display:false}}}});
}
function chDec(){
  const d=D.deciles;
  draw('chDec',{type:'bar',data:{labels:d.map(r=>r.expected_decile),
    datasets:[{data:d.map(r=>r.pct_over_1),
      backgroundColor:d.map(r=>r.pct_over_1>50?C.red:C.blue)}]},
   options:{scales:{x:{...gx,title:{display:true,text:'1 = healthiest patients, 10 = sickest'}},
     y:{...gy,title:{display:true,text:'% penalised'}}},plugins:{legend:{display:false}}}});
}
function chCare(){
  const d=D.care;
  draw('chCare',{type:'bar',data:{labels:d.map(r=>r.care_quintile),
    datasets:[{data:d.map(r=>r.pct_penalised),
      backgroundColor:d.map(r=>r.pct_penalised>50?C.red:C.blue)}]},
   options:{scales:{x:gx,y:{...gy,title:{display:true,text:'% penalised'}}},
     plugins:{legend:{display:false}}}});
}
function table(rows){
  const t=[...rows].sort((a,b)=>b.err_core3_wtd-a.err_core3_wtd).slice(0,150);
  document.querySelector('#tbl tbody').innerHTML=t.map(h=>`<tr>
    <td>${h.hospital_name}</td><td>${h.state||''}</td><td>${h.ownership_group||''}</td>
    <td>${h.bed_band||''}</td><td>${h.discharges_core3?Math.round(h.discharges_core3).toLocaleString():'--'}</td>
    <td>${fmt(h.care_transition,1)}</td>
    <td class="${h.err_core3_wtd>1?'over':'under'}">${fmt(h.err_core3_wtd,4)}</td></tr>`).join('');
}
function render(){ const r=sel(); kpis(r); chTrend(); chR2(); chDec(); chCare(); table(r); }
render();
</script></body></html>"""

html = HTML.replace("__PAYLOAD__", json.dumps(payload, separators=(",", ":"))) \
           .replace("__YEAR__", str(YEAR))
path = OUT / "dashboard.html"
path.write_text(html, encoding="utf-8")
print(f"written: {path.relative_to(ROOT)}  ({path.stat().st_size/1024:.0f} KB, "
      f"{len(payload['hospitals']):,} hospitals inlined)")
