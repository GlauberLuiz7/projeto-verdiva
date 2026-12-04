"""Tentativas de login erradas, para limitar quem tenta adivinhar senhas (ver services/limite_login.py)."""

from extensions import db


class BloqueioLogin(db.Model):
    """Uma linha por e-mail ou por IP com tentativas erradas recentes.

    A chave é um hash (sha256) do e-mail ou do IP: a tabela não guarda o e-mail digitado (que pode
    nem existir) nem o endereço de quem acessou.
    """

    __tablename__ = "bloqueio_login"

    chave = db.Column(db.String(80), primary_key=True)  # "email:<sha256>" ou "ip:<sha256>"
    falhas = db.Column(db.Integer, nullable=False, default=0)
    primeira_falha = db.Column(db.DateTime, nullable=False)  # UTC
    bloqueado_ate = db.Column(db.DateTime)  # UTC; None = não bloqueado
