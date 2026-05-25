import time
import logging
from collections import deque
from mail_auto.models import EmailJob, JobStatus

logger = logging.getLogger("mail_auto")


class SendQueue:
    def __init__(self, mailer, retry_config=None, batch_config=None):
        self.mailer = mailer
        self.retry_config = retry_config or {"max_retries": 3, "base_delay": 5, "max_delay": 300}
        self.batch_config = batch_config or {"delay_between_emails": 1.0}
        self._queue = deque()
        self._history = []

    def add(self, job: EmailJob):
        self._queue.append(job)

    def add_batch(self, jobs):
        for job in jobs:
            self.add(job)

    def process_all(self):
        total = len(self._queue)
        sent = 0
        failed = 0
        logger.info("Processing %d email(s)...", total)
        while self._queue:
            job = self._queue.popleft()
            success = self._execute_with_retry(job)
            self._history.append(job)
            if success:
                sent += 1
            else:
                failed += 1
            if self._queue:
                delay = self.batch_config.get("delay_between_emails", 1.0)
                time.sleep(delay)
        logger.info("Batch complete: %d sent, %d failed out of %d", sent, failed, total)
        return sent, failed

    def _execute_with_retry(self, job: EmailJob):
        max_retries = self.retry_config.get("max_retries", 3)
        base_delay = self.retry_config.get("base_delay", 5)
        max_delay = self.retry_config.get("max_delay", 300)
        while job.retries <= max_retries:
            try:
                job.status = JobStatus.SENDING
                self.mailer.send(
                    to_email=job.recipient.email,
                    subject=job.subject,
                    body=job.body,
                    html=job.html,
                    attachments=job.attachments,
                    to_name=job.recipient.name,
                )
                job.mark_sent()
                logger.info(
                    "Sent to %s (%.2fs)", job.recipient.email, job.duration or 0
                )
                return True
            except Exception as e:
                job.mark_failed(str(e))
                if job.retries < max_retries:
                    delay = min(base_delay * (2 ** job.retries), max_delay)
                    job.mark_retrying()
                    logger.warning(
                        "Failed to send to %s: %s. Retrying in %ds (attempt %d/%d)",
                        job.recipient.email, e, delay, job.retries, max_retries,
                    )
                    time.sleep(delay)
                else:
                    logger.error(
                        "Failed to send to %s after %d retries: %s",
                        job.recipient.email, max_retries, e,
                    )
                    return False
        return False

    @property
    def history(self):
        return list(self._history)

    def summary(self):
        total = len(self._history)
        sent = sum(1 for j in self._history if j.status == JobStatus.SENT)
        failed = sum(1 for j in self._history if j.status == JobStatus.FAILED)
        return {"total": total, "sent": sent, "failed": failed}
