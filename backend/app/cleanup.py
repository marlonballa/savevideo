import asyncio
import shutil
from pathlib import Path

from app.tickets import Ticket, TicketStore


def remove_ticket_files(ticket: Ticket) -> None:
    ticket.path.unlink(missing_ok=True)
    try:
        ticket.path.parent.rmdir()
    except OSError:
        pass


def sweep_expired(store: TicketStore) -> int:
    expired = store.pop_expired()
    for ticket in expired:
        remove_ticket_files(ticket)
    return len(expired)


def clear_directory(directory: Path) -> None:
    if not directory.exists():
        return
    for item in directory.iterdir():
        if item.is_dir():
            shutil.rmtree(item, ignore_errors=True)
        else:
            item.unlink(missing_ok=True)


async def sweep_forever(store: TicketStore, interval_seconds: int = 60) -> None:
    while True:
        await asyncio.sleep(interval_seconds)
        sweep_expired(store)
