from unittest.mock import patch
from enquiry_automation.database.models import Enquiry, EnquiryLog


def test_read_root(client, monkeypatch, tmp_path):
    """Test that the root URL serves the built React SPA HTML."""
    (tmp_path / "index.html").write_text(
        "<!doctype html><html><head><title>Northstar | Enquiry Automation</title></head>"
        "<body><div id=\"root\"></div></body></html>",
        encoding="utf-8",
    )
    monkeypatch.setattr("enquiry_automation.main.FRONTEND_DIST", tmp_path)

    response = client.get("/")
    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert "Northstar" in response.text
    assert 'id="root"' in response.text


def test_login_and_admin_spa_routes(client, monkeypatch, tmp_path):
    """Test /login serves SPA and unauthenticated /admin redirects to /login."""
    (tmp_path / "index.html").write_text(
        "<!doctype html><html><body><div id=\"root\"></div></body></html>",
        encoding="utf-8",
    )
    monkeypatch.setattr("enquiry_automation.main.FRONTEND_DIST", tmp_path)

    login_res = client.get("/login")
    assert login_res.status_code == 200
    assert "text/html" in login_res.headers["content-type"]

    admin_res = client.get("/admin", follow_redirects=False)
    assert admin_res.status_code == 303
    assert admin_res.headers["location"] == "/login"


def test_missing_frontend_build_returns_503(client, monkeypatch, tmp_path):
    """Test that missing frontend/dist/index.html returns 503 cleanly."""
    monkeypatch.setattr("enquiry_automation.main.FRONTEND_DIST", tmp_path)

    response = client.get("/")
    assert response.status_code == 503


def test_successful_enquiry(client, db_session):
    """Test standard submission: saves to DB, logs receipt and email_sent, and sends email."""
    with patch("enquiry_automation.main.send_email") as mock_send_email:
        payload = {
            "name": "Alice Morgan",
            "email": "alice@example.com",
            "message": "Interested in learning more about your services.",
        }

        response = client.post("/enquiries", json=payload)

        assert response.status_code == 200
        assert response.json() == {"message": "Enquiry received successfully"}

        # Verify saved in the enquiries table
        saved = db_session.query(Enquiry).filter_by(email="alice@example.com").first()
        assert saved is not None
        assert saved.name == "Alice Morgan"
        assert saved.message == "Interested in learning more about your services."

        # Verify confirmation email was dispatched
        mock_send_email.assert_called_once_with("alice@example.com")

        # Verify audit logs in enquiry_logs
        logs = db_session.query(EnquiryLog).filter_by(enquiry_id=saved.id).all()
        assert len(logs) == 2
        statuses = [l.status for l in logs]
        assert "received" in statuses
        assert "email_sent" in statuses

        sent_log = [l for l in logs if l.status == "email_sent"][0]
        assert sent_log.sent_confirmation_email is True
        assert sent_log.is_human is True


def test_honeypot_drops_bot(client, db_session):
    """Test honeypot: if 'website' is filled, do not save enquiry, but log bot_blocked."""
    with patch("enquiry_automation.main.send_email") as mock_send_email:
        bot_payload = {
            "name": "Spam Bot",
            "email": "spammer@botnet.com",
            "message": "Cheap pharmaceutical deals!",
            "website": "https://spam-link.example.com",
        }

        response = client.post("/enquiries", json=bot_payload)

        assert response.status_code == 200
        assert response.json() == {"message": "Enquiry received successfully"}

        # Verify NOTHING was saved to the enquiries table
        assert db_session.query(Enquiry).count() == 0

        # Verify NO email was sent
        mock_send_email.assert_not_called()

        # Verify bot attempt was logged in enquiry_logs
        bot_log = db_session.query(EnquiryLog).filter_by(status="bot_blocked").first()
        assert bot_log is not None
        assert bot_log.is_human is False
        assert bot_log.enquiry_id is None


def test_cooldown_skips_second_email(client, db_session):
    """Test cooldown: repeated submissions within 5 mins save to DB and log cooldown_skipped."""
    with patch("enquiry_automation.main.send_email") as mock_send_email:
        payload1 = {
            "name": "Bob Smith",
            "email": "bob@example.com",
            "message": "First message from Bob.",
        }
        payload2 = {
            "name": "Bob Smith",
            "email": "bob@example.com",
            "message": "Second message shortly after from Bob.",
        }

        # 1st Submission: should save to DB AND send email
        res1 = client.post("/enquiries", json=payload1)
        assert res1.status_code == 200
        assert mock_send_email.call_count == 1

        # 2nd Submission immediately after: should save to DB BUT skip email
        res2 = client.post("/enquiries", json=payload2)
        assert res2.status_code == 200
        assert mock_send_email.call_count == 1  # Still 1! Not called again.

        # Verify BOTH enquiries were saved to the database
        bobs_messages = db_session.query(Enquiry).filter_by(email="bob@example.com").all()
        assert len(bobs_messages) == 2

        # Verify cooldown_skipped was logged for the second message
        cooldown_log = (
            db_session.query(EnquiryLog)
            .filter_by(enquiry_id=bobs_messages[1].id, status="cooldown_skipped")
            .first()
        )
        assert cooldown_log is not None
        assert cooldown_log.sent_confirmation_email is False


