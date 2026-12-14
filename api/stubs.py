"""Fallback stubs, used ONLY if the real data/ml/ai modules cannot be imported.
adapters.py logs a warning whenever a stub is active."""
import copy
import math

_LINES = [
    {"id": "L1", "name": "Press shop", "asset": "Press P-03", "units": 400, "margin": 700,
     "penalty": 120000, "order": "Door panels, ships 16 Dec",
     "values": {"vib": 3.1, "pm": 2, "cover": 40, "delay": 0, "defect": 1.3, "att": 95, "change": 4, "notes": 0},
     "note_log": []},
    {"id": "L2", "name": "CNC machining", "asset": "Spindle CNC-07", "units": 620, "margin": 900,
     "penalty": 450000, "order": "Brake housings, ships 15 Dec",
     "values": {"vib": 7.4, "pm": 18, "cover": 26, "delay": 2, "defect": 3.1, "att": 91, "change": 8, "notes": 3},
     "note_log": ["06:40 Spindle noise on CNC-07."]},
    {"id": "L3", "name": "Welding", "asset": "Robot W-12", "units": 300, "margin": 1100,
     "penalty": 200000, "order": "Chassis frames, ships 18 Dec",
     "values": {"vib": 4.2, "pm": 7, "cover": 30, "delay": 1, "defect": 2.2, "att": 92, "change": 9, "notes": 1},
     "note_log": []},
    {"id": "L4", "name": "Paint", "asset": "Oven PO-02", "units": 500, "margin": 600,
     "penalty": 80000, "order": "Panels, ships 20 Dec",
     "values": {"vib": 2.6, "pm": 0, "cover": 44, "delay": 0, "defect": 1.0, "att": 97, "change": 2, "notes": 0},
     "note_log": []},
    {"id": "L5", "name": "Assembly", "asset": "Conveyor A-01", "units": 800, "margin": 500,
     "penalty": 300000, "order": "Gearboxes, ships 17 Dec",
     "values": {"vib": 5.5, "pm": 12, "cover": 20, "delay": 4, "defect": 2.6, "att": 82, "change": 14, "notes": 2},
     "note_log": ["07:10 Two operators absent."]},
    {"id": "L6", "name": "Packing", "asset": "Packer K-05", "units": 900, "margin": 300,
     "penalty": 50000, "order": "Spares, ships 22 Dec",
     "values": {"vib": 2.2, "pm": 1, "cover": 38, "delay": 0, "defect": 0.9, "att": 96, "change": 3, "notes": 0},
     "note_log": []},
]
_HEALTHY = {"vib": 2.8, "pm": 0, "cover": 36, "delay": 0, "defect": 1.2, "att": 96, "change": 3, "notes": 0}
_W = {"vib": 0.35, "pm": 0.05, "cover": -0.04, "delay": 0.10, "defect": 0.30, "att": -0.05, "change": 0.04, "notes": 0.25}
_BIAS = -2.7


def get_lines():
    return copy.deepcopy(_LINES)


def predict(values):
    terms = {k: _W[k] * (v - _HEALTHY[k]) for k, v in values.items() if k in _W}
    z = _BIAS + sum(terms.values())
    drivers = [{"key": k, "value": values[k], "contribution": round(c, 3)} for k, c in terms.items()]
    drivers.sort(key=lambda d: -abs(d["contribution"]))
    return {"p": round(1 / (1 + math.exp(-z)), 4), "drivers": drivers[:4]}


def explain(line, risk, role):
    top = risk["drivers"][0]["key"] if risk.get("drivers") else "n/a"
    return (f"{line['name']} ({line['asset']}): failure probability {risk['p']:.0%}, "
            f"about Rs {risk['rupees_at_risk']:,.0f} at risk. Main driver: {top}. (stub text, {role} view)")


def metrics():
    return {"model_recall": 0.84, "model_precision": 0.71, "limit_recall": 0.52, "limit_precision": 0.38}


def level(p):
    """Fallback only. The real cut-offs live in ml.level (watch p >= 0.3, critical p >= 0.6)."""
    return "critical" if p >= 0.6 else "watch" if p >= 0.3 else "ok"
