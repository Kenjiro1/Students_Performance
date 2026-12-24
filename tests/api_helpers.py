import httpx

ADMIN_USERNAME = "test-admin"
ADMIN_PASSWORD = "AdminPassphrase2026!"
USER_USERNAME = "test-user"
USER_PASSWORD = "UserPassphrase2026!"


async def api_request(
    app,
    method: str,
    path: str,
    *,
    role: str = "admin",
    authenticate: bool = True,
    **kwargs,
):
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(
        transport=transport,
        base_url="http://testserver",
        follow_redirects=False,
    ) as client:
        if authenticate:
            username, password = (
                (ADMIN_USERNAME, ADMIN_PASSWORD)
                if role == "admin"
                else (USER_USERNAME, USER_PASSWORD)
            )
            login = await client.post(
                "/api/auth/login",
                json={"username": username, "password": password},
            )
            if login.status_code != 200:
                raise AssertionError(f"Test login failed: {login.text}")
            headers = dict(kwargs.pop("headers", {}))
            if method.upper() != "GET":
                headers["X-CSRF-Token"] = login.json()["csrf_token"]
            kwargs["headers"] = headers
        return await client.request(method, path, **kwargs)
