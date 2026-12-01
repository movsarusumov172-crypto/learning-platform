import smtplib
from unittest import TestCase
from unittest.mock import patch

from app.config import MailSettings
from app.services.mail import MailDeliveryError, SMTPMailer, TestMailbox, build_mailer


class MailTests(TestCase):
    def test_smtp_implicit_tls_sends_code_and_sets_recipient(self) -> None:
        settings = MailSettings(mode="smtp", host="mail.example.com", sender="support@example.com")
        with patch("app.services.mail.smtplib.SMTP_SSL") as factory:
            client = factory.return_value
            client.send_message.return_value = {}
            SMTPMailer(settings).send_code("student@example.com", "verify_email", "123456")
            self.assertEqual(factory.call_args.args, ("mail.example.com", 465))
            self.assertTrue(factory.call_args.kwargs["context"].check_hostname)
            message = client.send_message.call_args.args[0]
            self.assertEqual(message["To"], "student@example.com")
            self.assertIn("123456", message.get_content())
            client.close.assert_called_once()

    def test_starttls_precedes_authentication_and_errors_are_sanitized(self) -> None:
        settings = MailSettings(
            mode="smtp", host="mail.example.com", port=587, sender="support@example.com", tls="starttls",
            username="smtp-test-user", password="fixture-only-password",
        )
        with patch("app.services.mail.smtplib.SMTP") as factory:
            client = factory.return_value
            client.send_message.side_effect = smtplib.SMTPException("private relay log")
            with self.assertRaisesRegex(MailDeliveryError, "SMTP delivery failed") as failure:
                SMTPMailer(settings).send_code("student@example.com", "reset_password", "654321")
            self.assertNotIn("private relay log", str(failure.exception))
            self.assertEqual([call[0] for call in client.method_calls], ["starttls", "login", "send_message", "close"])

    def test_test_transport_is_explicit_and_disabled_mode_has_no_sender(self) -> None:
        self.assertIsNone(build_mailer(MailSettings()))
        self.assertIsInstance(build_mailer(MailSettings(mode="test")), TestMailbox)
