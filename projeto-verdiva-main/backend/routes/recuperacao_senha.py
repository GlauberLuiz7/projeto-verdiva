"""Recuperação de senha por código enviado ao e-mail.

Fluxo: /esqueci envia um código de 6 dígitos -> /verificar troca o código por um JWT de
redefinição (10 min, só serve para /redefinir) -> /redefinir grava a nova senha.

/esqueci responde igual exista ou não a conta, para não revelar e-mails cadastrados.
"""

import hashlib
import re
import secrets
from datetime import datetime, timedelta, timezone

from flask import Blueprint, current_app, jsonify
from flask_jwt_extended import create_access_token, get_jwt, get_jwt_identity, jwt_required
from werkzeug.security import generate_password_hash

from extensions import db
from models import Cliente, CodigoRecuperacaoSenha, Nutricionista
from routes.autenticacao import EMAIL_RE, _texto
from routes.comum import erro, json_body, tratar_banco
from services import limite_login
from services.codigos import codigo_confere, hash_codigo
from services.email_service import email_configurado, send_email

senha_bp = Blueprint("senha", __name__, url_prefix="/auth/senha")
MODELOS = {"cliente": Cliente, "nutricionista": Nutricionista}
VALIDADE_CODIGO = timedelta(minutes=15)
VALIDADE_TOKEN_REDEFINICAO = timedelta(minutes=10)
INTERVALO_ENTRE_CODIGOS = timedelta(seconds=60)
MAX_CODIGOS_POR_HORA = 5
MAX_TENTATIVAS = 5
PROPOSITO_REDEFINICAO = "redefinir_senha"
MENSAGEM_ENVIO = "Se houver uma conta com esse e-mail, enviamos um código de 6 dígitos. Ele vale por 15 minutos."


def _agora():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _email_e_tipo(data):
    email = _texto(data, "email", 255).lower()
    if not EMAIL_RE.fullmatch(email):
        raise ValueError("E-mail inválido.")
    tipo = data.get("tipo_usuario")
    if tipo is not None and tipo not in MODELOS:
        raise ValueError("tipo_usuario deve ser cliente ou nutricionista.")
    return email, tipo


def _buscar_conta(email, tipo):
    """Devolve (tipo, usuario) ou (None, None). Procura primeiro no tipo informado, depois nos outros.

    O tipo vem do botão marcado no login ("Sou profissional" já vem marcado). Um cliente que pede o
    código sem trocar para "Sou cliente" não era encontrado e o código nunca chegava. O e-mail é único
    em cada tabela, mas pode existir nas duas; nesse caso vale o tipo informado (ou cliente, sem tipo).
    """
    ordem = [tipo] + [t for t in MODELOS if t != tipo] if tipo else list(MODELOS)
    for tipo_conta in ordem:
        usuario = MODELOS[tipo_conta].query.filter_by(email=email).first()
        if usuario is not None:
            return tipo_conta, usuario
    return None, None


def _codigos_do_usuario(tipo, id_usuario):
    return CodigoRecuperacaoSenha.query.filter_by(tipo_usuario=tipo, id_usuario=id_usuario)


def _impressao_senha(hash_senha):
    """Muda quando a senha muda: assim o JWT de redefinição só pode ser usado uma vez."""
    return hashlib.sha256(hash_senha.encode()).hexdigest()[:16]


