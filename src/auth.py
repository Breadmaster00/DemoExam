from db import get_connection
from security import verify_password

GUEST_USER = {
    "id": None,
    "login": "guest",
    "full_name": "Гость",
    "role": "guest",
}


def authenticate(login: str, password: str) -> dict | None:
    con = get_connection()
    try:
        row = con.execute(
            "SELECT id, login, password_hash, full_name, role "
            "FROM users WHERE login = ?",
            (login,),
        ).fetchone()
        if row is None:
            return None
        if row["role"] == "guest":
            return {k: row[k] for k in ("id", "login", "full_name", "role")}
        if verify_password(password, row["password_hash"]):
            return {k: row[k] for k in ("id", "login", "full_name", "role")}
        return None
    finally:
        con.close()


def guest_login() -> dict:
    return dict(GUEST_USER)