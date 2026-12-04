"""Registro das análises de foto feitas pela IA (tabelas que já existiam no schema desde o início).

analise_foto_refeicao: uma por refeição registrada a partir de foto (resultado bruto da IA em JSON).
alimento_identificado: cada alimento que a IA reconheceu e foi ligado à base, com o que o cliente fez:
CONFIRMADO (ficou na refeição) ou REJEITADO (removido ou trocado na revisão).
"""

from extensions import db


class AnaliseFotoRefeicao(db.Model):
    __tablename__ = "analise_foto_refeicao"

    id_analise = db.Column(db.Integer, primary_key=True)
    id_refeicao = db.Column(db.Integer, db.ForeignKey("refeicao.id_refeicao"), nullable=False)
    # "foto_refeicao" se o cliente enviou a foto ao nutricionista; senão "(foto não armazenada)".
    caminho_imagem = db.Column(db.String(500), nullable=False)
    status_analise = db.Column(db.String(12), nullable=False, default="CONCLUIDA")  # PENDENTE|PROCESSANDO|CONCLUIDA|ERRO
    resultado_analise = db.Column(db.JSON)
    confianca_analise = db.Column(db.Numeric(5, 2))  # 0 a 100
    data_envio = db.Column(db.DateTime, nullable=False, server_default=db.func.now())
    data_conclusao = db.Column(db.DateTime)


class AlimentoIdentificado(db.Model):
    __tablename__ = "alimento_identificado"

    id_identificacao = db.Column(db.Integer, primary_key=True)
    id_analise = db.Column(db.Integer, db.ForeignKey("analise_foto_refeicao.id_analise"), nullable=False)
    id_alimento = db.Column(db.Integer, db.ForeignKey("alimento.id_alimento"), nullable=False)
    quantidade_estimada = db.Column(db.Numeric(10, 2))
    unidade_medida = db.Column(db.String(20), nullable=False, default="g")
    confianca_identificacao = db.Column(db.Numeric(5, 2))  # 0 a 100
    status_confirmacao = db.Column(db.String(10), nullable=False, default="PENDENTE")  # PENDENTE|CONFIRMADO|REJEITADO
    data_identificacao = db.Column(db.DateTime, nullable=False, server_default=db.func.now())
