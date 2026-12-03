from unittest.mock import patch

import pytest

from enquiry_automation.main import (
    _validate_production_config,
    create_session_token,
    verify_session_token,
)


def test_admin_auth_required(client):
    """Test that admin endpoints reject unauthenticated or wrong credentials with 401."""
    # 1. No credentials provided
    response = client.get("/api/admin/stats")
    assert response.status_code == 401
    assert "WWW-Authenticate" in response.headers

    # 2. Invalid password
    bad_auth = client.get("/api/admin/stats", auth=("admin", "wrongpassword"))
    assert bad_auth.status_code == 401

    # 3. Valid credentials
    good_auth = client.get("/api/admin/stats", auth=("admin", "admin123"))
    assert good_auth.status_code == 200


def test_admin_stats(client):
    """Test that admin stats correctly aggregate enquiries, emails, and blocked bots."""
    with patch("enquiry_automation.main.send_email"):
        # Submit 1 legitimate human enquiry
        client.post(
            "/enquiries",
            json={
                "name": "Jane Doe",
                "email": "jane@example.com",
                "message": "Hello from Jane!",
            },
        )

        # Submit 1 spam bot (honeypot filled)
        client.post(
            "/enquiries",
            json={
                "name": "Spam Bot",
                "email": "bot@spam.com",
                "message": "Buy cheap watches",
                "website": "http://spamsite.com",
            },
        )

    # Fetch stats as admin
    response = client.get("/api/admin/stats", auth=("admin", "admin123"))
    assert response.status_code == 200
    data = response.json()

    assert data["total_enquiries"] == 1
    assert data["emails_sent"] == 1
    assert data["emails_failed"] == 0
    assert data["bots_blocked"] == 1


def test_admin_enquiries_list(client):
    """Test fetching enquiries list includes customer info and nested audit logs."""
    with patch("enquiry_automation.main.send_email"):
        client.post(
            "/enquiries",
            json={
                "name": "Alex Morgan",
                "email": "alex@example.com",
                "message": "I'd like to schedule a demo.",
            },
        )

    response = client.get("/api/admin/enquiries", auth=("admin", "admin123"))
    assert response.status_code == 200
    data = response.json()

    assert len(data) == 1
    enquiry = data[0]
    assert enquiry["name"] == "Alex Morgan"
    assert enquiry["email"] == "alex@example.com"
    assert enquiry["message"] == "I'd like to schedule a demo."
    assert enquiry["received_at"].endswith(("Z", "+00:00"))

    # Verify audit logs are nested inside the enquiry
    assert len(enquiry["logs"]) == 2
    assert enquiry["logs"][0]["created_at"].endswith(("Z", "+00:00"))
    log_statuses = [log["status"] for log in enquiry["logs"]]
    assert "received" in log_statuses
    assert "email_sent" in log_statuses


def test_admin_bots_list(client):
    """Test fetching bot logs returns only blocked bot attempts."""
    with patch("enquiry_automation.main.send_email"):
        # Human enquiry
        client.post(
            "/enquiries",
            json={"name": "Human", "email": "human@example.com", "message": "Hi"},
        )
        # Bot attempt
        client.post(
            "/enquiries",
            json={
                "name": "Bot",
                "email": "bot@bad.com",
                "message": "Spam",
                "website": "http://bad.com",
            },
        )

    response = client.get("/api/admin/bots", auth=("admin", "admin123"))
    assert response.status_code == 200
    data = response.json()

    assert len(data) == 1
    bot_log = data[0]
    assert bot_log["status"] == "bot_blocked"
    assert bot_log["is_human"] is False


def test_session_token_valid_tampered_and_expired():
    """Verify session tokens validate signature and server-side expiry."""
    token = create_session_token("admin")
    assert verify_session_token(token) == "admin"

    # Tampered signature
    tampered = token[:-1] + ("0" if token[-1] != "0" else "1")
    assert verify_session_token(tampered) is None

    # Expired token
    expired = create_session_token("admin", ttl_seconds=-1)
    assert verify_session_token(expired) is None


