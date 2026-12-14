import pytest

from ai import explain as ex

LINE = {"id": "L2", "name": "CNC machining", "asset": "Spindle CNC-07", "units": 620,
        "margin": 900, "penalty": 450000, "order": "Brake housings, ships 15 Dec",
        "values": {"vib": 7.4}, "note_log": ["06:40 Spindle noise on CNC-07."]}
RISK = {"p": 0.89, "level": "critical", "rupees_at_risk": 897420, "drivers": [{"key": "vib", "value": 7.4, "contribution": 2.1}]}


@pytest.fixture(autouse=True)
def no_key(monkeypatch):
    monkeypatch.delenv("LLM_API_KEY", raising=False)


@pytest.mark.parametrize("role,expected", [
    ("manager", "₹897,420"), ("supervisor", "620"), ("maintenance", "Spindle CNC-07")])
def test_template(role, expected):
    text = ex.explain(LINE, RISK, role)
    assert "89%" in text and "critical" in text and "machine vibration 7.4 mm/s (healthy 2.8 mm/s)" in text and expected in text


def test_good_llm_reply_is_used(monkeypatch):
    monkeypatch.setenv("LLM_API_KEY", "x")
    monkeypatch.setattr(ex, "_call_llm", lambda s, u: "L2 is at 89% risk.")
    assert ex.explain(LINE, RISK, "manager") == "L2 is at 89% risk."


def test_invented_number_falls_back(monkeypatch):
    monkeypatch.setenv("LLM_API_KEY", "x")
    monkeypatch.setattr(ex, "_call_llm", lambda s, u: "Failure in 3 hours.")
    assert "Main drivers" in ex.explain(LINE, RISK, "manager")


def test_error_falls_back(monkeypatch):
    monkeypatch.setenv("LLM_API_KEY", "x")

    def boom(s, u):
        raise TimeoutError

    monkeypatch.setattr(ex, "_call_llm", boom)
    assert "Main drivers" in ex.explain(LINE, RISK, "maintenance")
