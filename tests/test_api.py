import asyncio
import json

import httpx

from backend.chat_request_logger import ChatRequestLogger
from backend.main import app, data_service


async def request(method, path, **kwargs):
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        return await client.request(method, path, **kwargs)


def test_dashboard_page_and_health_endpoint():
    page = asyncio.run(request("GET", "/"))
    assert page.status_code == 200
    assert "Desempenho dos estudantes" in page.text
    health = asyncio.run(request("GET", "/api/health"))
    assert health.json() == {"status": "ok"}


def test_dataset_endpoints_return_filtered_dashboard_data():
    summary = asyncio.run(request("GET", "/api/summary", params={"score_min": 80})).json()
    assert summary["students"] > 0
    assert summary["final_score"] >= 80

    chart = asyncio.run(request(
        "GET",
        "/api/scatter",
        params={"x_column": "Study_Hours_Per_Day", "y_column": "Final_Exam_Score"},
    )).json()
    assert len(chart["x"]) == len(chart["y"]) == len(chart["ids"])
    assert len(chart["ids"]) > 0

    table = asyncio.run(request("GET", "/api/table", params={"limit": 4})).json()["rows"]
    assert len(table) == 4


def test_invalid_chart_column_and_ambiguous_chat_request_are_reported():
    invalid_chart = asyncio.run(request(
        "GET",
        "/api/histogram",
        params={"column": "Student_ID"},
    ))
    assert invalid_chart.status_code == 422

    chat = asyncio.run(request("POST", "/api/chat", json={"message": "Quero um gráfico"}))
    assert chat.status_code == 200
    assert chat.json()["intent"]["needs_clarification"] is True
    assert "colunas" in chat.json()["answer"]


def test_valid_chart_request_returns_plot_instructions(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    chat = asyncio.run(request(
        "POST",
        "/api/chat",
        json={"message": "Crie um gráfico de dispersão entre horas de estudo e nota final"},
    ))
    assert chat.status_code == 200
    assert chat.json()["intent"] == {
        "chart_type": "scatter",
        "x_column": "Study_Hours_Per_Day",
        "y_column": "Final_Exam_Score",
    }


def test_student_search_endpoint_and_chat_flow():
    search = asyncio.run(request("GET", "/api/students/S00001"))
    assert search.status_code == 200
    assert search.json()["student"]["Student_ID"] == "S00001"

    missing = asyncio.run(request("GET", "/api/students/S99999"))
    assert missing.status_code == 404

    chat_missing_id = asyncio.run(request(
        "POST",
        "/api/chat",
        json={"message": "Busque os dados de um aluno"},
    ))
    assert chat_missing_id.status_code == 200
    assert chat_missing_id.json()["intent"]["needs_clarification"] is True

    chat_with_id = asyncio.run(request(
        "POST",
        "/api/chat",
        json={"message": "Mostre os dados do aluno S00001"},
    ))
    assert chat_with_id.status_code == 200
    assert "S00001" in chat_with_id.json()["answer"]


def test_chat_uses_student_ids_and_max_value_functions(monkeypatch, tmp_path):
    log_path = tmp_path / "log" / "error_requests_chat.json"
    monkeypatch.setattr("backend.main.chat_request_logger", ChatRequestLogger(log_path))
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)

    ids_response = asyncio.run(request(
        "POST",
        "/api/chat",
        json={"message": "Quais são os IDs dos alunos?"},
    ))
    assert ids_response.status_code == 200
    assert "primeiros 20 IDs" in ids_response.json()["answer"]
    assert "S00001" in ids_response.json()["answer"]
    displayed_ids = ids_response.json()["answer"].split(": ", 1)[1].rstrip(".")
    assert len(displayed_ids.split(", ")) == 20

    count_response = asyncio.run(request(
        "POST",
        "/api/chat",
        json={"message": "Quantos estudantes existem?"},
    ))
    assert count_response.status_code == 200
    assert f"{len(data_service.get_student_ids())} alunos" in count_response.json()["answer"]

    score_min = 80
    expected_max = data_service.get_students_max_column_value(
        "Final_Exam_Score", score_min=score_min
    )
    assert expected_max is not None
    max_response = asyncio.run(request(
        "POST",
        "/api/chat",
        json={
            "message": "Qual é a maior nota final?",
            "score_min": score_min,
        },
    ))
    assert max_response.status_code == 200
    assert max_response.json()["answer"] == (
        f"O maior valor de nota final é {expected_max:g}."
    )

    clarification_response = asyncio.run(request(
        "POST",
        "/api/chat",
        json={"message": "Qual é o maior valor?"},
    ))
    assert clarification_response.status_code == 200
    assert "Informe uma coluna numérica" in clarification_response.json()["answer"]

    invalid_column_response = asyncio.run(request(
        "POST",
        "/api/chat",
        json={"message": "Qual é o maior valor do propósito de uso de IA?"},
    ))
    assert invalid_column_response.status_code == 200
    assert "não é uma coluna numérica" in invalid_column_response.json()["answer"]
    assert not log_path.exists()


