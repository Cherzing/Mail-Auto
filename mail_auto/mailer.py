import smtplib
import logging
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.base import MIMEBase
from email import encoders
from pathlib import Path

logger = logging.getLogger("mail_auto")


class EmailSender:
    def __init__(self, config):
        self.smtp_cfg = config.smtp
        self._server = None

    def connect(self):
        host = self.smtp_cfg["host"]
        port = self.smtp_cfg["port"]
        use_ssl = self.smtp_cfg.get("use_ssl", False)
        use_tls = self.smtp_cfg.get("use_tls", False)
        if use_ssl:
            self._server = smtplib.SMTP_SSL(host, port, timeout=30)
        else:
            self._server = smtplib.SMTP(host, port, timeout=30)
            if use_tls:
                self._server.starttls()
        username = self.smtp_cfg.get("username", "")
        password = self.smtp_cfg.get("password", "")
        if username and password:
            self._server.login(username, password)
        logger.info("Connected to SMTP server %s:%s", host, port)

    def disconnect(self):
        if self._server:
            try:
                self._server.quit()
            except Exception:
                pass
            self._server = None

    def _ensure_connected(self):
        if self._server is None:
            self.connect()

    def send(self, to_email, subject, body, html=True, attachments=None, to_name=""):
        self._ensure_connected()
        msg = MIMEMultipart()
        sender_name = self.smtp_cfg.get("sender_name", "Mail-Auto")
        sender_email = self.smtp_cfg["sender_email"]
        msg["From"] = f"{sender_name} <{sender_email}>"
        display_to = f"{to_name} <{to_email}>" if to_name else to_email
        msg["To"] = display_to
        msg["Subject"] = subject
        content_type = "html" if html else "plain"
        msg.attach(MIMEText(body, content_type, "utf-8"))
        for filepath in (attachments or []):
            self._attach_file(msg, filepath)
        self._server.sendmail(sender_email, to_email, msg.as_string())
        logger.info("Email sent to %s | Subject: %s", to_email, subject)

    def _attach_file(self, msg, filepath):
        path = Path(filepath)
        if not path.exists():
            logger.warning("Attachment not found: %s", filepath)
            return
        with open(path, "rb") as f:
            part = MIMEBase("application", "octet-stream")
            part.set_payload(f.read())
        encoders.encode_base64(part)
        part.add_header(
            "Content-Disposition", f'attachment; filename="{path.name}"'
        )
        msg.attach(part)

    def __enter__(self):
        self.connect()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.disconnect()
