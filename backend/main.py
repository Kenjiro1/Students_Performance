import os
from pathlib import Path
from typing import Optional

import httpx
from dotenv import load_dotenv
from fastapi import APIRouter, Depends, FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .admin_routes import router as admin_router
from .auth_routes import (
    SESSION_COOKIE,
    require_csrf,
    require_user,
    router as auth_router,
)
from .auth_service import AuthService, verify_password
from .chat_service import answer_chat, parse_chart_request, parse_data_request
from .chat_service import parse_search_request
from .chat_request_logger import ChatRequestLogger
from .database import AppDatabase
from .data_service import DataService


ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")
LEGACY_LOG_PATH = ROOT / "log" / "error_requests_chat.json"
data_service = DataService(ROOT / "dataset" / "student_study_habits_ai_impact.csv")
analytics_router = APIRouter(
    prefix="/api",
    tags=["analytics"],
    dependencies=[Depends(require_user)],
)


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    purpose: Optional[str] = None
    score_min: Optional[float] = None
    score_max: Optional[float] = None


def filters(purpose: Optional[str], score_min: Optional[float], score_max: Optional[float]) -> dict:
    return {
        "purpose": purpose,
        "score_min": score_min,
        "score_max": score_max,
    }


@analytics_router.get("/metadata")
def metadata() -> dict:
    return data_service.metadata()


@analytics_router.get("/summary")
def summary(
    purpose: Optional[str] = None,
    score_min: Optional[float] = None,
    score_max: Optional[float] = None,
) -> dict:
    return data_service.summary(purpose, score_min, score_max)


@analytics_router.get("/purpose-scores")
def purpose_scores(
    purpose: Optional[str] = None,
    score_min: Optional[float] = None,
    score_max: Optional[float] = None,
) -> dict:
    return data_service.purpose_scores(purpose, score_min, score_max)


@analytics_router.get("/purpose-counts")
def purpose_counts(
    purpose: Optional[str] = None,
    score_min: Optional[float] = None,
    score_max: Optional[float] = None,
) -> dict:
    return data_service.purpose_counts(purpose, score_min, score_max)


@analytics_router.get("/scatter")
def scatter(
    x_column: str = Query(...),
    y_column: str = Query(...),
    purpose: Optional[str] = None,
    score_min: Optional[float] = None,
    score_max: Optional[float] = None,
) -> dict:
    try:
        return data_service.scatter(x_column, y_column, purpose, score_min, score_max)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


@analytics_router.get("/histogram")
def histogram(
    column: str = Query(...),
    purpose: Optional[str] = None,
    score_min: Optional[float] = None,
    score_max: Optional[float] = None,
) -> dict:
    try:
        return data_service.histogram(column, purpose, score_min, score_max)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


@analytics_router.get("/table")
def table(
    purpose: Optional[str] = None,
    score_min: Optional[float] = None,
    score_max: Optional[float] = None,
    limit: int = 12,
) -> dict:
    return {"rows": data_service.table(purpose, score_min, score_max, limit)}


@analytics_router.get("/students/{student_id}")
def search_student(student_id: str) -> dict:
    try:
        student = data_service.search(student_id)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    if student is None:
        raise HTTPException(status_code=404, detail="Aluno não encontrado.")
    return {"student": student}


@analytics_router.post("/chat", dependencies=[Depends(require_csrf)])
async def chat(chat_request: ChatRequest, request: Request) -> dict:
    service = request.app.state.data_service
    context = {
        "summary": service.summary(
            chat_request.purpose, chat_request.score_min, chat_request.score_max
        ),
        "purpose_scores": service.purpose_scores(
            chat_request.purpose, chat_request.score_min, chat_request.score_max
        ),
        "correlations_with_final_score": service.correlations_with_score(
            chat_request.purpose, chat_request.score_min, chat_request.score_max
        ),
        "filters": filters(
            chat_request.purpose, chat_request.score_min, chat_request.score_max
        ),
    }
    data_intent = parse_data_request(chat_request.message)
    search_intent = None if data_intent else parse_search_request(chat_request.message)
    chart_intent = parse_chart_request(chat_request.message)
    if data_intent:
        context["data_intent"] = data_intent
        if not data_intent.get("needs_clarification"):
            if data_intent["intent"] == "max_column_value":
                context["data_result"] = service.get_students_max_column_value(
                    data_intent["column"],
                    chat_request.purpose,
                    chat_request.score_min,
                    chat_request.score_max,
                )
            elif data_intent["intent"] == "average_column_value":
                context["data_result"] = service.get_average_statistics(
                    data_intent["column"],
                    chat_request.purpose,
                    chat_request.score_min,
                    chat_request.score_max,
                )
            else:
                context["data_result"] = service.get_student_ids()
    if search_intent:
        context["search_intent"] = search_intent
        if not search_intent.get("needs_clarification"):
            context["search_result"] = service.search(search_intent["student_id"])
    if not data_intent and not search_intent and (
        not chart_intent or chart_intent.get("unsupported_chart_type")
    ):
        request.app.state.chat_request_logger.log_unmatched(
            chat_request.message,
            context["filters"],
            chart_intent=chart_intent,
            search_intent=search_intent,
        )
    try:
        return await answer_chat(chat_request.message, context)
    except (httpx.HTTPError, KeyError, ValueError) as error:
        raise HTTPException(
            status_code=502,
            detail=f"Falha ao consultar o provedor de IA: {error}",
        ) from error


