import asyncio
import json

import httpx

from backend.chat_service import (
    answer_chat,
    parse_chart_request,
    parse_data_request,
    parse_search_request,
)
from backend.chat_request_logger import ChatRequestLogger


def test_scatter_chart_intent_requires_two_columns():
    assert parse_chart_request("Faça um gráfico de dispersão") == {"needs_clarification": True}
    assert parse_chart_request(
        "gráfico de dispersão entre horas de estudo e nota final"
    ) == {
        "chart_type": "scatter",
        "x_column": "Study_Hours_Per_Day",
        "y_column": "Final_Exam_Score",
    }


def test_histogram_requires_column():
    assert parse_chart_request("Quero um histograma") == {"needs_clarification": True}
    assert parse_chart_request("Histograma de presença") == {
        "chart_type": "histogram",
        "x_column": "Attendance_Percentage",
        "y_column": None,
    }


def test_search_intent_requires_or_accepts_student_id():
    assert parse_search_request("Busque os dados de um aluno") == {
        "intent": "search",
        "needs_clarification": True,
    }
    assert parse_search_request("Mostre o aluno S00042") == {
        "intent": "search",
        "student_id": "S00042",
    }


def test_data_request_parser_handles_student_ids_and_column_maximum():
    assert parse_data_request("Quais são os IDs dos alunos?") == {
        "intent": "student_ids",
    }
    assert parse_data_request("Quantos estudantes existem?") == {
        "intent": "student_count",
    }
    assert parse_data_request("Qual é a maior nota final?") == {
        "intent": "max_column_value",
        "column": "Final_Exam_Score",
    }
    assert parse_data_request("Qual é o maior valor?") == {
        "intent": "max_column_value",
        "needs_clarification": True,
    }
    assert parse_data_request("Qual é o maior valor do propósito de uso de IA?") == {
        "intent": "max_column_value",
        "needs_clarification": True,
        "invalid_column": "AI_Usage_Purpose",
    }
    assert parse_data_request("Mostre os dados do aluno S00042") is None
    assert parse_data_request("A nota foi maior que 80") is None
    assert parse_data_request("Crie um gráfico com IDs dos alunos") is None


def test_data_request_parser_handles_average_statistics():
    assert parse_data_request("Qual é a média da nota final?") == {
        "intent": "average_column_value",
        "column": "Final_Exam_Score",
    }
    assert parse_data_request("Qual é a média?") == {
        "intent": "average_column_value",
        "needs_clarification": True,
    }
    assert parse_data_request("Qual é a média de horas de sono e nota final?") == {
        "intent": "average_column_value",
        "needs_clarification": True,
    }
    assert parse_data_request("Qual é a média do propósito de uso de IA?") == {
        "intent": "average_column_value",
        "needs_clarification": True,
        "invalid_column": "AI_Usage_Purpose",
    }
    assert parse_data_request(
        "Compare média de horas de sono com nota final"
    ) is None
    assert parse_data_request("Histograma da nota final") is None


def test_chat_answers_data_requests_without_using_llm():
    ids_result = asyncio.run(answer_chat(
        "Quais são os IDs dos alunos?",
        {
            "data_intent": {"intent": "student_ids"},
            "data_result": ["S00001", "S00002"],
        },
    ))
    assert ids_result["answer"] == "A base contém 2 alunos. IDs: S00001, S00002."

    max_result = asyncio.run(answer_chat(
        "Qual é a maior nota final?",
        {
            "data_intent": {
                "intent": "max_column_value",
                "column": "Final_Exam_Score",
            },
            "data_result": 98.5,
        },
    ))
    assert max_result["answer"] == "O maior valor de nota final é 98.5."

    no_values_result = asyncio.run(answer_chat(
        "Qual é a maior nota final?",
        {
            "data_intent": {
                "intent": "max_column_value",
                "column": "Final_Exam_Score",
            },
            "data_result": None,
        },
    ))
    assert no_values_result["answer"] == "Não há valores disponíveis para nota final."

    average_result = asyncio.run(answer_chat(
        "Qual é a média da nota final?",
        {
            "data_intent": {
                "intent": "average_column_value",
                "column": "Final_Exam_Score",
            },
            "data_result": 82.345,
        },
    ))
    assert average_result["answer"] == "A média de nota final é 82.34."

    no_average_values_result = asyncio.run(answer_chat(
        "Qual é a média da nota final?",
        {
            "data_intent": {
                "intent": "average_column_value",
                "column": "Final_Exam_Score",
            },
            "data_result": None,
        },
    ))
    assert no_average_values_result["answer"] == (
        "Não há valores disponíveis para calcular a média de nota final."
    )


