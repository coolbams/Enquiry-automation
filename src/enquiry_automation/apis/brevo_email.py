import logging
import os

import httpx
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)

BREVO_API_URL = "https://api.brevo.com/v3/smtp/email"


def send_email(to_email: str) -> dict:
    """Send an enquiry confirmation email via Brevo REST API or log in console mode."""
    provider = os.getenv("EMAIL_PROVIDER", "brevo").strip().lower()
    sender_name = os.getenv("BREVO_SENDER_NAME", "Northstar").strip() or "Northstar"
    sender_email = os.getenv("BREVO_SENDER_EMAIL", "").strip()

    if provider == "console":
        logger.info(
            "[CONSOLE EMAIL] Would send enquiry confirmation to %s from %s <%s>",
            to_email,
            sender_name,
            sender_email or "noreply@local.test",
        )
        return {"provider": "console", "to": to_email}

    if provider != "brevo":
        raise ValueError(f"Unsupported EMAIL_PROVIDER: {provider}")

    api_key = os.getenv("BREVO_API_KEY", "").strip()
    if not api_key or not sender_email:
        raise ValueError(
            "BREVO_API_KEY and BREVO_SENDER_EMAIL must be set when EMAIL_PROVIDER=brevo"
        )

    payload = {
        "sender": {"name": sender_name, "email": sender_email},
        "to": [{"email": to_email}],
        "subject": "We received your enquiry | Northstar",
        "textContent": (
            "Thanks for contacting Northstar!\n\n"
            "We have received your enquiry and our team will reach out within "
            "one business day."
        ),
        "htmlContent": (
            "<div style=\"font-family:Inter,Arial,sans-serif;color:#30323a;line-height:1.6;\">"
            "<h2 style=\"color:#4d5e8b;margin-bottom:8px;\">We received your enquiry</h2>"
            "<p>Thanks for contacting <strong>Northstar</strong>. "
            "Our team will review your note and get back to you within one business day.</p>"
            "</div>"
        ),
    }

    response = httpx.post(
        BREVO_API_URL,
        headers={
            "api-key": api_key,
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
        json=payload,
        timeout=10.0,
    )

    if response.is_error:
        raise RuntimeError(
            f"Brevo API error ({response.status_code}): {response.text[:300]}"
        )

    return response.json()
