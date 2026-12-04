"""Profissional (nutricionista ou estudante) traz para a sua base um cliente que já tem conta.

O cliente precisa autorizar: /solicitar envia a ele, por e-mail, quem pediu o acompanhamento e um
código de 6 dígitos; o cliente passa o código ao profissional, que o informa em /confirmar.
Sem o código, o profissional não vê nem altera nada do cliente.

/solicitar responde igual exista ou não o e-mail, para não revelar quem é cliente da plataforma.
"""

import re
import secrets
from datetime import timedelta

from flask import Blueprint, current_app, g, jsonify

from extensions import db
from models import Cliente, CodigoVinculoCliente, Nutricionista
from routes.autenticacao import EMAIL_RE, _texto
from routes.comum import erro, json_body, trocar_nutricionista, tratar_banco
from routes.profissional import _clientes_com_ultima_avaliacao
from routes.recuperacao_senha import (
    INTERVALO_ENTRE_CODIGOS,
    MAX_CODIGOS_POR_HORA,
    MAX_TENTATIVAS,
    VALIDADE_CODIGO,
    _agora,
)
from security import papel_requerido
from services.codigos import codigo_confere, hash_codigo
from services.email_service import email_configurado, send_email

vinculo_bp = Blueprint("vinculo", __name__, url_prefix="/profissional/clientes/vincular")
MENSAGEM_ENVIO = (
    "Se houver um cliente com esse e-mail, enviamos a ele um código de 6 dígitos. "
    "Peça o código ao cliente para concluir o vínculo. Ele vale por 15 minutos."
)


def _email(data):
    email = _texto(data, "email", 255).lower()
    if not EMAIL_RE.fullmatch(email):
        raise ValueError("E-mail inválido.")
    return email


def _codigos(id_cliente):
    return CodigoVinculoCliente.query.filter_by(id_cliente=id_cliente, id_nutricionista=g.usuario_id)


def _descricao(profissional):
    return f"nutricionista, {profissional.crn}" if profissional.crn else "estudante de nutrição"


def _enviar_codigo(cliente, profissional, codigo):
    if not email_configurado():
        # Só chega aqui com FLASK_DEBUG ligado: permite testar o fluxo sem SMTP.
        current_app.logger.warning("MAIL_* não configurado. Código de vínculo para %s: %s", cliente.email, codigo)
        return
    atual = db.session.get(Nutricionista, cliente.id_nutricionista) if cliente.id_nutricionista else None
    troca = (
        f"Hoje você é acompanhado(a) por {atual.nome}. Se informar o código, passará a ser acompanhado(a) "
        f"por {profissional.nome}, e {atual.nome} deixará de ver seus dados.\n\n"
        if atual
        else ""
    )
    minutos = int(VALIDADE_CODIGO.total_seconds() // 60)
    send_email(
        cliente.email,
        "Verdiva: autorizar acompanhamento nutricional",
        f"Olá, {cliente.nome}.\n\n"
        f"{profissional.nome} ({_descricao(profissional)}) pediu para acompanhar você na Verdiva.\n"
        "Com a sua autorização, essa pessoa passa a ver seus dados de acompanhamento "
        "(cadastro, anamnese e avaliações) e a registrar novas informações.\n\n"
        f"{troca}"
        f"Se você concorda, informe a ela este código: {codigo}\n"
        f"Ele vale por {minutos} minutos.\n\n"
        "Se você não reconhece esse pedido, ignore este e-mail: nada muda na sua conta.",
    )


@vinculo_bp.post("/solicitar")
@papel_requerido("nutricionista")
@tratar_banco
def solicitar_vinculo():
    try:
        email = _email(json_body())
    except ValueError as exc:
        return erro(str(exc), 400)
    if not email_configurado() and not current_app.debug:
        current_app.logger.error("Pedido de vínculo sem MAIL_* configurado no .env")
        return erro("O envio de e-mail não está configurado no servidor.", 503)

    cliente = Cliente.query.filter_by(email=email).first()
    if cliente is None:
        return jsonify(mensagem=MENSAGEM_ENVIO), 200
    if cliente.id_nutricionista == g.usuario_id:
        return erro("Este cliente já está na sua base.", 409)

    agora = _agora()
    recentes = (
        _codigos(cliente.id_cliente)
        .filter(CodigoVinculoCliente.criado_em >= agora - timedelta(hours=1))
        .order_by(CodigoVinculoCliente.criado_em.desc())
        .all()
    )
    # Limite de envio: mesma resposta, para não revelar que o e-mail é de um cliente.
    if len(recentes) >= MAX_CODIGOS_POR_HORA or (recentes and recentes[0].criado_em > agora - INTERVALO_ENTRE_CODIGOS):
        return jsonify(mensagem=MENSAGEM_ENVIO), 200

    _codigos(cliente.id_cliente).filter(CodigoVinculoCliente.usado_em.is_(None)).update(
        {CodigoVinculoCliente.usado_em: agora}, synchronize_session=False
    )
    codigo = f"{secrets.randbelow(10**6):06d}"
    db.session.add(
        CodigoVinculoCliente(
            id_cliente=cliente.id_cliente,
            id_nutricionista=g.usuario_id,
            codigo_hash=hash_codigo(codigo),
            tentativas=0,
            criado_em=agora,
            expira_em=agora + VALIDADE_CODIGO,
        )
    )
    db.session.flush()
    try:
        _enviar_codigo(cliente, db.session.get(Nutricionista, g.usuario_id), codigo)
    except Exception:  # SMTP fora do ar, senha de app errada etc.
        # O e-mail não saiu: o código não vale nem conta no limite de envios (ver recuperacao_senha.py).
        db.session.rollback()
        current_app.logger.exception("Falha ao enviar o e-mail de vínculo de cliente")
        return erro("Não foi possível enviar o e-mail agora. Tente novamente em alguns minutos.", 503)
    db.session.commit()
    return jsonify(mensagem=MENSAGEM_ENVIO), 200


@vinculo_bp.post("/confirmar")
@papel_requerido("nutricionista")
@tratar_banco
def confirmar_vinculo():
    try:
        data = json_body()
        email = _email(data)
        codigo = data.get("codigo")
        if not isinstance(codigo, str) or not re.fullmatch(r"\d{6}", codigo.strip()):
            raise ValueError("O código deve ter 6 dígitos.")
        codigo = codigo.strip()
    except ValueError as exc:
        return erro(str(exc), 400)

    invalido = erro("Código inválido ou expirado. Peça um novo código.", 400)
    cliente = Cliente.query.filter_by(email=email).first()
    if cliente is None:
        return invalido
    registro = (
        _codigos(cliente.id_cliente)
        .filter(CodigoVinculoCliente.usado_em.is_(None), CodigoVinculoCliente.expira_em > _agora())
        .order_by(CodigoVinculoCliente.criado_em.desc())
        .first()
    )
    if registro is None or registro.tentativas >= MAX_TENTATIVAS:
        return invalido
    if not codigo_confere(registro.codigo_hash, codigo):
        registro.tentativas += 1
        db.session.commit()
        restantes = MAX_TENTATIVAS - registro.tentativas
        if not restantes:
            return erro("Código incorreto. As tentativas acabaram; peça um novo código.", 400)
        return erro(f"Código incorreto. Você ainda tem {restantes} tentativa(s).", 400)

    registro.usado_em = _agora()
    trocar_nutricionista(cliente, g.usuario_id)
    db.session.commit()
    return jsonify(_clientes_com_ultima_avaliacao([cliente])[0]), 200
