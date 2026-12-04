"""Testes isolados; o banco MySQL real nunca é usado por esta suíte (SQLite em memória)."""

import re
from datetime import datetime, timedelta, timezone

import pytest
from werkzeug.security import check_password_hash

from app import create_app
from extensions import db, mail
from models import Cliente, CodigoRecuperacaoSenha, Consentimento, Nutricionista

# CPFs com dígitos verificadores válidos (gerados para teste).
CPF_ANA = "12345678909"
CPF_BRUNO = "98765432100"
CPF_CARLA = "11144477735"
CPF_DAVI = "24681357928"


class ConfigTeste:
    TESTING = True
    SECRET_KEY = "chave-de-teste-com-mais-de-trinta-e-dois-bytes"
    JWT_SECRET_KEY = "outra-chave-de-teste-com-mais-de-trinta-e-dois-bytes"
    JWT_ACCESS_TOKEN_EXPIRES = 1800
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    # Com TESTING, o Flask-Mail não envia nada: só registra as mensagens.
    MAIL_SERVER = "localhost"
    MAIL_DEFAULT_SENDER = "nao-responda@verdiva.test"
    # A maioria dos testes cadastra direto; os testes do código (PIN) usam ConfigComCodigo.
    CADASTRO_EXIGE_CODIGO = False


@pytest.fixture
def client():
    app = create_app(ConfigTeste)
    with app.app_context():
        db.create_all()
        with app.test_client() as test_client:
            yield test_client
        db.session.remove()
        db.drop_all()


def cliente_json(**alteracoes):
    dados = {
        "nome": "Ana Silva",
        "cpf": CPF_ANA,
        "data_nascimento": "2000-01-31",
        "telefone": "11999999999",
        "email": "ana@example.com",
        "sexo": "Feminino",
        "atividade": "Sim",
        "senha": "uma-senha-segura",
        "aceite_termos": True,
    }
    # Atalho dos testes: id_nutricionista=<id> vira o CRN desse profissional (a API só aceita o CRN).
    id_nutri = alteracoes.pop("id_nutricionista", None)
    if id_nutri is not None:
        dados["crn_nutricionista"] = db.session.get(Nutricionista, id_nutri).crn
    dados.update(alteracoes)
    return dados


def nutricionista_json(**alteracoes):
    dados = {
        "nome": "Bruno Lima",
        "cpf": CPF_BRUNO,
        "tipo_profissional": "nutricionista",
        "crn": "CRN-3 12345",
        "data_nascimento": "1990-06-15",
        "telefone": "11988887777",
        "email": "bruno@example.com",
        "senha": "outra-senha-segura",
        "aceite_termos": True,
    }
    dados.update(alteracoes)
    return dados


def cadastrar(client, tipo, dados):
    resposta = client.post(f"/auth/cadastro/{tipo}", json=dados)
    assert resposta.status_code == 201, resposta.json
    return resposta.json["id"]


def entrar(client, email, senha, tipo):
    login = client.post("/auth/login", json={"email": email, "senha": senha, "tipo_usuario": tipo})
    assert login.status_code == 200, login.json
    return {"Authorization": f"Bearer {login.json['access_token']}"}


def criar_nutricionista_logado(client, **alteracoes):
    dados = nutricionista_json(**alteracoes)
    id_nutri = cadastrar(client, "nutricionista", dados)
    return id_nutri, entrar(client, dados["email"], dados["senha"], "nutricionista")


def criar_cliente_logado(client, **alteracoes):
    dados = cliente_json(**alteracoes)
    id_cliente = cadastrar(client, "cliente", dados)
    return id_cliente, entrar(client, dados["email"], dados["senha"], "cliente")


# ---------------------------------------------------------------- autenticação


def test_cadastro_salva_hash_e_login_emite_jwt(client):
    resposta = client.post("/auth/cadastro/cliente", json=cliente_json())
    assert resposta.status_code == 201

    usuario = db.session.get(Cliente, resposta.json["id"])
    assert usuario.senha != "uma-senha-segura"
    assert check_password_hash(usuario.senha, "uma-senha-segura")

    login = client.post(
        "/auth/login",
        json={"email": "ana@example.com", "senha": "uma-senha-segura", "tipo_usuario": "cliente"},
    )
    assert login.status_code == 200
    assert login.json["tipo_usuario"] == "cliente"

    tipo_incorreto = client.post(
        "/auth/login",
        json={"email": "ana@example.com", "senha": "uma-senha-segura", "tipo_usuario": "nutricionista"},
    )
    assert tipo_incorreto.status_code == 401

    perfil = client.get("/auth/me", headers={"Authorization": f"Bearer {login.json['access_token']}"})
    assert perfil.status_code == 200
    assert perfil.json["email"] == "ana@example.com"
    assert perfil.json["nutricionista"] is None


def test_email_duplicado_e_credenciais_invalidas(client):
    assert client.post("/auth/cadastro/cliente", json=cliente_json()).status_code == 201
    duplicado = client.post("/auth/cadastro/cliente", json=cliente_json(cpf=CPF_CARLA))
    assert duplicado.status_code == 409

    login = client.post("/auth/login", json={"email": "ana@example.com", "senha": "senha-errada"})
    assert login.status_code == 401


def test_rota_protegida_exige_token(client):
    assert client.get("/auth/me").status_code == 401
    assert client.get("/profissional/clientes").status_code == 401


def test_cadastro_e_login_de_nutricionista(client):
    resposta = client.post("/auth/cadastro/nutricionista", json=nutricionista_json())
    assert resposta.status_code == 201
    usuario = db.session.get(Nutricionista, resposta.json["id"])
    assert check_password_hash(usuario.senha, "outra-senha-segura")

    login = client.post(
        "/auth/login",
        json={"email": "bruno@example.com", "senha": "outra-senha-segura", "tipo_usuario": "nutricionista"},
    )
    assert login.status_code == 200
    assert login.json["tipo_usuario"] == "nutricionista"


def test_cpf_invalido_e_rejeitado(client):
    for cpf in ("12345678901", "11111111111", "123"):
        resposta = client.post("/auth/cadastro/cliente", json=cliente_json(cpf=cpf))
        assert resposta.status_code == 400, cpf


def test_cadastro_exige_aceite_e_registra_consentimento(client):
    sem_aceite = client.post("/auth/cadastro/cliente", json=cliente_json(aceite_termos=False))
    assert sem_aceite.status_code == 400
    ausente = cliente_json()
    del ausente["aceite_termos"]
    assert client.post("/auth/cadastro/cliente", json=ausente).status_code == 400
    assert Consentimento.query.count() == 0

    id_cliente = cadastrar(client, "cliente", cliente_json())
    registro = Consentimento.query.one()
    assert (registro.tipo_usuario, registro.id_usuario) == ("cliente", id_cliente)
    assert registro.versao_termos


def test_data_de_nascimento_futura_e_rejeitada(client):
    resposta = client.post("/auth/cadastro/cliente", json=cliente_json(data_nascimento="2999-01-01"))
    assert resposta.status_code == 400


# ------------------------------------------------ estudante x nutricionista (CRN)


def test_estudante_cadastra_sem_crn_e_nutricionista_exige_crn(client):
    estudante = nutricionista_json(tipo_profissional="estudante", email="est@example.com")
    del estudante["crn"]
    id_estudante = cadastrar(client, "nutricionista", estudante)
    conta = db.session.get(Nutricionista, id_estudante)
    assert conta.tipo_profissional == "estudante" and conta.crn is None

    # CRN enviado por estudante é descartado.
    com_crn = nutricionista_json(tipo_profissional="estudante", cpf=CPF_CARLA, email="est2@example.com")
    assert db.session.get(Nutricionista, cadastrar(client, "nutricionista", com_crn)).crn is None

    sem_crn = nutricionista_json(cpf=CPF_DAVI, email="sem-crn@example.com")
    del sem_crn["crn"]
    assert client.post("/auth/cadastro/nutricionista", json=sem_crn).status_code == 400
    em_branco = nutricionista_json(cpf=CPF_DAVI, email="sem-crn@example.com", crn="   ")
    assert client.post("/auth/cadastro/nutricionista", json=em_branco).status_code == 400
    invalido = nutricionista_json(cpf=CPF_DAVI, email="sem-crn@example.com", tipo_profissional="medico")
    assert client.post("/auth/cadastro/nutricionista", json=invalido).status_code == 400


def test_crn_e_padronizado_e_nao_pode_repetir(client):
    id_nutri = cadastrar(client, "nutricionista", nutricionista_json(crn="crn3 12345"))
    assert db.session.get(Nutricionista, id_nutri).crn == "CRN-3/12345"

    repetido = nutricionista_json(cpf=CPF_CARLA, email="carla@example.com", crn="CRN-3/12345")
    resposta = client.post("/auth/cadastro/nutricionista", json=repetido)
    assert resposta.status_code == 409 and "CRN" in resposta.json["erro"]

    for crn in ("12345", "CRN-3", "CRM-3/12345"):
        invalido = nutricionista_json(cpf=CPF_CARLA, email="carla@example.com", crn=crn)
        assert client.post("/auth/cadastro/nutricionista", json=invalido).status_code == 400, crn


def test_me_informa_tipo_profissional(client):
    _, headers = criar_nutricionista_logado(client)
    perfil = client.get("/auth/me", headers=headers).json
    assert perfil["tipo_profissional"] == "nutricionista" and perfil["crn"] == "CRN-3/12345"

    estudante = nutricionista_json(tipo_profissional="estudante", cpf=CPF_CARLA, email="est@example.com")
    del estudante["crn"]
    cadastrar(client, "nutricionista", estudante)
    headers_est = entrar(client, "est@example.com", estudante["senha"], "nutricionista")
    perfil_est = client.get("/auth/me", headers=headers_est).json
    assert perfil_est["tipo_profissional"] == "estudante" and perfil_est["crn"] is None


def test_estudante_nao_aparece_nem_recebe_cliente(client):
    id_nutri = cadastrar(client, "nutricionista", nutricionista_json())
    estudante = nutricionista_json(tipo_profissional="estudante", cpf=CPF_CARLA, email="est@example.com")
    del estudante["crn"]
    id_estudante = cadastrar(client, "nutricionista", estudante)

    # Só dá para achar o profissional pelo CRN; estudante não tem CRN e não aparece.
    achados = client.get("/nutricionistas", query_string={"crn": "CRN-3/12345"}).json["nutricionistas"]
    assert [n["crn"] for n in achados] == [db.session.get(Nutricionista, id_nutri).crn]

    # Estudante não tem CRN: no cadastro do cliente e no vínculo, o ID dele não serve para nada.
    recusado = client.post("/auth/cadastro/cliente", json={**cliente_json(), "id_nutricionista": id_estudante})
    assert recusado.status_code == 400 and "CRN" in recusado.json["erro"]
    _, headers = criar_cliente_logado(client)
    vinculo = client.patch("/cliente/nutricionista", json={"id_nutricionista": id_estudante}, headers=headers)
    assert vinculo.status_code == 400


# ---------------------------------------------------- vínculo cliente-nutricionista


def test_busca_por_crn_nao_vaza_dados_sensiveis(client):
    cadastrar(client, "nutricionista", nutricionista_json())
    resposta = client.get("/nutricionistas", query_string={"crn": "CRN-3/12345"})
    assert resposta.status_code == 200
    item = resposta.json["nutricionistas"][0]
    assert set(item) == {"nome", "crn"}  # nem o ID (o vínculo é pelo CRN)


def test_nao_existe_lista_publica_de_nutricionistas(client):
    cadastrar(client, "nutricionista", nutricionista_json())
    for rota in ("/nutricionistas", "/nutricionistas?crn=", "/nutricionistas?crn=%20%20"):
        resposta = client.get(rota)
        assert resposta.status_code == 400 and "CRN" in resposta.json["erro"]


def test_cliente_vincula_e_desvincula_nutricionista(client):
    id_nutri = cadastrar(client, "nutricionista", nutricionista_json())
    _, headers = criar_cliente_logado(client)

    # Aceita as variações do CRN, como a busca.
    vinculo = client.patch("/cliente/nutricionista", json={"crn": "crn3 12345"}, headers=headers)
    assert vinculo.status_code == 200, vinculo.json
    assert vinculo.json["nutricionista"] == {"nome": "Bruno Lima", "crn": db.session.get(Nutricionista, id_nutri).crn}
    assert client.get("/auth/me", headers=headers).json["id_nutricionista"] == id_nutri

    inexistente = client.patch("/cliente/nutricionista", json={"crn": "CRN-3/99999"}, headers=headers)
    assert inexistente.status_code == 404
    for invalido in ({"crn": "abc"}, {"crn": 12345}, {"crn": "  "}, {}):
        assert client.patch("/cliente/nutricionista", json=invalido, headers=headers).status_code == 400

    remover = client.patch("/cliente/nutricionista", json={"crn": None}, headers=headers)
    assert remover.status_code == 200 and remover.json["nutricionista"] is None


def test_cliente_nao_escolhe_nutricionista_pelo_id(client):
    """Com os IDs em sequência, aceitar o ID permitiria percorrer todos os profissionais (sem lista pública)
    e, vinculado, ver os alimentos próprios de qualquer um."""
    id_nutri = cadastrar(client, "nutricionista", nutricionista_json())
    _, headers = criar_cliente_logado(client)
    for corpo in ({"id_nutricionista": id_nutri}, {"id_nutricionista": id_nutri, "crn": None}):
        resposta = client.patch("/cliente/nutricionista", json=corpo, headers=headers)
        assert resposta.status_code in (200, 400)
        assert client.get("/auth/me", headers=headers).json["id_nutricionista"] is None
    cadastro = client.post("/auth/cadastro/cliente", json={
        **cliente_json(cpf=CPF_CARLA, email="carla@example.com"), "id_nutricionista": id_nutri})
    assert cadastro.status_code == 400
    assert Cliente.query.filter_by(email="carla@example.com").first() is None
    # Pelo CRN funciona, no cadastro.
    id_davi = cadastrar(client, "cliente", cliente_json(cpf=CPF_DAVI, email="davi@example.com", crn_nutricionista="CRN-3/12345"))
    assert db.session.get(Cliente, id_davi).id_nutricionista == id_nutri


def test_nutricionista_nao_usa_rota_de_cliente_e_vice_versa(client):
    _, headers_nutri = criar_nutricionista_logado(client)
    _, headers_cliente = criar_cliente_logado(client)
    patch = client.patch("/cliente/nutricionista", json={"crn": None}, headers=headers_nutri)
    assert patch.status_code == 403
    assert client.get("/profissional/clientes", headers=headers_cliente).status_code == 403


# --------------------------------------------------- área do profissional + anamnese


def test_profissional_so_ve_os_proprios_clientes(client):
    id_bruno, headers_bruno = criar_nutricionista_logado(client)
    id_carla, headers_carla = criar_nutricionista_logado(
        client, nome="Carla Souza", cpf=CPF_CARLA, email="carla@example.com", crn="CRN-4/54321"
    )
    id_ana = cadastrar(client, "cliente", cliente_json(id_nutricionista=id_bruno))
    cadastrar(
        client,
        "cliente",
        cliente_json(nome="Davi", cpf=CPF_DAVI, email="davi@example.com", id_nutricionista=id_carla),
    )

    lista = client.get("/profissional/clientes", headers=headers_bruno).json["clientes"]
    assert [c["nome"] for c in lista] == ["Ana Silva"]
    assert "cpf" not in lista[0] and "senha" not in lista[0]

    assert client.get(f"/profissional/clientes/{id_ana}", headers=headers_bruno).status_code == 200
    # Cliente de outro profissional responde igual a "não existe".
    assert client.get(f"/profissional/clientes/{id_ana}", headers=headers_carla).status_code == 404
    assert client.get("/profissional/clientes/9999", headers=headers_bruno).status_code == 404

    busca = client.get("/profissional/clientes?q=ana", headers=headers_bruno).json["clientes"]
    assert len(busca) == 1
    assert client.get("/profissional/clientes?q=zzz", headers=headers_bruno).json["clientes"] == []

    resumo = client.get("/profissional/resumo", headers=headers_bruno).json
    assert resumo["total_clientes"] == 1 and resumo["total_anamneses"] == 0


def test_anamnese_cria_historico_e_respeita_vinculo(client):
    id_bruno, headers_bruno = criar_nutricionista_logado(client)
    _, headers_carla = criar_nutricionista_logado(
        client, nome="Carla Souza", cpf=CPF_CARLA, email="carla@example.com", crn="CRN-4/54321"
    )
    id_ana = cadastrar(client, "cliente", cliente_json(id_nutricionista=id_bruno))
    url = f"/profissional/clientes/{id_ana}/anamnese"

    assert client.get(url, headers=headers_bruno).json["anamneses"] == []

    assert client.post(url, json={"historico_saude": "   "}, headers=headers_bruno).status_code == 400
    assert client.post(url, json={"medicamentos": 123}, headers=headers_bruno).status_code == 400
    assert client.post(url, json={"observacoes": "x" * 5001}, headers=headers_bruno).status_code == 400

    primeira = client.post(
        url, json={"historico_saude": "Hipertensão", "consumo_agua": "1 L/dia"}, headers=headers_bruno
    )
    assert primeira.status_code == 201
    assert primeira.json["historico_saude"] == "Hipertensão"
    segunda = client.post(
        url, json={"historico_saude": "Hipertensão controlada", "qualidade_sono": "Boa"}, headers=headers_bruno
    )
    assert segunda.status_code == 201

    historico = client.get(url, headers=headers_bruno).json["anamneses"]
    assert len(historico) == 2
    assert historico[0]["id"] == segunda.json["id"]  # mais recente primeiro

    # Outro profissional não lê nem grava anamnese de cliente que não é dele.
    assert client.get(url, headers=headers_carla).status_code == 404
    assert client.post(url, json={"observacoes": "x"}, headers=headers_carla).status_code == 404

    assert client.get("/profissional/resumo", headers=headers_bruno).json["total_anamneses"] == 2


