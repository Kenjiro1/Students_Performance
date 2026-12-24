import pytest

from api_helpers import ADMIN_PASSWORD, ADMIN_USERNAME, USER_PASSWORD, USER_USERNAME
from backend.main import create_app


@pytest.fixture
def test_app(tmp_path, monkeypatch):
    monkeypatch.delenv("INITIAL_ADMIN_USERNAME", raising=False)
    monkeypatch.delenv("INITIAL_ADMIN_PASSWORD", raising=False)
    application = create_app(tmp_path / "students-test.sqlite3")
    application.state.auth_service.create_user(
        ADMIN_USERNAME, ADMIN_PASSWORD, "admin"
    )
    application.state.auth_service.create_user(
        USER_USERNAME, USER_PASSWORD, "user"
    )
    return application
