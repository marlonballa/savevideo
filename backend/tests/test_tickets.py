from pathlib import Path

from app.tickets import Ticket, TicketStore


class FakeClock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now


def make_ticket(name="video.mp4"):
    return Ticket(path=Path("/tmp") / name, filename=name, media_type="video/mp4")


def test_ticket_can_be_redeemed_only_once():
    store = TicketStore(ttl_seconds=300, clock=FakeClock())
    token = store.issue(make_ticket())
    assert store.redeem(token) is not None
    assert store.redeem(token) is None


def test_expired_ticket_cannot_be_redeemed():
    clock = FakeClock()
    store = TicketStore(ttl_seconds=300, clock=clock)
    token = store.issue(make_ticket())
    clock.now = 301
    assert store.redeem(token) is None


def test_unknown_token_returns_none():
    assert TicketStore(300, clock=FakeClock()).redeem("nada") is None


def test_pop_expired_returns_only_expired_and_removes_them():
    clock = FakeClock()
    store = TicketStore(ttl_seconds=300, clock=clock)
    old = store.issue(make_ticket("old.mp4"))
    clock.now = 200
    fresh = store.issue(make_ticket("fresh.mp4"))
    clock.now = 400
    expired = store.pop_expired()
    assert [t.filename for t in expired] == ["old.mp4"]
    assert store.pop_expired() == []
    assert store.redeem(old) is None
    assert store.redeem(fresh) is not None
