from __future__ import annotations
import argparse, json, re
from pathlib import Path
import numpy as np
import pandas as pd
from .schema import INPUT_FEATURES, TARGET, TARGET_HORIZON_HOURS, FEATURE_DEFINITIONS, line_contract

DATA_DIR=Path(__file__).resolve().parent
DEFAULT_SEED=42
LINE_SPECS=[
    ("L1","Raw material preparation","Hydraulic Cutting Machine","steel blanks",540,620,320000),
    ("L2","CNC machining","Spindle CNC-07","brake housings",620,900,450000),
    ("L3","Assembly","Automated Assembly Station","steering knuckles",480,700,280000),
    ("L4","Surface finishing","Surface Treatment Equipment","control arms",430,650,250000),
    ("L5","Quality inspection","Automated Inspection System","gear housings",700,500,180000),
    ("L6","Packaging","Packaging Conveyor","component kits",760,420,150000),
]
SCENARIOS=["normal","machine_risk","maintenance_risk","material_shortage","supplier_delay","quality_deviation","workforce_shortage","schedule_change","multiple_risks"]
ISSUES={"machine_risk":"Machine vibration observed","maintenance_risk":"Preventive maintenance inspection overdue","material_shortage":"Material stock coverage is reducing","supplier_delay":"Expected steel delivery has been delayed","quality_deviation":"Increase in rejected components","workforce_shortage":"Skilled operators unavailable for the current shift","schedule_change":"Production schedule revised for urgent order"}

def normalize_timestamp(value):
    return pd.Timestamp(value).tz_convert("Asia/Kolkata") if pd.Timestamp(value).tzinfo else pd.Timestamp(value,tz="Asia/Kolkata")

def normalize_downtime_reason(reason):
    text=str(reason or "").strip().lower()
    mappings={"machine_failure":["machine breakdown","motor fault","bearing","spindle","machine"],"material_shortage":["material unavailable","low stock","shortage","material"],"supplier_delay":["late delivery","supplier delay","delivery"],"quality_deviation":["product rejection","inspection failure","rejected","quality"],"workforce_shortage":["worker absence","staffing","operator","workforce"],"schedule_change":["priority change","schedule revision","schedule"]}
    if text in {"","none","normal"}: return "none"
    for key, terms in mappings.items():
        if any(term in text for term in terms): return key
    return "unknown"

def _sigmoid(x): return 1/(1+np.exp(-np.clip(x,-30,30)))

def _make_notes(rng, line_id, record_id, ts, count, asset):
    rows=[]
    categories=list(ISSUES)
    for j in range(count):
        category=str(rng.choice(categories)); note_ts=ts-pd.Timedelta(minutes=int(rng.integers(1,1440)))
        note_ts = max(note_ts, ts.normalize())
        text=f"{note_ts.strftime('%H:%M')} {ISSUES[category]} on {asset}."
        rows.append({"note_id":f"{record_id}-N{j+1}","line_id":line_id,"asset":asset,"timestamp":note_ts.isoformat(),"note_text":re.sub(r"\\s+"," ",text).strip(),"issue_category":normalize_downtime_reason(category),"is_issue":True,"record_id":record_id,"synthetic":True})
    return rows

