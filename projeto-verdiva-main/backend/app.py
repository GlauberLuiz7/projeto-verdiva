"""Ponto de entrada da aplicação Flask."""

from flask import Flask, jsonify
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from config import Config
from extensions import db, jwt, mail
from routes.alimentos import alimentos_bp
from routes.autenticacao import auth_bp
from routes.cliente_conta import cliente_bp
from routes.conta import conta_bp
from routes.nutricionistas import nutricionistas_bp
from routes.planos import planos_bp
from routes.profissional import profissional_bp
from routes.recuperacao_senha import senha_bp
from routes.refeicoes import refeicoes_bp
from routes.vinculo import vinculo_bp


def _validar_configuracao(app):
    """Falha logo na inicialização se faltar configuração essencial (exceto em testes)."""
    if app.config.get("TESTING"):
        return
    obrigatorias = ("SECRET_KEY", "JWT_SECRET_KEY", "DB_NAME", "DB_USER")
    faltando = [nome for nome in obrigatorias if not app.config.get(nome)]
    if faltando:
        raise RuntimeError(
            "Configuração ausente no .env: "
            + ", ".join(faltando)
            + ". Copie .env.example para .env e preencha os valores."
        )


def _provedor_do_banco(host):
    """Só o provedor (nunca o endereço completo), para saber qual banco o site está usando."""
    host = host.lower()
    if "tidbcloud" in host:
        return "TiDB Cloud"
    if "aivencloud" in host:
        return "Aiven"
    if host in ("localhost", "127.0.0.1"):
        return "local"
    return "outro" if host else "não configurado"


def _detalhes_conexao(config):
    """Dados seguros para diagnóstico: porta, se o endereço existe (DNS), se o SSL está ligado e o banco.

    Nunca devolve o endereço completo, o usuário nem a senha.
    """
    import socket

    host = config.get("DB_HOST") or ""
    try:
        socket.getaddrinfo(host, None)
        dns = "ok"
    except OSError:
        dns = "endereço não encontrado"
    return dict(porta=str(config.get("DB_PORT")), dns=dns, ssl=bool(config.get("DB_SSL")),
                banco=config.get("DB_NAME") or "(vazio)", tamanho_host=len(host))


def _motivo_falha_banco(exc):
    """Tipo do erro de conexão, sem senha nem endereço (para diagnóstico em /health/db)."""
    original = getattr(exc, "orig", exc)
    codigo = original.args[0] if getattr(original, "args", None) and isinstance(original.args[0], int) else None
    texto = str(original).lower()
    if codigo == 1045:
        return "usuário ou senha recusados (DB_USER/DB_PASSWORD)"
    if codigo == 1049:
        return "o banco de DB_NAME não existe"
    if "ssl" in texto or "certificate" in texto or "tls" in texto:
        return "falha na conexão segura (DB_SSL/DB_SSL_CA)"
    if codigo in (2003, 2005, 2006, 2013) or "getaddrinfo" in texto:
        return "endereço do banco inacessível (DB_HOST/DB_PORT)"
    return type(original).__name__ + (f" {codigo}" if codigo else "")


def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)
    _validar_configuracao(app)

    db.init_app(app)
    jwt.init_app(app)
    mail.init_app(app)
    app.register_blueprint(auth_bp)
    app.register_blueprint(senha_bp)
    app.register_blueprint(nutricionistas_bp)
    app.register_blueprint(cliente_bp)
    app.register_blueprint(conta_bp)
    app.register_blueprint(profissional_bp)
    app.register_blueprint(vinculo_bp)
    app.register_blueprint(alimentos_bp)
    app.register_blueprint(planos_bp)
    app.register_blueprint(refeicoes_bp)

    @jwt.unauthorized_loader
    def token_ausente(_motivo):
        return jsonify(erro="Autenticação necessária. Envie um JWT válido."), 401

    @jwt.invalid_token_loader
    def token_invalido(_motivo):
        return jsonify(erro="Token inválido."), 401

    @jwt.expired_token_loader
    def token_expirado(_cabecalho, _payload):
        return jsonify(erro="Token expirado."), 401

    @app.errorhandler(404)
    def nao_encontrado(_erro):
        return jsonify(erro="Recurso não encontrado."), 404

    @app.errorhandler(405)
    def metodo_nao_permitido(_erro):
        return jsonify(erro="Método não permitido para este recurso."), 405

    @app.errorhandler(500)
    def erro_interno(erro):
        # Sem isto, o navegador recebe HTML e a tela só mostra "A API respondeu com erro (500)".
        original = getattr(erro, "original_exception", None)
        if "malloc failure" in str(original):
            # scrypt (hash de senha) sem memória: acontece com a máquina sem RAM livre.
            app.logger.error("Hash de senha falhou por falta de memória no servidor: %s", original)
            return jsonify(erro="O servidor ficou sem memória para concluir a operação. Tente de novo em instantes."), 503
        return jsonify(erro="Erro interno no servidor. Veja o terminal do Flask para o motivo."), 500

    @app.get("/health")
    def health():
        return jsonify(status="ok"), 200

    @app.get("/health/db")
    def database_health():
        # Consulta somente leitura; não cria nem altera tabelas.
        try:
            with db.engine.connect() as connection:
                connection.execute(text("SELECT 1"))
            return jsonify(status="ok", database="connected"), 200
        except SQLAlchemyError as exc:
            app.logger.exception("Falha ao verificar a conexão com o banco")
            return jsonify(
                status="error",
                message="Não foi possível conectar ao banco.",
                motivo=_motivo_falha_banco(exc),
                provedor=_provedor_do_banco(app.config.get("DB_HOST") or ""),
                detalhes=_detalhes_conexao(app.config),
            ), 503

    return app


if __name__ == "__main__":
    # `flask --app app run` também funciona: o Flask detecta a factory create_app().
    aplicacao = create_app()
    aplicacao.run(debug=aplicacao.config["DEBUG"])
