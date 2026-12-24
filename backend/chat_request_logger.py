import json
import threading
import unicodedata
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from .chat_service import COLUMN_ALIASES, SEARCH_WORDS
from .database import AppDatabase


_WRITE_LOCK = threading.Lock()
_CATEGORY_KEYWORDS = {
    "chart_request": (
        "grafico", "dispersao", "histograma", "barras", "pizza", "chart",
        "plot", "boxplot", "box plot", "heatmap", "heat map", "line chart",
        "grafico de linha", "grafico de area",
    ),
    "student_lookup": SEARCH_WORDS + (
        "buscar", "busque", "procure", "pesquise", "ids dos alunos",
        "listar ids", "quantos alunos",
    ),
    "data_analysis": (
        "media", "average", "soma", "sum", "total", "quantos", "contagem",
        "correlacao", "comparar", "compare", "comparacao", "tendencia",
        "previsao", "predict", "exportar", "download", "filtrar", "filter",
        "maior valor", "maior nota", "valor maximo", "nota maxima",
        "maximum", "highest",
    ),
}


def _normalize(text: str) -> str:
    normalized = unicodedata.normalize("NFKD", text.casefold())
    return "".join(character for character in normalized if not unicodedata.combining(character))


class ChatRequestLogger:
    def __init__(self, path: Path, database: Optional[AppDatabase] = None) -> None:
        self.path = path
        self.database = database

    def log_unmatched(
        self,
        message: str,
        filters: dict,
        chart_intent: Optional[dict] = None,
        search_intent: Optional[dict] = None,
    ) -> dict:
        normalized = _normalize(message)
        detected_keywords = sorted({
            keyword
            for keywords in _CATEGORY_KEYWORDS.values()
            for keyword in keywords
            if keyword in normalized
        })
        mentioned_columns = sorted({
            column
            for alias, column in COLUMN_ALIASES.items()
            if _normalize(alias) in normalized
        })
        request_category = next(
            (
                category
                for category, keywords in _CATEGORY_KEYWORDS.items()
                if any(keyword in normalized for keyword in keywords)
            ),
            "other",
        )
        record = {
            "request_id": str(uuid.uuid4()),
            "received_at": datetime.now(timezone.utc).isoformat(),
            "message": message,
            "category": "unmapped_request",
            "requested_capability": request_category,
            "detected_keywords": detected_keywords,
            "mentioned_columns": mentioned_columns,
            "detected_chart_type": (
                chart_intent.get("chart_type") or chart_intent.get("unsupported_chart_type")
                if chart_intent else None
            ),
            "detected_student_id": search_intent.get("student_id") if search_intent else None,
            "active_filters": filters,
            "available_functions": [
                "search_student",
                "create_chart",
                "get_student_ids",
                "get_students_max_column_value",
                "get_average_statistics",
            ],
            "review_status": "pending",
        }

        if self.database is not None:
            self.database.insert_log(record)
            return record

        with _WRITE_LOCK:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            if self.path.exists():
                with self.path.open(encoding="utf-8") as file:
                    log_data = json.load(file)
            else:
                log_data = {"requests": []}
            log_data.setdefault("requests", []).append(record)
            with self.path.open("w", encoding="utf-8") as file:
                json.dump(log_data, file, ensure_ascii=False, indent=2)
                file.write("\n")

        return record
