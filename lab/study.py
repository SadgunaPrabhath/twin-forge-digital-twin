"""Engine-disjoint synthetic benchmark. Time, IDs and injection labels stay out of X."""
from pathlib import Path
import json
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.metrics import f1_score, precision_score, recall_score, confusion_matrix
from simulator.engine_simulator import EngineSimulator

FAULTS = ["normal", "overheating", "low_oil_pressure", "high_vibration", "combustion_anomaly"]
FEATURES = ["rpm", "torque", "oil_temperature", "cylinder_head_temperature", "egt",
            "oil_pressure", "fuel_flow", "vibration"]
OUT = Path(__file__).parent / "evidence"


def trajectory(unit: int, scenario: str | None = None) -> pd.DataFrame:
    """Sample 48 snapshots of progressive wear, each with a changing load."""
    if scenario is not None and scenario not in FAULTS:
        raise ValueError("Unknown fault")
    rng = np.random.default_rng(unit)
    sim = EngineSimulator(unit)
    life = rng.uniform(700, 1300)
    bias = rng.normal(0, [2, 4, 12, .09, .4, .06])
    rows = []
    for t in np.linspace(.01, .99, 48):
        fault = scenario or str(rng.choice(FAULTS, p=[.52, .12, .12, .12, .12]))
        if scenario and t < .35:
            fault = "normal"
        sim.step = int(1000 * t) - 1
        reading = sim.generate().to_dict()
        load = rng.uniform(.7, 1.05)
        reading["torque"] *= load
        changes = np.array([12, 30, 85, -.15, 16, .2]) * (load - 1) + bias
        effects = [[0]*6, [35,55,100,0,0,0], [0,0,0,-2.5,0,0],
                   [0,0,0,0,0,1.8], [0,0,130,0,4,0]]
        changes += np.array(effects[FAULTS.index(fault)]) * rng.uniform(.08, 1)
        for key, delta in zip(FEATURES[2:], changes):
            reading[key] += delta
        reading.update(engine_hours=t*life, unit=unit, truth=fault, remaining=life*(1-t))
        rows.append(reading)
    return pd.DataFrame(rows)


def fit():
    data = pd.concat([trajectory(i) for i in range(120)], ignore_index=True)
    train = data[data.unit < 72]
    valid = data[data.unit.between(72, 95)].groupby("unit").sample(1, random_state=8)
    test = data[data.unit >= 96].copy()
    reg = RandomForestRegressor(n_estimators=64, min_samples_leaf=4, random_state=42)
    clf = RandomForestClassifier(n_estimators=64, min_samples_leaf=3, random_state=42)
    reg.fit(train[FEATURES], train.remaining)
    clf.fit(train[FEATURES], train.truth)
    residual = abs(valid.remaining - reg.predict(valid[FEATURES]))
    radius = float(np.sort(residual)[int(np.ceil(.9*(len(valid)+1)))-1])
    return reg, clf, radius, float(train.remaining.mean()), test


def infer(models, frame: pd.DataFrame) -> pd.DataFrame:
    reg, clf, radius, _, _ = models
    out = frame.copy()
    out["estimate"] = reg.predict(frame[FEATURES])
    out["lower"] = (out.estimate - radius).clip(lower=0)
    out["upper"] = out.estimate + radius
    out["prediction"] = clf.predict(frame[FEATURES])
    out["power_kw"] = frame.rpm * frame.torque * 2*np.pi / 60000
    return out


def errors(diff) -> dict:
    return dict(mae=float(abs(diff).mean()), rmse=float(np.sqrt((diff**2).mean())),
                median_absolute=float(abs(diff).median()), p90_absolute=float(abs(diff).quantile(.9)))


def evaluate(models) -> dict:
    _, clf, radius, baseline, test = models
    df = infer(models, test)
    actual, predicted = df.truth != "normal", df.prediction != "normal"
    result = dict(rows=len(df), test_units=int(df.unit.nunique()),
                  constant=errors(df.remaining-baseline), forest=errors(df.remaining-df.estimate),
                  radius=radius, coverage=float(df.remaining.between(df.lower,df.upper).mean()),
                  anomaly_precision=float(precision_score(actual,predicted)),
                  anomaly_recall=float(recall_score(actual,predicted)),
                  normal_only_macro_f1=float(f1_score(df.truth,["normal"]*len(df),average="macro")),
                  macro_f1=float(f1_score(df.truth,df.prediction,average="macro")),
                  labels=FAULTS, confusion=confusion_matrix(df.truth,df.prediction,labels=FAULTS).tolist(),
                  classifier_importance=dict(zip(FEATURES,clf.feature_importances_.tolist())))
    OUT.mkdir(exist_ok=True)
    df.to_csv(OUT/"holdout.csv", index=False, float_format="%.8f")
    (OUT/"metrics.json").write_text(json.dumps(result,indent=2)+"\n")
    return result


# Run locally with python -m uvicorn lab.study:app
from functools import lru_cache
from fastapi import FastAPI, Query
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, ConfigDict, Field
from typing import Literal

app = FastAPI(title="Twin Forge • Synthetic research lab")


class Reading(BaseModel):
    """Sensor-only input. Bounds guard the demo, they are not operating limits."""
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    rpm: float = Field(gt=0, le=10000)
    torque: float = Field(gt=0, le=500)
    oil_temperature: float = Field(ge=-50, le=300)
    cylinder_head_temperature: float = Field(ge=-50, le=500)
    egt: float = Field(ge=0, le=1500)
    oil_pressure: float = Field(ge=0, le=20)
    fuel_flow: float = Field(ge=0, le=100)
    vibration: float = Field(ge=0, le=20)


