import json
from .generator import DATA_DIR, generate
from .database import initialize_database
from .validation import validate_outputs

def main():
    h,l,n=generate(); db=initialize_database(force=True); print(json.dumps({'historical_records':len(h),'current_lines':len(l),'floor_notes':len(n),'database':str(db),'validation':validate_outputs(DATA_DIR)},indent=2))
if __name__=='__main__': main()
