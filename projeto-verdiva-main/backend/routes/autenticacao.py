"""Cadastro, login e rotas protegidas para clientes e nutricionistas."""

import re
import secrets
from datetime import date, datetime, timedelta, timezone

from flask import Blueprint, current_app, jsonify, request
from flask_jwt_extended import create_access_token, get_jwt, get_jwt_identity, jwt_required
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from werkzeug.security import check_password_hash, generate_password_hash

from extensions import db
from models import Cliente, CodigoVerificacaoCadastro, Consentimento, CpfRegistro, Nutricionista
from routes.comum import MSG_NUTRI_NAO_ENCONTRADO, nutricionista_por_crn
from services import limite_login
from services.codigos import codigo_confere, hash_codigo
from services.email_service import email_configurado, send_email
from validators import (
    IDADE_MINIMA_CADASTRO,
    cpf_valido,
    hoje_brasilia,
    idade_em_anos,
    normalizar_telefone,
    validar_perfil_profissional,
)

auth_bp = Blueprint("auth", __name__, url_prefix="/auth")
EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
# Versão do texto de consentimento aceito no cadastro. Mude ao alterar a política de privacidade.
VERSAO_TERMOS = "2026-12-v3"  # igual a VERSAO_TERMOS em frontend/src/pages/Legal.jsx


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
    telefone = normalizar_telefone(data.get("telefone"))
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


class _Conflito(Exception):
    """Cadastro que conflita com uma conta existente (e-mail, CPF, CRN) ou nutricionista inexistente."""

    def __init__(self, mensagem, status=409):
        super().__init__(mensagem)
        self.status = status


def _preparar_cadastro(tipo, data):
    """Valida o pedido de cadastro e devolve os campos da conta (senha já em hash).

    Usada para pedir o código (antes de enviar o e-mail) e para criar a conta, então a pessoa
    descobre um CPF ou e-mail repetido ANTES de receber o código, e não depois de digitá-lo.
    Levanta ValueError (400) ou _Conflito (409/404).
    """
    nome, cpf, nascimento, telefone, email, senha = _dados_comuns(data)
    if data.get("aceite_termos") is not True:
        raise ValueError("É necessário aceitar o tratamento de dados pessoais para se cadastrar.")
    if idade_em_anos(nascimento) < IDADE_MINIMA_CADASTRO:
        # Menor de idade só entra cadastrado pelo nutricionista (POST /profissional/clientes).
        raise ValueError(MSG_MENOR_DE_IDADE if tipo == "cliente" else MSG_PROFISSIONAL_MENOR)
    modelo = Cliente if tipo == "cliente" else Nutricionista
    if modelo.query.filter_by(email=email).first():
        raise _Conflito("E-mail já cadastrado.")
    if cpf_em_uso(cpf):
        raise _Conflito(MSG_CPF_EM_USO)

    campos = dict(nome=nome, cpf=cpf, data_nascimento=nascimento, telefone=telefone, email=email, senha=senha)
    if tipo == "cliente":
        sexo = _texto(data, "sexo", 10)
        atividade = _texto(data, "atividade", 3)
        # Nutricionista opcional, só pelo CRN (nunca pelo ID: ver nutricionista_por_crn).
        if data.get("id_nutricionista") is not None:
            raise ValueError("Informe o CRN do nutricionista (crn_nutricionista), não o ID.")
        nutricionista_id = None
        if data.get("crn_nutricionista") not in (None, ""):
            profissional = nutricionista_por_crn(data["crn_nutricionista"])
            if profissional is None:
                raise _Conflito(MSG_NUTRI_NAO_ENCONTRADO, 404)
            nutricionista_id = profissional.id_nutricionista
        campos.update(sexo=sexo, atividade=atividade, id_nutricionista=nutricionista_id)
    else:
        tipo_profissional, crn = validar_perfil_profissional(data)
        if crn and Nutricionista.query.filter_by(crn=crn).first():
            raise _Conflito("CRN já cadastrado.")
        campos.update(tipo_profissional=tipo_profissional, crn=crn)
    return campos


# ---------------------------------------------------------------- código (PIN) do e-mail no cadastro
VALIDADE_CODIGO_CADASTRO = timedelta(minutes=15)
INTERVALO_CODIGOS_CADASTRO = timedelta(seconds=60)
MAX_CODIGOS_CADASTRO_POR_HORA = 5
MAX_TENTATIVAS_CODIGO_CADASTRO = 5
MSG_CODIGO_INVALIDO = "Código inválido ou expirado. Peça um novo código."


