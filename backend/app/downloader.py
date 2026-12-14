import os
import shutil
import tempfile
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

import yt_dlp
import yt_dlp.utils

from app.config import Settings

MP4_FORMAT = "bv*[ext=mp4]+ba[ext=m4a]/b[ext=mp4]/b"


@dataclass
class VideoInfo:
    title: str
    thumbnail: str | None
    duration_seconds: int | None
    platform: str
    uploader: str | None


class DownloadError(Exception):
    def __init__(self, user_message: str):
        super().__init__(user_message)
        self.user_message = user_message


class LimitExceeded(DownloadError):
    pass


def _friendly(error: Exception) -> DownloadError:
    text = str(error).lower()
    if "private" in text or "login" in text or "log in" in text:
        return DownloadError("Esse vídeo é privado ou exige login.")
    if "sign in to confirm" in text or "not a bot" in text:
        return DownloadError("A plataforma bloqueou o pedido deste servidor. Tente de novo mais tarde.")
    if "unsupported url" in text:
        return DownloadError("Esse site ainda não é suportado.")
    if "unavailable" in text or "removed" in text or "not exist" in text:
        return DownloadError("Esse vídeo não está mais disponível.")
    return DownloadError("Não foi possível baixar esse vídeo.")


@contextmanager
def _cookie_file(settings: Settings):
    if not settings.ytdlp_cookies:
        yield None
        return
    settings.tmp_dir.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(dir=settings.tmp_dir, suffix=".cookies")
    try:
        with os.fdopen(fd, "w") as handle:
            handle.write(settings.ytdlp_cookies)
        yield name
    finally:
        Path(name).unlink(missing_ok=True)


def _base_opts(settings: Settings, cookiefile: str | None) -> dict:
    opts = {"quiet": True, "no_warnings": True, "noplaylist": True, "socket_timeout": 30}
    if cookiefile:
        opts["cookiefile"] = cookiefile
    return opts


def _extract(url: str, settings: Settings, ydl_factory) -> dict:
    with _cookie_file(settings) as cookiefile:
        opts = {**_base_opts(settings, cookiefile), "skip_download": True}
        try:
            with ydl_factory(opts) as ydl:
                info = ydl.extract_info(url, download=False)
        except yt_dlp.utils.YoutubeDLError as error:
            raise _friendly(error) from None
    if info and info.get("entries"):
        info = next((e for e in info["entries"] if e), info)
    if not info:
        raise DownloadError("Não foi possível baixar esse vídeo.")
    return info


def _check_limits(info: dict, settings: Settings) -> None:
    duration = info.get("duration")
    if duration and duration > settings.max_duration_seconds:
        minutes = settings.max_duration_seconds // 60
        raise LimitExceeded(f"Esse vídeo é longo demais (limite de {minutes} minutos).")
    size = info.get("filesize") or info.get("filesize_approx")
    if size and size > settings.max_filesize_bytes:
        mb = settings.max_filesize_bytes // (1024 * 1024)
        raise LimitExceeded(f"Esse vídeo é maior que {mb} MB.")


def fetch_info(url: str, settings: Settings, ydl_factory=yt_dlp.YoutubeDL) -> VideoInfo:
    info = _extract(url, settings, ydl_factory)
    _check_limits({"duration": info.get("duration")}, settings)
    return VideoInfo(
        title=info.get("title") or "Sem título",
        thumbnail=info.get("thumbnail"),
        duration_seconds=int(info["duration"]) if info.get("duration") else None,
        platform=info.get("extractor_key") or "Desconhecida",
        uploader=info.get("uploader"),
    )


def _clear(workdir: Path) -> None:
    for item in workdir.iterdir():
        if item.is_dir():
            shutil.rmtree(item, ignore_errors=True)
        else:
            item.unlink(missing_ok=True)


def download_media(
    url: str,
    fmt: Literal["mp4", "mp3"],
    workdir: Path,
    settings: Settings,
    ydl_factory=yt_dlp.YoutubeDL,
) -> Path:
    info = _extract(url, settings, ydl_factory)
    _check_limits(info, settings)
    with _cookie_file(settings) as cookiefile:
        opts = {
            **_base_opts(settings, cookiefile),
            "outtmpl": str(workdir / "%(id)s.%(ext)s"),
            "max_filesize": settings.max_filesize_bytes,
        }
        if fmt == "mp4":
            opts.update({"format": MP4_FORMAT, "merge_output_format": "mp4"})
        else:
            opts.update(
                {
                    "format": "bestaudio/best",
                    "postprocessors": [
                        {"key": "FFmpegExtractAudio", "preferredcodec": "mp3", "preferredquality": "192"}
                    ],
                }
            )
        try:
            with ydl_factory(opts) as ydl:
                ydl.extract_info(url, download=True)
        except yt_dlp.utils.YoutubeDLError as error:
            _clear(workdir)
            raise _friendly(error) from None
        except Exception:
            _clear(workdir)
            raise
    files = [f for f in workdir.iterdir() if f.suffix == f".{fmt}"]
    if not files:
        _clear(workdir)
        mb = settings.max_filesize_bytes // (1024 * 1024)
        raise DownloadError(f"Não foi possível baixar esse vídeo (talvez seja maior que {mb} MB).")
    return files[0]
