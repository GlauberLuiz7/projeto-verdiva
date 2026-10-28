"""Controle de acesso por tipo de conta (cliente / nutricionista)."""

from functools import wraps

from flask import g, jsonify
from flask_jwt_extended import get_jwt, get_jwt_identity, verify_jwt_in_request


def papel_requerido(*papeis):
    """Exige JWT válido de um dos papéis informados e expõe g.usuario_id / g.tipo_usuario.

    Token ausente/inválido -> 401 (tratado pelos loaders do JWT). Papel errado -> 403.
    """

    def decorador(funcao):
        @wraps(funcao)
        def interno(*args, **kwargs):
            verify_jwt_in_request()
            tipo = get_jwt().get("tipo_usuario")
            try:
                prefixo, id_texto = get_jwt_identity().split(":", 1)
                usuario_id = int(id_texto)
            except (AttributeError, ValueError):
                return jsonify(erro="Token inválido."), 401
            if prefixo != tipo:
                return jsonify(erro="Token inválido."), 401
            if tipo not in papeis:
                return jsonify(erro="Esta área não está disponível para o tipo de conta conectado."), 403
            g.usuario_id = usuario_id
            g.tipo_usuario = tipo
            return funcao(*args, **kwargs)

        return interno

    return decorador
