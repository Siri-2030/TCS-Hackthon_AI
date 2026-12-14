"""Fallbacks used only when /data, /ml or /ai are not importable yet."""
import math

LINES = [
 {"id":"L1","name":"Stamping","asset":"Press ST-02","units":900,"margin":300,"penalty":120000,
  "order":"Door panels, ships 16 Dec",
  "values":{"vib":3.1,"pm":4,"cover":40,"delay":0,"defect":1.4,"att":96,"change":3,"notes":0},
  "note_log":["05:55 Press ST-02 running normally."]},
 {"id":"L2","name":"CNC machining","asset":"Spindle CNC-07","units":620,"margin":900,"penalty":450000,
  "order":"Brake housings, ships 15 Dec",
  "values":{"vib":7.4,"pm":18,"cover":26,"delay":2,"defect":3.1,"att":91,"change":8,"notes":3},
  "note_log":["06:40 Spindle noise on CNC-07."]},
 {"id":"L3","name":"Welding","asset":"Robot WR-11","units":400,"margin":700,"penalty":200000,
  "order":"Chassis frames, ships 17 Dec",
  "values":{"vib":4.2,"pm":9,"cover":14,"delay":6,"defect":2.6,"att":88,"change":12,"notes":2},
  "note_log":["07:10 Wire stock low at WR-11."]},
 {"id":"L4","name":"Painting","asset":"Booth PB-01","units":500,"margin":400,"penalty":90000,
  "order":"Fenders, ships 18 Dec",
  "values":{"vib":2.6,"pm":2,"cover":30,"delay":1,"defect":5.8,"att":94,"change":5,"notes":4},
  "note_log":["06:05 Orange peel on last batch."]},
 {"id":"L5","name":"Assembly","asset":"Cell AS-04","units":700,"margin":550,"penalty":250000,
  "order":"Gearboxes, ships 16 Dec",
  "values":{"vib":3.4,"pm":6,"cover":34,"delay":1,"defect":2.0,"att":72,"change":9,"notes":1},
  "note_log":["06:30 Two skilled operators on leave."]},
 {"id":"L6","name":"Packing","asset":"Line PK-03","units":1200,"margin":120,"penalty":40000,
  "order":"Spares, ships 19 Dec",
  "values":{"vib":2.2,"pm":1,"cover":44,"delay":0,"defect":1.0,"att":97,"change":2,"notes":0},
  "note_log":[]},
]

_W = {"vib":(4.0,1.8,1.0),"pm":(12,6,0.6),"cover":(30,8,-0.5),"delay":(1.5,1.3,0.5),
      "defect":(2.0,1.0,0.5),"att":(93,4,-0.3),"change":(6,3,0.3),"notes":(1.5,1.2,0.6)}

def predict(values):
    d = [{"key":k,"value":float(values[k]),"contribution":round(w*(values[k]-m)/s,3)}
         for k,(m,s,w) in _W.items()]
    z = -2.2 + sum(x["contribution"] for x in d)
    d.sort(key=lambda x: abs(x["contribution"]), reverse=True)
    return {"p": round(1/(1+math.exp(-z)),4), "drivers": d}

def get_metrics():
    return {"model":{"precision":0.7,"recall":0.34},"limit_alarm":{"precision":0.26,"recall":0.62}}

def explain(line, risk, role):
    top = risk["drivers"][0]["key"] if risk.get("drivers") else "signals"
    return (f"{line['name']} ({line['asset']}) has a {risk['p']:.0%} chance of disruption, "
            f"about Rs {risk['rupees_at_risk']:,.0f} at risk. Biggest driver: {top}.")
