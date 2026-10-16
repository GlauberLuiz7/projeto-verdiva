"""Envio de e-mail centralizado para uso pelas rotas de recuperação."""

from flask import current_app
from flask_mail import Message

from extensions import mail


def send_email(recipient, subject, body):
    """Envia uma mensagem usando Flask-Mail; propaga falhas para tratamento na rota."""
    message = Message(subject=subject, recipients=[recipient], body=body)
    mail.send(message)
    current_app.logger.info("E-mail de serviço enviado")