def test_rota_inexistente_responde_json(client):
    resposta = client.get("/nao-existe")
    assert resposta.status_code == 404
    assert resposta.json["erro"]


# ---------------------------------------------------------------- recuperação de senha


def pedir_codigo(client, email="ana@example.com", tipo="cliente"):
    """Pede o código e devolve (resposta, código lido do e-mail ou None se nada foi enviado)."""
    with mail.record_messages() as enviados:
        resposta = client.post("/auth/senha/esqueci", json={"email": email, "tipo_usuario": tipo})
    codigo = re.search(r"\b(\d{6})\b", enviados[0].body).group(1) if enviados else None
    return resposta, codigo


def verificar(client, codigo, email="ana@example.com", tipo="cliente"):
    return client.post("/auth/senha/verificar", json={"email": email, "tipo_usuario": tipo, "codigo": codigo})


def test_recuperacao_de_senha_fluxo_completo(client):
    cadastrar(client, "cliente", cliente_json())
    resposta, codigo = pedir_codigo(client)
    assert resposta.status_code == 200
    assert codigo is not None

    registro = CodigoRecuperacaoSenha.query.one()
    assert registro.codigo_hash != codigo  # só o hash fica no banco

    verificado = verificar(client, codigo)
    assert verificado.status_code == 200
    token = verificado.json["token_redefinicao"]
    cabecalho = {"Authorization": f"Bearer {token}"}

    # O token de redefinição não abre áreas logadas.
    assert client.get("/auth/me", headers=cabecalho).status_code == 401
    assert client.patch("/cliente/nutricionista", json={"crn": None}, headers=cabecalho).status_code == 401

    curta = client.post("/auth/senha/redefinir", json={"nova_senha": "curta"}, headers=cabecalho)
    assert curta.status_code == 400
    alterada = client.post("/auth/senha/redefinir", json={"nova_senha": "minha-senha-nova"}, headers=cabecalho)
    assert alterada.status_code == 200

    # Uso único: o mesmo token e o mesmo código não servem de novo.
    assert client.post("/auth/senha/redefinir", json={"nova_senha": "outra-senha-nova"}, headers=cabecalho).status_code == 401
    assert verificar(client, codigo).status_code == 400

    entrar(client, "ana@example.com", "minha-senha-nova", "cliente")
    antiga = client.post("/auth/login", json={"email": "ana@example.com", "senha": "uma-senha-segura"})
    assert antiga.status_code == 401


def test_recuperacao_nao_revela_se_o_email_existe(client):
    cadastrar(client, "cliente", cliente_json())
    existe, codigo = pedir_codigo(client)
    nao_existe, sem_codigo = pedir_codigo(client, email="ninguem@example.com")
    tipo_errado, sem_codigo_2 = pedir_codigo(client, tipo="nutricionista")

    assert existe.status_code == nao_existe.status_code == tipo_errado.status_code == 200
    assert existe.json == nao_existe.json == tipo_errado.json
    assert codigo is not None and sem_codigo is None and sem_codigo_2 is None


def test_codigo_bloqueia_apos_tentativas_e_tem_intervalo_de_envio(client):
    cadastrar(client, "cliente", cliente_json())
    _, codigo = pedir_codigo(client)
    errado = "000000" if codigo != "000000" else "111111"
    for _ in range(5):
        assert verificar(client, errado).status_code == 400
    # Esgotadas as tentativas, nem o código certo vale mais.
    assert verificar(client, codigo).status_code == 400

    # Pedido repetido em menos de 1 minuto: mesma resposta, mas nenhum e-mail novo.
    resposta, novo = pedir_codigo(client)
    assert resposta.status_code == 200 and novo is None


def test_codigo_expirado_e_novo_codigo_invalida_o_anterior(client):
    cadastrar(client, "cliente", cliente_json())
    _, primeiro = pedir_codigo(client)
    registro = CodigoRecuperacaoSenha.query.one()
    registro.criado_em -= timedelta(minutes=2)  # passa do intervalo mínimo entre envios
    db.session.commit()

    _, segundo = pedir_codigo(client)
    assert segundo is not None
    if primeiro != segundo:
        assert verificar(client, primeiro).status_code == 400

    atual = CodigoRecuperacaoSenha.query.filter(CodigoRecuperacaoSenha.usado_em.is_(None)).one()
    atual.expira_em = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(seconds=1)
    db.session.commit()
    assert verificar(client, segundo).status_code == 400


def test_token_de_login_nao_redefine_senha(client):
    _, headers = criar_cliente_logado(client)
    resposta = client.post("/auth/senha/redefinir", json={"nova_senha": "minha-senha-nova"}, headers=headers)
    assert resposta.status_code == 401


def test_recuperacao_so_com_email_descobre_o_tipo_da_conta(client):
    cadastrar(client, "nutricionista", nutricionista_json())
    with mail.record_messages() as enviados:
        resposta = client.post("/auth/senha/esqueci", json={"email": "bruno@example.com"})
    assert resposta.status_code == 200
    assert enviados and enviados[0].recipients == ["bruno@example.com"]
    codigo = re.search(r"\b(\d{6})\b", enviados[0].body).group(1)

    verificado = client.post("/auth/senha/verificar", json={"email": "bruno@example.com", "codigo": codigo})
    assert verificado.status_code == 200
    cabecalho = {"Authorization": f"Bearer {verificado.json['token_redefinicao']}"}
    assert client.post("/auth/senha/redefinir", json={"nova_senha": "senha-nova-do-bruno"}, headers=cabecalho).status_code == 200
    entrar(client, "bruno@example.com", "senha-nova-do-bruno", "nutricionista")


# ---------------------------------------------------------------- cliente cadastrado pelo profissional


def novo_cliente_json(**alteracoes):
    dados = cliente_json(cpf=CPF_CARLA, email="carla@example.com", nome="Carla Souza")
    for campo in ("senha", "id_nutricionista"):
        dados.pop(campo, None)
    dados["avaliacao"] = {"peso": "72,5", "altura": 165, "circunferencia_cintura": 80, "percentual_gordura": 28.4}
    dados["anamnese"] = {"historico_saude": "Hipertensão controlada", "consumo_agua": "1,5 L por dia"}
    dados.update(alteracoes)
    return dados


def test_profissional_cadastra_cliente_com_avaliacao_e_anamnese(client):
    _, headers = criar_nutricionista_logado(client)
    resposta = client.post("/profissional/clientes", json=novo_cliente_json(), headers=headers)
    assert resposta.status_code == 201, resposta.json
    id_cliente = resposta.json["id"]

    # Já aparece na lista do profissional, vinculado a ele.
    lista = client.get("/profissional/clientes", headers=headers).json["clientes"]
    assert [c["id"] for c in lista] == [id_cliente]
    assert Consentimento.query.filter_by(tipo_usuario="cliente", id_usuario=id_cliente).count() == 1

    avaliacoes = client.get(f"/profissional/clientes/{id_cliente}/avaliacoes", headers=headers).json["avaliacoes"]
    assert len(avaliacoes) == 1
    assert avaliacoes[0]["peso"] == 72.5 and avaliacoes[0]["altura"] == 165.0
    assert avaliacoes[0]["imc"] == 26.6
    assert avaliacoes[0]["circunferencia_cintura"] == 80.0 and avaliacoes[0]["circunferencia_quadril"] is None

    anamneses = client.get(f"/profissional/clientes/{id_cliente}/anamnese", headers=headers).json["anamneses"]
    assert anamneses[0]["historico_saude"] == "Hipertensão controlada"

    # Sem senha conhecida: o cliente cria a dele pela recuperação de senha.
    with mail.record_messages() as enviados:
        client.post("/auth/senha/esqueci", json={"email": "carla@example.com"})
    codigo = re.search(r"\b(\d{6})\b", enviados[0].body).group(1)
    token = client.post("/auth/senha/verificar", json={"email": "carla@example.com", "codigo": codigo}).json["token_redefinicao"]
    client.post("/auth/senha/redefinir", json={"nova_senha": "senha-da-carla"}, headers={"Authorization": f"Bearer {token}"})
    entrar(client, "carla@example.com", "senha-da-carla", "cliente")


def test_cadastro_pelo_profissional_valida_dados(client):
    _, headers = criar_nutricionista_logado(client)
    sem_peso = novo_cliente_json(avaliacao={"altura": 165})
    assert client.post("/profissional/clientes", json=sem_peso, headers=headers).status_code == 400
    altura_absurda = novo_cliente_json(avaliacao={"peso": 70, "altura": 1.65})
    assert client.post("/profissional/clientes", json=altura_absurda, headers=headers).status_code == 400
    sem_aceite = novo_cliente_json(aceite_termos=False)
    assert client.post("/profissional/clientes", json=sem_aceite, headers=headers).status_code == 400
    assert Cliente.query.count() == 0  # nada fica gravado pela metade

    # Anamnese é opcional.
    sem_anamnese = novo_cliente_json(anamnese={})
    assert client.post("/profissional/clientes", json=sem_anamnese, headers=headers).status_code == 201
    assert client.post("/profissional/clientes", json=sem_anamnese, headers=headers).status_code == 409


def test_estudante_cadastra_cliente_e_cliente_nao_cadastra(client):
    _, headers_cliente = criar_cliente_logado(client)
    assert client.post("/profissional/clientes", json=novo_cliente_json(), headers=headers_cliente).status_code == 403

    id_estudante, headers_estudante = criar_nutricionista_logado(client, tipo_profissional="estudante", crn=None)
    resposta = client.post("/profissional/clientes", json=novo_cliente_json(), headers=headers_estudante)
    assert resposta.status_code == 201, resposta.json
    id_cliente = resposta.json["id"]
    assert db.session.get(Cliente, id_cliente).id_nutricionista == id_estudante
    lista = client.get("/profissional/clientes", headers=headers_estudante).json["clientes"]
    assert [c["id"] for c in lista] == [id_cliente]
    assert client.get(f"/profissional/clientes/{id_cliente}/avaliacoes", headers=headers_estudante).status_code == 200

    # Não há lista pública: o estudante (sem CRN) não pode ser encontrado pelo cliente.
    assert client.get("/nutricionistas").status_code == 400


def test_nova_avaliacao_entra_no_historico_e_respeita_vinculo(client):
    _, headers_bruno = criar_nutricionista_logado(client)
    id_cliente = client.post("/profissional/clientes", json=novo_cliente_json(), headers=headers_bruno).json["id"]
    nova = client.post(f"/profissional/clientes/{id_cliente}/avaliacoes", json={"peso": 70, "altura": 165}, headers=headers_bruno)
    assert nova.status_code == 201
    assert nova.json["circunferencia_cintura"] is None
    historico = client.get(f"/profissional/clientes/{id_cliente}/avaliacoes", headers=headers_bruno).json["avaliacoes"]
    assert [a["peso"] for a in historico] == [70.0, 72.5]

    _, headers_outro = criar_nutricionista_logado(
        client, cpf=CPF_DAVI, email="davi@example.com", crn="CRN-3 54321"
    )
    assert client.get(f"/profissional/clientes/{id_cliente}/avaliacoes", headers=headers_outro).status_code == 404
    assert client.post(f"/profissional/clientes/{id_cliente}/avaliacoes", json={"peso": 70, "altura": 165}, headers=headers_outro).status_code == 404


def test_cliente_ve_a_propria_evolucao(client):
    id_nutri, headers_nutri = criar_nutricionista_logado(client)
    id_cliente, headers_cliente = criar_cliente_logado(client)
    assert client.get("/cliente/avaliacoes", headers=headers_cliente).json["avaliacoes"] == []

    client.patch("/cliente/nutricionista", json={"crn": "CRN-3/12345"}, headers=headers_cliente)
    for peso in (80, 77.5):
        dados = {"peso": peso, "altura": 170, "circunferencia_cintura": 90, "observacoes": "Nota do profissional"}
        assert client.post(f"/profissional/clientes/{id_cliente}/avaliacoes", json=dados, headers=headers_nutri).status_code == 201

    avaliacoes = client.get("/cliente/avaliacoes", headers=headers_cliente).json["avaliacoes"]
    assert [a["peso"] for a in avaliacoes] == [77.5, 80.0]  # mais recente primeiro
    assert avaliacoes[0]["imc"] == 26.8 and avaliacoes[0]["circunferencia_cintura"] == 90.0
    assert all("observacoes" not in a for a in avaliacoes)

    # Só o próprio cliente: outro cliente não vê nada e o profissional usa a rota dele.
    _, headers_outro = criar_cliente_logado(client, cpf=CPF_DAVI, email="davi@example.com")
    assert client.get("/cliente/avaliacoes", headers=headers_outro).json["avaliacoes"] == []
    assert client.get("/cliente/avaliacoes", headers=headers_nutri).status_code == 403


def test_lista_mostra_codigo_e_ultima_avaliacao_e_busca_por_codigo(client):
    _, headers = criar_nutricionista_logado(client)
    id_cliente = client.post("/profissional/clientes", json=novo_cliente_json(), headers=headers).json["id"]
    [item] = client.get("/profissional/clientes", headers=headers).json["clientes"]
    assert item["codigo"] == f"#{id_cliente:04d}"
    assert item["ultima_avaliacao"] is not None

    assert len(client.get(f"/profissional/clientes?q=%23{id_cliente:04d}", headers=headers).json["clientes"]) == 1
    assert len(client.get(f"/profissional/clientes?q={id_cliente}", headers=headers).json["clientes"]) == 1
    assert client.get("/profissional/clientes?q=99999", headers=headers).json["clientes"] == []

    resumo = client.get("/profissional/resumo", headers=headers).json
    assert resumo["total_avaliacoes"] == 1
    assert resumo["clientes_recentes"][0]["codigo"] == item["codigo"]
    assert client.get(f"/profissional/clientes/{id_cliente}", headers=headers).json["ultima_avaliacao"] == item["ultima_avaliacao"]


# ---------------------------------------------------------------- vínculos: CRN e cliente existente


def test_busca_de_nutricionista_pelo_crn(client):
    id_nutri = cadastrar(client, "nutricionista", nutricionista_json())  # CRN-3/12345
    for digitado in ("CRN-3/12345", "crn3 12345", "CRN 3 12345"):
        achados = client.get("/nutricionistas", query_string={"crn": digitado}).json["nutricionistas"]
        assert [n["crn"] for n in achados] == [db.session.get(Nutricionista, id_nutri).crn]
    assert client.get("/nutricionistas", query_string={"crn": "CRN-4/99999"}).json["nutricionistas"] == []
    assert client.get("/nutricionistas", query_string={"crn": "abc"}).status_code == 400


def pedir_vinculo(client, headers, email="ana@example.com"):
    with mail.record_messages() as enviados:
        resposta = client.post("/profissional/clientes/vincular/solicitar", json={"email": email}, headers=headers)
    codigo = re.search(r"\b(\d{6})\b", enviados[0].body).group(1) if enviados else None
    return resposta, codigo, (enviados[0].body if enviados else None)


def test_estudante_vincula_cliente_existente_com_codigo_do_cliente(client):
    id_nutri, headers_nutri = criar_nutricionista_logado(client)
    id_cliente = cadastrar(client, "cliente", cliente_json(id_nutricionista=id_nutri))
    id_estudante, headers_estudante = criar_nutricionista_logado(
        client, nome="Eva Estudante", cpf=CPF_DAVI, email="eva@example.com", tipo_profissional="estudante", crn=None
    )

    resposta, codigo, corpo = pedir_vinculo(client, headers_estudante)
    assert resposta.status_code == 200 and codigo
    assert "Eva Estudante" in corpo and "estudante de nutrição" in corpo
    assert "Bruno Lima" in corpo  # o cliente é avisado de que deixará o profissional atual

    # Antes de confirmar, o estudante não vê nada do cliente.
    assert client.get(f"/profissional/clientes/{id_cliente}", headers=headers_estudante).status_code == 404

    errado = "000000" if codigo != "000000" else "111111"
    confirmar = "/profissional/clientes/vincular/confirmar"
    assert client.post(confirmar, json={"email": "ana@example.com", "codigo": errado}, headers=headers_estudante).status_code == 400
    ok = client.post(confirmar, json={"email": "ana@example.com", "codigo": codigo}, headers=headers_estudante)
    assert ok.status_code == 200 and ok.json["id"] == id_cliente

    assert db.session.get(Cliente, id_cliente).id_nutricionista == id_estudante
    assert client.get(f"/profissional/clientes/{id_cliente}", headers=headers_estudante).status_code == 200
    assert client.get(f"/profissional/clientes/{id_cliente}", headers=headers_nutri).status_code == 404
    # Código de uso único; e o cliente já é dele.
    assert client.post(confirmar, json={"email": "ana@example.com", "codigo": codigo}, headers=headers_estudante).status_code == 400
    assert pedir_vinculo(client, headers_estudante)[0].status_code == 409