def _agora_utc():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _exige_codigo():
    # Desligado só na suíte de testes antiga (ConfigTeste); em produção é sempre exigido.
    return current_app.config.get("CADASTRO_EXIGE_CODIGO", True)


def _codigos_cadastro(email, tipo):
    return CodigoVerificacaoCadastro.query.filter_by(email=email, tipo_usuario=tipo)


def _conferir_codigo_cadastro(email, tipo, codigo):
    """Confere o código do e-mail. Devolve o registro (a marcar como usado) ou levanta ValueError.

    Um código errado conta tentativa e é gravado na hora (commit), antes de responder 400.
    """
    if not isinstance(codigo, str) or not re.fullmatch(r"\d{6}", codigo.strip()):
        raise ValueError("Digite o código de 6 dígitos enviado para o seu e-mail.")
    registro = (
        _codigos_cadastro(email, tipo)
        .filter(CodigoVerificacaoCadastro.usado_em.is_(None), CodigoVerificacaoCadastro.expira_em > _agora_utc())
        .order_by(CodigoVerificacaoCadastro.criado_em.desc())
        .first()
    )
    if registro is None or registro.tentativas >= MAX_TENTATIVAS_CODIGO_CADASTRO:
        raise ValueError(MSG_CODIGO_INVALIDO)
    if not codigo_confere(registro.codigo_hash, codigo.strip()):
        registro.tentativas += 1
        db.session.commit()
        restantes = MAX_TENTATIVAS_CODIGO_CADASTRO - registro.tentativas
        if not restantes:
            raise ValueError("Código incorreto. As tentativas acabaram; peça um novo código.")
        raise ValueError(f"Código incorreto. Você ainda tem {restantes} tentativa(s).")
    return registro