def test_chat_formats_search_result_without_using_llm():
    context = {
        "search_intent": {"intent": "search", "student_id": "S00042"},
        "search_result": {
            "Student_ID": "S00042",
            "Study_Hours_Per_Day": 4.0,
            "Attendance_Percentage": 85.0,
            "AI_Tools_Usage_Hours": 2.0,
            "AI_Usage_Purpose": "Summary",
            "Sleep_Hours_Per_Night": 7.5,
            "Previous_GPA": 3.2,
            "Final_Exam_Score": 78.0,
        },
    }
    result = asyncio.run(answer_chat("Mostre o aluno S00042", context))
    assert "S00042" in result["answer"]
    assert "GPA anterior: 3.2" in result["answer"]
    assert result["intent"]["intent"] == "search"


def test_unmatched_chat_requests_are_appended_with_categorization_fields(tmp_path):
    log_path = tmp_path / "log" / "error_requests_chat.json"
    logger = ChatRequestLogger(log_path)

    first = logger.log_unmatched(
        "Compare média de horas de sono com nota final",
        {"purpose": None, "score_min": None, "score_max": None},
    )
    second = logger.log_unmatched(
        "Como exportar os dados?",
        {"purpose": "Summary", "score_min": 70, "score_max": None},
    )

    log_data = json.loads(log_path.read_text(encoding="utf-8"))
    assert len(log_data["requests"]) == 2
    assert first["category"] == "unmapped_request"
    assert first["requested_capability"] == "data_analysis"
    assert "Sleep_Hours_Per_Night" in first["mentioned_columns"]
    assert first["review_status"] == "pending"
    assert "get_student_ids" in first["available_functions"]
    assert "get_students_max_column_value" in first["available_functions"]
    assert "get_average_statistics" in first["available_functions"]
    assert second["active_filters"]["purpose"] == "Summary"


def test_generic_chart_and_bar_requests_require_a_supported_column_and_type():
    assert parse_chart_request("Quero criar um gráfico") == {"needs_clarification": True}
    assert parse_chart_request("Gráfico de barras da nota final") == {"needs_clarification": True}
    assert parse_chart_request("Crie um boxplot da nota final") == {
        "needs_clarification": True,
        "unsupported_chart_type": "boxplot",
    }
    assert parse_chart_request("Barras por propósito de IA e nota final") == {
        "chart_type": "bar",
        "x_column": "AI_Usage_Purpose",
        "y_column": "Final_Exam_Score",
    }


def test_chat_reports_missing_provider_configuration(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    result = asyncio.run(answer_chat("Como estão os resultados?", {"students": 5}))
    assert "GEMINI_API_KEY" in result["answer"]


def test_chat_sends_gemini_request_and_extracts_response(monkeypatch):
    class MockClient:
        def __init__(self, timeout):
            assert timeout == 30

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return None

        async def post(self, url, headers, json):
            assert url == (
                "https://gemini.example.test/v1beta/"
                "models/gemini-test:generateContent"
            )
            assert headers == {"x-goog-api-key": "test-key"}
            assert json["generationConfig"]["temperature"] == 0.2
            assert json["system_instruction"]["parts"][0]["text"]
            assert "Como estão os resultados?" in json["contents"][0]["parts"][0]["text"]
            return httpx.Response(
                200,
                request=httpx.Request("POST", url),
                json={
                    "candidates": [{
                        "content": {
                            "parts": [{"text": "Resposta do Gemini."}, {"text": "Conclusao."}]
                        }
                    }]
                },
            )

    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setenv("GEMINI_MODEL", "gemini-test")
    monkeypatch.setenv("GEMINI_API_BASE_URL", "https://gemini.example.test/v1beta")
    monkeypatch.setattr("backend.chat_service.httpx.AsyncClient", MockClient)

    result = asyncio.run(answer_chat("Como estão os resultados?", {"students": 5}))
    assert result["answer"] == "Resposta do Gemini.\nConclusao."


def test_chat_rejects_empty_gemini_response(monkeypatch):
    class MockClient:
        def __init__(self, timeout):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return None

        async def post(self, url, headers, json):
            return httpx.Response(
                200,
                request=httpx.Request("POST", url),
                json={"candidates": []},
            )

    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setattr("backend.chat_service.httpx.AsyncClient", MockClient)

    try:
        asyncio.run(answer_chat("Pergunta", {}))
    except ValueError as error:
        assert "sem texto" in str(error)
    else:
        raise AssertionError("Expected an empty Gemini response to be rejected")