def generate_historical_data(n_records=3000, seed=DEFAULT_SEED, output_dir=DATA_DIR):
    if n_records!=3000: raise ValueError("ShiftWatch requires exactly 3,000 historical records")
    out=Path(output_dir); out.mkdir(parents=True,exist_ok=True); rng=np.random.default_rng(seed); per_line=n_records//6; rows=[]; note_rows=[]
    start=pd.Timestamp("2025-01-01T00:00:00+05:30")
    for li,spec in enumerate(LINE_SPECS):
        line_id,name,asset,component,nominal,margin,penalty=spec
        for j in range(per_line):
            ts=start+pd.Timedelta(hours=8*j); shift=f"Shift {'ABC'[j%3]}"; scenario=str(rng.choice(SCENARIOS,p=[.45,.10,.08,.08,.07,.07,.06,.05,.04]))
            event=max(0,j-200)/300
            pm=float(np.clip(rng.normal(2+10*event+(scenario in ['maintenance_risk','machine_risk'])*10,4),0,30))
            vib=float(np.clip(rng.normal(2.8+.035*pm+(scenario in ['machine_risk','multiple_risks'])*1.5,.45),1.5,9))
            delay=float(np.clip(rng.normal(1.2+(scenario in ['supplier_delay','material_shortage'])*7,2.5),0,24))
            cover=float(np.clip(rng.normal(36-.8*delay-(scenario in ['material_shortage','multiple_risks'])*10,5),2,48))
            att=float(np.clip(rng.normal(96-(scenario in ['workforce_shortage','multiple_risks'])*13,3),65,100))
            change=float(np.clip(rng.normal(3+(scenario in ['schedule_change','multiple_risks'])*12,4),0,40))
            defect=float(np.clip(rng.normal(1.2+.25*max(vib-2.8,0)+.03*pm+(scenario=='quality_deviation')*2.4, .5),.5,8))
            note_count=int(np.clip(rng.poisson(.05+.03*pm+.03*delay+.1*(defect>3)+.03*change),0,2))
            record_id=f"SHIFT-{li+1:02d}-{j+1:04d}"; notes=_make_notes(rng,line_id,record_id,ts,note_count,asset); note_rows.extend(notes)
            risk=-3.8+.42*(vib-2.8)+.07*pm+.055*(36-cover)+.09*delay+.38*(defect-1.2)+.08*(96-att)+.055*change+.28*note_count+rng.normal(0,.7)
            disrupted=int(rng.random()<_sigmoid(risk)); reason=normalize_downtime_reason(ISSUES.get(scenario,"none"))
            rows.append({"record_id":record_id,"timestamp":ts.isoformat(),"line_id":line_id,"shift_id":f"{line_id}-{shift}","vib":round(vib,3),"pm":round(pm,2),"cover":round(cover,2),"delay":round(delay,2),"defect":round(defect,2),"att":round(att,2),"change":round(change,2),"notes":note_count,"disrupted":disrupted,"downtime_reason":reason,"downtime_minutes":int(rng.integers(0,181) if disrupted else 0),"scenario_type":scenario,"data_source":"synthetic_shiftwatch","synthetic":True})
    hist=pd.DataFrame(rows).sort_values("timestamp").reset_index(drop=True); notes=pd.DataFrame(note_rows)
    if not notes.empty:
        note_times=pd.to_datetime(notes.timestamp, utc=True)
        hist_times=pd.to_datetime(hist.timestamp, utc=True)
        hist["notes"]=[int(((notes.line_id==line_id)&(notes.is_issue==True)&(note_times<=t)&(note_times>t-pd.Timedelta(hours=24))).sum()) for line_id,t in zip(hist.line_id,hist_times)]
    hist.to_csv(out/"historical_shifts.csv",index=False); hist.to_csv(out/"historical_shift_records.csv",index=False); hist.to_json(out/"historical_shifts.json",orient="records",indent=2)
    notes.to_csv(out/"floor_notes.csv",index=False)
    return hist,notes

def generate_current_lines(seed=DEFAULT_SEED, output_dir=DATA_DIR):
    out=Path(output_dir); rng=np.random.default_rng(seed+1000); now=pd.Timestamp("2025-06-16T08:00:00+05:30"); lines=[]; note_rows=[]
    risk_profiles=[{}, {"vib":4.6,"pm":18,"notes":3}, {"att":82}, {"cover":10,"delay":8}, {"defect":4.2}, {"change":16,"att":89}]
    for i,spec in enumerate(LINE_SPECS):
        line_id,name,asset,component,nominal,margin,penalty=spec; prof=risk_profiles[i]
        values={"vib":float(np.clip(rng.normal(2.8,.25),1.5,9)),"pm":int(np.clip(rng.normal(2,1),0,30)),"cover":float(np.clip(rng.normal(36,2),2,48)),"delay":float(np.clip(rng.normal(1,1),0,24)),"defect":float(np.clip(rng.normal(1.2,.2),.5,8)),"att":float(np.clip(rng.normal(96,1),65,100)),"change":float(np.clip(rng.normal(3,1),0,40)),"notes":0}
        for key,val in prof.items(): values[key]=val
        values={k:(int(v) if k in {"pm","notes"} else round(float(v),2)) for k,v in values.items()}
        note_log=[]
        for n in range(int(values["notes"])):
            text=f"{(now-pd.Timedelta(minutes=30+n*40)).strftime('%H:%M')} {ISSUES['machine_risk' if i==1 else 'quality_deviation' if i==4 else 'schedule_change']} on {asset}."; note_log.append(text); note_rows.append({"note_id":f"CURRENT-{line_id}-N{n+1}","line_id":line_id,"asset":asset,"timestamp":(now-pd.Timedelta(minutes=30+n*40)).isoformat(),"note_text":text,"issue_category":normalize_downtime_reason(text),"is_issue":True,"record_id":None,"synthetic":True})
        order=f"{component.replace('_',' ').title()}, ships {(now+pd.Timedelta(days=1+i%3)).strftime('%d %b')}"
        lines.append(line_contract(line_id,name,asset,int(rng.integers(nominal-30,nominal+30)),margin,penalty,order,values,note_log))
    (out/"current_lines.json").write_text(json.dumps(lines,indent=2)); pd.DataFrame(lines).to_csv(out/"current_production_lines.csv",index=False); pd.DataFrame(note_rows).to_csv(out/"current_floor_notes.csv",index=False)
    return lines,pd.DataFrame(note_rows)

