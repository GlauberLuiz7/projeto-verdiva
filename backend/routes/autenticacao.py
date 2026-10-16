"""Cadastro, login e rotas protegidas para clientes e nutricionistas."""

import re
from datetime import date

from flask import Blueprint, jsonify, request
from flask_jwt_extended import create_access_token, get_jwt, get_jwt_identity, jwt_required
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from werkzeug.security import check_password_hash, generate_password_hash

from extensions import db
from models import Cliente, Nutricionista

auth_bp = Blueprint("auth", __name__, url_prefix="/auth")
EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")


def _erro(mensagem, status):
    return jsonify(erro=mensagem), status


def _texto(data, campo, maximo, obrigatorio=True):
    valor = data.get(campo)
    if valor is None and not obrigatorio:
        return None
    if not isinstance(valor, str) or not valor.strip():
        raise ValueError(f"Campo obrigatório ou inválido: {campo}.")
    valor = valor.strip()
    if len(valor) > maximo:
        raise ValueError(f"Campo excede o limite permitido: {campo}.")
    return valor


def _dados_comuns(data):
    nome = _texto(data, "nome", 100)
    cpf = _texto(data, "cpf", 11)
    if not re.fullmatch(r"\d{11}", cpf):
        raise ValueError("CPF deve conter 11 dígitos.")
    email = _texto(data, "email", 255).lower()
    if not EMAIL_RE.fullmatch(email):
        raise ValueError("E-mail inválido.")
    telefone = _texto(data, "telefone", 14)
    nascimento = _texto(data, "data_nascimento", 10)
    try:
        nascimento = date.fromisoformat(nascimento)
    except ValueError as exc:
        raise ValueError("Data de nascimento deve usar o formato AAAA-MM-DD.") from exc
    senha = _texto(data, "senha", 255)
    if len(senha) < 8:
        raise ValueError("A senha deve ter pelo menos 8 caracteres.")
    return nome, cpf, nascimento, telefone, email, senha


def _json_body():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ValueError("Envie um objeto JSON válido.")
    return data


def _senha_confere(hash_salvo, senha):
    # Dados antigos ou inválidos no campo senha não devem causar erro 500.
    try:
        return check_password_hash(hash_salvo, senha)
    except (TypeError, ValueError):
        return False


def _cadastrar(tipo):
    try:
        data = _json_body()
        nome, cpf, nascimento, telefone, email, senha = _dados_comuns(data)
        modelo = Cliente if tipo == "cliente" else Nutricionista
        if modelo.query.filter_by(email=email).first():
            return _erro("E-mail já cadastrado.", 409)
        if modelo.query.filter_by(cpf=cpf).first():
            return _erro("CPF já cadastrado.", 409)

        campos = dict(
            nome=nome,
            cpf=cpf,
            data_nascimento=nascimento,
            telefone=telefone,
            email=email,
            senha=generate_password_hash(senha),
        )
        if tipo == "cliente":
            sexo = _texto(data, "sexo", 10)
            atividade = _texto(data, "atividade", 3)
            nutricionista_id = data.get("id_nutricionista")
            if nutricionista_id is not None and (isinstance(nutricionista_id, bool) or not isinstance(nutricionista_id, int)):
                raise ValueError("id_nutricionista deve ser um inteiro ou nulo.")
            if nutricionista_id is not None and not db.session.get(Nutricionista, nutricionista_id):
                return _erro("Nutricionista informado não encontrado.", 404)
            campos.update(sexo=sexo, atividade=atividade, id_nutricionista=nutricionista_id)
        else:
            campos["crn"] = _texto(data, "crn", 20)

        usuario = modelo(**campos)
        db.session.add(usuario)
        db.session.commit()
        return jsonify(mensagem="Cadastro realizado.", id=getattr(usuario, f"id_{tipo}")), 201
    except ValueError as exc:
        return _erro(str(exc), 400)
    except IntegrityError:
        db.session.rollback()
        return _erro("Cadastro conflita com um registro existente ou uma restrição do banco.", 409)
    except SQLAlchemyError:
        db.session.rollback()
        return _erro("Não foi possível salvar o cadastro.", 503)


@auth_bp.post("/cadastro/cliente")
def cadastrar_cliente():
    return _cadastrar("cliente")


@auth_bp.post("/cadastro/nutricionista")
def cadastrar_nutricionista():
    return _cadastrar("nutricionista")


@auth_bp.post("/login")
def login():
    try:
        data = _json_body()
        email = _texto(data, "email", 255).lower()
        senha = _texto(data, "senha", 255)
        tipo_solicitado = data.get("tipo_usuario")
        if tipo_solicitado not in (None, "cliente", "nutricionista"):
            raise ValueError("tipo_usuario deve ser cliente ou nutricionista.")
        if not EMAIL_RE.fullmatch(email):
            raise ValueError("E-mail inválido.")
    except ValueError as exc:
        return _erro(str(exc), 400)

    try:
        correspondencias = []
        for tipo, modelo in (("cliente", Cliente), ("nutricionista", Nutricionista)):
            if tipo_solicitado and tipo != tipo_solicitado:
                continue
            usuario = modelo.query.filter_by(email=email).first()
            if usuario and _senha_confere(usuario.senha, senha):
                correspondencias.append((tipo, usuario))
        # E-mails podem ser únicos em cada tabela, mas não há unicidade entre tabelas.
        if len(correspondencias) != 1:
            return _erro("E-mail ou senha inválidos.", 401)
        tipo, usuario = correspondencias[0]
        identificador = usuario.id_cliente if tipo == "cliente" else usuario.id_nutricionista
        token = create_access_token(
            identity=f"{tipo}:{identificador}",
            additional_claims={"tipo_usuario": tipo},
        )
        return jsonify(access_token=token, tipo_usuario=tipo), 200
    except SQLAlchemyError:
        return _erro("Não foi possível consultar o banco de dados.", 503)


@auth_bp.post("/logout")
@jwt_required()
def logout():
    # Sem tabela de blocklist no esquema, o JWT continua válido até expirar.
    # O cliente deve apagar o token; uma blocklist real requer nova tabela.
    return jsonify(mensagem="Token removido no cliente. Ele continuará válido até expirar."), 200


@auth_bp.get("/me")
@jwt_required()
def me():
    identidade = get_jwt_identity()
    tipo = get_jwt().get("tipo_usuario")
    try:
        prefixo, id_texto = identidade.split(":", 1)
        if prefixo != tipo or tipo not in {"cliente", "nutricionista"}:
            return _erro("Token inválido.", 401)
        usuario = db.session.get(Cliente if tipo == "cliente" else Nutricionista, int(id_texto))
        if not usuario:
            return _erro("Usuário não encontrado.", 404)
        id_campo = "id_cliente" if tipo == "cliente" else "id_nutricionista"
        return jsonify(id=getattr(usuario, id_campo), nome=usuario.nome, email=usuario.email, tipo_usuario=tipo), 200
    except (ValueError, AttributeError):
        return _erro("Token inválido.", 401)
    except SQLAlchemyError:
        return _erro("Não foi possível consultar o banco de dados.", 503)