models = lru_cache(maxsize=1)(fit)


@app.post("/reading")
def ingest(row: Reading):
    return infer(models(), pd.DataFrame([row.model_dump()])).to_dict("records")[0]


@app.get("/series")
def series(scenario: Literal["normal","overheating","low_oil_pressure","high_vibration","combustion_anomaly"],
           unit: int = Query(240,ge=120,le=9999)):
    return infer(models(),trajectory(unit,scenario)).round(3).to_dict("records")


@app.get("/", response_class=HTMLResponse)
def dashboard():
    return """<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Twin Forge | Engine replay</title>
<style>
body{background:#081728;color:#e6f3ff;margin:5vw auto;width:min(91%,1060px);font:16px/1.55 system-ui}
header,section,nav{display:flex;gap:16px;align-items:center;flex-wrap:wrap;justify-content:space-between}
small,label,nav,footer{color:#aac6e0}b{display:block;font-size:clamp(18px,2.1vw,28px);color:#66ead0}
article,main{border:1px solid #294462;background:#10273e;border-radius:14px;padding:20px;min-width:0}
article{flex:1 1 180px}select,button,a{background:#193957;color:white;border:1px solid #456682;padding:10px;border-radius:8px;font:inherit}
button,a{cursor:pointer}a{text-decoration:none}h1{letter-spacing:-1px;margin:.15em 0}main,section,footer{margin:22px 0}
input,svg{width:100%;accent-color:#66ead0}strong{color:#ffbf78}svg{display:block;margin-top:15px}
</style>
<header><div><small>TWIN FORGE &nbsp; / &nbsp; RESEARCH LAB</small><h1>Engine replay</h1></div>
<label>Injected scenario &nbsp;<select id="fault"><option value="normal">Normal</option><option value="overheating">Overheating</option>
<option value="low_oil_pressure">Low oil pressure</option><option value="combustion_anomaly">Combustion anomaly</option>
<option value="high_vibration">High vibration</option></select></label></header>
<div id="status" role="status">Training on synthetic engines…</div>
<section><article>Predicted class<b id="pred">—</b></article><article>Remaining hours<b id="est">—</b></article>
<article>90% target interval<b id="band">—</b></article><article>Shaft power<b id="kw">—</b></article></section>
<main><nav><strong>Remaining life · hours</strong><span>Teal estimate &nbsp; / &nbsp; Shaded interval &nbsp; / &nbsp; White simulator truth</span></nav>
<svg viewBox="0 0 900 220" role="img" aria-label="Remaining life and prediction band from 0 to 1600 hours"></svg>
<input aria-label="Sample" type="range" min="0" max="47" value="32" id="sample">
<nav><button id="play">Play</button><span id="pos"></span><a id="download" download="synthetic-replay.json">Export JSON</a></nav></main>
<div id="tele"></div><footer>Synthetic unit 240 · Scenario begins after 35% of life. Model trained on simulated readings only.
The interval reflects pooled calibration error. No aircraft or maintenance decisions.</footer>
<script>
const el=id=>document.getElementById(id);let rows=[],timer=null;
function draw(){
 const i=+el("sample").value,r=rows[i];if(!r)return;
 el("pred").textContent=r.prediction.replaceAll("_"," ");el("est").textContent=Math.round(r.estimate);
 el("band").textContent=Math.round(r.lower)+" – "+Math.round(r.upper);el("kw").textContent=r.power_kw.toFixed(1)+" kW";
 el("pos").textContent="Sample "+(i+1)+" / 48 · "+Math.round(r.engine_hours)+" h elapsed";
 el("tele").textContent="Injected: "+r.truth.replaceAll("_"," ")+"  ·  Oil "+r.oil_temperature.toFixed(1)+" °C  ·  Pressure "+r.oil_pressure.toFixed(2)+" bar  ·  EGT "+Math.round(r.egt)+" °C  ·  Vibration "+r.vibration.toFixed(2)+" a.u.";
 const x=n=>n*900/47,p=k=>rows.map((d,j)=>x(j)+","+(220-d[k]*220/1600));
 document.querySelector("svg").innerHTML='<polygon fill="#244964" points="'+p("upper").concat(p("lower").reverse()).join(" ")+'"/>'+
 ["remaining","estimate"].map((k,j)=>'<polyline stroke="'+(j?"#66ead0":"white")+'" fill="none" stroke-width="2" points="'+p(k).join(" ")+'"/>').join("")+
 '<path d="M'+x(i)+' 0v220" stroke="#ffbf78" stroke-width="3"/>';
}
function pause(){clearInterval(timer);timer=null;el("play").textContent="Play"}
async function reload(){pause();el("fault").disabled=true;el("download").removeAttribute("href");rows=[];
 try{const res=await fetch("/series?scenario="+el("fault").value);if(!res.ok)throw Error();rows=await res.json();
 el("status").textContent="Synthetic telemetry  /  48 snapshots  /  Random forest";el("download").href="data:application/json,"+encodeURIComponent(JSON.stringify(rows));draw()}
 catch{el("status").textContent="Unable to load series. Change scenario to retry."}
 finally{el("fault").disabled=false}}
el("sample").oninput=draw;el("fault").onchange=reload;el("play").onclick=()=>{if(timer)return pause();if(!rows.length)return;
 el("play").textContent="Pause";timer=setInterval(()=>{el("sample").value=(+el("sample").value+1)%48;draw()},450)};
reload()
</script></html>"""


if __name__ == "__main__":
    print(json.dumps(evaluate(fit()),indent=2))
