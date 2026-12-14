import pytest
from fastapi.testclient import TestClient

@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("SHIFTWATCH_DB", str(tmp_path / "t.db"))
    from api.main import app
    return TestClient(app)

KEYS = {"id","name","asset","units","margin","penalty","order","values","note_log",
        "p","rupees_at_risk","drivers","explanation","actions"}

def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}

def test_risk_items_match_contract(client):
    items = client.get("/api/risks?role=manager").json()
    assert len(items) == 6 and all(set(i) == KEYS for i in items)
    for a in items[0]["actions"]:
        assert set(a) == {"id", "label", "owner", "cost"}

def test_role_ordering(client):
    m = client.get("/api/risks?role=manager").json()
    s = client.get("/api/risks?role=supervisor").json()
    assert [i["rupees_at_risk"] for i in m] == sorted([i["rupees_at_risk"] for i in m], reverse=True)
    assert [i["p"] for i in s] == sorted([i["p"] for i in s], reverse=True)
    assert client.get("/api/risks?role=maintenance").status_code == 200
    assert client.get("/api/risks?role=boss").status_code == 422

def test_rupees_formula(client):
    i = client.get("/api/risks/L2").json()
    assert i["rupees_at_risk"] == round(i["p"] * (620 * 900 + 450000))
    assert client.get("/api/risks/L99").status_code == 404

def test_action_lowers_risk(client):
    base = client.get("/api/risks/L2").json()
    r = client.post("/api/simulate", json={"line_id": "L2", "action_id": "machine_inspect"}).json()
    assert set(r) == {"p", "rupees_at_risk", "drivers", "values"}
    assert r["p"] < base["p"] and r["rupees_at_risk"] < base["rupees_at_risk"]

def test_simulate_values_and_validation(client):
    r = client.post("/api/simulate", json={"line_id": "L2", "values": {"vib": 2.0}}).json()
    assert r["values"]["vib"] == 2.0 and r["values"]["pm"] == 18
    both = {"line_id": "L2", "action_id": "machine_slow", "values": {"vib": 2.0}}
    assert client.post("/api/simulate", json=both).status_code == 422
    assert client.post("/api/simulate", json={"line_id": "L2"}).status_code == 422
    assert client.post("/api/simulate", json={"line_id": "L2", "action_id": "nope"}).status_code == 422

def test_escalation_lifecycle_persists(client):
    e = client.post("/api/escalations", json={"line_id": "L2", "action_id": "machine_inspect"}).json()
    assert e["status"] == "open" and e["owner"] == "Maintenance" and e["created_at"].endswith("+05:30")
    assert client.patch(f"/api/escalations/{e['id']}", json={"status": "closed"}).status_code == 409
    ack = client.patch(f"/api/escalations/{e['id']}", json={"status": "acknowledged"}).json()
    assert ack["status"] == "acknowledged" and ack["id"] == e["id"]
    from api.main import app
    fresh = TestClient(app)                       # new client = "after refresh"
    assert fresh.get("/api/escalations").json()[0]["status"] == "acknowledged"
    assert client.patch("/api/escalations/999", json={"status": "acknowledged"}).status_code == 404
    assert client.post("/api/escalations", json={"line_id": "L2", "action_id": "x"}).status_code == 422

def test_metrics(client):
    m = client.get("/api/metrics").json()
    assert set(m) == {"lines","high_risk","rupees_at_risk","model_recall","model_precision",
                      "limit_recall","limit_precision"}
    assert m["lines"] == 6 and 0 <= m["model_recall"] <= 1
