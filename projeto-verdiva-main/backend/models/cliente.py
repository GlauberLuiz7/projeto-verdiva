"""Modelo da tabela cliente, baseado no esquema inspecionado no MySQL."""

from extensions import db


class Cliente(db.Model):
    __tablename__ = "cliente"

    id_cliente = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(100), nullable=False)
    cpf = db.Column(db.String(11), nullable=False, unique=True)
    data_nascimento = db.Column(db.Date, nullable=False)
    telefone = db.Column(db.String(16), nullable=False)  # BR só dígitos; exterior "+" + até 15 dígitos
    email = db.Column(db.String(255), nullable=False, unique=True)
    id_nutricionista = db.Column(
        db.Integer,
        db.ForeignKey("nutricionista.id_nutricionista"),
        nullable=True,
    )
    sexo = db.Column(db.String(10), nullable=False)
    atividade = db.Column(db.String(3), nullable=False)
    # O campo existente tem 255 caracteres, suficiente para hash Werkzeug.
    senha = db.Column(db.String(255), nullable=False)
