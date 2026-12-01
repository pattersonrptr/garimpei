"""AlertMailer over the e-mail transport (SendGrid or SMTP).

Alerts owns what the alert e-mail says (``email_content.py``); the transport
only sends the message.
"""

from src.app.alerts.email_content import build_price_alert_email
from src.app.alerts.entities import MailResult
from src.app.alerts.ports import AlertMailer
from src.app.infrastructure.services.email_service import EmailSender


class EmailSenderMailer(AlertMailer):
    def __init__(self, sender: EmailSender, rate_limit_minutes: int):
        self.sender = sender
        self.rate_limit_minutes = rate_limit_minutes

    def send_price_alert_email(
        self,
        to_email: str,
        search_term: str,
        product_title: str,
        product_price: float,
        max_price: float,
        product_url: str,
        source_website_name: str,
    ) -> MailResult:
        email = build_price_alert_email(
            search_term=search_term,
            product_title=product_title,
            product_price=product_price,
            max_price=max_price,
            product_url=product_url,
            source_website_name=source_website_name,
            rate_limit_minutes=self.rate_limit_minutes,
        )
        result = self.sender.send(
            to=to_email, subject=email.subject, text=email.text, html=email.html
        )
        return MailResult(success=result.success, error_message=result.error_message)
