import os
import re
import unicodedata
from typing import Optional

import httpx


COLUMN_ALIASES = {
    "study_hours_per_day": "Study_Hours_Per_Day",
    "horas de estudo": "Study_Hours_Per_Day",
    "study hours": "Study_Hours_Per_Day",
    "attendance_percentage": "Attendance_Percentage",
    "presenca": "Attendance_Percentage",
    "frequencia": "Attendance_Percentage",
    "attendance": "Attendance_Percentage",
    "ai_tools_usage_hours": "AI_Tools_Usage_Hours",
    "uso de ia": "AI_Tools_Usage_Hours",
    "horas de ia": "AI_Tools_Usage_Hours",
    "ai usage": "AI_Tools_Usage_Hours",
    "sleep_hours_per_night": "Sleep_Hours_Per_Night",
    "horas de sono": "Sleep_Hours_Per_Night",
    "sono": "Sleep_Hours_Per_Night",
    "previous_gpa": "Previous_GPA",
    "gpa anterior": "Previous_GPA",
    "gpa": "Previous_GPA",
    "final_exam_score": "Final_Exam_Score",
    "nota final": "Final_Exam_Score",
    "nota": "Final_Exam_Score",
    "ai_usage_purpose": "AI_Usage_Purpose",
    "proposito de uso de ia": "AI_Usage_Purpose",
    "proposito de ia": "AI_Usage_Purpose",
    "purpose": "AI_Usage_Purpose",
}
CHART_WORDS = {
    "dispersao": "scatter",
    "scatter": "scatter",
    "histograma": "histogram",
    "histogram": "histogram",
    "barras": "bar",
    "bar chart": "bar",
    "pizza": "pie",
    "setores": "pie",
    "pie chart": "pie",
}
UNSUPPORTED_CHART_WORDS = {
    "boxplot": "boxplot",
    "box plot": "boxplot",
    "heatmap": "heatmap",
    "heat map": "heatmap",
    "line chart": "line",
    "grafico de linha": "line",
    "grafico de area": "area",
}

SEARCH_WORDS = ("aluno", "estudante", "student", "student_id", "id do aluno")


def _normalize(text: str) -> str:
    normalized = unicodedata.normalize("NFKD", text.casefold())
    return "".join(character for character in normalized if not unicodedata.combining(character))


def parse_chart_request(message: str) -> Optional[dict]:
    text = _normalize(message)
    chart_type = next((kind for word, kind in CHART_WORDS.items() if word in text), None)
    if chart_type is None:
        unsupported_type = next(
            (kind for word, kind in UNSUPPORTED_CHART_WORDS.items() if word in text),
            None,
        )
        if unsupported_type:
            return {
                "needs_clarification": True,
                "unsupported_chart_type": unsupported_type,
            }
        return {"needs_clarification": True} if "grafico" in text else None

    found = []
    for alias in sorted(COLUMN_ALIASES, key=len, reverse=True):
        if _normalize(alias) in text:
            column = COLUMN_ALIASES[alias]
            if column not in found:
                found.append(column)

    required = 2 if chart_type == "scatter" else 1
    if len(found) < required:
        return {"needs_clarification": True}
    if chart_type in ("bar", "pie") and "AI_Usage_Purpose" not in found:
        return {"needs_clarification": True}
    return {
        "chart_type": chart_type,
        "x_column": "AI_Usage_Purpose" if chart_type in ("bar", "pie") else found[0],
        "y_column": (
            next((column for column in found if column != "AI_Usage_Purpose"), None)
            if chart_type == "bar" else found[1] if chart_type == "scatter" else None
        ),
    }


def parse_search_request(message: str) -> Optional[dict]:
    text = _normalize(message)
    if not any(word in text for word in SEARCH_WORDS):
        return None

    id_match = re.search(r"\b(?:s[- ]?\d+|\d{1,10})\b", text, re.IGNORECASE)
    if id_match:
        student_id = id_match.group(0).replace(" ", "")
        if student_id.casefold().startswith("s"):
            student_id = "S" + student_id[1:].lstrip("-")
        return {"intent": "search", "student_id": student_id}

    if any(phrase in text for phrase in ("buscar", "busque", "procure", "pesquise", "consulta", "dados", "informe sobre", "mostre")):
        return {"intent": "search", "needs_clarification": True}
    return None


