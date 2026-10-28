"""Registro do aceite de tratamento de dados (LGPD) feito no cadastro."""

from extensions import db


class Consentimento(db.Model):
    __tablename__ = "consentimento_lgpd"

    id_consentimento = db.Column(db.Integer, primary_key=True)
    # Referência polimórfica (cliente ou nutricionista): sem FK de propósito.
    tipo_usuario = db.Column(db.String(13), nullable=False)
    id_usuario = db.Column(db.Integer, nullable=False)
    versao_termos = db.Column(db.String(20), nullable=False)
    aceito_em = db.Column(db.DateTime, nullable=False, server_default=db.func.now())