def test_failed_email_logs_error(client, db_session):
    """Test that if Resend fails, the failure and error message are recorded in enquiry_logs."""
    with patch("enquiry_automation.main.send_email", side_effect=Exception("Resend API rate limit exceeded")):
        payload = {
            "name": "Charlie",
            "email": "charlie@example.com",
            "message": "Hello there!",
        }

        response = client.post("/enquiries", json=payload)
        assert response.status_code == 200

        saved = db_session.query(Enquiry).filter_by(email="charlie@example.com").first()
        assert saved is not None

        failed_log = (
            db_session.query(EnquiryLog)
            .filter_by(enquiry_id=saved.id, status="email_failed")
            .first()
        )
        assert failed_log is not None
        assert failed_log.sent_confirmation_email is False
        assert "Resend API rate limit exceeded" in failed_log.error_message


def test_validation_error_on_missing_fields(client):
    """Test validation: missing required fields returns 422 Unprocessable Entity."""
    response = client.post("/enquiries", json={"name": "Incomplete"})
    assert response.status_code == 422


def test_validation_rejects_invalid_email_blank_and_oversized_fields(client):
    """Test validation: invalid email, whitespace-only, or oversized fields return 422."""
    bad_email = client.post(
        "/enquiries",
        json={"name": "Alice", "email": "not-an-email", "message": "Hello"},
    )
    assert bad_email.status_code == 422

    blank_name = client.post(
        "/enquiries",
        json={"name": "   ", "email": "alice@example.com", "message": "Hello"},
    )
    assert blank_name.status_code == 422

    blank_message = client.post(
        "/enquiries",
        json={"name": "Alice", "email": "alice@example.com", "message": "   "},
    )
    assert blank_message.status_code == 422

    oversized_message = client.post(
        "/enquiries",
        json={"name": "Alice", "email": "alice@example.com", "message": "a" * 501},
    )
    assert oversized_message.status_code == 422


def test_email_is_trimmed_and_lowercased(client, db_session):
    """Test email normalization trims whitespace and lowercases before saving/sending."""
    with patch("enquiry_automation.main.send_email") as mock_send_email:
        response = client.post(
            "/enquiries",
            json={
                "name": "  Alice Morgan  ",
                "email": "  Alice@Example.com  ",
                "message": "  Hello there!  ",
            },
        )
        assert response.status_code == 200
        mock_send_email.assert_called_once_with("alice@example.com")

    saved = db_session.query(Enquiry).filter_by(email="alice@example.com").first()
    assert saved is not None
    assert saved.name == "Alice Morgan"
    assert saved.message == "Hello there!"


def test_cooldown_is_case_insensitive_including_legacy_rows(client, db_session):
    """Cooldown matches regardless of email casing, including older mixed-case rows."""
    legacy = Enquiry(name="Bob", email="Bob@Example.COM", message="Earlier enquiry")
    db_session.add(legacy)
    db_session.commit()

    with patch("enquiry_automation.main.send_email") as mock_send_email:
        res_legacy = client.post(
            "/enquiries",
            json={"name": "Bob", "email": "bob@example.com", "message": "Follow-up"},
        )
        assert res_legacy.status_code == 200
        mock_send_email.assert_not_called()

        res_first = client.post(
            "/enquiries",
            json={"name": "Cara", "email": "case@example.com", "message": "First"},
        )
        assert res_first.status_code == 200
        res_second = client.post(
            "/enquiries",
            json={"name": "Cara", "email": "CASE@EXAMPLE.COM", "message": "Second"},
        )
        assert res_second.status_code == 200
        mock_send_email.assert_called_once_with("case@example.com")

    skipped_logs = (
        db_session.query(EnquiryLog).filter_by(status="cooldown_skipped").all()
    )
    assert len(skipped_logs) == 2


def test_enquiry_rate_limit(client):
    """Test that exceeding 5 enquiries per minute from one IP returns 429."""
    with patch("enquiry_automation.main.send_email"):
        for idx in range(5):
            res = client.post(
                "/enquiries",
                json={
                    "name": f"User {idx}",
                    "email": f"user{idx}@example.com",
                    "message": "Hello!",
                },
            )
            assert res.status_code == 200

        blocked = client.post(
            "/enquiries",
            json={
                "name": "User 5",
                "email": "user5@example.com",
                "message": "Too fast!",
            },
        )
        assert blocked.status_code == 429
        assert "Retry-After" in blocked.headers
