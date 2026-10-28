"""Códigos que o cliente recebe por e-mail para autorizar um profissional a acompanhá-lo."""

from extensions import db


class CodigoVinculoCliente(db.Model):
    __tablename__ = "vinculo_cliente_codigo"

    id_vinculo = db.Column(db.Integer, primary_key=True)
    id_cliente = db.Column(db.Integer, db.ForeignKey("cliente.id_cliente"), nullable=False)
    id_nutricionista = db.Column(
        db.Integer, db.ForeignKey("nutricionista.id_nutricionista"), nullable=False
    )
    codigo_hash = db.Column(db.String(255), nullable=False)
    tentativas = db.Column(db.SmallInteger, nullable=False, default=0)
    # Datas em UTC, preenchidas pelo backend (como em auth_password_reset_code).
    criado_em = db.Column(db.DateTime, nullable=False)
    expira_em = db.Column(db.DateTime, nullable=False)
    usado_em = db.Column(db.DateTime, nullable=True)
