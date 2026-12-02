"""Cadastro, login e rotas protegidas para clientes e nutricionistas."""

import re
from datetime import date

from flask import Blueprint, current_app, jsonify, request
from flask_jwt_extended import create_access_token, get_jwt, get_jwt_identity, jwt_required
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from werkzeug.security import check_password_hash, generate_password_hash

from extensions import db
from models import Cliente, Consentimento, CpfRegistro, Nutricionista
from routes.comum import buscar_nutricionista
from validators import IDADE_MINIMA_CADASTRO, cpf_valido, hoje_brasilia, idade_em_anos, validar_perfil_profissional

auth_bp = Blueprint("auth", __name__, url_prefix="/auth")
EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
# Versão do texto de consentimento aceito no cadastro. Mude ao alterar a política de privacidade.
VERSAO_TERMOS = "2026-11-v2"  # igual a VERSAO_TERMOS em frontend/src/pages/Legal.jsx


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


def _dados_comuns(data, exigir_senha=True):
    """Valida os dados de cadastro. Sem exigir_senha (cliente criado pelo profissional), senha volta None."""
    nome = _texto(data, "nome", 100)
    cpf = _texto(data, "cpf", 11)
    if not re.fullmatch(r"\d{11}", cpf):
        raise ValueError("CPF deve conter 11 dígitos.")
    if not cpf_valido(cpf):
        raise ValueError("CPF inválido.")
    email = _texto(data, "email", 255).lower()
    if not EMAIL_RE.fullmatch(email):
        raise ValueError("E-mail inválido.")
    telefone = _texto(data, "telefone", 14)
    nascimento = _texto(data, "data_nascimento", 10)
    try:
        nascimento = date.fromisoformat(nascimento)
    except ValueError as exc:
        raise ValueError("Data de nascimento deve usar o formato AAAA-MM-DD.") from exc
    if nascimento > hoje_brasilia() or nascimento.year < 1900:
        raise ValueError("Data de nascimento inválida.")
    if not exigir_senha:
        return nome, cpf, nascimento, telefone, email, None
    senha = _texto(data, "senha", 255)
    if len(senha) < 8:
        raise ValueError("A senha deve ter pelo menos 8 caracteres.")
    return nome, cpf, nascimento, telefone, email, senha


MSG_MENOR_DE_IDADE = (
    "O cadastro pelo site é só para maiores de 18 anos. "
    "Menores de idade (a partir de 12 anos) são cadastrados pelo nutricionista que faz o acompanhamento."
)
MSG_PROFISSIONAL_MENOR = "O cadastro de profissional exige 18 anos ou mais."
MSG_CPF_EM_USO = "Este CPF já está cadastrado na Verdiva (como cliente ou profissional)."


def cpf_em_uso(cpf, ignorar=None):
    """True se o CPF já pertence a algum cliente OU profissional.

    Uma mesma pessoa não pode ter conta de cliente e de profissional com o mesmo CPF.
    ignorar=(Modelo, id) desconsidera a própria conta (edição de dados).
    Esta consulta só dá a resposta rápida e amigável; quem GARANTE a regra, inclusive com
    cadastros simultâneos, é registrar_cpf() (chave primária da tabela cpf_registro).
    """
    for modelo, coluna_id in ((Cliente, Cliente.id_cliente), (Nutricionista, Nutricionista.id_nutricionista)):
        consulta = modelo.query.filter(modelo.cpf == cpf)
        if ignorar and ignorar[0] is modelo:
            consulta = consulta.filter(coluna_id != ignorar[1])
        if consulta.first():
            return True
    return False


def _liberar_cpf_orfao(cpf):
    """Remove de cpf_registro o CPF cuja conta (cliente ou nutricionista) não existe mais."""
    registro = db.session.get(CpfRegistro, cpf)
    if registro is None:
        return
    modelo = Cliente if registro.tipo_usuario == "cliente" else Nutricionista
    if db.session.get(modelo, registro.id_usuario) is None:
        db.session.delete(registro)
        db.session.flush()


def registrar_cpf(cpf, tipo_usuario, id_usuario):
    """Grava (ou atualiza) o CPF da conta no registro global, dentro da transação atual.

    O CPF é a chave primária de cpf_registro: se outra conta (de qualquer tipo) já usa o CPF,
    o flush levanta IntegrityError, mesmo que as duas requisições tenham chegado ao mesmo tempo.
    Quem chama deve fazer rollback e responder 409 (MSG_CPF_EM_USO).

    Se a conta dona do CPF foi apagada direto no banco, a linha de cpf_registro fica órfã e
    travaria o CPF para sempre. Antes de gravar, uma linha órfã com este CPF é removida.
    """
    _liberar_cpf_orfao(cpf)
    registro =CpfRegistro.query.filter_by(tipo_usuario=tipo_usuario, id_usuario=id_usuario).first()
    if registro is None:
        db.session.add(CpfRegistro(cpf=cpf, tipo_usuario=tipo_usuario, id_usuario=id_usuario))
    elif registro.cpf != cpf:
        registro.cpf = cpf
    db.session.flush()


