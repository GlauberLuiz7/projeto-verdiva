"""Avaliação corporal (peso e altura) e as medidas corporais registradas junto com ela."""

from extensions import db


class AvaliacaoNutricional(db.Model):
    __tablename__ = "avaliacao_nutricional"

    id_avaliacao = db.Column(db.Integer, primary_key=True)
    id_cliente = db.Column(db.Integer, db.ForeignKey("cliente.id_cliente"), nullable=False)
    id_nutricionista = db.Column(
        db.Integer, db.ForeignKey("nutricionista.id_nutricionista"), nullable=False
    )
    data_avaliacao = db.Column(db.DateTime, nullable=False, server_default=db.func.now())
    peso = db.Column(db.Numeric(6, 2))  # kg
    altura = db.Column(db.Numeric(5, 2))  # cm
    observacoes = db.Column(db.Text)


class MedidaCorporal(db.Model):
    __tablename__ = "medida_corporal"

    id_medida = db.Column(db.Integer, primary_key=True)
    id_avaliacao = db.Column(db.Integer, db.ForeignKey("avaliacao_nutricional.id_avaliacao"), nullable=False)
    circunferencia_cintura = db.Column(db.Numeric(6, 2))  # cm
    circunferencia_abdominal = db.Column(db.Numeric(6, 2))  # cm
    circunferencia_quadril = db.Column(db.Numeric(6, 2))  # cm
    circunferencia_braco = db.Column(db.Numeric(6, 2))  # cm
    percentual_gordura = db.Column(db.Numeric(5, 2))  # %
    massa_magra = db.Column(db.Numeric(6, 2))  # kg
    observacoes = db.Column(db.Text)


# Campo numérico -> (mínimo, máximo) aceitos. Peso e altura ficam na avaliação; o resto em medida_corporal.
LIMITES_AVALIACAO = {"peso": (1, 500), "altura": (30, 250)}
LIMITES_MEDIDA = {
    "circunferencia_cintura": (10, 300),
    "circunferencia_abdominal": (10, 300),
    "circunferencia_quadril": (10, 300),
    "circunferencia_braco": (5, 150),
    "percentual_gordura": (1, 75),
    "massa_magra": (1, 300),
}
