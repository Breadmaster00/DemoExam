import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent.parent / "DB" / "retro_store.db"


def get_connection(db_path: Path | None = None) -> sqlite3.Connection:
    path = Path(db_path) if db_path else DB_PATH
    con = sqlite3.connect(str(path))
    # КРИТИЧНО: PRAGMA действует только на текущее соединение
    con.execute("PRAGMA foreign_keys = ON")
    con.row_factory = sqlite3.Row
    return con