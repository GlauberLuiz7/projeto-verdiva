"""Registro de refeições pelo cliente (RF10) e acompanhamento pelo profissional (RF11).

Cada refeição guarda os alimentos (gramas ou medida caseira) e um resumo nutricional calculado
pela base de alimentos (origem BANCO_ALIMENTOS). O dia entra em historico_alimentar.
Registro por foto (RF09/RN05): /cliente/refeicoes/analisar-foto pede ao Gemini os alimentos e as
gramas, liga cada um à base e devolve para o cliente revisar; ao salvar com "analise_ia", a refeição
fica com origem INTELIGENCIA_ARTIFICIAL e a análise é registrada (ver services/ia_foto.py).
Com "foto" (o cliente deixou marcado "Enviar esta foto ao meu nutricionista"), a imagem fica em
foto_refeicao e o nutricionista dela pode vê-la no diário do cliente.
As respostas trazem o total do dia, o planejado no plano ativo e os últimos 7 dias.
"""

import base64
import binascii
import re
from datetime import date, datetime, timedelta, timezone

from flask import Blueprint, g, jsonify, request

from extensions import db
from models import (
    AlimentoIdentificado,
    AnaliseFotoRefeicao,
    Cliente,
    FotoRefeicao,
    HistoricoAlimentar,
    ItemPlanoAlimentar,
    ItemRefeicao,
    Refeicao,
    ResumoNutricionalRefeicao,
)
from routes.alimentos import alimentos_visiveis
from routes.autenticacao import _texto
from routes.comum import erro, json_body, plano_ativo, tratar_banco
from routes.planos import _texto_opcional, detalhar_itens, plano_dict, validar_itens
from security import papel_requerido
from services import ia_foto, nutricao
from validators import agora_brasilia, hoje_brasilia

refeicoes_bp = Blueprint("refeicoes", __name__)
DIAS_RESUMO = 7
LIMITE_FOTO_IA_BYTES = 3 * 1024 * 1024  # o navegador reduz a foto antes; a Vercel aceita até ~4,5 MB
_FOTO_IA_RE = re.compile(r"^data:(image/(?:jpeg|png|webp));base64,([A-Za-z0-9+/=]+)$")
LIMITE_FOTO_GUARDADA_BYTES = 1024 * 1024  # a foto guardada é reduzida no navegador (até 1024 px)
_FOTO_JPEG_RE = re.compile(r"^data:image/jpeg;base64,([A-Za-z0-9+/=]+)$")
_ASSINATURAS = {"image/jpeg": (b"\xff\xd8\xff",), "image/png": (b"\x89PNG",), "image/webp": (b"RIFF",)}


def _campos_item_refeicao(item):
    return dict(observacoes=_texto_opcional(item, "observacoes", 1000))


def _data_hora(data):
    valor = data.get("data_hora")
    if valor in (None, ""):
        return agora_brasilia().replace(second=0, microsecond=0)
    try:
        momento = datetime.fromisoformat(valor)
    except (TypeError, ValueError) as exc:
        raise ValueError("data_hora deve usar o formato AAAA-MM-DDTHH:MM.") from exc
    if momento.tzinfo is not None:
        momento = momento.replace(tzinfo=None)
    if momento > agora_brasilia() + timedelta(hours=1):
        raise ValueError("Não é possível registrar uma refeição no futuro.")
    if momento < agora_brasilia() - timedelta(days=365):
        raise ValueError("A data da refeição é antiga demais.")
    return momento


