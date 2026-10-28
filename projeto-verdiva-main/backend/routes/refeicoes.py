"""Registro de refeições pelo cliente (RF10) e acompanhamento pelo profissional (RF11).

Cada refeição guarda os alimentos (gramas ou medida caseira) e um resumo nutricional calculado
pela base de alimentos (origem BANCO_ALIMENTOS). O dia entra em historico_alimentar.
As respostas trazem o total do dia, o planejado no plano ativo e os últimos 7 dias.
"""

from datetime import date, datetime, timedelta

from flask import Blueprint, g, jsonify, request

from extensions import db
from models import Cliente, HistoricoAlimentar, ItemRefeicao, PlanoAlimentar, Refeicao, ResumoNutricionalRefeicao
from routes.autenticacao import _texto
from routes.comum import erro, json_body, tratar_banco
from routes.planos import _texto_opcional, detalhar_itens, plano_dict, validar_itens
from security import papel_requerido
from services import nutricao

refeicoes_bp = Blueprint("refeicoes", __name__)
DIAS_RESUMO = 7


def _campos_item_refeicao(item):
    return dict(observacoes=_texto_opcional(item, "observacoes", 1000))


def _data_hora(data):
    valor = data.get("data_hora")
    if valor in (None, ""):
        return datetime.now().replace(second=0, microsecond=0)
    try:
        momento = datetime.fromisoformat(valor)
    except (TypeError, ValueError) as exc:
        raise ValueError("data_hora deve usar o formato AAAA-MM-DDTHH:MM.") from exc
    if momento.tzinfo is not None:
        momento = momento.replace(tzinfo=None)
    if momento > datetime.now() + timedelta(hours=1):
        raise ValueError("Não é possível registrar uma refeição no futuro.")
    if momento < datetime.now() - timedelta(days=365):
        raise ValueError("A data da refeição é antiga demais.")
    return momento


def _dia(texto):
    if not texto:
        return date.today()
    try:
        return date.fromisoformat(texto)
    except ValueError as exc:
        raise ValueError("data deve usar o formato AAAA-MM-DD.") from exc


def _refeicoes_do_periodo(id_cliente, inicio, fim):
    return (
        Refeicao.query.filter(
            Refeicao.id_cliente == id_cliente,
            Refeicao.data_hora >= datetime.combine(inicio, datetime.min.time()),
            Refeicao.data_hora < datetime.combine(fim + timedelta(days=1), datetime.min.time()),
        )
        .order_by(Refeicao.data_hora, Refeicao.id_refeicao)
        .all()
    )


def _resumos(refeicoes):
    ids = [r.id_refeicao for r in refeicoes]
    if not ids:
        return {}
    return {r.id_refeicao: r for r in ResumoNutricionalRefeicao.query.filter(ResumoNutricionalRefeicao.id_refeicao.in_(ids))}


def _resumo_dict(resumo):
    if resumo is None:
        return nutricao.somar([])
    return {chave: float(getattr(resumo, chave)) for chave in nutricao.RESUMO.values()}


def diario(id_cliente, dia):
    """Refeições do dia (com itens), total do dia, planejado no plano ativo e resumo dos últimos dias."""
    refeicoes = _refeicoes_do_periodo(id_cliente, dia, dia)
    itens = (
        ItemRefeicao.query.filter(ItemRefeicao.id_refeicao.in_([r.id_refeicao for r in refeicoes]))
        .order_by(ItemRefeicao.id_item_refeicao)
        .all()
    ) if refeicoes else []
    detalhes = dict(zip([i.id_item_refeicao for i in itens], detalhar_itens(itens)))
    resumos = _resumos(refeicoes)
    lista = []
    for refeicao in refeicoes:
        itens_da_refeicao = []
        for item in itens:
            if item.id_refeicao == refeicao.id_refeicao:
                detalhe = detalhes[item.id_item_refeicao]
                detalhe["observacoes"] = item.observacoes
                itens_da_refeicao.append(detalhe)
        lista.append(dict(
            id=refeicao.id_refeicao,
            nome_refeicao=refeicao.nome_refeicao,
            data_hora=refeicao.data_hora.isoformat(timespec="minutes"),
            observacoes=refeicao.observacoes,
            itens=itens_da_refeicao,
            total=_resumo_dict(resumos.get(refeicao.id_refeicao)),
        ))

    plano = PlanoAlimentar.query.filter_by(id_cliente=id_cliente, status_plano="ATIVO").first()
    inicio = dia - timedelta(days=DIAS_RESUMO - 1)
    periodo = _refeicoes_do_periodo(id_cliente, inicio, dia)
    resumos_periodo = _resumos(periodo)
    por_dia = {}
    for refeicao in periodo:
        por_dia.setdefault(refeicao.data_hora.date(), []).append(_resumo_dict(resumos_periodo.get(refeicao.id_refeicao)))
    ultimos = [
        dict(data=(inicio + timedelta(days=n)).isoformat(),
             refeicoes=len(por_dia.get(inicio + timedelta(days=n), [])),
             total=nutricao.somar(por_dia.get(inicio + timedelta(days=n), [])))
        for n in range(DIAS_RESUMO)
    ]
    return dict(
        data=dia.isoformat(),
        refeicoes=lista,
        total_dia=nutricao.somar(r["total"] for r in lista),
        planejado=plano_dict(plano, completo=False)["total_dia"] if plano else None,
        plano=plano.nome_plano if plano else None,
        ultimos_dias=ultimos,
    )


