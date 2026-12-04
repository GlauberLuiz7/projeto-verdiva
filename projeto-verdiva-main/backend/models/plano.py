"""Plano alimentar, seus itens (refeição, horário, alimento, quantidade) e o histórico de alterações."""

from extensions import db

STATUS_PLANO = ("RASCUNHO", "ATIVO", "CONCLUIDO", "CANCELADO")


class PlanoAlimentar(db.Model):
    __tablename__ = "plano_alimentar"

    id_plano = db.Column(db.Integer, primary_key=True)
    id_cliente = db.Column(db.Integer, db.ForeignKey("cliente.id_cliente"), nullable=False)
    id_nutricionista = db.Column(db.Integer, db.ForeignKey("nutricionista.id_nutricionista"), nullable=False)
    nome_plano = db.Column(db.String(100), nullable=False)
    data_inicio = db.Column(db.Date, nullable=False)
    data_fim = db.Column(db.Date)
    objetivo = db.Column(db.Text)
    orientacoes = db.Column(db.Text)
    status_plano = db.Column(db.String(10), nullable=False, default="RASCUNHO")
    data_criacao = db.Column(db.DateTime, nullable=False, server_default=db.func.now())


# Metas do dia: chave da API -> (rótulo, máximo aceito). As chaves são as mesmas do cálculo (services/nutricao).
METAS_PLANO = {
    "calorias": ("Calorias", 10000),
    "proteinas_g": ("Proteínas", 1000),
    "carboidratos_g": ("Carboidratos", 2000),
    "gorduras_g": ("Gorduras", 1000),
    "fibras_g": ("Fibras", 300),
}


class MetaNutricionalPlano(db.Model):
    """Metas diárias que a nutricionista define antes de montar o plano (todas opcionais).

    Tabela separada de plano_alimentar (como alimento_preparo): a leitura do plano não depende dela.
    """

    __tablename__ = "plano_meta_nutricional"

    id_plano = db.Column(db.Integer, db.ForeignKey("plano_alimentar.id_plano", ondelete="CASCADE"), primary_key=True)
    calorias = db.Column(db.Numeric(7, 1))
    proteinas_g = db.Column(db.Numeric(6, 1))
    carboidratos_g = db.Column(db.Numeric(6, 1))
    gorduras_g = db.Column(db.Numeric(6, 1))
    fibras_g = db.Column(db.Numeric(6, 1))
    atualizado_em = db.Column(db.DateTime, nullable=False)  # UTC, preenchido pelo backend


class ItemPlanoAlimentar(db.Model):
    __tablename__ = "item_plano_alimentar"

    id_item_plano = db.Column(db.Integer, primary_key=True)
    id_plano = db.Column(db.Integer, db.ForeignKey("plano_alimentar.id_plano"), nullable=False)
    id_alimento = db.Column(db.Integer, db.ForeignKey("alimento.id_alimento"), nullable=False)
    nome_refeicao = db.Column(db.String(50), nullable=False)
    # unidade_medida "g": quantidade em gramas; "medida": número de medidas caseiras (id_medida_caseira).
    quantidade = db.Column(db.Numeric(10, 2), nullable=False)
    unidade_medida = db.Column(db.String(20), nullable=False, default="g")
    id_medida_caseira = db.Column(db.Integer, db.ForeignKey("medida_caseira.id_medida_caseira"))
    horario = db.Column(db.Time)
    orientacao = db.Column(db.Text)


class HistoricoPlanoAlimentar(db.Model):
    __tablename__ = "historico_plano_alimentar"

    id_historico_plano = db.Column(db.Integer, primary_key=True)
    id_plano = db.Column(db.Integer, db.ForeignKey("plano_alimentar.id_plano"), nullable=False)
    id_nutricionista = db.Column(db.Integer, db.ForeignKey("nutricionista.id_nutricionista"), nullable=False)
    tipo_alteracao = db.Column(db.String(12), nullable=False)  # CRIACAO, EDICAO, ATIVACAO, CONCLUSAO, CANCELAMENTO
    descricao = db.Column(db.Text)
    data_alteracao = db.Column(db.DateTime, nullable=False, server_default=db.func.now())
