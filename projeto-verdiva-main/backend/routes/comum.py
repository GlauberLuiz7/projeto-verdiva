"""Helpers compartilhados pelas rotas.

Serializers usados por mais de um blueprint ficam aqui (e não em um arquivo de rotas) para
evitar que um blueprint importe outro e crie dependência circular.
"""

import base64
from datetime import timezone
from functools import wraps

from flask import current_app, jsonify, request
from sqlalchemy.exc import SQLAlchemyError

from extensions import db
from validators import normalizar_crn
from models import (
    LIMITES_MEDIDA,
    META_AGUA_MAXIMA,
    META_AGUA_MINIMA,
    AvaliacaoNutricional,
    HistoricoPlanoAlimentar,
    MedidaCorporal,
    Nutricionista,
    PlanoAlimentar,
)


def erro(mensagem, status):
    return jsonify(erro=mensagem), status


def json_body():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ValueError("Envie um objeto JSON válido.")
    return data


def tratar_banco(funcao):
    """Converte falhas do SQLAlchemy em 503 JSON, desfazendo a transação."""

    @wraps(funcao)
    def interno(*args, **kwargs):
        try:
            return funcao(*args, **kwargs)
        except SQLAlchemyError:
            db.session.rollback()
            current_app.logger.exception("Falha ao acessar o banco de dados")
            return erro("Não foi possível acessar o banco de dados.", 503)

    return interno


MSG_NUTRI_NAO_ENCONTRADO = "Nenhum nutricionista com esse CRN está cadastrado na Verdiva."


def nutricionista_por_crn(texto):
    """Nutricionista (com CRN) que o cliente pode escolher, achado SÓ pelo CRN; None se não houver.

    O cliente nunca escolhe pelo ID: com os IDs em sequência daria para percorrer todos os profissionais
    (a regra é "sem lista pública") e, vinculado, ver os alimentos próprios de qualquer um.
    Estudante não tem CRN e nunca é achado. CRN em formato inválido levanta ValueError (400).
    """
    if not isinstance(texto, str) or not texto.strip():
        raise ValueError("Informe o CRN do nutricionista.")
    crn = normalizar_crn(texto)
    return Nutricionista.query.filter_by(tipo_profissional="nutricionista", crn=crn).first()


def trocar_nutricionista(cliente, novo_id):
    """Muda o nutricionista do cliente e encerra os planos em aberto feitos pelo anterior.

    Plano ATIVO vira CONCLUIDO e RASCUNHO vira CANCELADO, com uma linha no histórico em nome do autor do
    plano. Por quê: o plano é de quem o fez (RN03); sem isso, o cliente seguia com o plano antigo como
    "ativo" e o novo profissional podia abrir e editar o plano do outro (achado da revisão de QA).
    """
    if cliente.id_nutricionista == novo_id:
        return
    motivo = "o cliente trocou de nutricionista." if novo_id else "o cliente removeu o vínculo com o nutricionista."
    abertos = PlanoAlimentar.query.filter(
        PlanoAlimentar.id_cliente == cliente.id_cliente,
        PlanoAlimentar.status_plano.in_(("ATIVO", "RASCUNHO")),
    )
    if novo_id is not None:
        abertos = abertos.filter(PlanoAlimentar.id_nutricionista != novo_id)
    for plano in abertos.all():
        ativo = plano.status_plano == "ATIVO"
        plano.status_plano = "CONCLUIDO" if ativo else "CANCELADO"
        db.session.add(HistoricoPlanoAlimentar(
            id_plano=plano.id_plano, id_nutricionista=plano.id_nutricionista,
            tipo_alteracao="CONCLUSAO" if ativo else "CANCELAMENTO", descricao=f"Encerrado: {motivo}",
        ))
    cliente.id_nutricionista = novo_id


def plano_ativo(cliente):
    """Plano ATIVO do cliente feito pelo nutricionista atual (planos de um nutricionista anterior não valem)."""
    if cliente is None or cliente.id_nutricionista is None:
        return None
    return PlanoAlimentar.query.filter_by(
        id_cliente=cliente.id_cliente, id_nutricionista=cliente.id_nutricionista, status_plano="ATIVO",
    ).first()



# ---------------------------------------------------------------- serializers compartilhados

def foto_data_url(imagem):
    """Foto do avatar (bytes JPEG) como data URL, pronta para <img src>."""
    return "data:image/jpeg;base64," + base64.b64encode(imagem).decode("ascii")


def iso_utc(momento):
    """datetime guardado em UTC sem fuso -> ISO 8601 com +00:00 (o navegador converte para o horário local)."""
    return momento.replace(tzinfo=timezone.utc).isoformat() if momento else None


def limites_meta_agua():
    return dict(minimo=float(META_AGUA_MINIMA), maximo=float(META_AGUA_MAXIMA))


def meta_agua_dict(meta):
    """Meta de água devolvida ao profissional e ao cliente (None se não houver)."""
    if not meta:
        return None
    return dict(litros=float(meta.litros), atualizado_em=iso_utc(meta.atualizado_em))


def _decimal(valor):
    return float(valor) if valor is not None else None


def avaliacao_dict(avaliacao, medida):
    peso, altura = _decimal(avaliacao.peso), _decimal(avaliacao.altura)
    dados = dict(
        id=avaliacao.id_avaliacao,
        data=iso_utc(avaliacao.data_avaliacao),
        peso=peso,
        altura=altura,
        imc=round(peso / (altura / 100) ** 2, 1) if peso and altura else None,
        observacoes=avaliacao.observacoes,
    )
    dados.update({campo: _decimal(getattr(medida, campo)) if medida else None for campo in LIMITES_MEDIDA})
    return dados


def avaliacoes_do_cliente(id_cliente):
    """Histórico de avaliações do cliente, da mais recente para a mais antiga (profissional e o próprio cliente)."""
    avaliacoes = (
        AvaliacaoNutricional.query.filter_by(id_cliente=id_cliente)
        .order_by(AvaliacaoNutricional.data_avaliacao.desc(), AvaliacaoNutricional.id_avaliacao.desc())
        .all()
    )
    ids = [a.id_avaliacao for a in avaliacoes]
    medidas = {m.id_avaliacao: m for m in MedidaCorporal.query.filter(MedidaCorporal.id_avaliacao.in_(ids)).all()} if ids else {}
    return [avaliacao_dict(a, medidas.get(a.id_avaliacao)) for a in avaliacoes]
