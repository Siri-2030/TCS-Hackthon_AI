from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import pandas as pd

from .generator import DATA_DIR
from .schema import TARGET_HORIZON_HOURS


def initialize_database(output_dir=DATA_DIR, seed=42, force=False):
    output = Path(output_dir)
    required_files = (
        output / "historical_shifts.csv",
        output / "current_lines.json",
        output / "floor_notes.csv",
        output / "dataset_metadata.json",
    )
    if not all(path.exists() for path in required_files):
        from .generator import generate

        generate(seed=seed, output_dir=output)

    history = pd.read_csv(required_files[0])
    lines = json.loads(required_files[1].read_text(encoding="utf-8"))
    notes = pd.read_csv(required_files[2])
    metadata = json.loads(required_files[3].read_text(encoding="utf-8"))
    database_path = output / "shiftwatch.db"

    if database_path.exists() and not force:
        with sqlite3.connect(database_path) as connection:
            existing_tables = {
                row[0]
                for row in connection.execute(
                    "SELECT name FROM sqlite_master WHERE type = 'table'"
                )
            }
            required_tables = {
                "historical_shifts",
                "production_lines",
                "floor_notes",
                "dataset_metadata",
            }
            if required_tables.issubset(existing_tables):
                counts = {
                    table: connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
                    for table in required_tables
                }
                if counts == {
                    "historical_shifts": len(history),
                    "production_lines": len(lines),
                    "floor_notes": len(notes),
                    "dataset_metadata": 1,
                }:
                    return database_path

    with sqlite3.connect(database_path) as connection:
        connection.execute("PRAGMA foreign_keys = ON")
        connection.executescript(
            """
            DROP TABLE IF EXISTS historical_shifts;
            DROP TABLE IF EXISTS production_lines;
            DROP TABLE IF EXISTS floor_notes;
            DROP TABLE IF EXISTS dataset_metadata;

            CREATE TABLE historical_shifts (
                record_id TEXT PRIMARY KEY,
                timestamp TEXT NOT NULL,
                line_id TEXT NOT NULL,
                shift_id TEXT NOT NULL,
                vib REAL NOT NULL,
                pm REAL NOT NULL,
                cover REAL NOT NULL,
                delay REAL NOT NULL,
                defect REAL NOT NULL,
                att REAL NOT NULL,
                "change" REAL NOT NULL,
                notes INTEGER NOT NULL,
                disrupted INTEGER NOT NULL,
                downtime_reason TEXT NOT NULL,
                downtime_minutes INTEGER NOT NULL,
                scenario_type TEXT NOT NULL,
                data_source TEXT NOT NULL,
                synthetic INTEGER NOT NULL CHECK (synthetic IN (0, 1))
            );
            CREATE TABLE production_lines (
                id TEXT PRIMARY KEY,
                line_json TEXT NOT NULL,
                synthetic INTEGER NOT NULL CHECK (synthetic IN (0, 1))
            );
            CREATE TABLE floor_notes (
                note_id TEXT PRIMARY KEY,
                line_id TEXT NOT NULL,
                asset TEXT NOT NULL,
                timestamp TEXT NOT NULL,
                note_text TEXT NOT NULL,
                issue_category TEXT NOT NULL,
                is_issue INTEGER NOT NULL,
                record_id TEXT,
                synthetic INTEGER NOT NULL CHECK (synthetic IN (0, 1))
            );
            CREATE TABLE dataset_metadata (
                dataset_version TEXT PRIMARY KEY,
                random_seed INTEGER NOT NULL,
                generation_timestamp TEXT NOT NULL,
                historical_record_count INTEGER NOT NULL,
                production_line_count INTEGER NOT NULL,
                floor_note_count INTEGER NOT NULL,
                data_source TEXT NOT NULL,
                prediction_horizon_hours INTEGER NOT NULL,
                generation_assumptions TEXT NOT NULL,
                synthetic INTEGER NOT NULL CHECK (synthetic IN (0, 1))
            );
            """
        )
        history.to_sql("historical_shifts", connection, index=False, if_exists="append")
        connection.executemany(
            "INSERT INTO production_lines (id, line_json, synthetic) VALUES (?, ?, ?)",
            [(line["id"], json.dumps(line), 1) for line in lines],
        )
        if not notes.empty:
            notes.to_sql("floor_notes", connection, index=False, if_exists="append")
        connection.execute(
            """
            INSERT INTO dataset_metadata (
                dataset_version, random_seed, generation_timestamp,
                historical_record_count, production_line_count, floor_note_count,
                data_source, prediction_horizon_hours, generation_assumptions, synthetic
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                metadata["dataset_version"],
                int(metadata["random_seed"]),
                metadata["historical_time_range"]["end"],
                len(history),
                len(lines),
                len(notes),
                metadata["data_source"],
                TARGET_HORIZON_HOURS,
                metadata["assumptions"],
                1,
            ),
        )
        connection.execute(
            "CREATE INDEX idx_historical_line_timestamp "
            "ON historical_shifts(line_id, timestamp)"
        )
        connection.execute(
            "CREATE INDEX idx_floor_notes_line_timestamp ON floor_notes(line_id, timestamp)"
        )
    return database_path


def get_dataset_metadata(output_dir=DATA_DIR):
    database_path = initialize_database(output_dir)
    with sqlite3.connect(database_path) as connection:
        row = connection.execute(
            "SELECT * FROM dataset_metadata ORDER BY dataset_version DESC LIMIT 1"
        ).fetchone()
        columns = [
            column[1] for column in connection.execute("PRAGMA table_info(dataset_metadata)")
        ]
    return dict(zip(columns, row))
