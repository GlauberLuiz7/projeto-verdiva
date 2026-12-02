"""Área do nutricionista: clientes vinculados, anamnese e avaliação corporal.

Regra de acesso: o nutricionista só enxerga clientes cujo id_nutricionista é o dele.
Cliente inexistente OU de outro profissional responde igual (404), para não revelar IDs.
"""

import re
import secrets
from decimal import Decimal, InvalidOperation

from flask import Blueprint, g, jsonify, request
from sqlalchemy.exc import IntegrityError
from werkzeug.security import generate_password_hash

from extensions import db
from models import (
    CAMPOS_ANAMNESE,
    LIMITES_AVALIACAO,
    LIMITES_MEDIDA,
    AnamneseNutricional,
    AvaliacaoNutricional,
    Cliente,
    Consentimento,
    FotoPerfil,
    META_AGUA_MAXIMA,
    META_AGUA_MINIMA,
    MedidaCorporal,
    MetaHidratacao,
)
from routes.autenticacao import MSG_CPF_EM_USO, VERSAO_TERMOS, _dados_comuns, _texto, cpf_em_uso, registrar_cpf
from routes.comum import (
    avaliacao_dict,
    avaliacoes_do_cliente,
    erro,
    foto_data_url,
    iso_utc,
    json_body,
    limites_meta_agua,
    meta_agua_dict,
    tratar_banco,
)
from security import papel_requerido
from validators import IDADE_MINIMA_CLIENTE_PROFISSIONAL, idade_em_anos

profissional_bp = Blueprint("profissional", __name__, url_prefix="/profissional")
LIMITE_CAMPO_ANAMNESE = 5000
LIMITE_OBSERVACAO_AVALIACAO = 2000


def codigo_cliente(id_cliente):
    """Código exibido para o profissional (ex.: #0007). É o próprio ID, só formatado."""
    return f"#{id_cliente:04d}"


def _cliente_dict(cliente, ultima_avaliacao=None):
    return dict(
        id=cliente.id_cliente,
        codigo=codigo_cliente(cliente.id_cliente),
        ultima_avaliacao=iso_utc(ultima_avaliacao),
        nome=cliente.nome,
        email=cliente.email,
        telefone=cliente.telefone,
        data_nascimento=cliente.data_nascimento.isoformat(),
        idade=idade_em_anos(cliente.data_nascimento),
        sexo=cliente.sexo,
        atividade=cliente.atividade,
    )


def _clientes_com_ultima_avaliacao(clientes):
    """Lista de dicts de clientes com a data da última avaliação, em uma única consulta extra."""
    ids = [c.id_cliente for c in clientes]
    ultimas = dict(
        db.session.query(AvaliacaoNutricional.id_cliente, db.func.max(AvaliacaoNutricional.data_avaliacao))
        .filter(AvaliacaoNutricional.id_cliente.in_(ids))
        .group_by(AvaliacaoNutricional.id_cliente)
        .all()
    ) if ids else {}
    return [_cliente_dict(c, ultimas.get(c.id_cliente)) for c in clientes]


def _anamnese_dict(anamnese):
    dados = {campo: getattr(anamnese, campo) for campo in CAMPOS_ANAMNESE}
    dados["id"] = anamnese.id_anamnese
    dados["data"] = iso_utc(anamnese.data_anamnese)
    return dados


def _meu_cliente(id_cliente):
    return Cliente.query.filter_by(id_cliente=id_cliente, id_nutricionista=g.usuario_id).first()


def _campos_anamnese(data, exigir=True):
    """Valida os textos da anamnese. Com exigir=False, tudo vazio devolve None (anamnese opcional)."""
    if not isinstance(data, dict):
        raise ValueError("anamnese deve ser um objeto JSON.")
    campos = {}
    for nome in CAMPOS_ANAMNESE:
        valor = data.get(nome)
        if valor is None:
            campos[nome] = None
            continue
        if not isinstance(valor, str):
            raise ValueError(f"Campo inválido: {nome}.")
        valor = valor.strip()
        if len(valor) > LIMITE_CAMPO_ANAMNESE:
            raise ValueError(f"Campo excede {LIMITE_CAMPO_ANAMNESE} caracteres: {nome}.")
        campos[nome] = valor or None
    if not any(campos.values()):
        if not exigir:
            return None
        raise ValueError("Preencha ao menos um campo da anamnese.")
    return campos


