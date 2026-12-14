"""Exact ShiftWatch shared data contract from the supplied build plan."""
from typing import Any

INPUT_FEATURES = ["vib", "pm", "cover", "delay", "defect", "att", "change", "notes"]
TARGET = "disrupted"
TARGET_HORIZON_HOURS = 8
FEATURE_DEFINITIONS = {
    "vib": {"meaning":"Machine vibration", "unit":"mm/s", "healthy":2.8, "min":1.5, "max":9.0, "risk":"higher"},
    "pm": {"meaning":"Preventive maintenance overdue duration", "unit":"days", "healthy":0, "min":0, "max":30, "risk":"higher"},
    "cover": {"meaning":"Material stock cover", "unit":"hours", "healthy":36, "min":2, "max":48, "risk":"lower"},
    "delay": {"meaning":"Inbound supplier delay", "unit":"hours", "healthy":0, "min":0, "max":24, "risk":"higher"},
    "defect": {"meaning":"Product defect rate", "unit":"percent", "healthy":1.2, "min":0.5, "max":8.0, "risk":"higher"},
    "att": {"meaning":"Skilled-operator attendance", "unit":"percent", "healthy":96, "min":65, "max":100, "risk":"lower"},
    "change": {"meaning":"Schedule change from plan", "unit":"percent", "healthy":3, "min":0, "max":40, "risk":"higher"},
    "notes": {"meaning":"Operator issue notes during previous 24 hours", "unit":"count", "healthy":0, "min":0, "max":6, "risk":"higher"},
}

def line_contract(line_id: str, name: str, asset: str, units: int, margin: float, penalty: float, order: str, values: dict[str, Any], note_log: list[str]) -> dict[str, Any]:
    return {"id":line_id,"name":name,"asset":asset,"units":int(units),"margin":float(margin),"penalty":float(penalty),"order":order,"values":{k:float(values[k]) if k not in {"pm","notes"} else int(values[k]) for k in INPUT_FEATURES},"note_log":list(note_log)}
