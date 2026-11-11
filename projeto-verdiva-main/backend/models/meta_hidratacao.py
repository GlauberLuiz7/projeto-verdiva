"""Meta diária de água do cliente, definida pelo profissional que o acompanha."""

from datetime import datetime, timezone
from decimal import Decimal

from extensions import db

# Limites aceitos para a meta (litros por dia). Mensagens da API e a tela do profissional usam estes valores.
META_AGUA_MINIMA = Decimal("0.5")
META_AGUA_MAXIMA = Decimal("10")


def agora_utc():
    """Data/hora atual em UTC, sem fuso (é assim que a coluna guarda; a API devolve com +00:00)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


class MetaHidratacao(db.Model):
    __tablename__ = "meta_hidratacao"

    id_cliente = db.Column(db.Integer, db.ForeignKey("cliente.id_cliente"), primary_key=True)
    litros = db.Column(db.Numeric(4, 2), nullable=False)
    # Quem definiu (sem FK de propósito: o cliente pode trocar de profissional depois).
    id_nutricionista = db.Column(db.Integer, nullable=False)
    # Gravado pelo Python em UTC (não depende do fuso da sessão do MySQL).
    atualizado_em = db.Column(
        db.DateTime, nullable=False, default=agora_utc, onupdate=agora_utc, server_default=db.func.now()
    )
