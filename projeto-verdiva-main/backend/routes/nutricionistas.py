"""Busca de nutricionista pelo CRN, para o cliente se vincular (no cadastro ou depois, no painel).

Não existe lista pública: sem ?crn= a rota responde 400, então ninguém consegue listar todos
os profissionais cadastrados. O cliente informa o CRN do profissional que já conhece.
"""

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
    crn = (request.args.get("crn") or "").strip()
    if not crn:
        return erro("Informe o CRN do nutricionista.", 400)
    # ?crn= aceita as mesmas variações do cadastro ("crn3 12345", "CRN-3/12345").
    try:
        crn = normalizar_crn(crn)
    except ValueError as exc:
        return erro(str(exc), 400)
    profissionais = Nutricionista.query.filter_by(tipo_profissional="nutricionista", crn=crn).all()
    # Sem o ID: o vínculo é feito pelo CRN (PATCH /cliente/nutricionista {"crn": ...}).
    return jsonify(nutricionistas=[{"nome": p.nome, "crn": p.crn} for p in profissionais]), 200
