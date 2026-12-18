from email.message import EmailMessage
import logging
import smtplib

from app.core.config import settings

logger = logging.getLogger(__name__)


class EmailDeliveryNotConfiguredError(RuntimeError):
    """Raised when an external SMTP/email delivery provider is not configured."""


def is_email_delivery_configured() -> bool:
    return bool(settings.smtp_host and settings.smtp_from_email)


def send_transactional_email(*, to_email: str, subject: str, body_text: str) -> None:
    """
    Send transactional account security email via configured SMTP provider.
    Never logs raw tokens or passwords and raises EmailDeliveryNotConfiguredError
    if SMTP credentials are absent instead of pretending delivery succeeded.
    """
    if not is_email_delivery_configured():
        raise EmailDeliveryNotConfiguredError(
            "Email delivery provider is not configured on the backend."
        )

    msg = EmailMessage()
    msg["From"] = settings.smtp_from_email
    msg["To"] = to_email
    msg["Subject"] = subject
    msg.set_content(body_text)

    with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=10) as client:
        if settings.smtp_use_tls:
            client.starttls()
        if settings.smtp_username and settings.smtp_password:
            client.login(settings.smtp_username, settings.smtp_password)
        client.send_message(msg)
    logger.info("Sent transactional email '%s'", subject)
