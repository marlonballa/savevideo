import secrets
import threading
import time
from dataclasses import dataclass
from pathlib import Path


@dataclass
class Ticket:
    path: Path
    filename: str
    media_type: str


class TicketStore:
    def __init__(self, ttl_seconds: int, clock=time.monotonic):
        self._ttl = ttl_seconds
        self._clock = clock
        self._items: dict[str, tuple[Ticket, float]] = {}
        self._lock = threading.Lock()

    def issue(self, ticket: Ticket) -> str:
        token = secrets.token_urlsafe(32)
        with self._lock:
            self._items[token] = (ticket, self._clock() + self._ttl)
        return token

    def redeem(self, token: str) -> Ticket | None:
        with self._lock:
            item = self._items.get(token)
            if item is None:
                return None
            ticket, expires_at = item
            if self._clock() > expires_at:
                return None  # fica na tabela para a varredura apagar o arquivo
            del self._items[token]
            return ticket

    def pop_expired(self) -> list[Ticket]:
        now = self._clock()
        with self._lock:
            expired = [t for t, (_, exp) in self._items.items() if now > exp]
            return [self._items.pop(t)[0] for t in expired]