def test_vinculo_nao_revela_emails_e_codigo_e_do_profissional_que_pediu(client):
    _, headers_nutri = criar_nutricionista_logado(client)
    cadastrar(client, "cliente", cliente_json())
    _, headers_outro = criar_nutricionista_logado(client, cpf=CPF_DAVI, email="davi@example.com", crn="CRN-3 54321")

    existe, codigo, _ = pedir_vinculo(client, headers_nutri)
    nao_existe, sem_codigo, _ = pedir_vinculo(client, headers_nutri, email="ninguem@example.com")
    assert existe.status_code == nao_existe.status_code == 200 and existe.json == nao_existe.json
    assert codigo and sem_codigo is None

    # Outro profissional não consegue usar o código que foi gerado para o primeiro.
    roubo = client.post(
        "/profissional/clientes/vincular/confirmar", json={"email": "ana@example.com", "codigo": codigo}, headers=headers_outro
    )
    assert roubo.status_code == 400

    _, headers_cliente = criar_cliente_logado(client, cpf=CPF_CARLA, email="carla@example.com")
    assert client.post("/profissional/clientes/vincular/solicitar", json={"email": "ana@example.com"}, headers=headers_cliente).status_code == 403


def test_codigos_usam_hmac_e_aceitam_os_antigos_em_scrypt(client):
    from werkzeug.security import generate_password_hash
    from services.codigos import codigo_confere, hash_codigo

    assert hash_codigo("123456").startswith("hmac-sha256$")
    assert codigo_confere(hash_codigo("123456"), "123456")
    assert not codigo_confere(hash_codigo("123456"), "654321")
    assert codigo_confere(generate_password_hash("123456"), "123456")  # códigos antigos

    cadastrar(client, "cliente", cliente_json())
    pedir_codigo(client)
    assert CodigoRecuperacaoSenha.query.one().codigo_hash.startswith("hmac-sha256$")


def test_falta_de_memoria_no_hash_vira_503_e_nao_senha_errada(client, monkeypatch):
    cadastrar(client, "cliente", cliente_json())

    def sem_memoria(*_args, **_kwargs):
        raise ValueError("[common libcrypto routines] malloc failure")

    monkeypatch.setattr("routes.autenticacao.check_password_hash", sem_memoria)
    client.application.config["PROPAGATE_EXCEPTIONS"] = False
    resposta = client.post("/auth/login", json={"email": "ana@example.com", "senha": "uma-senha-segura"})
    assert resposta.status_code == 503
    assert "memória" in resposta.json["erro"]


# ---------------------------------------------------------------- alimentos, plano alimentar e refeições


@pytest.fixture
def taco(client):
    """Importa a TACO real (dados/taco) no SQLite do teste."""
    import importlib.util
    from pathlib import Path

    caminho = Path(__file__).resolve().parent.parent / "scripts" / "importar_taco.py"
    especificacao = importlib.util.spec_from_file_location("importar_taco", caminho)
    modulo = importlib.util.module_from_spec(especificacao)
    especificacao.loader.exec_module(modulo)
    modulo.importar()
    return client


def achar(client, headers, busca):
    resposta = client.get("/alimentos", query_string={"q": busca}, headers=headers)
    assert resposta.status_code == 200, resposta.json
    return resposta.json["alimentos"]


def test_importacao_da_taco_e_consulta(taco):
    from models import Alimento, AlimentoNutriente

    assert Alimento.query.count() == 597
    assert AlimentoNutriente.query.count() > 20000
    _, headers = criar_nutricionista_logado(taco)
    [arroz] = achar(taco, headers, "arroz integral cozido")
    assert arroz["fonte"] == "TACO" and arroz["codigo_fonte"] == "1" and arroz["estado_preparo"] == "cozido"
    assert arroz["por_100g"] == {"calorias": 124.0, "proteinas_g": 2.6, "carboidratos_g": 25.8, "gorduras_g": 1.0, "fibras_g": 2.7}

    detalhe = taco.get(f"/alimentos/{arroz['id']}", headers=headers).json
    nomes = {n["nome"] for n in detalhe["nutrientes"]}
    assert {"Energia", "Ferro", "Ácidos graxos saturados"} <= nomes
    assert detalhe["fonte_detalhe"]["nome"] == "TACO"
    assert "Cereais e derivados" in taco.get("/alimentos/categorias", headers=headers).json["categorias"]
    assert taco.get("/alimentos").status_code == 401


def test_alimento_proprio_e_medida_caseira(taco):
    id_nutri, headers = criar_nutricionista_logado(taco)
    proprio = taco.post("/alimentos", headers=headers, json={
        "nome": "Bolo de banana caseiro", "categoria": "Receitas", "referencia": "Receita própria",
        "nutrientes": {"Energia": 280, "Proteína": "5,5", "Carboidrato": 40},
    })
    assert proprio.status_code == 201, proprio.json
    assert proprio.json["proprio"] is True and proprio.json["por_100g"]["proteinas_g"] == 5.5
    sem_energia = {"nome": "Sem energia", "categoria": "X", "nutrientes": {}}
    assert taco.post("/alimentos", headers=headers, json=sem_energia).status_code == 400

    # Outro profissional não vê o alimento próprio; o cliente do autor vê.
    _, headers_outro = criar_nutricionista_logado(taco, cpf=CPF_DAVI, email="davi@example.com", crn="CRN-3 54321")
    assert achar(taco, headers_outro, "bolo de banana") == []
    _, headers_cliente = criar_cliente_logado(taco, id_nutricionista=id_nutri)
    assert len(achar(taco, headers_cliente, "bolo de banana")) == 1

    [arroz] = achar(taco, headers, "arroz integral cozido")
    url = f"/alimentos/{arroz['id']}/medidas"
    assert taco.post(url, headers=headers, json={"descricao": "1 colher de sopa cheia", "quantidade_g": 25}).status_code == 201
    assert taco.post(url, headers=headers, json={"descricao": "1 colher de sopa cheia", "quantidade_g": 30}).status_code == 409
    assert taco.post(url, headers=headers_cliente, json={"descricao": "x", "quantidade_g": 1}).status_code == 403
    assert taco.get(f"/alimentos/{arroz['id']}", headers=headers_cliente).json["medidas"][0]["quantidade_g"] == 25.0


def test_plano_alimentar_completo_com_historico_e_visao_do_cliente(taco):
    id_nutri, headers = criar_nutricionista_logado(taco)
    id_cliente, headers_cliente = criar_cliente_logado(taco, id_nutricionista=id_nutri)
    [arroz] = achar(taco, headers, "arroz integral cozido")
    id_medida = taco.post(f"/alimentos/{arroz['id']}/medidas", headers=headers,
                          json={"descricao": "1 colher de sopa cheia", "quantidade_g": 25}).json["id"]
    banana = achar(taco, headers, "banana prata crua")[0]

    itens = [
        {"nome_refeicao": "Almoço", "horario": "12:30", "id_alimento": arroz["id"], "quantidade": 4,
         "unidade_medida": "medida", "id_medida_caseira": id_medida, "orientacao": "Pode trocar por arroz branco"},
        {"nome_refeicao": "Café da manhã", "horario": "07:00", "id_alimento": banana["id"], "quantidade": 120},
    ]
    criado = taco.post(f"/profissional/clientes/{id_cliente}/planos", headers=headers, json={
        "nome_plano": "Reeducação alimentar", "orientacoes": "Beber 2 L de água", "itens": itens, "ativar": True})
    assert criado.status_code == 201, criado.json
    plano = criado.json
    assert plano["status"] == "ATIVO"
    assert [r["nome"] for r in plano["refeicoes"]] == ["Café da manhã", "Almoço"]  # ordem por horário
    almoco = plano["refeicoes"][1]["itens"][0]
    assert almoco["gramas"] == 100.0 and almoco["medida"] == "1 colher de sopa cheia"
    assert almoco["nutrientes"]["calorias"] == 124.0
    assert {h["tipo"] for h in plano["historico"]} == {"ATIVACAO", "CRIACAO"}

    # O cliente vê o plano ativo, mas não altera (RN03).
    visto = taco.get("/cliente/plano", headers=headers_cliente).json["plano"]
    assert visto["id"] == plano["id"] and "historico" not in visto
    assert taco.put(f"/profissional/planos/{plano['id']}", headers=headers_cliente, json={}).status_code == 403

    # Medida caseira de outro alimento é recusada.
    errado = [dict(itens[1], unidade_medida="medida", id_medida_caseira=id_medida)]
    url_plano = f"/profissional/planos/{plano['id']}"
    assert taco.put(url_plano, headers=headers, json={"nome_plano": "X", "itens": errado}).status_code == 400

    editado = taco.put(url_plano, headers=headers, json={"nome_plano": "Reeducação v2", "itens": itens[:1]})
    assert editado.status_code == 200 and editado.json["total_itens"] == 1
    assert "EDICAO" in [h["tipo"] for h in editado.json["historico"]]

    # Ativar um segundo plano conclui o primeiro.
    segundo = taco.post(f"/profissional/clientes/{id_cliente}/planos", headers=headers,
                        json={"nome_plano": "Fase 2", "itens": itens[1:], "ativar": True}).json
    lista = taco.get(f"/profissional/clientes/{id_cliente}/planos", headers=headers).json["planos"]
    assert {p["id"]: p["status"] for p in lista} == {plano["id"]: "CONCLUIDO", segundo["id"]: "ATIVO"}
    assert taco.put(url_plano, headers=headers, json={"nome_plano": "Y", "itens": itens}).status_code == 409

    # Outro profissional não acessa.
    _, headers_outro = criar_nutricionista_logado(taco, cpf=CPF_DAVI, email="davi@example.com", crn="CRN-3 54321")
    assert taco.get(url_plano, headers=headers_outro).status_code == 404


def test_trocar_de_nutricionista_encerra_os_planos_do_anterior(taco):
    from models import PlanoAlimentar

    id_ana, headers_ana = criar_nutricionista_logado(taco)
    id_davi, headers_davi = criar_nutricionista_logado(taco, cpf=CPF_DAVI, email="davi@example.com", crn="CRN-3 54321")
    id_cliente, headers_cliente = criar_cliente_logado(taco, id_nutricionista=id_ana)
    banana = achar(taco, headers_ana, "banana prata crua")[0]
    itens = [{"nome_refeicao": "Lanche", "id_alimento": banana["id"], "quantidade": 100}]
    url = f"/profissional/clientes/{id_cliente}/planos"
    ativo = taco.post(url, headers=headers_ana, json={"nome_plano": "Ativo", "itens": itens, "ativar": True}).json
    rascunho = taco.post(url, headers=headers_ana, json={"nome_plano": "Rascunho", "itens": itens}).json
    assert taco.get("/cliente/plano", headers=headers_cliente).json["plano"]["id"] == ativo["id"]

    # O cliente troca para o Davi: o plano da Ana deixa de valer para ele.
    assert taco.patch("/cliente/nutricionista", json={"crn": "CRN-3/54321"}, headers=headers_cliente).status_code == 200
    assert taco.get("/cliente/plano", headers=headers_cliente).json["plano"] is None
    assert taco.get("/cliente/refeicoes", headers=headers_cliente).json["planejado"] is None

    # O Davi não vê, não abre e não edita os planos da Ana.
    assert taco.get(url, headers=headers_davi).json["planos"] == []
    assert taco.get("/profissional/planos", headers=headers_davi).json["planos"] == []
    for plano in (ativo, rascunho):
        assert taco.get(f"/profissional/planos/{plano['id']}", headers=headers_davi).status_code == 404
        assert taco.put(f"/profissional/planos/{plano['id']}", headers=headers_davi,
                        json={"nome_plano": "Meu agora", "itens": itens}).status_code == 404
        assert taco.post(f"/profissional/planos/{plano['id']}/status", headers=headers_davi,
                         json={"status": "ATIVO"}).status_code == 404

    # O plano do Davi vale normalmente.
    do_davi = taco.post(url, headers=headers_davi, json={"nome_plano": "Davi", "itens": itens, "ativar": True}).json
    assert taco.get("/cliente/plano", headers=headers_cliente).json["plano"]["id"] == do_davi["id"]

    # Se o cliente voltar para a Ana, ela vê os planos dela encerrados, com o motivo no histórico.
    assert taco.patch("/cliente/nutricionista", json={"crn": "CRN-3/12345"}, headers=headers_cliente).status_code == 200
    planos_ana = {p["id"]: p["status"] for p in taco.get(url, headers=headers_ana).json["planos"]}
    assert planos_ana == {ativo["id"]: "CONCLUIDO", rascunho["id"]: "CANCELADO"}
    historico = taco.get(f"/profissional/planos/{ativo['id']}", headers=headers_ana).json["historico"]
    assert historico[0]["tipo"] == "CONCLUSAO" and "trocou de nutricionista" in historico[0]["descricao"]
    assert historico[0]["por"] is not None  # em nome da autora do plano
    assert db.session.get(PlanoAlimentar, do_davi["id"]).status_plano == "CONCLUIDO"
    assert taco.get("/cliente/plano", headers=headers_cliente).json["plano"] is None

    # Remover o vínculo também encerra; dados antigos (plano ATIVO de outro nutricionista) não aparecem.
    novo = taco.post(url, headers=headers_ana, json={"nome_plano": "Volta", "itens": itens, "ativar": True}).json
    assert taco.patch("/cliente/nutricionista", json={"crn": None}, headers=headers_cliente).status_code == 200
    assert db.session.get(PlanoAlimentar, novo["id"]).status_plano == "CONCLUIDO"
    assert taco.get("/cliente/plano", headers=headers_cliente).json["plano"] is None
    db.session.get(PlanoAlimentar, novo["id"]).status_plano = "ATIVO"  # como se fosse de antes da regra
    db.session.get(Cliente, id_cliente).id_nutricionista = id_davi
    db.session.commit()
    assert taco.get("/cliente/plano", headers=headers_cliente).json["plano"] is None


def test_plano_com_metas_nutricionais(taco):
    from models import MetaNutricionalPlano

    id_nutri, headers = criar_nutricionista_logado(taco)
    id_cliente, headers_cliente = criar_cliente_logado(taco, id_nutricionista=id_nutri)
    [arroz] = achar(taco, headers, "arroz integral cozido")
    itens = [{"nome_refeicao": "Almoço", "id_alimento": arroz["id"], "quantidade": 100}]
    url = f"/profissional/clientes/{id_cliente}/planos"

    # Sem metas: campo null (planos antigos continuam iguais).
    sem = taco.post(url, headers=headers, json={"nome_plano": "Sem metas", "itens": itens})
    assert sem.status_code == 201 and sem.json["metas"] is None

    metas = {"calorias": 1800, "proteinas_g": "90,5", "carboidratos_g": 225, "gorduras_g": "", "fibras_g": None}
    criado = taco.post(url, headers=headers, json={"nome_plano": "Com metas", "itens": itens, "metas": metas, "ativar": True})
    assert criado.status_code == 201, criado.json
    assert criado.json["metas"] == {"calorias": 1800.0, "proteinas_g": 90.5, "carboidratos_g": 225.0,
                                    "gorduras_g": None, "fibras_g": None}
    id_plano = criado.json["id"]

    # O cliente vê as metas do plano ativo.
    assert taco.get("/cliente/plano", headers=headers_cliente).json["plano"]["metas"]["calorias"] == 1800.0

    # Valores inválidos: 400 com o nome do nutriente; nada muda.
    url_plano = f"/profissional/planos/{id_plano}"
    for errado, trecho in [({"calorias": -5}, "Calorias"), ({"proteinas_g": "abc"}, "Proteínas"),
                           ({"gorduras_g": 5000}, "Gorduras"), ({"fibras_g": True}, "Fibras")]:
        resposta = taco.put(url_plano, headers=headers, json={"nome_plano": "X", "itens": itens, "metas": errado})
        assert resposta.status_code == 400 and trecho in resposta.json["erro"], resposta.json
    assert taco.put(url_plano, headers=headers, json={"nome_plano": "X", "itens": itens, "metas": [1]}).status_code == 400

    # Editar sem a chave "metas" mantém as atuais; com valores, troca; null remove.
    mantido = taco.put(url_plano, headers=headers, json={"nome_plano": "Com metas", "itens": itens})
    assert mantido.json["metas"]["calorias"] == 1800.0
    trocado = taco.put(url_plano, headers=headers, json={"nome_plano": "Com metas", "itens": itens,
                                                         "metas": {"calorias": 2000, "gorduras_g": 60}})
    assert trocado.json["metas"] == {"calorias": 2000.0, "proteinas_g": None, "carboidratos_g": None,
                                     "gorduras_g": 60.0, "fibras_g": None}
    removido = taco.put(url_plano, headers=headers, json={"nome_plano": "Com metas", "itens": itens, "metas": None})
    assert removido.json["metas"] is None and MetaNutricionalPlano.query.count() == 0
    vazio = taco.put(url_plano, headers=headers, json={"nome_plano": "Com metas", "itens": itens, "metas": {"calorias": ""}})
    assert vazio.json["metas"] is None

    # Outro profissional não lê nem altera.
    _, headers_outro = criar_nutricionista_logado(taco, cpf=CPF_DAVI, email="davi@example.com", crn="CRN-3 54321")
    assert taco.put(url_plano, headers=headers_outro, json={"nome_plano": "X", "itens": itens, "metas": metas}).status_code == 404


