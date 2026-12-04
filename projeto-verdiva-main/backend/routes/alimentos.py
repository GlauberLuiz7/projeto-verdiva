"""Base de alimentos (RF07): consulta da TACO e de alimentos próprios, com nutrientes e medidas caseiras.

Visibilidade: todos veem os alimentos importados (TACO). Um alimento cadastrado por um profissional
só aparece para ele e para os clientes dele. Medidas caseiras também: cada profissional tem as suas.
"""

from decimal import Decimal, InvalidOperation

from flask import Blueprint, current_app, g, jsonify, request
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from extensions import db
from models import (
    Alimento,
    AlimentoNutriente,
    AlimentoPreparo,
    Cliente,
    FonteAlimento,
    MedidaCaseira,
    Nutricionista,
    Nutriente,
)
from routes.autenticacao import _texto
from routes.comum import erro, json_body, tratar_banco
from security import papel_requerido
from services.nutricao import resumo_por_100g

alimentos_bp = Blueprint("alimentos", __name__, url_prefix="/alimentos")
LIMITE_PAGINA = 30
# Nutrientes que o profissional pode informar ao cadastrar um alimento próprio (por 100 g).
NUTRIENTES_CADASTRO = (
    "Energia", "Proteína", "Carboidrato", "Lipídeos", "Fibra alimentar", "Colesterol",
    "Ácidos graxos saturados", "Cálcio", "Ferro", "Sódio", "Potássio", "Vitamina C",
)


LIMITE_MODO_PREPARO = 5000


def _dono_dos_alimentos_proprios():
    """Profissional cujos alimentos próprios o usuário logado pode ver.

    Alimento próprio é exclusivo de quem o criou: outros nutricionistas não o veem, não o abrem e não
    o usam em plano. Os clientes do autor também o veem, para o plano e o registro de refeições funcionarem.
    """
    if g.tipo_usuario == "nutricionista":
        return g.usuario_id
    cliente = db.session.get(Cliente, g.usuario_id)
    return cliente.id_nutricionista if cliente else None


def alimentos_visiveis():
    dono = _dono_dos_alimentos_proprios()
    filtro = Alimento.id_nutricionista.is_(None)
    if dono:
        filtro = db.or_(filtro, Alimento.id_nutricionista == dono)
    return Alimento.query.filter(filtro)


def _fontes():
    return {f.id_fonte: f for f in FonteAlimento.query.all()}


def _alimento_resumo(alimento, fontes, por_100g):
    fonte = fontes.get(alimento.id_fonte)
    return dict(
        id=alimento.id_alimento,
        nome=alimento.nome_alimento,
        categoria=alimento.tipo_alimento,
        estado_preparo=alimento.estado_preparo,
        fonte=fonte.nome_fonte if fonte else "Cadastro próprio",
        codigo_fonte=alimento.codigo_fonte,
        proprio=alimento.id_nutricionista is not None,
        por_100g=por_100g.get(alimento.id_alimento, {}),
    )


def _medida_dict(medida):
    return dict(id=medida.id_medida_caseira, descricao=medida.descricao, quantidade_g=float(medida.quantidade_g))


def medidas_visiveis():
    """Medidas caseiras que o usuário logado pode ver e usar: só as do profissional (para o cliente, as do
    nutricionista dele).

    Por quê: antes toda medida aparecia para todos; um profissional via e usava as medidas dos outros
    (inclusive uma errada de propósito) e não conseguia criar uma com o mesmo nome (achado da revisão).
    Medida sem autor (de conta excluída e ainda usada em plano/refeição antigos) não aparece para ninguém:
    se aparecesse para todos, quem sai poderia deixar medidas erradas "de herança" (revisão de segurança).
    Itens antigos que a usam continuam exibidos, porque a exibição não passa por aqui.
    """
    dono = _dono_dos_alimentos_proprios()
    if not dono:
        return MedidaCaseira.query.filter(db.false())
    return MedidaCaseira.query.filter(MedidaCaseira.id_nutricionista == dono)


def medidas_do_alimento(id_alimento):
    return medidas_visiveis().filter(MedidaCaseira.id_alimento == id_alimento).order_by(MedidaCaseira.quantidade_g).all()


