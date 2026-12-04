"""Base de alimentos: fontes (TACO...), alimentos, nutrientes por 100 g e medidas caseiras."""

from extensions import db


class FonteAlimento(db.Model):
    __tablename__ = "fonte_alimento"

    id_fonte = db.Column(db.Integer, primary_key=True)
    nome_fonte = db.Column(db.String(50), nullable=False)
    versao = db.Column(db.String(50))
    url_origem = db.Column(db.String(500))
    data_importacao = db.Column(db.DateTime, nullable=False, server_default=db.func.now())


class Alimento(db.Model):
    __tablename__ = "alimento"
    __table_args__ = (db.UniqueConstraint("id_fonte", "codigo_fonte", name="uq_alimento_fonte_codigo"),)

    id_alimento = db.Column(db.Integer, primary_key=True)
    tipo_alimento = db.Column(db.String(50), nullable=False)  # categoria (ex.: "Cereais e derivados")
    nome_alimento = db.Column(db.String(150), nullable=False)
    id_fonte = db.Column(db.Integer, db.ForeignKey("fonte_alimento.id_fonte"))
    codigo_fonte = db.Column(db.String(50))  # número do alimento na fonte (ex.: TACO 1)
    estado_preparo = db.Column(db.String(100))
    # Preenchidos quando o alimento foi cadastrado por um profissional (sem fonte oficial importada).
    id_nutricionista = db.Column(db.Integer, db.ForeignKey("nutricionista.id_nutricionista"))
    referencia = db.Column(db.String(255))


class Nutriente(db.Model):
    __tablename__ = "nutriente"

    id_nutriente = db.Column(db.Integer, primary_key=True)
    nome_nutriente = db.Column(db.String(100), nullable=False, unique=True)
    unidade_medida = db.Column(db.String(20), nullable=False)
    categoria = db.Column(db.String(50))


class AlimentoNutriente(db.Model):
    __tablename__ = "alimento_nutriente"

    id_alimento = db.Column(db.Integer, db.ForeignKey("alimento.id_alimento"), primary_key=True)
    id_nutriente = db.Column(db.Integer, db.ForeignKey("nutriente.id_nutriente"), primary_key=True)
    quantidade = db.Column(db.Numeric(12, 5))  # NULL = não analisado na fonte
    base_quantidade_g = db.Column(db.Numeric(10, 2), nullable=False, default=100)


class MedidaCaseira(db.Model):
    __tablename__ = "medida_caseira"
    # Nome único por alimento **e por profissional** (migração 014): cada um tem as suas medidas.
    __table_args__ = (db.UniqueConstraint("id_alimento", "descricao", "id_nutricionista", name="uq_medida_alimento_descricao_autor"),)

    id_medida_caseira = db.Column(db.Integer, primary_key=True)
    id_alimento = db.Column(db.Integer, db.ForeignKey("alimento.id_alimento"), nullable=False)
    descricao = db.Column(db.String(100), nullable=False)  # ex.: "1 colher de sopa cheia"
    quantidade_g = db.Column(db.Numeric(10, 2), nullable=False)
    id_nutricionista = db.Column(db.Integer, db.ForeignKey("nutricionista.id_nutricionista"))
    data_criacao = db.Column(db.DateTime, nullable=False, server_default=db.func.now())



class AlimentoPreparo(db.Model):
    """Modo de preparo de um alimento próprio (receita), numa tabela à parte.

    Fica fora da tabela alimento de propósito: toda busca de alimentos (TACO inteira) lê alimento;
    se a coluna faltasse no banco, a busca quebraria para todos. Aqui, no pior caso, só o preparo falha.
    """

    __tablename__ = "alimento_preparo"

    id_alimento = db.Column(db.Integer, db.ForeignKey("alimento.id_alimento"), primary_key=True)
    modo_preparo = db.Column(db.Text, nullable=False)
