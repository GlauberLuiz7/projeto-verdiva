"""Modelo da tabela anamnese_nutricional (histórico: cada salvamento cria um novo registro)."""

from extensions import db


class AnamneseNutricional(db.Model):
    __tablename__ = "anamnese_nutricional"

    id_anamnese = db.Column(db.Integer, primary_key=True)
    id_cliente = db.Column(db.Integer, db.ForeignKey("cliente.id_cliente"), nullable=False)
    id_nutricionista = db.Column(
        db.Integer, db.ForeignKey("nutricionista.id_nutricionista"), nullable=False
    )
    data_anamnese = db.Column(db.DateTime, nullable=False, server_default=db.func.now())
    historico_saude = db.Column(db.Text)
    medicamentos = db.Column(db.Text)
    historico_alimentar = db.Column(db.Text)
    rotina_alimentar = db.Column(db.Text)
    consumo_agua = db.Column(db.Text)
    qualidade_sono = db.Column(db.Text)
    funcionamento_intestinal = db.Column(db.Text)
    observacoes = db.Column(db.Text)


CAMPOS_ANAMNESE = (
    "historico_saude",
    "medicamentos",
    "historico_alimentar",
    "rotina_alimentar",
    "consumo_agua",
    "qualidade_sono",
    "funcionamento_intestinal",
    "observacoes",
)
