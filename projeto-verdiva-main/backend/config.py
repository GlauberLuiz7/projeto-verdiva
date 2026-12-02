"""Configurações carregadas do arquivo .env."""

import os
import tempfile
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


def _limpo(name, default=""):
    """Valor da variável sem espaços nem aspas em volta (erros comuns ao colar no painel da Vercel)."""
    valor = os.getenv(name)
    if valor is None:
        return default
    return valor.strip().strip('"').strip("'").strip()


def _host_do_banco():
    """DB_HOST tolerante a cópia: aceita "mysql://host:4000/", "https://host" ou "host:4000"."""
    host = _limpo("DB_HOST", "localhost")
    host = host.split("://", 1)[-1].split("/", 1)[0]
    host = host.rsplit("@", 1)[-1]
    return host.split(":", 1)[0] if host.count(":") == 1 else host


def _bool_from_env(name, default=False):
    value = os.getenv(name)
    return default if value is None else value.strip().lower() in {"1", "true", "yes", "on"}


def _ssl_do_banco():
    """SSL para MySQL na nuvem (Aiven, TiDB...), ligado com DB_SSL=true.

    DB_SSL_CA aceita o caminho do ca.pem ou o próprio conteúdo dele (no Vercel não há
    arquivo, então o conteúdo vai na variável e é gravado em /tmp). Sem DB_SSL_CA,
    usa os certificados do sistema.
    """
    if not _bool_from_env("DB_SSL", False):
        return None
    ca = os.getenv("DB_SSL_CA", "").strip()
    if not ca:
        return {"check_hostname": True}
    if ca.startswith("-----BEGIN"):
        caminho = Path(tempfile.gettempdir()) / "verdiva-db-ca.pem"
        caminho.write_text(ca.replace("\\n", "\n") + "\n", encoding="utf-8")
        ca = str(caminho)
    return {"ca": ca, "check_hostname": True}


class Config:
    SECRET_KEY = os.getenv("FLASK_SECRET_KEY")
    JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY")
    JWT_ACCESS_TOKEN_EXPIRES = int(os.getenv("JWT_ACCESS_TOKEN_MINUTES", "30")) * 60
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    DB_HOST = _host_do_banco()
    DB_PORT = _limpo("DB_PORT", "3306")
    DB_NAME = _limpo("DB_NAME", "")
    DB_USER = _limpo("DB_USER", "")
    DB_PASSWORD = os.getenv("DB_PASSWORD", "")  # senha não é alterada (pode ter espaço de propósito)

    # quote_plus protege caracteres especiais em usuário e senha na URL.
    # Com DB_NAME vazio a aplicação ainda inicia, mas não escolhe outro banco;
    # /health/db sinaliza que a conexão precisa ser configurada.
    from urllib.parse import quote_plus

    SQLALCHEMY_DATABASE_URI = (
        f"mysql+pymysql://{quote_plus(DB_USER)}:{quote_plus(DB_PASSWORD)}"
        f"@{DB_HOST}:{DB_PORT}/{quote_plus(DB_NAME)}?charset=utf8mb4"
    )
    # pre_ping/recycle: bancos na nuvem derrubam conexões ociosas entre uma requisição e outra.
    # time_zone UTC em toda conexão: NOW()/CURRENT_TIMESTAMP gravam sempre em UTC, seja no TiDB
    # (que já é UTC) ou num MySQL local no horário de Brasília. A API devolve essas datas com
    # +00:00 (iso_utc) e o navegador mostra no horário de Brasília.
    SQLALCHEMY_ENGINE_OPTIONS = {
        "pool_pre_ping": True,
        "pool_recycle": 280,
        "connect_args": {"init_command": "SET time_zone = '+00:00'"},
    }
    DB_SSL = _ssl_do_banco()
    if DB_SSL:
        SQLALCHEMY_ENGINE_OPTIONS["connect_args"]["ssl"] = DB_SSL

    MAIL_SERVER = os.getenv("MAIL_SERVER", "")
    MAIL_PORT = int(os.getenv("MAIL_PORT", "587"))
    MAIL_USE_TLS = _bool_from_env("MAIL_USE_TLS", True)
    MAIL_USE_SSL = _bool_from_env("MAIL_USE_SSL", False)
    MAIL_USERNAME = os.getenv("MAIL_USERNAME", "")
    MAIL_PASSWORD = os.getenv("MAIL_PASSWORD", "")
    MAIL_DEFAULT_SENDER = os.getenv("MAIL_DEFAULT_SENDER", "")
    DEBUG = _bool_from_env("FLASK_DEBUG", False)

    # IA de análise de foto da refeição (Gemini, Google AI Studio). Sem a chave, a análise responde 503.
    GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
    # Lista separada por vírgula: o 1º é o principal; os outros entram se ele estiver sobrecarregado.
    GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite,gemini-flash-lite-latest,gemini-3.8-flash,gemini-3.5-flash")
