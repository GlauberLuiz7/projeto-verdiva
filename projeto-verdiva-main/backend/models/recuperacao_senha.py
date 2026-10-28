"""Códigos de recuperação de senha enviados por e-mail (só o hash do código é guardado)."""

from extensions import db


class CodigoRecuperacaoSenha(db.Model):
    __tablename__ = "auth_password_reset_code"

    # BIGINT no MySQL; no SQLite dos testes só INTEGER gera o autoincremento.
    id_reset = db.Column(db.BigInteger().with_variant(db.Integer, "sqlite"), primary_key=True)
    # Referência polimórfica (cliente ou nutricionista): sem FK de propósito, como em consentimento_lgpd.
    tipo_usuario = db.Column(db.String(13), nullable=False)
    id_usuario = db.Column(db.Integer, nullable=False)
    codigo_hash = db.Column(db.String(255), nullable=False)
    tentativas = db.Column(db.SmallInteger, nullable=False, default=0)
    # Datas em UTC, preenchidas pelo backend (não dependem do fuso da sessão do MySQL).
    criado_em = db.Column(db.DateTime, nullable=False)
    expira_em = db.Column(db.DateTime, nullable=False)
    usado_em = db.Column(db.DateTime, nullable=True)