def _enviar_codigo(usuario, codigo):
    if not email_configurado():
        # Só chega aqui com FLASK_DEBUG ligado: permite testar o fluxo sem SMTP.
        current_app.logger.warning("MAIL_* não configurado. Código de recuperação para %s: %s", usuario.email, codigo)
        return
    minutos = int(VALIDADE_CODIGO.total_seconds() // 60)
    send_email(
        usuario.email,
        "Verdiva: código para redefinir sua senha",
        f"Olá, {usuario.nome}.\n\n"
        f"Seu código para redefinir a senha da Verdiva é: {codigo}\n\n"
        f"Ele vale por {minutos} minutos e só pode ser usado uma vez.\n"
        "Se você não pediu a redefinição, ignore este e-mail: sua senha continua a mesma.",
    )


@senha_bp.post("/esqueci")
@tratar_banco
def esqueci_senha():
    try:
        email, tipo = _email_e_tipo(json_body())
    except ValueError as exc:
        return erro(str(exc), 400)
    # Checado antes de procurar a conta, para a resposta não depender de o e-mail existir.
    if not email_configurado() and not current_app.debug:
        current_app.logger.error("Pedido de recuperação de senha sem MAIL_* configurado no .env")
        return erro("O envio de e-mail não está configurado no servidor.", 503)

    tipo, usuario = _buscar_conta(email, tipo)
    if usuario is None:
        return jsonify(mensagem=MENSAGEM_ENVIO), 200

    id_usuario = getattr(usuario, f"id_{tipo}")
    agora = _agora()
    recentes = (
        _codigos_do_usuario(tipo, id_usuario)
        .filter(CodigoRecuperacaoSenha.criado_em >= agora - timedelta(hours=1))
        .order_by(CodigoRecuperacaoSenha.criado_em.desc())
        .all()
    )
    # Limite de envio: ignora em silêncio (mesma resposta) para não revelar que a conta existe.
    if len(recentes) >= MAX_CODIGOS_POR_HORA or (recentes and recentes[0].criado_em > agora - INTERVALO_ENTRE_CODIGOS):
        return jsonify(mensagem=MENSAGEM_ENVIO), 200

    # Um código novo invalida os anteriores ainda não usados.
    _codigos_do_usuario(tipo, id_usuario).filter(CodigoRecuperacaoSenha.usado_em.is_(None)).update(
        {CodigoRecuperacaoSenha.usado_em: agora}, synchronize_session=False
    )
    codigo = f"{secrets.randbelow(10**6):06d}"
    db.session.add(
        CodigoRecuperacaoSenha(
            tipo_usuario=tipo,
            id_usuario=id_usuario,
            codigo_hash=hash_codigo(codigo),
            tentativas=0,
            criado_em=agora,
            expira_em=agora + VALIDADE_CODIGO,
        )
    )
    db.session.flush()
    try:
        _enviar_codigo(usuario, codigo)
    except Exception:  # SMTP fora do ar, senha de app errada etc.
        # O e-mail não saiu: desfaz o código novo (e a invalidação dos anteriores). Assim ele não
        # conta no limite de envios e a pessoa pode tentar de novo assim que o e-mail voltar.
        db.session.rollback()
        current_app.logger.exception("Falha ao enviar o e-mail de recuperação de senha")
        return erro("Não foi possível enviar o e-mail agora. Tente novamente em alguns minutos.", 503)
    db.session.commit()
    return jsonify(mensagem=MENSAGEM_ENVIO), 200


@senha_bp.post("/verificar")
@tratar_banco
def verificar_codigo():
    try:
        data = json_body()
        email, tipo = _email_e_tipo(data)
        codigo = data.get("codigo")
        if not isinstance(codigo, str) or not re.fullmatch(r"\d{6}", codigo.strip()):
            raise ValueError("O código deve ter 6 dígitos.")
        codigo = codigo.strip()
    except ValueError as exc:
        return erro(str(exc), 400)

    invalido = erro("Código inválido ou expirado. Peça um novo código.", 400)
    tipo, usuario = _buscar_conta(email, tipo)
    if usuario is None:
        return invalido
    id_usuario = getattr(usuario, f"id_{tipo}")
    agora = _agora()
    registro = (
        _codigos_do_usuario(tipo, id_usuario)
        .filter(CodigoRecuperacaoSenha.usado_em.is_(None), CodigoRecuperacaoSenha.expira_em > agora)
        .order_by(CodigoRecuperacaoSenha.criado_em.desc())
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

    registro.usado_em = agora
    db.session.commit()
    # Identidade "redefinir:..." e sem a claim tipo_usuario: o token não abre nenhuma área logada.
    token = create_access_token(
        identity=f"redefinir:{tipo}:{id_usuario}",
        additional_claims={"proposito": PROPOSITO_REDEFINICAO, "senha_fp": _impressao_senha(usuario.senha)},
        expires_delta=VALIDADE_TOKEN_REDEFINICAO,
    )
    # O tipo real da conta (pode diferir do botão marcado no login) para o login automático depois.
    return jsonify(token_redefinicao=token, tipo_usuario=tipo), 200


@senha_bp.post("/redefinir")
@jwt_required()
@tratar_banco
def redefinir_senha():
    claims = get_jwt()
    if claims.get("proposito") != PROPOSITO_REDEFINICAO:
        return erro("Token inválido para redefinir a senha.", 401)
    try:
        _, tipo, id_texto = get_jwt_identity().split(":")
        usuario = db.session.get(MODELOS[tipo], int(id_texto))
    except (AttributeError, KeyError, ValueError):
        return erro("Token inválido.", 401)
    if usuario is None or claims.get("senha_fp") != _impressao_senha(usuario.senha):
        return erro("Esta redefinição já foi usada. Peça um novo código.", 401)

    try:
        nova_senha = _texto(json_body(), "nova_senha", 255)
        if len(nova_senha) < 8:
            raise ValueError("A senha deve ter pelo menos 8 caracteres.")
    except ValueError as exc:
        return erro(str(exc), 400)

    usuario.senha = generate_password_hash(nova_senha)
    db.session.commit()
    limite_login.limpar_email(usuario.email)  # senha nova desbloqueia o login
    return jsonify(mensagem="Senha alterada. Entre com a nova senha."), 200
