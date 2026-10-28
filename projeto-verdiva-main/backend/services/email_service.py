"""Envio de e-mail centralizado para uso pelas rotas de recuperação."""

from flask import current_app
from flask_mail import Message

from extensions import mail


def email_configurado():
    """True se o .env tem servidor SMTP e um remetente (MAIL_DEFAULT_SENDER ou MAIL_USERNAME)."""
    config = current_app.config
    return bool(config.get("MAIL_SERVER") and (config.get("MAIL_DEFAULT_SENDER") or config.get("MAIL_USERNAME")))


def send_email(recipient, subject, body):
    """Envia uma mensagem usando Flask-Mail; propaga falhas para tratamento na rota."""
    remetente = current_app.config.get("MAIL_DEFAULT_SENDER") or current_app.config.get("MAIL_USERNAME")
    message = Message(subject=subject, recipients=[recipient], body=body, sender=remetente)
    mail.send(message)
    current_app.logger.info("E-mail de serviço enviado")
