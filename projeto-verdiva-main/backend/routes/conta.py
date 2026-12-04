"""Dados da própria conta: o usuário logado (cliente ou nutricionista) consulta e edita os seus dados.

O CPF (e o CRN, para nutricionista) também pode ser corrigido, sempre validado e sem
repetir o de outra conta. O tipo de perfil (estudante/nutricionista) não muda por aqui.
Trocar o e-mail (que é o login) exige a senha atual. O painel do nutricionista lê o cliente direto do banco, então
o que o cliente altera aqui já aparece para o profissional na próxima consulta.

A foto do avatar chega já recortada pelo navegador (JPEG quadrado e pequeno) e fica na
tabela foto_perfil. Se essa tabela ainda não existir no banco, só as rotas de foto falham.
"""

import base64
import binascii
import re
from datetime import date

from flask import Blueprint, current_app, g, jsonify
from sqlalchemy.exc import IntegrityError

from extensions import db
from models import Cliente, FotoPerfil, Nutricionista
from routes.autenticacao import EMAIL_RE, MSG_CPF_EM_USO, _senha_confere, _texto, cpf_em_uso, registrar_cpf
from validators import IDADE_MINIMA_CADASTRO, cpf_valido, hoje_brasilia, idade_em_anos, normalizar_crn, normalizar_telefone
from routes.comum import erro, foto_data_url, json_body, tratar_banco
from security import papel_requerido
from services import exclusao_conta

conta_bp = Blueprint("conta", __name__, url_prefix="/conta")
LIMITE_FOTO_BYTES = 300 * 1024
_FOTO_RE = re.compile(r"^data:image/jpeg;base64,([A-Za-z0-9+/=]+)$")


def _usuario_logado():
    modelo = Cliente if g.tipo_usuario == "cliente" else Nutricionista
    return modelo, db.session.get(modelo, g.usuario_id)


def _conta_dict(usuario):
    dados = dict(
        tipo_usuario=g.tipo_usuario,
        nome=usuario.nome,
        email=usuario.email,
        telefone=usuario.telefone,
        cpf=usuario.cpf,
        data_nascimento=usuario.data_nascimento.isoformat() if usuario.data_nascimento else None,
    )
    if g.tipo_usuario == "cliente":
        dados.update(sexo=usuario.sexo, atividade=usuario.atividade)
    else:
        dados.update(tipo_profissional=usuario.tipo_profissional, crn=usuario.crn)
    return dados


def _data_nascimento(data):
    texto = _texto(data, "data_nascimento", 10)
    try:
        nascimento = date.fromisoformat(texto)
    except ValueError as exc:
        raise ValueError("Data de nascimento deve usar o formato AAAA-MM-DD.") from exc
    if nascimento > hoje_brasilia() or nascimento.year < 1900:
        raise ValueError("Data de nascimento inválida.")
    return nascimento


@conta_bp.get("")
@papel_requerido("cliente", "nutricionista")
@tratar_banco
def obter_conta():
    _, usuario = _usuario_logado()
    if not usuario:
        return erro("Usuário não encontrado.", 404)
    return jsonify(_conta_dict(usuario)), 200


@conta_bp.patch("")
@papel_requerido("cliente", "nutricionista")
@tratar_banco
def editar_conta():
    """Atualiza só os campos enviados. Campos aceitos: nome, telefone, data_nascimento, email, cpf;
    para cliente, sexo e atividade; para nutricionista (não estudante), crn.
    Para trocar o e-mail, envie também senha_atual."""
    modelo, usuario = _usuario_logado()
    if not usuario:
        return erro("Usuário não encontrado.", 404)

    try:
        data = json_body()
        novos = {}
        if "nome" in data:
            novos["nome"] = _texto(data, "nome", 100)
        if "telefone" in data:
            novos["telefone"] = normalizar_telefone(data.get("telefone"))
        if "data_nascimento" in data:
            novos["data_nascimento"] = _data_nascimento(data)
            if g.tipo_usuario == "nutricionista" and idade_em_anos(novos["data_nascimento"]) < IDADE_MINIMA_CADASTRO:
                raise ValueError("Profissionais precisam ter 18 anos ou mais.")
        if g.tipo_usuario == "cliente":
            if "sexo" in data:
                novos["sexo"] = _texto(data, "sexo", 10)
            if "atividade" in data:
                novos["atividade"] = _texto(data, "atividade", 3)

        cpf_novo = None
        if "cpf" in data:
            # Aceita com ou sem máscara (000.000.000-00); grava só os 11 dígitos.
            cpf = re.sub(r"[.\-\s]", "", _texto(data, "cpf", 14))
            if not re.fullmatch(r"\d{11}", cpf):
                raise ValueError("CPF deve conter 11 dígitos.")
            if not cpf_valido(cpf):
                raise ValueError("CPF inválido.")
            if cpf != usuario.cpf:
                cpf_novo = cpf

        crn_novo = None
        if "crn" in data and g.tipo_usuario == "nutricionista" and usuario.tipo_profissional == "nutricionista":
            crn = data.get("crn")
            if not isinstance(crn, str) or not crn.strip():
                raise ValueError("Informe o CRN.")
            crn = normalizar_crn(crn)
            if crn != usuario.crn:
                crn_novo = crn

        email_novo = None
        if "email" in data:
            email = _texto(data, "email", 255).lower()
            if not EMAIL_RE.fullmatch(email):
                raise ValueError("E-mail inválido.")
            if email != usuario.email:
                email_novo = email
    except ValueError as exc:
        return erro(str(exc), 400)

    if email_novo:
        senha_atual = data.get("senha_atual")
        if not isinstance(senha_atual, str) or not senha_atual:
            return erro("Para trocar o e-mail, informe sua senha atual.", 400)
        if not _senha_confere(usuario.senha, senha_atual):
            return erro("Senha atual incorreta.", 403)
        if modelo.query.filter(modelo.email == email_novo).first():
            return erro("Este e-mail já está em uso por outra conta.", 409)
        novos["email"] = email_novo

    if cpf_novo:
        if cpf_em_uso(cpf_novo, ignorar=(modelo, g.usuario_id)):
            return erro(MSG_CPF_EM_USO, 409)
        novos["cpf"] = cpf_novo

    if crn_novo:
        if Nutricionista.query.filter(Nutricionista.crn == crn_novo).first():
            return erro("Este CRN já está cadastrado em outra conta.", 409)
        novos["crn"] = crn_novo

    if not novos:
        return jsonify(_conta_dict(usuario)), 200

    for campo, valor in novos.items():
        setattr(usuario, campo, valor)
    try:
        if "cpf" in novos:
            registrar_cpf(novos["cpf"], g.tipo_usuario, g.usuario_id)
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        current_app.logger.warning("Edição de conta recusada por restrição do banco", exc_info=True)
        if "cpf" in novos and cpf_em_uso(novos["cpf"], ignorar=(modelo, g.usuario_id)):
            return erro(MSG_CPF_EM_USO, 409)
        return erro("Os dados conflitam com outra conta já cadastrada.", 409)
    return jsonify(_conta_dict(usuario)), 200