def generate_floor_notes(output_dir=DATA_DIR, seed=DEFAULT_SEED):
    out=Path(output_dir); path=out/"floor_notes.csv"
    if not path.exists(): generate_historical_data(seed=seed,output_dir=out)
    return pd.read_csv(path)

def generate(seed=DEFAULT_SEED, output_dir=DATA_DIR):
    out=Path(output_dir)
    hist,notes=generate_historical_data(seed=seed,output_dir=out); lines,current_notes=generate_current_lines(seed=seed,output_dir=out)
    all_notes=pd.concat([notes,current_notes],ignore_index=True)
    all_notes.to_csv(out/"floor_notes.csv", index=False)
    metadata={"dataset_version":"shiftwatch-data-v1","total_historical_records":int(len(hist),),"total_production_lines":int(len(lines)),"feature_count":len(INPUT_FEATURES),"disruption_count":int(hist[TARGET].sum()),"non_disruption_count":int((hist[TARGET]==0).sum()),"disruption_percentage":float(hist[TARGET].mean()*100),"missing_value_count":int(hist.isna().sum().sum()),"duplicate_record_count":int(hist.record_id.duplicated().sum()),"feature_minimums":{c:float(hist[c].min()) for c in INPUT_FEATURES},"feature_maximums":{c:float(hist[c].max()) for c in INPUT_FEATURES},"feature_averages":{c:float(hist[c].mean()) for c in INPUT_FEATURES},"scenario_distribution":hist.scenario_type.value_counts().to_dict(),"historical_time_range":{"start":hist.timestamp.min(),"end":hist.timestamp.max()},"random_seed":seed,"prediction_horizon_hours":TARGET_HORIZON_HOURS,"data_source":"synthetic_shiftwatch","assumptions":"Signals are correlated with noisy line-specific operating conditions; disrupted is sampled probabilistically from risk factors plus noise; all records are synthetic."}
    (out/"dataset_metadata.json").write_text(json.dumps(metadata,indent=2))
    return hist,lines,all_notes

def count_recent_issue_notes(line_id, reference_time, output_dir=DATA_DIR):
    path=Path(output_dir)/"floor_notes.csv"; notes=pd.read_csv(path) if path.exists() else generate_floor_notes(output_dir=output_dir); ref=normalize_timestamp(reference_time); times=pd.to_datetime(notes.timestamp,utc=True).dt.tz_convert("Asia/Kolkata"); return int(((notes.line_id==line_id)&(notes.is_issue.astype(bool))&(times<=ref)&(times>ref-pd.Timedelta(hours=24))).sum())

def get_lines(output_dir=DATA_DIR):
    from .database import initialize_database
    initialize_database(output_dir); import sqlite3
    with sqlite3.connect(Path(output_dir)/"shiftwatch.db") as con: rows=con.execute("SELECT line_json FROM production_lines ORDER BY id").fetchall()
    return [json.loads(r[0]) for r in rows]

if __name__=='__main__':
    h,l,n=generate(); print(json.dumps({'historical_records':len(h),'lines':len(l),'notes':len(n),'seed':DEFAULT_SEED},indent=2))
