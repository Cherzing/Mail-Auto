import time
from enum import Enum
from dataclasses import dataclass, field
from typing import Optional


class JobStatus(Enum):
    PENDING = "pending"
    SENDING = "sending"
    SENT = "sent"
    FAILED = "failed"
    RETRYING = "retrying"


@dataclass
class Recipient:
    email: str
    name: str = ""
    variables: dict = field(default_factory=dict)


@dataclass
class EmailJob:
    recipient: Recipient
    subject: str
    body: str
    html: bool = True
    attachments: list = field(default_factory=list)
    status: JobStatus = JobStatus.PENDING
    retries: int = 0
    error: str = ""
    created_at: float = field(default_factory=time.time)
    sent_at: Optional[float] = None

    def mark_sent(self):
        self.status = JobStatus.SENT
        self.sent_at = time.time()

    def mark_failed(self, error: str):
        self.status = JobStatus.FAILED
        self.error = error

    def mark_retrying(self):
        self.status = JobStatus.RETRYING
        self.retries += 1

    @property
    def duration(self) -> Optional[float]:
        if self.sent_at:
            return round(self.sent_at - self.created_at, 2)
        return None
