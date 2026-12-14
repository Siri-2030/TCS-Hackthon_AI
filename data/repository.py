from pathlib import Path
import pandas as pd
from .generator import DATA_DIR, generate_historical_data
from .schema import INPUT_FEATURES, TARGET

def get_training_data(output_dir=DATA_DIR, limit=None):
    out=Path(output_dir); path=out/'historical_shifts.csv'
    if not path.exists(): generate_historical_data(output_dir=out)
    df=pd.read_csv(path); cols=['record_id','timestamp','line_id','shift_id']+INPUT_FEATURES+[TARGET]
    return df[cols].head(limit) if limit else df[cols]

def get_training_records(output_dir=DATA_DIR, limit=None): return get_training_data(output_dir,limit).to_dict(orient='records')

def get_history(output_dir=DATA_DIR, limit=None):
    """Return labelled records in the shared {"values": ..., "disrupted": ...} shape."""
    records = get_training_data(output_dir=output_dir, limit=limit).to_dict(orient="records")
    return [
        {
            "values": {
                name: int(record[name]) if name in {"pm", "notes"} else float(record[name])
                for name in INPUT_FEATURES
            },
            "disrupted": int(record[TARGET]),
        }
        for record in records
    ]
