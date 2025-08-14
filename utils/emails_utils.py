import os
from dotenv import load_dotenv
from jinja2 import Environment, FileSystemLoader, select_autoescape
import aiosmtplib
from email.message import EmailMessage
load_dotenv()

# SMTP Config
SMTP_HOST = os.getenv("SMTP_HOST")
SMTP_PORT = os.getenv("SMTP_PORT")
SMTP_USERNAME = os.getenv("SMTP_USERNAME")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD")
FROM_EMAIL = os.getenv("FROM_EMAIL")

# Jinja2 Environment Setup
templates_path = os.path.join(os.path.dirname(__file__), "../templates")
env = Environment(
    loader=FileSystemLoader(templates_path),
    autoescape=select_autoescape(['html', 'xml'])
)

async def send_email_template(to_email: str, subject: str, template_name: str, context: dict):
    template = env.get_template(template_name)
    html_content = template.render(context)

    message = EmailMessage()
    message["From"] = FROM_EMAIL
    message["To"] = to_email
    message["Subject"] = subject
    message.set_content("This is an HTML email. Please view it in a compatible client.")
    message.add_alternative(html_content, subtype="html")

    await aiosmtplib.send(
        message,
        hostname=SMTP_HOST,
        port=SMTP_PORT,
        start_tls=True,
        username=SMTP_USERNAME,
        password=SMTP_PASSWORD,
    )