def test_cookie_login_access_and_logout(client):
    """Test cookie-based login, authenticated API access, and logout."""
    bad = client.post(
        "/api/admin/login", json={"username": "admin", "password": "wrong"}
    )
    assert bad.status_code == 401

    login_res = client.post(
        "/api/admin/login", json={"username": "admin", "password": "admin123"}
    )
    assert login_res.status_code == 200
    assert "admin_session" in client.cookies

    stats_res = client.get("/api/admin/stats")
    assert stats_res.status_code == 200

    logout_res = client.post("/api/admin/logout")
    assert logout_res.status_code == 200

    after_logout = client.get("/api/admin/stats")
    assert after_logout.status_code == 401


def test_cookie_secure_flag_set_over_https(client):
    """Ensure Secure cookie attribute is enabled when behind HTTPS."""
    http_res = client.post(
        "/api/admin/login", json={"username": "admin", "password": "admin123"}
    )
    assert "secure" not in http_res.headers.get("set-cookie", "").lower()

    https_res = client.post(
        "/api/admin/login",
        json={"username": "admin", "password": "admin123"},
        headers={"x-forwarded-proto": "https"},
    )
    assert "secure" in https_res.headers.get("set-cookie", "").lower()


def test_production_config_rejects_default_secrets():
    """Production mode refuses missing or placeholder credentials/secrets."""
    with pytest.raises(RuntimeError, match="ADMIN_PASSWORD"):
        _validate_production_config("production", "admin123", "strong-random-secret")

    with pytest.raises(RuntimeError, match="SECRET_KEY"):
        _validate_production_config("production", "strong-password", "")

    # Strong production config succeeds
    _validate_production_config("production", "strong-password", "strong-random-secret")
    # Development allows defaults
    _validate_production_config("development", "", "")


def test_admin_login_rate_limit(client):
    """Test that exceeding 5 login attempts per minute from one IP returns 429."""
    for _ in range(5):
        res = client.post(
            "/api/admin/login", json={"username": "admin", "password": "wrong"}
        )
        assert res.status_code == 401

    blocked = client.post(
        "/api/admin/login", json={"username": "admin", "password": "wrong"}
    )
    assert blocked.status_code == 429
    assert "Retry-After" in blocked.headers


def test_admin_pagination_bounds(client):
    """Admin list endpoints enforce skip >= 0 and 1 <= limit <= 200."""
    for endpoint in ("/api/admin/enquiries", "/api/admin/bots"):
        assert client.get(f"{endpoint}?limit=201", auth=("admin", "admin123")).status_code == 422
        assert client.get(f"{endpoint}?limit=0", auth=("admin", "admin123")).status_code == 422
        assert client.get(f"{endpoint}?skip=-1", auth=("admin", "admin123")).status_code == 422
        assert client.get(f"{endpoint}?skip=0&limit=10", auth=("admin", "admin123")).status_code == 200


def test_admin_session_endpoint_and_logout_headers(client):
    """Session probe checks cookies only (not Basic auth) and logout clears with epoch expiry."""
    unauth = client.get("/api/admin/session", auth=("admin", "admin123"))
    assert unauth.status_code == 200
    assert unauth.json() == {"authenticated": False}
    assert unauth.headers.get("cache-control") == "no-store"

    login_res = client.post(
        "/api/admin/login", json={"username": "admin", "password": "admin123"}
    )
    assert login_res.status_code == 200

    authed = client.get("/api/admin/session")
    assert authed.status_code == 200
    assert authed.json() == {"authenticated": True}

    logout_res = client.post("/api/admin/logout")
    assert logout_res.status_code == 200
    assert logout_res.headers.get("cache-control") == "no-store"
    set_cookie = logout_res.headers.get("set-cookie", "")
    assert "max-age=0" in set_cookie.lower()
    assert "thu, 01 jan 1970 00:00:00 gmt" in set_cookie.lower()

    after = client.get("/api/admin/session")
    assert after.status_code == 200
    assert after.json() == {"authenticated": False}
