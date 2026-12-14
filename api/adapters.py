"""Imports the other members' modules. Falls back to stubs so /api runs before they ship.
Set API_STRICT=1 in production (Docker): a missing module then stops the app at startup
instead of silently serving stub numbers."""
import logging
import os
import time

from . import stubs

log = logging.getLogger("api")
STRICT = os.environ.get("API_STRICT") == "1"
METRIC_KEYS = ("model_recall", "model_precision", "limit_recall", "limit_precision")


def _use(name, loader, fallback):
    try:
        return loader()
    except Exception as e:  # noqa: BLE001
        if STRICT:
            raise RuntimeError(f"API_STRICT=1 and {name} is unavailable: {e}") from e
        log.warning("%s unavailable (%s); using stub", name, e)
        return fallback


def _load_get_lines():
    from data import get_lines  # Member 1
    return get_lines


def _load_predict():
    from ml import predict  # Member 2
    return predict


def _load_level():
    from ml import level  # Member 2 owns the 0.3 / 0.6 cut-offs: ml.level(p) -> "ok" | "watch" | "critical"
    return level


def _load_explain():
    from ai.explain import explain  # Member 5
    return explain


def _load_metrics():
    import ml  # Member 2: ml.metrics() reads the committed ml/metrics.json
    m = ml.metrics
    return m if callable(m) else m.metrics  # tolerate ml/metrics.py being picked up as a module


get_lines = _use("data.get_lines", _load_get_lines, stubs.get_lines)
predict = _use("ml.predict", _load_predict, stubs.predict)
level = _use("ml.level", _load_level, stubs.level)
_explain = _use("ai.explain", _load_explain, stubs.explain)
_metrics = _use("ml.metrics", _load_metrics, stubs.metrics)
_cache = {"t": 0.0, "v": None}


def explain(line, risk, role):
    try:
        return _explain(line, risk, role)
    except Exception as e:  # noqa: BLE001  the explainer must never break the API
        log.warning("explain failed: %s", e)
        return f"{line['name']}: Rs {risk['rupees_at_risk']:,.0f} at risk ({risk['p']:.0%} failure probability)."


def ml_metrics():
    """Cached for 30 s so a slow read is not repeated on every poll."""
    if _cache["v"] is not None and time.time() - _cache["t"] < 30:
        return _cache["v"]
    try:
        m = _metrics()
        v = {k: float(m[k]) for k in METRIC_KEYS}
    except Exception as e:  # noqa: BLE001
        if STRICT:
            raise
        log.warning("ml.metrics unusable (%s); using stub numbers", e)
        return stubs.metrics()
    _cache.update(t=time.time(), v=v)
    return v
