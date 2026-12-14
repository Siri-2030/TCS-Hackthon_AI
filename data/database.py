from __future__ import annotations
import json, sqlite3
from pathlib import Path
import pandas as pd
from .generator import DATA_DIR, generate_historical_data, generate_current_lines
from .schema import TARGET_HORIZON_HOURS

def initialize_database(output_dir=DATA_DIR, seed=42, force=False):
    out=Path(output_dir); hist_path=out/'historical_shifts.csv'; lines_path=out/'current_lines.json'; notes_path=out/'floor_notes.csv'
    if not hist_path.exists() or not lines_path.exists() or not notes_path.exists(): generate_historical_data(seed=seed,output_dir=out); generate_current_lines(seed=seed,output_dir=out)
    hist=pd.read_csv(hist_path); lines=json.loads(lines_path.read_text()); notes=pd.read_csv(notes_path)
    db=out/'shiftwatch.db'
    with sqlite3.connect(db) as con:
        con.execute('PRAGMA foreign_keys=ON')
        con.execute('CREATE TABLE IF NOT EXISTS historical_shifts (record_id TEXT PRIMARY KEY, timestamp TEXT NOT NULL, line_id TEXT NOT NULL, shift_id TEXT NOT NULL, vib REAL, pm REAL, cover REAL, delay REAL, defect REAL, att REAL, change REAL, notes INTEGER, disrupted INTEGER NOT NULL, downtime_reason TEXT, downtime_minutes INTEGER, scenario_type TEXT, data_source TEXT, synthetic INTEGER NOT NULL)')
        con.execute('CREATE TABLE IF NOT EXISTS production_lines (id TEXT PRIMARY KEY, line_json TEXT NOT NULL, synthetic INTEGER NOT NULL)')
        con.execute('CREATE TABLE IF NOT EXISTS floor_notes (note_id TEXT PRIMARY KEY, line_id TEXT NOT NULL, asset TEXT, timestamp TEXT NOT NULL, note_text TEXT NOT NULL, issue_category TEXT, is_issue INTEGER, record_id TEXT, synthetic INTEGER NOT NULL)')
        con.execute('CREATE TABLE IF NOT EXISTS dataset_metadata (dataset_version TEXT PRIMARY KEY, random_seed INTEGER, generation_timestamp TEXT, historical_record_count INTEGER, production_line_count INTEGER, data_source TEXT, prediction_horizon_hours INTEGER, generation_assumptions TEXT)')
        populated=con.execute('SELECT COUNT(*) FROM historical_shifts').fetchone()[0] > 0
        if force or not populated:
            con.execute('DELETE FROM historical_shifts'); hist.to_sql('historical_shifts',con,index=False,if_exists='append')
            con.execute('DELETE FROM production_lines'); con.executemany('INSERT INTO production_lines VALUES (?,?,?)',[(x['id'],json.dumps(x),1) for x in lines])
            con.execute('DELETE FROM floor_notes'); notes.to_sql('floor_notes',con,index=False,if_exists='append')
            con.execute('INSERT OR REPLACE INTO dataset_metadata VALUES (?,?,?,?,?,?,?,?)',('shiftwatch-data-v1',seed,pd.Timestamp.now(tz='Asia/Kolkata').isoformat(),len(hist),len(lines),'synthetic_shiftwatch',TARGET_HORIZON_HOURS,'Correlated noisy operational signals with probabilistic future labels; all records synthetic.'))
        con.execute('CREATE INDEX IF NOT EXISTS idx_hist_line_time ON historical_shifts(line_id,timestamp)'); con.execute('CREATE INDEX IF NOT EXISTS idx_notes_line_time ON floor_notes(line_id,timestamp)')
    return db

def get_dataset_metadata(output_dir=DATA_DIR):
    initialize_database(output_dir)
    with sqlite3.connect(Path(output_dir)/'shiftwatch.db') as con:
        row=con.execute('SELECT * FROM dataset_metadata ORDER BY dataset_version DESC LIMIT 1').fetchone(); cols=[x[0] for x in con.execute('PRAGMA table_info(dataset_metadata)').fetchall()]
    return dict(zip(cols,row))
