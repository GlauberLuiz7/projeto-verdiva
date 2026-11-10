"""Meta diária de água do cliente, definida pelo profissional que o acompanha."""

from extensions import db

# Limites aceitos para a meta (litros por dia).
META_AGUA_MINIMA = 0.5
META_AGUA_MAXIMA = 10


class MetaHidratacao(db.Model):
    __tablename__ = "meta_hidratacao"

    id_cliente = db.Column(db.Integer, db.ForeignKey("cliente.id_cliente"), primary_key=True)
    litros = db.Column(db.Numeric(4, 2), nullable=False)
    # Quem definiu (sem FK de propósito: o cliente pode trocar de profissional depois).
    id_nutricionista = db.Column(db.Integer, nullable=False)
    atualizado_em = db.Column(db.DateTime, nullable=False, server_default=db.func.now(), onupdate=db.func.now())
