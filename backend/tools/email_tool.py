"""Email : préparation (HITL) puis envoi SMTP réel après confirmation."""

from __future__ import annotations

import smtplib
from email.message import EmailMessage
from typing import Any

from config import settings
from tools.mocks import mock_send_email


def execute_send_email(to: str, subject: str, body: str) -> dict[str, Any]:
    if settings.demo_offline:
        return mock_send_email(to, subject, body)

    if not settings.smtp_user or not settings.smtp_password:
        return {"ok": False, "error": "SMTP_USER / SMTP_PASSWORD manquants"}

    message = EmailMessage()
    message["From"] = settings.smtp_from or settings.smtp_user
    message["To"] = to
    message["Subject"] = subject
    message.set_content(body)

    try:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=settings.http_timeout_seconds) as smtp:
            smtp.starttls()
            smtp.login(settings.smtp_user, settings.smtp_password)
            smtp.send_message(message)
    except (smtplib.SMTPException, OSError, TimeoutError) as exc:
        return {"ok": False, "error": f"échec SMTP: {exc}"}

    return {"ok": True, "to": to, "subject": subject}