def _foto_logada():
    return db.session.get(FotoPerfil, (g.tipo_usuario, g.usuario_id))


@conta_bp.get("/foto")
@papel_requerido("cliente", "nutricionista")
@tratar_banco
def obter_foto():
    foto = _foto_logada()
    return jsonify(foto=foto_data_url(foto.imagem) if foto else None), 200


@conta_bp.put("/foto")
@papel_requerido("cliente", "nutricionista")
@tratar_banco
def salvar_foto():
    """Recebe {imagem: "data:image/jpeg;base64,..."} e substitui a foto atual."""
    try:
        texto = json_body().get("imagem")
        correspondencia = _FOTO_RE.fullmatch(texto) if isinstance(texto, str) else None
        if not correspondencia:
            raise ValueError("Envie a foto como imagem JPEG.")
        if len(correspondencia.group(1)) > LIMITE_FOTO_BYTES * 4 // 3 + 4:
            raise ValueError("A foto é grande demais.")
        try:
            imagem = base64.b64decode(correspondencia.group(1), validate=True)
        except (binascii.Error, ValueError) as exc:
            raise ValueError("Foto inválida.") from exc
        if not imagem.startswith(b"\xff\xd8\xff") or len(imagem) > LIMITE_FOTO_BYTES:  # assinatura JPEG
            raise ValueError("Foto inválida ou grande demais.")
    except ValueError as exc:
        return erro(str(exc), 400)

    foto = _foto_logada()
    if foto:
        foto.imagem = imagem
    else:
        db.session.add(FotoPerfil(tipo_usuario=g.tipo_usuario, id_usuario=g.usuario_id, imagem=imagem))
    db.session.commit()
    return jsonify(foto=foto_data_url(imagem)), 200


@conta_bp.delete("/foto")
@papel_requerido("cliente", "nutricionista")
@tratar_banco
def remover_foto():
    foto = _foto_logada()
    if foto:
        db.session.delete(foto)
        db.session.commit()
    return jsonify(foto=None), 200


@conta_bp.post("/excluir")
@papel_requerido("cliente", "nutricionista")
@tratar_banco
def excluir_conta():
    """Exclui a conta logada e os dados dela (LGPD). Corpo: {"senha": "...", "confirmacao": "EXCLUIR"}.

    Pede a senha e a palavra EXCLUIR para ninguém apagar por engano (ou com o celular de outra pessoa
    destravado). Regras do que é apagado em services/exclusao_conta.py. O token continua válido até
    expirar, mas a conta não existe mais e os IDs nunca são reaproveitados.
    """
    _, usuario = _usuario_logado()
    if usuario is None:
        return erro("Usuário não encontrado.", 404)
    try:
        data = json_body()
        senha = data.get("senha")
        if not isinstance(senha, str) or not senha:
            raise ValueError("Informe sua senha para excluir a conta.")
        if str(data.get("confirmacao", "")).strip().upper() != exclusao_conta.CONFIRMACAO:
            raise ValueError(f"Digite {exclusao_conta.CONFIRMACAO} para confirmar a exclusão.")
    except ValueError as exc:
        return erro(str(exc), 400)
    if not _senha_confere(usuario.senha, senha):
        return erro("Senha incorreta.", 403)

    if g.tipo_usuario == "cliente":
        exclusao_conta.apagar_cliente(usuario)
    else:
        motivo = exclusao_conta.motivo_para_manter_profissional(usuario)
        if motivo:
            return erro(motivo, 409)
        exclusao_conta.apagar_profissional(usuario)
    db.session.commit()
    current_app.logger.info("Conta excluída pelo próprio usuário (%s)", g.tipo_usuario)
    return jsonify(excluida=True), 200
