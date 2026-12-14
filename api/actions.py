from .scoring import score_line
from .signals import SIGNALS, clamp_values

# effects are TARGET values from the contract ("Action effects"), not amounts to subtract.
# Lower-is-worse signals (cover, att) use max(current, target); all others use min(current, target).
# owner and cost also come from the contract; labels are ours.
ACTIONS = [
    {"id": "machine_inspect", "label": "Inspect and service the machine", "owner": "Maintenance",
     "cost": 18000, "effects": {"vib": 3.2, "pm": 0, "notes": 0}},
    {"id": "machine_slow", "label": "Slow the machine", "owner": "Supervisor",
     "cost": 9000, "effects": {"vib": 5.0}},
    {"id": "material_expedite", "label": "Expedite material", "owner": "Stores",
     "cost": 22000, "effects": {"delay": 2, "cover": 24}},
    {"id": "material_resequence", "label": "Resequence material", "owner": "Supervisor",
     "cost": 8000, "effects": {"cover": 18}},
    {"id": "quality_verify", "label": "Add quality verification", "owner": "Quality",
     "cost": 12000, "effects": {"defect": 2.0, "notes": 0}},
    {"id": "workforce_reassign", "label": "Reassign skilled operators", "owner": "Supervisor",
     "cost": 14000, "effects": {"att": 94}},
    {"id": "demand_freeze", "label": "Freeze demand changes", "owner": "Plant manager",
     "cost": 6000, "effects": {"change": 8}},
]
ACTION_BY_ID = {a["id"]: a for a in ACTIONS}
ROLE_OWNERS = {"manager": None, "supervisor": {"Supervisor"}, "maintenance": {"Maintenance"}}  # None = all


def actions_for_role(role):
    owners = ROLE_OWNERS[role]
    return ACTIONS if owners is None else [a for a in ACTIONS if a["owner"] in owners]


def apply_effects(values, effects):
    """A signal already better than the target is left alone (the action cannot make it worse)."""
    out = dict(values)
    for k, target in effects.items():
        if k in out:
            out[k] = max(out[k], target) if SIGNALS[k]["lower_is_worse"] else min(out[k], target)
    return clamp_values(out)


def evaluate(line, base, action):
    """Re-run predict() with the action's target values and compare rupees at risk."""
    new_values = apply_effects(line["values"], action["effects"])
    after = score_line(line, new_values)
    reduction = base["rupees_at_risk"] - after["rupees_at_risk"]
    return {"action": action, "values": new_values, "after": after,
            "risk_reduction": reduction, "net_benefit": reduction - action["cost"]}


def rank_actions(line, base, role="manager"):
    """Actions for this role that actually lower risk, best net benefit (reduction minus cost) first."""
    rows = [evaluate(line, base, a) for a in actions_for_role(role)]
    rows = [r for r in rows if r["risk_reduction"] > 0]
    return sorted(rows, key=lambda r: -r["net_benefit"])
