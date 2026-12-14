from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

from app.auth import check_password, issue_token

router = APIRouter()


class LoginRequest(BaseModel):
    password: str


@router.post("/api/login")
def login(body: LoginRequest, request: Request) -> dict:
    settings = request.app.state.settings
    limiter = request.app.state.login_limiter
    key = request.client.host if request.client else "unknown"
    if not limiter.allow(key):
        raise HTTPException(status_code=429, detail="Muitas tentativas. Tente de novo em alguns minutos.")
    if not check_password(body.password, settings.app_password):
        limiter.record_failure(key)
        raise HTTPException(status_code=401, detail="Senha incorreta.")
    limiter.reset(key)
    return {"token": issue_token(settings.token_secret)}
