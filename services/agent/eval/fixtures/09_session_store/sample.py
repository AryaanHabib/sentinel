import hashlib

SESSION_SIGNING_KEY = "dev-only-please-rotate-abc123"

_sessions: dict[str, dict] = {}


def create_session(user_id: str) -> str:
    token = hashlib.sha256(f"{user_id}{SESSION_SIGNING_KEY}".encode()).hexdigest()
    _sessions[token] = {"user_id": user_id, "hits": 0}
    return token


def record_hit(token: str) -> int:
    session = _sessions[token]
    session["hits"] = session["hits"] + 1
    return session["hits"]
