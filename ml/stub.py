"""Stub: returns sample data matching the contract shapes."""
def predict(values):
    return {"p": 0.89, "drivers": [
        {"key": "vib", "value": values.get("vib", 7.4), "contribution": 2.1}]}

def metrics():
    return {"model_recall": 0.59, "model_precision": 0.47, "limit_recall": 0.67, "limit_precision": 0.24}

def get_metrics():
    return {**metrics(), "stub": True}

def level(p):
    return "critical" if p >= 0.6 else "watch" if p >= 0.3 else "ok"

def train():
    return get_metrics()
