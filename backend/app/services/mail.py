import smtplib
import ssl
from collections import deque
from dataclasses import dataclass
from email.message import EmailMessage
from typing import Literal, Protocol

from app.config import MailSettings

Purpose = Literal["verify_email", "reset_password"]


class MailDeliveryError(RuntimeError):
    pass


class CodeMailer(Protocol):
    def send_code(self, recipient: str, purpose: Purpose, code: str) -> None: ...


@dataclass(frozen=True, repr=False)
class TestEmail:
    recipient: str
    purpose: Purpose
    code: str


class TestMailbox:
    """Explicit development transport. Messages remain inside the test process."""

    def __init__(self) -> None:
        self.outbox: deque[TestEmail] = deque(maxlen=200)

    def send_code(self, recipient: str, purpose: Purpose, code: str) -> None:
        self.outbox.append(TestEmail(recipient, purpose, code))


class SMTPMailer:
    def __init__(self, settings: MailSettings) -> None:
        self.settings = settings

    def send_code(self, recipient: str, purpose: Purpose, code: str) -> None:
        settings = self.settings
        message = EmailMessage()
        message["From"] = settings.sender
        message["To"] = recipient
        subject = "Подтверждение электронной почты" if purpose == "verify_email" else "Сброс пароля"
        message["Subject"] = subject
        message.set_content(
            f"Код для платформы обучения: {code}\n\n"
            "Код действует 10 минут. Если вы его не запрашивали, проигнорируйте это письмо."
        )
        tls_context = ssl.create_default_context()
        try:
            if settings.tls == "implicit":
                client = smtplib.SMTP_SSL(settings.host, settings.port, timeout=10, context=tls_context)
            else:
                client = smtplib.SMTP(settings.host, settings.port, timeout=10)
            try:
                if settings.tls == "starttls":
                    client.starttls(context=tls_context)
                if settings.username:
                    client.login(settings.username, settings.password)
                if client.send_message(message):
                    raise MailDeliveryError("SMTP refused the recipient")
            finally:
                client.close()
        except (OSError, smtplib.SMTPException):
            raise MailDeliveryError("SMTP delivery failed") from None


def build_mailer(settings: MailSettings) -> CodeMailer | None:
    if settings.mode == "test":
        return TestMailbox()
    if settings.mode == "smtp":
        return SMTPMailer(settings)
    return None
