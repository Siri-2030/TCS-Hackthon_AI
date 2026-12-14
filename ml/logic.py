"""Impact, ranking, actions and scoring. Signal keys/units follow the build plan."""
import json
from . import stubs

try:
    from data import get_lines as _get_lines
except Exception:
    _get_lines = lambda: stubs.LINES
try:
    from ml import predict, get_metrics
except Exception:
    predict, get_metrics = stubs.predict, stubs.get_metrics
try:
    from ai.explain import explain as _explain
except Exception:
    _explain = stubs.explain

HIGH_RISK = 0.6
ROLES = ("manager", "supervisor", "maintenance")
# healthy range per signal (build plan): used so an action never pushes a value past it
RANGE = {"vib":(1.5,9),"pm":(0,30),"cover":(2,48),"delay":(0,24),
         "defect":(0.5,8),"att":(65,100),"change":(0,40),"notes":(0,6)}

# action_id: label, owner, cost (Rs) from the plan; effects = signal changes (OUR ASSUMPTION)
ACTIONS = {
 "machine_inspect":     {"label":"Inspect the machine","owner":"Maintenance","cost":18000,"effects":{"vib":-3.5,"pm":-15}},
 "machine_slow":        {"label":"Slow the machine","owner":"Supervisor","cost":9000,"effects":{"vib":-2.0,"defect":-0.5}},
 "material_expedite":   {"label":"Expedite material","owner":"Stores","cost":22000,"effects":{"cover":14,"delay":-4}},
 "material_resequence": {"label":"Re-sequence material","owner":"Supervisor","cost":8000,"effects":{"cover":8,"delay":-2}},
 "quality_verify":      {"label":"Verify quality","owner":"Quality","cost":12000,"effects":{"defect":-1.5,"notes":-1}},
 "workforce_reassign":  {"label":"Reassign skilled operators","owner":"Supervisor","cost":14000,"effects":{"att":6}},
 "demand_freeze":       {"label":"Freeze demand changes","owner":"Plant manager","cost":6000,"effects":{"change":-6}},
}
MAX_ACTIONS = 3

def lines():
    return _get_lines()

def get_line(line_id):
    return next((l for l in lines() if l["id"] == line_id), None)

def impact(line):
    """Rupees lost if the line is disrupted: lost units x margin + order penalty."""
    return line["units"] * line["margin"] + line["penalty"]

def score(line, values=None):
    values = values or line["values"]
    pred = predict(values)
    return {"p": pred["p"], "rupees_at_risk": round(pred["p"] * impact(line)),
            "drivers": pred["drivers"], "values": values}

def apply_action(values, action_id):
    out = dict(values)
    for k, d in ACTIONS[action_id]["effects"].items():
        lo, hi = RANGE[k]
        out[k] = round(max(out[k] + d, lo) if d < 0 else min(out[k] + d, hi), 2)
        if (d < 0 and values[k] < out[k]) or (d > 0 and values[k] > out[k]):
            out[k] = values[k]            # already beyond the healthy bound: leave unchanged
    return out

def action_options(line, base):
    opts = []
    for aid, a in ACTIONS.items():
        sim = score(line, apply_action(line["values"], aid))
        saved = base["rupees_at_risk"] - sim["rupees_at_risk"]
        if saved > 0:
            opts.append((saved, {"id": aid, "label": a["label"], "owner": a["owner"], "cost": a["cost"]}))
    opts.sort(key=lambda t: -t[0])
    return [o for _, o in opts[:MAX_ACTIONS]]

_expl_cache = {}
def _explanation(line, risk, role):
    key = (line["id"], role, round(risk["p"], 2), json.dumps(line["values"], sort_keys=True))
    if key not in _expl_cache:
        try:
            _expl_cache[key] = str(_explain(line, {k: risk[k] for k in ("p","rupees_at_risk","drivers")}, role))
        except Exception:
            _expl_cache[key] = stubs.explain(line, risk, role)
    return _expl_cache[key]

def risk_item(line, role="manager"):
    r = score(line)
    item = {k: line[k] for k in ("id","name","asset","units","margin","penalty","order","values","note_log")}
    item.update(p=r["p"], rupees_at_risk=r["rupees_at_risk"], drivers=r["drivers"],
                explanation=_explanation(line, r, role), actions=action_options(line, r))
    return item

def rank(items, role):
    if role == "manager":        # biggest rupees first
        return sorted(items, key=lambda i: -i["rupees_at_risk"])
    if role == "supervisor":     # most likely first
        return sorted(items, key=lambda i: -i["p"])
    machine = lambda i: sum(d["contribution"] for d in i["drivers"] if d["key"] in ("vib", "pm"))
    return sorted(items, key=lambda i: -machine(i))   # maintenance: machine signals

def all_risks(role):
    return rank([risk_item(l, role) for l in lines()], role)

def metrics():
    rs = [score(l) for l in lines()]
    m = get_metrics()
    return {"lines": len(rs), "high_risk": sum(r["p"] >= HIGH_RISK for r in rs),
            "rupees_at_risk": sum(r["rupees_at_risk"] for r in rs),
            "model_recall": m["model"]["recall"], "model_precision": m["model"]["precision"],
            "limit_recall": m["limit_alarm"]["recall"], "limit_precision": m["limit_alarm"]["precision"]}
