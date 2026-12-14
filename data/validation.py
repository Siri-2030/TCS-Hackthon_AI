from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd

from .generator import CURRENT_SNAPSHOT, TIMEZONE, normalize_timestamp
from .schema import FEATURE_DEFINITIONS, INPUT_FEATURES, TARGET


LINE_IDS = {f"L{number}" for number in range(1, 7)}
LINE_KEYS = {"id", "name", "asset", "units", "margin", "penalty", "order", "values", "note_log"}


def _is_timezone_aware(value):
    try:
        return normalize_timestamp(value).tzinfo is not None
    except (TypeError, ValueError, OverflowError):
        return False


def _count_notes(notes, line_id, timestamp):
    if notes.empty:
        return 0
    reference = normalize_timestamp(timestamp)
    note_times = pd.to_datetime(notes["timestamp"], errors="coerce", utc=True).dt.tz_convert(TIMEZONE)
    is_issue = notes["is_issue"].astype(str).str.lower().isin({"true", "1"})
    return int(
        (
            (notes["line_id"] == line_id)
            & is_issue
            & note_times.notna()
            & (note_times <= reference)
            & (note_times > reference - pd.Timedelta(hours=24))
        ).sum()
    )


def validate_dataset(df, floor_notes=None):
    errors = []
    required = ["record_id", "timestamp", "line_id", "shift_id"] + INPUT_FEATURES + [TARGET, "synthetic"]
    missing = [column for column in required if column not in df.columns]
    if missing:
        errors.append(f"missing columns: {missing}")
    else:
        if len(df) != 3000:
            errors.append(f"expected 3000 records, got {len(df)}")
        if df["record_id"].isna().any() or df["record_id"].duplicated().any():
            errors.append("record ids must be present and unique")
        if df.duplicated().any():
            errors.append("duplicate records")
        parsed_timestamps = pd.to_datetime(df["timestamp"], utc=True, errors="coerce")
        if parsed_timestamps.isna().any() or not all(
            _is_timezone_aware(value) for value in df["timestamp"]
        ):
            errors.append("timestamps must be valid timezone-aware ISO 8601 values")
        if not set(df[TARGET].dropna().unique()).issubset({0, 1}) or df[TARGET].isna().any():
            errors.append("target must contain only binary labels")
        if not df["synthetic"].astype(str).str.lower().isin({"true", "1"}).all():
            errors.append("every historical record must be marked synthetic")
        for name, spec in FEATURE_DEFINITIONS.items():
            values = pd.to_numeric(df[name], errors="coerce")
            if values.isna().any():
                errors.append(f"{name} must contain numeric values")
            elif ((values < spec["min"]) | (values > spec["max"])).any():
                errors.append(f"{name} outside agreed range")
        line_ids = set(df["line_id"].dropna().unique())
        if line_ids != LINE_IDS:
            errors.append("historical data must contain exactly lines L1 through L6")
        if not df["shift_id"].astype(str).str.fullmatch(r"L[1-6]-Shift [ABC]").all():
            errors.append("shift identifiers must use Shift A, Shift B, or Shift C")
        if floor_notes is not None and not floor_notes.empty:
            note_columns = {"line_id", "timestamp", "is_issue"}
            if not note_columns.issubset(floor_notes.columns):
                errors.append("floor notes are missing note-count fields")
            else:
                note_times = pd.to_datetime(
                    floor_notes["timestamp"], errors="coerce", utc=True
                )
                issue_mask = (
                    floor_notes["is_issue"].astype(str).str.lower().isin({"true", "1"})
                    & note_times.notna()
                )
                valid_notes = floor_notes.loc[issue_mask, ["line_id"]].copy()
                valid_notes["timestamp_ns"] = note_times.loc[issue_mask].astype("int64")
                timestamps_by_line = {
                    line_id: np.sort(group["timestamp_ns"].to_numpy())
                    for line_id, group in valid_notes.groupby("line_id")
                }
                history_times_ns = parsed_timestamps.astype("int64").to_numpy()
                window_ns = pd.Timedelta(hours=24).value
                mismatched = False
                for position, record in enumerate(df.itertuples(index=False)):
                    line_times = timestamps_by_line.get(record.line_id, np.array([], dtype="int64"))
                    end_ns = history_times_ns[position]
                    start_index = np.searchsorted(line_times, end_ns - window_ns, side="right")
                    end_index = np.searchsorted(line_times, end_ns, side="right")
                    if int(record.notes) != end_index - start_index:
                        mismatched = True
                        break
                if mismatched:
                    errors.append("historical notes values do not match previous-24-hour issue counts")

    return {
        "valid": not errors,
        "errors": errors,
        "rows": len(df),
        "features": list(INPUT_FEATURES),
        "target": TARGET,
    }


