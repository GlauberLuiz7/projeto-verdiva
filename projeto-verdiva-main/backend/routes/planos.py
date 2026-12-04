"""Plano alimentar (RF08): refeições, horários, alimentos, quantidades/medidas e orientações.

RN03: só o profissional responsável (o vinculado ao cliente) cria ou altera planos desse cliente.
Cada alteração fica em historico_plano_alimentar. Um cliente tem no máximo um plano ATIVO.
"""

from datetime import date, datetime, time, timezone
from decimal import Decimal, InvalidOperation

from flask import Blueprint, g, jsonify

from extensions import db
from models import (
    METAS_PLANO,
    STATUS_PLANO,
    Alimento,
    Cliente,
    HistoricoPlanoAlimentar,
    ItemPlanoAlimentar,
    MedidaCaseira,
    MetaNutricionalPlano,
    Nutricionista,
    PlanoAlimentar,
)
from routes.alimentos import alimentos_visiveis, medidas_visiveis
from routes.autenticacao import _texto
from routes.comum import erro, iso_utc, json_body, plano_ativo, tratar_banco
from security import papel_requerido
from services import nutricao
from validators import hoje_brasilia

planos_bp = Blueprint("planos", __name__)
LIMITE_TEXTO = 5000
MAX_ITENS = 200
TRANSICOES = {"ATIVO": "ATIVACAO", "CONCLUIDO": "CONCLUSAO", "CANCELADO": "CANCELAMENTO"}


# ---------------------------------------------------------------- itens (compartilhado com refeições)


def validar_itens(lista, campos_extras, medidas_ja_usadas=()):
    """Valida a lista de itens (alimento + quantidade em g ou em medida caseira).

    `campos_extras(item)` valida os campos próprios de cada tipo (ex.: refeição e horário no plano)
    e devolve um dict. Devolve a lista de dicts prontos para criar os registros.
    `medidas_ja_usadas`: ids de medidas aceitas além das do usuário, porque o registro de origem já as usa
    (o plano sendo editado; o plano ativo, na refeição). Cobre medidas de outro profissional usadas antes de
    04/12/2026 e as que ficaram sem autor: sem isso, o plano antigo não podia ser salvo de novo.
    """
    if not isinstance(lista, list) or not lista:
        raise ValueError("Adicione ao menos um alimento.")
    if len(lista) > MAX_ITENS:
        raise ValueError(f"No máximo {MAX_ITENS} alimentos.")
    ids = []
    for item in lista:
        if not isinstance(item, dict):
            raise ValueError("Cada item deve ser um objeto JSON.")
        id_alimento = item.get("id_alimento")
        if isinstance(id_alimento, bool) or not isinstance(id_alimento, int):
            raise ValueError("Escolha o alimento de cada item.")
        ids.append(id_alimento)
    visiveis = {a.id_alimento for a in alimentos_visiveis().filter(Alimento.id_alimento.in_(ids))}
    if set(ids) - visiveis:
        raise ValueError("Algum alimento escolhido não existe ou não está disponível para você.")
    medidas = {}
    for m in medidas_visiveis().filter(MedidaCaseira.id_alimento.in_(ids)):  # só as que o usuário pode usar
        medidas.setdefault(m.id_alimento, set()).add(m.id_medida_caseira)
    extras = {i for i in medidas_ja_usadas if i is not None}
    if extras:
        for m in MedidaCaseira.query.filter(MedidaCaseira.id_medida_caseira.in_(extras), MedidaCaseira.id_alimento.in_(ids)):
            medidas.setdefault(m.id_alimento, set()).add(m.id_medida_caseira)

    validados = []
    for item in lista:
        quantidade, unidade, id_medida = nutricao.validar_quantidade(item, medidas.get(item["id_alimento"], set()))
        validados.append(dict(id_alimento=item["id_alimento"], quantidade=quantidade, unidade_medida=unidade,
                              id_medida_caseira=id_medida, **campos_extras(item)))
    return validados


def detalhar_itens(itens):
    """Itens com nome do alimento, medida, peso em gramas e nutrientes calculados."""
    alimentos = {a.id_alimento: a for a in Alimento.query.filter(Alimento.id_alimento.in_([i.id_alimento for i in itens]))} if itens else {}
    medidas = nutricao.medidas_por_id(i.id_medida_caseira for i in itens)
    por_100g = nutricao.resumo_por_100g(i.id_alimento for i in itens)
    resultado = []
    for item in itens:
        medida = medidas.get(item.id_medida_caseira)
        peso = nutricao.gramas(item.quantidade, item.unidade_medida, medida)
        alimento = alimentos.get(item.id_alimento)
        resultado.append(dict(
            id_alimento=item.id_alimento,
            alimento=alimento.nome_alimento if alimento else "(alimento removido)",
            quantidade=float(item.quantidade),
            unidade_medida=item.unidade_medida,
            id_medida_caseira=item.id_medida_caseira,
            medida=medida.descricao if medida else None,
            gramas=round(peso, 1) if peso is not None else None,
            nutrientes=nutricao.nutrientes_do_item(por_100g.get(item.id_alimento, {}), peso),
        ))
    return resultado