@refeicoes_bp.post("/cliente/refeicoes")
@papel_requerido("cliente")
@tratar_banco
def registrar_refeicao():
    try:
        data = json_body()
        nome = _texto(data, "nome_refeicao", 50)
        momento = _data_hora(data)
        observacoes = _texto_opcional(data, "observacoes", 2000)
        itens = validar_itens(data.get("itens"), _campos_item_refeicao)
    except ValueError as exc:
        return erro(str(exc), 400)

    refeicao = Refeicao(id_cliente=g.usuario_id, nome_refeicao=nome, data_hora=momento, observacoes=observacoes)
    db.session.add(refeicao)
    db.session.flush()
    registros = [ItemRefeicao(id_refeicao=refeicao.id_refeicao, **item) for item in itens]
    db.session.add_all(registros)
    total = nutricao.somar(i["nutrientes"] for i in detalhar_itens(registros))
    db.session.add(ResumoNutricionalRefeicao(id_refeicao=refeicao.id_refeicao, origem_calculo="BANCO_ALIMENTOS", **total))
    if not HistoricoAlimentar.query.filter_by(id_cliente=g.usuario_id, data_referencia=momento.date()).first():
        db.session.add(HistoricoAlimentar(id_cliente=g.usuario_id, data_referencia=momento.date()))
    db.session.commit()
    return jsonify(diario(g.usuario_id, momento.date())), 201


@refeicoes_bp.get("/cliente/refeicoes")
@papel_requerido("cliente")
@tratar_banco
def diario_do_cliente():
    try:
        dia = _dia(request.args.get("data"))
    except ValueError as exc:
        return erro(str(exc), 400)
    return jsonify(diario(g.usuario_id, dia)), 200


@refeicoes_bp.delete("/cliente/refeicoes/<int:id_refeicao>")
@papel_requerido("cliente")
@tratar_banco
def apagar_refeicao(id_refeicao):
    """O cliente pode apagar uma refeição que registrou errado."""
    refeicao = Refeicao.query.filter_by(id_refeicao=id_refeicao, id_cliente=g.usuario_id).first()
    if refeicao is None:
        return erro("Refeição não encontrada.", 404)
    dia = refeicao.data_hora.date()
    ItemRefeicao.query.filter_by(id_refeicao=id_refeicao).delete()
    ResumoNutricionalRefeicao.query.filter_by(id_refeicao=id_refeicao).delete()
    db.session.delete(refeicao)
    db.session.commit()
    return jsonify(diario(g.usuario_id, dia)), 200


@refeicoes_bp.get("/profissional/clientes/<int:id_cliente>/refeicoes")
@papel_requerido("nutricionista")
@tratar_banco
def diario_para_profissional(id_cliente):
    if not Cliente.query.filter_by(id_cliente=id_cliente, id_nutricionista=g.usuario_id).first():
        return erro("Cliente não encontrado.", 404)
    try:
        dia = _dia(request.args.get("data"))
    except ValueError as exc:
        return erro(str(exc), 400)
    return jsonify(diario(id_cliente, dia)), 200
