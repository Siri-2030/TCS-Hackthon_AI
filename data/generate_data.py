import json

from .generator import DATA_DIR, DEFAULT_SEED, generate
from .validation import validate_outputs


def main():
    history, lines, notes = generate(seed=DEFAULT_SEED)
    database_path = DATA_DIR / "shiftwatch.db"
    validation = validate_outputs(DATA_DIR)
    if not validation["valid"]:
        raise RuntimeError(f"Generated dataset failed validation: {validation['errors']}")
    print(
        json.dumps(
            {
                "historical_records": len(history),
                "lines": len(lines),
                "floor_notes": len(notes),
                "database": str(database_path),
                "validation": validation,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
