import sys, json, sqlite3
from pathlib import Path
import pandas as pd
ROOT=Path(__file__).resolve().parents[2]; sys.path.insert(0,str(ROOT.parent))
from data import get_lines, get_training_data, count_recent_issue_notes, normalize_downtime_reason
from data.generator import generate
from data.database import initialize_database
from data.validation import validate_outputs
from data.schema import INPUT_FEATURES

def test_exact_generation_contract(tmp_path):
    h,lines,notes=generate(output_dir=tmp_path)
    assert len(h)==3000 and len(lines)==6
    assert set(INPUT_FEATURES).issubset(h.columns)
    assert set(h.disrupted.unique())=={0,1}; assert h.record_id.is_unique
    assert pd.to_datetime(h.timestamp,utc=True,errors='coerce').notna().all()
    for c in INPUT_FEATURES: assert h[c].notna().all()
    assert h.vib.between(1.5,9).all() and h.pm.between(0,30).all() and h.cover.between(2,48).all()
    assert h.delay.between(0,24).all() and h.defect.between(.5,8).all() and h.att.between(65,100).all()
    assert h.change.between(0,40).all() and h.notes.between(0,6).all()

def test_database_and_exact_line_contract(tmp_path):
    generate(output_dir=tmp_path); db=initialize_database(tmp_path); lines=get_lines(tmp_path)
    assert db.name=='shiftwatch.db'; assert len(lines)==6
    assert set(lines[0])=={'id','name','asset','units','margin','penalty','order','values','note_log'}
    assert set(lines[0]['values'])==set(INPUT_FEATURES)
    assert all(isinstance(x,dict) for x in lines)
    with sqlite3.connect(db) as con:
        assert {r[0] for r in con.execute("select name from sqlite_master where type='table'")} >= {'historical_shifts','production_lines','floor_notes','dataset_metadata'}
        assert con.execute('select count(*) from historical_shifts').fetchone()[0]==3000

def test_member2_interface_and_notes(tmp_path):
    generate(output_dir=tmp_path); initialize_database(tmp_path); train=get_training_data(tmp_path)
    assert list(train.columns)==['record_id','timestamp','line_id','shift_id']+INPUT_FEATURES+['disrupted']; assert len(train)==3000
    row=train.iloc[0]; assert count_recent_issue_notes(row.line_id,row.timestamp,tmp_path)==int(row.notes)
    assert normalize_downtime_reason('Motor fault')=='machine_failure'

def test_validation_and_reproducibility(tmp_path):
    generate(seed=42,output_dir=tmp_path); first=(tmp_path/'historical_shifts.csv').read_bytes(); result=validate_outputs(tmp_path); assert result['valid']
    other=tmp_path/'other'; generate(seed=42,output_dir=other); assert first==(other/'historical_shifts.csv').read_bytes()
