import shutil
import uuid
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel
from starlette.background import BackgroundTask

from app.auth import require_auth
from app.cleanup import remove_ticket_files
from app.downloader import DownloadError, LimitExceeded, download_media, fetch_info
from app.security import UrlRejected, validate_public_url
from app.tickets import Ticket

router = APIRouter()

MEDIA_TYPES = {"mp4": "video/mp4", "mp3": "audio/mpeg"}


class InfoRequest(BaseModel):
    url: str


class DownloadRequest(BaseModel):
    url: str
    format: Literal["mp4", "mp3"]


def _validated(url: str) -> str:
    try:
        return validate_public_url(url)
    except UrlRejected as error:
        raise HTTPException(status_code=400, detail=error.user_message) from None


@router.post("/api/info", dependencies=[Depends(require_auth)])
def info(body: InfoRequest, request: Request) -> dict:
    url = _validated(body.url)
    try:
        video = fetch_info(url, request.app.state.settings)
    except LimitExceeded as error:
        raise HTTPException(status_code=413, detail=error.user_message) from None
    except DownloadError as error:
        raise HTTPException(status_code=502, detail=error.user_message) from None
    return {
        "title": video.title,
        "thumbnail": video.thumbnail,
        "duration_seconds": video.duration_seconds,
        "platform": video.platform,
        "uploader": video.uploader,
    }


@router.post("/api/download", dependencies=[Depends(require_auth)])
def download(body: DownloadRequest, request: Request) -> dict:
    url = _validated(body.url)
    state = request.app.state
    if not state.download_slots.acquire(blocking=False):
        raise HTTPException(status_code=429, detail="Muitos downloads em andamento. Tente de novo em instantes.")
    workdir = state.settings.tmp_dir / uuid.uuid4().hex
    workdir.mkdir(parents=True)
    try:
        path = download_media(url, body.format, workdir, state.settings)
        token = state.tickets.issue(Ticket(path, path.name, MEDIA_TYPES[body.format]))
        return {"download_url": f"/api/file/{token}"}
    except LimitExceeded as error:
        shutil.rmtree(workdir, ignore_errors=True)
        raise HTTPException(status_code=413, detail=error.user_message) from None
    except DownloadError as error:
        shutil.rmtree(workdir, ignore_errors=True)
        raise HTTPException(status_code=502, detail=error.user_message) from None
    except Exception:
        shutil.rmtree(workdir, ignore_errors=True)
        raise HTTPException(status_code=502, detail="Não foi possível baixar esse vídeo.") from None
    finally:
        state.download_slots.release()


@router.get("/api/file/{ticket}")
def file(ticket: str, request: Request) -> FileResponse:
    found = request.app.state.tickets.redeem(ticket)
    if found is None or not found.path.exists():
        raise HTTPException(status_code=404, detail="Link de download expirado.")
    return FileResponse(
        found.path,
        filename=found.filename,
        media_type=found.media_type,
        background=BackgroundTask(remove_ticket_files, found),
    )
