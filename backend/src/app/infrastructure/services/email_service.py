"""
E-mail transport: sends a message, knows nothing about what it says.

Two implementations of ``EmailSender``:

- ``SendGridEmailSender``: SendGrid HTTP API (production). It sends only the
  HTML part.
- ``SmtpEmailSender``: plain SMTP. In development it points at Mailpit, a
  local inbox (http://localhost:8026 by default) that catches every message,
  so the whole alert -> email flow can be seen without an external account.

``get_email_sender()`` picks one from the ``EMAIL_BACKEND`` setting. What an
alert e-mail says is alerts' business (``src/app/alerts/email_content.py``).
"""

import smtplib
from abc import ABC, abstractmethod
from dataclasses import dataclass
from email.message import EmailMessage
from email.utils import formataddr

from sendgrid import SendGridAPIClient
from sendgrid.helpers.mail import Content, Email, Mail, To

from src.config import settings
from src.config.logging_config import get_logger

logger = get_logger(__name__)


@dataclass
class SendResult:
    """Result of a send attempt; a failure comes back here, not raised."""

    success: bool
    status_code: int | None = None
    error_message: str | None = None


class EmailSender(ABC):
    """Sends one message with a plain-text and an HTML body."""

    @abstractmethod
    def send(self, to: str, subject: str, text: str, html: str) -> SendResult:
        """Send the message to one recipient."""
        raise NotImplementedError


class SendGridEmailSender(EmailSender):
    """SendGrid implementation of the sender."""

    def __init__(
        self,
        api_key: str | None = None,
        from_email: str | None = None,
        from_name: str | None = None,
    ):
        self.api_key = api_key or settings.SENDGRID_API_KEY
        self.from_email = from_email or settings.FROM_EMAIL
        self.from_name = from_name or settings.NOTIFICATION_FROM_NAME

    def send(self, to: str, subject: str, text: str, html: str) -> SendResult:
        """Send through SendGrid (the HTML part only, as before)."""
        if not self.api_key:
            logger.warning("SendGrid API key not configured, skipping email send")
            return SendResult(
                success=False,
                error_message="SendGrid API key not configured",
            )

        message = Mail(
            from_email=Email(self.from_email, self.from_name),
            to_emails=To(to),
            subject=subject,
            html_content=Content("text/html", html),
        )

        try:
            response = SendGridAPIClient(self.api_key).send(message)

            logger.info(
                "Email sent to %s: '%s' (status=%s)",
                to,
                subject,
                response.status_code,
            )
            return SendResult(
                success=response.status_code in (200, 201, 202),
                status_code=response.status_code,
            )
        except Exception as e:
            logger.error("Failed to send email to %s: %s", to, str(e))
            return SendResult(success=False, error_message=str(e))


class SmtpEmailSender(EmailSender):
    """SMTP implementation (Mailpit in development, any SMTP relay otherwise)."""

    def __init__(
        self,
        host: str | None = None,
        port: int | None = None,
        username: str | None = None,
        password: str | None = None,
        use_tls: bool | None = None,
        from_email: str | None = None,
        from_name: str | None = None,
    ):
        self.host = host or settings.SMTP_HOST
        self.port = port or settings.SMTP_PORT
        self.username = username if username is not None else settings.SMTP_USERNAME
        self.password = password if password is not None else settings.SMTP_PASSWORD
        self.use_tls = use_tls if use_tls is not None else settings.SMTP_USE_TLS
        self.from_email = from_email or settings.FROM_EMAIL
        self.from_name = from_name or settings.NOTIFICATION_FROM_NAME

    def send(self, to: str, subject: str, text: str, html: str) -> SendResult:
        """Send a plain-text + HTML message over SMTP."""
        if not self.host:
            logger.warning("SMTP host not configured, skipping email send")
            return SendResult(success=False, error_message="SMTP host not configured")

        message = EmailMessage()
        message["Subject"] = subject
        message["From"] = formataddr((self.from_name, self.from_email))
        message["To"] = to
        message.set_content(text)
        message.add_alternative(html, subtype="html")

        try:
            with smtplib.SMTP(self.host, self.port, timeout=10) as smtp:
                if self.use_tls:
                    smtp.starttls()
                if self.username:
                    smtp.login(self.username, self.password)
                smtp.send_message(message)

            logger.info(
                "Email sent to %s: '%s' via SMTP %s:%s",
                to,
                subject,
                self.host,
                self.port,
            )
            return SendResult(success=True, status_code=250)
        except (smtplib.SMTPException, OSError) as e:
            logger.error("Failed to send email to %s: %s", to, str(e))
            return SendResult(success=False, error_message=str(e))


def get_email_sender() -> EmailSender:
    """Build the sender selected by the EMAIL_BACKEND setting."""
    backend = settings.EMAIL_BACKEND
    if backend == "smtp":
        return SmtpEmailSender()
    if backend == "sendgrid":
        return SendGridEmailSender()
    raise ValueError(f"Unknown EMAIL_BACKEND {backend!r}; use 'sendgrid' or 'smtp'")
