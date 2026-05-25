import argparse
import sys
import logging
from pathlib import Path

from mail_auto.config import Config
from mail_auto.logger import setup_logger
from mail_auto.mailer import EmailSender
from mail_auto.template import TemplateEngine
from mail_auto.models import EmailJob, Recipient
from mail_auto.queue import SendQueue
from mail_auto.scheduler import MailScheduler


def build_parser():
    parser = argparse.ArgumentParser(
        prog="mail_auto",
        description="Mail-Auto: Automated email sending tool",
    )
    parser.add_argument("--config", "-c", default="config.yaml", help="Config file path")
    subparsers = parser.add_subparsers(dest="command", help="Command")

    # send command
    send_parser = subparsers.add_parser("send", help="Send emails immediately")
    send_parser.add_argument("--to", help="Recipient email (single)")
    send_parser.add_argument("--to-name", default="", help="Recipient name")
    send_parser.add_argument("--subject", "-s", help="Email subject")
    send_parser.add_argument("--body", "-b", help="Email body text")
    send_parser.add_argument("--template", "-t", help="Template file name")
    send_parser.add_argument("--template-var", action="append", default=[], help="Template variable (key=value)")
    send_parser.add_argument("--recipients", "-r", help="CSV file with recipients")
    send_parser.add_argument("--attachment", "-a", action="append", default=[], help="Attachment file path")
    send_parser.add_argument("--plain", action="store_true", help="Send as plain text (not HTML)")

    # schedule command
    sched_parser = subparsers.add_parser("schedule", help="Schedule recurring emails")
    sched_parser.add_argument("--cron", help="Cron expression (min hour dom month dow)")
    sched_parser.add_argument("--interval", type=int, help="Interval in seconds")
    sched_parser.add_argument("--delay", type=int, help="One-shot delay in seconds")
    sched_parser.add_argument("--template", "-t", required=True, help="Template file name")
    sched_parser.add_argument("--recipients", "-r", required=True, help="CSV file with recipients")
    sched_parser.add_argument("--subject", "-s", required=True, help="Email subject")

    return parser


def parse_template_vars(var_list):
    result = {}
    for item in var_list:
        if "=" in item:
            k, v = item.split("=", 1)
            result[k.strip()] = v.strip()
    return result


def cmd_send(args, config):
    logger = logging.getLogger("mail_auto")
    engine = TemplateEngine(config.template_dir)
    jobs = []

    if args.template:
        template_vars = parse_template_vars(args.template_var)
        if args.recipients:
            recipients = TemplateEngine.load_recipients_csv(args.recipients)
            for r in recipients:
                merged_vars = {**template_vars, **r.get("variables", {})}
                body = engine.render(args.template, merged_vars)
                jobs.append(EmailJob(
                    recipient=Recipient(email=r["email"], name=r.get("name", ""), variables=r.get("variables", {})),
                    subject=args.subject or "(no subject)",
                    body=body,
                    html=not args.plain,
                    attachments=args.attachment,
                ))
        elif args.to:
            body = engine.render(args.template, template_vars)
            jobs.append(EmailJob(
                recipient=Recipient(email=args.to, name=args.to_name),
                subject=args.subject or "(no subject)",
                body=body,
                html=not args.plain,
                attachments=args.attachment,
            ))
    elif args.to:
        if not args.subject or not args.body:
            logger.error("--subject and --body are required when not using --template")
            sys.exit(1)
        jobs.append(EmailJob(
            recipient=Recipient(email=args.to, name=args.to_name),
            subject=args.subject,
            body=args.body,
            html=not args.plain,
            attachments=args.attachment,
        ))
    else:
        logger.error("Provide --to or --template with --recipients")
        sys.exit(1)

    if not jobs:
        logger.warning("No emails to send.")
        return

    with EmailSender(config) as sender:
        queue = SendQueue(sender, config.retry, config.batch)
        queue.add_batch(jobs)
        sent, failed = queue.process_all()

    if failed > 0:
        sys.exit(1)


def scheduled_send(template_name, recipients_csv, subject, config):
    logger = logging.getLogger("mail_auto")
    logger.info("Running scheduled send: %s", subject)
    engine = TemplateEngine(config.template_dir)
    recipients = TemplateEngine.load_recipients_csv(recipients_csv)
    jobs = []
    for r in recipients:
        body = engine.render(template_name, r.get("variables", {}))
        jobs.append(EmailJob(
            recipient=Recipient(email=r["email"], name=r.get("name", "")),
            subject=subject,
            body=body,
        ))
    if not jobs:
        logger.warning("No recipients found for scheduled job.")
        return
    with EmailSender(config) as sender:
        queue = SendQueue(sender, config.retry, config.batch)
        queue.add_batch(jobs)
        queue.process_all()


def cmd_schedule(args, config):
    def send_job():
        scheduled_send(args.template, args.recipients, args.subject, config)

    scheduler = MailScheduler(config, send_job)
    if args.cron:
        scheduler.add_cron_job(args.cron)
    elif args.interval:
        scheduler.add_interval_job(args.interval)
    elif args.delay:
        scheduler.add_one_shot(args.delay)
    else:
        print("Error: specify --cron, --interval, or --delay")
        sys.exit(1)
    scheduler.start()


def main():
    parser = build_parser()
    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        sys.exit(0)

    config = Config(config_path=args.config)
    setup_logger(config.log_dir)
    logger = logging.getLogger("mail_auto")
    logger.info("Mail-Auto v1.0.0")
    smtp_cfg = config.smtp
    pwd_display = "****" if smtp_cfg.get("password") else "(empty)"
    logger.debug("SMTP: %s:%s | user=%s | pwd=%s | ssl=%s | tls=%s",
                 smtp_cfg["host"], smtp_cfg["port"],
                 smtp_cfg.get("username", ""), pwd_display,
                 smtp_cfg.get("use_ssl"), smtp_cfg.get("use_tls"))

    if args.command == "send":
        cmd_send(args, config)
    elif args.command == "schedule":
        cmd_schedule(args, config)


if __name__ == "__main__":
    main()
