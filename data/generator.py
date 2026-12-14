from __future__ import annotations

import json
import re
from pathlib import Path

import numpy as np
import pandas as pd

from .schema import (
    FEATURE_DEFINITIONS,
    INPUT_FEATURES,
    TARGET,
    TARGET_HORIZON_HOURS,
    line_contract,
)

DATA_DIR = Path(__file__).resolve().parent
DEFAULT_SEED = 42
TIMEZONE = "Asia/Kolkata"
RECORD_COUNT = 3000
CURRENT_SNAPSHOT = pd.Timestamp("2025-06-18T00:00:00+05:30")
LINE_SPECS = [
    ("L1", "Raw Material Preparation", "Hydraulic Cutting Machine", "steel blanks", 540, 620, 320000),
    ("L2", "CNC Machining", "Spindle CNC-07", "brake housings", 620, 900, 450000),
    ("L3", "Assembly", "Automated Assembly Station", "steering knuckles", 480, 700, 280000),
    ("L4", "Surface Finishing", "Surface Treatment Equipment", "control arms", 430, 650, 250000),
    ("L5", "Quality Inspection", "Automated Inspection System", "gear housings", 700, 500, 180000),
    ("L6", "Packaging", "Packaging Conveyor", "component kits", 760, 420, 150000),
]
SCENARIOS = [
    "normal",
    "machine_risk",
    "maintenance_risk",
    "material_shortage",
    "supplier_delay",
    "quality_deviation",
    "workforce_shortage",
    "schedule_change",
    "multiple_risks",
]
ISSUES = {
    "machine_risk": "Machine vibration observed",
    "maintenance_risk": "Preventive maintenance inspection overdue",
    "material_shortage": "Material stock coverage is reducing",
    "supplier_delay": "Expected component delivery has been delayed",
    "quality_deviation": "Increase in rejected components",
    "workforce_shortage": "Skilled operators unavailable for the current shift",
    "schedule_change": "Production schedule revised for an urgent order",
}
SCENARIO_REASONS = {
    "machine_risk": "machine_failure",
    "maintenance_risk": "machine_failure",
    "material_shortage": "material_shortage",
    "supplier_delay": "supplier_delay",
    "quality_deviation": "quality_deviation",
    "workforce_shortage": "workforce_shortage",
    "schedule_change": "schedule_change",
    "multiple_risks": "unknown",
}
ISSUE_CATEGORIES = tuple(ISSUES)


def normalize_timestamp(value):
    """Return a timestamp localized to or converted into Asia/Kolkata."""
    timestamp = pd.Timestamp(value)
    if pd.isna(timestamp):
        raise ValueError("timestamp must be a valid date and time")
    if timestamp.tzinfo is None:
        return timestamp.tz_localize(TIMEZONE)
    return timestamp.tz_convert(TIMEZONE)


def normalize_downtime_reason(reason):
    text = str(reason or "").strip().lower()
    if text in {"", "none", "normal"}:
        return "none"

    mappings = {
        "machine_failure": ("machine breakdown", "motor fault", "bearing", "spindle", "machine"),
        "material_shortage": ("material unavailable", "low stock", "shortage", "material"),
        "supplier_delay": ("late delivery", "supplier delay", "delivery"),
        "quality_deviation": ("product rejection", "inspection failure", "rejected", "quality"),
        "workforce_shortage": ("worker absence", "staffing", "operator", "workforce"),
        "schedule_change": ("priority change", "schedule revision", "schedule"),
    }
    for category, terms in mappings.items():
        if any(term in text for term in terms):
            return category
    return "unknown"


def _sigmoid(value):
    return 1 / (1 + np.exp(-np.clip(value, -30, 30)))


def _make_notes(rng, line_id, record_id, timestamp, count, asset, scenario):
    rows = []
    categories = [scenario] if scenario in ISSUES else list(ISSUE_CATEGORIES)
    for index in range(count):
        category = str(rng.choice(categories))
        note_time = timestamp - pd.Timedelta(minutes=int(rng.integers(1, 480)))
        text = f"{ISSUES[category]} on {asset}."
        rows.append(
            {
                "note_id": f"{record_id}-N{index + 1}",
                "line_id": line_id,
                "asset": asset,
                "timestamp": note_time.isoformat(),
                "note_text": re.sub(r"\s+", " ", text).strip(),
                "issue_category": normalize_downtime_reason(ISSUES[category]),
                "is_issue": True,
                "record_id": record_id,
                "synthetic": True,
            }
        )
    return rows