def validate_outputs(output_dir):
    output = Path(output_dir)
    history = pd.read_csv(output / "historical_shifts.csv")
    lines = json.loads((output / "current_lines.json").read_text(encoding="utf-8"))
    notes = pd.read_csv(output / "floor_notes.csv")
    metadata = json.loads((output / "dataset_metadata.json").read_text(encoding="utf-8"))
    result = validate_dataset(history, notes)

    line_ids = [line.get("id") for line in lines]
    lines_valid = (
        len(lines) == 6
        and set(line_ids) == LINE_IDS
        and len(set(line_ids)) == len(line_ids)
        and all(set(line) == LINE_KEYS for line in lines)
        and all(
            isinstance(line.get("values"), dict)
            and set(line["values"]) == set(INPUT_FEATURES)
            and isinstance(line.get("note_log"), list)
            and len(line["note_log"]) == line["values"].get("notes")
            for line in lines
        )
    )
    if not lines_valid:
        result["errors"].append("current lines do not match the exact six-line contract")
    else:
        for line in lines:
            values = line["values"]
            for name, spec in FEATURE_DEFINITIONS.items():
                try:
                    value = float(values[name])
                except (TypeError, ValueError):
                    result["errors"].append(f"current line {line['id']} has a non-numeric {name}")
                    continue
                if not spec["min"] <= value <= spec["max"]:
                    result["errors"].append(f"current line {line['id']} has {name} outside its range")
            try:
                line_note_count = int(values["notes"])
            except (TypeError, ValueError):
                result["errors"].append(f"current line {line['id']} has a non-integer notes value")
                continue
            if _count_notes(notes, line["id"], CURRENT_SNAPSHOT) != line_note_count:
                result["errors"].append(
                    f"current line {line['id']} notes do not match its previous-24-hour issue count"
                )

    required_note_columns = {"timestamp", "is_issue", "synthetic"}
    if not required_note_columns.issubset(notes.columns):
        result["errors"].append("floor notes are missing timestamp, issue, or synthetic fields")
    else:
        note_timestamps = pd.to_datetime(notes["timestamp"], utc=True, errors="coerce")
        if note_timestamps.isna().any() or not all(
            _is_timezone_aware(value) for value in notes["timestamp"]
        ):
            result["errors"].append("floor-note timestamps must be valid timezone-aware ISO 8601 values")
        if not notes["synthetic"].astype(str).str.lower().isin({"true", "1"}).all():
            result["errors"].append("every floor note must be marked synthetic")

    if metadata.get("synthetic") is not True:
        result["errors"].append("dataset metadata must mark the dataset synthetic")
    if metadata.get("input_features") != INPUT_FEATURES:
        result["errors"].append("dataset metadata feature list does not match the contract")

    database_path = output / "shiftwatch.db"
    expected_counts = {
        "historical_shifts": 3000,
        "production_lines": 6,
        "floor_notes": len(notes),
        "dataset_metadata": 1,
    }
    if not database_path.exists():
        result["errors"].append("shiftwatch.db is missing")
    else:
        with sqlite3.connect(database_path) as connection:
            for table, expected_count in expected_counts.items():
                exists = connection.execute(
                    "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?",
                    (table,),
                ).fetchone()
                if exists is None:
                    result["errors"].append(f"SQLite table {table} is missing")
                    continue
                actual_count = connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
                if actual_count != expected_count:
                    result["errors"].append(
                        f"SQLite table {table} expected {expected_count} rows, got {actual_count}"
                    )

    result.update(
        {
            "line_count": len(lines),
            "line_ids": line_ids,
            "six_lines": lines_valid,
            "missing_values": int(history.isna().sum().sum()),
            "duplicate_records": int(history.duplicated().sum()),
            "timezone": TIMEZONE,
        }
    )
    result["valid"] = not result["errors"]
    return result
