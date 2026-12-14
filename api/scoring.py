from .adapters import predict


def impact_of(line):
    """Impact = lost units x margin + order penalty (units = units lost if the line fails)."""
    lost_margin = line["units"] * line["margin"]
    return {"lost_units": line["units"], "lost_margin": lost_margin,
            "penalty": line["penalty"], "total": lost_margin + line["penalty"]}


def score_line(line, values=None):
    """rupees_at_risk = p x impact. Pass `values` to score a what-if."""
    pred = predict(values if values is not None else line["values"])
    imp = impact_of(line)
    return {"p": pred["p"], "drivers": pred["drivers"], "impact": imp,
            "rupees_at_risk": round(pred["p"] * imp["total"])}
