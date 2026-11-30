"""Ações do próprio cliente sobre a sua conta."""

from flask import Blueprint, g, jsonify

from extensions import db
from models import CAMPOS_ANAMNESE, AnamneseNutricional, Cliente, MetaHidratacao
from routes.comum import avaliacoes_do_cliente, buscar_nutricionista, erro, json_body, meta_agua_dict, tratar_banco
from security import papel_requerido

cliente_bp = Blueprint("cliente", __name__, url_prefix="/cliente")


@cliente_bp.get("/avaliacoes")
@papel_requerido("cliente")
@tratar_banco
def minhas_avaliacoes():
    """Histórico de avaliações corporais do cliente logado (tela "Minha evolução").

    As observações ficam de fora: são anotações do profissional sobre a avaliação.
    """
    avaliacoes = avaliacoes_do_cliente(g.usuario_id)
    for avaliacao in avaliacoes:
        avaliacao.pop("observacoes", None)
    return jsonify(avaliacoes=avaliacoes), 200


@cliente_bp.patch("/nutricionista")
@papel_requerido("cliente")
@tratar_banco
def vincular_nutricionista():
    """Define (ou remove, com null) o nutricionista que acompanha o cliente logado."""
    try:
        data = json_body()
        if "id_nutricionista" not in data:
            raise ValueError("Informe id_nutricionista (inteiro ou null).")
        novo_id = data["id_nutricionista"]
        if novo_id is not None and (isinstance(novo_id, bool) or not isinstance(novo_id, int)):
            raise ValueError("id_nutricionista deve ser um inteiro ou nulo.")
    except ValueError as exc:
        return erro(str(exc), 400)

    profissional = None
    if novo_id is not None:
        profissional = buscar_nutricionista(novo_id)
        if not profissional:
            return erro("Nutricionista informado não encontrado.", 404)

    cliente = db.session.get(Cliente, g.usuario_id)
    if not cliente:
        return erro("Usuário não encontrado.", 404)
    cliente.id_nutricionista = novo_id
    db.session.commit()

    return jsonify(
        id_nutricionista=novo_id,
        nutricionista=(
            {"id": profissional.id_nutricionista, "nome": profissional.nome, "crn": profissional.crn}
            if profissional
            else None
        ),
    ), 200



@cliente_bp.get("/meta-agua")
@papel_requerido("cliente")
@tratar_banco
def minha_meta_agua():
    """Meta diária de água definida pelo profissional (tela inicial do cliente)."""
    return jsonify(meta=meta_agua_dict(db.session.get(MetaHidratacao, g.usuario_id))), 200


@cliente_bp.get("/anamnese")
@papel_requerido("cliente")
@tratar_banco
def minha_anamnese():
    """Anamnese mais recente do cliente logado, com a data (tela inicial do cliente).

    O campo "observacoes" fica de fora: é anotação interna do profissional (mesma regra das avaliações).
    """
    consulta = AnamneseNutricional.query.filter_by(id_cliente=g.usuario_id)
    ultima = consulta.order_by(AnamneseNutricional.data_anamnese.desc(), AnamneseNutricional.id_anamnese.desc()).first()
    if ultima is None:
        return jsonify(anamnese=None, total=0), 200
    campos = {campo: getattr(ultima, campo) for campo in CAMPOS_ANAMNESE if campo != "observacoes"}
    return jsonify(
        anamnese=dict(data=ultima.data_anamnese.isoformat() if ultima.data_anamnese else None, **campos),
        total=consulta.count(),
    ), 200