# ---------------------------------------------------------------- plano


def _texto_opcional(data, campo, maximo=LIMITE_TEXTO):
    valor = data.get(campo)
    if valor is None:
        return None
    if not isinstance(valor, str):
        raise ValueError(f"Campo inválido: {campo}.")
    valor = valor.strip()
    if len(valor) > maximo:
        raise ValueError(f"Campo excede {maximo} caracteres: {campo}.")
    return valor or None


def _data(data, campo, padrao=None):
    valor = data.get(campo)
    if valor in (None, ""):
        return padrao
    try:
        return date.fromisoformat(valor)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{campo} deve usar o formato AAAA-MM-DD.") from exc


def _campos_item_plano(item):
    nome_refeicao = _texto(item, "nome_refeicao", 50)
    horario = item.get("horario")
    if horario in (None, ""):
        horario = None
    else:
        try:
            horario = time.fromisoformat(horario)
        except (TypeError, ValueError) as exc:
            raise ValueError("O horário deve usar o formato HH:MM.") from exc
    return dict(nome_refeicao=nome_refeicao, horario=horario, orientacao=_texto_opcional(item, "orientacao", 1000))


def _cabecalho(data):
    inicio = _data(data, "data_inicio", hoje_brasilia())
    fim = _data(data, "data_fim")
    if fim and fim < inicio:
        raise ValueError("A data de fim não pode ser antes da data de início.")
    return dict(
        nome_plano=_texto(data, "nome_plano", 100),
        data_inicio=inicio,
        data_fim=fim,
        objetivo=_texto_opcional(data, "objetivo"),
        orientacoes=_texto_opcional(data, "orientacoes"),
    )


def _metas(data):
    """Metas diárias do corpo da requisição: {"calorias": 1800, "proteinas_g": 90, ...}.

    Devolve None quando a chave "metas" não veio (na edição, mantém as atuais), {} para remover
    e, senão, o dict com cada meta (Decimal ou None). Campo vazio = sem meta para aquele nutriente.
    """
    if "metas" not in data:
        return None
    metas = data.get("metas")
    if metas is None:
        return {}
    if not isinstance(metas, dict):
        raise ValueError("metas deve ser um objeto JSON.")
    resultado = {}
    for chave, (rotulo, maximo) in METAS_PLANO.items():
        valor = metas.get(chave)
        if valor is None or (isinstance(valor, str) and not valor.strip()):
            continue
        if isinstance(valor, bool):
            raise ValueError(f"Meta inválida: {rotulo}.")
        try:
            numero = Decimal(str(valor).strip().replace(",", "."))
        except InvalidOperation as exc:
            raise ValueError(f"Meta inválida: {rotulo}. Use só números.") from exc
        if not numero.is_finite() or numero <= 0 or numero > maximo:
            raise ValueError(f"Meta inválida: {rotulo}. Informe um valor maior que 0 e até {maximo}.")
        resultado[chave] = numero.quantize(Decimal("0.1"))
    return resultado


def _gravar_metas(plano, metas):
    """Grava (ou apaga, se vazias) as metas do plano. None = não mexe."""
    if metas is None:
        return
    atual = db.session.get(MetaNutricionalPlano, plano.id_plano)
    if not metas:
        if atual is not None:
            db.session.delete(atual)
        return
    if atual is None:
        atual = MetaNutricionalPlano(id_plano=plano.id_plano)
        db.session.add(atual)
    for chave in METAS_PLANO:
        setattr(atual, chave, metas.get(chave))
    atual.atualizado_em = datetime.now(timezone.utc).replace(tzinfo=None)


def _metas_dict(plano):
    meta = db.session.get(MetaNutricionalPlano, plano.id_plano)
    if meta is None:
        return None
    return {chave: float(getattr(meta, chave)) if getattr(meta, chave) is not None else None for chave in METAS_PLANO}


def _registrar(plano, tipo, descricao=None):
    db.session.add(HistoricoPlanoAlimentar(id_plano=plano.id_plano, id_nutricionista=g.usuario_id,
                                           tipo_alteracao=tipo, descricao=descricao))


