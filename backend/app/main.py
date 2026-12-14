import asyncio
import threading
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from yt_dlp.version import __version__ as ytdlp_version

from app.auth import LoginLimiter
from app.cleanup import clear_directory, sweep_forever
from app.config import Settings, load_settings
from app.routes_media import router as media_router
from app.tickets import TicketStore
from app.routes_auth import router as auth_router


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or load_settings()
    settings.tmp_dir.mkdir(parents=True, exist_ok=True)

    try:
        import static_ffmpeg

        static_ffmpeg.add_paths()
    except Exception:  # ffmpeg ausente só afeta MP3/merge; health continua de pé
        pass

    tickets = TicketStore(settings.ticket_ttl_seconds)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        clear_directory(settings.tmp_dir)
        task = asyncio.create_task(sweep_forever(tickets))
        yield
        task.cancel()

    app = FastAPI(title="SaveVideo", docs_url=None, redoc_url=None, lifespan=lifespan)
    app.state.tickets = tickets
    app.state.download_slots = threading.Semaphore(settings.max_concurrent)
    app.state.settings = settings
    app.state.login_limiter = LoginLimiter(settings.login_max_attempts, settings.login_window_seconds)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[settings.allowed_origin],
        allow_methods=["GET", "POST"],
        allow_headers=["Authorization", "Content-Type"],
    )

    app.include_router(auth_router)
    app.include_router(media_router)

    @app.get("/api/health")
    def health() -> dict:
        return {"status": "ok", "ytdlp_version": ytdlp_version}

    return app