def _recent_note_count(note_times, timestamp):
    start = timestamp - pd.Timedelta(hours=24)
    return sum(start < note_time <= timestamp for note_time in note_times)


def generate_historical_data(n_records=RECORD_COUNT, seed=DEFAULT_SEED, output_dir=DATA_DIR):
    if n_records != RECORD_COUNT:
        raise ValueError(f"ShiftWatch requires exactly {RECORD_COUNT} historical records")

    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(seed)
    records_per_line = RECORD_COUNT // len(LINE_SPECS)
    rows = []
    note_rows = []
    start = pd.Timestamp("2025-01-01T00:00:00+05:30")
    scenario_probabilities = [0.45, 0.10, 0.08, 0.08, 0.07, 0.07, 0.06, 0.05, 0.04]

    for line_index, spec in enumerate(LINE_SPECS):
        line_id, _, asset, _, _, _, _ = spec
        line_note_times = []
        for index in range(records_per_line):
            timestamp = start + pd.Timedelta(hours=8 * index)
            scenario = str(rng.choice(SCENARIOS, p=scenario_probabilities))
            multiple_risks = scenario == "multiple_risks"
            pm = float(
                np.clip(
                    rng.normal(
                        2 + 10 * index / records_per_line
                        + 10 * (scenario in {"maintenance_risk", "machine_risk"}),
                        4,
                    ),
                    0,
                    30,
                )
            )
            vibration = float(
                np.clip(
                    rng.normal(
                        2.8 + 0.035 * pm + 1.5 * (scenario in {"machine_risk", "multiple_risks"}),
                        0.45,
                    ),
                    1.5,
                    9,
                )
            )
            delay = float(
                np.clip(
                    rng.normal(1.2 + 7 * (scenario in {"supplier_delay", "material_shortage"}), 2.5),
                    0,
                    24,
                )
            )
            coverage = float(
                np.clip(
                    rng.normal(
                        36 - 0.8 * delay - 10 * (scenario in {"material_shortage", "multiple_risks"}),
                        5,
                    ),
                    2,
                    48,
                )
            )
            attendance = float(
                np.clip(
                    rng.normal(96 - 13 * (scenario in {"workforce_shortage", "multiple_risks"}), 3),
                    65,
                    100,
                )
            )
            schedule_change = float(
                np.clip(
                    rng.normal(3 + 12 * (scenario in {"schedule_change", "multiple_risks"}), 4),
                    0,
                    40,
                )
            )
            defect_rate = float(
                np.clip(
                    rng.normal(
                        1.2 + 0.25 * max(vibration - 2.8, 0) + 0.03 * pm
                        + 2.4 * (scenario == "quality_deviation"),
                        0.5,
                    ),
                    0.5,
                    8,
                )
            )
            requested_notes = int(
                np.clip(
                    rng.poisson(
                        0.05 + 0.03 * pm + 0.03 * delay + 0.1 * (defect_rate > 3)
                        + 0.03 * schedule_change
                    ),
                    0,
                    6,
                )
            )
            prior_notes = _recent_note_count(line_note_times, timestamp)
            note_count = min(requested_notes, 6 - prior_notes)
            record_id = f"SHIFT-{line_index + 1:02d}-{index + 1:04d}"
            new_notes = _make_notes(rng, line_id, record_id, timestamp, note_count, asset, scenario)
            note_rows.extend(new_notes)
            new_note_times = [normalize_timestamp(note["timestamp"]) for note in new_notes]
            line_note_times.extend(new_note_times)
            notes_in_window = _recent_note_count(line_note_times, timestamp)

            risk = (
                -3.8
                + 0.42 * (vibration - 2.8)
                + 0.07 * pm
                + 0.055 * (36 - coverage)
                + 0.09 * delay
                + 0.38 * (defect_rate - 1.2)
                + 0.08 * (96 - attendance)
                + 0.055 * schedule_change
                + 0.28 * notes_in_window
                + rng.normal(0, 0.7)
            )
            disrupted = int(rng.random() < _sigmoid(risk))
            shift = ("A", "B", "C")[index % 3]
            rows.append(
                {
                    "record_id": record_id,
                    "timestamp": timestamp.isoformat(),
                    "line_id": line_id,
                    "shift_id": f"{line_id}-Shift {shift}",
                    "vib": round(vibration, 3),
                    "pm": round(pm, 2),
                    "cover": round(coverage, 2),
                    "delay": round(delay, 2),
                    "defect": round(defect_rate, 2),
                    "att": round(attendance, 2),
                    "change": round(schedule_change, 2),
                    "notes": notes_in_window,
                    TARGET: disrupted,
                    "downtime_reason": SCENARIO_REASONS.get(scenario, "none"),
                    "downtime_minutes": int(rng.integers(0, 181) if disrupted else 0),
                    "scenario_type": scenario,
                    "data_source": "synthetic_shiftwatch",
                    "synthetic": True,
                }
            )

    history = pd.DataFrame(rows).sort_values(["timestamp", "line_id"]).reset_index(drop=True)
    notes = pd.DataFrame(
        note_rows,
        columns=[
            "note_id", "line_id", "asset", "timestamp", "note_text", "issue_category",
            "is_issue", "record_id", "synthetic",
        ],
    )
    history.to_csv(output / "historical_shifts.csv", index=False)
    notes.to_csv(output / "floor_notes.csv", index=False)
    return history, notes


