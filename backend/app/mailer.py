"""Outbound transactional email helper (SMTP TLS) for email verification and password recovery.

Requires owner-supplied SMTP credentials in staging/production:
- SMTP_HOST
- SMTP_PORT (default 587)
- SMTP_USER
- SMTP_PASSWORD
- SMTP_FROM (default no-reply@swapnest.app)
- PUBLIC_WEB_URL (for verification/reset links)
"""

import logging
import os
import smtplib
from email.message import EmailMessage

logger = logging.getLogger("swapnest.mailer")


def smtp_configured() -> bool:
    return bool(os.getenv("SMTP_HOST", "").strip())


def send_email(to_email: str, subject: str, body_text: str) -> bool:
    """Send a plain-text transactional email via SMTP STARTTLS.

    Returns True when delivered to the configured SMTP server, False when SMTP_HOST
    is not configured (honest unconfigured state — never fabricates delivery).
    """
    host = os.getenv("SMTP_HOST", "").strip()
    if not host:
        return False

    port = int(os.getenv("SMTP_PORT", "587"))
    user = os.getenv("SMTP_USER", "").strip()
    password = os.getenv("SMTP_PASSWORD", "")
    sender = os.getenv("SMTP_FROM", "no-reply@swapnest.app").strip()

    msg = EmailMessage()
    msg["From"] = sender
    msg["To"] = to_email
    msg["Subject"] = subject
    msg.set_content(body_text)

    with smtplib.SMTP(host, port, timeout=15) as server:
        server.ehlo()
        if port != 25:
            server.starttls()
            server.ehlo()
        if user and password:
            server.login(user, password)
        server.send_message(msg)
    logger.info("transactional_email_sent", extra={"path": "mailer"})
    return True
