"""Lista pública mínima de nutricionistas (nome e CRN) para o cliente escolher no cadastro."""

from flask import Blueprint, jsonify, request

from models import Nutricionista
from routes.comum import erro, tratar_banco
from validators import normalizar_crn

nutricionistas_bp = Blueprint("nutricionistas", __name__)


@nutricionistas_bp.get("/nutricionistas")
@tratar_banco
def listar_nutricionistas():
    # Somente dados profissionais: nunca CPF, e-mail, telefone ou senha.
    # Só entram nutricionistas com CRN: estudantes trazem seus clientes pelo cadastro ou pelo vínculo com código.
    consulta = Nutricionista.query.filter_by(tipo_profissional="nutricionista")
    crn = (request.args.get("crn") or "").strip()
    if crn:
        # ?crn= aceita as mesmas variações do cadastro ("crn3 12345", "CRN-3/12345").
        try:
            consulta = consulta.filter_by(crn=normalizar_crn(crn))
        except ValueError as exc:
            return erro(str(exc), 400)
    profissionais = consulta.order_by(Nutricionista.nome).all()
    return jsonify(nutricionistas=[{"id": p.id_nutricionista, "nome": p.nome, "crn": p.crn} for p in profissionais]), 200
