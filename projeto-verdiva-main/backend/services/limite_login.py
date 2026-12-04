"""Limite de tentativas de login erradas (contra quem tenta adivinhar senhas).

- Por e-mail: 5 senhas erradas em 15 min bloqueiam aquele e-mail por 15 min. Login certo zera; redefinir a
  senha ("Esqueci minha senha") desbloqueia (saída para quem teve a conta trancada de propósito).
- Por IP (rede): 100 senhas erradas em 15 min bloqueiam aquele IP por 15 min. É só contra ataque em massa
  (um robô testando muitas contas). Era 20: numa rede compartilhada (Wi-Fi da faculdade, operadora com CGNAT)
  poucas pessoas errando travavam todo mundo, e redefinir a senha não ajudava (revisão de QA/segurança).
  O bloqueio da rede vale também para a senha certa: se a senha certa passasse, o robô continuaria testando
  e saberia quando acertou. A mensagem é diferente da do e-mail e não manda redefinir a senha.
- Bloqueado, o login responde 429 com os minutos restantes, sem nem conferir a senha.
- E-mail que não existe conta igual (a resposta não revela se a conta existe).
- A chave do e-mail ignora maiúsculas e acentos ("Ána@" = "ana@"), como o banco (collation _ai_ci) faz ao
  procurar a conta; senão cada grafia tinha um contador próprio e o limite era contornável.
- IP: o último endereço do X-Forwarded-For, que a Vercel grava (e sobrescreve, contra falsificação). O
  X-Real-IP não é usado: a Vercel não documenta que o protege.
- A soma das falhas é feita no banco (falhas = falhas + 1), para tentativas simultâneas não se perderem.
- Guardado no banco (tabela bloqueio_login), porque na Vercel cada pedido pode cair numa instância diferente.
  Só hashes (sha256): não guarda o e-mail digitado nem o IP.
- **Nunca derruba o login:** se a tabela faltar ou o banco falhar aqui, o login segue sem limite (fica no log).
"""

import hashlib
import math
import unicodedata
from datetime import datetime, timedelta, timezone

from flask import current_app, request
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from extensions import db
from models import BloqueioLogin

JANELA = timedelta(minutes=15)
BLOQUEIO = timedelta(minutes=15)
LIMITE_EMAIL = 5
LIMITE_IP = 100


def _agora():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _hash(texto):
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()


def _email_normalizado(email):
    """Sem acentos e sem diferença de maiúsculas, como a busca do banco."""
    decomposto = unicodedata.normalize("NFKD", str(email).strip())
    return "".join(c for c in decomposto if not unicodedata.combining(c)).casefold()


def _ip():
    encaminhado = [parte.strip() for parte in (request.headers.get("X-Forwarded-For") or "").split(",") if parte.strip()]
    return encaminhado[-1] if encaminhado else (request.remote_addr or "desconhecido")


def _chave_email(email):
    return f"email:{_hash(_email_normalizado(email))}"


def _chaves(email):
    return [(_chave_email(email), LIMITE_EMAIL), (f"ip:{_hash(_ip())}", LIMITE_IP)]


def bloqueio(email):
    """(minutos que faltam, "email" ou "ip") se o e-mail ou a rede estiver bloqueado; (0, None) se pode tentar."""
    try:
        agora = _agora()
        pior = (timedelta(0), None)
        chaves = [chave for chave, _ in _chaves(email)]
        for registro in BloqueioLogin.query.filter(BloqueioLogin.chave.in_(chaves)):  # uma consulta só
            if registro.bloqueado_ate and registro.bloqueado_ate > agora:
                restante = registro.bloqueado_ate - agora
                if restante > pior[0]:
                    pior = (restante, "email" if registro.chave.startswith("email:") else "ip")
        return math.ceil(pior[0].total_seconds() / 60), pior[1]
    except SQLAlchemyError:
        db.session.rollback()
        current_app.logger.exception("Limite de login indisponível (tabela bloqueio_login?); login segue sem limite")
        return 0, None


def _contar_falha(chave, limite, agora):
    registro = db.session.get(BloqueioLogin, chave)
    if registro is None:
        db.session.add(BloqueioLogin(chave=chave, falhas=1, primeira_falha=agora,
                                     bloqueado_ate=agora + BLOQUEIO if limite <= 1 else None))
        return
    if agora - registro.primeira_falha > JANELA or (registro.bloqueado_ate and registro.bloqueado_ate <= agora):
        registro.falhas, registro.primeira_falha, registro.bloqueado_ate = 1, agora, None
        db.session.flush()
        return
    # Soma no banco (UPDATE ... SET falhas = falhas + 1): tentativas simultâneas não se perdem.
    BloqueioLogin.query.filter_by(chave=chave).update({BloqueioLogin.falhas: BloqueioLogin.falhas + 1},
                                                      synchronize_session=False)
    db.session.refresh(registro)
    if registro.falhas >= limite and not registro.bloqueado_ate:
        registro.bloqueado_ate = agora + BLOQUEIO
        db.session.flush()


def registrar_falha(email):
    agora = _agora()
    for chave, limite in _chaves(email):  # um commit por contador: um erro num não desfaz o outro
        try:
            _contar_falha(chave, limite, agora)
            db.session.commit()
        except IntegrityError:  # duas 1as falhas simultâneas criando a mesma linha: perde-se só esta contagem
            db.session.rollback()
        except SQLAlchemyError:
            db.session.rollback()
            current_app.logger.warning("Não foi possível registrar a falha de login", exc_info=True)


def limpar_email(email):
    """Zera as falhas do e-mail (login certo ou senha redefinida). Erro aqui não atrapalha quem chamou."""
    try:
        if BloqueioLogin.query.filter_by(chave=_chave_email(email)).delete():
            db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        current_app.logger.warning("Não foi possível limpar o bloqueio de login", exc_info=True)