def _ativar(plano):
    """Ativa o plano e conclui o que estava ativo antes para o mesmo cliente."""
    anteriores = PlanoAlimentar.query.filter(
        PlanoAlimentar.id_cliente == plano.id_cliente,
        PlanoAlimentar.status_plano == "ATIVO",
        PlanoAlimentar.id_plano != plano.id_plano,
    ).all()
    for anterior in anteriores:
        anterior.status_plano = "CONCLUIDO"
        _registrar(anterior, "CONCLUSAO", f"Substituído pelo plano “{plano.nome_plano}”.")
    plano.status_plano = "ATIVO"
    _registrar(plano, "ATIVACAO")


def _refeicoes(itens_db):
    """Agrupa os itens por refeição (ordem por horário), com o total de cada refeição."""
    detalhes = detalhar_itens(itens_db)
    grupos = {}
    for item_db, item in zip(itens_db, detalhes):
        item.update(orientacao=item_db.orientacao)
        grupo = grupos.setdefault(item_db.nome_refeicao, dict(
            nome=item_db.nome_refeicao,
            horario=item_db.horario.strftime("%H:%M") if item_db.horario else None,
            itens=[],
        ))
        grupo["itens"].append(item)
    refeicoes = sorted(grupos.values(), key=lambda r: (r["horario"] is None, r["horario"] or ""))
    for refeicao in refeicoes:
        refeicao["total"] = nutricao.somar(i["nutrientes"] for i in refeicao["itens"])
    return refeicoes


def plano_dict(plano, completo=True):
    itens = (
        ItemPlanoAlimentar.query.filter_by(id_plano=plano.id_plano).order_by(ItemPlanoAlimentar.id_item_plano).all()
    )
    refeicoes = _refeicoes(itens)
    autor = db.session.get(Nutricionista, plano.id_nutricionista)
    dados = dict(
        id=plano.id_plano,
        id_cliente=plano.id_cliente,
        nome_plano=plano.nome_plano,
        data_inicio=plano.data_inicio.isoformat(),
        data_fim=plano.data_fim.isoformat() if plano.data_fim else None,
        objetivo=plano.objetivo,
        orientacoes=plano.orientacoes,
        status=plano.status_plano,
        profissional=autor.nome if autor else None,
        total_dia=nutricao.somar(r["total"] for r in refeicoes),
        total_itens=len(itens),
        metas=_metas_dict(plano),
    )
    if completo:
        historico = (
            HistoricoPlanoAlimentar.query.filter_by(id_plano=plano.id_plano)
            .order_by(HistoricoPlanoAlimentar.data_alteracao.desc(), HistoricoPlanoAlimentar.id_historico_plano.desc())
            .all()
        )
        nomes = {n.id_nutricionista: n.nome for n in Nutricionista.query.filter(
            Nutricionista.id_nutricionista.in_({h.id_nutricionista for h in historico}))} if historico else {}
        dados.update(
            refeicoes=refeicoes,
            historico=[dict(tipo=h.tipo_alteracao, descricao=h.descricao, por=nomes.get(h.id_nutricionista),
                            data=iso_utc(h.data_alteracao)) for h in historico],
        )
    return dados


def _meu_cliente(id_cliente):
    return Cliente.query.filter_by(id_cliente=id_cliente, id_nutricionista=g.usuario_id).first()


def _meu_plano(id_plano):
    """Plano feito pelo profissional logado para um cliente ainda vinculado a ele (RN03); outro caso, 404.

    Conferir o autor impede que o nutricionista novo do cliente abra ou edite o plano do anterior.
    """
    plano = db.session.get(PlanoAlimentar, id_plano)
    if plano is None or plano.id_nutricionista != g.usuario_id or _meu_cliente(plano.id_cliente) is None:
        return None
    return plano


def _gravar_itens(plano, itens):
    ItemPlanoAlimentar.query.filter_by(id_plano=plano.id_plano).delete()
    for item in itens:
        db.session.add(ItemPlanoAlimentar(id_plano=plano.id_plano, **item))


@planos_bp.get("/profissional/planos")
@papel_requerido("nutricionista")
@tratar_banco
def listar_meus_planos():
    """Planos de todos os clientes vinculados (para a página "Planos alimentares")."""
    clientes = {c.id_cliente: c for c in Cliente.query.filter_by(id_nutricionista=g.usuario_id)}
    planos = (
        PlanoAlimentar.query.filter(PlanoAlimentar.id_cliente.in_(list(clientes)),
                                    PlanoAlimentar.id_nutricionista == g.usuario_id)
        .order_by(PlanoAlimentar.data_criacao.desc(), PlanoAlimentar.id_plano.desc())
        .all()
    ) if clientes else []
    resposta = []
    for plano in planos:
        dados = plano_dict(plano, completo=False)
        dados["cliente"] = clientes[plano.id_cliente].nome
        resposta.append(dados)
    return jsonify(planos=resposta), 200