@alimentos_bp.get("")
@papel_requerido("nutricionista", "cliente")
@tratar_banco
def buscar_alimentos():
    """?q= (todas as palavras precisam aparecer no nome; sem diferenciar acento no MySQL), ?categoria=, ?pagina=."""
    consulta = alimentos_visiveis()
    busca = (request.args.get("q") or "").strip()[:100]
    for palavra in busca.split():
        consulta = consulta.filter(Alimento.nome_alimento.ilike(f"%{palavra}%"))
    categoria = (request.args.get("categoria") or "").strip()
    if categoria:
        consulta = consulta.filter(Alimento.tipo_alimento == categoria)
    try:
        pagina = max(1, int(request.args.get("pagina", 1)))
    except ValueError:
        pagina = 1
    total = consulta.count()
    primeira = busca.split()[0] if busca else ""
    ordem = [db.case((Alimento.nome_alimento.ilike(f"{primeira}%"), 0), else_=1)] if primeira else []
    alimentos = (
        consulta.order_by(*ordem, Alimento.nome_alimento)
        .offset((pagina - 1) * LIMITE_PAGINA)
        .limit(LIMITE_PAGINA)
        .all()
    )
    fontes, por_100g = _fontes(), resumo_por_100g(a.id_alimento for a in alimentos)
    return jsonify(
        alimentos=[_alimento_resumo(a, fontes, por_100g) for a in alimentos],
        total=total,
        pagina=pagina,
        por_pagina=LIMITE_PAGINA,
    ), 200


@alimentos_bp.get("/categorias")
@papel_requerido("nutricionista", "cliente")
@tratar_banco
def listar_categorias():
    linhas = alimentos_visiveis().with_entities(Alimento.tipo_alimento).distinct().order_by(Alimento.tipo_alimento)
    return jsonify(categorias=[linha[0] for linha in linhas]), 200


@alimentos_bp.get("/nutrientes")
@papel_requerido("nutricionista")
@tratar_banco
def nutrientes_para_cadastro():
    nutrientes = Nutriente.query.filter(Nutriente.nome_nutriente.in_(NUTRIENTES_CADASTRO)).all()
    ordem = {nome: i for i, nome in enumerate(NUTRIENTES_CADASTRO)}
    nutrientes.sort(key=lambda n: ordem[n.nome_nutriente])
    return jsonify(nutrientes=[dict(nome=n.nome_nutriente, unidade=n.unidade_medida) for n in nutrientes]), 200


@alimentos_bp.get("/<int:id_alimento>")
@papel_requerido("nutricionista", "cliente")
@tratar_banco
def detalhar_alimento(id_alimento):
    alimento = alimentos_visiveis().filter(Alimento.id_alimento == id_alimento).first()
    if alimento is None:
        return erro("Alimento não encontrado.", 404)
    linhas = (
        db.session.query(Nutriente, AlimentoNutriente.quantidade)
        .join(AlimentoNutriente, AlimentoNutriente.id_nutriente == Nutriente.id_nutriente)
        .filter(AlimentoNutriente.id_alimento == id_alimento)
        .order_by(Nutriente.id_nutriente)
        .all()
    )
    fontes = _fontes()
    fonte = fontes.get(alimento.id_fonte)
    autor = db.session.get(Nutricionista, alimento.id_nutricionista) if alimento.id_nutricionista else None
    modo_preparo = _modo_preparo(alimento) if alimento.id_nutricionista else None
    dados = _alimento_resumo(alimento, fontes, resumo_por_100g([id_alimento]))
    dados.update(
        fonte_detalhe=(
            dict(nome=fonte.nome_fonte, versao=fonte.versao, url=fonte.url_origem) if fonte else None
        ),
        referencia=alimento.referencia,
        modo_preparo=modo_preparo,
        cadastrado_por=autor.nome if autor else None,
        nutrientes=[
            dict(nome=n.nome_nutriente, unidade=n.unidade_medida, categoria=n.categoria,
                 quantidade=float(q) if q is not None else None)
            for n, q in linhas
        ],
        medidas=[_medida_dict(m) for m in medidas_do_alimento(id_alimento)],
    )
    return jsonify(dados), 200


def _modo_preparo(alimento):
    """Texto do modo de preparo, ou None. Se a tabela ainda não existir no banco, não derruba o detalhe."""
    try:
        registro = db.session.get(AlimentoPreparo, alimento.id_alimento)
    except SQLAlchemyError:
        db.session.rollback()
        current_app.logger.warning("Tabela alimento_preparo indisponível (rode sql/004_alimento_preparo.sql)")
        return None
    return registro.modo_preparo if registro else None