def _numero(data, campo, minimo, maximo):
    """Número opcional com 2 casas (aceita vírgula). Vazio devolve None."""
    valor = data.get(campo)
    if valor is None or (isinstance(valor, str) and not valor.strip()):
        return None
    if isinstance(valor, bool) or not isinstance(valor, (int, float, str)):
        raise ValueError(f"Campo inválido: {campo}.")
    try:
        numero = Decimal(str(valor).strip().replace(",", "."))
    except InvalidOperation as exc:
        raise ValueError(f"Campo inválido: {campo}.") from exc
    if not numero.is_finite() or not minimo <= numero <= maximo:
        raise ValueError(f"{campo} deve estar entre {minimo} e {maximo}.")
    return numero.quantize(Decimal("0.01"))


def _observacao(data):
    valor = data.get("observacoes")
    if valor is None:
        return None
    if not isinstance(valor, str):
        raise ValueError("Campo inválido: observacoes.")
    valor = valor.strip()
    if len(valor) > LIMITE_OBSERVACAO_AVALIACAO:
        raise ValueError(f"Observações excedem {LIMITE_OBSERVACAO_AVALIACAO} caracteres.")
    return valor or None


def _campos_avaliacao(data):
    """Valida {peso, altura, medidas..., observacoes}. Peso e altura são obrigatórios."""
    if not isinstance(data, dict):
        raise ValueError("avaliacao deve ser um objeto JSON.")
    avaliacao = {campo: _numero(data, campo, *limites) for campo, limites in LIMITES_AVALIACAO.items()}
    if avaliacao["peso"] is None:
        raise ValueError("Informe o peso atual (kg).")
    if avaliacao["altura"] is None:
        raise ValueError("Informe a altura (cm).")
    avaliacao["observacoes"] = _observacao(data)
    medidas = {campo: _numero(data, campo, *limites) for campo, limites in LIMITES_MEDIDA.items()}
    return avaliacao, (medidas if any(v is not None for v in medidas.values()) else None)


def _salvar_avaliacao(id_cliente, avaliacao, medidas):
    registro = AvaliacaoNutricional(id_cliente=id_cliente, id_nutricionista=g.usuario_id, **avaliacao)
    db.session.add(registro)
    db.session.flush()  # gera id_avaliacao para a medida corporal
    medida = None
    if medidas:
        medida = MedidaCorporal(id_avaliacao=registro.id_avaliacao, **medidas)
        db.session.add(medida)
    return registro, medida


@profissional_bp.get("/resumo")
@papel_requerido("nutricionista")
@tratar_banco
def resumo():
    meus = Cliente.query.filter_by(id_nutricionista=g.usuario_id)
    recentes = meus.order_by(Cliente.id_cliente.desc()).limit(5).all()
    return jsonify(
        total_clientes=meus.count(),
        total_anamneses=AnamneseNutricional.query.filter_by(id_nutricionista=g.usuario_id).count(),
        total_avaliacoes=AvaliacaoNutricional.query.filter_by(id_nutricionista=g.usuario_id).count(),
        clientes_recentes=_clientes_com_ultima_avaliacao(recentes),
    ), 200


@profissional_bp.get("/clientes")
@papel_requerido("nutricionista")
@tratar_banco
def listar_clientes():
    consulta = Cliente.query.filter_by(id_nutricionista=g.usuario_id)
    busca = (request.args.get("q") or "").strip()
    if busca:
        filtro = Cliente.nome.ilike(f"%{busca[:100]}%")
        # "#0007", "0007" ou "7" também encontram o cliente pelo código.
        if re.fullmatch(r"#?\d{1,9}", busca):
            filtro = db.or_(filtro, Cliente.id_cliente == int(busca.lstrip("#")))
        consulta = consulta.filter(filtro)
    return jsonify(clientes=_clientes_com_ultima_avaliacao(consulta.order_by(Cliente.nome).all())), 200


@profissional_bp.get("/clientes/fotos")
@papel_requerido("nutricionista")
@tratar_banco
def fotos_dos_clientes():
    """Fotos de avatar dos clientes informados (?ids=1,2,3), só dos que são deste profissional.

    Devolve {"fotos": {"1": "data:image/jpeg;base64,..."}}; cliente sem foto não aparece.
    """
    try:
        ids = {int(parte) for parte in (request.args.get("ids") or "").split(",") if parte.strip()}
    except ValueError:
        return erro("ids deve ser uma lista de números separados por vírgula.", 400)
    if not ids:
        return jsonify(fotos={}), 200
    if len(ids) > 200:
        return erro("Informe no máximo 200 clientes por vez.", 400)
    fotos = (
        db.session.query(FotoPerfil.id_usuario, FotoPerfil.imagem)
        .join(Cliente, Cliente.id_cliente == FotoPerfil.id_usuario)
        .filter(
            FotoPerfil.tipo_usuario == "cliente",
            FotoPerfil.id_usuario.in_(ids),
            Cliente.id_nutricionista == g.usuario_id,
        )
        .all()
    )
    return jsonify(fotos={str(id_cliente): foto_data_url(imagem) for id_cliente, imagem in fotos}), 200


