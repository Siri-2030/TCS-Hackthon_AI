"""Real model: standardised logistic regression + limit-alarm baseline.

train()    -> run ONCE when the real data arrives; saves ml/model.joblib + ml/metrics.json
predict()  -> loads the saved model (trains once automatically if the files are missing)
metrics()  -> {model_recall, model_precision, limit_recall, limit_precision}
level(p)   -> "ok" (<0.3) | "watch" (>=0.3) | "critical" (>=0.6)
"""
import json, os
import numpy as np
import joblib
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import precision_score, recall_score
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler
from .config import SIGNALS, LIMITS, THRESHOLD, WATCH, CRITICAL, SEED
from .sample_data import make_sample

_DIR = os.path.dirname(os.path.abspath(__file__))          # absolute: works from any cwd
MODEL_PATH = os.environ.get("ML_MODEL_PATH", os.path.join(_DIR, "model.joblib"))
METRICS_PATH = os.environ.get("ML_METRICS_PATH", os.path.join(_DIR, "metrics.json"))
_cache = {}

LABEL_KEYS = ("disrupted", "failed", "label")

def _label(v):
    if isinstance(v, str):
        return int(v.strip().lower() in ("yes", "y", "true", "1"))
    return int(bool(v))

def normalise(rows):
    """Contract: {"values": {8 keys}, "disrupted": 0|1}. Flat records and yes/no also accepted."""
    out = []
    for r in rows:
        vals = r.get("values", r)
        key = next(k for k in LABEL_KEYS if k in r)
        out.append({"values": {k: float(vals[k]) for k in SIGNALS}, "failed": _label(r[key])})
    return out

def load_history():
    """data.get_history() if available, else the temporary sample."""
    try:
        from data import get_history
        rows = get_history()
        if rows:
            return normalise(rows), "data"
    except Exception:
        pass
    return make_sample(), "sample"

def limit_alarm(values):
    for k, (op, lim) in LIMITS.items():
        v = values[k]
        if (op == ">" and v > lim) or (op == "<" and v < lim):
            return 1
    return 0

def _matrix(rows):
    return np.array([[r["values"][k] for k in SIGNALS] for r in rows], float)

def train():
    rows, source = load_history()
    X, y = _matrix(rows), np.array([r["failed"] for r in rows])
    idx = np.arange(len(y))
    tr, te = train_test_split(idx, test_size=0.25, stratify=y, random_state=SEED)
    scaler = StandardScaler().fit(X[tr])
    clf = LogisticRegression(max_iter=1000).fit(scaler.transform(X[tr]), y[tr])
    p_te = clf.predict_proba(scaler.transform(X[te]))[:, 1]
    alarm = np.array([limit_alarm(rows[i]["values"]) for i in te])
    pr = lambda yp: {"precision": round(float(precision_score(y[te], yp, zero_division=0)), 3),
                     "recall": round(float(recall_score(y[te], yp, zero_division=0)), 3)}
    mdl, lim = pr((p_te >= THRESHOLD).astype(int)), pr(alarm)
    result = {"model": mdl, "limit_alarm": lim,
              "model_critical": pr((p_te >= CRITICAL).astype(int)),
              "holdout_size": int(len(te)), "failure_rate": round(float(y[te].mean()), 3),
              "threshold": THRESHOLD, "data_source": source, "stub": False,
              "model_precision": mdl["precision"], "model_recall": mdl["recall"],
              "limit_precision": lim["precision"], "limit_recall": lim["recall"]}
    _cache["m"] = {"scaler": scaler, "clf": clf}        # in memory first: works even if disk is read-only
    _cache["metrics"] = result
    try:
        joblib.dump(_cache["m"], MODEL_PATH)
        with open(METRICS_PATH, "w") as f:
            json.dump(result, f, indent=2)
    except OSError:
        pass
    return result

def _load():
    if "m" not in _cache:
        if os.path.exists(MODEL_PATH):
            _cache["m"] = joblib.load(MODEL_PATH)
        else:
            train()
    return _cache["m"]

def predict(values):
    """values: dict of the 8 signals -> {"p": float, "drivers": [...]}.
    contribution = log-odds shift vs an average line (coef * z-score)."""
    m = _load()
    x = np.array([[float(values[k]) for k in SIGNALS]])
    xs = m["scaler"].transform(x)
    contrib = m["clf"].coef_[0] * xs[0]
    p = float(m["clf"].predict_proba(xs)[0, 1])
    drivers = [{"key": k, "value": float(values[k]), "contribution": round(float(c), 3)}
               for k, c in zip(SIGNALS, contrib)]
    drivers.sort(key=lambda d: abs(d["contribution"]), reverse=True)
    return {"p": round(p, 4), "drivers": drivers}

def get_metrics():
    """Full report (nested + extra keys)."""
    if "metrics" not in _cache:
        if os.path.exists(METRICS_PATH):
            with open(METRICS_PATH) as f:
                _cache["metrics"] = json.load(f)
        else:
            train()
    return _cache["metrics"]

def metrics():
    """Contract shape: exactly four fractions, measured at the alert cut-off (p >= 0.3)."""
    m = get_metrics()
    return {k: m[k] for k in ("model_recall", "model_precision", "limit_recall", "limit_precision")}

def level(p):
    return "critical" if p >= CRITICAL else "watch" if p >= WATCH else "ok"

def check_ready():
    """Strict-mode check (API_STRICT=1): the committed files must exist and load. No silent training."""
    for p in (MODEL_PATH, METRICS_PATH):
        if not os.path.exists(p):
            raise FileNotFoundError(f"{p} missing: commit ml/model.joblib and ml/metrics.json")
    _load(); get_metrics()
    p = predict({"vib": 2.8, "pm": 0, "cover": 36, "delay": 0, "defect": 1.2, "att": 96, "change": 3, "notes": 0})
    assert level(p["p"]) in ("ok", "watch", "critical")
