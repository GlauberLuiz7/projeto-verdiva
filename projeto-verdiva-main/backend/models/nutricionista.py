"""Modelo da tabela nutricionista, baseado no esquema inspecionado no MySQL."""

from extensions import db


class Nutricionista(db.Model):
    __tablename__ = "nutricionista"

    id_nutricionista = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(100), nullable=False)
    cpf = db.Column(db.String(11), nullable=False, unique=True)
    # Estudante não tem CRN: a coluna aceita NULL. tipo_profissional: 'estudante' | 'nutricionista'.
    crn = db.Column(db.String(20), nullable=True)
    tipo_profissional = db.Column(
        db.String(15), nullable=False, default="nutricionista", server_default="nutricionista"
    )
    data_nascimento = db.Column(db.Date, nullable=False)
    telefone = db.Column(db.String(16), nullable=False)  # BR só dígitos; exterior "+" + até 15 dígitos
    email = db.Column(db.String(255), nullable=False, unique=True)
    senha = db.Column(db.String(255), nullable=False)