@profissional_bp.get("/clientes/<int:id_cliente>")
@papel_requerido("nutricionista")
@tratar_banco
def obter_cliente(id_cliente):
    cliente = _meu_cliente(id_cliente)
    if not cliente:
        return erro("Cliente não encontrado.", 404)
    return jsonify(_clientes_com_ultima_avaliacao([cliente])[0]), 200


@profissional_bp.get("/clientes/<int:id_cliente>/anamnese")
@papel_requerido("nutricionista")
@tratar_banco
def listar_anamneses(id_cliente):
    if not _meu_cliente(id_cliente):
        return erro("Cliente não encontrado.", 404)
    registros = (
        AnamneseNutricional.query.filter_by(id_cliente=id_cliente)
        .order_by(AnamneseNutricional.data_anamnese.desc(), AnamneseNutricional.id_anamnese.desc())
        .all()
    )
    return jsonify(anamneses=[_anamnese_dict(a) for a in registros]), 200


@profissional_bp.post("/clientes/<int:id_cliente>/anamnese")
@papel_requerido("nutricionista")
@tratar_banco
def criar_anamnese(id_cliente):
    """Cada salvamento cria um novo registro, preservando o histórico de anamneses."""
    if not _meu_cliente(id_cliente):
        return erro("Cliente não encontrado.", 404)
    try:
        campos = _campos_anamnese(json_body())
    except ValueError as exc:
        return erro(str(exc), 400)
    anamnese = AnamneseNutricional(id_cliente=id_cliente, id_nutricionista=g.usuario_id, **campos)
    db.session.add(anamnese)
    db.session.commit()
    return jsonify(_anamnese_dict(anamnese)), 201


@profissional_bp.post("/clientes")
@papel_requerido("nutricionista")
@tratar_banco
def cadastrar_cliente():
    """Cadastra um cliente já vinculado ao profissional, com a avaliação inicial e a anamnese (opcional).

    Vale para nutricionista e estudante. O estudante continua fora da lista pública: o cliente só fica
    com ele quando é o próprio estudante que o cadastra.
    O profissional não define a senha: o cliente cria a dele em "Esqueci minha senha", com o e-mail cadastrado.
    Tudo é gravado em uma única transação.
    """
    try:
        data = json_body()
        nome, cpf, nascimento, telefone, email, _ = _dados_comuns(data, exigir_senha=False)
        if idade_em_anos(nascimento) < IDADE_MINIMA_CLIENTE_PROFISSIONAL:
            raise ValueError("O cliente precisa ter 12 anos ou mais.")
        sexo = _texto(data, "sexo", 10)
        atividade = _texto(data, "atividade", 3)
        if data.get("aceite_termos") is not True:
            raise ValueError("Confirme que o cliente autorizou o tratamento dos dados pessoais e de saúde.")
        avaliacao, medidas = _campos_avaliacao(data.get("avaliacao") or {})
        anamnese = _campos_anamnese(data.get("anamnese") or {}, exigir=False)
    except ValueError as exc:
        return erro(str(exc), 400)
    if Cliente.query.filter_by(email=email).first():
        return erro("E-mail já cadastrado.", 409)
    if cpf_em_uso(cpf):
        return erro(MSG_CPF_EM_USO, 409)

    cliente = Cliente(
        nome=nome,
        cpf=cpf,
        data_nascimento=nascimento,
        telefone=telefone,
        email=email,
        sexo=sexo,
        atividade=atividade,
        id_nutricionista=g.usuario_id,
        # Senha aleatória que ninguém conhece, até o cliente criar a dele pela recuperação de senha.
        senha=generate_password_hash(secrets.token_urlsafe(32)),
    )
    db.session.add(cliente)
    try:
        db.session.flush()
        registrar_cpf(cpf, "cliente", cliente.id_cliente)
    except IntegrityError:
        db.session.rollback()  # CPF ou e-mail tomado por um cadastro simultâneo
        return erro(MSG_CPF_EM_USO if cpf_em_uso(cpf) else "E-mail já cadastrado.", 409)
    db.session.add(Consentimento(tipo_usuario="cliente", id_usuario=cliente.id_cliente, versao_termos=VERSAO_TERMOS))
    _salvar_avaliacao(cliente.id_cliente, avaliacao, medidas)
    if anamnese:
        db.session.add(AnamneseNutricional(id_cliente=cliente.id_cliente, id_nutricionista=g.usuario_id, **anamnese))
    db.session.commit()
    return jsonify(_cliente_dict(cliente)), 201


