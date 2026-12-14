from pathlib import Path

from app.config import Settings


def make_settings(tmp_path: Path, **overrides) -> Settings:
    base = dict(
        app_password="senha-teste",
        token_secret="segredo-teste",
        allowed_origin="https://savevideo.sistemakihap.com.br",
        max_duration_seconds=1800,
        max_filesize_bytes=500 * 1024 * 1024,
        max_concurrent=2,
        download_timeout_seconds=300,
        ticket_ttl_seconds=300,
        token_ttl_seconds=43200,
        login_max_attempts=5,
        login_window_seconds=300,
        ytdlp_cookies=None,
        tmp_dir=tmp_path,
    )
    base.update(overrides)
    return Settings(**base)
