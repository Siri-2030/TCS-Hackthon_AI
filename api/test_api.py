import pytest
from fastapi.testclient import TestClient

from api.main import app
from api.scoring import impact_of


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("ESCALATION_DB", str(tmp_path / "t.db"))
    with TestClient(app) as c:
        yield c


def test_impact_formula():
    assert impact_of({"units": 620, "margin": 900, "penalty": 450000})["total"] == 1_008_000


def test_effects_are_targets():
    from api.actions import apply_effects
    v = {"vib": 7.4, "pm": 18, "cover": 40, "delay": 2, "defect": 3.1, "att": 91, "change": 8, "notes": 3}
    out = apply_effects(v, {"vib": 3.2, "pm": 0, "cover": 24, "att": 94})
    assert out["vib"] == 3.2 and out["pm"] == 0
    assert out["cover"] == 40  # lower is worse: max(current, target), never reduced
    assert out["att"] == 94
    better = {**v, "vib": 2.0, "att": 97}
    out2 = apply_effects(better, {"vib": 3.2, "att": 94})
    assert out2["vib"] == 2.0 and out2["att"] == 97  # already better than target: unchanged


def test_levels():
    from api.service import level_of
    assert [level_of(p) for p in (0.1, 0.3, 0.59, 0.6, 0.9)] == ["ok", "watch", "watch", "critical", "critical"]


def test_health_and_manager_ranking(client):
    assert client.get("/health").json() == {"status": "ok"}
    rows = client.get("/api/risks").json()
    assert len(rows) == 6
    rs = [r["rupees_at_risk"] for r in rows]
    assert rs == sorted(rs, reverse=True)
    item = rows[0]
    for k in ("id", "name", "values", "p", "rupees_at_risk", "drivers", "explanation", "level", "actions"):
        assert k in item
    assert list(item)[-6:] == ["p", "rupees_at_risk", "drivers", "explanation", "level", "actions"]
    from api.service import level_of
    assert all(r["level"] in ("ok", "watch", "critical") and r["level"] == level_of(r["p"]) for r in rows)
    for a in item["actions"]:
        assert set(a) == {"id", "label", "owner", "cost"}


def test_role_views(client):
    for role, owner in (("supervisor", "Supervisor"), ("maintenance", "Maintenance")):
        for r in client.get(f"/api/risks?role={role}").json():
            assert all(a["owner"] == owner for a in r["actions"])
    assert client.get("/api/risks?role=ceo").status_code == 422


def test_one_risk_and_simulate(client):
    d = client.get("/api/risks/L2?role=manager").json()
    assert d["id"] == "L2"
    base = d["rupees_at_risk"]
    sim = client.post("/api/simulate", json={"line_id": "L2", "action_id": "machine_inspect"}).json()
    assert list(sim) == ["p", "rupees_at_risk", "drivers", "values", "level"]
    assert sim["level"] in ("ok", "watch", "critical") and sim["rupees_at_risk"] < base
    sim2 = client.post("/api/simulate", json={"line_id": "L2", "values": {"vib": 100}}).json()
    assert sim2["values"]["vib"] == 9 and "level" in sim2  # clamped to contract range
    both = {"line_id": "L2", "action_id": "machine_inspect", "values": {"vib": 3}}
    assert client.post("/api/simulate", json=both).status_code == 422
    assert client.post("/api/simulate", json={"line_id": "L2"}).status_code == 422
    assert client.post("/api/simulate", json={"line_id": "L2", "values": {"zzz": 1}}).status_code == 422
    assert client.get("/api/risks/NOPE").status_code == 404


def test_escalation_flow(client):
    body = {"line_id": "L2", "action_id": "machine_inspect"}
    r = client.post("/api/escalations", json=body)
    e = r.json()
    assert r.status_code == 201 and e["owner"] == "Maintenance" and e["status"] == "open"
    assert set(e) == {"id", "line_id", "action_id", "owner", "status", "created_at"}
    assert e["created_at"].endswith("+05:30")
    assert client.post("/api/escalations", json=body).json()["id"] == e["id"]
    assert len(client.get("/api/escalations").json()) == 1
    url = f"/api/escalations/{e['id']}"
    assert client.patch(url, json={"status": "closed"}).status_code == 409  # must acknowledge first
    assert client.patch(url, json={"status": "acknowledged"}).json()["status"] == "acknowledged"
    assert client.patch(url, json={"status": "closed"}).json()["status"] == "closed"
    assert client.patch(url, json={"status": "done"}).status_code == 422
    assert client.patch("/api/escalations/999", json={"status": "acknowledged"}).status_code == 404
    assert client.post("/api/escalations", json={"line_id": "L2", "action_id": "x"}).status_code == 404


def test_metrics_shape(client):
    m = client.get("/api/metrics").json()
    assert list(m) == ["lines", "high_risk", "rupees_at_risk", "model_recall", "model_precision",
                       "limit_recall", "limit_precision"]
    assert m["lines"] == 6
