"""Writes one sample JSON per endpoint into api/samples/ (Member 4 builds against these).
Run from repo root:  python -m api.make_samples"""
import json, os, tempfile
os.environ["SHIFTWATCH_DB"] = os.path.join(tempfile.mkdtemp(), "s.db")
from fastapi.testclient import TestClient
from api.main import app

OUT = os.path.join(os.path.dirname(__file__), "samples")
os.makedirs(OUT, exist_ok=True)
c = TestClient(app)
def save(name, resp):
    with open(os.path.join(OUT, name + ".json"), "w") as f:
        json.dump(resp.json(), f, indent=2)
save("health", c.get("/health"))
save("risks_manager", c.get("/api/risks?role=manager"))
save("risks_supervisor", c.get("/api/risks?role=supervisor"))
save("risks_maintenance", c.get("/api/risks?role=maintenance"))
save("risk_L2", c.get("/api/risks/L2?role=manager"))
save("simulate_action", c.post("/api/simulate", json={"line_id": "L2", "action_id": "machine_inspect"}))
save("simulate_values", c.post("/api/simulate", json={"line_id": "L2", "values": {"vib": 3.0}}))
e = c.post("/api/escalations", json={"line_id": "L2", "action_id": "machine_inspect"})
save("escalation_create", e)
save("escalation_patch", c.patch(f"/api/escalations/{e.json()['id']}", json={"status": "acknowledged"}))
save("escalations", c.get("/api/escalations"))
save("metrics", c.get("/api/metrics"))
print("samples written to", OUT)