def generate_current_lines(seed=DEFAULT_SEED, output_dir=DATA_DIR):
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(seed + 1000)
    now = CURRENT_SNAPSHOT
    lines = []
    note_rows = []
    risk_profiles = [
        {},
        {"vib": 4.6, "pm": 18, "notes": 3},
        {"att": 82},
        {"cover": 10, "delay": 8},
        {"defect": 4.2},
        {"change": 16, "att": 89},
    ]

    for index, spec in enumerate(LINE_SPECS):
        line_id, name, asset, component, nominal, margin, penalty = spec
        profile = risk_profiles[index]
        values = {
            "vib": float(np.clip(rng.normal(2.8, 0.25), 1.5, 9)),
            "pm": int(np.clip(rng.normal(2, 1), 0, 30)),
            "cover": float(np.clip(rng.normal(36, 2), 2, 48)),
            "delay": float(np.clip(rng.normal(1, 1), 0, 24)),
            "defect": float(np.clip(rng.normal(1.2, 0.2), 0.5, 8)),
            "att": float(np.clip(rng.normal(96, 1), 65, 100)),
            "change": float(np.clip(rng.normal(3, 1), 0, 40)),
            "notes": 0,
        }
        values.update(profile)
        values = {
            key: int(value) if key in {"pm", "notes"} else round(float(value), 2)
            for key, value in values.items()
        }
        note_log = []
        for note_index in range(values["notes"]):
            category = ("machine_risk", "quality_deviation", "schedule_change")[index % 3]
            note_time = now - pd.Timedelta(minutes=30 + note_index * 40)
            text = f"{note_time.strftime('%H:%M')} {ISSUES[category]} on {asset}."
            note_log.append(text)
            note_rows.append(
                {
                    "note_id": f"CURRENT-{line_id}-N{note_index + 1}",
                    "line_id": line_id,
                    "asset": asset,
                    "timestamp": note_time.isoformat(),
                    "note_text": text,
                    "issue_category": normalize_downtime_reason(ISSUES[category]),
                    "is_issue": True,
                    "record_id": None,
                    "synthetic": True,
                }
            )
        order = f"{component.title()}, ships {(now + pd.Timedelta(days=1 + index % 3)).strftime('%d %b')}"
        lines.append(
            line_contract(
                line_id,
                name,
                asset,
                int(rng.integers(nominal - 30, nominal + 30)),
                margin,
                penalty,
                order,
                values,
                note_log,
            )
        )

    (output / "current_lines.json").write_text(json.dumps(lines, indent=2), encoding="utf-8")
    (output / "current_production_lines.csv").write_text(
        pd.DataFrame(lines).to_csv(index=False), encoding="utf-8"
    )
    current_notes = pd.DataFrame(
        note_rows,
        columns=[
            "note_id", "line_id", "asset", "timestamp", "note_text", "issue_category",
            "is_issue", "record_id", "synthetic",
        ],
    )
    current_notes.to_csv(output / "current_floor_notes.csv", index=False)
    return lines, current_notes


