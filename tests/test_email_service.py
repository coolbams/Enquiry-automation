from unittest.mock import MagicMock, patch

import pytest

from enquiry_automation.apis.brevo_email import BREVO_API_URL, send_email


def test_brevo_send_email_success(monkeypatch):
    """Send confirmation email via Brevo REST API with expected headers and payload."""
    monkeypatch.setenv("EMAIL_PROVIDER", "brevo")
    monkeypatch.setenv("BREVO_API_KEY", "xkeysib-test-key")
    monkeypatch.setenv("BREVO_SENDER_EMAIL", "sender@example.com")
    monkeypatch.setenv("BREVO_SENDER_NAME", "Northstar")

    mock_response = MagicMock()
    mock_response.is_error = False
    mock_response.json.return_value = {"messageId": "<abc@brevo>"}

    with patch("enquiry_automation.apis.brevo_email.httpx.post", return_value=mock_response) as mock_post:
        result = send_email("visitor@example.com")

    assert result == {"messageId": "<abc@brevo>"}
    mock_post.assert_called_once()
    args, kwargs = mock_post.call_args
    assert args[0] == BREVO_API_URL
    assert kwargs["headers"]["api-key"] == "xkeysib-test-key"
    assert kwargs["json"]["sender"] == {"name": "Northstar", "email": "sender@example.com"}
    assert kwargs["json"]["to"] == [{"email": "visitor@example.com"}]


def test_brevo_send_email_missing_config(monkeypatch):
    """Raise ValueError when Brevo API key or sender email is missing."""
    monkeypatch.setenv("EMAIL_PROVIDER", "brevo")
    monkeypatch.delenv("BREVO_API_KEY", raising=False)
    monkeypatch.delenv("BREVO_SENDER_EMAIL", raising=False)

    with pytest.raises(ValueError, match="BREVO_API_KEY and BREVO_SENDER_EMAIL"):
        send_email("visitor@example.com")


def test_brevo_send_email_api_error(monkeypatch):
    """Raise RuntimeError when Brevo API responds with an HTTP error status."""
    monkeypatch.setenv("EMAIL_PROVIDER", "brevo")
    monkeypatch.setenv("BREVO_API_KEY", "xkeysib-bad-key")
    monkeypatch.setenv("BREVO_SENDER_EMAIL", "sender@example.com")

    mock_response = MagicMock()
    mock_response.is_error = True
    mock_response.status_code = 401
    mock_response.text = '{"message":"Key not found"}'

    with patch("enquiry_automation.apis.brevo_email.httpx.post", return_value=mock_response):
        with pytest.raises(RuntimeError, match="Brevo API error \\(401\\)"):
            send_email("visitor@example.com")


def test_console_email_provider(monkeypatch):
    """Console mode logs email without calling Brevo HTTP endpoint."""
    monkeypatch.setenv("EMAIL_PROVIDER", "console")
    monkeypatch.delenv("BREVO_API_KEY", raising=False)
    monkeypatch.delenv("BREVO_SENDER_EMAIL", raising=False)

    with patch("enquiry_automation.apis.brevo_email.httpx.post") as mock_post:
        result = send_email("dummy@example.com")

    mock_post.assert_not_called()
    assert result == {"provider": "console", "to": "dummy@example.com"}


def test_unsupported_email_provider(monkeypatch):
    """Raise ValueError for unrecognized EMAIL_PROVIDER values."""
    monkeypatch.setenv("EMAIL_PROVIDER", "unknown")

    with pytest.raises(ValueError, match="Unsupported EMAIL_PROVIDER"):
        send_email("visitor@example.com")