def _dia(texto):
    if not texto:
        return hoje_brasilia()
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
    # Só os ids (sem carregar as imagens): a foto vem depois, por /refeicoes/<id>/foto.
    com_foto = {
        id_refeicao for (id_refeicao,) in db.session.query(FotoRefeicao.id_refeicao)
        .filter(FotoRefeicao.id_refeicao.in_([r.id_refeicao for r in refeicoes]))
    } if refeicoes else set()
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
            # INTELIGENCIA_ARTIFICIAL = registrada a partir de foto (estimativa revisada pelo cliente).
            origem=resumos[refeicao.id_refeicao].origem_calculo if refeicao.id_refeicao in resumos else "BANCO_ALIMENTOS",
            tem_foto=refeicao.id_refeicao in com_foto,
        ))

    plano = plano_ativo(db.session.get(Cliente, id_cliente))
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
        plano = plano_ativo(db.session.get(Cliente, g.usuario_id))
        do_plano = [i.id_medida_caseira for i in ItemPlanoAlimentar.query.filter_by(id_plano=plano.id_plano)] if plano else []
        itens = validar_itens(data.get("itens"), _campos_item_refeicao, do_plano)
        token_ia = data.get("analise_ia")
        analise = ia_foto.ler_analise(token_ia, g.usuario_id) if token_ia else None
        foto = _foto_para_guardar(data.get("foto")) if data.get("foto") is not None else None
        if foto and not analise:
            raise ValueError("A foto só pode ser enviada em refeição registrada por foto.")
    except ValueError as exc:
        return erro(str(exc), 400)

    refeicao = Refeicao(id_cliente=g.usuario_id, nome_refeicao=nome, data_hora=momento, observacoes=observacoes)
    db.session.add(refeicao)
    db.session.flush()
    registros = [ItemRefeicao(id_refeicao=refeicao.id_refeicao, **item) for item in itens]
    db.session.add_all(registros)
    total = nutricao.somar(i["nutrientes"] for i in detalhar_itens(registros))
    origem = "INTELIGENCIA_ARTIFICIAL" if analise else "BANCO_ALIMENTOS"
    db.session.add(ResumoNutricionalRefeicao(id_refeicao=refeicao.id_refeicao, origem_calculo=origem, **total))
    if analise:
        _registrar_analise(refeicao.id_refeicao, analise, {i["id_alimento"] for i in itens}, foto_guardada=bool(foto))
    if foto:
        db.session.add(FotoRefeicao(id_refeicao=refeicao.id_refeicao, imagem=foto, criado_em=_agora_utc()))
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
    # Tudo que aponta para a refeição tem FK com ON DELETE RESTRICT: apaga antes, dos "filhos" para o "pai".
    # Refeição feita por foto também tem análise da IA (analise_foto_refeicao -> alimento_identificado).
    FotoRefeicao.query.filter_by(id_refeicao=id_refeicao).delete()
    ids_analise = [a.id_analise for a in AnaliseFotoRefeicao.query.filter_by(id_refeicao=id_refeicao)]
    if ids_analise:
        AlimentoIdentificado.query.filter(AlimentoIdentificado.id_analise.in_(ids_analise)).delete(synchronize_session=False)
        AnaliseFotoRefeicao.query.filter(AnaliseFotoRefeicao.id_analise.in_(ids_analise)).delete(synchronize_session=False)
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


def _resposta_foto(id_refeicao, id_cliente):
    """Foto da refeição como data URL, só se a refeição for do cliente informado."""
    refeicao = Refeicao.query.filter_by(id_refeicao=id_refeicao, id_cliente=id_cliente).first()
    foto = db.session.get(FotoRefeicao, id_refeicao) if refeicao else None
    if foto is None:
        return erro("Foto não encontrada.", 404)
    return jsonify(foto="data:image/jpeg;base64," + base64.b64encode(foto.imagem).decode("ascii")), 200


@refeicoes_bp.get("/cliente/refeicoes/<int:id_refeicao>/foto")
@papel_requerido("cliente")
@tratar_banco
def foto_da_minha_refeicao(id_refeicao):
    return _resposta_foto(id_refeicao, g.usuario_id)


@refeicoes_bp.get("/profissional/clientes/<int:id_cliente>/refeicoes/<int:id_refeicao>/foto")
@papel_requerido("nutricionista")
@tratar_banco
def foto_da_refeicao_do_cliente(id_cliente, id_refeicao):
    """O nutricionista vê a foto que o próprio cliente enviou (cliente de outro: 404)."""
    if not Cliente.query.filter_by(id_cliente=id_cliente, id_nutricionista=g.usuario_id).first():
        return erro("Cliente não encontrado.", 404)
    return _resposta_foto(id_refeicao, id_cliente)


# ---------------------------------------------------------------- registro por foto (IA)

