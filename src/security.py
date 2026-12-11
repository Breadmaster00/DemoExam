import hashlib
import secrets


def make_hash(password: str) -> str:
    """Формат: sha256$<соль>$<хеш> — как в методичке (SHA-256 + соль)."""
    salt = secrets.token_hex(16)
    digest = hashlib.sha256((salt + password).encode("utf-8")).hexdigest()
    return f"sha256${salt}${digest}"


def verify_password(password: str, stored_hash: str) -> bool:
    if not stored_hash or stored_hash == "!":
        return False
    try:
        algo, salt, digest = stored_hash.split("$", 2)
    except ValueError:
        return False
    if algo != "sha256":
        return False
    calc = hashlib.sha256((salt + password).encode("utf-8")).hexdigest()
    return secrets.compare_digest(calc, digest)


if __name__ == "__main__":
    # утилита: python -m src.security   (или python src/security.py)
    for pwd in ("admin123", "manager123", "client123"):
        print(pwd, "->", make_hash(pwd))