def _enviar_codigo_cadastro(nome, email, codigo):
    if not email_configurado():
        # Só chega aqui com FLASK_DEBUG ligado: permite testar o cadastro sem SMTP.
        current_app.logger.warning("MAIL_* não configurado. Código de cadastro para %s: %s", email, codigo)
        return
    minutos = int(VALIDADE_CODIGO_CADASTRO.total_seconds() // 60)
    send_email(
        email,
        "Verdiva: código para confirmar seu cadastro",
        f"Olá, {nome}.\n\n"
        f"Seu código para confirmar o cadastro na Verdiva é: {codigo}\n\n"
        f"Ele vale por {minutos} minutos e só pode ser usado uma vez.\n"
        "Se você não pediu este cadastro, ignore este e-mail: nenhuma conta será criada.",
    )


def _pedir_codigo(tipo):
    try:
        data = _json_body()
        campos = _preparar_cadastro(tipo, data)
    except ValueError as exc:
        return _erro(str(exc), 400)
    except _Conflito as exc:
        return _erro(str(exc), exc.status)
    if not email_configurado() and not current_app.debug:
        current_app.logger.error("Pedido de código de cadastro sem MAIL_* configurado")
        return _erro("O envio de e-mail não está configurado no servidor.", 503)

    email = campos["email"]
    agora = _agora_utc()
    recentes = (
        _codigos_cadastro(email, tipo)
        .filter(CodigoVerificacaoCadastro.criado_em >= agora - timedelta(hours=1))
        .order_by(CodigoVerificacaoCadastro.criado_em.desc())
        .all()
    )
    if recentes and recentes[0].criado_em > agora - INTERVALO_CODIGOS_CADASTRO:
        espera = int((recentes[0].criado_em + INTERVALO_CODIGOS_CADASTRO - agora).total_seconds()) + 1
        return _erro(f"Aguarde {espera} segundos para pedir outro código.", 429)
    if len(recentes) >= MAX_CODIGOS_CADASTRO_POR_HORA:
        return _erro("Muitos códigos pedidos para este e-mail. Tente novamente em 1 hora.", 429)

    # Um código novo invalida os anteriores ainda não usados.
    _codigos_cadastro(email, tipo).filter(CodigoVerificacaoCadastro.usado_em.is_(None)).update(
        {CodigoVerificacaoCadastro.usado_em: agora}, synchronize_session=False
    )
    codigo = f"{secrets.randbelow(10**6):06d}"
    db.session.add(
        CodigoVerificacaoCadastro(
            email=email,
            tipo_usuario=tipo,
            codigo_hash=hash_codigo(codigo),
            tentativas=0,
            criado_em=agora,
            expira_em=agora + VALIDADE_CODIGO_CADASTRO,
        )
    )
    db.session.flush()
    try:
        _enviar_codigo_cadastro(campos["nome"], email, codigo)
    except Exception:  # SMTP fora do ar, senha de app errada etc.
        # O e-mail não saiu: desfaz o código, que assim não conta no limite de envios.
        db.session.rollback()
        current_app.logger.exception("Falha ao enviar o e-mail com o código de cadastro")
        return _erro("Não foi possível enviar o e-mail agora. Tente novamente em alguns minutos.", 503)
    db.session.commit()
    minutos = int(VALIDADE_CODIGO_CADASTRO.total_seconds() // 60)
    return jsonify(mensagem=f"Enviamos um código de 6 dígitos para {email}. Ele vale por {minutos} minutos."), 200


def _cadastrar(tipo):
    try:
        data = _json_body()
        campos = _preparar_cadastro(tipo, data)
        registro_codigo = _conferir_codigo_cadastro(campos["email"], tipo, data.get("codigo")) if _exige_codigo() else None
        cpf = campos["cpf"]
        campos["senha"] = generate_password_hash(campos["senha"])
        modelo = Cliente if tipo == "cliente" else Nutricionista
        usuario = modelo(**campos)
        db.session.add(usuario)
        db.session.flush()  # gera o ID para registrar o consentimento na mesma transação
        novo_id = getattr(usuario, f"id_{tipo}")
        try:
            registrar_cpf(cpf, tipo, novo_id)
        except IntegrityError:
            db.session.rollback()  # desfaz também a conta recém-inserida (o código continua válido)
            return _erro(MSG_CPF_EM_USO, 409)
        db.session.add(Consentimento(tipo_usuario=tipo, id_usuario=novo_id, versao_termos=VERSAO_TERMOS))
        if registro_codigo is not None:
            registro_codigo.usado_em = _agora_utc()  # mesma transação: só vale como usado se a conta for criada
        db.session.commit()
        return jsonify(mensagem="Cadastro realizado.", id=novo_id), 201
    except ValueError as exc:
        return _erro(str(exc), 400)
    except _Conflito as exc:
        return _erro(str(exc), exc.status)
    except IntegrityError:
        db.session.rollback()
        current_app.logger.warning("Cadastro recusado por restrição do banco", exc_info=True)
        return _erro("Cadastro conflita com um registro existente ou uma restrição do banco.", 409)
    except SQLAlchemyError:
        db.session.rollback()
        # O motivo real (coluna ausente, banco fora do ar...) aparece no terminal do Flask.
        current_app.logger.exception("Falha ao salvar o cadastro")
        return _erro("Não foi possível salvar o cadastro. Veja o terminal do Flask para o motivo.", 503)


@auth_bp.post("/cadastro/cliente/codigo")
def pedir_codigo_cliente():
    """Valida os dados do cadastro e envia o código (PIN) de confirmação para o e-mail."""
    try:
        return _pedir_codigo("cliente")
    except SQLAlchemyError:
        db.session.rollback()
        current_app.logger.exception("Falha no banco ao pedir o código de cadastro")
        return _erro("Não foi possível consultar o banco de dados.", 503)


@auth_bp.post("/cadastro/nutricionista/codigo")
def pedir_codigo_nutricionista():
    try:
        return _pedir_codigo("nutricionista")
    except SQLAlchemyError:
        db.session.rollback()
        current_app.logger.exception("Falha no banco ao pedir o código de cadastro")
        return _erro("Não foi possível consultar o banco de dados.", 503)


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

    espera, motivo = limite_login.bloqueio(email)
    if motivo == "ip":
        return _erro(f"Muitas tentativas de login com senha errada a partir desta rede. Tente de novo em {espera} min.", 429)
    if motivo:
        return _erro(f"Muitas tentativas de login com senha errada. Tente de novo em {espera} min "
                     "ou use \"Esqueci minha senha\".", 429)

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
            if not correspondencias:  # senha errada ou e-mail inexistente (mesma resposta e mesma contagem)
                limite_login.registrar_falha(email)
            return _erro("E-mail ou senha inválidos.", 401)
        tipo, usuario = correspondencias[0]
        limite_login.limpar_email(email)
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
