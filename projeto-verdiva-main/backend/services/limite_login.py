"""Limite de tentativas de login erradas (contra quem tenta adivinhar senhas).

- Por e-mail: 5 senhas erradas em 15 min bloqueiam aquele e-mail por 15 min.
- Por IP: 20 senhas erradas em 15 min bloqueiam aquele IP por 15 min (quem testa muitas contas).
- Bloqueado, o login responde 429 com os minutos restantes, sem nem conferir a senha.
- Login certo zera as falhas do e-mail; redefinir a senha ("Esqueci minha senha") desbloqueia o e-mail.
  Por quê: alguém pode errar de propósito para trancar a conta de outra pessoa; a recuperação é a saída.
- E-mail que não existe conta igual (a resposta não revela se a conta existe).
- Guardado no banco (tabela bloqueio_login), porque na Vercel cada pedido pode cair numa instância diferente.
- **Nunca derruba o login:** se a tabela faltar ou o banco falhar aqui, o login segue sem limite (fica no log).
"""

import hashlib
import math
from datetime import datetime, timedelta, timezone

from flask import current_app, request
from sqlalchemy.exc import SQLAlchemyError

from extensions import db
from models import BloqueioLogin

JANELA = timedelta(minutes=15)
BLOQUEIO = timedelta(minutes=15)
LIMITE_EMAIL = 5
LIMITE_IP = 20


def _agora():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _hash(texto):
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()


def _ip():
    # Na Vercel, x-real-ip / x-forwarded-for são preenchidos pela própria Vercel com o IP de quem acessou.
    bruto = request.headers.get("X-Real-IP") or (request.headers.get("X-Forwarded-For") or "").split(",")[0]
    return bruto.strip() or request.remote_addr or "desconhecido"


def _chaves(email):
    return [(f"email:{_hash(email)}", LIMITE_EMAIL), (f"ip:{_hash(_ip())}", LIMITE_IP)]


def minutos_bloqueado(email):
    """Minutos que faltam se o e-mail ou o IP estiver bloqueado; 0 se pode tentar."""
    try:
        agora = _agora()
        restante = timedelta(0)
        chaves = [chave for chave, _ in _chaves(email)]
        for registro in BloqueioLogin.query.filter(BloqueioLogin.chave.in_(chaves)):  # uma consulta só
            if registro.bloqueado_ate and registro.bloqueado_ate > agora:
                restante = max(restante, registro.bloqueado_ate - agora)
        return math.ceil(restante.total_seconds() / 60)
    except SQLAlchemyError:
        db.session.rollback()
        current_app.logger.exception("Limite de login indisponível (tabela bloqueio_login?); login segue sem limite")
        return 0


def registrar_falha(email):
    try:
        agora = _agora()
        for chave, limite in _chaves(email):
            registro = db.session.get(BloqueioLogin, chave)
            if registro is None:
                registro = BloqueioLogin(chave=chave, falhas=0, primeira_falha=agora)
                db.session.add(registro)
            elif agora - registro.primeira_falha > JANELA or (registro.bloqueado_ate and registro.bloqueado_ate <= agora):
                registro.falhas, registro.primeira_falha, registro.bloqueado_ate = 0, agora, None
            registro.falhas += 1
            if registro.falhas >= limite:
                registro.bloqueado_ate = agora + BLOQUEIO
        db.session.commit()
    except SQLAlchemyError:  # inclui duas falhas simultâneas criando a mesma linha: perde-se uma contagem
        db.session.rollback()
        current_app.logger.warning("Não foi possível registrar a falha de login", exc_info=True)


def limpar_email(email):
    """Zera as falhas do e-mail (login certo ou senha redefinida). Erro aqui não atrapalha quem chamou."""
    try:
        if BloqueioLogin.query.filter_by(chave=f"email:{_hash(email)}").delete():
            db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        current_app.logger.warning("Não foi possível limpar o bloqueio de login", exc_info=True)
