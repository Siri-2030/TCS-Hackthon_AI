from .generator import generate
from .database import initialize_database
if __name__=='__main__':
    history,lines,notes=generate(); print({'historical_records':len(history),'lines':len(lines),'notes':len(notes),'database':str(initialize_database(force=True))})
