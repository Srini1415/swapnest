"""Outbound transactional email helper (SMTP TLS) for email verification and password recovery.

Requires owner-supplied SMTP credentials in staging/production:
- SMTP_HOST
- SMTP_PORT (default 587; 465 uses implicit SMTPS, all other ports enforce STARTTLS)
- SMTP_USER
- SMTP_PASSWORD
- SMTP_FROM (default no-reply@swapnest.app)
- PUBLIC_API_URL (for verification/reset links)
"""

import logging
import os
import smtplib
import ssl
from email.message import EmailMessage

logger = logging.getLogger("swapnest.mailer")


def smtp_configured() -> bool:
    return bool(os.getenv("SMTP_HOST", "").strip())


def send_email(to_email: str, subject: str, body_text: str) -> bool:
    """Send a plain-text transactional email via certificate-verified TLS.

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
    tls_context = ssl.create_default_context()

    msg = EmailMessage()
    msg["From"] = sender
    msg["To"] = to_email
    msg["Subject"] = subject
    msg.set_content(body_text)

    if port == 465:
        with smtplib.SMTP_SSL(host, port, timeout=15, context=tls_context) as server:
            if user and password:
                server.login(user, password)
            server.send_message(msg)
    else:
        with smtplib.SMTP(host, port, timeout=15) as server:
            server.ehlo()
            server.starttls(context=tls_context)
            server.ehlo()
            if user and password:
                server.login(user, password)
            server.send_message(msg)
    logger.info("transactional_email_sent", extra={"path": "mailer"})
    return True