def _search_answer(context: dict) -> Optional[dict]:
    search_intent = context.get("search_intent")
    if not search_intent:
        return None
    if search_intent.get("needs_clarification"):
        return {
            "answer": "Informe o identificador do aluno que deseja consultar, por exemplo: aluno S00001.",
            "intent": search_intent,
        }

    result = context.get("search_result")
    if result is None:
        return {
            "answer": f"Não encontrei o aluno {search_intent['student_id']} na base de dados.",
            "intent": search_intent,
        }

    def value(column: str, suffix: str = "") -> str:
        cell = result[column]
        return "Não informado" if cell is None else f"{cell}{suffix}"

    return {
        "answer": (
            f"Dados do aluno {result['Student_ID']}:\n"
            f"- Estudo: {value('Study_Hours_Per_Day', ' horas por dia')}\n"
            f"- Presença: {value('Attendance_Percentage', '%')}\n"
            f"- Uso de IA: {value('AI_Tools_Usage_Hours', ' horas')}\n"
            f"- Propósito de uso de IA: {value('AI_Usage_Purpose')}\n"
            f"- Sono: {value('Sleep_Hours_Per_Night', ' horas por noite')}\n"
            f"- GPA anterior: {value('Previous_GPA')}\n"
            f"- Nota final: {value('Final_Exam_Score')}"
        ),
        "intent": search_intent,
    }


async def answer_chat(message: str, context: dict) -> dict:
    search_answer = _search_answer(context)
    if search_answer:
        return search_answer

    search_intent = parse_search_request(message)
    if search_intent:
        return {
            "answer": (
                "Informe o identificador do aluno que deseja consultar, por exemplo: aluno S00001."
                if search_intent.get("needs_clarification")
                else f"Não encontrei o aluno {search_intent['student_id']} na base de dados."
            ),
            "intent": search_intent,
        }

    intent = parse_chart_request(message)
    if intent and intent.get("needs_clarification"):
        return {
            "answer": (
                "Para montar o grafico, informe as colunas e o tipo. Tipos disponiveis: "
                "dispersao (duas colunas numericas), histograma (uma coluna numerica), "
                "barras ou pizza (proposito de uso de IA; opcionalmente junto com nota final)."
            ),
            "intent": intent,
        }

    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        return {
            "answer": "O chat com IA ainda nao esta configurado. Adicione GEMINI_API_KEY ao arquivo .env.",
            "intent": intent,
        }

    base_url = os.getenv("GEMINI_API_BASE_URL", "https://generativelanguage.googleapis.com/v1beta").rstrip("/")
    model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
    payload = {
        "system_instruction": {
            "parts": [{
                "text": (
                    "Voce e um analista de dados educacionais. Responda em portugues, "
                    "objetivamente e usando somente os dados de contexto fornecidos. "
                    "Nao invente relacoes causais. Se houver pedido de grafico, confirme "
                    "as colunas e o tipo."
                )
            }]
        },
        "contents": [{
            "role": "user",
            "parts": [{"text": f"Contexto do painel: {context}\nPergunta: {message}"}],
        }],
        "generationConfig": {"temperature": 0.2},
    }
    async with httpx.AsyncClient(timeout=30) as client:
        response = await client.post(
            f"{base_url}/models/{model}:generateContent",
            headers={"x-goog-api-key": api_key},
            json=payload,
        )
    response.raise_for_status()
    response_data = response.json()
    candidates = response_data.get("candidates", [])
    parts = candidates[0].get("content", {}).get("parts", []) if candidates else []
    answer = "\n".join(part["text"] for part in parts if part.get("text"))
    if not answer:
        raise ValueError("Gemini retornou uma resposta sem texto.")
    return {"answer": answer, "intent": intent}
