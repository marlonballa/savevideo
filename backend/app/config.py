import os
from dataclasses import dataclass
from pathlib import Path
import tempfile

from fastapi import Request


@dataclass(frozen=True)
class Settings:
    app_password: str
    token_secret: str
    allowed_origin: str
    max_duration_seconds: int
    max_filesize_bytes: int
    max_concurrent: int
    download_timeout_seconds: int
    ticket_ttl_seconds: int
    token_ttl_seconds: int
    login_max_attempts: int
    login_window_seconds: int
    ytdlp_cookies: str | None
    tmp_dir: Path


def load_settings() -> Settings:
    env = os.environ
    return Settings(
        app_password=env["APP_PASSWORD"],
        token_secret=env["TOKEN_SECRET"],
        allowed_origin=env.get("ALLOWED_ORIGIN", "https://savevideo.sistemakihap.com.br"),
        max_duration_seconds=int(env.get("MAX_DURATION_SECONDS", 1800)),
        max_filesize_bytes=int(env.get("MAX_FILESIZE_BYTES", 500 * 1024 * 1024)),
        max_concurrent=int(env.get("MAX_CONCURRENT", 2)),
        download_timeout_seconds=int(env.get("DOWNLOAD_TIMEOUT_SECONDS", 300)),
        ticket_ttl_seconds=int(env.get("TICKET_TTL_SECONDS", 300)),
        token_ttl_seconds=int(env.get("TOKEN_TTL_SECONDS", 43200)),
        login_max_attempts=int(env.get("LOGIN_MAX_ATTEMPTS", 5)),
        login_window_seconds=int(env.get("LOGIN_WINDOW_SECONDS", 300)),
        ytdlp_cookies=env.get("YTDLP_COOKIES") or None,
        tmp_dir=Path(env.get("TMP_DIR", tempfile.gettempdir())) / "savevideo",
    )


def get_settings(request: Request) -> Settings:
    return request.app.state.settings