@profissional_bp.get("/clientes/<int:id_cliente>/avaliacoes")
@papel_requerido("nutricionista")
@tratar_banco
def listar_avaliacoes(id_cliente):
    if not _meu_cliente(id_cliente):
        return erro("Cliente não encontrado.", 404)
    return jsonify(avaliacoes=avaliacoes_do_cliente(id_cliente)), 200


@profissional_bp.post("/clientes/<int:id_cliente>/avaliacoes")
@papel_requerido("nutricionista")
@tratar_banco
def criar_avaliacao(id_cliente):
    """Nova avaliação corporal; as anteriores ficam no histórico para comparação."""
    if not _meu_cliente(id_cliente):
        return erro("Cliente não encontrado.", 404)
    try:
        avaliacao, medidas = _campos_avaliacao(json_body())
    except ValueError as exc:
        return erro(str(exc), 400)
    registro, medida = _salvar_avaliacao(id_cliente, avaliacao, medidas)
    db.session.commit()
    return jsonify(avaliacao_dict(registro, medida)), 201



def _litros_br(valor):
    """Decimal('0.5') -> '0,5'; Decimal('10') -> '10' (para mensagens)."""
    return format(valor.normalize(), "f").replace(".", ",")


def _litros_meta(data):
    """Valida o campo "litros" da meta de água de forma explícita.

    Devolve um Decimal com 2 casas, ou None SOMENTE quando o JSON traz "litros": null (remover a meta).
    Texto vazio ou só com espaços é erro: a meta nunca é apagada por engano.
    """
    if "litros" not in data:
        raise ValueError("Informe o campo litros: um número, ou null para remover a meta.")
    valor = data["litros"]
    if valor is None:
        return None
    faixa = f"entre {_litros_br(META_AGUA_MINIMA)} e {_litros_br(META_AGUA_MAXIMA)} litros por dia"
    if isinstance(valor, bool) or not isinstance(valor, (int, float, str)):
        raise ValueError(f"A meta deve ser um número {faixa}.")
    texto = str(valor).strip().replace(",", ".")
    if not texto:
        raise ValueError(f"Informe a meta em litros ({faixa}). Para remover a meta, envie null.")
    try:
        numero = Decimal(texto)
    except InvalidOperation as exc:
        raise ValueError(f"A meta deve ser um número {faixa}.") from exc
    if not numero.is_finite() or not META_AGUA_MINIMA <= numero <= META_AGUA_MAXIMA:
        raise ValueError(f"A meta deve ser um número {faixa}.")
    return numero.quantize(Decimal("0.01"))


@profissional_bp.get("/clientes/<int:id_cliente>/meta-agua")
@papel_requerido("nutricionista")
@tratar_banco
def obter_meta_agua(id_cliente):
    if not _meu_cliente(id_cliente):
        return erro("Cliente não encontrado.", 404)
    return jsonify(meta=meta_agua_dict(db.session.get(MetaHidratacao, id_cliente)), limites=limites_meta_agua()), 200


@profissional_bp.put("/clientes/<int:id_cliente>/meta-agua")
@papel_requerido("nutricionista")
@tratar_banco
def salvar_meta_agua(id_cliente):
    """Define a meta diária de água ({"litros": 2.5}). Com "litros": null, a meta é removida."""
    if not _meu_cliente(id_cliente):
        return erro("Cliente não encontrado.", 404)
    try:
        litros = _litros_meta(json_body())
    except ValueError as exc:
        return erro(str(exc), 400)

    meta = db.session.get(MetaHidratacao, id_cliente)
    if litros is None:
        if meta:
            db.session.delete(meta)
            db.session.commit()
        return jsonify(meta=None, limites=limites_meta_agua()), 200
    if meta:
        meta.litros = litros
        meta.id_nutricionista = g.usuario_id
    else:
        meta = MetaHidratacao(id_cliente=id_cliente, litros=litros, id_nutricionista=g.usuario_id)
        db.session.add(meta)
    db.session.commit()
    return jsonify(meta=meta_agua_dict(meta), limites=limites_meta_agua()), 200
