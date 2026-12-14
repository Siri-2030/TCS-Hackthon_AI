"""ShiftWatch API.  Run from the repo root:  uvicorn api.main:app"""
import os
from typing import Dict, Literal, Optional
from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from . import db, logic

Role = Literal["manager", "supervisor", "maintenance"]
app = FastAPI(title="ShiftWatch")

class SimulateIn(BaseModel):
    line_id: str
    action_id: Optional[str] = None
    values: Optional[Dict[str, float]] = None

class EscalationIn(BaseModel):
    line_id: str
    action_id: str

class StatusIn(BaseModel):
    status: Literal["open", "acknowledged", "closed"]

def _line_or_404(line_id):
    line = logic.get_line(line_id)
    if not line:
        raise HTTPException(404, f"Unknown line_id '{line_id}'")
    return line

@app.get("/health")
def health():
    return {"status": "ok"}

@app.get("/api/risks")
def risks(role: Role = "manager"):
    return logic.all_risks(role)

@app.get("/api/risks/{line_id}")
def risk(line_id: str, role: Role = "manager"):
    return logic.risk_item(_line_or_404(line_id), role)

@app.post("/api/simulate")
def simulate(body: SimulateIn):
    line = _line_or_404(body.line_id)
    if (body.action_id is None) == (body.values is None):
        raise HTTPException(422, "Send action_id OR values, not both")
    if body.action_id is not None:
        if body.action_id not in logic.ACTIONS:
            raise HTTPException(422, f"Unknown action_id '{body.action_id}'")
        values = logic.apply_action(line["values"], body.action_id)
    else:
        bad = [k for k in body.values if k not in logic.RANGE]
        if bad:
            raise HTTPException(422, f"Unknown signal keys: {bad}")
        values = {**line["values"], **body.values}   # partial values override the current ones
    return logic.score(line, values)

@app.get("/api/escalations")
def escalations():
    return db.list_all()

@app.post("/api/escalations")
def create_escalation(body: EscalationIn):
    _line_or_404(body.line_id)
    if body.action_id not in logic.ACTIONS:
        raise HTTPException(422, f"Unknown action_id '{body.action_id}'")
    return db.create(body.line_id, body.action_id, logic.ACTIONS[body.action_id]["owner"])

@app.patch("/api/escalations/{esc_id}")
def update_escalation(esc_id: int, body: StatusIn):
    esc, err = db.set_status(esc_id, body.status)
    if err == "not_found":
        raise HTTPException(404, "Escalation not found")
    if err:
        raise HTTPException(409, f"Cannot move from '{esc['status']}' to '{body.status}'")
    return esc

@app.get("/api/metrics")
def metrics():
    return logic.metrics()

_web = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "web")
if os.path.isdir(_web):       # mounted last so /api and /health win
    app.mount("/", StaticFiles(directory=_web, html=True), name="web")
