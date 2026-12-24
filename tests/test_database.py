import json

from backend.database import AppDatabase
from backend.main import create_app


def test_legacy_log_migration_is_idempotent_and_preserves_json(tmp_path):
    legacy_file = tmp_path / "error_requests_chat.json"
    request = {
        "request_id": "test-request-1",
        "received_at": "2026-12-20T12:00:00+00:00",
        "message": "Pergunta original",
        "category": "unmapped_request",
        "requested_capability": "data_analysis",
        "review_status": "pending",
        "active_filters": {"purpose": None, "score_min": None, "score_max": None},
    }
    legacy_file.write_text(
        json.dumps({"requests": [request]}),
        encoding="utf-8",
    )
    database_path = tmp_path / "app.sqlite3"
    database = AppDatabase(database_path, legacy_file)
    database.initialize()
    database.initialize()

    logs = database.list_logs()
    assert len(logs) == 1
    assert logs[0]["json"]["message"] == "Pergunta original"
    assert logs[0]["status"] == "pending"


def test_admin_credentials_from_environment_are_applied_on_every_start(
    tmp_path, monkeypatch
):
    database_path = tmp_path / "bootstrap.sqlite3"
    monkeypatch.setenv("INITIAL_ADMIN_USERNAME", "first-admin")
    monkeypatch.setenv("INITIAL_ADMIN_PASSWORD", "FirstAdminPassword2026!")

    first = create_app(database_path)
    assert first.state.database.get_user("first-admin")["role"] == "admin"
    assert first.state.auth_service.authenticate(
        "first-admin", "FirstAdminPassword2026!"
    )

    monkeypatch.setenv("INITIAL_ADMIN_PASSWORD", "ChangedBootstrapPassword2026!")
    restarted = create_app(database_path)
    assert restarted.state.database.get_user("first-admin")["role"] == "admin"
    assert len(restarted.state.database.list_users()) == 1
    assert restarted.state.auth_service.authenticate(
        "first-admin", "FirstAdminPassword2026!"
    ) is None
    assert restarted.state.auth_service.authenticate(
        "first-admin", "ChangedBootstrapPassword2026!"
    )


def test_environment_credentials_update_an_existing_admin(tmp_path, monkeypatch):
    database_path = tmp_path / "existing-admin.sqlite3"
    monkeypatch.delenv("INITIAL_ADMIN_USERNAME", raising=False)
    monkeypatch.delenv("INITIAL_ADMIN_PASSWORD", raising=False)
    application = create_app(database_path)
    user_id = application.state.auth_service.create_user(
        "admin", "PreviousAdminPassword2026!", "admin"
    )

    monkeypatch.setenv("INITIAL_ADMIN_USERNAME", "admin")
    monkeypatch.setenv("INITIAL_ADMIN_PASSWORD", "ConfiguredAdminPassword2026!")
    restarted = create_app(database_path)

    assert restarted.state.database.get_user("admin")["id"] == user_id
    assert restarted.state.auth_service.authenticate(
        "admin", "PreviousAdminPassword2026!"
    ) is None
    assert restarted.state.auth_service.authenticate(
        "admin", "ConfiguredAdminPassword2026!"
    )
