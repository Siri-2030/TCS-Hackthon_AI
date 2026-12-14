"""ShiftWatch data: synthetic history and current lines. Standard library only."""
import copy
import random

# key: (min, max, higher_is_worse, decimals)
SIGNALS = {
    "vib": (1.5, 9, True, 1), "pm": (0, 30, True, 0), "cover": (2, 48, False, 0),
    "delay": (0, 24, True, 0), "defect": (0.5, 8, True, 1), "att": (65, 100, False, 0),
    "change": (0, 40, True, 0), "notes": (0, 6, True, 0),
}
_WEIGHTS = [3.2, 2, 3, 1.8, 2.8, 2.4, 1.4, 1.6]


def get_history(n=3000, seed=7):
    """n reproducible synthetic shifts: {"values": {...}, "disrupted": 0 or 1}."""
    rng = random.Random(seed)
    rows = []
    for _ in range(n):
        sev = [rng.random() ** 2 for _ in SIGNALS]  # 0 = healthy end, 1 = worst
        z = -7.6 + sum(w * s for w, s in zip(_WEIGHTS, sev))
        z += 3 * sev[0] * sev[1] + 3 * sev[2] * sev[3]
        p = 1 / (1 + 2.718281828459045 ** (-1.5 * z))
        values = {}
        for s, (key, (lo, hi, up, dec)) in zip(sev, SIGNALS.items()):
            raw = lo + s * (hi - lo) if up else hi - s * (hi - lo)
            values[key] = round(raw, dec) if dec else int(round(raw))
        rows.append({"values": values, "disrupted": int(rng.random() < p)})
    return rows


def _line(id, name, asset, units, margin, penalty, order, values, note_log):
    return {"id": id, "name": name, "asset": asset, "units": units, "margin": margin,
            "penalty": penalty, "order": order,
            "values": dict(zip(SIGNALS, values)), "note_log": note_log}


_LINES = [
    _line("L1", "Press shop", "Hydraulic press HP-02", 2400, 140, 0, "Internal feed to welding",
          [3.1, 2, 30, 0, 1.6, 94, 4, 0], ["09:10 Die change done on time."]),
    _line("L2", "CNC machining", "Spindle CNC-07", 620, 900, 450000, "Brake housings, ships 15 Dec",
          [7.4, 18, 26, 2, 3.1, 91, 8, 3],
          ["06:40 Spindle noise on CNC-07.", "09:15 Tool offset adjusted twice for bore size.",
           "11:30 Spindle running hot, fed rate reduced."]),
    _line("L3", "Welding cell", "Robot WR-03", 1100, 310, 200000, "Seat frames, ships 16 Dec",
          [3.6, 6, 7, 14, 2.2, 93, 6, 2],
          ["08:05 Supplier truck for tube stock held at Chakan.",
           "10:50 Only two bundles of 25 mm tube left."]),
    _line("L4", "Paint line", "Curing oven OV-01", 1500, 220, 0, "Buffer for assembly",
          [4.3, 9, 34, 0, 6.8, 85, 7, 3],
          ["07:20 Orange peel on first batch.", "10:10 Oven zone 3 temperature drifting."]),
    _line("L5", "Final assembly", "Conveyor CV-04", 800, 750, 350000, "Customer sequence order, 14 Dec",
          [3.2, 4, 17, 6, 2.4, 73, 31, 3],
          ["08:30 Three torque-station operators absent.",
           "11:00 Customer pulled 180 extra units into today."]),
    _line("L6", "Packing", "Strapper ST-01", 2000, 60, 0, "Stock orders",
          [2.4, 0, 40, 0, 0.9, 97, 2, 0], ["No issues reported."]),
]


def get_lines():
    return copy.deepcopy(_LINES)