def _agora_utc():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _foto_para_guardar(texto):
    """Foto que o cliente autorizou enviar ao nutricionista: JPEG (data URL) de até 1 MB."""
    achado = _FOTO_JPEG_RE.fullmatch(texto) if isinstance(texto, str) else None
    if not achado or len(achado.group(1)) > LIMITE_FOTO_GUARDADA_BYTES * 4 // 3 + 4:
        raise ValueError("Foto da refeição inválida ou grande demais (JPEG de até 1 MB).")
    try:
        imagem = base64.b64decode(achado.group(1), validate=True)
    except (binascii.Error, ValueError) as exc:
        raise ValueError("Foto da refeição inválida.") from exc
    if not imagem.startswith(b"\xff\xd8\xff") or len(imagem) > LIMITE_FOTO_GUARDADA_BYTES:
        raise ValueError("Foto da refeição inválida ou grande demais (JPEG de até 1 MB).")
    return imagem

def _foto_da_requisicao(data):
    """Foto como data URL (JPEG, PNG ou WebP), já reduzida pelo navegador. Devolve (bytes, tipo)."""
    texto = data.get("imagem")
    achado = _FOTO_IA_RE.fullmatch(texto) if isinstance(texto, str) else None
    if not achado:
        raise ValueError("Envie a foto da refeição (JPG, PNG ou WebP).")
    tipo, conteudo = achado.groups()
    if len(conteudo) > LIMITE_FOTO_IA_BYTES * 4 // 3 + 4:
        raise ValueError("A foto é grande demais.")
    try:
        imagem = base64.b64decode(conteudo, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise ValueError("Foto inválida.") from exc
    if not imagem.startswith(_ASSINATURAS[tipo]) or len(imagem) > LIMITE_FOTO_IA_BYTES:
        raise ValueError("Foto inválida ou grande demais.")
    return imagem, tipo


def _registrar_analise(id_refeicao, analise, ids_confirmados, foto_guardada=False):
    """Guarda o que a IA viu e o que o cliente confirmou (RN05). A foto, se autorizada, fica em foto_refeicao."""
    itens = analise.get("itens") or []
    confiancas = [i["confianca"] for i in itens if isinstance(i.get("confianca"), (int, float))]
    registro = AnaliseFotoRefeicao(
        id_refeicao=id_refeicao,
        caminho_imagem="foto_refeicao" if foto_guardada else "(foto não armazenada)",
        status_analise="CONCLUIDA",
        resultado_analise=dict(modelo=analise.get("modelo"), alimentos=itens),
        confianca_analise=round(100 * sum(confiancas) / len(confiancas), 2) if confiancas else None,
        data_conclusao=_agora_utc(),  # UTC, como NOW() do banco
    )
    db.session.add(registro)
    db.session.flush()
    for item in itens:
        if not item.get("id_alimento"):
            continue  # a IA viu, mas não houve alimento correspondente na base
        db.session.add(AlimentoIdentificado(
            id_analise=registro.id_analise,
            id_alimento=item["id_alimento"],
            quantidade_estimada=item.get("quantidade_g"),
            unidade_medida="g",
            confianca_identificacao=round(100 * item["confianca"], 2) if isinstance(item.get("confianca"), (int, float)) else None,
            status_confirmacao="CONFIRMADO" if item["id_alimento"] in ids_confirmados else "REJEITADO",
        ))


@refeicoes_bp.post("/cliente/refeicoes/analisar-foto")
@papel_requerido("cliente")
@tratar_banco
def analisar_foto():
    """Analisa a foto com a IA e devolve os alimentos para o cliente REVISAR (nada é salvo aqui)."""
    if not ia_foto.ia_configurada():
        return erro("A análise por foto ainda não está configurada no servidor.", 503)
    try:
        imagem, tipo = _foto_da_requisicao(json_body())
    except ValueError as exc:
        return erro(str(exc), 400)
    try:
        achados = ia_foto.chamar_gemini(imagem, tipo)
    except ia_foto.IAIndisponivel as exc:
        return erro(str(exc), 503)

    base = alimentos_visiveis()
    itens = []
    for achado in achados:
        sugestoes = ia_foto.sugerir_alimentos(achado["nome"], base)
        itens.append(dict(
            nome_ia=achado["nome"],
            quantidade_g=achado["quantidade_g"],
            confianca=achado["confianca"],
            sugestoes=sugestoes,
            id_alimento=sugestoes[0]["id"] if sugestoes else None,
        ))
    return jsonify(
        itens=itens,
        analise=ia_foto.assinar_analise(g.usuario_id, itens),
        aviso="Estimativa feita por inteligência artificial: confira os alimentos e as quantidades antes de salvar.",
    ), 200
