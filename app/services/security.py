import hashlib
import hmac
import secrets


HASH_PREFIX = "pbkdf2_sha256$"
ITERATIONS = 120_000


def hash_password(password: str, salt: str | None = None) -> str:
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), ITERATIONS)
    return f"{HASH_PREFIX}{ITERATIONS}${salt}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    if stored.startswith(HASH_PREFIX):
        try:
            _, iterations, salt, digest = stored.split("$", 3)
        except ValueError:
            return False
        candidate = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), int(iterations)).hex()
        return hmac.compare_digest(candidate, digest)
    return hmac.compare_digest(password, stored)


def needs_rehash(stored: str) -> bool:
    if not stored.startswith(HASH_PREFIX):
        return True
    try:
        _, iterations, _, _ = stored.split("$", 3)
        return int(iterations) < ITERATIONS
    except ValueError:
        return True