def test_cliente_registra_refeicao_e_profissional_acompanha(taco):
    from models import HistoricoAlimentar, ResumoNutricionalRefeicao

    id_nutri, headers = criar_nutricionista_logado(taco)
    id_cliente, headers_cliente = criar_cliente_logado(taco, id_nutricionista=id_nutri)
    [arroz] = achar(taco, headers_cliente, "arroz integral cozido")
    banana = achar(taco, headers_cliente, "banana prata crua")[0]
    taco.post(f"/profissional/clientes/{id_cliente}/planos", headers=headers, json={
        "nome_plano": "Plano", "ativar": True,
        "itens": [{"nome_refeicao": "Almoço", "id_alimento": arroz["id"], "quantidade": 200}]})

    registro = taco.post("/cliente/refeicoes", headers=headers_cliente, json={
        "nome_refeicao": "Almoço", "itens": [
            {"id_alimento": arroz["id"], "quantidade": 150},
            {"id_alimento": banana["id"], "quantidade": "100"},
        ]})
    assert registro.status_code == 201, registro.json
    dia = registro.json
    assert len(dia["refeicoes"]) == 1
    assert dia["refeicoes"][0]["total"]["calorias"] == round(124 * 1.5 + banana["por_100g"]["calorias"], 2)
    assert dia["planejado"]["calorias"] == 248.0 and dia["plano"] == "Plano"
    assert dia["ultimos_dias"][-1]["refeicoes"] == 1
    assert HistoricoAlimentar.query.filter_by(id_cliente=id_cliente).count() == 1
    assert float(ResumoNutricionalRefeicao.query.one().calorias) == dia["total_dia"]["calorias"]

    visto = taco.get(f"/profissional/clientes/{id_cliente}/refeicoes", headers=headers).json
    assert visto["total_dia"] == dia["total_dia"]
    vazio = {"nome_refeicao": "Jantar", "itens": []}
    assert taco.post("/cliente/refeicoes", headers=headers_cliente, json=vazio).status_code == 400
    futuro = {"nome_refeicao": "Jantar", "data_hora": "2999-01-01T20:00", "itens": [{"id_alimento": arroz["id"], "quantidade": 10}]}
    assert taco.post("/cliente/refeicoes", headers=headers_cliente, json=futuro).status_code == 400

    apagado = taco.delete(f"/cliente/refeicoes/{dia['refeicoes'][0]['id']}", headers=headers_cliente)
    assert apagado.status_code == 200 and apagado.json["refeicoes"] == []
    _, headers_outro = criar_nutricionista_logado(taco, cpf=CPF_DAVI, email="davi@example.com", crn="CRN-3 54321")
    assert taco.get(f"/profissional/clientes/{id_cliente}/refeicoes", headers=headers_outro).status_code == 404


# ---------------------------------------------------------------- dados da própria conta
def test_cliente_edita_os_proprios_dados_e_o_nutricionista_ve(client):
    id_nutri, headers_nutri = criar_nutricionista_logado(client)
    id_cliente, headers = criar_cliente_logado(client, id_nutricionista=id_nutri)

    conta = client.get("/conta", headers=headers)
    assert conta.status_code == 200
    assert conta.json["nome"] == "Ana Silva" and conta.json["sexo"] == "Feminino" and conta.json["cpf"] == CPF_ANA

    resposta = client.patch("/conta", headers=headers, json={
        "nome": "Ana Souza", "telefone": "11911112222", "data_nascimento": "1999-05-10",
        "sexo": "Outro", "atividade": "Não",
    })
    assert resposta.status_code == 200, resposta.json
    assert resposta.json["nome"] == "Ana Souza" and resposta.json["atividade"] == "Não"

    visto = client.get(f"/profissional/clientes/{id_cliente}", headers=headers_nutri).json
    assert (visto["nome"], visto["telefone"], visto["sexo"], visto["atividade"]) == ("Ana Souza", "11911112222", "Outro", "Não")
    assert visto["data_nascimento"] == "1999-05-10"
    assert client.get("/auth/me", headers=headers).json["nome"] == "Ana Souza"


def test_nutricionista_edita_nome_cpf_e_crn_mas_nao_o_tipo(client):
    _, headers = criar_nutricionista_logado(client)
    resposta = client.patch("/conta", headers=headers, json={
        "nome": "Bruno Costa", "crn": "crn9 99999", "cpf": "111.444.777-35", "tipo_profissional": "estudante",
    })
    assert resposta.status_code == 200, resposta.json
    assert resposta.json["nome"] == "Bruno Costa" and resposta.json["cpf"] == CPF_CARLA
    assert resposta.json["crn"] == "CRN-9/99999" and resposta.json["tipo_profissional"] == "nutricionista"
    # O CRN novo é o que os clientes encontram na busca.
    assert client.get("/nutricionistas?crn=CRN-9/99999").json["nutricionistas"][0]["nome"] == "Bruno Costa"
    assert client.patch("/conta", headers=headers, json={"crn": ""}).status_code == 400
    assert client.patch("/conta", headers=headers, json={"crn": "123"}).status_code == 400


def test_cpf_e_crn_validos_e_sem_repetir_outra_conta(client):
    id_nutri, headers_nutri = criar_nutricionista_logado(client)
    _, headers_outro = criar_nutricionista_logado(client, cpf=CPF_DAVI, email="davi@example.com", crn="CRN-3 54321")
    _, headers_cliente = criar_cliente_logado(client, id_nutricionista=id_nutri)
    criar_cliente_logado(client, cpf=CPF_CARLA, email="carla@example.com")

    assert client.patch("/conta", headers=headers_cliente, json={"cpf": "12345678900"}).status_code == 400  # dígito errado
    assert client.patch("/conta", headers=headers_cliente, json={"cpf": "123"}).status_code == 400
    assert client.patch("/conta", headers=headers_cliente, json={"cpf": CPF_CARLA}).status_code == 409
    assert client.patch("/conta", headers=headers_outro, json={"crn": "CRN-3/12345"}).status_code == 409
    assert client.patch("/conta", headers=headers_outro, json={"cpf": CPF_BRUNO}).status_code == 409
    # O CPF de um profissional não pode ir para uma conta de cliente (e vice-versa).
    assert client.patch("/conta", headers=headers_cliente, json={"cpf": CPF_DAVI}).status_code == 409
    assert client.patch("/conta", headers=headers_outro, json={"cpf": CPF_ANA}).status_code == 409
    # Reenviar o próprio CPF não conta como conflito.
    assert client.patch("/conta", headers=headers_cliente, json={"cpf": CPF_ANA}).status_code == 200
    # Estudante não tem CRN: o campo é ignorado.
    _, headers_est = criar_nutricionista_logado(client, cpf="52998224725", email="est@example.com", tipo_profissional="estudante", crn=None)
    assert client.patch("/conta", headers=headers_est, json={"crn": "CRN-1/11111"}).json["crn"] is None


def test_nutricionista_ve_a_foto_so_dos_proprios_clientes(client):
    import base64

    id_nutri, headers_nutri = criar_nutricionista_logado(client)
    _, headers_outro = criar_nutricionista_logado(client, cpf=CPF_DAVI, email="davi@example.com", crn="CRN-3 54321")
    id_ana, headers_ana = criar_cliente_logado(client, id_nutricionista=id_nutri)
    id_carla, headers_carla = criar_cliente_logado(client, cpf=CPF_CARLA, email="carla@example.com")
    foto = "data:image/jpeg;base64," + base64.b64encode(bytes([0xFF, 0xD8, 0xFF]) + b"1" * 500).decode()
    for headers in (headers_ana, headers_carla, headers_nutri):
        assert client.put("/conta/foto", headers=headers, json={"imagem": foto}).status_code == 200

    ids = f"{id_ana},{id_carla},{id_nutri},999"
    fotos = client.get(f"/profissional/clientes/fotos?ids={ids}", headers=headers_nutri).json["fotos"]
    assert fotos == {str(id_ana): foto}  # Carla não é cliente dele; o id do próprio nutri não é cliente
    assert client.get(f"/profissional/clientes/fotos?ids={ids}", headers=headers_outro).json["fotos"] == {}
    assert client.get("/profissional/clientes/fotos?ids=", headers=headers_nutri).json["fotos"] == {}
    assert client.get("/profissional/clientes/fotos?ids=a,b", headers=headers_nutri).status_code == 400
    assert client.get(f"/profissional/clientes/fotos?ids={id_ana}", headers=headers_ana).status_code == 403


def test_editar_conta_valida_os_campos(client):
    _, headers = criar_cliente_logado(client)
    assert client.patch("/conta", headers=headers, json={"nome": "  "}).status_code == 400
    assert client.patch("/conta", headers=headers, json={"data_nascimento": "2999-01-01"}).status_code == 400
    assert client.patch("/conta", headers=headers, json={"telefone": "1" * 15}).status_code == 400
    assert client.patch("/conta", json={"nome": "Sem token"}).status_code == 401
    assert client.get("/conta", headers=headers).json["nome"] == "Ana Silva"


def test_trocar_email_exige_senha_atual_e_email_livre(client):
    _, headers = criar_cliente_logado(client)
    criar_cliente_logado(client, cpf=CPF_CARLA, email="carla@example.com")

    assert client.patch("/conta", headers=headers, json={"email": "nova@example.com"}).status_code == 400
    assert client.patch("/conta", headers=headers, json={"email": "nova@example.com", "senha_atual": "errada"}).status_code == 403
    ocupado = client.patch("/conta", headers=headers, json={"email": "carla@example.com", "senha_atual": "uma-senha-segura"})
    assert ocupado.status_code == 409
    # Mesmo e-mail (só com maiúsculas) não conta como troca e não pede senha.
    assert client.patch("/conta", headers=headers, json={"email": "ANA@example.com"}).status_code == 200

    trocado = client.patch("/conta", headers=headers, json={"email": "Nova@Example.com", "senha_atual": "uma-senha-segura"})
    assert trocado.status_code == 200 and trocado.json["email"] == "nova@example.com"
    entrar(client, "nova@example.com", "uma-senha-segura", "cliente")


def test_foto_do_avatar_salvar_trocar_e_remover(client):
    import base64

    _, headers_cliente = criar_cliente_logado(client)
    _, headers_nutri = criar_nutricionista_logado(client)
    jpeg = b"\xff\xd8\xff\xe0" + b"0" * 2000 + b"\xff\xd9"
    data_url = "data:image/jpeg;base64," + base64.b64encode(jpeg).decode()

    assert client.get("/conta/foto", headers=headers_cliente).json == {"foto": None}
    salvo = client.put("/conta/foto", headers=headers_cliente, json={"imagem": data_url})
    assert salvo.status_code == 200 and salvo.json["foto"] == data_url
    assert client.get("/conta/foto", headers=headers_cliente).json["foto"] == data_url
    # Cada conta tem a sua: o nutricionista continua sem foto.
    assert client.get("/conta/foto", headers=headers_nutri).json["foto"] is None

    outra = "data:image/jpeg;base64," + base64.b64encode(jpeg + b"x").decode()
    assert client.put("/conta/foto", headers=headers_cliente, json={"imagem": outra}).status_code == 200
    assert client.get("/conta/foto", headers=headers_cliente).json["foto"] == outra

    assert client.delete("/conta/foto", headers=headers_cliente).json == {"foto": None}
    assert client.get("/conta/foto", headers=headers_cliente).json["foto"] is None
    assert client.put("/conta/foto", json={"imagem": data_url}).status_code == 401


def test_foto_do_avatar_recusa_arquivos_invalidos(client):
    import base64

    _, headers = criar_cliente_logado(client)
    png = "data:image/png;base64," + base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"0" * 100).decode()
    falso = "data:image/jpeg;base64," + base64.b64encode(b"<script>alert(1)</script>").decode()
    grande = "data:image/jpeg;base64," + base64.b64encode(b"\xff\xd8\xff" + b"0" * (301 * 1024)).decode()
    for imagem in (png, falso, grande, "data:image/jpeg;base64,@@@", "", None, 123):
        assert client.put("/conta/foto", headers=headers, json={"imagem": imagem}).status_code == 400
    assert client.get("/conta/foto", headers=headers).json["foto"] is None


def test_sem_tabela_de_foto_so_a_foto_falha(client):
    """Antes de criar foto_perfil no banco, login e "Meus dados" continuam funcionando."""
    from sqlalchemy import text

    db.session.execute(text("DROP TABLE foto_perfil"))
    db.session.commit()
    dados = cliente_json()
    cadastrar(client, "cliente", dados)
    headers = entrar(client, dados["email"], dados["senha"], "cliente")
    assert client.get("/auth/me", headers=headers).status_code == 200
    assert client.patch("/conta", headers=headers, json={"nome": "Ana Souza"}).status_code == 200
    assert client.get("/conta/foto", headers=headers).status_code == 503


def test_mesmo_cpf_nao_pode_ser_cliente_e_profissional(client):
    cadastrar(client, "cliente", cliente_json())
    # Profissional (nutricionista ou estudante) com o CPF de um cliente: recusado.
    r = client.post("/auth/cadastro/nutricionista", json=nutricionista_json(cpf=CPF_ANA))
    assert r.status_code == 409 and "cliente ou profissional" in r.json["erro"]
    r = client.post("/auth/cadastro/nutricionista", json=nutricionista_json(cpf=CPF_ANA, tipo_profissional="estudante", crn=None))
    assert r.status_code == 409
    # Cliente com o CPF de um profissional: recusado (no cadastro e quando o profissional cadastra).
    id_nutri, headers_nutri = criar_nutricionista_logado(client)
    assert client.post("/auth/cadastro/cliente", json=cliente_json(cpf=CPF_BRUNO, email="outra@example.com")).status_code == 409
    novo = dict(cliente_json(cpf=CPF_BRUNO, email="terceira@example.com"), avaliacao={"peso": 70, "altura": 170})
    assert client.post("/profissional/clientes", headers=headers_nutri, json=novo).status_code == 409
    assert Cliente.query.count() == 1 and Nutricionista.query.count() == 1


def test_meta_de_agua_definida_pelo_nutricionista(client):
    id_nutri, headers_nutri = criar_nutricionista_logado(client)
    _, headers_outro = criar_nutricionista_logado(client, cpf=CPF_DAVI, email="davi@example.com", crn="CRN-3 54321")
    id_cliente, headers_cliente = criar_cliente_logado(client, id_nutricionista=id_nutri)
    url = f"/profissional/clientes/{id_cliente}/meta-agua"

    assert client.get("/cliente/meta-agua", headers=headers_cliente).json == {"meta": None}
    salvo = client.put(url, headers=headers_nutri, json={"litros": "2,5"})
    assert salvo.status_code == 200 and salvo.json["meta"]["litros"] == 2.5
    assert client.get("/cliente/meta-agua", headers=headers_cliente).json["meta"]["litros"] == 2.5
    assert client.put(url, headers=headers_nutri, json={"litros": 3}).json["meta"]["litros"] == 3.0
    assert client.get(url, headers=headers_nutri).json["meta"]["litros"] == 3.0

    for invalido in (0.2, 11, "abc", True):
        r = client.put(url, headers=headers_nutri, json={"litros": invalido})
        assert r.status_code == 400 and "litros" in r.json["erro"]
    assert client.put(url, headers=headers_nutri, json={}).status_code == 400
    # Outro profissional e o próprio cliente não alteram a meta.
    assert client.put(url, headers=headers_outro, json={"litros": 1}).status_code == 404
    assert client.put(url, headers=headers_cliente, json={"litros": 1}).status_code == 403
    assert client.get("/cliente/meta-agua", headers=headers_cliente).json["meta"]["litros"] == 3.0

    removida = client.put(url, headers=headers_nutri, json={"litros": None}).json
    assert removida["meta"] is None and removida["limites"] == {"minimo": 0.5, "maximo": 10.0}
    assert client.get("/cliente/meta-agua", headers=headers_cliente).json == {"meta": None}



# ---------------------------------------------------------------- correções da revisão (meta de água e CPF)
def _cliente_com_meta(client):
    id_nutri, headers_nutri = criar_nutricionista_logado(client)
    id_cliente, headers_cliente = criar_cliente_logado(client, id_nutricionista=id_nutri)
    url = f"/profissional/clientes/{id_cliente}/meta-agua"
    assert client.put(url, headers=headers_nutri, json={"litros": 2}).status_code == 200
    return url, headers_nutri, headers_cliente


def test_meta_de_agua_so_e_removida_com_null(client):
    url, headers_nutri, headers_cliente = _cliente_com_meta(client)
    for vazio in ("", "   ", "\t"):
        r = client.put(url, headers=headers_nutri, json={"litros": vazio})
        assert r.status_code == 400 and "null" in r.json["erro"]
    # A meta continua lá depois das tentativas com texto vazio.
    assert client.get("/cliente/meta-agua", headers=headers_cliente).json["meta"]["litros"] == 2.0
    assert client.put(url, headers=headers_nutri, json={"litros": None}).json["meta"] is None
    assert client.get("/cliente/meta-agua", headers=headers_cliente).json["meta"] is None


def test_meta_de_agua_mensagens_vem_dos_limites(client, monkeypatch):
    from decimal import Decimal

    import routes.comum as comum
    import routes.profissional as profissional

    url, headers_nutri, _ = _cliente_com_meta(client)
    assert client.put(url, headers=headers_nutri, json={"litros": 0.49}).json["erro"] == "A meta deve ser um número entre 0,5 e 10 litros por dia."
    assert client.put(url, headers=headers_nutri, json={"litros": 10.01}).status_code == 400
    assert client.put(url, headers=headers_nutri, json={"litros": "0,5"}).json["meta"]["litros"] == 0.5
    assert client.put(url, headers=headers_nutri, json={"litros": 10}).json["meta"]["litros"] == 10.0
    assert client.put(url, headers=headers_nutri, json={"litros": [1]}).status_code == 400
    # Mudar as constantes muda a validação, a mensagem e os limites devolvidos, sem tocar em texto.
    monkeypatch.setattr(profissional, "META_AGUA_MAXIMA", Decimal("8"))
    monkeypatch.setattr(comum, "META_AGUA_MAXIMA", Decimal("8"))
    r = client.put(url, headers=headers_nutri, json={"litros": 9})
    assert r.status_code == 400 and r.json["erro"] == "A meta deve ser um número entre 0,5 e 8 litros por dia."
    assert client.get(url, headers=headers_nutri).json["limites"] == {"minimo": 0.5, "maximo": 8.0}


