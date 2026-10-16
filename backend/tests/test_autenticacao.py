"""Testes isolados; o banco MySQL real nunca é usado por esta suíte."""

import pytest
from werkzeug.security import check_password_hash

from app import create_app
from extensions import db
from models import Cliente, Nutricionista


class ConfigTeste:
    TESTING = True
    SECRET_KEY = "chave-de-teste-com-mais-de-trinta-e-dois-bytes"
    JWT_SECRET_KEY = "outra-chave-de-teste-com-mais-de-trinta-e-dois-bytes"
    JWT_ACCESS_TOKEN_EXPIRES = 1800
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    SQLALCHEMY_TRACK_MODIFICATIONS = False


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
        "cpf": "12345678901",
        "data_nascimento": "2000-01-31",
        "telefone": "11999999999",
        "email": "ana@example.com",
        "id_nutricionista": None,
        "sexo": "Feminino",
        "atividade": "Sim",
        "senha": "uma-senha-segura",
    }
    dados.update(alteracoes)
    return dados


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

    perfil = client.get(
        "/auth/me",
        headers={"Authorization": f"Bearer {login.json['access_token']}"},
    )
    assert perfil.status_code == 200
    assert perfil.json["email"] == "ana@example.com"


def test_email_duplicado_e_credenciais_invalidas(client):
    assert client.post("/auth/cadastro/cliente", json=cliente_json()).status_code == 201
    duplicado = client.post(
        "/auth/cadastro/cliente",
        json=cliente_json(cpf="11122233344"),
    )
    assert duplicado.status_code == 409

    login = client.post(
        "/auth/login",
        json={"email": "ana@example.com", "senha": "senha-errada"},
    )
    assert login.status_code == 401


def test_rota_protegida_exige_token(client):
    assert client.get("/auth/me").status_code == 401


def test_cadastro_e_login_de_nutricionista(client):
    resposta = client.post(
        "/auth/cadastro/nutricionista",
        json={
            "nome": "Bruno Lima",
            "cpf": "98765432100",
            "crn": "CRN-3 12345",
            "data_nascimento": "1990-06-15",
            "telefone": "11988887777",
            "email": "bruno@example.com",
            "senha": "outra-senha-segura",
        },
    )
    assert resposta.status_code == 201
    usuario = db.session.get(Nutricionista, resposta.json["id"])
    assert check_password_hash(usuario.senha, "outra-senha-segura")

    login = client.post(
        "/auth/login",
        json={
            "email": "bruno@example.com",
            "senha": "outra-senha-segura",
            "tipo_usuario": "nutricionista",
        },
    )
    assert login.status_code == 200
    assert login.json["tipo_usuario"] == "nutricionista"
