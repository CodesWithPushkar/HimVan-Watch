"""Telegram, email, and webhook alert notification adapters (demo-safe log fallback)."""
from __future__ import annotations

import smtplib
from email.message import EmailMessage
from typing import Any

import httpx
from sqlalchemy.orm import Session

from backend.app.core.config import get_settings
from backend.app.models.tables import NotificationLog


def dispatch_notification(
    db: Session,
    channel: str,
    message: str,
    recipient: str | None = None,
    alert_id: int | None = None,
    language: str = "en",
    meta: dict[str, Any] | None = None,
) -> NotificationLog:
    settings = get_settings()
    delivered_externally = False

    if channel == "telegram" and settings.telegram_bot_token and recipient and not recipient.startswith("demo_"):
        try:
            url = f"https://api.telegram.org/bot{settings.telegram_bot_token}/sendMessage"
            payload: dict[str, Any] = {"chat_id": recipient, "text": message}
            if alert_id is not None:
                payload["reply_markup"] = {
                    "inline_keyboard": [
                        [
                            {"text": "✅ True", "callback_data": f"verify_true:{alert_id}"},
                            {"text": "❌ False", "callback_data": f"verify_false:{alert_id}"},
                            {"text": "👤 Assign", "callback_data": f"assign:{alert_id}"},
                        ]
                    ]
                }
            r = httpx.post(url, json=payload, timeout=10.0)
            delivered_externally = r.status_code == 200
        except Exception:
            delivered_externally = False
    elif channel == "email" and settings.smtp_host and recipient and "@" in recipient and not recipient.endswith("@demo"):
        try:
            msg = EmailMessage()
            msg["Subject"] = "HimVan Watch Alert / Brief"
            msg["From"] = settings.smtp_from
            msg["To"] = recipient
            msg.set_content(message)
            with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=10) as srv:
                if settings.smtp_user and settings.smtp_pass:
                    srv.starttls()
                    srv.login(settings.smtp_user, settings.smtp_pass)
                srv.send_message(msg)
            delivered_externally = True
        except Exception:
            delivered_externally = False

    entry = NotificationLog(
        channel=channel,
        recipient=recipient,
        alert_id=alert_id,
        language=language,
        message=message,
        meta={**(meta or {}), "external_delivered": delivered_externally},
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return entry
