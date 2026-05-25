import logging
from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.interval import IntervalTrigger

logger = logging.getLogger("mail_auto")


class MailScheduler:
    def __init__(self, config, send_callback):
        self.config = config
        self.send_callback = send_callback
        tz = config.get("scheduler.timezone", "Asia/Shanghai")
        self.scheduler = BlockingScheduler(timezone=tz)

    def add_cron_job(self, cron_expr, job_kwargs=None):
        parts = cron_expr.split()
        trigger = CronTrigger(
            minute=parts[0] if len(parts) > 0 else "*",
            hour=parts[1] if len(parts) > 1 else "*",
            day=parts[2] if len(parts) > 2 else "*",
            month=parts[3] if len(parts) > 3 else "*",
            day_of_week=parts[4] if len(parts) > 4 else "*",
        )
        self.scheduler.add_job(
            self.send_callback,
            trigger=trigger,
            kwargs=job_kwargs or {},
            id="mail_cron",
            replace_existing=True,
        )
        logger.info("Scheduled cron job: %s", cron_expr)

    def add_interval_job(self, seconds, job_kwargs=None):
        trigger = IntervalTrigger(seconds=seconds)
        self.scheduler.add_job(
            self.send_callback,
            trigger=trigger,
            kwargs=job_kwargs or {},
            id="mail_interval",
            replace_existing=True,
        )
        logger.info("Scheduled interval job: every %d seconds", seconds)

    def add_one_shot(self, seconds, job_kwargs=None):
        from apscheduler.triggers.date import DateTrigger
        from datetime import datetime, timedelta

        run_time = datetime.now() + timedelta(seconds=seconds)
        trigger = DateTrigger(run_date=run_time)
        self.scheduler.add_job(
            self.send_callback,
            trigger=trigger,
            kwargs=job_kwargs or {},
            id="mail_once",
            replace_existing=True,
        )
        logger.info("Scheduled one-shot job at %s", run_time)

    def start(self):
        logger.info("Scheduler started. Press Ctrl+C to stop.")
        try:
            self.scheduler.start()
        except (KeyboardInterrupt, SystemExit):
            logger.info("Scheduler stopped.")