def test_meta_de_agua_data_em_utc_com_fuso(client):
    from datetime import datetime, timedelta, timezone

    url, headers_nutri, headers_cliente = _cliente_com_meta(client)
    texto = client.get("/cliente/meta-agua", headers=headers_cliente).json["meta"]["atualizado_em"]
    assert texto.endswith("+00:00")
    momento = datetime.fromisoformat(texto)
    assert abs(datetime.now(timezone.utc) - momento) < timedelta(minutes=2)


def test_meta_de_agua_banco_fora_do_ar_responde_503(client, monkeypatch):
    from sqlalchemy.exc import OperationalError

    url, headers_nutri, headers_cliente = _cliente_com_meta(client)

    def falha(*_args, **_kwargs):
        raise OperationalError("SELECT", {}, Exception("conexão perdida"))

    monkeypatch.setattr(db.session, "get", falha)
    assert client.get(url, headers=headers_nutri).status_code in (404, 503)
    r = client.get("/cliente/meta-agua", headers=headers_cliente)
    assert r.status_code == 503 and "banco" in r.json["erro"]


def test_cpf_unico_garantido_pelo_banco_mesmo_em_concorrencia(client, monkeypatch):
    """Simula duas requisições simultâneas: a consulta prévia "não vê" o outro cadastro."""
    import routes.autenticacao as autenticacao
    import routes.profissional as profissional
    from models import CpfRegistro

    cadastrar(client, "cliente", cliente_json())
    monkeypatch.setattr(autenticacao, "cpf_em_uso", lambda *_a, **_k: False)
    monkeypatch.setattr(profissional, "cpf_em_uso", lambda *_a, **_k: False)

    r = client.post("/auth/cadastro/nutricionista", json=nutricionista_json(cpf=CPF_ANA))
    assert r.status_code == 409 and r.json["erro"] == autenticacao.MSG_CPF_EM_USO
    # Nada ficou pela metade: o nutricionista não foi gravado.
    assert Nutricionista.query.count() == 0
    assert CpfRegistro.query.count() == 1

    id_nutri, headers_nutri = criar_nutricionista_logado(client)
    novo = dict(cliente_json(cpf=CPF_BRUNO, email="outra@example.com"), avaliacao={"peso": 70, "altura": 170})
    r = client.post("/profissional/clientes", headers=headers_nutri, json=novo)
    assert r.status_code == 409
    assert Cliente.query.count() == 1


def test_troca_de_cpf_atualiza_o_registro_global(client):
    from models import CpfRegistro

    id_cliente, headers = criar_cliente_logado(client)
    assert client.patch("/conta", headers=headers, json={"cpf": CPF_CARLA}).status_code == 200
    registro = CpfRegistro.query.filter_by(tipo_usuario="cliente", id_usuario=id_cliente).one()
    assert registro.cpf == CPF_CARLA and CpfRegistro.query.count() == 1
    # O CPF antigo ficou livre e pode ser usado por outra pessoa.
    assert client.post("/auth/cadastro/nutricionista", json=nutricionista_json(cpf=CPF_ANA)).status_code == 201
    # E o novo não pode ser usado por ninguém.
    assert client.post("/auth/cadastro/nutricionista", json=nutricionista_json(cpf=CPF_CARLA, email="x@example.com", crn="CRN-3 77777")).status_code == 409



# ---------------------------------------------------------------- e-mail que falha não trava novos envios
def test_falha_no_email_de_recuperacao_nao_conta_no_limite(client, monkeypatch):
    import routes.recuperacao_senha as recuperacao

    cadastrar(client, "cliente", cliente_json())
    pedido = {"email": "ana@example.com", "tipo_usuario": "cliente"}

    def smtp_recusa(*_args, **_kwargs):
        raise RuntimeError("535 Username and Password not accepted")

    monkeypatch.setattr(recuperacao, "send_email", smtp_recusa)
    for _ in range(3):
        assert client.post("/auth/senha/esqueci", json=pedido).status_code == 503
    assert CodigoRecuperacaoSenha.query.count() == 0  # nenhum código "fantasma" ficou salvo

    monkeypatch.undo()  # e-mail voltou a funcionar
    with mail.record_messages() as enviados:
        assert client.post("/auth/senha/esqueci", json=pedido).status_code == 200
    assert len(enviados) == 1 and CodigoRecuperacaoSenha.query.count() == 1


def test_falha_no_email_de_vinculo_nao_conta_no_limite(client, monkeypatch):
    import routes.vinculo as vinculo
    from models import CodigoVinculoCliente

    criar_cliente_logado(client)
    _, headers = criar_nutricionista_logado(client)

    def smtp_recusa(*_args, **_kwargs):
        raise RuntimeError("535 Username and Password not accepted")

    monkeypatch.setattr(vinculo, "send_email", smtp_recusa)
    for _ in range(3):
        r = client.post("/profissional/clientes/vincular/solicitar", headers=headers, json={"email": "ana@example.com"})
        assert r.status_code == 503
    assert CodigoVinculoCliente.query.count() == 0

    monkeypatch.undo()
    with mail.record_messages() as enviados:
        r = client.post("/profissional/clientes/vincular/solicitar", headers=headers, json={"email": "ana@example.com"})
    assert r.status_code == 200 and len(enviados) == 1



# ---------------------------------------------------------------- alimento próprio exclusivo, com modo de preparo
def test_alimento_proprio_exclusivo_com_modo_de_preparo_e_uso_no_plano(taco):
    id_nutri, headers = criar_nutricionista_logado(taco)
    preparo = "Amasse 3 bananas, misture 2 ovos e 1 xícara de aveia. Asse por 25 min a 180 °C."
    novo = taco.post("/alimentos", headers=headers, json={
        "nome": "Bolo de banana fit", "categoria": "Receitas", "estado_preparo": "assado",
        "modo_preparo": preparo, "nutrientes": {"Energia": 210, "Proteína": 6, "Carboidrato": 32, "Lipídeos": 5},
    })
    assert novo.status_code == 201, novo.json
    id_bolo = novo.json["id"]

    # O autor vê a tabela nutricional e o modo de preparo.
    detalhe = taco.get(f"/alimentos/{id_bolo}", headers=headers).json
    assert detalhe["modo_preparo"] == preparo and detalhe["proprio"] is True
    assert {n["nome"]: n["quantidade"] for n in detalhe["nutrientes"]}["Energia"] == 210.0

    # Outro nutricionista: não acha na busca, não abre o detalhe e não usa no plano.
    id_outro, headers_outro = criar_nutricionista_logado(taco, cpf=CPF_DAVI, email="davi@example.com", crn="CRN-3 54321")
    id_cliente_outro, _ = criar_cliente_logado(taco, cpf=CPF_CARLA, email="carla@example.com", id_nutricionista=id_outro)
    assert achar(taco, headers_outro, "bolo de banana fit") == []
    assert taco.get(f"/alimentos/{id_bolo}", headers=headers_outro).status_code == 404
    item = {"id_alimento": id_bolo, "quantidade": 80, "unidade_medida": "g", "nome_refeicao": "Lanche", "horario": "16:00"}
    plano_outro = taco.post(f"/profissional/clientes/{id_cliente_outro}/planos", headers=headers_outro,
                            json={"nome_plano": "Teste", "itens": [item]})
    assert plano_outro.status_code == 400

    # O autor usa o alimento no plano do próprio cliente, como um alimento da TACO.
    id_cliente, headers_cliente = criar_cliente_logado(taco, id_nutricionista=id_nutri)
    plano = taco.post(f"/profissional/clientes/{id_cliente}/planos", headers=headers,
                      json={"nome_plano": "Plano com receita", "itens": [item], "ativar": True})
    assert plano.status_code == 201, plano.json
    # O cliente do autor enxerga o alimento (plano e refeições) e o modo de preparo.
    assert taco.get(f"/alimentos/{id_bolo}", headers=headers_cliente).json["modo_preparo"] == preparo


def test_alimento_proprio_sem_modo_de_preparo_e_limite(taco):
    _, headers = criar_nutricionista_logado(taco)
    base = {"nome": "Iogurte caseiro", "categoria": "Laticínios", "nutrientes": {"Energia": 60}}
    sem = taco.post("/alimentos", headers=headers, json=base)
    assert sem.status_code == 201
    assert taco.get(f"/alimentos/{sem.json['id']}", headers=headers).json["modo_preparo"] is None
    longo = dict(base, nome="Outro", modo_preparo="x" * 5001)
    assert taco.post("/alimentos", headers=headers, json=longo).status_code == 400
    # Alimento da TACO não tem modo de preparo.
    [arroz] = achar(taco, headers, "arroz integral cozido")
    assert taco.get(f"/alimentos/{arroz['id']}", headers=headers).json["modo_preparo"] is None


def test_sem_tabela_de_preparo_a_busca_e_o_cadastro_simples_continuam(taco):
    """Antes da migração 004, só o modo de preparo fica indisponível."""
    from sqlalchemy import text

    _, headers = criar_nutricionista_logado(taco)
    db.session.execute(text("DROP TABLE alimento_preparo"))
    db.session.commit()
    assert len(achar(taco, headers, "arroz integral cozido")) == 1
    novo = taco.post("/alimentos", headers=headers, json={"nome": "Suco verde", "categoria": "Bebidas", "nutrientes": {"Energia": 30}})
    assert novo.status_code == 201
    assert taco.get(f"/alimentos/{novo.json['id']}", headers=headers).json["modo_preparo"] is None



# ---------------------------------------------------------------- IA: registro de refeição por foto (Gemini simulado)
FOTO_JPEG = "data:image/jpeg;base64," + __import__("base64").b64encode(bytes([0xFF, 0xD8, 0xFF, 0xE0]) + b"0" * 500).decode()


def _ia_ligada(client, monkeypatch, achados):
    import services.ia_foto as ia_foto

    client.application.config["GEMINI_API_KEY"] = "chave-de-teste"
    monkeypatch.setattr(ia_foto, "chamar_gemini", lambda imagem, tipo: achados)


def test_analise_de_foto_sugere_alimentos_da_taco_sem_salvar(taco, monkeypatch):
    from models import Refeicao

    _, headers = criar_cliente_logado(taco)
    url = "/cliente/refeicoes/analisar-foto"
    # Sem chave configurada: 503 com mensagem clara.
    assert taco.post(url, headers=headers, json={"imagem": FOTO_JPEG}).status_code == 503

    _ia_ligada(taco, monkeypatch, [
        {"nome": "arroz branco cozido", "quantidade_g": 150, "confianca": 0.92},
        {"nome": "feijão carioca cozido", "quantidade_g": 100, "confianca": 0.88},
        {"nome": "comida alienígena", "quantidade_g": 50, "confianca": 0.2},
        {"nome": "molho especial da casa", "quantidade_g": 20, "confianca": 0.3},
    ])
    r = taco.post(url, headers=headers, json={"imagem": FOTO_JPEG})
    assert r.status_code == 200, r.json
    arroz, feijao, desconhecido, molho = r.json["itens"]
    assert molho["id_alimento"] is None  # só 1 de 3 palavras bate ("molho"): não vira um alimento errado
    assert arroz["sugestoes"][0]["nome"] == "Arroz, tipo 1, cozido" and arroz["id_alimento"] == arroz["sugestoes"][0]["id"]
    assert feijao["sugestoes"][0]["nome"] == "Feijão, carioca, cozido" and feijao["quantidade_g"] == 100
    assert desconhecido["id_alimento"] is None and desconhecido["sugestoes"] == []
    assert r.json["analise"] and "inteligência artificial" in r.json["aviso"]
    assert Refeicao.query.count() == 0  # a análise não salva nada

    # Foto inválida, papel errado e sem login.
    for invalida in ("data:image/gif;base64,R0lGOD", "data:image/jpeg;base64," + __import__("base64").b64encode(b"<html>").decode(), "", None):
        assert taco.post(url, headers=headers, json={"imagem": invalida}).status_code == 400
    _, headers_nutri = criar_nutricionista_logado(taco)
    assert taco.post(url, headers=headers_nutri, json={"imagem": FOTO_JPEG}).status_code == 403
    assert taco.post(url, json={"imagem": FOTO_JPEG}).status_code == 401


def test_refeicao_salva_a_partir_da_foto_registra_a_analise(taco, monkeypatch):
    from models import AlimentoIdentificado, AnaliseFotoRefeicao, ResumoNutricionalRefeicao

    id_nutri, headers_nutri = criar_nutricionista_logado(taco)
    id_cliente, headers = criar_cliente_logado(taco, id_nutricionista=id_nutri)
    _ia_ligada(taco, monkeypatch, [
        {"nome": "arroz branco cozido", "quantidade_g": 150, "confianca": 0.9},
        {"nome": "feijão carioca cozido", "quantidade_g": 100, "confianca": 0.7},
    ])
    analise = taco.post("/cliente/refeicoes/analisar-foto", headers=headers, json={"imagem": FOTO_JPEG}).json
    arroz, feijao = analise["itens"]

    # O cliente revisa: mantém o arroz com 120 g e tira o feijão.
    corpo = {"nome_refeicao": "Almoço", "analise_ia": analise["analise"],
             "itens": [{"id_alimento": arroz["id_alimento"], "quantidade": 120, "unidade_medida": "g"}]}
    r = taco.post("/cliente/refeicoes", headers=headers, json=corpo)
    assert r.status_code == 201, r.json
    [refeicao] = r.json["refeicoes"]
    assert refeicao["origem"] == "INTELIGENCIA_ARTIFICIAL" and len(refeicao["itens"]) == 1
    assert ResumoNutricionalRefeicao.query.one().origem_calculo == "INTELIGENCIA_ARTIFICIAL"

    registro = AnaliseFotoRefeicao.query.one()
    assert registro.status_analise == "CONCLUIDA" and float(registro.confianca_analise) == 80.0
    assert registro.caminho_imagem == "(foto não armazenada)" and len(registro.resultado_analise["alimentos"]) == 2
    status = {i.id_alimento: i.status_confirmacao for i in AlimentoIdentificado.query.all()}
    assert status == {arroz["id_alimento"]: "CONFIRMADO", feijao["id_alimento"]: "REJEITADO"}

    # O nutricionista vê a refeição marcada como estimativa por IA.
    visto = taco.get(f"/profissional/clientes/{id_cliente}/refeicoes", headers=headers_nutri).json
    assert visto["refeicoes"][0]["origem"] == "INTELIGENCIA_ARTIFICIAL"

    # Registro manual continua como antes.
    manual = taco.post("/cliente/refeicoes", headers=headers, json={"nome_refeicao": "Lanche", "itens": [
        {"id_alimento": arroz["id_alimento"], "quantidade": 50, "unidade_medida": "g"}]}).json
    assert [x["origem"] for x in manual["refeicoes"]] == ["INTELIGENCIA_ARTIFICIAL", "BANCO_ALIMENTOS"]


def test_analise_da_foto_nao_pode_ser_falsificada_nem_reaproveitada_por_outro(taco, monkeypatch):
    _, headers = criar_cliente_logado(taco)
    _, headers_outro = criar_cliente_logado(taco, cpf=CPF_CARLA, email="carla@example.com")
    _ia_ligada(taco, monkeypatch, [{"nome": "arroz branco cozido", "quantidade_g": 150, "confianca": 0.9}])
    analise = taco.post("/cliente/refeicoes/analisar-foto", headers=headers, json={"imagem": FOTO_JPEG}).json
    item = {"id_alimento": analise["itens"][0]["id_alimento"], "quantidade": 100, "unidade_medida": "g"}
    for token, h in ((analise["analise"] + "x", headers), ("qualquer.coisa.aqui", headers), (analise["analise"], headers_outro)):
        r = taco.post("/cliente/refeicoes", headers=h, json={"nome_refeicao": "Almoço", "analise_ia": token, "itens": [item]})
        assert r.status_code == 400 and "nálise" in r.json["erro"]


def test_resposta_do_gemini_e_validada_e_erros_viram_mensagem(client, monkeypatch):
    import io
    import json as js
    import urllib.error

    import services.ia_foto as ia_foto

    client.application.config["GEMINI_API_KEY"] = "chave-de-teste"

    def resposta(texto):
        class R(io.BytesIO):
            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False
        return R(js.dumps({"candidates": [{"content": {"parts": [{"text": texto}]}}]}).encode())

    enviado = {}

    def urlopen_ok(pedido, timeout):
        enviado["url"], enviado["corpo"] = pedido.full_url, js.loads(pedido.data)
        enviado["chave"] = pedido.get_header("X-goog-api-key")
        return resposta(js.dumps({"alimentos": [
            {"nome": " arroz ", "quantidade_g": 99999, "confianca": 1.7},
            {"nome": "", "quantidade_g": 10, "confianca": 0.5},
            {"nome": "feijão", "quantidade_g": "abc", "confianca": 0.5},
        ]}))

    monkeypatch.setattr(ia_foto.urllib.request, "urlopen", urlopen_ok)
    with client.application.app_context():
        achados = ia_foto.chamar_gemini(b"\xff\xd8\xff", "image/jpeg")
    assert achados == [{"nome": "arroz", "quantidade_g": 2000, "confianca": 1.0}]
    assert "gemini" in enviado["url"] and enviado["chave"] == "chave-de-teste"
    assert enviado["corpo"]["generationConfig"]["responseMimeType"] == "application/json"
    assert enviado["corpo"]["contents"][0]["parts"][1]["inline_data"]["mime_type"] == "image/jpeg"

    def urlopen_429(pedido, timeout):
        raise urllib.error.HTTPError(pedido.full_url, 429, "quota", {}, io.BytesIO(b"{}"))

    def urlopen_sem_resposta(pedido, timeout):
        raise urllib.error.URLError("timeout")

    def urlopen_bloqueado(pedido, timeout):
        class R(io.BytesIO):
            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False
        return R(js.dumps({"promptFeedback": {"blockReason": "SAFETY"}}).encode())

    for falso, trecho in ((urlopen_429, "Muitas análises"), (urlopen_sem_resposta, "demorou"), (urlopen_bloqueado, "outra")):
        monkeypatch.setattr(ia_foto.urllib.request, "urlopen", falso)
        with client.application.app_context():
            try:
                ia_foto.chamar_gemini(b"\xff\xd8\xff", "image/jpeg")
                assert False, "deveria falhar"
            except ia_foto.IAIndisponivel as exc:
                assert trecho in str(exc)



