"""Shared constants for /ml. Edit limits here, nowhere else."""
SIGNALS = ["vib", "pm", "cover", "delay", "defect", "att", "change", "notes"]

# Simple limit-alarm rule (the baseline we compare against).
# An alarm fires if ANY signal crosses its limit.  (op, limit)
# ASSUMPTION: limits are plant-style thresholds; confirm with the lead.
LIMITS = {
    "vib":    (">", 7.0),
    "pm":     (">", 21),
    "cover":  ("<", 20),
    "delay":  (">", 3),
    "defect": (">", 4.0),
    "att":    ("<", 88),
    "change": (">", 10),
    "notes":  (">", 4),
}
WATCH = 0.3       # alert cut-off: p >= WATCH raises an alert
CRITICAL = 0.6    # p >= CRITICAL is critical
THRESHOLD = WATCH # precision/recall are measured at the alert cut-off
SEED = 42
