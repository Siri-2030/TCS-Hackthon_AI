"""Local: python -m pytest deploy. Live: BASE_URL=https://... python -m pytest deploy."""
import importlib
import os
from pathlib import Path

import httpx
import pytest

HAS_API = (Path(__file__).parents[1] / "api" / "main.py").exists()
MODULE = os.environ.get("APP_MODULE", "api.main:app" if HAS_API else "deploy.hello:app")
BASE_URL = os.environ.get("BASE_URL")
ROLES = ["manager", "supervisor", "maintenance"]
ITEM = {"id", "name", "asset", "units", "margin", "penalty", "order", "values", "note_log",
        "p", "rupees_at_risk", "drivers", "explanation", "actions", "level"}
METRICS = {"lines", "high_risk", "rupees_at_risk", "model_recall", "model_precision",
           "limit_recall", "limit_precision"}


@pytest.fixture(scope="module")
def client():
    if BASE_URL:
        with httpx.Client(base_url=BASE_URL, timeout=60) as c:
            yield c
    else:
        from fastapi.testclient import TestClient
        name, attr = MODULE.split(":")
        with TestClient(getattr(importlib.import_module(name), attr)) as c:
            yield c


@pytest.fixture(scope="module")
def full(client):
    # Skip only for hello-world. A broken real API must fail, not skip.
    if client.get("/api/metrics").status_code == 404 and (BASE_URL or not HAS_API):
        pytest.skip("only the hello-world app is running")
    return client


def get(client, path):
    response = client.get(path)
    assert response.status_code == 200, path
    return response.json()


def test_health(client):
    assert client.get("/health").status_code == 200


def test_frontend(full):
    assert "<html" in full.get("/").text.lower()


@pytest.mark.parametrize("role", ROLES)
def test_risks(full, role):
    items = get(full, f"/api/risks?role={role}")
    assert len(items) == 6
    assert all(ITEM <= item.keys() for item in items)


def test_metrics(full):
    assert METRICS <= get(full, "/api/metrics").keys()


def test_action_lowers_risk(full):
    line = get(full, "/api/risks/L2?role=manager")
    body = {"line_id": "L2", "action_id": "machine_inspect"}
    response = full.post("/api/simulate", json=body)
    assert response.status_code == 200
    assert response.json()["p"] < line["p"]


def test_escalation_is_saved_and_closed(full):
    body = {"line_id": "L2", "action_id": "machine_inspect"}
    response = full.post("/api/escalations", json=body)
    assert response.status_code in (200, 201)
    created = response.json()
    assert created["status"] == "open" and created["owner"] == "Maintenance"
    for status in ("acknowledged", "closed"):
        patched = full.patch(f"/api/escalations/{created['id']}", json={"status": status})
        assert patched.status_code == 200 and patched.json()["status"] == status
    saved = {e["id"]: e for e in get(full, "/api/escalations")}
    assert saved[created["id"]]["status"] == "closed"


# (action_id, target values), from "Action effects" in the contract
EFFECTS = {
    "machine_inspect": {"vib": 3.2, "pm": 0, "notes": 0},
    "machine_slow": {"vib": 5.0},
    "material_expedite": {"delay": 2, "cover": 24},
    "material_resequence": {"cover": 18},
    "quality_verify": {"defect": 2.0, "notes": 0},
    "workforce_reassign": {"att": 94},
    "demand_freeze": {"change": 8},
}


@pytest.mark.parametrize("action", EFFECTS)
def test_action_effects(full, action):
    before = get(full, "/api/risks/L2?role=manager")["values"]
    response = full.post("/api/simulate", json={"line_id": "L2", "action_id": action})
    assert response.status_code == 200
    expected = dict(before)
    for key, target in EFFECTS[action].items():
        expected[key] = (max if key in ("cover", "att") else min)(before[key], target)
    assert response.json()["values"] == pytest.approx(expected)


def level_of(p):
    return "critical" if p >= 0.6 else "watch" if p >= 0.3 else "ok"


def test_levels_and_high_risk_count(full):
    items = get(full, "/api/risks?role=manager")
    assert all(i["level"] == level_of(i["p"]) for i in items)
    assert get(full, "/api/metrics")["high_risk"] == sum(i["p"] >= 0.6 for i in items)


def test_model_files_committed():
    # Without these, ml would silently retrain on the server.
    root = Path(__file__).parents[1]
    if not (root / "ml").exists():
        pytest.skip("ml not merged yet")
    for name in ("model.joblib", "metrics.json"):
        assert (root / "ml" / name).is_file(), f"commit ml/{name}"