def _json_body():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ValueError("Envie um objeto JSON válido.")
    return data


def _senha_confere(hash_salvo, senha):
    # Dados antigos ou inválidos no campo senha não devem causar erro 500.
    try:
        return check_password_hash(hash_salvo, senha)
    except (TypeError, ValueError) as exc:
        if "malloc failure" in str(exc):
            raise  # falta de memória no servidor não é "senha errada": vira 503 no handler do app
        return False


def _cadastrar(tipo):
    try:
        data = _json_body()
        nome, cpf, nascimento, telefone, email, senha = _dados_comuns(data)
        if data.get("aceite_termos") is not True:
            raise ValueError("É necessário aceitar o tratamento de dados pessoais para se cadastrar.")
        if idade_em_anos(nascimento) < IDADE_MINIMA_CADASTRO:
            # Menor de idade só entra cadastrado pelo nutricionista (POST /profissional/clientes).
            raise ValueError(MSG_MENOR_DE_IDADE if tipo == "cliente" else MSG_PROFISSIONAL_MENOR)
        modelo = Cliente if tipo == "cliente" else Nutricionista
        if modelo.query.filter_by(email=email).first():
            return _erro("E-mail já cadastrado.", 409)
        if cpf_em_uso(cpf):
            return _erro(MSG_CPF_EM_USO, 409)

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
            if nutricionista_id is not None and not buscar_nutricionista(nutricionista_id):
                return _erro("Nutricionista informado não encontrado.", 404)
            campos.update(sexo=sexo, atividade=atividade, id_nutricionista=nutricionista_id)
        else:
            tipo_profissional, crn = validar_perfil_profissional(data)
            if crn and Nutricionista.query.filter_by(crn=crn).first():
                return _erro("CRN já cadastrado.", 409)
            campos.update(tipo_profissional=tipo_profissional, crn=crn)

        usuario = modelo(**campos)
        db.session.add(usuario)
        db.session.flush()  # gera o ID para registrar o consentimento na mesma transação
        novo_id = getattr(usuario, f"id_{tipo}")
        try:
            registrar_cpf(cpf, tipo, novo_id)
        except IntegrityError:
            db.session.rollback()  # desfaz também a conta recém-inserida
            return _erro(MSG_CPF_EM_USO, 409)
        db.session.add(Consentimento(tipo_usuario=tipo, id_usuario=novo_id, versao_termos=VERSAO_TERMOS))
        db.session.commit()
        return jsonify(mensagem="Cadastro realizado.", id=novo_id), 201
    except ValueError as exc:
        return _erro(str(exc), 400)
    except IntegrityError:
        db.session.rollback()
        current_app.logger.warning("Cadastro recusado por restrição do banco", exc_info=True)
        return _erro("Cadastro conflita com um registro existente ou uma restrição do banco.", 409)
    except SQLAlchemyError:
        db.session.rollback()
        # O motivo real (coluna ausente, banco fora do ar...) aparece no terminal do Flask.
        current_app.logger.exception("Falha ao salvar o cadastro")
        return _erro("Não foi possível salvar o cadastro. Veja o terminal do Flask para o motivo.", 503)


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
        current_app.logger.exception("Falha ao consultar o banco no login")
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
        resposta = dict(id=getattr(usuario, id_campo), nome=usuario.nome, email=usuario.email, tipo_usuario=tipo)
        if tipo == "cliente":
            resposta["id_nutricionista"] = usuario.id_nutricionista
            profissional = (
                db.session.get(Nutricionista, usuario.id_nutricionista) if usuario.id_nutricionista else None
            )
            resposta["nutricionista"] = (
                {"id": profissional.id_nutricionista, "nome": profissional.nome, "crn": profissional.crn}
                if profissional
                else None
            )
        else:
            resposta["tipo_profissional"] = usuario.tipo_profissional
            resposta["crn"] = usuario.crn
        return jsonify(resposta), 200
    except (ValueError, AttributeError):
        return _erro("Token inválido.", 401)
    except SQLAlchemyError:
        current_app.logger.exception("Falha ao consultar o banco em /auth/me")
        return _erro("Não foi possível consultar o banco de dados.", 503)