@planos_bp.get("/profissional/clientes/<int:id_cliente>/planos")
@papel_requerido("nutricionista")
@tratar_banco
def listar_planos_do_cliente(id_cliente):
    if _meu_cliente(id_cliente) is None:
        return erro("Cliente não encontrado.", 404)
    planos = (
        PlanoAlimentar.query.filter_by(id_cliente=id_cliente, id_nutricionista=g.usuario_id)
        .order_by(PlanoAlimentar.data_criacao.desc(), PlanoAlimentar.id_plano.desc())
        .all()
    )
    return jsonify(planos=[plano_dict(p, completo=False) for p in planos]), 200


@planos_bp.post("/profissional/clientes/<int:id_cliente>/planos")
@papel_requerido("nutricionista")
@tratar_banco
def criar_plano(id_cliente):
    if _meu_cliente(id_cliente) is None:
        return erro("Cliente não encontrado.", 404)
    try:
        data = json_body()
        cabecalho = _cabecalho(data)
        metas = _metas(data)
        itens = validar_itens(data.get("itens"), _campos_item_plano)
    except ValueError as exc:
        return erro(str(exc), 400)
    plano = PlanoAlimentar(id_cliente=id_cliente, id_nutricionista=g.usuario_id, status_plano="RASCUNHO", **cabecalho)
    db.session.add(plano)
    db.session.flush()
    _gravar_itens(plano, itens)
    _gravar_metas(plano, metas)
    _registrar(plano, "CRIACAO", f"{len(itens)} alimento(s).")
    if data.get("ativar") is True:
        _ativar(plano)
    db.session.commit()
    return jsonify(plano_dict(plano)), 201


@planos_bp.get("/profissional/planos/<int:id_plano>")
@papel_requerido("nutricionista")
@tratar_banco
def obter_plano(id_plano):
    plano = _meu_plano(id_plano)
    if plano is None:
        return erro("Plano não encontrado.", 404)
    return jsonify(plano_dict(plano)), 200


@planos_bp.put("/profissional/planos/<int:id_plano>")
@papel_requerido("nutricionista")
@tratar_banco
def editar_plano(id_plano):
    plano = _meu_plano(id_plano)
    if plano is None:
        return erro("Plano não encontrado.", 404)
    if plano.status_plano in ("CONCLUIDO", "CANCELADO"):
        return erro("Plano concluído ou cancelado não pode ser editado. Crie um novo plano.", 409)
    try:
        data = json_body()
        cabecalho = _cabecalho(data)
        metas = _metas(data)
        ja_usadas = [i.id_medida_caseira for i in ItemPlanoAlimentar.query.filter_by(id_plano=plano.id_plano)]
        itens = validar_itens(data.get("itens"), _campos_item_plano, ja_usadas)
    except ValueError as exc:
        return erro(str(exc), 400)
    for campo, valor in cabecalho.items():
        setattr(plano, campo, valor)
    _gravar_itens(plano, itens)
    _gravar_metas(plano, metas)
    _registrar(plano, "EDICAO", f"Plano salvo com {len(itens)} alimento(s).")
    db.session.commit()
    return jsonify(plano_dict(plano)), 200


@planos_bp.post("/profissional/planos/<int:id_plano>/status")
@papel_requerido("nutricionista")
@tratar_banco
def mudar_status(id_plano):
    plano = _meu_plano(id_plano)
    if plano is None:
        return erro("Plano não encontrado.", 404)
    try:
        status = json_body().get("status")
        if status not in TRANSICOES:
            raise ValueError("status deve ser ATIVO, CONCLUIDO ou CANCELADO.")
    except ValueError as exc:
        return erro(str(exc), 400)
    if plano.status_plano in ("CONCLUIDO", "CANCELADO"):
        return erro("Este plano já foi encerrado.", 409)
    if status == plano.status_plano:
        return jsonify(plano_dict(plano)), 200
    if status == "ATIVO":
        _ativar(plano)
    else:
        plano.status_plano = status
        _registrar(plano, TRANSICOES[status])
    db.session.commit()
    return jsonify(plano_dict(plano)), 200


@planos_bp.get("/cliente/plano")
@papel_requerido("cliente")
@tratar_banco
def plano_do_cliente():
    """Plano ATIVO do cliente logado (ou null). O cliente só lê: quem altera é o profissional (RN03)."""
    plano = plano_ativo(db.session.get(Cliente, g.usuario_id))
    if plano is None:
        return jsonify(plano=None), 200
    dados = plano_dict(plano)
    dados.pop("historico", None)
    return jsonify(plano=dados), 200


assert set(TRANSICOES) <= set(STATUS_PLANO)
