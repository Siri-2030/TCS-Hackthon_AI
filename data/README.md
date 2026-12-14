# ShiftWatch data module

This folder implements Member 1's data stream from the ShiftWatch three-hour build plan. The current implementation follows the supplied exact signal definitions and Line JSON contract. The original workspace did not contain `CONTRACT.md`; the attached build plan and implementation prompt are the source used here.

## Run from the project root

```bash
cd /home/ubuntu/shiftwatch
pip install -r data/requirements.txt
python -m data.generate_data
python -m pytest data/tests -q
python -c "from data import get_lines; print(len(get_lines()))"
```

Outputs are written under this folder: `historical_shifts.csv`, `current_lines.json`, `floor_notes.csv`, `dataset_metadata.json`, and `shiftwatch.db`. The legacy-named CSV/JSON files may remain for compatibility, but the contract filenames above are canonical.

## Member 2 interface

```python
from data import get_training_data
training = get_training_data()
features = ["vib", "pm", "cover", "delay", "defect", "att", "change", "notes"]
target = "disrupted"
```

The target represents disruption in the proposed next eight-hour shift window. Member 2 and the integration lead should confirm this horizon before production integration. No future outcomes, downtime reasons, or scenario labels are included in the model-input columns.

## Member 3 interface

```python
from data import get_lines
lines = get_lines()  # list[dict] using the exact shared Line contract
```

Each line has `id`, `name`, `asset`, `units`, `margin`, `penalty`, `order`, `values`, and `note_log`. Monetary values are synthetic INR demonstration values. `get_lines()` reads SQLite and does not reset it.
