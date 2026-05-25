import csv
import logging
from pathlib import Path
from jinja2 import Environment, FileSystemLoader, TemplateNotFound

logger = logging.getLogger("mail_auto")


class TemplateEngine:
    def __init__(self, template_dir="templates"):
        self.template_dir = Path(template_dir)
        self.env = Environment(
            loader=FileSystemLoader(str(self.template_dir)),
            autoescape=True,
        )

    def render(self, template_name, variables=None):
        variables = variables or {}
        try:
            template = self.env.get_template(template_name)
            return template.render(**variables)
        except TemplateNotFound:
            logger.error("Template not found: %s", template_name)
            raise

    def list_templates(self):
        return [
            f.name
            for f in self.template_dir.iterdir()
            if f.suffix in (".html", ".htm", ".txt")
        ]

    @staticmethod
    def load_recipients_csv(csv_path):
        recipients = []
        with open(csv_path, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                email = row.get("email", "").strip()
                if not email:
                    continue
                name = row.get("name", "").strip()
                variables = {
                    k: v for k, v in row.items() if k not in ("email", "name")
                }
                recipients.append(
                    {"email": email, "name": name, "variables": variables}
                )
        logger.info("Loaded %d recipients from %s", len(recipients), csv_path)
        return recipients
