import asyncio

import httpx

from api_helpers import api_request
from backend.auth_service import verify_password
from backend.main import create_app


def test_login_sets_http_only_cookie_and_mutations_require_csrf(test_app):
    async def exercise():
        transport = httpx.ASGITransport(app=test_app)
        async with httpx.AsyncClient(
            transport=transport,
            base_url="http://testserver",
        ) as client:
            login = await client.post("/api/auth/login", json={
                "username": "test-admin",
                "password": "AdminPassphrase2026!",
            })
            assert login.status_code == 200
            assert "httponly" in login.headers["set-cookie"].casefold()
            assert login.json()["csrf_token"]

            session = await client.get("/api/auth/me")
            assert session.status_code == 200
            assert session.json()["user"]["role"] == "admin"

            without_csrf = await client.post(
                "/api/admin/categories",
                json={"name": "Sem token"},
            )
            assert without_csrf.status_code == 403

            logout = await client.post(
                "/api/auth/logout",
                headers={"X-CSRF-Token": login.json()["csrf_token"]},
            )
            assert logout.status_code == 200
            expired = await client.get("/api/auth/me")
            assert expired.status_code == 401

    asyncio.run(exercise())


def test_user_and_admin_routes_enforce_roles(test_app):
    no_session = asyncio.run(api_request(
        test_app, "GET", "/api/admin/logs", authenticate=False
    ))
    assert no_session.status_code == 401

    user_admin_api = asyncio.run(api_request(
        test_app, "GET", "/api/admin/logs", role="user"
    ))
    assert user_admin_api.status_code == 403

    user_dashboard = asyncio.run(api_request(
        test_app, "GET", "/analytics", role="user"
    ))
    assert user_dashboard.status_code == 200

    user_admin_page = asyncio.run(api_request(
        test_app, "GET", "/admin", role="user"
    ))
    assert user_admin_page.status_code == 303
    assert user_admin_page.headers["location"] == "/analytics"

    admin_page = asyncio.run(api_request(test_app, "GET", "/admin"))
    assert admin_page.status_code == 200
    assert "Revisão de solicitações" in admin_page.text


def test_admin_can_tag_and_move_logs_and_data_persists(test_app, tmp_path):
    database = test_app.state.database
    initial = database.log_summary()
    assert initial["total"] == 2
    assert initial["unmapped_request"] == 2
    assert sum(initial["by_capability"].values()) == 2

    categories = asyncio.run(api_request(test_app, "POST", "/api/admin/categories", json={
        "name": "Revisar intenção",
    }))
    assert categories.status_code == 201
    category_id = categories.json()["id"]

    logs = asyncio.run(api_request(test_app, "GET", "/api/admin/logs")).json()["logs"]
    record = logs[0]
    request_id = record["request_id"]
    assert isinstance(record["days_ago"], int)
    assert record["days_ago"] >= 0
    assert record["json"]["request_id"] == request_id

    tagged = asyncio.run(api_request(
        test_app,
        "PATCH",
        f"/api/admin/logs/{request_id}/tag",
        json={"category_id": category_id},
    ))
    assert tagged.status_code == 200
    status = asyncio.run(api_request(
        test_app,
        "PATCH",
        f"/api/admin/logs/{request_id}/status",
        json={"status": "in_progress"},
    ))
    assert status.status_code == 200

    refreshed = asyncio.run(api_request(test_app, "GET", "/api/admin/logs")).json()["logs"]
    changed = next(log for log in refreshed if log["request_id"] == request_id)
    assert changed["tag"] == "Revisar intenção"
    assert changed["status"] == "in_progress"
    assert changed["json"]["review_status"] == "in_progress"
    assert changed["json"]["admin_tag"] == "Revisar intenção"
    assert database.log_summary()["tagged"] == 1

    reopened_app = create_app(tmp_path / "students-test.sqlite3")
    reopened = asyncio.run(api_request(
        reopened_app, "GET", "/api/admin/logs"
    )).json()["logs"]
    persisted = next(log for log in reopened if log["request_id"] == request_id)
    assert persisted["status"] == "in_progress"
    assert persisted["tag"] == "Revisar intenção"
    assert len(reopened) == 2


def test_admin_can_manage_accounts_and_cannot_remove_last_admin(test_app):
    created = asyncio.run(api_request(test_app, "POST", "/api/admin/users", json={
        "username": "reviewer",
        "password": "ReviewerPassword2026!",
        "role": "user",
    }))
    assert created.status_code == 201
    user_id = created.json()["id"]

    promoted = asyncio.run(api_request(
        test_app,
        "PATCH",
        f"/api/admin/users/{user_id}/role",
        json={"role": "admin"},
    ))
    assert promoted.status_code == 200

    reset = asyncio.run(api_request(
        test_app,
        "POST",
        f"/api/admin/users/{user_id}/password",
        json={"password": "ResetReviewerPass2026!"},
    ))
    assert reset.status_code == 200
    reviewer = test_app.state.database.get_user("reviewer")
    assert verify_password("ResetReviewerPass2026!", reviewer["password_hash"])

    disabled = asyncio.run(api_request(
        test_app,
        "PATCH",
        f"/api/admin/users/{user_id}/active",
        json={"is_active": False},
    ))
    assert disabled.status_code == 200

    invalid_last_admin = asyncio.run(api_request(
        test_app,
        "PATCH",
        f"/api/admin/users/{test_app.state.database.get_user('test-admin')['id']}/role",
        json={"role": "user"},
    ))
    assert invalid_last_admin.status_code == 409

    weak_password = asyncio.run(api_request(
        test_app,
        "POST",
        f"/api/admin/users/{test_app.state.database.get_user('test-admin')['id']}/password",
        json={"password": "short"},
    ))
    assert weak_password.status_code == 422