def _valor_nutriente(valor, nome):
    if valor is None or (isinstance(valor, str) and not valor.strip()):
        return None
    if isinstance(valor, bool) or not isinstance(valor, (int, float, str)):
        raise ValueError(f"Valor inválido para {nome}.")
    try:
        numero = Decimal(str(valor).strip().replace(",", "."))
    except InvalidOperation as exc:
        raise ValueError(f"Valor inválido para {nome}.") from exc
    if not numero.is_finite() or numero < 0 or numero > 100000:
        raise ValueError(f"Valor inválido para {nome}.")
    return numero


@alimentos_bp.post("")
@papel_requerido("nutricionista")
@tratar_banco
def cadastrar_alimento():
    """Alimento próprio do profissional (ex.: receita, produto ou dado de outra tabela, com a referência)."""
    try:
        data = json_body()
        nome = _texto(data, "nome", 150)
        categoria = _texto(data, "categoria", 50)
        estado = _texto(data, "estado_preparo", 100, obrigatorio=False)
        referencia = _texto(data, "referencia", 255, obrigatorio=False)
        modo_preparo = _texto(data, "modo_preparo", LIMITE_MODO_PREPARO, obrigatorio=False)
        valores = data.get("nutrientes") or {}
        if not isinstance(valores, dict):
            raise ValueError("nutrientes deve ser um objeto {nome: valor por 100 g}.")
        desconhecidos = set(valores) - set(NUTRIENTES_CADASTRO)
        if desconhecidos:
            raise ValueError(f"Nutriente não aceito: {sorted(desconhecidos)[0]}.")
        valores = {nome_n: _valor_nutriente(v, nome_n) for nome_n, v in valores.items()}
        if valores.get("Energia") is None:
            raise ValueError("Informe ao menos a energia (kcal por 100 g).")
    except ValueError as exc:
        return erro(str(exc), 400)

    alimento = Alimento(
        tipo_alimento=categoria,
        nome_alimento=nome,
        estado_preparo=estado,
        referencia=referencia,
        id_nutricionista=g.usuario_id,
    )
    db.session.add(alimento)
    db.session.flush()
    ids = {n.nome_nutriente: n.id_nutriente for n in Nutriente.query.filter(Nutriente.nome_nutriente.in_(list(valores)))}
    for nome_n, valor in valores.items():
        if valor is not None and nome_n in ids:
            db.session.add(AlimentoNutriente(id_alimento=alimento.id_alimento, id_nutriente=ids[nome_n],
                                             quantidade=valor, base_quantidade_g=100))
    if modo_preparo:
        db.session.add(AlimentoPreparo(id_alimento=alimento.id_alimento, modo_preparo=modo_preparo))
    db.session.commit()
    return jsonify(_alimento_resumo(alimento, _fontes(), resumo_por_100g([alimento.id_alimento]))), 201


@alimentos_bp.post("/<int:id_alimento>/medidas")
@papel_requerido("nutricionista")
@tratar_banco
def cadastrar_medida(id_alimento):
    """Medida caseira do alimento, em gramas (ex.: "1 colher de sopa cheia" = 25 g)."""
    if alimentos_visiveis().filter(Alimento.id_alimento == id_alimento).first() is None:
        return erro("Alimento não encontrado.", 404)
    try:
        data = json_body()
        descricao = _texto(data, "descricao", 100)
        gramas = _valor_nutriente(data.get("quantidade_g"), "quantidade_g")
        if gramas is None or gramas <= 0 or gramas > 5000:
            raise ValueError("Informe quantos gramas tem a medida (entre 0 e 5000).")
    except ValueError as exc:
        return erro(str(exc), 400)
    repetida = medidas_visiveis().filter(MedidaCaseira.id_alimento == id_alimento,
                                         MedidaCaseira.descricao == descricao).first()
    if repetida:
        return erro("Este alimento já tem uma medida com essa descrição.", 409)
    medida = MedidaCaseira(id_alimento=id_alimento, descricao=descricao,
                           quantidade_g=gramas.quantize(Decimal("0.01")), id_nutricionista=g.usuario_id)
    db.session.add(medida)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return erro("Este alimento já tem uma medida com essa descrição.", 409)
    return jsonify(_medida_dict(medida)), 201
