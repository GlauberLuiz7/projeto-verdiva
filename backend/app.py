"""Ponto de entrada da aplicação Flask."""

from flask import Flask, jsonify
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from config import Config
from extensions import db, jwt, mail
from routes.autenticacao import auth_bp


def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)

    db.init_app(app)
    jwt.init_app(app)
    mail.init_app(app)
    app.register_blueprint(auth_bp)

    @jwt.unauthorized_loader
    def token_ausente(_motivo):
        return jsonify(erro="Autenticação necessária. Envie um JWT válido."), 401

    @jwt.invalid_token_loader
    def token_invalido(_motivo):
        return jsonify(erro="Token inválido."), 401

    @jwt.expired_token_loader
    def token_expirado(_cabecalho, _payload):
        return jsonify(erro="Token expirado."), 401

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
        except SQLAlchemyError:
            app.logger.exception("Falha ao verificar a conexão com o banco")
            return jsonify(status="error", message="Não foi possível conectar ao banco."), 503

    return app


app = create_app()

if __name__ == "__main__":
    app.run(debug=app.config["DEBUG"])
