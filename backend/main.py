from pathlib import Path
from typing import Optional

import httpx
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .chat_service import answer_chat, parse_data_request, parse_search_request
from .chat_service import parse_chart_request
from .chat_request_logger import ChatRequestLogger
from .data_service import DataService


ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

app = FastAPI(title="Students Performance", version="1.0.0")
data_service = DataService(ROOT / "dataset" / "student_study_habits_ai_impact.csv")
chat_request_logger = ChatRequestLogger(ROOT / "log" / "error_requests_chat.json")
app.mount("/assets", StaticFiles(directory=ROOT / "frontend" / "assets"), name="assets")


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


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/metadata")
def metadata() -> dict:
    return data_service.metadata()


@app.get("/api/summary")
def summary(
    purpose: Optional[str] = None,
    score_min: Optional[float] = None,
    score_max: Optional[float] = None,
) -> dict:
    return data_service.summary(purpose, score_min, score_max)


@app.get("/api/purpose-scores")
def purpose_scores(
    purpose: Optional[str] = None,
    score_min: Optional[float] = None,
    score_max: Optional[float] = None,
) -> dict:
    return data_service.purpose_scores(purpose, score_min, score_max)


@app.get("/api/purpose-counts")
def purpose_counts(
    purpose: Optional[str] = None,
    score_min: Optional[float] = None,
    score_max: Optional[float] = None,
) -> dict:
    return data_service.purpose_counts(purpose, score_min, score_max)


@app.get("/api/scatter")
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


@app.get("/api/histogram")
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


@app.get("/api/table")
def table(
    purpose: Optional[str] = None,
    score_min: Optional[float] = None,
    score_max: Optional[float] = None,
    limit: int = 12,
) -> dict:
    return {"rows": data_service.table(purpose, score_min, score_max, limit)}


@app.get("/api/students/{student_id}")
def search_student(student_id: str) -> dict:
    try:
        student = data_service.search(student_id)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    if student is None:
        raise HTTPException(status_code=404, detail="Aluno não encontrado.")
    return {"student": student}


@app.post("/api/chat")
async def chat(request: ChatRequest) -> dict:
    context = {
        "summary": data_service.summary(request.purpose, request.score_min, request.score_max),
        "purpose_scores": data_service.purpose_scores(
            request.purpose, request.score_min, request.score_max
        ),
        "correlations_with_final_score": data_service.correlations_with_score(
            request.purpose, request.score_min, request.score_max
        ),
        "filters": filters(request.purpose, request.score_min, request.score_max),
    }
    data_intent = parse_data_request(request.message)
    search_intent = None if data_intent else parse_search_request(request.message)
    chart_intent = parse_chart_request(request.message)
    if data_intent:
        context["data_intent"] = data_intent
        if not data_intent.get("needs_clarification"):
            if data_intent["intent"] == "max_column_value":
                context["data_result"] = data_service.get_students_max_column_value(
                    data_intent["column"],
                    request.purpose,
                    request.score_min,
                    request.score_max,
                )
            elif data_intent["intent"] == "average_column_value":
                context["data_result"] = data_service.get_average_statistics(
                    data_intent["column"],
                    request.purpose,
                    request.score_min,
                    request.score_max,
                )
            else:
                context["data_result"] = data_service.get_student_ids()
    if search_intent:
        context["search_intent"] = search_intent
        if not search_intent.get("needs_clarification"):
            context["search_result"] = data_service.search(search_intent["student_id"])
    if not data_intent and not search_intent and (
        not chart_intent or chart_intent.get("unsupported_chart_type")
    ):
        chat_request_logger.log_unmatched(
            request.message,
            context["filters"],
            chart_intent=chart_intent,
            search_intent=search_intent,
        )
    try:
        return await answer_chat(request.message, context)
    except (httpx.HTTPError, KeyError, ValueError) as error:
        raise HTTPException(status_code=502, detail=f"Falha ao consultar o provedor de IA: {error}") from error


@app.get("/")
def index() -> FileResponse:
    return FileResponse(ROOT / "frontend" / "index.html")
