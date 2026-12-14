from app.cleanup import sweep_expired
from app.tickets import Ticket, TicketStore


class Clock:
    now = 0.0

    def __call__(self):
        return self.now


def test_sweep_deletes_files_of_expired_tickets(tmp_path):
    clock = Clock()
    store = TicketStore(ttl_seconds=10, clock=clock)
    workdir = tmp_path / "job1"
    workdir.mkdir()
    file = workdir / "v.mp4"
    file.write_bytes(b"x")
    store.issue(Ticket(file, "v.mp4", "video/mp4"))
    clock.now = 5
    assert sweep_expired(store) == 0 and file.exists()
    clock.now = 20
    assert sweep_expired(store) == 1
    assert not file.exists() and not workdir.exists()
