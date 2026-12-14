# ShiftWatch data module

This folder implements the ShiftWatch data pipeline against the repository `CONTRACT.md` and the Member 1 build requirements.

## Run from the project root

```bash
pip install -r data/requirements.txt
python -m data.generate_data
python -m pytest data/tests -q
python -c "from data import get_lines; print(len(get_lines()))"
python -c "from data import get_history; print(len(get_history()))"
```

Outputs are written under this folder: `historical_shifts.csv`, `current_lines.json`, `floor_notes.csv`, `dataset_metadata.json`, and `shiftwatch.db`. The legacy-named CSV/JSON files may remain for compatibility, but the contract filenames above are canonical.

## Member 2 interface

```python
from data import get_history
records = get_history()  # list of 3,000 labelled dictionaries
features = ["vib", "pm", "cover", "delay", "defect", "att", "change", "notes"]
target = "disrupted"
```

Each history item has the shared shape `{"values": {eight features}, "disrupted": 0 or 1}`. Future outcomes, downtime reasons, and scenario labels are not included. `get_training_data()` remains available when a pandas DataFrame with record and shift identifiers is preferred. The target represents disruption in the proposed next eight-hour shift window.

## Member 3 interface

```python
from data import get_lines
lines = get_lines()  # list[dict] using the exact shared Line contract
```

Each line has `id`, `name`, `asset`, `units`, `margin`, `penalty`, `order`, `values`, and `note_log`. Monetary values are synthetic INR demonstration values. `get_lines()` reads SQLite and does not reset it.

The six line names are Raw Material Preparation, CNC Machining, Assembly, Surface Finishing, Quality Inspection, and Packaging. Historical shifts cycle through Shift A, Shift B, and Shift C; timestamps and issue-note windows use Asia/Kolkata.
