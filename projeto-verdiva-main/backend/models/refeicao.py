"""Refeições registradas pelo cliente, seus alimentos e o resumo nutricional calculado."""

from extensions import db


class Refeicao(db.Model):
    __tablename__ = "refeicao"

    id_refeicao = db.Column(db.Integer, primary_key=True)
    id_cliente = db.Column(db.Integer, db.ForeignKey("cliente.id_cliente"), nullable=False)
    nome_refeicao = db.Column(db.String(50), nullable=False)
    data_hora = db.Column(db.DateTime, nullable=False, server_default=db.func.now())
    observacoes = db.Column(db.Text)


class ItemRefeicao(db.Model):
    __tablename__ = "item_refeicao"

    id_item_refeicao = db.Column(db.Integer, primary_key=True)
    id_refeicao = db.Column(db.Integer, db.ForeignKey("refeicao.id_refeicao"), nullable=False)
    id_alimento = db.Column(db.Integer, db.ForeignKey("alimento.id_alimento"), nullable=False)
    # Igual ao item do plano: "g" (gramas) ou "medida" (número de medidas caseiras).
    quantidade = db.Column(db.Numeric(10, 2), nullable=False)
    unidade_medida = db.Column(db.String(20), nullable=False, default="g")
    id_medida_caseira = db.Column(db.Integer, db.ForeignKey("medida_caseira.id_medida_caseira"))
    observacoes = db.Column(db.Text)


class ResumoNutricionalRefeicao(db.Model):
    __tablename__ = "resumo_nutricional_refeicao"

    id_resumo = db.Column(db.Integer, primary_key=True)
    id_refeicao = db.Column(db.Integer, db.ForeignKey("refeicao.id_refeicao"), nullable=False)
    calorias = db.Column(db.Numeric(10, 2), nullable=False, default=0)
    proteinas_g = db.Column(db.Numeric(10, 2), nullable=False, default=0)
    carboidratos_g = db.Column(db.Numeric(10, 2), nullable=False, default=0)
    gorduras_g = db.Column(db.Numeric(10, 2), nullable=False, default=0)
    fibras_g = db.Column(db.Numeric(10, 2), nullable=False, default=0)
    origem_calculo = db.Column(db.String(25), nullable=False, default="BANCO_ALIMENTOS")
    data_calculo = db.Column(db.DateTime, nullable=False, server_default=db.func.now())


class HistoricoAlimentar(db.Model):
    """Um registro por cliente e dia em que houve refeição (o "diário" daquele dia)."""

    __tablename__ = "historico_alimentar"
    __table_args__ = (db.UniqueConstraint("id_cliente", "data_referencia", name="uq_historico_cliente_data"),)

    id_historico = db.Column(db.Integer, primary_key=True)
    id_cliente = db.Column(db.Integer, db.ForeignKey("cliente.id_cliente"), nullable=False)
    data_referencia = db.Column(db.Date, nullable=False)
    observacoes = db.Column(db.Text)
    data_registro = db.Column(db.DateTime, nullable=False, server_default=db.func.now())