def test_gemini_sobrecarregado_usa_o_modelo_reserva(client, monkeypatch):
    import io
    import json as js
    import urllib.error

    import services.ia_foto as ia_foto

    monkeypatch.setattr(ia_foto.time, "sleep", lambda _s: None)
    client.application.config.update(GEMINI_API_KEY="chave-de-teste", GEMINI_MODEL="modelo-principal, modelo-reserva")
    chamados = []

    class R(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    def urlopen(pedido, timeout):
        modelo = pedido.full_url.split("/models/")[1].split(":")[0]
        chamados.append(modelo)
        if modelo == "modelo-principal":
            corpo = js.dumps({"error": {"status": "UNAVAILABLE", "message": "high demand"}}).encode()
            raise urllib.error.HTTPError(pedido.full_url, 503, "busy", {}, io.BytesIO(corpo))
        texto = js.dumps({"alimentos": [{"nome": "arroz", "quantidade_g": 100, "confianca": 0.9}]})
        return R(js.dumps({"candidates": [{"content": {"parts": [{"text": texto}]}}]}).encode())

    monkeypatch.setattr(ia_foto.urllib.request, "urlopen", urlopen)
    with client.application.app_context():
        assert ia_foto.modelos_configurados(client.application.config) == ["modelo-principal", "modelo-reserva"]
        achados = ia_foto.chamar_gemini(b"\xff\xd8\xff", "image/jpeg")
    assert achados[0]["nome"] == "arroz"
    assert chamados == ["modelo-principal", "modelo-principal", "modelo-reserva"]  # 2 tentativas, depois a reserva

    # Sem reserva, a sobrecarga vira mensagem clara com o detalhe do Google.
    client.application.config["GEMINI_MODEL"] = "modelo-principal"
    with client.application.app_context():
        try:
            ia_foto.chamar_gemini(b"\xff\xd8\xff", "image/jpeg")
            assert False, "deveria falhar"
        except ia_foto.IAIndisponivel as exc:
            assert "sobrecarregado" in str(exc) and exc.detalhe[0] == 503 and "UNAVAILABLE" in exc.detalhe[1]



def test_gemini_demorando_usa_o_modelo_reserva(client, monkeypatch):
    import io
    import json as js
    import urllib.error

    import services.ia_foto as ia_foto

    client.application.config.update(GEMINI_API_KEY="chave-de-teste", GEMINI_MODEL="lento,rapido")
    chamados = []

    class R(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    def urlopen(pedido, timeout):
        modelo = pedido.full_url.split("/models/")[1].split(":")[0]
        chamados.append((modelo, timeout <= ia_foto.TEMPO_LIMITE_S))
        if modelo == "lento":
            raise urllib.error.URLError("The read operation timed out")
        texto = js.dumps({"alimentos": [{"nome": "feijão", "quantidade_g": 80, "confianca": 0.8}]})
        return R(js.dumps({"candidates": [{"content": {"parts": [{"text": texto}]}}]}).encode())

    monkeypatch.setattr(ia_foto.urllib.request, "urlopen", urlopen)
    with client.application.app_context():
        achados = ia_foto.chamar_gemini(b"\xff\xd8\xff", "image/jpeg")
    assert achados[0]["nome"] == "feijão"
    assert chamados == [("lento", True), ("rapido", True)]  # demorou: não insiste no lento, vai para a reserva



def test_ligacao_da_ia_com_a_taco_nomes_do_dia_a_dia(taco):
    """Casos vistos com foto real: "bife" não pode virar hambúrguer nem fígado."""
    from models import Alimento
    from services.ia_foto import sugerir_alimentos

    with taco.application.app_context():
        def primeiro(nome):
            sugestoes = sugerir_alimentos(nome, Alimento.query)
            return sugestoes[0]["nome"] if sugestoes else None

        bife = primeiro("bife bovino grelhado")
        assert bife.startswith("Carne, bovina") and "fígado" not in bife and "grelhad" in bife
        assert "fígado" in primeiro("fígado bovino grelhado")
        assert primeiro("arroz branco cozido") == "Arroz, tipo 1, cozido"
        assert primeiro("peito de frango grelhado") == "Frango, peito, sem pele, grelhado"
        assert primeiro("aipim frito") == "Mandioca, frita"
        assert primeiro("molho especial da casa") is None



def test_apagar_refeicao_feita_por_foto_com_chaves_estrangeiras_ligadas(taco, monkeypatch):
    """No MySQL/TiDB as FKs são RESTRICT: apagar a refeição sem apagar a análise da IA falhava (503)."""
    from sqlalchemy import text

    from models import AlimentoIdentificado, AnaliseFotoRefeicao, ItemRefeicao, Refeicao, ResumoNutricionalRefeicao

    db.session.execute(text("PRAGMA foreign_keys=ON"))  # o SQLite dos testes passa a barrar como o MySQL
    _, headers = criar_cliente_logado(taco)
    _ia_ligada(taco, monkeypatch, [
        {"nome": "arroz branco cozido", "quantidade_g": 150, "confianca": 0.9},
        {"nome": "feijão carioca cozido", "quantidade_g": 100, "confianca": 0.8},
    ])
    analise = taco.post("/cliente/refeicoes/analisar-foto", headers=headers, json={"imagem": FOTO_JPEG}).json
    itens = [{"id_alimento": i["id_alimento"], "quantidade": i["quantidade_g"], "unidade_medida": "g"} for i in analise["itens"]]
    por_foto = taco.post("/cliente/refeicoes", headers=headers, json={"nome_refeicao": "Almoço", "analise_ia": analise["analise"], "itens": itens})
    manual = taco.post("/cliente/refeicoes", headers=headers, json={"nome_refeicao": "Lanche", "itens": itens[:1]})
    assert por_foto.status_code == 201 and manual.status_code == 201
    id_foto, id_manual = [r["id"] for r in manual.json["refeicoes"]]
    assert AnaliseFotoRefeicao.query.count() == 1 and AlimentoIdentificado.query.count() == 2

    r = taco.delete(f"/cliente/refeicoes/{id_foto}", headers=headers)
    assert r.status_code == 200, r.json
    assert [x["id"] for x in r.json["refeicoes"]] == [id_manual]
    assert AnaliseFotoRefeicao.query.count() == 0 and AlimentoIdentificado.query.count() == 0
    assert taco.delete(f"/cliente/refeicoes/{id_manual}", headers=headers).status_code == 200
    assert Refeicao.query.count() == 0 and ItemRefeicao.query.count() == 0 and ResumoNutricionalRefeicao.query.count() == 0
    db.session.execute(text("PRAGMA foreign_keys=OFF"))



def test_cliente_ve_a_propria_anamnese_sem_as_observacoes_do_profissional(client):
    id_nutri, headers_nutri = criar_nutricionista_logado(client)
    id_cliente, headers = criar_cliente_logado(client, id_nutricionista=id_nutri)
    assert client.get("/cliente/anamnese", headers=headers).json == {"anamnese": None, "total": 0}

    url = f"/profissional/clientes/{id_cliente}/anamnese"
    client.post(url, headers=headers_nutri, json={"historico_saude": "Gastrite", "observacoes": "nota interna"})
    client.post(url, headers=headers_nutri, json={"historico_saude": "Gastrite controlada", "qualidade_sono": "Boa",
                                                  "observacoes": "anotação só do nutricionista"})
    r = client.get("/cliente/anamnese", headers=headers).json
    assert r["total"] == 2 and r["anamnese"]["historico_saude"] == "Gastrite controlada"  # a mais recente
    assert r["anamnese"]["qualidade_sono"] == "Boa" and r["anamnese"]["data"]
    assert "observacoes" not in r["anamnese"]
    # Outro cliente não vê esta anamnese; profissional não usa a rota do cliente.
    _, headers_outro = criar_cliente_logado(client, cpf=CPF_CARLA, email="carla@example.com")
    assert client.get("/cliente/anamnese", headers=headers_outro).json["anamnese"] is None
    assert client.get("/cliente/anamnese", headers=headers_nutri).status_code == 403

def test_conta_apagada_direto_no_banco_libera_o_cpf(client):
    """Cliente cadastrado por engano e apagado na mão no banco: o CPF volta a ficar livre."""
    from sqlalchemy import text

    from models import CpfRegistro

    id_cliente = cadastrar(client, "cliente", cliente_json())
    db.session.execute(text("DELETE FROM cliente WHERE id_cliente = :id"), {"id": id_cliente})
    db.session.commit()
    # A linha de cpf_registro ficou órfã (ninguém a apagou)...
    assert CpfRegistro.query.filter_by(cpf=CPF_ANA).count() == 1

    # ...mas a mesma pessoa consegue se cadastrar como nutricionista.
    id_nutri = cadastrar(client, "nutricionista", nutricionista_json(cpf=CPF_ANA))
    registro = db.session.get(CpfRegistro, CPF_ANA)
    assert (registro.tipo_usuario, registro.id_usuario) == ("nutricionista", id_nutri)
    # CPF de conta que ainda existe continua bloqueado.
    r = client.post("/auth/cadastro/cliente", json=cliente_json(cpf=CPF_ANA, email="z@example.com"))
    assert r.status_code == 409


def _nascimento_com_idade(anos):
    from validators import hoje_brasilia

    hoje = hoje_brasilia()
    return hoje.replace(year=hoje.year - anos).isoformat() if not (hoje.month == 2 and hoje.day == 29) else f"{hoje.year - anos}-02-28"


def test_menor_de_18_nao_se_cadastra_sozinho_mas_o_nutricionista_cadastra(client):
    from routes.autenticacao import MSG_MENOR_DE_IDADE

    r = client.post("/auth/cadastro/cliente", json=cliente_json(data_nascimento=_nascimento_com_idade(17)))
    assert r.status_code == 400 and r.json["erro"] == MSG_MENOR_DE_IDADE
    r = client.post("/auth/cadastro/nutricionista", json=nutricionista_json(data_nascimento=_nascimento_com_idade(17)))
    assert r.status_code == 400
    # Exatamente 18 anos hoje (no horário de Brasília) já pode.
    cadastrar(client, "cliente", cliente_json(data_nascimento=_nascimento_com_idade(18)))

    _, headers_nutri = criar_nutricionista_logado(client)
    menor = dict(novo_cliente_json(data_nascimento=_nascimento_com_idade(12)), avaliacao={"peso": 40, "altura": 150})
    assert client.post("/profissional/clientes", headers=headers_nutri, json=menor).status_code == 201
    # Abaixo de 12 anos, nem o nutricionista cadastra.
    crianca = dict(novo_cliente_json(cpf=CPF_DAVI, email="davi@example.com", data_nascimento=_nascimento_com_idade(11)),
                   avaliacao={"peso": 35, "altura": 140})
    r = client.post("/profissional/clientes", headers=headers_nutri, json=crianca)
    assert r.status_code == 400 and "12 anos" in r.json["erro"]
    # Profissional não pode mudar a própria data para menor de 18.
    r = client.patch("/conta", headers=headers_nutri, json={"data_nascimento": _nascimento_com_idade(16)})
    assert r.status_code == 400


def test_datas_do_banco_saem_em_utc_e_hoje_e_de_brasilia(client):
    from datetime import datetime, timedelta, timezone

    from validators import agora_brasilia, hoje_brasilia

    utc_menos_3 = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(hours=3)
    assert abs((agora_brasilia() - utc_menos_3).total_seconds()) < 5
    assert hoje_brasilia() == agora_brasilia().date()

    _, headers_nutri = criar_nutricionista_logado(client)
    novo = dict(novo_cliente_json(), avaliacao={"peso": 70, "altura": 170})
    id_cliente = client.post("/profissional/clientes", headers=headers_nutri, json=novo).json["id"]
    avaliacoes = client.get(f"/profissional/clientes/{id_cliente}/avaliacoes", headers=headers_nutri).json
    datas = [a["data"] for a in (avaliacoes.get("avaliacoes") or avaliacoes.get("historico") or [])]
    assert datas and all(d.endswith("+00:00") for d in datas)


def test_cliente_do_nutricionista_recebe_codigo_mesmo_com_sou_profissional_marcado(client):
    """O login abre com "Sou profissional" marcado: o pedido chega com tipo nutricionista."""
    _, headers_nutri = criar_nutricionista_logado(client)
    novo = dict(novo_cliente_json(), avaliacao={"peso": 70, "altura": 170})
    assert client.post("/profissional/clientes", headers=headers_nutri, json=novo).status_code == 201

    pedido = {"email": "carla@example.com", "tipo_usuario": "nutricionista"}
    with mail.record_messages() as enviados:
        assert client.post("/auth/senha/esqueci", json=pedido).status_code == 200
    assert len(enviados) == 1 and enviados[0].recipients == ["carla@example.com"]
    codigo = re.search(r"\b(\d{6})\b", enviados[0].body).group(1)

    r = client.post("/auth/senha/verificar", json=dict(pedido, codigo=codigo))
    assert r.status_code == 200 and r.json["tipo_usuario"] == "cliente"
    token = r.json["token_redefinicao"]
    r = client.post("/auth/senha/redefinir", headers={"Authorization": f"Bearer {token}"}, json={"nova_senha": "senha-nova-123"})
    assert r.status_code == 200
    entrar(client, "carla@example.com", "senha-nova-123", "cliente")



# ---------------------------------------------------------------- cadastro confirmado por código (PIN) no e-mail
class ConfigComCodigo(ConfigTeste):
    CADASTRO_EXIGE_CODIGO = True  # igual à produção


@pytest.fixture
def client_pin():
    app = create_app(ConfigComCodigo)
    with app.app_context():
        db.create_all()
        with app.test_client() as test_client:
            yield test_client
        db.session.remove()
        db.drop_all()


def _pedir_pin(client, tipo, dados):
    with mail.record_messages() as enviados:
        r = client.post(f"/auth/cadastro/{tipo}/codigo", json=dados)
    assert r.status_code == 200, r.json
    assert len(enviados) == 1 and enviados[0].recipients == [dados["email"]]
    return re.search(r"\b(\d{6})\b", enviados[0].body).group(1)


def _envelhecer_codigos(segundos):
    from models import CodigoVerificacaoCadastro

    for registro in CodigoVerificacaoCadastro.query.all():
        registro.criado_em -= timedelta(seconds=segundos)
    db.session.commit()


def test_cadastro_exige_codigo_do_email(client_pin):
    dados = cliente_json()
    sem_codigo = client_pin.post("/auth/cadastro/cliente", json=dados)
    assert sem_codigo.status_code == 400 and "código" in sem_codigo.json["erro"]
    # Sem pedir o código antes, qualquer código é recusado.
    assert client_pin.post("/auth/cadastro/cliente", json={**dados, "codigo": "123456"}).status_code == 400

    codigo = _pedir_pin(client_pin, "cliente", dados)
    r = client_pin.post("/auth/cadastro/cliente", json={**dados, "codigo": codigo})
    assert r.status_code == 201, r.json
    entrar(client_pin, dados["email"], dados["senha"], "cliente")
    # O código vale uma vez só (e a conta já existe).
    assert client_pin.post("/auth/cadastro/cliente", json={**dados, "codigo": codigo}).status_code == 409


def test_codigo_do_cadastro_para_profissional(client_pin):
    dados = nutricionista_json()
    codigo = _pedir_pin(client_pin, "nutricionista", dados)
    # Código de profissional não serve para conta de cliente com o mesmo e-mail.
    cliente = cliente_json(email=dados["email"], cpf=CPF_CARLA)
    assert client_pin.post("/auth/cadastro/cliente", json={**cliente, "codigo": codigo}).status_code == 400
    r = client_pin.post("/auth/cadastro/nutricionista", json={**dados, "codigo": codigo})
    assert r.status_code == 201, r.json


def test_codigo_errado_conta_tentativas_e_bloqueia(client_pin):
    from models import CodigoVerificacaoCadastro

    dados = cliente_json()
    codigo = _pedir_pin(client_pin, "cliente", dados)
    errado = "000000" if codigo != "000000" else "111111"
    for restantes in (4, 3, 2, 1):
        r = client_pin.post("/auth/cadastro/cliente", json={**dados, "codigo": errado})
        assert r.status_code == 400 and f"{restantes} tentativa" in r.json["erro"]
    r = client_pin.post("/auth/cadastro/cliente", json={**dados, "codigo": errado})
    assert "acabaram" in r.json["erro"]
    # Nem o código certo vale depois de esgotar as tentativas.
    assert client_pin.post("/auth/cadastro/cliente", json={**dados, "codigo": codigo}).status_code == 400
    assert Cliente.query.count() == 0
    assert CodigoVerificacaoCadastro.query.one().tentativas == 5


def test_codigo_novo_invalida_o_anterior_e_limita_envios(client_pin):
    dados = cliente_json()
    primeiro = _pedir_pin(client_pin, "cliente", dados)
    # Pedido logo em seguida: aguarde.
    r = client_pin.post("/auth/cadastro/cliente/codigo", json=dados)
    assert r.status_code == 429 and "Aguarde" in r.json["erro"]

    _envelhecer_codigos(61)
    segundo = _pedir_pin(client_pin, "cliente", dados)
    if primeiro != segundo:
        assert client_pin.post("/auth/cadastro/cliente", json={**dados, "codigo": primeiro}).status_code == 400
    for _ in range(3):
        _envelhecer_codigos(61)
        _pedir_pin(client_pin, "cliente", dados)
    _envelhecer_codigos(61)
    r = client_pin.post("/auth/cadastro/cliente/codigo", json=dados)
    assert r.status_code == 429 and "1 hora" in r.json["erro"]


def test_codigo_expirado_e_recusado(client_pin):
    from models import CodigoVerificacaoCadastro

    dados = cliente_json()
    codigo = _pedir_pin(client_pin, "cliente", dados)
    registro = CodigoVerificacaoCadastro.query.one()
    registro.expira_em = registro.criado_em - timedelta(seconds=1)
    db.session.commit()
    r = client_pin.post("/auth/cadastro/cliente", json={**dados, "codigo": codigo})
    assert r.status_code == 400 and "expirado" in r.json["erro"]


def test_pedir_codigo_valida_dados_antes_de_enviar_email(client_pin):
    from models import CodigoVerificacaoCadastro

    cadastrar_com_pin = cliente_json()
    codigo = _pedir_pin(client_pin, "cliente", cadastrar_com_pin)
    assert client_pin.post("/auth/cadastro/cliente", json={**cadastrar_com_pin, "codigo": codigo}).status_code == 201

    with mail.record_messages() as enviados:
        # CPF já usado, e-mail já usado, CPF inválido e sem aceite: nenhum e-mail sai.
        r = client_pin.post("/auth/cadastro/nutricionista/codigo", json=nutricionista_json(cpf=CPF_ANA))
        assert r.status_code == 409 and "CPF" in r.json["erro"]
        r = client_pin.post("/auth/cadastro/cliente/codigo", json=cliente_json(cpf=CPF_CARLA))
        assert r.status_code == 409 and "E-mail" in r.json["erro"]
        assert client_pin.post("/auth/cadastro/cliente/codigo", json=cliente_json(cpf="11111111111", email="n@example.com")).status_code == 400
        assert client_pin.post("/auth/cadastro/cliente/codigo", json=cliente_json(aceite_termos=False, email="n@example.com", cpf=CPF_CARLA)).status_code == 400
    assert enviados == []
    assert CodigoVerificacaoCadastro.query.count() == 1


def test_falha_no_email_do_codigo_de_cadastro_nao_salva_codigo(client_pin, monkeypatch):
    import routes.autenticacao as autenticacao
    from models import CodigoVerificacaoCadastro

    def smtp_recusa(*_args, **_kwargs):
        raise RuntimeError("535 Username and Password not accepted")

    monkeypatch.setattr(autenticacao, "send_email", smtp_recusa)
    for _ in range(2):
        assert client_pin.post("/auth/cadastro/cliente/codigo", json=cliente_json()).status_code == 503
    assert CodigoVerificacaoCadastro.query.count() == 0
    monkeypatch.undo()
    _pedir_pin(client_pin, "cliente", cliente_json())  # sem esperar 60 s: as falhas não contaram


def test_codigo_continua_valido_se_o_cadastro_falhar_depois(client_pin):
    """Se a conta não é criada (ex.: CPF tomado no meio do caminho), o código não é gasto."""
    dados = cliente_json()
    codigo = _pedir_pin(client_pin, "cliente", dados)
    # Outra pessoa (cadastrada pelo profissional, sem PIN) pega o CPF antes da confirmação.
    _, headers = criar_nutricionista_logado_pin(client_pin)
    r = client_pin.post("/profissional/clientes", headers=headers, json=novo_cliente_json(cpf=CPF_ANA, email="outra@example.com"))
    assert r.status_code == 201, r.json
    assert client_pin.post("/auth/cadastro/cliente", json={**dados, "codigo": codigo}).status_code == 409
    from models import CodigoVerificacaoCadastro

    assert CodigoVerificacaoCadastro.query.filter_by(email=dados["email"]).one().usado_em is None


def criar_nutricionista_logado_pin(client):
    dados = nutricionista_json()
    codigo = _pedir_pin(client, "nutricionista", dados)
    r = client.post("/auth/cadastro/nutricionista", json={**dados, "codigo": codigo})
    assert r.status_code == 201, r.json
    return r.json["id"], entrar(client, dados["email"], dados["senha"], "nutricionista")


# ---------------------------------------------------------------- foto da refeição por IA enviada ao nutricionista
def _refeicao_por_foto(client, headers, monkeypatch, **extra):
    _ia_ligada(client, monkeypatch, [{"nome": "arroz branco cozido", "quantidade_g": 150, "confianca": 0.9}])
    analise = client.post("/cliente/refeicoes/analisar-foto", headers=headers, json={"imagem": FOTO_JPEG}).json
    item = analise["itens"][0]
    corpo = {"nome_refeicao": "Almoço", "analise_ia": analise["analise"],
             "itens": [{"id_alimento": item["id_alimento"], "quantidade": 150, "unidade_medida": "g"}], **extra}
    return client.post("/cliente/refeicoes", headers=headers, json=corpo)


def test_foto_autorizada_fica_para_o_nutricionista_do_cliente(taco, monkeypatch):
    from models import AnaliseFotoRefeicao, FotoRefeicao

    id_nutri, headers_nutri = criar_nutricionista_logado(taco)
    id_cliente, headers = criar_cliente_logado(taco, id_nutricionista=id_nutri)
    r = _refeicao_por_foto(taco, headers, monkeypatch, foto=FOTO_JPEG)
    assert r.status_code == 201, r.json
    [refeicao] = r.json["refeicoes"]
    assert refeicao["tem_foto"] is True
    assert AnaliseFotoRefeicao.query.one().caminho_imagem == "foto_refeicao"
    assert FotoRefeicao.query.one().imagem.startswith(b"\xff\xd8\xff")

    # O nutricionista do cliente vê a marcação no diário e abre a foto.
    visto = taco.get(f"/profissional/clientes/{id_cliente}/refeicoes", headers=headers_nutri).json
    assert visto["refeicoes"][0]["tem_foto"] is True
    url_nutri = f"/profissional/clientes/{id_cliente}/refeicoes/{refeicao['id']}/foto"
    foto = taco.get(url_nutri, headers=headers_nutri)
    assert foto.status_code == 200 and foto.json["foto"] == FOTO_JPEG
    # O próprio cliente também vê.
    assert taco.get(f"/cliente/refeicoes/{refeicao['id']}/foto", headers=headers).json["foto"] == FOTO_JPEG

    # Outro nutricionista e outro cliente não veem (404, sem revelar que existe).
    _, headers_outro_nutri = criar_nutricionista_logado(
        taco, cpf=CPF_DAVI, email="davi@example.com", crn="CRN-3 99999")
    assert taco.get(url_nutri, headers=headers_outro_nutri).status_code == 404
    _, headers_outro = criar_cliente_logado(taco, cpf=CPF_CARLA, email="carla@example.com")
    assert taco.get(f"/cliente/refeicoes/{refeicao['id']}/foto", headers=headers_outro).status_code == 404
    # Rota de cliente errada para a refeição certa: 404.
    assert taco.get(f"/profissional/clientes/{id_cliente + 999}/refeicoes/{refeicao['id']}/foto", headers=headers_nutri).status_code == 404
    assert taco.get(url_nutri).status_code == 401


def test_sem_autorizacao_a_foto_nao_e_guardada(taco, monkeypatch):
    from models import AnaliseFotoRefeicao, FotoRefeicao

    _, headers = criar_cliente_logado(taco)
    r = _refeicao_por_foto(taco, headers, monkeypatch)  # caixa desmarcada: o front não manda "foto"
    assert r.status_code == 201 and r.json["refeicoes"][0]["tem_foto"] is False
    assert FotoRefeicao.query.count() == 0
    assert AnaliseFotoRefeicao.query.one().caminho_imagem == "(foto não armazenada)"
    assert taco.get(f"/cliente/refeicoes/{r.json['refeicoes'][0]['id']}/foto", headers=headers).status_code == 404


def test_foto_da_refeicao_recusa_arquivo_invalido_e_refeicao_manual(taco, monkeypatch):
    import base64

    from models import FotoRefeicao, Refeicao

    _, headers = criar_cliente_logado(taco)
    png = "data:image/png;base64," + base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"0" * 100).decode()
    falso = "data:image/jpeg;base64," + base64.b64encode(b"<script>").decode()
    grande = "data:image/jpeg;base64," + base64.b64encode(b"\xff\xd8\xff" + b"0" * (1024 * 1024)).decode()
    for invalida in (png, falso, grande, "data:image/jpeg;base64,@@@", "", 123):
        r = _refeicao_por_foto(taco, headers, monkeypatch, foto=invalida)
        assert r.status_code == 400, invalida[:30]
    # Refeição manual (sem análise da IA) não aceita foto.
    from models import ItemRefeicao

    assert _refeicao_por_foto(taco, headers, monkeypatch).status_code == 201  # sem foto: salva
    id_alimento = ItemRefeicao.query.first().id_alimento
    r = taco.post("/cliente/refeicoes", headers=headers, json={
        "nome_refeicao": "Lanche", "foto": FOTO_JPEG,
        "itens": [{"id_alimento": id_alimento, "quantidade": 50, "unidade_medida": "g"}]})
    assert r.status_code == 400 and "foto" in r.json["erro"]
    assert FotoRefeicao.query.count() == 0 and Refeicao.query.count() == 1


def test_apagar_refeicao_apaga_a_foto(taco, monkeypatch):
    from sqlalchemy import text

    from models import AnaliseFotoRefeicao, FotoRefeicao, Refeicao

    db.session.execute(text("PRAGMA foreign_keys=ON"))  # FKs barram como no MySQL/TiDB
    _, headers = criar_cliente_logado(taco)
    id_refeicao = _refeicao_por_foto(taco, headers, monkeypatch, foto=FOTO_JPEG).json["refeicoes"][0]["id"]
    assert FotoRefeicao.query.count() == 1
    r = taco.delete(f"/cliente/refeicoes/{id_refeicao}", headers=headers)
    assert r.status_code == 200, r.json
    assert FotoRefeicao.query.count() == 0 and AnaliseFotoRefeicao.query.count() == 0 and Refeicao.query.count() == 0
    db.session.execute(text("PRAGMA foreign_keys=OFF"))


# ---------------------------------------------------------------- telefone: só números, DDD + número
def test_telefone_so_numeros_com_ddd_e_guardado_sem_mascara(client):
    # Com a máscara do site (+55, parênteses, hífen): fica só DDD + número.
    id_cliente = cadastrar(client, "cliente", cliente_json(telefone="+55 (11) 91234-5678"))
    assert db.session.get(Cliente, id_cliente).telefone == "11912345678"
    id_fixo = cadastrar(client, "nutricionista", nutricionista_json(telefone="(21) 3123-4567"))
    assert db.session.get(Nutricionista, id_fixo).telefone == "2131234567"

    for invalido in ("1199999999a", "abc", "119123456", "01912345678", "11812345678", "+55 11 1234", "", None):
        r = client.post("/auth/cadastro/cliente", json=cliente_json(cpf=CPF_CARLA, email="c@example.com", telefone=invalido))
        assert r.status_code == 400 and "elefone" in r.json["erro"], invalido

    # "Meus dados" e o cadastro pelo profissional seguem a mesma regra.
    headers = entrar(client, "ana@example.com", "uma-senha-segura", "cliente")
    assert client.patch("/conta", headers=headers, json={"telefone": "(11) 9876x-5432"}).status_code == 400
    assert client.patch("/conta", headers=headers, json={"telefone": "+55 (55) 99123-4567"}).status_code == 200
    assert db.session.get(Cliente, id_cliente).telefone == "55991234567"  # DDD 55 (RS) não é confundido com +55
    headers_nutri = entrar(client, "bruno@example.com", "outra-senha-segura", "nutricionista")
    r = client.post("/profissional/clientes", headers=headers_nutri, json=novo_cliente_json(telefone="telefone"))
    assert r.status_code == 400



def test_telefone_de_outro_pais_com_codigo_do_pais(client):
    # Outro país: "+" + código + número (só dígitos); o Brasil continua sem o +55.
    id_cliente = cadastrar(client, "cliente", cliente_json(telefone="+351 912 345 678"))
    assert db.session.get(Cliente, id_cliente).telefone == "+351912345678"
    headers = entrar(client, "ana@example.com", "uma-senha-segura", "cliente")
    assert client.patch("/conta", headers=headers, json={"telefone": "+1 (415) 555-2671"}).status_code == 200
    assert client.get("/conta", headers=headers).json["telefone"] == "+14155552671"
    assert client.patch("/conta", headers=headers, json={"telefone": "+123456789012345"}).status_code == 200  # 15 dígitos
    assert len(db.session.get(Cliente, id_cliente).telefone) == 16
    for invalido in ("+351 91a 345", "+0 123 456 789", "+1234567", "+1234567890123456", "+", "+ 55"):
        r = client.patch("/conta", headers=headers, json={"telefone": invalido})
        assert r.status_code == 400 and "código do país" in r.json["erro"], invalido
    # +55 segue as regras do Brasil.
    assert client.patch("/conta", headers=headers, json={"telefone": "+55 11 1234"}).status_code == 400

def test_ids_em_sequencia_sem_os_saltos_do_tidb(taco):
    """A aplicação numera em sequência (no TiDB o AUTO_INCREMENT pula de 4000 em 4000)."""
    from extensions import db
    from models import FonteAlimento, Nutriente, SequenciaId

    with taco.application.app_context():
        maior = db.session.query(db.func.max(Nutriente.id_nutriente)).scalar()
        # Registro inserido à mão com salto: o contador continua dele.
        db.session.add(Nutriente(id_nutriente=maior + 4000, nome_nutriente="Teste salto", unidade_medida="g"))
        db.session.commit()
        # Vários na mesma gravação recebem números seguidos, na ordem em que foram adicionados.
        novos = [Nutriente(nome_nutriente=f"Teste {i}", unidade_medida="g") for i in range(3)]
        db.session.add_all(novos)
        db.session.commit()
        assert [n.id_nutriente for n in novos] == [maior + 4001, maior + 4002, maior + 4003]
        # Outra tabela tem o próprio contador.
        maior_fonte = db.session.query(db.func.max(FonteAlimento.id_fonte)).scalar()
        fonte = FonteAlimento(nome_fonte="Outra fonte")
        db.session.add(fonte)
        db.session.commit()
        assert fonte.id_fonte == maior_fonte + 1
        # Apagar o de maior número não devolve o número (o contador só cresce).
        db.session.delete(novos[-1])
        db.session.commit()
        outro = Nutriente(nome_nutriente="Teste 4", unidade_medida="g")
        db.session.add(outro)
        db.session.commit()
        assert outro.id_nutriente == maior + 4004
        assert db.session.get(SequenciaId, "nutriente").ultimo_id == maior + 4004


def test_conta_apagada_nao_empresta_o_id_nem_o_token_para_a_conta_nova(client):
    """Antes, com "maior ID + 1", a conta nova herdava o ID, a foto e o token da conta apagada."""
    from models import Cliente, CpfRegistro

    id_ana, headers_ana = criar_cliente_logado(client)
    cliente = db.session.get(Cliente, id_ana)
    CpfRegistro.query.filter_by(cpf=cliente.cpf).delete()
    db.session.delete(cliente)
    db.session.commit()
    id_carla, _ = criar_cliente_logado(client, cpf=CPF_CARLA, email="carla@example.com", nome="Carla Souza")
    assert id_carla != id_ana
    eu = client.get("/auth/me", headers=headers_ana)
    assert eu.status_code != 200 or eu.json.get("email") != "carla@example.com"


# ---------------------------------------------------------------- exclusão da própria conta (LGPD)
EXCLUIR = {"senha": "uma-senha-segura", "confirmacao": "EXCLUIR"}


def test_cliente_exclui_a_conta_e_todos_os_dados(taco, monkeypatch):
    import base64

    from sqlalchemy import text

    import models

    db.session.execute(text("PRAGMA foreign_keys=ON"))  # FKs barram como no MySQL/TiDB
    id_nutri, headers_nutri = criar_nutricionista_logado(taco)
    id_cliente, headers = criar_cliente_logado(taco, id_nutricionista=id_nutri)
    # Dados em todas as tabelas do cliente: refeição por foto (com a foto), refeição manual, avaliação,
    # anamnese, plano com metas, meta de água e foto de perfil.
    assert _refeicao_por_foto(taco, headers, monkeypatch, foto=FOTO_JPEG).status_code == 201
    arroz = achar(taco, headers_nutri, "arroz integral cozido")[0]
    assert taco.post("/cliente/refeicoes", headers=headers, json={"nome_refeicao": "Lanche", "itens": [
        {"id_alimento": arroz["id"], "quantidade": 50, "unidade_medida": "g"}]}).status_code == 201
    base = f"/profissional/clientes/{id_cliente}"
    assert taco.post(f"{base}/avaliacoes", json={"peso": 70, "altura": 165, "cintura": 80}, headers=headers_nutri).status_code == 201
    assert taco.post(f"{base}/anamnese", json={"historico_saude": "Cansaço"}, headers=headers_nutri).status_code == 201
    assert taco.post(f"{base}/planos", headers=headers_nutri, json={"nome_plano": "P", "ativar": True, "metas": {"calorias": 1800},
        "itens": [{"nome_refeicao": "Almoço", "id_alimento": arroz["id"], "quantidade": 100}]}).status_code == 201
    assert taco.put(f"{base}/meta-agua", headers=headers_nutri, json={"litros": 2}).status_code == 200
    jpeg = "data:image/jpeg;base64," + base64.b64encode(b"\xff\xd8\xff\xe0" + b"0" * 200 + b"\xff\xd9").decode()
    assert taco.put("/conta/foto", headers=headers, json={"imagem": jpeg}).status_code == 200

    # Confirmação: sem senha, senha errada e sem a palavra EXCLUIR, nada acontece.
    url = "/conta/excluir"
    assert taco.post(url, headers=headers, json={"confirmacao": "EXCLUIR"}).status_code == 400
    assert taco.post(url, headers=headers, json={"senha": "uma-senha-segura", "confirmacao": "sim"}).status_code == 400
    assert taco.post(url, headers=headers, json={**EXCLUIR, "senha": "errada"}).status_code == 403
    assert taco.post(url, json=EXCLUIR).status_code == 401
    assert db.session.get(Cliente, id_cliente) is not None

    r = taco.post(url, headers=headers, json={**EXCLUIR, "confirmacao": " excluir "})
    assert r.status_code == 200, r.json
    db.session.execute(text("PRAGMA foreign_keys=OFF"))
    db.session.expire_all()
    for modelo in ("Cliente", "Refeicao", "ItemRefeicao", "ResumoNutricionalRefeicao", "AnaliseFotoRefeicao",
                   "AlimentoIdentificado", "FotoRefeicao", "AvaliacaoNutricional", "MedidaCorporal",
                   "AnamneseNutricional", "PlanoAlimentar", "ItemPlanoAlimentar", "MetaNutricionalPlano",
                   "HistoricoPlanoAlimentar", "MetaHidratacao", "FotoPerfil"):
        assert getattr(models, modelo).query.count() == 0, modelo
    assert models.Consentimento.query.filter_by(tipo_usuario="cliente").count() == 0
    assert models.CpfRegistro.query.filter_by(tipo_usuario="cliente").count() == 0
    assert db.session.get(models.Nutricionista, id_nutri) is not None  # o nutricionista continua

    # O token antigo não acessa mais nada e o login falha; CPF e e-mail ficam livres para um novo cadastro.
    assert taco.get("/conta", headers=headers).status_code == 404
    assert taco.post("/auth/login", json={"email": "ana@example.com", "senha": "uma-senha-segura"}).status_code == 401
    novo_id = cadastrar(taco, "cliente", cliente_json())
    assert novo_id != id_cliente


def test_profissional_so_exclui_a_conta_sem_clientes_nem_historico(taco):
    import models

    id_nutri, headers = criar_nutricionista_logado(taco)
    id_cliente, headers_cliente = criar_cliente_logado(taco, id_nutricionista=id_nutri)
    url = "/conta/excluir"
    excluir = {"senha": "outra-senha-segura", "confirmacao": "EXCLUIR"}

    # Com cliente vinculado: recusa.
    r = taco.post(url, headers=headers, json=excluir)
    assert r.status_code == 409 and "clientes vinculados" in r.json["erro"]
    # O cliente remove o vínculo, mas a avaliação feita por ele é histórico do cliente: continua recusando.
    assert taco.post(f"/profissional/clientes/{id_cliente}/avaliacoes", json={"peso": 70, "altura": 165},
                     headers=headers).status_code == 201
    assert taco.patch("/cliente/nutricionista", json={"crn": None}, headers=headers_cliente).status_code == 200
    r = taco.post(url, headers=headers, json=excluir)
    assert r.status_code == 409 and "histórico" in r.json["erro"]
    assert db.session.get(models.Nutricionista, id_nutri) is not None

    # Outro profissional, sem histórico: exclui, com alimento próprio e medida caseira.
    id_davi, headers_davi = criar_nutricionista_logado(taco, cpf=CPF_DAVI, email="davi@example.com", crn="CRN-3 54321")
    proprio = taco.post("/alimentos", headers=headers_davi, json={
        "nome": "Bolo do Davi", "categoria": "Receitas", "nutrientes": {"Energia": 280}}).json
    arroz = achar(taco, headers_davi, "arroz integral cozido")[0]
    assert taco.post(f"/alimentos/{arroz['id']}/medidas", headers=headers_davi,
                     json={"descricao": "1 concha", "quantidade_g": 80}).status_code == 201
    assert taco.post(url, headers=headers_davi, json={**excluir, "senha": "x"}).status_code == 403
    r = taco.post(url, headers=headers_davi, json=excluir)
    assert r.status_code == 200, r.json
    db.session.expire_all()
    assert db.session.get(models.Nutricionista, id_davi) is None
    assert db.session.get(models.Alimento, proprio["id"]) is None
    assert models.MedidaCaseira.query.filter_by(descricao="1 concha").count() == 0  # sem uso: apagada
    assert models.CpfRegistro.query.filter_by(cpf=CPF_DAVI).count() == 0
    assert taco.get("/conta", headers=headers_davi).status_code == 404


# ---------------------------------------------------------------- limite de tentativas de login
def _login(client, email, senha, ip="10.0.0.1"):
    return client.post("/auth/login", json={"email": email, "senha": senha, "tipo_usuario": "cliente"},
                       headers={"X-Forwarded-For": ip})


def test_login_bloqueia_o_email_apos_5_senhas_erradas(client, monkeypatch):
    from services import limite_login

    agora = [datetime(2026, 12, 4, 12, 0)]
    monkeypatch.setattr(limite_login, "_agora", lambda: agora[0])
    dados = cliente_json()
    cadastrar(client, "cliente", dados)
    email, senha = dados["email"], dados["senha"]

    for _ in range(5):
        assert _login(client, email, "senha-errada").status_code == 401
    # Bloqueado: nem a senha certa entra, e a mensagem diz quanto falta.
    bloqueado = _login(client, email, senha)
    assert bloqueado.status_code == 429 and "15 min" in bloqueado.json["erro"]
    assert _login(client, email.upper(), senha, ip="10.0.0.2").status_code == 429  # vale para o e-mail, de qualquer IP
    # Outra conta, do mesmo IP, entra normalmente.
    outra = cliente_json(cpf=CPF_BRUNO, email="bruno@example.com")
    cadastrar(client, "cliente", outra)
    assert _login(client, outra["email"], outra["senha"]).status_code == 200

    # Passados 15 minutos, entra; o login certo zera as falhas.
    agora[0] += timedelta(minutes=16)
    assert _login(client, email, senha).status_code == 200
    for _ in range(4):
        assert _login(client, email, "senha-errada").status_code == 401
    assert _login(client, email, senha).status_code == 200

    # E-mail que não existe conta igual (não revela se a conta existe).
    for _ in range(5):
        assert _login(client, "ninguem@example.com", "x", ip="10.0.0.3").status_code == 401
    assert _login(client, "ninguem@example.com", "x", ip="10.0.0.3").status_code == 429

    # Só hashes no banco: nem o e-mail nem o IP aparecem.
    from models import BloqueioLogin
    chaves = " ".join(b.chave for b in BloqueioLogin.query.all())
    assert "example.com" not in chaves and "10.0.0" not in chaves


def test_redefinir_a_senha_desbloqueia_o_login(client):
    dados = cliente_json()
    cadastrar(client, "cliente", dados)
    for _ in range(5):
        _login(client, dados["email"], "senha-errada")
    assert _login(client, dados["email"], dados["senha"]).status_code == 429

    _, codigo = pedir_codigo(client)
    token = verificar(client, codigo).json["token_redefinicao"]
    assert client.post("/auth/senha/redefinir", json={"nova_senha": "minha-senha-nova"},
                       headers={"Authorization": f"Bearer {token}"}).status_code == 200
    assert _login(client, dados["email"], "minha-senha-nova").status_code == 200


def test_login_bloqueia_o_ip_que_testa_muitas_contas(client):
    from services import limite_login

    # 20 erros na mesma rede (uma turma) não travam ninguém: o limite da rede é contra ataque em massa.
    for numero in range(20):
        assert _login(client, f"pessoa{numero}@example.com", "x", ip="10.9.9.9").status_code == 401
    dados = cliente_json()
    cadastrar(client, "cliente", dados)
    assert _login(client, dados["email"], dados["senha"], ip="10.9.9.9").status_code == 200
    for numero in range(20, limite_login.LIMITE_IP):
        _login(client, f"pessoa{numero}@example.com", "x", ip="10.9.9.9")
    r = _login(client, "mais-uma@example.com", "x", ip="10.9.9.9")
    assert r.status_code == 429 and "desta rede" in r.json["erro"] and "Esqueci" not in r.json["erro"]
    assert _login(client, dados["email"], dados["senha"], ip="10.9.9.9").status_code == 429
    assert _login(client, dados["email"], dados["senha"], ip="10.1.1.1").status_code == 200  # outro IP entra
    # O IP é o último do X-Forwarded-For (o que a Vercel grava); X-Real-IP e IPs antes dele não mudam nada.
    assert client.post("/auth/login", json={"email": dados["email"], "senha": dados["senha"]},
                       headers={"X-Forwarded-For": "1.2.3.4, 10.9.9.9"}).status_code == 429
    assert client.post("/auth/login", json={"email": dados["email"], "senha": dados["senha"]},
                       headers={"X-Forwarded-For": "10.9.9.9", "X-Real-IP": "5.5.5.5"}).status_code == 429


def test_limite_de_login_ignora_acentos_e_maiusculas_do_email(client):
    dados = cliente_json()
    cadastrar(client, "cliente", dados)
    for variacao in ("ána@example.com", "ANA@example.com", "àna@example.com", "âna@example.com", "Äna@example.com"):
        assert _login(client, variacao, "senha-errada").status_code == 401
    # As 5 grafias contaram juntas: o e-mail verdadeiro está bloqueado.
    assert _login(client, dados["email"], dados["senha"], ip="10.7.7.7").status_code == 429


def test_sem_tabela_de_bloqueio_o_login_segue_funcionando(client):
    """Antes de rodar a migração 012, o login continua funcionando (só fica sem limite)."""
    from sqlalchemy import text

    db.session.execute(text("DROP TABLE bloqueio_login"))
    db.session.commit()
    dados = cliente_json()
    cadastrar(client, "cliente", dados)
    for _ in range(7):
        assert _login(client, dados["email"], "senha-errada").status_code == 401
    assert _login(client, dados["email"], dados["senha"]).status_code == 200


# ---------------------------------------------------------------- medidas caseiras: cada profissional tem as suas
def test_medida_caseira_e_de_quem_criou_e_dos_clientes_dele(taco):
    from models import MedidaCaseira

    id_ana, headers_ana = criar_nutricionista_logado(taco)
    id_davi, headers_davi = criar_nutricionista_logado(taco, cpf=CPF_DAVI, email="davi@example.com", crn="CRN-3 54321")
    _, headers_cliente_ana = criar_cliente_logado(taco, id_nutricionista=id_ana)
    _, headers_cliente_davi = criar_cliente_logado(taco, cpf=CPF_CARLA, email="carla@example.com", id_nutricionista=id_davi)
    [arroz] = achar(taco, headers_ana, "arroz integral cozido")
    url = f"/alimentos/{arroz['id']}/medidas"

    da_ana = taco.post(url, headers=headers_ana, json={"descricao": "1 concha", "quantidade_g": 80}).json
    assert taco.post(url, headers=headers_ana, json={"descricao": "1 concha", "quantidade_g": 90}).status_code == 409
    # O Davi não vê a medida da Ana e pode criar a dele com o mesmo nome.
    assert taco.get(f"/alimentos/{arroz['id']}", headers=headers_davi).json["medidas"] == []
    do_davi = taco.post(url, headers=headers_davi, json={"descricao": "1 concha", "quantidade_g": 120})
    assert do_davi.status_code == 201, do_davi.json
    assert [m["quantidade_g"] for m in taco.get(f"/alimentos/{arroz['id']}", headers=headers_davi).json["medidas"]] == [120.0]
    # Cada cliente vê as medidas do próprio nutricionista.
    assert [m["id"] for m in taco.get(f"/alimentos/{arroz['id']}", headers=headers_cliente_ana).json["medidas"]] == [da_ana["id"]]
    assert [m["id"] for m in taco.get(f"/alimentos/{arroz['id']}", headers=headers_cliente_davi).json["medidas"]] == [do_davi.json["id"]]

    # Ninguém usa a medida do outro: nem o Davi no plano, nem o cliente dele na refeição.
    item = {"nome_refeicao": "Almoço", "id_alimento": arroz["id"], "quantidade": 2, "unidade_medida": "medida",
            "id_medida_caseira": da_ana["id"]}
    id_cliente_davi = db.session.query(Cliente.id_cliente).filter_by(email="carla@example.com").scalar()
    r = taco.post(f"/profissional/clientes/{id_cliente_davi}/planos", headers=headers_davi, json={"nome_plano": "P", "itens": [item]})
    assert r.status_code == 400
    r = taco.post("/cliente/refeicoes", headers=headers_cliente_davi, json={"nome_refeicao": "Almoço", "itens": [
        {"id_alimento": arroz["id"], "quantidade": 2, "unidade_medida": "medida", "id_medida_caseira": da_ana["id"]}]})
    assert r.status_code == 400
    # A cliente da Ana usa a medida da Ana normalmente.
    r = taco.post("/cliente/refeicoes", headers=headers_cliente_ana, json={"nome_refeicao": "Almoço", "itens": [
        {"id_alimento": arroz["id"], "quantidade": 2, "unidade_medida": "medida", "id_medida_caseira": da_ana["id"]}]})
    assert r.status_code == 201, r.json

    # Medida sem autor (de conta excluída, ainda usada em registro antigo) não aparece para ninguém.
    db.session.get(MedidaCaseira, da_ana["id"]).id_nutricionista = None
    db.session.commit()
    assert len(taco.get(f"/alimentos/{arroz['id']}", headers=headers_davi).json["medidas"]) == 1
    assert taco.get(f"/alimentos/{arroz['id']}", headers=headers_cliente_ana).json["medidas"] == []
    # A refeição antiga que a usa continua mostrando a medida.
    [refeicao] = taco.get("/cliente/refeicoes", headers=headers_cliente_ana).json["refeicoes"]
    assert refeicao["itens"][0]["gramas"] == 160.0


def test_plano_antigo_com_medida_de_outro_profissional_continua_editavel(taco):
    """Antes de 04/12/2026 as medidas eram de todos: um plano pode usar a medida de outro profissional
    (ou uma sem autor). Ele precisa continuar podendo ser salvo, e o cliente registrar a refeição dele."""
    from models import ItemPlanoAlimentar, MedidaCaseira

    id_ana, headers_ana = criar_nutricionista_logado(taco)
    id_davi, headers_davi = criar_nutricionista_logado(taco, cpf=CPF_DAVI, email="davi@example.com", crn="CRN-3 54321")
    id_cliente, headers_cliente = criar_cliente_logado(taco, id_nutricionista=id_ana)
    [arroz] = achar(taco, headers_ana, "arroz integral cozido")
    do_davi = taco.post(f"/alimentos/{arroz['id']}/medidas", headers=headers_davi, json={"descricao": "1 colher", "quantidade_g": 25}).json
    plano = taco.post(f"/profissional/clientes/{id_cliente}/planos", headers=headers_ana, json={"nome_plano": "P", "ativar": True,
        "itens": [{"nome_refeicao": "Almoço", "id_alimento": arroz["id"], "quantidade": 100}]}).json
    # Simula o dado antigo: o item do plano da Ana usa a medida do Davi.
    item = ItemPlanoAlimentar.query.filter_by(id_plano=plano["id"]).one()
    item.unidade_medida, item.quantidade, item.id_medida_caseira = "medida", 2, do_davi["id"]
    db.session.commit()

    detalhe = taco.get(f"/profissional/planos/{plano['id']}", headers=headers_ana).json
    salvo = detalhe["refeicoes"][0]["itens"][0]
    assert salvo["medida"] == "1 colher" and salvo["gramas"] == 50.0
    itens = [{"nome_refeicao": "Almoço", "id_alimento": arroz["id"], "quantidade": 2, "unidade_medida": "medida",
              "id_medida_caseira": do_davi["id"]}]
    r = taco.put(f"/profissional/planos/{plano['id']}", headers=headers_ana, json={"nome_plano": "P", "itens": itens})
    assert r.status_code == 200, r.json
    # A cliente registra a refeição preenchida pelo plano.
    r = taco.post("/cliente/refeicoes", headers=headers_cliente, json={"nome_refeicao": "Almoço", "itens": [
        {"id_alimento": arroz["id"], "quantidade": 2, "unidade_medida": "medida", "id_medida_caseira": do_davi["id"]}]})
    assert r.status_code == 201, r.json
    # Mesmo sem autor (conta excluída) continua valendo nesse plano.
    db.session.get(MedidaCaseira, do_davi["id"]).id_nutricionista = None
    db.session.commit()
    assert taco.put(f"/profissional/planos/{plano['id']}", headers=headers_ana, json={"nome_plano": "P", "itens": itens}).status_code == 200
    # Mas não vale num plano novo nem para outro cliente.
    r = taco.post(f"/profissional/clientes/{id_cliente}/planos", headers=headers_ana, json={"nome_plano": "Novo", "itens": itens})
    assert r.status_code == 400
    _, headers_outro = criar_cliente_logado(taco, cpf=CPF_CARLA, email="carla@example.com")
    r = taco.post("/cliente/refeicoes", headers=headers_outro, json={"nome_refeicao": "Almoço", "itens": itens[:1]})
    assert r.status_code == 400
