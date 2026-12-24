import hmac
import os

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field


SESSION_COOKIE = "students_session"
router = APIRouter(prefix="/api/auth", tags=["authentication"])


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=256)


def current_session(request: Request) -> dict:
    session = request.app.state.auth_service.get_session(
        request.cookies.get(SESSION_COOKIE)
    )
    if session is None:
        raise HTTPException(status_code=401, detail="Autenticação necessária.")
    return session


def require_user(session: dict = Depends(current_session)) -> dict:
    return session["user"]


def require_admin(session: dict = Depends(current_session)) -> dict:
    if session["user"]["role"] != "admin":
        raise HTTPException(status_code=403, detail="Acesso restrito ao administrador.")
    return session["user"]


def require_csrf(request: Request, session: dict = Depends(current_session)) -> dict:
    csrf_token = request.headers.get("X-CSRF-Token", "")
    if not hmac.compare_digest(csrf_token, session["csrf_token"]):
        raise HTTPException(status_code=403, detail="Token de segurança inválido.")
    return session


@router.post("/login")
def login(request: Request, response: Response, credentials: LoginRequest) -> dict:
    if not request.app.state.database.list_users():
        raise HTTPException(
            status_code=503,
            detail="Configure INITIAL_ADMIN_USERNAME e INITIAL_ADMIN_PASSWORD para iniciar.",
        )
    authenticated = request.app.state.auth_service.authenticate(
        credentials.username, credentials.password
    )
    if authenticated is None:
        raise HTTPException(status_code=401, detail="Usuário ou senha inválidos.")

    user, token, csrf_token = authenticated
    secure_cookie = os.getenv("SESSION_COOKIE_SECURE", "").casefold()
    secure = secure_cookie in ("1", "true", "yes") or (
        not secure_cookie and bool(os.getenv("RENDER"))
    )
    response.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=12 * 60 * 60,
        httponly=True,
        secure=secure,
        samesite="lax",
        path="/",
    )
    return {"user": user, "csrf_token": csrf_token}


@router.get("/me")
def me(session: dict = Depends(current_session)) -> dict:
    return {"user": session["user"], "csrf_token": session["csrf_token"]}


@router.post("/logout")
def logout(
    request: Request,
    response: Response,
    session: dict = Depends(require_csrf),
) -> dict:
    request.app.state.auth_service.logout(session["token_hash"])
    response.delete_cookie(SESSION_COOKIE, path="/", httponly=True, samesite="lax")
    return {"status": "ok"}