def generate_floor_notes(output_dir=DATA_DIR, seed=DEFAULT_SEED):
    output = Path(output_dir)
    path = output / "floor_notes.csv"
    if not path.exists():
        generate_historical_data(seed=seed, output_dir=output)
    return pd.read_csv(path)


def generate(seed=DEFAULT_SEED, output_dir=DATA_DIR):
    output = Path(output_dir)
    history, historical_notes = generate_historical_data(seed=seed, output_dir=output)
    lines, current_notes = generate_current_lines(seed=seed, output_dir=output)
    all_notes = pd.concat([historical_notes, current_notes], ignore_index=True)
    all_notes.to_csv(output / "floor_notes.csv", index=False)

    metadata = {
        "dataset_version": "shiftwatch-data-v1",
        "total_historical_records": int(len(history)),
        "total_production_lines": int(len(lines)),
        "feature_count": len(INPUT_FEATURES),
        "input_features": INPUT_FEATURES,
        "target": TARGET,
        "disruption_count": int(history[TARGET].sum()),
        "non_disruption_count": int((history[TARGET] == 0).sum()),
        "disruption_percentage": float(history[TARGET].mean() * 100),
        "missing_value_count": int(history.isna().sum().sum()),
        "duplicate_record_count": int(history.duplicated().sum()),
        "feature_minimums": {name: float(history[name].min()) for name in INPUT_FEATURES},
        "feature_maximums": {name: float(history[name].max()) for name in INPUT_FEATURES},
        "feature_averages": {name: float(history[name].mean()) for name in INPUT_FEATURES},
        "scenario_distribution": {
            str(name): int(count) for name, count in history["scenario_type"].value_counts().items()
        },
        "historical_time_range": {
            "start": history["timestamp"].min(),
            "end": history["timestamp"].max(),
        },
        "timezone": TIMEZONE,
        "random_seed": int(seed),
        "prediction_horizon_hours": TARGET_HORIZON_HOURS,
        "data_source": "synthetic_shiftwatch",
        "synthetic": True,
        "assumptions": (
            "Operational signals are correlated with noisy line conditions; disrupted labels are "
            "sampled probabilistically with noise. All records are synthetic."
        ),
    }
    (output / "dataset_metadata.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    from .database import initialize_database

    initialize_database(output_dir=output, seed=seed, force=True)
    return history, lines, all_notes


def count_recent_issue_notes(line_id, reference_time, output_dir=DATA_DIR):
    path = Path(output_dir) / "floor_notes.csv"
    notes = pd.read_csv(path) if path.exists() else generate_floor_notes(output_dir=output_dir)
    if notes.empty:
        return 0
    reference = normalize_timestamp(reference_time)
    timestamps = pd.to_datetime(notes["timestamp"], errors="coerce", utc=True).dt.tz_convert(TIMEZONE)
    is_issue = notes["is_issue"].astype(str).str.lower().isin({"true", "1"})
    window_start = reference - pd.Timedelta(hours=24)
    matching = (
        (notes["line_id"] == line_id)
        & is_issue
        & timestamps.notna()
        & (timestamps <= reference)
        & (timestamps > window_start)
    )
    return int(matching.sum())


def get_lines(output_dir=DATA_DIR):
    from .database import initialize_database
    import sqlite3

    database_path = initialize_database(output_dir)
    with sqlite3.connect(database_path) as connection:
        records = connection.execute(
            "SELECT line_json FROM production_lines ORDER BY id"
        ).fetchall()
    return [json.loads(record[0]) for record in records]


if __name__ == "__main__":
    history, lines, notes = generate()
    print(
        json.dumps(
            {
                "historical_records": len(history),
                "lines": len(lines),
                "floor_notes": len(notes),
                "seed": DEFAULT_SEED,
            },
            indent=2,
        )
    )