def configure_initial_admin(database: AppDatabase, auth_service: AuthService) -> None:
    username = os.getenv("INITIAL_ADMIN_USERNAME")
    password = os.getenv("INITIAL_ADMIN_PASSWORD")
    if bool(username) != bool(password):
        raise RuntimeError(
            "Set both INITIAL_ADMIN_USERNAME and INITIAL_ADMIN_PASSWORD."
        )
    if not username:
        return

    user = database.get_user(username)
    if user is None:
        auth_service.create_user(username, password, "admin")
        return
    if user["role"] != "admin":
        raise RuntimeError(
            "INITIAL_ADMIN_USERNAME already belongs to a non-admin account."
        )
    if not verify_password(password, user["password_hash"]):
        if not database.update_user_password(
            user["id"], auth_service.password_hash(password)
        ):
            raise RuntimeError("Could not update the configured admin password.")


def create_app(database_path: Optional[Path] = None) -> FastAPI:
    app = FastAPI(title="Students Performance", version="1.0.0")

    @app.middleware("http")
    async def revalidate_frontend(request: Request, call_next):
        response = await call_next(request)
        if request.url.path in {
            "/login",
            "/analytics",
            "/admin",
            "/assets/styles.css",
            "/assets/app.js",
            "/assets/admin.js",
        }:
            response.headers["Cache-Control"] = "no-cache"
        return response

    path = database_path or Path(
        os.getenv("APP_DATABASE_PATH", str(ROOT / "data" / "app.sqlite3"))
    )
    database = AppDatabase(path, LEGACY_LOG_PATH)
    database.initialize()
    auth_service = AuthService(database)
    configure_initial_admin(database, auth_service)

    app.state.database = database
    app.state.auth_service = auth_service
    app.state.data_service = data_service
    app.state.chat_request_logger = ChatRequestLogger(LEGACY_LOG_PATH, database)
    app.include_router(auth_router)
    app.include_router(admin_router)
    app.include_router(analytics_router)
    app.mount("/assets", StaticFiles(directory=ROOT / "frontend" / "assets"), name="assets")

    @app.get("/api/health")
    def public_health() -> dict:
        return {"status": "ok"}

    @app.get("/login")
    def login_page() -> FileResponse:
        return FileResponse(ROOT / "frontend" / "login.html")

    @app.get("/analytics")
    def analytics_page(request: Request) -> Response:
        session = request.app.state.auth_service.get_session(
            request.cookies.get(SESSION_COOKIE)
        )
        if session is None:
            return RedirectResponse("/login", status_code=303)
        return FileResponse(ROOT / "frontend" / "index.html")

    @app.get("/admin")
    def admin_page(request: Request) -> Response:
        session = request.app.state.auth_service.get_session(
            request.cookies.get(SESSION_COOKIE)
        )
        if session is None:
            return RedirectResponse("/login", status_code=303)
        if session["user"]["role"] != "admin":
            return RedirectResponse("/analytics", status_code=303)
        return FileResponse(ROOT / "frontend" / "admin.html")

    @app.get("/")
    def index(request: Request) -> RedirectResponse:
        session = request.app.state.auth_service.get_session(
            request.cookies.get(SESSION_COOKIE)
        )
        if session is None:
            return RedirectResponse("/login", status_code=303)
        return RedirectResponse(
            "/admin" if session["user"]["role"] == "admin" else "/analytics",
            status_code=303,
        )

    return app


app = create_app()