def test_chat_uses_average_statistics_function(monkeypatch, tmp_path):
    log_path = tmp_path / "log" / "error_requests_chat.json"
    monkeypatch.setattr("backend.main.chat_request_logger", ChatRequestLogger(log_path))
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)

    score_min = 80
    expected_average = data_service.get_average_statistics(
        "Final_Exam_Score", score_min=score_min
    )
    assert expected_average is not None
    response = asyncio.run(request(
        "POST",
        "/api/chat",
        json={
            "message": "Qual é a média da nota final?",
            "score_min": score_min,
        },
    ))

    assert response.status_code == 200
    assert response.json()["intent"] == {
        "intent": "average_column_value",
        "column": "Final_Exam_Score",
    }
    assert response.json()["answer"] == (
        f"A média de nota final é {expected_average:.2f}."
    )

    clarification_response = asyncio.run(request(
        "POST",
        "/api/chat",
        json={"message": "Qual é a média?"},
    ))
    assert clarification_response.status_code == 200
    assert clarification_response.json()["intent"]["needs_clarification"] is True
    assert "Informe uma coluna numérica" in clarification_response.json()["answer"]

    invalid_column_response = asyncio.run(request(
        "POST",
        "/api/chat",
        json={"message": "Qual é a média do propósito de uso de IA?"},
    ))
    assert invalid_column_response.status_code == 200
    assert "não é uma coluna numérica" in invalid_column_response.json()["answer"]
    assert not log_path.exists()


def test_chat_logs_requests_without_a_supported_function(monkeypatch, tmp_path):
    log_path = tmp_path / "log" / "error_requests_chat.json"
    monkeypatch.setattr("backend.main.chat_request_logger", ChatRequestLogger(log_path))
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)

    response = asyncio.run(request(
        "POST",
        "/api/chat",
        json={"message": "Compare média de horas de sono com nota final"},
    ))

    assert response.status_code == 200
    log_data = json.loads(log_path.read_text(encoding="utf-8"))
    assert len(log_data["requests"]) == 1
    record = log_data["requests"][0]
    assert record["message"] == "Compare média de horas de sono com nota final"
    assert record["requested_capability"] == "data_analysis"
    assert "Sleep_Hours_Per_Night" in record["mentioned_columns"]


def test_chat_logs_unsupported_chart_types(monkeypatch, tmp_path):
    log_path = tmp_path / "log" / "error_requests_chat.json"
    monkeypatch.setattr("backend.main.chat_request_logger", ChatRequestLogger(log_path))
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)

    response = asyncio.run(request(
        "POST",
        "/api/chat",
        json={"message": "Crie um boxplot da nota final"},
    ))

    assert response.status_code == 200
    records = json.loads(log_path.read_text(encoding="utf-8"))["requests"]
    assert records[0]["requested_capability"] == "chart_request"
    assert records[0]["detected_chart_type"] == "boxplot"
