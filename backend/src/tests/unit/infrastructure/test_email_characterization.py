"""Characterization tests before the e-mail code moves (Nov 28, 2026).

They pin what the SendGrid and SMTP senders and alerts' mailer adapter do,
so the refactor that gives the alert e-mail its home can prove it changed
nothing. Each test kills a mutation that survived the existing suite.

Since e-mail slice 3 (Nov 30, 2026) the senders only send a message; the
alert's content is built by alerts' mailer adapter, so the content tests go
through the adapter and the status code tests call the sender itself.
"""

from typing import Any
from unittest.mock import ANY, MagicMock, patch

from src.app.alerts import wiring as alerts_wiring
from src.app.alerts.persistence.mailer import EmailSenderMailer
from src.app.infrastructure.services import email_service as email_module
from src.app.infrastructure.services.email_service import (
    SendGridEmailSender,
    SendResult,
    SmtpEmailSender,
)

ALERT: dict[str, Any] = {
    "to_email": "user@example.com",
    "search_term": "arquitetura limpa",
    "product_title": "Arquitetura Limpa | Robert C. Martin",
    "product_price": 38.0,
    "max_price": 60.0,
    "product_url": "https://www.example.com/livro/arquitetura-limpa",
    "source_website_name": "enjoei",
}
SUBJECT = "Baixou: arquitetura limpa por R$ 38,00 na Enjoei"
MESSAGE: dict[str, str] = {
    "to": "user@example.com",
    "subject": SUBJECT,
    "text": "texto",
    "html": "<html><body>html</body></html>",
}


def sendgrid(**overrides) -> SendGridEmailSender:
    return SendGridEmailSender(
        **{
            "api_key": "SG.key",
            "from_email": "alertas@garimpei.test",
            "from_name": "Garimpei",
            **overrides,
        }
    )


def smtp() -> SmtpEmailSender:
    return SmtpEmailSender(
        host="mailpit",
        port=1025,
        username="",
        password="",
        use_tls=False,
        from_email="alertas@garimpei.test",
        from_name="Garimpei",
    )


def mailer_over(sender) -> EmailSenderMailer:
    return EmailSenderMailer(sender, rate_limit_minutes=60)


def send_with_sendgrid(status_code=202, side_effect=None, send=None):
    """Send through SendGrid with its client mocked; returns (result, mail).

    ``send`` takes the sender and sends; by default the message goes
    straight to the sender.
    """
    send = send or (lambda sender: sender.send(**MESSAGE))
    with patch.object(email_module, "SendGridAPIClient") as client_cls:
        client = client_cls.return_value
        client.send.return_value = MagicMock(status_code=status_code)
        client.send.side_effect = side_effect
        result = send(sendgrid())
    mail = client.send.call_args.args[0] if client.send.called else None
    return result, mail, client_cls


def through_the_mailer(sender):
    return mailer_over(sender).send_price_alert_email(**ALERT)


class TestSendGridEmailSender:
    def test_without_an_api_key_nothing_is_sent(self):
        with (
            patch.object(email_module.settings, "SENDGRID_API_KEY", ""),
            patch.object(email_module, "SendGridAPIClient") as client_cls,
        ):
            result = SendGridEmailSender(api_key="").send(**MESSAGE)

        assert result == SendResult(
            success=False, error_message="SendGrid API key not configured"
        )
        client_cls.assert_not_called()

    def test_an_accepted_send_is_a_success_with_its_status(self):
        result, _, client_cls = send_with_sendgrid(status_code=202)

        assert result == SendResult(success=True, status_code=202)
        client_cls.assert_called_once_with("SG.key")

    def test_a_refused_send_is_a_failure_with_its_status(self):
        result, _, _ = send_with_sendgrid(status_code=400)

        assert result == SendResult(success=False, status_code=400)

    def test_an_error_while_sending_is_a_failure_with_its_message(self):
        result, _, _ = send_with_sendgrid(side_effect=RuntimeError("network down"))

        assert result == SendResult(success=False, error_message="network down")

    def test_the_mail_goes_to_the_owner_from_the_sender_as_html(self):
        _, mail, _ = send_with_sendgrid(send=through_the_mailer)
        body = mail.get()

        assert body["from"] == {"email": "alertas@garimpei.test", "name": "Garimpei"}
        assert body["personalizations"][0]["to"] == [{"email": "user@example.com"}]
        assert body["subject"] == SUBJECT
        [content] = body["content"]
        assert content["type"] == "text/html"
        assert "<html" in content["value"].lower()


class TestSmtpEmailSender:
    def send(self, send=None) -> tuple[Any, Any]:
        send = send or (lambda sender: sender.send(**MESSAGE))
        client = MagicMock()
        with patch.object(email_module.smtplib, "SMTP") as smtp_cls:
            smtp_cls.return_value.__enter__.return_value = client
            result = send(smtp())
        return result, client.send_message.call_args.args[0]

    def test_a_sent_message_is_a_success_with_status_250(self):
        result, _ = self.send()

        assert result == SendResult(success=True, status_code=250)

    def test_the_message_comes_from_the_named_sender(self):
        _, message = self.send()

        assert message["From"] == "Garimpei <alertas@garimpei.test>"

    def test_the_plain_text_part_has_no_html(self):
        _, message = self.send(send=through_the_mailer)
        text, html = message.iter_parts()

        assert "<" not in text.get_content()
        assert ALERT["product_url"] in text.get_content()
        assert "<html" in html.get_content().lower()


class TestContentSettings:
    def test_the_rate_limit_in_the_mail_comes_from_the_settings(self):
        def send(sender):
            with (
                patch.object(
                    email_module.settings, "NOTIFICATION_RATE_LIMIT_MINUTES", 45
                ),
                patch.object(alerts_wiring, "get_email_sender", lambda: sender),
            ):
                mailer = alerts_wiring.alert_mailer()
            return mailer.send_price_alert_email(**ALERT)

        _, mail, _ = send_with_sendgrid(send=send)

        assert "a cada 45 minutos" in mail.get()["content"][0]["value"]


class TestAlertsMailerAdapter:
    def test_passes_the_failure_and_its_message_on(self):
        sender = MagicMock()
        sender.send.return_value = SendResult(success=False, error_message="smtp down")

        result = mailer_over(sender).send_price_alert_email(**ALERT)

        assert result.success is False
        assert result.error_message == "smtp down"
        sender.send.assert_called_once_with(
            to="user@example.com", subject=SUBJECT, text=ANY, html=ANY
        )
