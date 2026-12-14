"""All business logic, with no FastAPI import. main.py is a thin HTTP layer over this."""
from . import db
from .actions import ACTION_BY_ID, apply_effects, rank_actions
from .adapters import explain, get_lines, level as level_of, ml_metrics
from .scoring import score_line
from .signals import SIGNALS, clamp_values

NEXT_STATUS = {"open": {"acknowledged"}, "acknowledged": {"closed"}, "closed": set()}


class NotFound(LookupError):
    pass


class BadRequest(ValueError):
    pass


class InvalidTransition(Exception):
    pass


def find_line(line_id):
    for ln in get_lines():
        if ln["id"] == line_id:
            return ln
    raise NotFound(f"unknown line_id {line_id}")


def find_action(action_id):
    if action_id not in ACTION_BY_ID:
        raise NotFound(f"unknown action_id {action_id}")
    return ACTION_BY_ID[action_id]


_EXPLAIN_CACHE = {}


def _explain(line, risk, role):
    """Cached, so a slow explainer is not called 6x on every request."""
    key = (line["id"], role, tuple(sorted(line["values"].items())), tuple(line.get("note_log", [])))
    if key not in _EXPLAIN_CACHE:
        if len(_EXPLAIN_CACHE) > 256:
            _EXPLAIN_CACHE.clear()
        _EXPLAIN_CACHE[key] = explain(line, risk, role)
    return _EXPLAIN_CACHE[key]


def risk_item(line, role):
    """RiskItem = Line fields + p, rupees_at_risk, drivers, explanation, level, actions. Also returns the
    best rupee reduction among this role's actions (used to rank lines for non-manager roles)."""
    s = score_line(line)
    ranked = rank_actions(line, s, role)
    level = level_of(s["p"])
    risk = {"p": s["p"], "rupees_at_risk": s["rupees_at_risk"], "drivers": s["drivers"], "level": level}
    item = {**line, "p": s["p"], "rupees_at_risk": s["rupees_at_risk"], "drivers": s["drivers"],
            "explanation": _explain(line, risk, role), "level": level,
            "actions": [{"id": r["action"]["id"], "label": r["action"]["label"],
                         "owner": r["action"]["owner"], "cost": r["action"]["cost"]} for r in ranked]}
    return item, max((r["risk_reduction"] for r in ranked), default=0)


def list_risks(role):
    pairs = [risk_item(ln, role) for ln in get_lines()]
    if role == "manager":
        pairs.sort(key=lambda x: -x[0]["rupees_at_risk"])
    elif role == "supervisor":  # most likely to fail first
        pairs.sort(key=lambda x: -x[0]["p"])
    else:  # lines where this role can remove the most risk first, then by rupees at risk
        pairs.sort(key=lambda x: (-x[1], -x[0]["rupees_at_risk"]))
    return [p[0] for p in pairs]


def one_risk(line_id, role):
    return risk_item(find_line(line_id), role)[0]


def simulate(line_id, action_id=None, values=None):
    if (action_id is None) == (values is None):
        raise BadRequest("send action_id OR values, not both")
    line = find_line(line_id)
    if action_id is not None:
        new_values = apply_effects(line["values"], find_action(action_id)["effects"])
    else:
        bad = [k for k in values if k not in SIGNALS]
        if bad:
            raise BadRequest(f"unknown signal keys: {bad}")
        new_values = clamp_values({**line["values"], **values})  # partial values are merged over current
    s = score_line(line, new_values)
    return {"p": s["p"], "rupees_at_risk": s["rupees_at_risk"], "drivers": s["drivers"],
            "values": new_values, "level": level_of(s["p"])}


def metrics():
    scored = [score_line(ln) for ln in get_lines()]
    return {"lines": len(scored),
            "high_risk": sum(1 for s in scored if level_of(s["p"]) == "critical"),
            "rupees_at_risk": sum(s["rupees_at_risk"] for s in scored),
            **ml_metrics()}


def list_escalations():
    return db.list_all()


def create_escalation(line_id, action_id):
    find_line(line_id)
    action = find_action(action_id)
    return db.create(line_id, action_id, action["owner"])


def patch_escalation(esc_id, status):
    row = db.get(esc_id)
    if not row:
        raise NotFound(f"unknown escalation {esc_id}")
    if status == row["status"]:
        return row
    if status not in NEXT_STATUS[row["status"]]:
        raise InvalidTransition(f"cannot go from {row['status']} to {status}; flow is open -> acknowledged -> closed")
    return db.set_status(esc_id, status)
