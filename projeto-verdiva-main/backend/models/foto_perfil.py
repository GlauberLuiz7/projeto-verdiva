"""Foto do avatar (cliente ou nutricionista): um JPEG pequeno, já recortado no navegador."""

from extensions import db


class FotoPerfil(db.Model):
    __tablename__ = "foto_perfil"

    # Referência polimórfica (cliente ou nutricionista): sem FK de propósito, como em consentimento_lgpd.
    tipo_usuario = db.Column(db.String(13), primary_key=True)
    id_usuario = db.Column(db.Integer, primary_key=True)
    imagem = db.Column(db.LargeBinary(length=16777215), nullable=False)  # MEDIUMBLOB no MySQL
    atualizado_em = db.Column(db.DateTime, nullable=False, server_default=db.func.now(), onupdate=db.func.now())
