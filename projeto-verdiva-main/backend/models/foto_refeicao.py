"""Foto da refeição registrada por IA, guardada só quando o cliente autoriza enviá-la ao nutricionista.

Uma por refeição (a chave é a própria refeição). JPEG reduzido no navegador (até 1024 px).
Apagar a refeição apaga a foto (no banco, FK com ON DELETE CASCADE; na API, apagada antes).
"""

from extensions import db


class FotoRefeicao(db.Model):
    __tablename__ = "foto_refeicao"

    id_refeicao = db.Column(db.Integer, db.ForeignKey("refeicao.id_refeicao", ondelete="CASCADE"), primary_key=True)
    imagem = db.Column(db.LargeBinary(length=16777215), nullable=False)  # MEDIUMBLOB no MySQL
    # UTC, preenchido pelo backend.
    criado_em = db.Column(db.DateTime, nullable=False)
