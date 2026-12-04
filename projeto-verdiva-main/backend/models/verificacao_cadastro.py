"""Código (PIN) de 6 dígitos enviado ao e-mail para confirmar o cadastro (só o hash é guardado).

A conta ainda não existe quando o código é enviado; por isso ele fica preso ao e-mail e ao tipo
de conta (cliente ou nutricionista), e não a um id de usuário.
"""

from extensions import db


class CodigoVerificacaoCadastro(db.Model):
    __tablename__ = "cadastro_codigo_email"

    # BIGINT no MySQL; no SQLite dos testes só INTEGER gera o autoincremento.
    id_codigo = db.Column(db.BigInteger().with_variant(db.Integer, "sqlite"), primary_key=True)
    email = db.Column(db.String(255), nullable=False)
    tipo_usuario = db.Column(db.String(13), nullable=False)
    codigo_hash = db.Column(db.String(255), nullable=False)
    tentativas = db.Column(db.SmallInteger, nullable=False, default=0)
    # Datas em UTC, preenchidas pelo backend.
    criado_em = db.Column(db.DateTime, nullable=False)
    expira_em = db.Column(db.DateTime, nullable=False)
    usado_em = db.Column(db.DateTime, nullable=True)
