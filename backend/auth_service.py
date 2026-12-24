import base64
import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone

from .database import AppDatabase


PASSWORD_ITERATIONS = 600_000
SESSION_HOURS = 12
DUMMY_PASSWORD_HASH = (
    "pbkdf2_sha256$600000$MDEyMzQ1Njc4OWFiY2RlZg=="
    "$AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="
)


def hash_password(password: str) -> str:
    if len(password) < 12:
        raise ValueError("Password must contain at least 12 characters.")
    salt = secrets.token_bytes(16)
    password_hash = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, PASSWORD_ITERATIONS
    )
    return "$".join((
        "pbkdf2_sha256",
        str(PASSWORD_ITERATIONS),
        base64.b64encode(salt).decode("ascii"),
        base64.b64encode(password_hash).decode("ascii"),
    ))


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        algorithm, iterations, salt, expected = stored_hash.split("$")
        if algorithm != "pbkdf2_sha256":
            return False
        calculated = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            base64.b64decode(salt),
            int(iterations),
        )
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(calculated, base64.b64decode(expected))


class AuthService:
    def __init__(self, database: AppDatabase) -> None:
        self.database = database

    def create_user(self, username: str, password: str, role: str) -> int:
        return self.database.create_user(username, hash_password(password), role)

    @staticmethod
    def password_hash(password: str) -> str:
        return hash_password(password)

    def authenticate(self, username: str, password: str) -> tuple[dict, str, str] | None:
        user = self.database.get_user(username)
        if user is None:
            verify_password(password, DUMMY_PASSWORD_HASH)
            return None
        password_matches = verify_password(password, user["password_hash"])
        if not user["is_active"] or not password_matches:
            return None

        token = secrets.token_urlsafe(32)
        csrf_token = secrets.token_urlsafe(32)
        expires_at = (datetime.now(timezone.utc) + timedelta(hours=SESSION_HOURS)).isoformat()
        token_hash = hashlib.sha256(token.encode("ascii")).hexdigest()
        self.database.save_session(token_hash, csrf_token, user["id"], expires_at)
        return self.public_user(user), token, csrf_token

    def get_session(self, token: str | None) -> dict | None:
        if not token:
            return None
        token_hash = hashlib.sha256(token.encode("ascii")).hexdigest()
        session = self.database.get_session(token_hash)
        if session is None:
            return None
        return {
            "user": {
                "id": session["id"],
                "username": session["username"],
                "role": session["role"],
            },
            "csrf_token": session["csrf_token"],
            "token_hash": token_hash,
        }

    def logout(self, token_hash: str) -> None:
        self.database.delete_session(token_hash)

    @staticmethod
    def public_user(user: dict) -> dict:
        return {
            "id": user["id"],
            "username": user["username"],
            "role": user["role"],
        }
