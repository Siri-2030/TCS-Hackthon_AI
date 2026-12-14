import math
from ml import predict, get_metrics
from ml.config import SIGNALS

L2 = {"vib": 7.4, "pm": 18, "cover": 26, "delay": 2,
      "defect": 3.1, "att": 91, "change": 8, "notes": 3}
CALM = {"vib": 2.5, "pm": 5, "cover": 40, "delay": 0,
        "defect": 1.0, "att": 97, "change": 3, "notes": 0}

def test_shape_matches_contract():
    r = predict(L2)
    assert set(r) == {"p", "drivers"} and 0 <= r["p"] <= 1
    assert {d["key"] for d in r["drivers"]} == set(SIGNALS)
    assert all(set(d) == {"key", "value", "contribution"} for d in r["drivers"])

def test_risky_line_scores_higher_than_calm_line():
    assert predict(L2)["p"] > predict(CALM)["p"]

def test_higher_vibration_raises_risk():
    assert predict({**L2, "vib": 9})["p"] > predict({**L2, "vib": 3})["p"]

def test_drivers_sorted_by_impact():
    c = [abs(d["contribution"]) for d in predict(L2)["drivers"]]
    assert c == sorted(c, reverse=True)

def test_metrics_present_and_model_beats_alarm_on_one_axis():
    m = get_metrics()
    for k in ("model", "limit_alarm"):
        assert 0 <= m[k]["precision"] <= 1 and 0 <= m[k]["recall"] <= 1
    assert (m["model"]["precision"] > m["limit_alarm"]["precision"]
            or m["model"]["recall"] > m["limit_alarm"]["recall"])

def test_loader_accepts_disrupted_yes_no():
    from ml.model import normalise
    flat = [{**L2, "disrupted": "yes"}, {"values": CALM, "disrupted": "no"}]
    assert [r["failed"] for r in normalise(flat)] == [1, 0]

def test_flat_metric_keys():
    m = get_metrics()
    for k in ("model_precision", "model_recall", "limit_precision", "limit_recall"):
        assert 0 <= m[k] <= 1

def test_alert_cutoffs():
    from ml.config import WATCH, CRITICAL, THRESHOLD
    assert (WATCH, CRITICAL, THRESHOLD) == (0.3, 0.6, 0.3)
    assert get_metrics()["threshold"] == 0.3

def test_metrics_contract_shape():
    from ml import metrics
    m = metrics()
    assert set(m) == {"model_recall", "model_precision", "limit_recall", "limit_precision"}
    assert all(0 <= v <= 1 for v in m.values())

def test_level_cutoffs():
    from ml import level
    assert [level(x) for x in (0.0, 0.29, 0.3, 0.59, 0.6, 1.0)] == ["ok", "ok", "watch", "watch", "critical", "critical"]

def test_get_history_contract_shape_loads():
    from ml.model import normalise
    rows = [{"values": CALM, "disrupted": 0}, {"values": L2, "disrupted": 1}]
    assert [r["failed"] for r in normalise(rows)] == [0, 1]

def test_train_survives_unwritable_model_path(tmp_path, monkeypatch):
    import ml.model as mm
    monkeypatch.setattr(mm, "MODEL_PATH", str(tmp_path / "nope" / "m.joblib"))
    monkeypatch.setattr(mm, "METRICS_PATH", str(tmp_path / "nope" / "m.json"))
    mm._cache.clear()
    assert mm.train()["model_recall"] >= 0 and 0 <= mm.predict(L2)["p"] <= 1
    mm._cache.clear()

def test_level_returns_exact_strings():
    from ml import level
    assert {level(x / 100) for x in range(101)} == {"ok", "watch", "critical"}

def test_check_ready_fails_when_files_missing(tmp_path, monkeypatch):
    import pytest, ml.model as mm
    monkeypatch.setattr(mm, "MODEL_PATH", str(tmp_path / "m.joblib"))
    monkeypatch.setattr(mm, "METRICS_PATH", str(tmp_path / "m.json"))
    with pytest.raises(FileNotFoundError):
        mm.check_ready()

def test_check_ready_passes_after_train(tmp_path, monkeypatch):
    import ml.model as mm
    monkeypatch.setattr(mm, "MODEL_PATH", str(tmp_path / "m.joblib"))
    monkeypatch.setattr(mm, "METRICS_PATH", str(tmp_path / "m.json"))
    mm._cache.clear(); mm.train(); mm._cache.clear()
    mm.check_ready(); mm._cache.clear()
