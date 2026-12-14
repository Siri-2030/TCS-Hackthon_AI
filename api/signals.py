"""The 8 signal keys, units and ranges from the contract ("Signal keys and units")."""
SIGNALS = {
    "vib":    {"unit": "mm/s",  "healthy": 2.8, "min": 1.5, "max": 9,   "lower_is_worse": False},
    "pm":     {"unit": "days",  "healthy": 0,   "min": 0,   "max": 30,  "lower_is_worse": False},
    "cover":  {"unit": "hours", "healthy": 36,  "min": 2,   "max": 48,  "lower_is_worse": True},
    "delay":  {"unit": "hours", "healthy": 0,   "min": 0,   "max": 24,  "lower_is_worse": False},
    "defect": {"unit": "%",     "healthy": 1.2, "min": 0.5, "max": 8,   "lower_is_worse": False},
    "att":    {"unit": "%",     "healthy": 96,  "min": 65,  "max": 100, "lower_is_worse": True},
    "change": {"unit": "%",     "healthy": 3,   "min": 0,   "max": 40,  "lower_is_worse": False},
    "notes":  {"unit": "count", "healthy": 0,   "min": 0,   "max": 6,   "lower_is_worse": False},
}


def clamp_values(values):
    """Keep every known signal inside its contract range."""
    out = dict(values)
    for k, v in values.items():
        s = SIGNALS.get(k)
        if s:
            out[k] = round(min(max(v, s["min"]), s["max"]), 3)
    return out
