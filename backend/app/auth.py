import hmac
import threading
import time
from collections import defaultdict

from fastapi import HTTPException, Request
from itsdangerous import BadSignature, URLSafeTimedSerializer


def check_password(given: str, expected: str) -> bool:
    return hmac.compare_digest(given.encode(), expected.encode())


def _serializer(secret: str) -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(secret, salt="savevideo-login")


def issue_token(secret: str) -> str:
    return _serializer(secret).dumps("ok")


def verify_token(secret: str, token: str, max_age: int) -> bool:
    try:
        _serializer(secret).loads(token, max_age=max_age)
        return True
    except BadSignature:
        return False


class LoginLimiter:
    def __init__(self, max_attempts: int, window_seconds: int, clock=time.monotonic):
        self._max = max_attempts
        self._window = window_seconds
        self._clock = clock
        self._failures: dict[str, list[float]] = defaultdict(list)
        self._lock = threading.Lock()

    def _recent(self, key: str) -> list[float]:
        cutoff = self._clock() - self._window
        self._failures[key] = [t for t in self._failures[key] if t > cutoff]
        return self._failures[key]

    def allow(self, key: str) -> bool:
        with self._lock:
            return len(self._recent(key)) < self._max

    def record_failure(self, key: str) -> None:
        with self._lock:
            self._recent(key).append(self._clock())

    def reset(self, key: str) -> None:
        with self._lock:
            self._failures.pop(key, None)


def require_auth(request: Request) -> None:
    header = request.headers.get("Authorization", "")
    token = header[7:] if header.startswith("Bearer ") else ""
    settings = request.app.state.settings
    if not token or not verify_token(settings.token_secret, token, settings.token_ttl_seconds):
        raise HTTPException(status_code=401, detail="Sessão expirada. Entre de novo.")
