from pathlib import Path

import pytest
import yt_dlp.utils

from app.downloader import (
    DownloadError,
    LimitExceeded,
    download_media,
    fetch_info,
)
from tests.conftest import make_settings

INFO = {
    "id": "abc",
    "title": "Treino de chutes",
    "thumbnail": "https://img/x.jpg",
    "duration": 42,
    "extractor_key": "Instagram",
    "uploader": "conta_publica",
}


class FakeYDL:
    created: list = []
    info = INFO
    error: Exception | None = None
    partial_then_fail = False

    def __init__(self, opts):
        self.opts = opts
        FakeYDL.created.append(opts)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def extract_info(self, url, download=True):
        if FakeYDL.error and not FakeYDL.partial_then_fail:
            raise FakeYDL.error
        if download:
            workdir = Path(self.opts["outtmpl"]).parent
            ext = "mp3" if self.opts.get("postprocessors") else "mp4"
            (workdir / f"abc.{ext}").write_bytes(b"dados")
            if FakeYDL.error:
                raise FakeYDL.error
        return FakeYDL.info


@pytest.fixture(autouse=True)
def reset_fake():
    FakeYDL.created = []
    FakeYDL.info = INFO
    FakeYDL.error = None
    FakeYDL.partial_then_fail = False


def test_fetch_info_maps_fields(tmp_path):
    info = fetch_info("https://x/y", make_settings(tmp_path), ydl_factory=FakeYDL)
    assert (info.title, info.platform, info.duration_seconds, info.uploader) == (
        "Treino de chutes",
        "Instagram",
        42,
        "conta_publica",
    )
    assert FakeYDL.created[0]["noplaylist"] is True


def test_duration_over_limit_raises_limit_exceeded(tmp_path):
    FakeYDL.info = {**INFO, "duration": 1801}
    with pytest.raises(LimitExceeded) as exc:
        fetch_info("https://x/y", make_settings(tmp_path), ydl_factory=FakeYDL)
    assert "30 minutos" in exc.value.user_message


def test_ytdlp_error_becomes_friendly_message(tmp_path):
    FakeYDL.error = yt_dlp.utils.DownloadError("ERROR: [instagram] Private video. Login required")
    with pytest.raises(DownloadError) as exc:
        fetch_info("https://x/y", make_settings(tmp_path), ydl_factory=FakeYDL)
    assert "privado" in exc.value.user_message
    assert "ERROR" not in exc.value.user_message and "instagram]" not in exc.value.user_message


def test_download_mp4_options(tmp_path):
    workdir = tmp_path / "w"
    workdir.mkdir()
    settings = make_settings(tmp_path)
    path = download_media("https://x/y", "mp4", workdir, settings, ydl_factory=FakeYDL)
    assert path.suffix == ".mp4" and path.exists()
    opts = FakeYDL.created[-1]
    assert opts["format"] == "bv*[ext=mp4]+ba[ext=m4a]/b[ext=mp4]/b"
    assert opts["merge_output_format"] == "mp4"
    assert opts["noplaylist"] is True
    assert opts["max_filesize"] == settings.max_filesize_bytes


def test_download_mp3_uses_ffmpeg_extract_audio(tmp_path):
    workdir = tmp_path / "w"
    workdir.mkdir()
    path = download_media("https://x/y", "mp3", workdir, make_settings(tmp_path), ydl_factory=FakeYDL)
    assert path.suffix == ".mp3"
    pp = FakeYDL.created[-1]["postprocessors"][0]
    assert pp["key"] == "FFmpegExtractAudio" and pp["preferredcodec"] == "mp3"


def test_large_file_is_rejected_before_download(tmp_path):
    FakeYDL.info = {**INFO, "filesize_approx": 600 * 1024 * 1024}
    workdir = tmp_path / "w"
    workdir.mkdir()
    with pytest.raises(LimitExceeded) as exc:
        download_media("https://x/y", "mp4", workdir, make_settings(tmp_path), ydl_factory=FakeYDL)
    assert "500 MB" in exc.value.user_message
    assert list(workdir.iterdir()) == []


def test_failure_midway_leaves_nothing_in_workdir(tmp_path):
    FakeYDL.error = yt_dlp.utils.DownloadError("ERROR: boom")
    FakeYDL.partial_then_fail = True
    workdir = tmp_path / "w"
    workdir.mkdir()
    with pytest.raises(DownloadError):
        download_media("https://x/y", "mp4", workdir, make_settings(tmp_path), ydl_factory=FakeYDL)
    assert list(workdir.iterdir()) == []


def test_cookies_are_passed_as_temp_file_and_removed(tmp_path):
    settings = make_settings(tmp_path, ytdlp_cookies="# Netscape HTTP Cookie File\n")
    fetch_info("https://x/y", settings, ydl_factory=FakeYDL)
    cookiefile = Path(FakeYDL.created[-1]["cookiefile"])
    assert not cookiefile.exists()


def test_generic_error_is_not_mistaken_for_platform_block(tmp_path):
    FakeYDL.error = yt_dlp.utils.DownloadError("ERROR: unable to fetch, both mirrors failed")
    with pytest.raises(DownloadError) as exc:
        fetch_info("https://x/y", make_settings(tmp_path), ydl_factory=FakeYDL)
    assert exc.value.user_message == "Não foi possível baixar esse vídeo."


def test_youtube_bot_check_maps_to_platform_block_message(tmp_path):
    FakeYDL.error = yt_dlp.utils.DownloadError("ERROR: Sign in to confirm you're not a bot")
    with pytest.raises(DownloadError) as exc:
        fetch_info("https://x/y", make_settings(tmp_path), ydl_factory=FakeYDL)
    assert "bloqueou" in exc.value.user_message
