"""Helpers compartilhados pelas rotas."""

from functools import wraps

from flask import current_app, jsonify, request
from sqlalchemy.exc import SQLAlchemyError

from extensions import db
from models import Nutricionista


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


def buscar_nutricionista(id_nutricionista):
    """Nutricionista (com CRN) que pode ser escolhido por clientes; estudante devolve None."""
    profissional = db.session.get(Nutricionista, id_nutricionista)
    if profissional is None or profissional.tipo_profissional != "nutricionista":
        return None
    return profissional
