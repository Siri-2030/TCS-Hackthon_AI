from pathlib import Path
import pandas as pd
from .schema import INPUT_FEATURES, TARGET, FEATURE_DEFINITIONS

def validate_dataset(df):
    errors=[]; required=['record_id','timestamp','line_id','shift_id']+INPUT_FEATURES+[TARGET]
    missing=[x for x in required if x not in df.columns]
    if missing: errors.append(f'missing columns: {missing}')
    else:
        if len(df)!=3000: errors.append(f'expected 3000 records, got {len(df)}')
        if df.record_id.duplicated().any(): errors.append('duplicate record ids')
        if pd.to_datetime(df.timestamp,utc=True,errors='coerce').isna().any(): errors.append('invalid timestamps')
        if not set(df[TARGET].unique()).issubset({0,1}): errors.append('target not binary')
        for name,spec in FEATURE_DEFINITIONS.items():
            vals=pd.to_numeric(df[name],errors='coerce')
            if vals.isna().any(): errors.append(f'{name} missing or non-numeric')
            if ((vals<spec['min'])|(vals>spec['max'])).any(): errors.append(f'{name} outside agreed range')
        if df.line_id.nunique()!=6: errors.append('historical data must contain six lines')
        if not df.shift_id.str.contains('Shift [ABC]',regex=True).all(): errors.append('invalid shift identifiers')
    return {'valid':not errors,'errors':errors,'rows':len(df),'features':INPUT_FEATURES,'target':TARGET}

def validate_outputs(output_dir):
    out=Path(output_dir); h=pd.read_csv(out/'historical_shifts.csv'); lines=pd.read_json(out/'current_lines.json')
    result=validate_dataset(h); result.update({'line_count':len(lines),'line_ids':lines.id.tolist(),'six_lines':len(lines)==6 and lines.id.is_unique,'missing_values':int(h.isna().sum().sum()),'duplicate_records':int(h.record_id.duplicated().sum())})
    if not result['six_lines']: result['errors'].append('expected six current lines'); result['valid']=False
    return result
