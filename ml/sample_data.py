"""Temporary synthetic history, used until /data delivers real records.
Distributions follow the build plan's healthy values and ranges.
Each record: {"values": {8 signals}, "failed": 0|1}."""
import numpy as np
from .config import SIGNALS, SEED

_W = {"vib": 1.0, "pm": 0.6, "cover": -0.5, "delay": 0.5,
      "defect": 0.5, "att": -0.3, "change": 0.3, "notes": 0.6}

def make_sample(n=3000, seed=SEED):
    r = np.random.default_rng(seed)
    c = np.clip
    X = {
        "vib":    c(r.normal(3.2, 1.4, n), 1.5, 9),
        "pm":     c(r.normal(4, 7, n), 0, 30),
        "cover":  c(r.normal(34, 8, n), 2, 48),
        "delay":  c(r.exponential(2.5, n), 0, 24),
        "defect": c(r.normal(1.8, 0.9, n), 0.5, 8),
        "att":    c(r.normal(93, 5, n), 65, 100),
        "change": c(r.normal(5, 4, n), 0, 40),
        "notes":  c(r.poisson(1.2, n), 0, 6).astype(float),
    }
    z = -2.2 + sum(_W[k] * (X[k] - X[k].mean()) / X[k].std() for k in SIGNALS)
    z += r.normal(0, 0.5, n)
    y = (r.random(n) < 1 / (1 + np.exp(-z))).astype(int)
    return [{"values": {k: float(X[k][i]) for k in SIGNALS}, "failed": int(y[i])}
            for i in range(n)]
